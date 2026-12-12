import shutil
import tempfile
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
    base=root.parent/'saves_RA/Roms/N-Gage'
    if card.parent!=root.parent/'Roms/N-Gage' or not card.exists():
        raise ValueError('Game missing from library')
    title=card.name if card.is_dir() else card.stem
    if not title or title in ('.','..'):
        raise ValueError('Invalid game title')
    paths={'NGVM':base/'NGVM'/title,'EKA2L1':base/'EKA2L1'/title,
           'warm-cache':root/'warm-boot'/('cache-'+title+'.mmc.sav.gz')}
    paths.update({'shared-C':base/title/'C','card-changes':base/title/'NGVM-E',
                  'eka-card-changes':base/title/'EKA2L1-E'})
    return paths,base/'Backups/Library'/title


def copy_item(src,dest):
    if src.is_symlink(): raise ValueError('Linked save path')
    if src.is_dir():
        if any(p.is_symlink() for p in src.rglob('*')): raise ValueError('Linked save file')
        shutil.copytree(src,dest)
    else:
        shutil.copyfile(src,dest)


def latest_backup(card,root):
    _,folder=save_paths(card,root)
    if not folder.is_dir():return None
    return max((p for p in folder.iterdir() if p.name.startswith('save-') and p.is_dir()
                and (p/'complete').is_file()),default=None)


def new_backup_path(folder):
    from datetime import datetime
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    number=0
    while True:
        path=folder/('save-'+stamp+'-%04d'%number)
        if not path.exists():return path
        number+=1


def backup_game(card,root):
    from datetime import datetime
    paths,folder=save_paths(card,root)
    if not any(p.exists() for k,p in paths.items() if k!='warm-cache'):return None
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
    if not snapshot or snapshot.parent!=folder or not (snapshot/'complete').is_file():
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
        from datetime import datetime
        previous=new_backup_path(folder)
        previous.mkdir()
        old=[(p,previous/n) for n,p in paths.items() if p.exists() and (staged/n).exists()]
        move_group(old)
        try:
            if old:(previous/'complete').touch()
            move_group([(staged/n,p) for n,p in paths.items() if (staged/n).exists()])
        except (OSError,ValueError):
            move_group([(b,a) for a,b in old])
            (previous/'complete').unlink(missing_ok=True)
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

