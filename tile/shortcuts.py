"""Synchronize the Linux handheld's PORTS shortcuts with the MMC files on TF-1."""
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile

SD = Path('/mnt/mmc')
LIBRARY = SD/'Roms/N-Gage'
SHELF = SD/'N-Gage/card-shelf'
PLAY = SD/'N-Gage/Play-Card.sh'
PORTS = SD/'Roms/PORTS'
SAVED = SD/'N-Gage/Menu/Saved-Ports'
PREFIX = 'N-Gage - '


if sys.platform == 'linux':
    import fcntl

    def sync(directory):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def publish(path, data, mode):
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.ngage-', delete=False) as out:
            temp = Path(out.name)
            try:
                out.write(data)
                out.flush()
                os.fchmod(out.fileno(), mode)
                os.fsync(out.fileno())
                os.replace(temp, path)
            finally:
                if temp.exists():
                    temp.unlink()
        sync(path.parent)


def legacy_names():
    manifest = SHELF/'manifest.json'
    if not manifest.is_file():
        return {}
    return {game['prefix']+'.sh': game['card']+'.mmc' for game in json.loads(manifest.read_text())}


def validate(names):
    for name, card in names.items():
        if (Path(name).name != name or not name.startswith(PREFIX) or not name.endswith('.sh')
                or Path(card).name != card or Path(card).suffix.lower() != '.mmc'):
            raise ValueError('Invalid N-Gage shortcut record')
    if len({n.casefold() for n in names}) != len(names) or len({c.casefold() for c in names.values()}) != len(names):
        raise ValueError('Conflicting N-Gage shortcut records')


def free_name(stem, occupied) -> str:
    # Leave other ports intact, including a user's own port with the same title.
    # MU1 puts the displayed filename between double quotes in its launch script.
    label = stem.translate(str.maketrans({'$':'_', '`':"'", '"':"'", '\\':'_', '\n':' ', '\r':' '}))
    number = 0
    while True:
        tag = '' if number == 0 else (' [MMC]' if number == 1 else f' [MMC {number}]')
        suffix = tag+'.sh'
        size = 255-len(os.fsencode(PREFIX+suffix))
        title = label.encode('utf-8')[:size].decode('utf-8', 'ignore')
        name = PREFIX+title+suffix
        if name.casefold() not in occupied:
            return name
        number += 1


def generated(card):
    return os.fsencode('#!/bin/sh\n# N-Gage Menu\nexec /bin/sh '+shlex.quote(str(PLAY))+' '+shlex.quote(str(card))+'\n')


def switch(hide):
    if sys.platform != 'linux':
        raise SystemExit('Run this command on the Linux handheld to change its PORTS shortcuts.')
    with open('/tmp/ngage-menu.shortcuts.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not PORTS.is_dir():
            raise ValueError('Missing TF-1 PORTS folder')
        cards = []
        if LIBRARY.is_dir():
            cards = sorted((p for p in LIBRARY.iterdir() if p.suffix.lower()=='.mmc' and p.is_file() and not p.is_symlink()),
                           key=lambda p: p.name.casefold())
        active = {p.name.casefold():p for p in cards}
        index = SAVED.parent/'shortcut-index.json'
        old = json.loads(index.read_text(encoding='utf-8')) if index.is_file() else {}
        legacy = legacy_names()
        names = dict(legacy)
        names.update(old)
        validate(names)
        by_card = {card.casefold():name for name,card in names.items()}
        occupied = {p.name.casefold() for p in PORTS.iterdir()}
        if SAVED.is_dir():
            occupied.update(p.name.casefold() for p in SAVED.iterdir())
        occupied.update(name.casefold() for name in names)
        for card in cards:
            if card.name.casefold() not in by_card:
                name = free_name(card.stem, occupied)
                names[name] = card.name
                occupied.add(name.casefold())

        # Check both sides before moving anything. Preserve hand-edited launchers.
        for name in names:
            src, dst = PORTS/name, SAVED/name
            if any(p.is_symlink() or (p.exists() and not p.is_file()) for p in (src,dst)):
                raise ValueError('Unavailable shortcut: '+name)
            if src.is_file() and dst.is_file() and src.read_bytes()!=dst.read_bytes():
                raise ValueError('Two different copies of '+name)
        if old != names:
            # Record ownership first so an interrupted switch can be retried.
            publish(index, (json.dumps(names, ensure_ascii=False, indent=2)+'\n').encode(), 0o644)

        moved = False
        for name, filename in names.items():
            card = active.get(filename.casefold())
            visible, held = PORTS/name, SAVED/name
            src, dst = (visible,held) if hide or card is None else (held,visible)
            if src.is_file():
                dst.parent.mkdir(exist_ok=True)
                os.replace(src,dst)
                moved = True
            elif card is not None and not dst.exists():
                dst.parent.mkdir(exist_ok=True)
                template = SHELF/name
                data = template.read_bytes() if legacy.get(name)==card.name and template.is_file() else generated(card)
                publish(dst,data,0o755)
            if not hide and card is not None:
                source_image = LIBRARY/'Imgs'/(card.stem+'.png')
                dest_image = PORTS/'Imgs'/(Path(name).stem+'.png')
                if source_image.is_file() and not dest_image.exists():
                    dest_image.parent.mkdir(exist_ok=True)
                    publish(dest_image,source_image.read_bytes(),0o644)
        if moved:
            sync(PORTS)
            sync(SAVED)
            sync(SAVED.parent)
        if SAVED.is_dir() and not any(SAVED.iterdir()):
            SAVED.rmdir()
            sync(SAVED.parent)


if __name__=='__main__':
    if sys.argv[1:] not in (['hide'],['show']):
        raise SystemExit('shortcuts.py hide | show')
    switch(sys.argv[1]=='hide')
