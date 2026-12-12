"""Fit the original SP frame and the 176 x 208 phone LCD to the active output."""
import os
import json
import hashlib
from pathlib import Path
import re
import struct
import sys


def display_size():
    override = os.environ.get('NGAGE_DISPLAY_SIZE')
    if override is not None:
        match = re.fullmatch(r'([1-9][0-9]*)[xX]([1-9][0-9]*)', override)
        if not match:
            raise ValueError('NGAGE_DISPLAY_SIZE must be WIDTHxHEIGHT in pixels')
        return int(match[1]), int(match[2])

    try:
        import fcntl
        with open('/dev/fb0', 'rb', buffering=0) as fb:
            mode = bytearray(160)
            fcntl.ioctl(fb, 0x4600, mode)
            width, height = struct.unpack_from('=II', mode)
            if width and height:
                return width, height
    except (ImportError, OSError):
        pass

    import ctypes
    import sdl2
    if sdl2.SDL_InitSubSystem(sdl2.SDL_INIT_VIDEO) == 0:
        try:
            mode = sdl2.SDL_DisplayMode()
            if sdl2.SDL_GetCurrentDisplayMode(0, ctypes.byref(mode)) == 0 and mode.w > 0 and mode.h > 0:
                return mode.w, mode.h
        finally:
            sdl2.SDL_QuitSubSystem(sdl2.SDL_INIT_VIDEO)
    raise RuntimeError('Cannot read the active display size. Set NGAGE_DISPLAY_SIZE=WIDTHxHEIGHT.')


def preferences(path):
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    manual = saved.get('manual')
    if type(manual) not in (int, float) or not 1 <= manual <= 65535 or manual * 2 % 1:
        manual = 2
    return {'selection': 'manual' if saved.get('selection') == 'manual' else 'auto',
            'automatic': 'fit' if saved.get('automatic') == 'fit' else 'integer', 'manual': manual}


def manual_limit(width, height):
    return min(width * 2 // 176, height * 2 // 208) / 2


REFERENCE_ART = {
    'Classic': 'd147db1e10417293fd9e45816667d3a5840818b77b4eedfabe12cceb7e625ac1',
    'QD-Copper': 'e96b12c7de180a37e30775523515d7bd3cf0d4069dfaa4017c4b880b18931027',
    'QD-Silver': '64c2078eaa71aed6905af63e9c82fd13653756be26fd6f873451f082f7223cc8',
}

def frame_for_viewport(frames, preset, game_width):
    if preset.stem not in REFERENCE_ART or preset.parent not in (frames, frames/'hd'):
        return preset
    regular=frames/preset.name
    hd=frames/'hd'/preset.name
    if not regular.is_file():
        return preset
    if game_width<=352 or not hd.is_file() or not hd.with_suffix('.png').is_file():
        return regular
    # A user can replace the artwork or edit the preset in place.
    image=regular.with_suffix('.png')
    if image.is_file() and regular.read_bytes()==hd.read_bytes() and hashlib.sha256(image.read_bytes()).hexdigest()==REFERENCE_ART[preset.stem]:
        return hd
    return regular


def video_settings(width, height, mode='integer', manual=2):
    # All four frames have a centered 352 x 416 opening in a 640 x 480 drawing.
    if mode == 'integer':
        multiple = min(width // 176, height // 208)
        game_scale = multiple or min(width / 176, height / 208)
        scale = game_scale / 2
    elif mode == 'fit':
        scale = min(width / 640, height / 480)
    elif mode == 'manual':
        limit = manual_limit(width, height)
        game_scale = min(manual, limit) if limit >= 1 else min(width / 176, height / 208)
        scale = game_scale / 2
    else:
        raise ValueError('NGAGE_SCALE_MODE must be integer, fit or manual')
    frame_x, frame_y = 640 * scale / width, 480 * scale / height
    settings = {
        'video_fullscreen_x': width, 'video_fullscreen_y': height,
        'video_scale_integer': 'false', 'aspect_ratio_index': 23,
        # RetroArch 1.22 positions a custom viewport relative to its centered position.
        'custom_viewport_x': 0, 'custom_viewport_y': 0,
        'video_viewport_bias_x': 0.5, 'video_viewport_bias_y': 0.5,
        'custom_viewport_width': max(1, round(352 * scale)),
        'custom_viewport_height': max(1, round(416 * scale)),
    }
    # Full-screen image presets include older, unlabelled 4:3 artwork. Apply
    # RetroArch's centered overlay transform so switching presets also fits live.
    landscape = width > height
    orientation = 'landscape' if landscape else 'portrait'
    base, other = (frame_y, frame_x) if landscape else (frame_x, frame_y)
    settings['input_overlay_scale_' + orientation] = base
    settings['input_overlay_aspect_adjust_' + orientation] = other / base - 1 if other >= base else 1 - base / other
    return settings


if __name__ == '__main__':
    try:
        prefs = preferences(Path(__file__).with_name('scaling.json'))
        selected = prefs['automatic'] if prefs['selection'] == 'auto' else 'manual'
        mode = os.environ.get('NGAGE_SCALE_MODE', selected)
        options = video_settings(*display_size(), mode, prefs['manual'])
        if len(sys.argv)==3:
            options['input_overlay']=frame_for_viewport(Path(sys.argv[1]),Path(sys.argv[2]),options['custom_viewport_width'])
        for key, value in options.items():
            print(f'{key} = "{value}"')
    except (ImportError, RuntimeError, ValueError) as error:
        sys.exit(str(error))
