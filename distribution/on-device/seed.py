"""Initialize the libretro system directory using the firmware supplied by the owner."""
import ctypes as C
import os
import sys

library = C.CDLL(sys.argv[1])
directory = os.fsencode(sys.argv[2])
@C.CFUNCTYPE(C.c_bool,C.c_uint,C.c_void_p)
def environment(command, data):
    if command != 9:  # RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY
        return False
    C.cast(data,C.POINTER(C.c_char_p))[0] = directory
    return True
library.retro_set_environment.argtypes=[type(environment)]
library.retro_set_environment(environment)
library.retro_init()
os._exit(0)
