"""Common library discovery for the native tile and the Apps launcher."""
import os
import mmap
from pathlib import Path
import struct
import sys

def child(path,name):
    direct=path/name
    if direct.exists() and not direct.is_symlink():return direct
    return next((x for x in path.iterdir() if x.name.casefold()==name.casefold() and not x.is_symlink()),None)

def card_root(folder):
    """A package may explicitly name its card root E. Older packages start at System."""
    drive = child(folder, 'E')
    return drive if drive is not None and drive.is_dir() else folder

def applications(folder):
    if not folder.is_dir() or folder.is_symlink():return []
    system=child(card_root(folder),'System')
    apps=child(system,'Apps') if system and system.is_dir() else None
    if not apps or not apps.is_dir():return []
    return sorted((p for p in apps.rglob('*') if p.suffix.lower()=='.app' and p.is_file() and not p.is_symlink()
                   and folder.resolve() in p.resolve().parents),key=lambda p:p.as_posix().casefold())

def title(path):return path.name if path.is_dir() else path.stem

def folder_cover(folder):
    cover = folder/'cover.png'
    if cover.is_file() and not cover.is_symlink():
        return cover
    # MU1 also accepts a loose PNG or JPG at the top of a game folder.
    return next((p for p in folder.iterdir() if p.suffix in ('.png','.jpg')
                 and not p.is_symlink() and p.is_file()), None)

def cover_path(game):
    if game.is_dir():
        local = folder_cover(game)
        if local is not None:
            return local
    return game.parent/'Imgs'/(title(game)+'.png')

def discover(library):
    found={}
    if not library.is_dir():
        return []
    for path in library.iterdir():
        if path.is_symlink() or path.name.startswith('.'):continue
        if path.is_file() and path.suffix.lower()=='.mmc':
            if path.stat().st_size<256 and path.read_bytes()==('N-Gage folder: '+path.stem+'\n').encode():continue
            found.setdefault(path.stem.casefold(),path)
        elif path.is_dir() and applications(path):
            found[path.name.casefold()]=path
    return sorted(found.values(),key=lambda p:title(p).casefold())

def application(folder):
    candidates=applications(folder)
    if len(candidates)==1:return candidates[0]
    root=card_root(folder)
    byname={p.relative_to(root).as_posix().casefold():p for p in candidates}
    starter=child(root,'ngagegamestarter.txt') or (child(folder,'ngagegamestarter.txt') if root!=folder else None)
    if starter and starter.is_file():
        for line in starter.read_text(encoding='latin1').splitlines():
            if line.casefold().startswith('path:'):
                path=line.split(':',1)[1].strip().replace('\\','/').casefold()
                if path.startswith('e:'):path=path[2:]
                if path.lstrip('/') in byname:return byname[path.lstrip('/')]
    from mkdrive import whole_app,aif_hidden
    shown=[];matched=[]
    def header_matches(file, predicate):
        if not file.stat().st_size:return False
        with file.open('rb') as stream, mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ) as data:
            return predicate(data)
    for p in candidates:
        aif=child(p.parent,p.stem+'.aif')
        if aif and aif.is_file() and header_matches(p,whole_app):
            matched.append(p)
            if not header_matches(aif,aif_hidden):shown.append(p)
    if len(matched)==1:return matched[0]
    if len(shown)==1:return shown[0]
    raise ValueError('Ambiguous game application in '+str(folder))

def uid(app):
    with app.open('rb') as f:
        return struct.unpack('<III',f.read(12))[2]

def tile_rows(library):
    names=[os.fsencode(p.name) for p in discover(library)]
    if any(len(n)>255 for n in names):raise ValueError('A title exceeds the shell filename limit')
    return struct.pack('<I',len(names))+b''.join(n.ljust(256,b'\0') for n in names)
if __name__=='__main__':sys.stdout.buffer.write(tile_rows(Path('/mnt/mmc/Roms/N-Gage')))
