"""Verify the display setup from the unpacked runtime without a physical LCD."""
import math
import json
import os
import re
import subprocess
import sys


def check_display(runtime):
    # Screen size, game at the default integer scale, game with the entire frame fitted.
    examples = [
        ((160, 144), (122, 144), (88, 104)), ((320, 240), (176, 208), (176, 208)),
        ((640, 480), (352, 416), (352, 416)), ((720, 480), (352, 416), (352, 416)),
        ((720, 720), (528, 624), (396, 468)), ((1280, 720), (528, 624), (528, 624)),
        ((1280, 960), (704, 832), (704, 832)), ((1920, 1080), (880, 1040), (792, 936)),
        ((1920, 1152), (880, 1040), (845, 998)), ((480, 640), (352, 416), (264, 312)),
        ((853, 479), (352, 416), (351, 415)), ((3440, 480), (352, 416), (352, 416)),
        ((200, 1000), (176, 208), (110, 130)),
    ]
    ui = runtime/'appearance'
    (runtime/'.ngvm-test').touch()
    state = ui/'session.cfg'
    for (width, height), integer, fit in examples:
        for mode, expected in (('integer', integer), ('fit', fit)):
            verify_mode(ui, state, width, height, mode, expected)
    prefs=runtime/'settings/scaling.json'
    for multiple, dimensions, expected in ((1,(320,240),(176,208)),(1,(1920,1080),(176,208)),
                                          (2.5,(1280,720),(440,520)),(4.5,(1920,1080),(792,936)),
                                          (5,(1920,1080),(880,1040)),(5,(640,480),(352,416)),
                                          (1,(160,144),(122,144))):
        stored=json.dumps({'selection':'manual','manual':multiple,'automatic':'fit'})
        prefs.write_text(stored)
        verify_mode(ui,state,*dimensions,None,expected)
        assert prefs.read_text()==stored
    prefs.write_text('{"selection":"auto","automatic":"fit","manual":1}')
    verify_mode(ui,state,1920,1080,None,(792,936))
    prefs.write_text('{')
    verify_mode(ui,state,640,480,None,(352,416))
    prefs.unlink()
    print('Verified automatic modes at', len(examples), 'resolutions, manual scales, display changes and preference recovery.')


def verify_mode(ui, state, width, height, mode, expected):
    env = dict(os.environ, NGAGE_DISPLAY_SIZE=f'{width}x{height}')
    env.pop('NGAGE_SCALE_MODE', None)
    if mode == 'fit':
        env['NGAGE_SCALE_MODE'] = mode
    if os.name == 'posix':
        subprocess.run(['sh', str(ui/'session.sh')], env=env, check=True, stdout=subprocess.PIPE)
        cfg = state.read_text()
    else:
        cfg = subprocess.check_output([sys.executable, str(ui.parent/'settings/display_scale.py')], env=env, text=True)
    pairs = re.findall(r'^(\w+) = "([^"]*)"', cfg, re.M)
    settings = dict(pairs)
    assert (settings['video_fullscreen_x'], settings['video_fullscreen_y']) == (str(width), str(height))
    assert (settings['custom_viewport_x'], settings['custom_viewport_y']) == ('0', '0')
    assert (settings['aspect_ratio_index'], settings['video_scale_integer']) == ('23', 'false')
    assert (int(settings['custom_viewport_width']), int(settings['custom_viewport_height'])) == expected
    orientation = 'landscape' if width > height else 'portrait'
    scale = float(settings['input_overlay_scale_'+orientation])
    adjust = float(settings['input_overlay_aspect_adjust_'+orientation])
    other = scale * (1 + adjust) if adjust >= 0 else scale / (1 - adjust)
    sx, sy = (other, scale) if width > height else (scale, other)
    assert math.isclose(width*sx/(height*sy), 4/3)
    assert abs(width*sx*352/640 - expected[0]) <= 0.5
    assert abs(height*sy*416/480 - expected[1]) <= 0.5
    for key in ('aspect_ratio_index','video_scale_integer','video_fullscreen_x','input_overlay_scale_'+orientation):
        assert sum(k == key for k, _ in pairs) == 1
