"""Build the offline player ZIP and SHA-256 list. Standard-library Python 3.9+."""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import zipfile

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parent
SETUP='Copy to TF1/N-Gage/Setup/'
CATALOG=Path(os.environ.get('NGAGE_CATALOG', PROJECT.parent/'ngage-catalog')).resolve()

def catalog_folders():
    if not (CATALOG/'game_folders.py').is_file():
        raise SystemExit('Place the pinned ngage-catalog checkout beside ngage-handheld, or set NGAGE_CATALOG. See distribution/BUILD.md.')
    sys.path.insert(0,str(CATALOG))
    from game_folders import game_folders
    return list(game_folders())

def read(path):
    data=path.read_bytes()
    if path.suffix in ('.sh','.py','.cfg','.glsl','.glslp','.js','.md','.html','.h','.json','.in','.txt'):
        return (data[3:] if data.startswith(b'\xef\xbb\xbf') else data).replace(b'\r\n',b'\n')
    return data

def zip_bytes(files, compress=()):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w') as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0))
            info.create_system=3
            mode=0o755 if name.endswith('.sh') or name.endswith('/worker') else 0o644
            info.external_attr=(0o40755 << 16 | 0x10) if name.endswith('/') else (0o100000|mode)<<16
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED if name in compress else zipfile.ZIP_STORED)
    return stream.getvalue()

def files_from(root):
    return {f.relative_to(root).as_posix():read(f) for f in root.rglob('*') if f.is_file() and '__pycache__' not in f.parts}

def build(out, cores=None):
    binaries=files_from(HERE/'prebuilt/H700')
    runtime=files_from(HERE/'runtime')
    if cores is not None:
        # Refuse partial overrides: a guest kernel and its host adapters must match.
        for name in binaries:
            binaries[name]=read(cores/name)
        for name in ('warm-boot/warm_id.h','library/folder_library.so','library/folder_paged_library.so',
                     'library/hostdrive.py','library/paged_card.py'):
            runtime[name]=read(cores/name)
    for folder in ('settings','appearance'):
        runtime.update({folder+'/'+k:v for k,v in files_from(PROJECT/folder).items()})
    runtime.pop('settings/N-Gage-Settings.sh', None)
    runtime['Play-Card.sh']=runtime['settings/Play-Card.sh']
    menu={f.name:read(f) for f in (PROJECT/'tile').iterdir() if f.suffix in ('.py','.sh')}
    menu.update(files_from(HERE/'menu'))
    if runtime.keys() & binaries.keys():
        raise ValueError('Duplicate runtime and prebuilt paths')
    folders=catalog_folders()
    profiles={'Keys/'+title+'.keys':assets['controls.keys'] for _,title,assets in folders}
    profiles.update({'Imgs/'+p.name:p.read_bytes() for p in (CATALOG/'media/import-covers').glob('*.png')})
    bundles={'runtime.zip':zip_bytes({**runtime,**binaries},binaries),'menu.zip':zip_bytes(menu),'profiles.zip':zip_bytes(profiles)}
    payload=dict(bundles)
    payload['checksums.json']=json.dumps({n:hashlib.sha256(b).hexdigest() for n,b in bundles.items()},sort_keys=True).encode()
    for name in ('installer.py','wizard.py','seed.py','library.py','gamefiles.py'):
        payload[name]=read(HERE/'on-device'/name)
    tree=ast.parse(menu['manage.py'])
    hashes={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ('STOCK_SHA','SELECTOR_SHA')}
    payload['tile_hashes.py']=''.join(f'{k}={v!r}\n' for k,v in hashes.items()).encode()
    for name in ('menu','control','save_layout'):
        payload['ui/'+name+'.py']=runtime['settings/'+name+'.py']
    payload['library_scan.py']=runtime['library/library_scan.py']
    payload['mkdrive.py']=runtime['library/mkdrive.py']
    # Firmware is supplied separately at the platform root.
    payload['Games/PUT GAMES HERE.txt']=b'One folder, ZIP or MMC per game. See INSTALL.txt or INSTALL.ru.txt in the player download.'
    files={SETUP+n:b for n,b in payload.items()}
    files['Copy to TF1/N-Gage/PUT SYM.ROM HERE.txt']=(
        b'Put your Nokia N-Gage firmware beside this note and name it sym.rom.\n'
        b'Find the reference file or learn how to dump your phone in the game catalog:\n'
        b'https://github.com/Abzac/ngage-catalog#firmware-and-game-files\n'
    )
    for _,title,assets in folders:
        for name,data in assets.items():
            files['Copy to TF1/Roms/N-Gage/'+title+'/'+name]=data
    files['Optional tools/MMC.md']=read(HERE/'MMC.md')
    files['Compatibility.md']=read(HERE/'COMPATIBILITY.md')
    files['README.md']=read(HERE/'offline/README.md')
    files['BEZELS.md']=read(HERE/'BEZELS.md')
    files['Copy to TF1/Roms/APPS/N-Gage Menu.sh']=read(HERE/'on-device/library.sh')
    files['Copy to TF1/Roms/APPS/Imgs/N-Gage Menu.png']=runtime['settings/QD-transparent.png']
    files['Optional tools/Make N-Gage cards.html']=read(HERE/'card-tool.html.in').replace(b'__CARD_ENGINE__',read(HERE/'inputs/card-engine.js'))
    files['Optional tools/mkdrive.py']=payload['mkdrive.py']
    for guide in ('INSTALL', 'INSTALL.ru'):
        files[guide+'.txt']=read(HERE/(guide+'.md'))
    for n,b in files_from(HERE/'notices').items():files['Source and notices/'+n]=b
    out.mkdir(parents=True,exist_ok=True)
    name='N-Gage-RG35XXSP-offline.zip'
    data=zip_bytes(files)
    (out/name).write_bytes(data)
    (out/'SHA256SUMS').write_bytes((hashlib.sha256(data).hexdigest()+'  '+name+'\n').encode('ascii'))
    print(out/name,len(data))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=PROJECT/'dist')
    parser.add_argument('--cores',type=Path,help='Complete freshly built H700 component tree for a candidate release')
    args=parser.parse_args()
    build(args.out,args.cores)

