"""Settings and private C: volumes for the N-Gage port."""
import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import save_layout

ROOT = Path(__file__).resolve().parent.parent
GAMES = {
    'Asphalt Urban GT': 'Asphalt Urban GT',
    'Asphalt Urban GT 2': 'Asphalt Urban GT 2',
    'Pandemonium': 'Pandemonium!',
    'Pathway To Glory': 'Pathway to Glory',
    'Puzzle Bobble VS': 'Puzzle Bobble VS',
    'Requiem Of Hell': 'Requiem of Hell',
    'SonicN': 'SonicN',
    'Splinter Cell - Chaos Theory': 'Splinter Cell: Chaos Theory',
    'Tony Hawks Pro Skater': 'Tony Hawk’s Pro Skater',
}
DEFAULT = {'fastboot': True, 'dynamic_mips': True}

def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)

def options(root=ROOT):
    try:
        saved = json.loads((root/'settings/options.json').read_text())
    except (FileNotFoundError, ValueError):
        saved = {}
    return {k: saved[k] if isinstance(saved,dict) and type(saved.get(k)) is bool else v for k,v in DEFAULT.items()}

def set_option(key, value, root=ROOT):
    if key not in DEFAULT or type(value) is not bool:
        raise ValueError('Недопустимая настройка')
    current = options(root)
    current[key] = value
    atomic_write(root/'settings/options.json', json.dumps(current,indent=2)+'\n')

def config_value(path,key):
    try:
        lines = path.read_text().splitlines()
    except FileNotFoundError:
        return None
    for line in lines:
        name,sep,value = line.partition('=')
        if sep and name.strip()==key:
            return value.strip().strip('"')
    return None

def update_value(path,key,value,initial=''):
    text = path.read_text() if path.exists() else initial
    lines = text.splitlines()
    entry = f'{key} = "{value}"'
    found = False
    result = []
    for line in lines:
        name,sep,_ = line.partition('=')
        if sep and name.strip()==key:
            if not found: result.append(entry)
            found = True
        else:
            result.append(line)
    if not found: result.append(entry)
    atomic_write(path,'\n'.join(result)+'\n')

def presets(root):
    return [root/'home/NGVM/NGVM.glslp',root/'appearance/shaders/presets/NGVM/NGVM.glslp',
            root/'home/retroarch/config/NGVM/NGVM.glslp']

def visual(root=ROOT):
    enabled = config_value(root/'appearance/session.cfg','video_shader_enable')!='false'
    for path in presets(root):
        val = config_value(path,'NGAGE_SOFTNESS')
        if val and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',val) and 0 <= float(val) <= 100:
            return enabled,round(float(val))
    return enabled,85

def set_shader(on,root=ROOT):
    update_value(root/'appearance/session.cfg','video_shader_enable','true' if on else 'false')

def set_softness(value,root=ROOT):
    if not isinstance(value,int) or not 0<=value<=100: raise ValueError('Недопустимая мягкость')
    paths = presets(root)
    target = next((p for p in paths if p.is_file()),paths[0])
    ref = os.path.relpath(root/'appearance/shaders/N-Gage-Soft.glslp',target.parent)
    update_value(target,'NGAGE_SOFTNESS',f'{value:.6f}',f'#reference "{ref}"\n')

def activity_lock(root=ROOT):
    lock = (root/'settings/activity.lock').open('a')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise ValueError('Сначала закрой игру N-Gage') from None
    return lock

def game_active():
    p=subprocess.run(['pgrep','-x','retroarch(64)?'],stdout=subprocess.DEVNULL)
    if p.returncode not in (0,1): raise OSError('Не удалось проверить работающие игры')
    return p.returncode==0

def volume(title,root=ROOT):
    return save_layout.data_path(root,title,'C')

def backup_dir(title,root):
    return save_layout.save_root(root)/'Backups'/'NGVM'/save_layout.safe_title(title)/'C'

def backups(title,root=ROOT):
    folder=backup_dir(title,root)
    return sorted((p for p in folder.glob('*.sav') if re.fullmatch(r'\d{8}-\d{6}-\d{9}-(reset|restore)\.sav',p.name)),
                  reverse=True)

def new_backup(title,reason,root):
    ns=time.time_ns()
    stamp=datetime.datetime.fromtimestamp(ns//10**9).strftime('%Y%m%d-%H%M%S')
    folder=backup_dir(title,root)
    folder.mkdir(parents=True,exist_ok=True)
    dest=folder/f'{stamp}-{ns%10**9:09d}-{reason}.sav'
    if dest.exists():raise FileExistsError(dest)
    return dest

def copy_atomic(source,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as dest:
        temp=Path(dest.name)
        try:
            with source.open('rb') as src:shutil.copyfileobj(src,dest)
            dest.flush()
            os.fsync(dest.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:temp.replace(path)
    finally:temp.unlink(missing_ok=True)

def change_volume(title,restore=None,root=ROOT):
    with activity_lock(root):
        if game_active():raise ValueError('Сначала закрой игру')
        disk=volume(title,root)
        if restore is None:
            if not disk.is_file():raise ValueError('У этой игры уже чистый диск')
            disk.rename(new_backup(title,'reset',root))
        else:
            if restore not in backups(title,root):raise ValueError('Копия не найдена')
            if disk.exists():copy_atomic(disk,new_backup(title,'restore',root))
            copy_atomic(restore,disk)
