"""Entry shared by the existing Ports shortcuts."""
import os
from pathlib import Path
import subprocess
import sys
from control import ROOT,GAMES,activity_lock,game_active,options
from save_layout import finish_restore,prepare_ngvm,save_root

def selected_card(selection, root=ROOT):
    library = root.parent / 'Roms' / 'N-Gage'
    choice = Path(selection)
    if choice.is_absolute():
        if choice.parent != library or choice.suffix.lower() != '.mmc':
            raise SystemExit('Expected an MMC in the N-Gage library')
        card = choice
    else:
        if selection not in GAMES:
            raise SystemExit('Unknown N-Gage shortcut')
        card = library / (selection + '.mmc')
        if not card.is_file():
            card = root / card.name
    if not card.is_file():
        raise SystemExit('Missing N-Gage card: ' + str(card))
    return card


def main(selection,engine='ngvm'):
    if engine not in ('ngvm','eka2l1'):raise SystemExit('Unknown N-Gage core')
    if not (ROOT/'.ngvm-test').is_file():raise SystemExit('Missing port assets')
    card = selected_card(selection)
    title = card.stem
    lock=activity_lock()
    if game_active():raise SystemExit('Close the current game first')
    os.set_inheritable(lock.fileno(),True)
    os.chdir(ROOT)
    pref=options()
    env=dict(os.environ,HOME=str(ROOT/'home'),XDG_CONFIG_HOME=str(ROOT/'home'),XDG_DATA_HOME=str(ROOT/'home'),
             XDG_CACHE_HOME=str(ROOT/'tmp'),TMPDIR=str(ROOT/'tmp'),NGVM_GAME_MIPS='42',
             NGVM_DYNAMIC_MIPS='1' if pref['dynamic_mips'] else '0',NGVM_BLOCK_BUDGET='1',NGVM_GUEST_SPANS='1',
             ROAD_SHORT_POLL='1',ROAD_KNOWN_HIT='1',LD_LIBRARY_PATH=str(ROOT/'a53-poll-hit'))
    for k in ('NGVM_AUDIT','NGVM_RATE_REPLAY','NGVM_STAGE1_TRIAL','NGVM_LAB_INPUT','NGVM_LAB_TIMING','NGVM_WARM_BOOT'):
        env.pop(k,None)
    candidates = (card.parent / 'Keys' / (title + '.keys'), Path(str(card) + '.keys'))
    profile = next((path for path in candidates if path.is_file()), None)
    env.pop('NGVM_CARD_KEYS', None)
    if profile is not None:
        env['NGVM_CARD_KEYS'] = str(profile)
    with (ROOT/'logs'/('play-card-'+title+'.log')).open('w',buffering=1) as log:
        if engine == 'eka2l1':
            sys.path.insert(0,str(ROOT/'eka2l1'))
            from session import play
            finish_restore(ROOT,title,'Profile')
            return play(ROOT,card,profile,env,log,saves=save_root(ROOT)/'EKA2L1')
        env.update(prepare_ngvm(card,ROOT))
        warm=ROOT/'warm-boot'
        fast_core=ROOT/'ngvm_quick.so'
        core=ROOT/'ngvm_cards.so'
        if (ROOT/'ngvm_quick_library.so').is_file():
            fast_core = ROOT/'ngvm_quick_library.so'
            core = ROOT/'ngvm_cards_library.so'
        if pref['fastboot'] and fast_core.is_file() and (warm/'rebuild.py').is_file():
            boot=subprocess.run([sys.executable,str(warm/'rebuild.py'),'--ensure'],env=env,stdout=log,stderr=log)
            if boot.returncode==0:
                core=fast_core
                env['NGVM_WARM_BOOT']='cached'
            else:print('Using cold boot after snapshot check failed.',file=log)
        preset=subprocess.check_output(['/bin/sh',str(ROOT/'appearance/session.sh')],env=env,text=True,stderr=log).strip()
        cmd=['/mnt/vendor/deep/retro/retroarch64','-v','-c',str(ROOT/'appearance/session.cfg')]
        if preset:cmd.append('--set-shader='+preset)
        cmd+=['-L',str(core),str(card)]
        guide=ROOT/'settings/controls_overlay.py'
        if guide.is_file():
            assets = warm if core == fast_core else ROOT
            guide_source = profile or (assets / 'buttons.json')
            cmd=[sys.executable,str(guide),str(guide_source),*cmd]
        lcd = ROOT/'settings/game_display.py'
        if lcd.is_file() and core.name.endswith('_library.so'):
            cmd = [sys.executable, str(lcd), *cmd]
        print(f'Ports: {title}; core={core.name}; dynamic_mips={env["NGVM_DYNAMIC_MIPS"]}; shader={preset or "off"}',file=log)
        os.dup2(log.fileno(),1);os.dup2(log.fileno(),2)
        os.execve(cmd[0],cmd,env)

if __name__=='__main__':raise SystemExit(main(*sys.argv[1:]))
