import ctypes as c
import os
from pathlib import Path
import sys
stage=Path(__file__).resolve().parent
mode=sys.argv[1]
os.environ['NGVM_WARM_BOOT']='record-'+mode
os.environ['NGVM_GUEST_SPANS']='1'
os.environ['NGVM_GAME_MIPS']='42'
core=c.CDLL(str(stage/'ngvm_cards.so'))
core.machine_open.argtypes=[c.c_char_p]*3
core.machine_open.restype=c.c_bool
core.machine_frame.argtypes=[c.c_uint16,c.POINTER(c.c_uint16),c.POINTER(c.c_uint32),c.POINTER(c.c_uint32)]
core.machine_frame.restype=c.c_bool
pixels=(c.c_uint16*(176*208))()
samples=(c.c_uint32*16384)()
hdr=(c.c_uint32*3)()
cards = sorted((stage.parent.parent/'Roms'/'N-Gage').glob('*'))
card = next((p for p in cards if p.is_file() and p.suffix.lower()=='.mmc'), None)
if card is None:
    raise SystemExit('Add an MMC game before creating a boot snapshot.')
assert core.machine_open(os.fsencode(stage),os.fsencode(card),os.fsencode(stage/'unused-in-capture.sav'))
for frame in range(1800):
    if not core.machine_frame(0,pixels,samples,hdr): break
else:
    print('services did not settle within 30 guest seconds',flush=True)
    sys.exit(2)
core.machine_close()
assert (stage/(mode+'.gz')).is_file()
