"""Use the private emulator for a native N-Gage selection in the firmware's queued command."""
import os
from pathlib import Path
import shlex
import stat
import tempfile

LIBRARY = Path('/mnt/mmc/Roms/N-Gage')
LAUNCHER = '/mnt/mmc/N-Gage-PoC/settings/ports.py'
VENDOR = '/mnt/mod/ctrl/RA_launch.sh'

def selected_engine(card, choices):
    # MU1 saves the native Y choice in a newline-terminated record. The
    # fixed-size file can contain padding after the final newline.
    prefix = b'N-Gage:' + os.fsencode(card.name) + b':'
    try:
        rows = choices.read_bytes().split(b'\n')[:-1]
    except FileNotFoundError:
        return 'ngvm'
    for row in reversed(rows):
        if row.startswith(prefix):
            fields = row[len(prefix):].rstrip(b'\r').split(b':')
            if len(fields) == 3 and fields[-1] in (b'0', b'1'):
                return 'eka2l1' if fields[-1] == b'1' else 'ngvm'
    return 'ngvm'

def redirect(data, choices=Path('/mnt/data/misc/.setcore')):
    if b'/mnt/mmc/Roms/N-Gage/' not in data:
        return None
    try:
        lines = [shlex.split(line) for line in os.fsdecode(data).splitlines() if line.strip()]
    except ValueError:
        return None
    if len(lines) != 2 or lines[0] != ['cd', '/mnt/vendor/deep/retro/']:
        return None
    cmd = lines[1]
    engines = {'ngvm_quick.so':'ngvm','NGVM_libretro.so':'ngvm','EKA2L1_libretro.so':'eka2l1','(null)':None}
    if len(cmd) != 3 or cmd[0] != VENDOR or cmd[1] not in engines:
        return None
    card = Path(cmd[2])
    if card.parent != LIBRARY or not (card.is_dir() or card.suffix.lower() == '.mmc'):
        return None
    args = ['exec','/usr/bin/python3',LAUNCHER,str(card)]
    engine = engines[cmd[1]] or selected_engine(card, choices)
    if engine != 'ngvm':
        args.append(engine)
    return os.fsencode(shlex.join(args)+'\n')

def route(path):
    if path.is_symlink() or not path.is_file():
        return
    before = path.read_bytes()
    after = redirect(before)
    if after is None:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.ngage-next-', delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(after)
            stream.flush()
            os.fchmod(stream.fileno(), stat.S_IMODE(path.stat().st_mode))
            if path.read_bytes() == before:
                os.replace(temp, path)
        finally:
            if temp.exists():
                temp.unlink()

if __name__ == '__main__':
    route(Path('/tmp/.next'))
