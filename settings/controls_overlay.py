"""Use RetroArch's native keyboard-overlay slot for a paused, full-screen game guide."""
import fcntl
import os
from pathlib import Path
import re
import select
import struct
import subprocess
import sys
import tempfile
import time
from PIL import Image
from controls_sheet import make_pages

EVENT=struct.Struct('@llHHi')
MENU,START,BACK=312,311,305
PREFERRED=('input_overlay','input_overlay_enable','video_shader_enable')

def values(text):
    return dict(re.findall(r'^([a-z0-9_]+)\s*=\s*"([^"]*)"\s*$',text,re.M))

def with_values(text,settings):
    lines=[line for line in text.splitlines() if line.split('=',1)[0].strip() not in settings]
    return '\n'.join(lines+[f'{k} = "{v}"' for k,v in settings.items()])+'\n'

def guide_config(base,folder):
    original=values(base)
    help_cfg=folder/'keys.cfg'
    options={'input_osk_overlay':str(help_cfg),'input_osk_overlay_opacity':'1.0',
             'input_osk_overlay_auto_scale':'false',
             'input_menu_toggle_btn':'nul','input_enable_hotkey_btn':'8','input_hotkey_block_delay':'0',
             'stdin_cmd_enable':'true'}
    if original.get('input_overlay_enable')=='false':
        Image.new('RGBA',(8,8),(0,0,0,0)).save(folder/'clear.png')
        (folder/'clear.cfg').write_text('overlays = 1\noverlay0_overlay = "clear.png"\noverlay0_full_screen = true\noverlay0_descs = 0\n')
        options.update(input_overlay=str(folder/'clear.cfg'),input_overlay_enable='true')
    return with_values(base,options)

def preserve_display(base,runtime,folder):
    current=values(base.read_text())
    final=values(runtime.read_text())
    # A transparent normal overlay lets the guide work with the game bezel switched off.
    # Keep that temporary overlay out of the user's saved bezel selection.
    chosen=final.get('input_overlay','').removeprefix('~')
    if chosen==str(folder/'clear.cfg'):
        final['input_overlay_enable']='false'
        final['input_overlay']=current.get('input_overlay','')
    changes={k:final[k] for k in PREFERRED if k in final and final[k]!=current.get(k)}
    if changes:
        with tempfile.NamedTemporaryFile('w',dir=base.parent,delete=False) as t:
            t.write(with_values(base.read_text(),changes))
        os.replace(t.name,base)

def controller(pad,child,pages):
    def command(name):
        child.stdin.write((name+'\n').encode('ascii'))
        child.stdin.flush()
    def toggle(opening):
        # Both hotkeys are processed by RetroArch, including its normal audio pause.
        command('OSK\nPAUSE_TOGGLE')
        print('N-Gage controls '+('opened' if opening else 'closed'),flush=True)
    opened=menu_down=start_down=chord=closing=back_down=False
    axis=0
    while child.poll() is None:
        if not select.select([pad],[],[],0.5)[0]:
            continue
        data=os.read(pad,EVENT.size*48)
        if not data:
            break
        for _,_,kind,code,value in EVENT.iter_unpack(data):
            if kind==1 and code in (MENU,START):
                if value not in (0,1):
                    continue
                if code==MENU:
                    was_menu=menu_down
                    menu_down=bool(value)
                else:
                    was_menu=False
                    start_down=bool(value)
                if menu_down and start_down and not chord:
                    chord=True
                    closing=opened
                    back_down=False
                    axis=0
                    if not closing:
                        toggle(True)
                        opened=True
                if chord:
                    if not menu_down and not start_down:
                        # Do not release the pause while Start is still down.
                        if closing:
                            toggle(False)
                            opened=False
                        chord=closing=False
                elif code==MENU and was_menu and not value:
                    if opened:
                        toggle(False)
                        opened=False
                    else:
                        command('MENU_TOGGLE')
            elif opened and kind==1 and code==BACK:
                if value==1:
                    back_down=True
                elif value==0 and back_down:
                    back_down=False
                    toggle(False)
                    opened=False
            elif opened and kind==3 and code==16:
                if value and not axis and pages>1:
                    steps=1 if value>0 else pages-1
                    for i in range(steps):
                        if i:time.sleep(.12)
                        command('OVERLAY_NEXT')
                axis=value

def main(profile,cmd):
    base=Path(cmd[cmd.index('-c')+1])
    with tempfile.TemporaryDirectory(prefix='ngage-controls-',dir='/dev/shm') as tmp:
        folder=Path(tmp)
        try:
            core=Path(cmd[cmd.index('-L')+1])
            pages=make_pages(profile,folder,title=Path(cmd[-1]).stem,
                             digit_layer=core.name.endswith('_library.so'))
            runtime=folder/'play.cfg'
            runtime.write_text(guide_config(base.read_text(),folder))
            pad=os.open('/dev/input/event1',os.O_RDONLY|os.O_NONBLOCK)
            name=bytearray(128)
            fcntl.ioctl(pad,0x80804506,name,True)
            if name.split(b'\0')[0]!=b'ANBERNIC-keys':raise OSError('SP pad not found')
        except (OSError,ValueError) as err:
            print('Game guide unavailable:',err,file=sys.stderr,flush=True)
            return subprocess.call(cmd)
        command=list(cmd)
        command[cmd.index('-c')+1]=str(runtime)
        try:
            with subprocess.Popen(command,stdin=subprocess.PIPE) as child:
                try:
                    controller(pad,child,pages)
                except BrokenPipeError:
                    pass
                result=child.wait()
            preserve_display(base,runtime,folder)
            return result
        finally:
            os.close(pad)

if __name__=='__main__':
    raise SystemExit(main(Path(sys.argv[1]),sys.argv[2:]))
