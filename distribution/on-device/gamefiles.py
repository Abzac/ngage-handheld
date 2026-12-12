import shutil
import tempfile
import re
from pathlib import Path


def move_group(pairs):
    """Move on the same volume, without overwriting an earlier backup."""
    for src, dst in pairs:
        if not src.exists() or src.is_symlink() or dst.exists() or dst.is_symlink():
            raise ValueError('Missing source or destination already exists: ' + src.name)
    moved = []
    try:
        for src, dst in pairs:
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dst)
            moved.append((src, dst))
    except (OSError,ValueError):
        for src, dst in reversed(moved):
            dst.rename(src)
        raise


def archive_game(card, library):
    if card.parent != library or card.name in ('.', '..'):
        raise ValueError('Invalid game path')
    items = [card]
    if card.is_dir():
        marker = library / (card.name + '.mmc')
        if marker.is_file():
            if marker.read_bytes() != ('N-Gage folder: ' + card.name + '\n').encode():
                raise ValueError('Unexpected MMC beside folder game')
            items.append(marker)
    move_group([(p, library / 'Removed' / p.name) for p in items])



def save_paths(card,root):
    if card.parent!=root.parent/'Roms/N-Gage' or not card.exists():
        raise ValueError('Game missing from library')
    return title_paths(card.name if card.is_dir() else card.stem, root)


def title_paths(title,root):
    from save_layout import safe_title, save_root
    safe_title(title)
    base=save_root(root)
    paths={'NGVM':base/'NGVM'/title,'EKA2L1':base/'EKA2L1'/title,
           'warm-cache':root/'warm-boot'/('cache-'+title+'.mmc.sav.gz')}
    paths.update({'shared-C':base/title/'C','card-changes':base/title/'NGVM-E',
                  'eka-card-changes':base/title/'EKA2L1-E'})
    return paths,base/'Backups/Library'/title


def saved_games(runtime,known):
    import sys
    from save_layout import VOLUMES, copies, save_root
    library=str(runtime/'library')
    if library not in sys.path:sys.path.insert(0,library)
    from library_scan import discover,title
    cards={title(p) for p in discover(runtime.parent/'Roms'/'N-Gage')}
    base=save_root(runtime)
    if base.is_dir():
        cards.update(p.name for p in base.iterdir() if not p.is_symlink() and
                     any((p/n).is_dir() for n in ('C','NGVM-E','EKA2L1-E')) and p.name not in ('Backups','NGVM','EKA2L1'))
    for folder in (base/'NGVM',base/'EKA2L1'):
        if folder.is_dir():
            cards.update(p.name for p in folder.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith('.'))
    for owner in ('Library',*VOLUMES.values()):
        ledger=base/'Backups'/owner
        if not ledger.is_dir():continue
        for folder in ledger.iterdir():
            if folder.name in cards or folder.is_symlink() or not folder.is_dir():continue
            if owner=='Library':
                available=bool(game_backups(folder))
            else:
                available=any(copies(runtime,folder.name,kind) for kind in VOLUMES if VOLUMES[kind]==owner)
            if available:cards.add(folder.name)
    return {t:known.get(t,t) for t in sorted(cards,key=str.casefold)}

def copy_item(src,dest):
    if src.is_symlink(): raise ValueError('Linked save path')
    if src.is_dir():
        if any(p.is_symlink() for p in src.rglob('*')): raise ValueError('Linked save file')
        shutil.copytree(src,dest)
    else:
        shutil.copyfile(src,dest)


def latest_backup(card,root):
    _,folder=save_paths(card,root)
    return next(iter(game_backups(folder)),None)


def game_backups(folder):
    if not folder.is_dir() or folder.is_symlink():return []
    return sorted((p for p in folder.iterdir() if re.fullmatch(r'save-\d{8}-\d{6}-\d{6}-\d{4,}',p.name)
                   and not p.is_symlink() and (p/'complete').is_file()),reverse=True)


def new_backup_path(folder):
    from datetime import datetime
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    number=0
    while True:
        path=folder/('save-'+stamp+'-%04d'%number)
        if not path.exists():return path
        number+=1


def backup_game(card,root):
    paths,folder=save_paths(card,root)
    return backup_saves(paths,folder)


def has_saves(paths):
    return any((p.is_dir() and any(p.iterdir())) or p.is_file()
               for k,p in paths.items() if k!='warm-cache')


def backup_saves(paths,folder):
    if not has_saves(paths):return None
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder,prefix='.copy-') as tmp:
        staged=Path(tmp)/'snapshot'
        staged.mkdir()
        for name,path in paths.items():
            if path.exists():copy_item(path,staged/name)
        (staged/'complete').touch()
        dest=new_backup_path(folder)
        if dest.exists():raise FileExistsError(dest)
        staged.rename(dest)
    return dest


def restore_game(card,root,snapshot):
    paths,folder=save_paths(card,root)
    restore_saves(paths,folder,snapshot)


def restore_saves(paths,folder,snapshot):
    if snapshot not in game_backups(folder):
        raise ValueError('Backup no longer available')
    folder.mkdir(parents=True,exist_ok=True)
    # Copy first. A full card or read error leaves every live file in place.
    with tempfile.TemporaryDirectory(dir=folder,prefix='.restore-') as tmp:
        staged=Path(tmp)
        for name in paths:
            src=snapshot/name
            if src.exists():copy_item(src,staged/name)
        if not any((staged/n).exists() for n in paths if n!='warm-cache'):
            raise ValueError('Empty backup')
        # Publish a complete undo copy before touching the first live volume.
        # Older snapshots can contain fewer volumes than the game uses today.
        backup_saves(paths,folder)
        old=[(p,staged/'old'/n) for n,p in paths.items() if p.exists() and (staged/n).exists()]
        move_group(old)
        try:
            move_group([(staged/n,p) for n,p in paths.items() if (staged/n).exists()])
        except (OSError,ValueError):
            move_group([(b,a) for a,b in old])
            raise
def removed_games(library):
    from library_scan import applications
    trash=library/'Removed'
    if not trash.is_dir():return []
    items=[p for p in trash.iterdir() if not p.is_symlink() and
           (p.is_file() and p.suffix.lower()=='.mmc' or p.is_dir() and applications(p))]
    folders={p.name for p in items if p.is_dir()}
    return sorted((p for p in items if p.is_dir() or p.stem not in folders),key=lambda p:p.stem.casefold())


def restore_archived(game,library):
    if game not in removed_games(library):raise ValueError('Archived game not found')
    title=game.name if game.is_dir() else game.stem
    if (library/title).exists() or (library/(title+'.mmc')).exists():
        raise ValueError('A game with this title is already on the shelf')
    items=[game]
    if game.is_dir():
        marker=game.parent/(game.name+'.mmc')
        if marker.exists():
            expected=('N-Gage folder: '+game.name+'\n').encode()
            if marker.stat().st_size!=len(expected) or marker.read_bytes()!=expected:
                raise ValueError('A separate MMC has the same name')
            items.append(marker)
    move_group([(p,library/p.name) for p in items])

