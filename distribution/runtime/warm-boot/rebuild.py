"""Rebuild neutral snapshots without opening any game's save or card image."""
from pathlib import Path
import argparse
import fcntl
import gzip
import hashlib
import json
import os
import re
import subprocess
import time
import zlib

stage=Path(__file__).resolve().parent
root=stage.parent
assert root==Path('/mnt/mmc/N-Gage') and (root/'.ngvm-test').is_file()
parser=argparse.ArgumentParser()
parser.add_argument('--ensure',action='store_true')
opts=parser.parse_args()
header = stage / 'warm_id.h'
try:
    definition = header.read_bytes()
except OSError as exc:
    raise SystemExit(f'Cannot read {header}: {exc.strerror}. Restore warm_id.h from the matching NGVM build.') from exc
match = re.search(rb'^[ \t]*#[ \t]*define[ \t]+WARM_BUILD_ID[ \t]+"([0-9a-f]{64})"[ \t]*(?://|/\*|\r?$)',
                  definition, re.MULTILINE)
if match is None:
    raise SystemExit(f'Invalid WARM_BUILD_ID in {header}. Restore warm_id.h from the matching NGVM build.')
identity = match.group(1) + b'\0'
def valid(name,kind):
    try:
        with gzip.open(stage/(name+'.gz'),'rb') as f:
            head=f.read(72)
            if head[:65]!=identity or int.from_bytes(head[68:72],'little')!=kind:return False
            while f.read(1024*1024): pass
        return True
    except (OSError,EOFError,zlib.error):return False
names=[('pre',1),('late',2)]
manifest=stage/'neutral-snapshots.json'
def stamps():
    return {'build':identity[:-1].decode(),**{n:hashlib.sha256((stage/(n+'.gz')).read_bytes()).hexdigest()
            for n,k in names if (stage/(n+'.gz')).is_file()}}
with (stage/'snapshot-build.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX)
    if opts.ensure and manifest.is_file():
        try:
            current=stamps()
            if len(current)==3 and json.loads(manifest.read_text())==current:raise SystemExit(0)
        except (OSError,ValueError):pass
    for p in Path('/proc').glob('[0-9]*/cmdline'):
        try: args=p.read_bytes().split(b'\0')
        except (OSError,PermissionError):continue
        if os.fsencode(stage/'ngvm_cards.so') in args:raise SystemExit('Close the test game first.')
    env=dict(os.environ,LD_LIBRARY_PATH=str(root/'a53-poll-hit'),ROAD_SHORT_POLL='1',
             ROAD_KNOWN_HIT='1',NGVM_BLOCK_BUDGET='1')
    for name,kind in names:
        if not opts.ensure or not valid(name,kind):
            subprocess.run(['python3',str(stage/'record.py'),name],env=env,check=True)
            assert valid(name,kind)
    temp=manifest.with_suffix('.pending')
    temp.write_text(json.dumps(stamps()))
    temp.replace(manifest)
    if not opts.ensure:
        archive=stage/'previous-cache'/time.strftime('%Y%m%d-%H%M%S')
        for cached in stage.glob('cache-*.mmc.sav.gz'):
            if cached.is_file():
                archive.mkdir(exist_ok=True,parents=True)
                cached.replace(archive/cached.name)
        saves=root.parent/'saves_RA/Roms/N-Gage'
        for cached in saves.glob('*/NGVM-boot-v1.gz'):
            if cached.is_file() and not cached.is_symlink() and not cached.parent.is_symlink():
                target=archive/'folders'/cached.parent.name
                target.mkdir(exist_ok=True,parents=True)
                cached.replace(target/cached.name)
    print('The neutral Nokia is ready.',flush=True)
