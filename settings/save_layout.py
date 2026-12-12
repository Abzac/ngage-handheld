"""Persistent N-Gage volumes on TF-1. All mutating callers hold activity.lock."""
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import time

VOLUMES={'C':'Shared','E':'NGVM','Profile':'EKA2L1'}

def save_root(runtime):
    return runtime.parent/'saves_RA'/'Roms'/'N-Gage'

def safe_title(title):
    if not title or title in ('.','..') or any(c in title for c in ('/','\\','\x00')):
        raise ValueError('Invalid card name')
    return title

def data_path(runtime,title,kind):
    title=safe_title(title)
    if kind=='C': return save_root(runtime)/title/'C'
    if kind=='E': return save_root(runtime)/title/'NGVM-E'
    return save_root(runtime)/VOLUMES[kind]/title

def game_list(runtime,engine,known):
    import sys
    sys.path.insert(0,str(runtime/'library'))
    from library_scan import discover,title
    cards={title(p) for p in discover(runtime.parent/'Roms'/'N-Gage')}
    base=save_root(runtime)/engine
    if base.is_dir():
        cards.update(p.name for p in base.iterdir() if p.is_dir() and not p.name.startswith('.'))
    return {t:known.get(t,t) for t in sorted(cards,key=str.casefold)}

def copies(runtime,title,kind):
    folder=save_root(runtime)/'Backups'/VOLUMES[kind]/safe_title(title)/kind
    if not folder.is_dir(): return []
    return sorted((p for p in folder.iterdir() if re.fullmatch(r'\d{8}-\d{6}-\d{9}-(reset|restore)(\.sav)?',p.name)),reverse=True)

def backup_name(runtime,title,kind,reason):
    folder=save_root(runtime)/'Backups'/VOLUMES[kind]/safe_title(title)/kind
    folder.mkdir(parents=True,exist_ok=True)
    name=datetime.now().strftime('%Y%m%d-%H%M%S')+f'-{time.time_ns()%10**9:09d}-{reason}'
    path=folder/name
    if path.exists(): raise FileExistsError(path)
    return path

def has_data(runtime,title,kind):
    path=data_path(runtime,title,kind)
    if not path.is_dir(): return False
    return any(path.glob('*.delta')) if kind=='E' else any(path.iterdir())

def finish_restore(runtime,title,kind):
    target=data_path(runtime,title,kind)
    ready=target.parent/('.'+target.name+'.ngage-restore-ready')
    if ready.exists():
        if target.exists(): target.rename(backup_name(runtime,title,kind,'restore'))
        ready.rename(target)

def change(runtime,title,kind,restore=None):
    target=data_path(runtime,title,kind)
    finish_restore(runtime,title,kind)
    if restore is None:
        if not has_data(runtime,title,kind): raise ValueError('No save on this drive')
        target.rename(backup_name(runtime,title,kind,'reset'))
    else:
        if restore not in copies(runtime,title,kind): raise ValueError('Unknown backup')
        target.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent,prefix='.ngage-restore-') as tmp:
            copy=Path(tmp)/'volume'
            if restore.is_dir(): shutil.copytree(restore,copy)
            else: shutil.copyfile(restore,copy)
            os.sync()
            copy.rename(target.parent/('.'+target.name+'.ngage-restore-ready'))
        finish_restore(runtime,title,kind)
    os.sync()

def prepare_ngvm(card,runtime):
    for kind in ('C','E'): finish_restore(runtime,card.stem,kind)
    c=data_path(runtime,card.stem,'C')
    e=data_path(runtime,card.stem,'E')
    c.mkdir(parents=True,exist_ok=True)
    e.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256()
    with card.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): digest.update(block)
    return {'NGVM_C_ROOT':str(c),'NGVM_E_DELTA':str(e/(digest.hexdigest()+'.delta'))}
