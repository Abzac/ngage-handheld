"""Give Mali a 32-bit LCD surface after SDL 1.x exits and restore the incoming mode."""
import fcntl
import os
import struct
import subprocess
import sys

fd = os.open("/dev/fb0", os.O_RDWR)
def current():
    value = bytearray(160)
    fcntl.ioctl(fd, 0x4600, value, True)
    return value

before = current()
width, height, virt_w, virt_h, _, _, bpp = struct.unpack_from("=7I", before)
assert (width, height) == (640, 480)
colors = (16, 8, 0, 8, 8, 0, 0, 8, 0, 24, 8, 0)
changed = bpp != 32 or struct.unpack_from("=12I", before, 32) != colors
command = sys.argv[1:] or ["/bin/sh", "/tmp/.next"]
if not changed and sys.argv[1:]:
    os.close(fd)
    os.execv(command[0], command)
try:
    if changed:
        mode = bytearray(before)
        struct.pack_into("=4I", mode, 16, 0, 0, 32, 0)
        struct.pack_into("=12I", mode, 32, *colors)
        struct.pack_into("=I", mode, 84, 0)
        fcntl.ioctl(fd, 0x4601, mode, True)
    active = current()
    print("Game LCD mode, before/active:", bpp, struct.unpack_from("=7I", active),
          struct.unpack_from("=12I", active, 32), flush=True)
    result = subprocess.run(command)
finally:
    if changed:
        fcntl.ioctl(fd, 0x4601, before, True)
    os.close(fd)
sys.exit(result.returncode)
