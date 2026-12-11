"""Install or remove the native N-Gage tile on a recognized Stock OS MOD frontend."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

from shortcuts import switch

KIT = Path('/mnt/mmc/N-Gage-Menu')
STOCK = Path('/mnt/vendor/bin/muos1.bin')
SELECTOR = Path('/mnt/vendor/ctrl/dmenu_ln')
ICON = Path('/mnt/vendor/res1/retro/lcd/ngage.png')
SETTINGS = Path('/mnt/mmc/N-Gage-PoC/settings/menu.py')
FLAG = KIT / 'enabled.flag'
FAILED = Path('/tmp/ngage-menu.use-stock')
STOCK_SHA = '0e8031a91db5cefd163c440d32c3c22f5a5161d0127636f1d8af1f832d8ed958'
SELECTOR_SHA = 'bf1db31b29195c9dc06aa88bd5a57502dbf985bb07205188ff204eeb4faaacb4'
ICON_SHA = 'd8758cb9bfeca31ffc9426dc9a9f984f428209ed15ee1581a69123697a7ec919'
MENU_SHA = '0027bb1a70a9ac5f8a77e926ba130388996ab81b4ac543452ade8a0b2aa1651b'
STOCK_REFRESH_SHA = 'a452944ef0135d125f208f36362afe0334c00a9aa85d19f8083e6bc4415f7a05'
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
        raise ValueError('Файлы комплекта повреждены. Восстанови N-Gage-Menu из архива.')
    if (files['dmenu_ln.stock'], files['menu.bin'], files['stock-menu.bin'], files['ngage.png']) != (SELECTOR_SHA, MENU_SHA, STOCK_REFRESH_SHA, ICON_SHA):
        raise ValueError('Это комплект для другой версии оболочки.')
    return files

def patched_selector(original, files):
    marker = b'    MISCBIN="/mnt/vendor/bin/muos1.bin"\n'
    if sha(original) != SELECTOR_SHA or original.count(marker) != 1:
        raise ValueError('Изменился штатный скрипт запуска. Нужна сверка версии.')
    checks = [(STOCK_SHA, STOCK)]
    checks.extend((files[name], KIT/name) for name in ('menu.bin', 'stock-menu.bin', 'start.sh', 'route.py', 'shortcuts.py'))
    rows = '\n'.join(f'{checksum}  {path}' for checksum, path in checks)
    block = f'''    # Local N-Gage tile, valid only for the verified MU1 frontend.
    if [ -f {FLAG} ] && [ ! -e {FAILED} ] &&
       [ -x {KIT}/start.sh ] && [ -x {KIT}/menu.bin ] && [ -x {KIT}/stock-menu.bin ] && [ -x /usr/bin/python3 ] &&
       [ -f /mnt/mmc/N-Gage-PoC/settings/ports.py ] &&
       {{ grep -qxF 'Stock Menu refresh' {FLAG} ||
          {{ grep -qxF 'N-Gage tile enabled' {FLAG} && [ "$(sha256sum {ICON} 2>/dev/null | cut -d' ' -f1)" = {ICON_SHA} ]; }}; }} &&
       /usr/bin/sha256sum --check --status <<'NGAGE_TILE_FILES'
{rows}
NGAGE_TILE_FILES
    then
        MISCBIN="{KIT}/start.sh"
    elif [ -d {KIT}/Saved-Ports ] && [ "$(sha256sum {KIT}/shortcuts.py 2>/dev/null | cut -d' ' -f1)" = {files['shortcuts.py']} ]; then
        /usr/bin/python3 {KIT}/shortcuts.py show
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
        raise ValueError('Другой файл по пути '+str(path))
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
                raise ValueError('Файл изменился во время записи. Повтори операцию.')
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
        raise ValueError('Версия N-Gage Settings изменилась. Нужна сверка приложения.')
    if installed == PREVIOUS_SETTINGS:
        atomic(KIT/'settings.original.py', SETTINGS.read_bytes(), expected=(None, PREVIOUS_SETTINGS))
    atomic(SETTINGS, (KIT/'settings.py').read_bytes(), expected=(installed,))

def operation(action):
    if action in ('stock', 'original'):
        remove(FLAG)
        switch(False)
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
    if action == 'status':
        if digest(STOCK) != STOCK_SHA:
            return 'Новая версия оболочки. Нужна адаптация плитки.'
        if current not in (SELECTOR_SHA, hook_hash):
            return 'Изменился скрипт запуска. Нужна сверка версии.'
        if not Path('/mnt/vendor/muos1.ini').is_file():
            return 'Выбран другой стиль системного меню.'
        if FAILED.exists() and FLAG.exists():
            return 'Запущена штатная оболочка после ошибки.'
        if digest(FLAG) == sha(TILE_MODE) and current == hook_hash and digest(ICON) == ICON_SHA:
            return 'Выбрана оболочка с плиткой N-Gage.'
        return 'Выбрана штатная оболочка.'

    compatible = (digest(STOCK) == STOCK_SHA and current in (SELECTOR_SHA,hook_hash)
                  and Path('/mnt/vendor/muos1.ini').is_file())
    if action == 'original' or (action == 'stock' and not compatible):
        if current == hook_hash:
            info = SELECTOR.stat()
            atomic(SELECTOR, original, expected=(hook_hash,), owner=(info.st_uid, info.st_gid), mode=stat.S_IMODE(info.st_mode))
        if digest(ICON) == ICON_SHA:
            remove(ICON)
        return 'Выбрана штатная оболочка. Переключение при выходе.'
    if not compatible:
        raise ValueError('Изменилась версия оболочки или скрипта запуска. Нужна сверка версии.')
    subprocess.run(['/bin/bash', '-n'], input=patched, check=True)
    subprocess.run(['/bin/sh', '-n', str(KIT/'start.sh')], check=True)
    install_settings(files)
    if action == 'enable':
        if not ((SETTINGS.parent/'ports.py').is_file() and (SETTINGS.parent.parent/'ngvm_quick_library.so').is_file()):
            raise ValueError('На карте отсутствует установленный эмулятор N-Gage.')
        if digest(ICON) not in (None, ICON_SHA) or ICON.is_symlink():
            raise ValueError('У системной темы уже есть своя иконка ngage.png.')
        icon_stat = (ICON.parent/'ports.png').stat()
        atomic(ICON, (KIT/'ngage.png').read_bytes(), expected=(None, ICON_SHA), owner=(icon_stat.st_uid, icon_stat.st_gid), mode=0o644)

    info = SELECTOR.stat()
    atomic(SELECTOR, patched, expected=(SELECTOR_SHA, hook_hash),
           owner=(info.st_uid, info.st_gid), mode=stat.S_IMODE(info.st_mode))
    remove(FAILED)
    if action == 'stock':
        if digest(ICON) == ICON_SHA:
            remove(ICON)
        atomic(FLAG, PORTS_MODE, expected=(None,sha(PORTS_MODE),sha(TILE_MODE)))
        return 'Выбрана штатная оболочка. Переключение при выходе.'
    switch(True)
    atomic(FLAG, TILE_MODE, expected=(None,sha(TILE_MODE),sha(PORTS_MODE)))
    return 'Плитка N-Gage включена. Она появится при выходе из настроек.'

if __name__ == '__main__':
    import fcntl

    if len(sys.argv) != 2 or sys.argv[1] not in ('prepare', 'enable', 'stock', 'status', 'original'):
        raise SystemExit('manage.py prepare | enable | stock | status | original')
    try:
        with open('/tmp/ngage-menu.manage.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            print(operation(sys.argv[1]))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
