"""Launch either form of a library entry with the same per-game C: folder."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from library_scan import title


def image_digest(card):
    digest = hashlib.sha256()
    with card.open('rb') as f:
        for data in iter(lambda: f.read(262144), b''):
            digest.update(data)
    return digest.hexdigest()


def play(root, game, profile, env, log, engine, fastboot):
    from save_layout import finish_restore
    name = title(game)
    shared = root.parent/'saves_RA/Roms/N-Gage'/name
    finish_restore(root, name, 'C')
    (shared/'C').mkdir(parents=True, exist_ok=True)
    if engine == 'eka2l1':
        sys.path.insert(0, str(root/'eka2l1'))
        from session import play as eka
        if game.is_file():
            finish_restore(root, name, 'Profile')
        return eka(root, game, profile, env, log, shared=shared)
    modules = Path(__file__).resolve().parent
    env = dict(env, NGVM_C_ROOT=str(shared/'C'), NGVM_HOSTFS_MODULES=str(modules),
               NGVM_ASSET_DIR=str(root/'warm-boot'))
    candidate = modules/'folder_paged_library.so'
    choice = env.get('NGVM_PAGED_CARD')
    paged = game.is_dir() and (choice == '1' if choice is not None else candidate.is_file())
    core = modules/('folder_paged_library.so' if paged else 'folder_library.so')
    if paged and not core.is_file():
        raise FileNotFoundError('The optional on-demand NGVM core is missing: '+str(core))
    for key in ('NGVM_SAVE_FILE', 'NGAGE_FAT_PLAN', 'NGVM_E_DELTA', 'NGVM_E_DELTA_DIR', 'NGVM_WARM_BOOT'):
        env.pop(key, None)
    if paged:
        env['NGVM_PAGED_CARD'] = '1'
    else:
        env.pop('NGVM_PAGED_CARD', None)
    with tempfile.TemporaryDirectory(dir='/dev/shm',prefix='ngage-library-') as name_tmp:
        tmp = Path(name_tmp)
        finish_restore(root, name, 'E')
        delta_dir = shared/'NGVM-E'
        if game.is_dir():
            from extents import write_plan
            plan = tmp/'extents'
            content, digest = write_plan(game, plan, hash_card=not paged)
            env['NGAGE_FAT_PLAN'] = str(plan)
        else:
            content, digest = game, image_digest(game)
        delta_dir.mkdir(parents=True, exist_ok=True)
        if paged:
            env['NGVM_E_DELTA_DIR'] = str(delta_dir)
        else:
            env['NGVM_E_DELTA'] = str(delta_dir/(digest+'.delta'))
        if fastboot:
            # The core checks the pre-C snapshot against the guest build and
            # cold-boots if it is absent. No game-specific C: cache is needed.
            env['NGVM_WARM_BOOT'] = 'cached'
        preset = subprocess.check_output(['/bin/sh', str(root/'appearance/session.sh')],
                                         env=env, text=True, stderr=log).strip()
        cmd = ['/mnt/vendor/deep/retro/retroarch64', '-v', '-c', str(root/'appearance/session.cfg')]
        if preset:
            cmd.append('--set-shader='+preset)
        cmd += ['-L', str(core), str(content)]
        cmd = [sys.executable, str(root/'settings/controls_overlay.py'),
               str(profile or root/'buttons.json'), *cmd]
        cmd = [sys.executable, str(root/'settings/game_display.py'), *cmd]
        print('NGVM game', game, 'C:', shared/'C', 'core:', core.name, file=log, flush=True)
        return subprocess.call(cmd, cwd=tmp, env=env, stdout=log, stderr=log)
