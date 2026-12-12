"""Install or remove the native N-Gage tile on a recognized Stock OS MOD frontend."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile



KIT = Path('/mnt/mmc/N-Gage/Menu')
STOCK = Path('/mnt/vendor/bin/muos1.bin')
SELECTOR = Path('/mnt/vendor/ctrl/dmenu_ln')
ICON = Path('/mnt/vendor/res1/retro/lcd/ngage.png')
SETTINGS = Path('/mnt/mmc/N-Gage/settings/menu.py')
FLAG = KIT / 'enabled.flag'
FAILED = Path('/tmp/ngage-menu.use-stock')
STOCK_SHA = '0e8031a91db5cefd163c440d32c3c22f5a5161d0127636f1d8af1f832d8ed958'
SELECTOR_SHA = 'bf1db31b29195c9dc06aa88bd5a57502dbf985bb07205188ff204eeb4faaacb4'
ICON_SHA = 'e9210b62c77b3aa0bf5c0e85c63ce54569590dd38b1dc358e583a761ab01000f'
MENU_SHA = 'bbd943a0ada6caecb3c4a60d3e14eab34b32720ffe37e4e6ca867765e9ca8be5'
STOCK_REFRESH_SHA = 'd85e8ddaf7222c613bf042cf16615136eb665fd2a6cf9fa15477518f49bbe39f'
TILE_MODE = b'N-Gage tile enabled\n'
PORTS_MODE = b'Stock Menu refresh\n'
PREVIOUS_SETTINGS = '114a00bd0c79d9365f9843f500606a1686e3e389600d6c2ca90525191abe934e'
FIRST_SWITCH = 'b807566005a3f25fb41c7370bda2b76d685379e707876915ebc76967f7aceccc'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    return sha(path.read_bytes()) if path.is_file() and not path.is_symlink() else None

def checked_package():
    files = json.loads((KIT/'files.json').read_text())
    expected = {'menu.bin', 'stock-menu.bin', 'dmenu_ln.stock', 'ngage.png', 'start.sh', 'route.py', 'shortcuts.py', 'settings.py', 'manage.py'}
    if set(files) != expected or any(digest(KIT/name) != files[name] for name in expected):
        raise ValueError('Restore the N-Gage/Menu folder from the recovery archive.')
    if (files['dmenu_ln.stock'], files['menu.bin'], files['stock-menu.bin'], files['ngage.png']) != (SELECTOR_SHA, MENU_SHA, STOCK_REFRESH_SHA, ICON_SHA):
        raise ValueError('This package is for a different menu version.')
    return files

def patched_selector(original, files):
    marker = b'    MISCBIN="/mnt/vendor/bin/muos1.bin"\n'
    if sha(original) != SELECTOR_SHA or original.count(marker) != 1:
        raise ValueError('The stock startup script has changed. Check its version.')
    checks = [(STOCK_SHA, STOCK)]
    checks.extend((files[name], KIT/name) for name in ('menu.bin', 'stock-menu.bin', 'start.sh', 'route.py', 'shortcuts.py'))
    rows = '\n'.join(f'{checksum}  {path}' for checksum, path in checks)
    block = f'''    # Local N-Gage tile, valid only for the verified MU1 frontend.
    if [ -f {FLAG} ] && [ ! -e {FAILED} ] &&
       [ -x {KIT}/start.sh ] && [ -x {KIT}/menu.bin ] && [ -x {KIT}/stock-menu.bin ] && [ -x /usr/bin/python3 ] &&
       [ -f /mnt/mmc/N-Gage/settings/ports.py ] &&
       {{ grep -qxF 'Stock Menu refresh' {FLAG} ||
          {{ grep -qxF 'N-Gage tile enabled' {FLAG} && [ "$(sha256sum {ICON} 2>/dev/null | cut -d' ' -f1)" = {files['ngage.png']} ]; }}; }} &&
       /usr/bin/sha256sum --check --status <<'NGAGE_TILE_FILES'
{rows}
NGAGE_TILE_FILES
    then
        MISCBIN="{KIT}/start.sh"
    fi
'''
    return original.replace(marker, marker + block.encode('ascii'))

def sync_dir(directory):
    fd = os.open(str(directory), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def atomic(path, data, *, expected, owner=None, mode=None):
    current = digest(path)
    if path.is_symlink() or (path.exists() and current is None) or current not in expected:
        raise ValueError('Unexpected file at '+str(path))
    if current == sha(data):
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.ngage-', delete=False) as out:
        temp = Path(out.name)
        try:
            if owner:
                os.fchown(out.fileno(), *owner)
            if mode is not None:
                os.fchmod(out.fileno(), mode)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            if digest(temp) != sha(data) or digest(path) != current:
                raise ValueError('The file changed during the update. Try again.')
            os.replace(temp, path)
            sync_dir(path.parent)
        finally:
            if temp.exists():
                temp.unlink()

def remove(path):
    if path.exists():
        path.unlink()
        sync_dir(path.parent)

def install_settings(files):
    installed = digest(SETTINGS)
    if installed == files['settings.py']:
        return
    if installed not in (PREVIOUS_SETTINGS, FIRST_SWITCH):
        raise ValueError('N-Gage Settings has changed. Check the installed version.')
    if installed == PREVIOUS_SETTINGS:
        atomic(KIT/'settings.original.py', SETTINGS.read_bytes(), expected=(None, PREVIOUS_SETTINGS))
    atomic(SETTINGS, (KIT/'settings.py').read_bytes(), expected=(installed,))

def operation(action):
    files = checked_package()
    if action == 'prepare':
        install_settings(files)
        if not FLAG.exists():
            return operation('stock')
        return 'N-Gage Settings ready.'
    original = (KIT/'dmenu_ln.stock').read_bytes()
    patched = patched_selector(original, files)
    hook_hash = sha(patched)
    current = digest(SELECTOR)
    if action=='state':
        if (digest(STOCK)!=STOCK_SHA or not Path('/mnt/vendor/muos1.ini').is_file()
                or current not in (SELECTOR_SHA,hook_hash)):return 'unavailable'
        if current==hook_hash and digest(FLAG)==sha(TILE_MODE) and digest(ICON)==ICON_SHA and not FAILED.exists():return 'installed'
        return 'absent'
    if action == 'status':
        if digest(STOCK) != STOCK_SHA:
            return 'The new firmware needs a compatible N-Gage tile.'
        if current not in (SELECTOR_SHA, hook_hash):
            return 'The startup script changed. Check firmware compatibility.'
        if not Path('/mnt/vendor/muos1.ini').is_file():
            return 'Another system menu style is active.'
        if FAILED.exists() and FLAG.exists():
            return 'Stock Menu was selected after a launch error.'
        if digest(FLAG) == sha(TILE_MODE) and current == hook_hash and digest(ICON) == ICON_SHA:
            return 'N-Gage Menu is selected.'
        return 'Stock Menu is selected.'

    compatible = (digest(STOCK) == STOCK_SHA and current in (SELECTOR_SHA,hook_hash)
                  and Path('/mnt/vendor/muos1.ini').is_file())
    if action in ('original','stock'):
        if current not in (SELECTOR_SHA,hook_hash): raise ValueError('Unrecognized system menu selector')
        if current == hook_hash:
            info = SELECTOR.stat()
            atomic(SELECTOR, original, expected=(hook_hash,), owner=(info.st_uid, info.st_gid), mode=stat.S_IMODE(info.st_mode))
        remove(FLAG)
        if digest(ICON) == ICON_SHA:
            remove(ICON)
        return 'Stock Menu selected. Exit Settings to open it.'
    if not compatible:
        raise ValueError('The menu or startup script has changed. Check firmware compatibility.')
    subprocess.run(['/bin/bash', '-n'], input=patched, check=True)
    subprocess.run(['/bin/sh', '-n', str(KIT/'start.sh')], check=True)
    install_settings(files)
    if action == 'enable':
        if not ((SETTINGS.parent/'ports.py').is_file() and (SETTINGS.parent.parent/'ngvm_quick_library.so').is_file()):
            raise ValueError('The N-Gage emulator is missing from the card.')
        if digest(ICON) not in (None, ICON_SHA) or ICON.is_symlink():
            raise ValueError('The system theme already has its own ngage.png icon.')
        icon_stat = (ICON.parent/'ports.png').stat()
        atomic(ICON, (KIT/'ngage.png').read_bytes(), expected=(None, ICON_SHA), owner=(icon_stat.st_uid, icon_stat.st_gid), mode=0o644)

    info = SELECTOR.stat()
    atomic(SELECTOR, patched, expected=(SELECTOR_SHA, hook_hash),
           owner=(info.st_uid, info.st_gid), mode=stat.S_IMODE(info.st_mode))
    remove(FAILED)
    atomic(FLAG, TILE_MODE, expected=(None,sha(TILE_MODE),sha(PORTS_MODE)))
    return 'N-Gage Menu enabled. Exit Settings to open it.'

if __name__ == '__main__':
    import fcntl

    if len(sys.argv) != 2 or sys.argv[1] not in ('prepare', 'enable', 'stock', 'status', 'state', 'original'):
        raise SystemExit('manage.py prepare | enable | stock | status | original')
    try:
        with open('/tmp/ngage-menu.manage.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            print(operation(sys.argv[1]))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
