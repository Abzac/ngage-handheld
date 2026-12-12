"""Read-only, folder-backed FAT16 medium for the PC reference machine."""
from bisect import bisect_right
from contextlib import ExitStack
import mmap
from pathlib import Path
import mkdrive


class FileRange:
    def __init__(self, path):
        self.path = path
        self.size = path.stat().st_size

    def __len__(self):
        return self.size


class FolderDrive:
    def __init__(self, size):
        self.size = size
        self.extents = []

    def __setitem__(self, span, data):
        if len(data):
            self.extents.append((span.start, span.stop, data))

    def __len__(self):
        return self.size

    def __getitem__(self, span):
        start, stop, step = span.indices(self.size)
        if step != 1:
            raise ValueError('Contiguous reads required')
        result = bytearray(stop-start)
        index = max(0, bisect_right(self.starts, start)-1)
        for i in range(index,len(self.extents)):
            lo,hi,source = self.extents[i]
            if lo >= stop:
                break
            left,right = max(start,lo), min(stop,hi)
            if left >= right:
                continue
            if isinstance(source, FileRange):
                with source.path.open('rb') as f:
                    f.seek(left-lo)
                    chunk = f.read(right-left)
                if len(chunk) != right-left:
                    raise IOError('Game changed while mounted: '+str(source.path))
            else:
                chunk = source[left-lo:right-lo]
            result[left-start:right-start] = chunk
        return bytes(result)

    @classmethod
    def open(cls, directory, entry=None):
        root = Path(directory)
        def linked(path):
            return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())

        drives = [p for p in root.iterdir() if p.name.casefold() == 'e']
        if drives and (len(drives) != 1 or linked(drives[0]) or not drives[0].is_dir()):
            raise ValueError('Invalid E directory in '+str(root))
        medium = drives[0] if drives else root
        systems = [p for p in medium.iterdir() if p.name.casefold() == 'system']
        if len(systems) != 1 or linked(systems[0]) or not systems[0].is_dir():
            raise ValueError('Expected one System directory in '+str(root))
        system = systems[0]
        tree = mkdrive.Node('', True)
        apps = {}
        headers = []
        size = 0
        def visit(parent,path):
            nonlocal size
            for item in sorted(path.iterdir(), key=lambda p:p.name):
                if linked(item):
                    raise ValueError('Linked game entry: '+str(item))
                node = mkdrive.Node(item.name, item.is_dir())
                parent.children[item.name] = node
                if node.is_dir:
                    visit(node, item)
                else:
                    node.data = FileRange(item)
                    size += len(node.data)
                    relative = item.relative_to(medium)
                    if (len(relative.parts) >= 3 and relative.parts[0].casefold() == 'system'
                            and relative.parts[1].casefold() == 'apps' and item.suffix.lower() in ('.app', '.aif')):
                        headers.append((node, node.data))
                        if item.suffix.lower() == '.app':
                            guest = 'E:\\' + '\\'.join(relative.parts)
                            apps[guest.casefold()] = guest
        if drives:
            visit(tree, medium)
        else:
            tree.children[system.name] = mkdrive.Node(system.name, True)
            visit(tree.children[system.name], system)
        system_node = tree.children[system.name]
        app = None
        if entry:
            app = apps.get(entry.replace('/', '\\').casefold())
        elif len(apps) == 1:
            app = next(iter(apps.values()))
        elif apps:
            # A package may suggest the executable without adding the hint to the card.
            roots = (medium, root) if drives else (root,)
            hint = next((p for folder in roots for p in folder.iterdir() if p.name.casefold() == 'ngagegamestarter.txt'
                         and not linked(p) and p.is_file()), None)
            if hint:
                for line in hint.read_text(encoding='latin1').splitlines():
                    if line.casefold().startswith('path:'):
                        name = line.split(':', 1)[1].strip().replace('/', '\\').casefold()
                        name = name[2:] if name.startswith('e:') else name
                        app = apps.get('e:\\' + name.lstrip('\\'))
                        if app:
                            break
            if not app:
                app_tree = mkdrive.Node('', True)
                branch = mkdrive.Node(system.name, True)
                app_tree.children[system.name] = branch
                branch.children = {k:v for k,v in system_node.children.items() if k.casefold() == 'apps'}
                with ExitStack() as opened:
                    for node, source in headers:
                        if source.size:
                            with source.path.open('rb') as stream:
                                node.data = opened.enter_context(mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ))
                        else:
                            node.data = b''
                    app = mkdrive.find_app(app_tree)
                for node, source in headers:node.data = source
        if not app:
            raise ValueError('No unambiguous application in '+str(root))
        want=max(16,(size+1048575)//1048576+3)
        try:
            volume,_=mkdrive.build(tree,min(32,want),'NGAGE',app,storage=cls)
        except mkdrive.DriveFull:
            volume,_=mkdrive.build(tree,min(64,want),'NGAGE',app,storage=cls)
        volume.extents.sort(key=lambda e:e[0])
        volume.starts=[e[0] for e in volume.extents]
        volume.app = app
        return volume
