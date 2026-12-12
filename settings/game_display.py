"""Give Mali a 32-bit LCD surface after SDL 1.x exits and restore the incoming mode."""
import fcntl
import os
from pathlib import Path
import struct
import subprocess
import sys

command = sys.argv[1:] or ["/bin/sh", "/tmp/.next"]
compatible = Path('/proc/device-tree/compatible')
if compatible.is_file():
    board = compatible.read_bytes().lower()
    if not any(marker in board for marker in (b'allwinner', b'sun50i', b'h700')):
        os.execv(command[0], command)
try:
    fd = os.open("/dev/fb0", os.O_RDWR)
except (FileNotFoundError, PermissionError):
    os.execv(command[0], command)
def current():
    value = bytearray(160)
    fcntl.ioctl(fd, 0x4600, value, True)
    return value

try:
    before = current()
except OSError:
    os.close(fd)
    os.execv(command[0], command)
width, height, virt_w, virt_h, _, _, bpp = struct.unpack_from("=7I", before)
# Only the stock SP framebuffer needs the SDL 1.x pixel-format workaround.
if (width, height) != (640, 480):
    os.close(fd)
    os.execv(command[0], command)
colors = (16, 8, 0, 8, 8, 0, 0, 8, 0, 24, 8, 0)
changed = bpp != 32 or struct.unpack_from("=12I", before, 32) != colors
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
