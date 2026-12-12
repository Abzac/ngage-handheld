import ctypes as c
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

stage=Path(__file__).resolve().parent
if len(sys.argv) != 2 or sys.argv[1] not in ('pre', 'late', 'noc'):
    raise SystemExit('Usage: record.py {pre|late|noc}')
mode=sys.argv[1]
os.environ['NGVM_WARM_BOOT']='record-'+mode
os.environ['NGVM_GUEST_SPANS']='1'
os.environ['NGVM_GAME_MIPS']='42'
# A neutral snapshot must start with the recorder's own empty C: drive.
os.environ.pop('NGVM_C_ROOT', None)
os.environ.pop('NGVM_STAGE1_TRIAL', None)
core=c.CDLL(str(stage/'ngvm_cards.so'))
core.machine_open.argtypes=[c.c_char_p]*3
core.machine_open.restype=c.c_bool
core.machine_frame.argtypes=[c.c_uint16,c.POINTER(c.c_uint16),c.POINTER(c.c_uint32),c.POINTER(c.c_uint32)]
core.machine_frame.restype=c.c_bool
core.machine_close.argtypes=[]
core.machine_close.restype=None
pixels=(c.c_uint16*(176*208))()
samples=(c.c_uint32*16384)()
hdr=(c.c_uint32*3)()
snapshot = stage / (mode + '.gz')
try:
    previous = snapshot.stat()
except FileNotFoundError:
    previous = None

# While recording, NGVM skips the card payload. It still probes for a .keys
# sidecar and a saved C: image. Give both probes unused paths in a private directory.
with TemporaryDirectory(prefix='ngvm-capture-') as scratch:
    empty = Path(scratch)
    if not core.machine_open(os.fsencode(stage), os.fsencode(empty/'card'), os.fsencode(empty/'C.sav')):
        raise SystemExit('NGVM could not start to record the boot snapshot.')
    try:
        for frame in range(1800):
            if not core.machine_frame(0, pixels, samples, hdr):
                break
        else:
            raise SystemExit('NGVM did not reach the snapshot point within 30 guest seconds.')
    finally:
        core.machine_close()

# The core publishes a completed snapshot by renaming a freshly written file.
try:
    current = snapshot.stat()
except FileNotFoundError:
    raise SystemExit(f'NGVM stopped without creating {snapshot.name}.') from None
if previous is not None and os.path.samestat(previous, current):
    raise SystemExit(f'NGVM stopped without replacing {snapshot.name}.')
