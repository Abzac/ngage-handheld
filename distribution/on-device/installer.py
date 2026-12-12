"""Install the offline H700 bundle and import game cards from TF-1."""
import base64
import contextlib
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from library_scan import application, applications, discover, folder_cover, title as game_title

HERE = Path(__file__).resolve().parent
SD = Path('/mnt/mmc')
RUNTIME = SD/'N-Gage'
KIT = RUNTIME/'Menu'
LIBRARY = SD/'Roms/N-Gage'
VENDOR = Path('/mnt/vendor')
BUILD = 'h700-sp-1'
MARKER = '.ngage-offline-setup'
ROM_HASH = '64a95a4a884cf4cc15a566b856603193'
PREVIOUS_CPP = 'fff1f0050a33ddf29c44634c7639ac16e2573a61e3daab4fcc4c007b432ccf19'

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def verified_zip(path):
    sums = json.loads((HERE/'checksums.json').read_text())
    if sha(path) != sums[path.name]:
        raise ValueError('Damaged package: ' + path.name)
    return zipfile.ZipFile(path)

def materialize(original, delta):
    recipe = json.loads(gzip.decompress(delta))
    if hashlib.sha256(original).hexdigest() != recipe['base']:
        raise ValueError('Unsupported system menu')
    result = bytearray(original.ljust(recipe['size'], b'\0'))
    for offset, text in recipe['writes']:
        chunk = base64.b64decode(text)
        result[offset:offset+len(chunk)] = chunk
    if hashlib.sha256(result).hexdigest() != recipe['result']:
        raise ValueError('Menu verification failed')
    return result

def unpack(z, dest):
    for name in z.namelist():
        target = (dest/name).resolve()
        if dest.resolve() not in target.parents:
            raise ValueError('Invalid package path')
        target.parent.mkdir(parents=True, exist_ok=True)
        with z.open(name) as src, target.open('xb') as dst:
            shutil.copyfileobj(src, dst)

def first_install(temp, rom):
    runtime = temp/'runtime'
    runtime.mkdir()
    with verified_zip(HERE/'runtime.zip') as archive:
        unpack(archive, runtime)
    for name in ('logs','states','saves','home','tmp','card-shelf'):
        (runtime/name).mkdir(exist_ok=True)
    (runtime/'.ngvm-test').touch()
    (runtime/MARKER).write_text(BUILD)
    shutil.copyfile(rom, runtime/'sym.rom')
    for n in ('sym.rom','buttons.json','dsp_span.bin'):
        shutil.copyfile(runtime/n, runtime/'warm-boot'/n)
    for f in [*runtime.rglob('*.sh'), runtime/'eka2l1/worker']:
        f.chmod(0o755)
    kit = temp/'kit'
    kit.mkdir()
    with verified_zip(HERE/'menu.zip') as archive:
        unpack(archive, kit)
    original = VENDOR/'bin/muos1.bin'
    selector = VENDOR/'ctrl/dmenu_ln'
    compatible = False
    if original.is_file() and selector.is_file() and (VENDOR/'muos1.ini').is_file():
        from tile_manager import STOCK_SHA, SELECTOR_SHA
        compatible = sha(original)==STOCK_SHA and sha(selector)==SELECTOR_SHA
    if compatible:
        stock = original.read_bytes()
        for name in ('menu','stock-menu'):
            result = kit/(name+'.bin')
            result.write_bytes(materialize(stock,(kit/(name+'.json.gz')).read_bytes()))
            result.chmod(0o755)
        shutil.copyfile(selector, kit/'dmenu_ln.stock')
        shutil.copyfile(runtime/'settings/menu.py', kit/'settings.py')
        (kit/'start.sh').chmod(0o755)
        names='menu.bin stock-menu.bin dmenu_ln.stock ngage.png start.sh route.py shortcuts.py settings.py manage.py'.split()
        (kit/'files.json').write_text(json.dumps({n:sha(kit/n) for n in names}))
    else:
        (kit/'manage.py').unlink()
    (kit/MARKER).write_text(BUILD)
    # Prepare the EKA device in the staged runtime; no user save directory is opened.
    eka=runtime/'eka2l1'
    system=eka/'system'
    firmware=system/'eka2l1/firmware'
    firmware.mkdir(parents=True)
    shutil.copyfile(rom,firmware/'sym.rom')
    env=dict(os.environ, HOME=str(runtime/'home'), XDG_CONFIG_HOME=str(runtime/'home'),
             LD_LIBRARY_PATH=str(eka), TMPDIR=str(runtime/'tmp'))
    with (runtime/'logs/eka-setup.log').open('w') as log:
        subprocess.run([sys.executable,str(HERE/'seed.py'),str(eka/'eka2l1_libretro.so'),str(system)],
                       cwd=runtime/'tmp',env=env,stdout=log,stderr=log,check=True)
    if not (system/'eka2l1/devices.yml').is_file() or not (system/'eka2l1/drives/z').is_dir():
        raise ValueError('EKA2L1 could not initialize the supplied N-Gage firmware')
    (firmware/'sym.rom').unlink()
    # Optional EKA resource and patch directories may be empty in a fresh profile.
    for n in ('resources','patch'):
        (system/'eka2l1'/n).mkdir(exist_ok=True)
    kit.rename(runtime/'Menu')
    RUNTIME.mkdir(exist_ok=True)
    runtime.rename(RUNTIME/'.install-pending')
    finish_install()
    return compatible


def finish_install():
    pending=RUNTIME/'.install-pending'
    if pending.is_symlink() or not pending.is_dir():
        raise ValueError('Invalid pending N-Gage installation')
    moves=[]
    duplicates=[]
    directories=[]
    def collect(src,dst):
        if dst.is_symlink():
            raise ValueError('Unexpected link at '+str(dst))
        if not dst.exists():
            moves.append((src,dst))
        elif src.is_dir() and dst.is_dir():
            for entry in src.iterdir():
                collect(entry,dst/entry.name)
            directories.append(src)
        elif src.is_file() and dst.is_file() and sha(src)==sha(dst):
            duplicates.append(src)
        else:
            raise ValueError('Existing file differs at '+str(dst))
    for entry in sorted(pending.iterdir(),key=lambda p:p.name=='.ngvm-test'):
        collect(entry,RUNTIME/entry.name)
    for src,dst in moves:
        src.rename(dst)
    for src in duplicates:
        src.unlink()
    for src in directories:
        src.rmdir()
    pending.rmdir()

def valid_card(path):
    with path.open('rb') as f:
        b=f.read(512)
    return len(b)==512 and b[510:]==b'\x55\xaa' and b[64:72]==b'NGVMRUN\0' and b[72:74]==b'E:'

def games(source):
    """Recognize card roots and collection wrappers without merging different games."""
    for path in sorted(source.iterdir(),key=lambda p:p.name.casefold()):
        if path.name.startswith('.') or path.is_symlink():continue
        if path.is_file():
            if path.suffix.lower() in ('.mmc','.img','.zip','.sis','.blz','.rar','.7z'):
                yield path.stem,path
            continue
        if not path.is_dir():continue
        if applications(path):
            title=path.parent.name if path.name.casefold()=='e' else path.name
            yield title,path
        elif path.name.casefold() not in ('c','keys','imgs','images','optional','system'):
            yield from games(path)

def import_game(title,path):
    if title in ('.','..') or not title or any(ord(c)<32 or c in '/\\' for c in title):
        raise ValueError('Invalid game name')
    if path.is_file() and path.suffix.lower() not in ('.mmc','.img','.zip'):
        raise ValueError('Unpack this format to a card folder first')
    dest=LIBRARY/(title+'.mmc')
    directory=LIBRARY/title
    if directory.is_dir() and applications(directory):
        return False
    if path.is_dir():
        if dest.exists():
            if not valid_card(dest):raise ValueError('Existing MMC is unreadable')
            return False
        application(path)
        if any(f.is_symlink() for f in path.rglob('*')):
            raise ValueError('The card folder contains a symbolic link')
        with tempfile.TemporaryDirectory(dir=LIBRARY,prefix='.import-') as scratch:
            copied=Path(scratch)/'game'
            from library_scan import card_root, child
            source=card_root(path)
            shutil.copytree(source,copied/'E')
            for name in ('cover.png','controls.keys'):
                if source==path and path.name.casefold()!='e' and (copied/'E'/name).is_file():
                    (copied/'E'/name).rename(copied/name)
                elif source!=path and (path/name).is_file():
                    shutil.copyfile(path/name,copied/name)
            if not directory.exists():
                copied.rename(directory)
            else:
                # The player ZIP ships empty E/System templates. Preserve custom controls and artwork.
                if directory.is_symlink() or not directory.is_dir():
                    raise ValueError('The destination already exists')
                target=child(directory,'E')
                if target is None or target.is_symlink() or not target.is_dir():
                    raise ValueError('Copy your game into the existing folder manually')
                if any(p.is_symlink() or not p.is_dir() or p.relative_to(target).as_posix().lower()!='system'
                       for p in target.rglob('*')):
                    raise ValueError('The destination card already contains files and was preserved')
                placeholder=Path(scratch)/'placeholder'
                target.rename(placeholder)
                try:
                    (copied/'E').rename(target)
                except BaseException:
                    placeholder.rename(target)
                    raise
        return True
    if dest.exists():
        if not valid_card(dest) and not applications(LIBRARY/title):raise ValueError('Existing file is not a launchable MMC; kept unchanged')
        return False
    with tempfile.TemporaryDirectory(dir=LIBRARY,prefix='.import-') as scratch:
        image=Path(scratch)/'card.mmc'
        if path.is_file() and path.suffix.lower() in ('.mmc','.img'):
            shutil.copyfile(path,image)
        else:
            subprocess.run([sys.executable,str(HERE/'mkdrive.py'),'--from',str(path),'--out',str(image)],check=True)
        if not valid_card(image):
            raise ValueError('No launchable APP found. Supply one unpacked card or ZIP with System/Apps.')
        image.rename(dest)
    return True


def system_check():
    if platform.machine() not in ('aarch64','arm64') or not (VENDOR/'deep/retro/retroarch64').is_file():
        raise ValueError('This package needs RG35XXSP AArch64 RetroArch.')


def language(en,ru):
    return ru if os.environ.get('NGAGE_LANGUAGE')=='ru' else en


def rom_source():
    for path in (RUNTIME/'sym.rom',HERE/'System/sym.rom'):
        if path.is_file() and path.stat().st_size==18612224 and hashlib.md5(path.read_bytes()).hexdigest()==ROM_HASH:
            return path
    raise ValueError(language('Put your original N-Gage firmware file sym.rom in N-Gage on the card. Both emulators need it to run the phone OS.',
                              'Положите файл прошивки N-Gage sym.rom в N-Gage на карте. Он нужен обоим эмуляторам для запуска ОС телефона.'))


@contextlib.contextmanager
def setup_lock():
    with (HERE/'setup.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def add_missing(src,dest):
    if dest.exists():return
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as out:
        temp=Path(out.name)
        try:
            shutil.copyfileobj(src,out)
            out.flush();os.fsync(out.fileno());out.close()
            if not dest.exists():temp.rename(dest)
        finally:temp.unlink(missing_ok=True)


def install_folder_cover(directory, shared_cover):
    """Supply artwork for the native tile when importing an unpacked card."""
    dest=directory/'cover.png'
    if folder_cover(directory) is not None or dest.is_symlink() or not shared_cover.is_file():
        return False
    with shared_cover.open('rb') as src:
        add_missing(src,dest)
    return dest.is_file()


def inventory():
    return sum(1 for _ in games(HERE/'Games')), len(discover(LIBRARY))

def repair_cpp_runtime():
    member='eka2l1/libstdc++.so.6'
    dest=RUNTIME/member
    if dest.is_symlink() or (dest.exists() and sha(dest)!=PREVIOUS_CPP):
        return
    with verified_zip(HERE/'runtime.zip') as archive, archive.open(member) as src:
        if not dest.exists():
            add_missing(src,dest)
            return
        backup=dest.with_name(dest.name+'.before-stock-compat')
        with dest.open('rb') as previous:
            add_missing(previous,backup)
        if backup.is_symlink() or sha(backup)!=PREVIOUS_CPP:
            raise ValueError('Previous C++ runtime backup differs. Existing files were kept.')
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            staged=Path(temp)/dest.name
            add_missing(src,staged)
            os.replace(staged,dest)


def refresh_menu_artwork():
    """Upgrade recognized public menu kits, including an enabled tile and its verified selector."""
    import tile_manager as tile

    if not (RUNTIME/MARKER).is_file():
        return
    old_apps = ('b8f83b275fdd956b54b56d6494eb94c5544ab0d9df1eb1d96d52fa0093bf200b',
                '76f7bbd0d024ae7d5ca5346c3aad54f59447c087ae1264e0a057c7e7b5bc93cb')
    old_settings = ('b9a34d0010e72f096fb9c05aa1c54971515f48964edfa07b302da08563376137',
                    'ddf6736e1b2f936392d7b810efaa09b160308bdce9397545ce012f0ad36faafb',
                    'f1bf8b7e85d83d2148eaa202046ed2aff6d536942922c339ac334a0e66a88208')
    old_icon = 'd8758cb9bfeca31ffc9426dc9a9f984f428209ed15ee1581a69123697a7ec919'
    old_manager = '07eb68878611196359b515e2e2931a26919cc3f10f484a45a044c02a2e05451c'
    manager_v012 = 'e2efcc0131f84de9cc06f7e21e19e02f7e58eff4fd12d1b6880ce2f245497c34'
    old_menu = 'afc75d12be93d4ec96de795462cc9ebc744577aacea8f0b0cc8c268fe436ea3a'
    old_route = 'edd98b136e1520cab28880969fe70d92e882f702c165ec47c551df45fb4699c3'
    settings = (HERE/'ui/menu.py').read_bytes()
    app = RUNTIME/'settings/QD-transparent.png'
    if tile.digest(app) in old_apps:
        with verified_zip(HERE/'runtime.zip') as archive:
            tile.atomic(app, archive.read('settings/QD-transparent.png'), expected=old_apps,
                        mode=stat.S_IMODE(app.stat().st_mode))
    if tile.digest(RUNTIME/'settings/menu.py') in old_settings:
        tile.atomic(RUNTIME/'settings/menu.py', settings, expected=old_settings,
                    mode=stat.S_IMODE((RUNTIME/'settings/menu.py').stat().st_mode))

    manifest = KIT/'files.json'
    if not (KIT/MARKER).is_file() or not tile.digest(manifest):
        return
    original_manifest = manifest.read_bytes()
    files = json.loads(original_manifest)
    if not isinstance(files, dict) or files.get('ngage.png') not in (old_icon, tile.ICON_SHA):
        return
    with verified_zip(HERE/'menu.zip') as archive:
        if tile.digest(KIT/'menu.bin') == tile.MENU_SHA:
            menu = (KIT/'menu.bin').read_bytes()
        elif tile.digest(KIT/'menu.bin') == old_menu and tile.digest(tile.STOCK) == tile.STOCK_SHA:
            menu = materialize(tile.STOCK.read_bytes(), archive.read('menu.json.gz'))
        else:
            return
        updates = {'ngage.png': ((old_icon,), archive.read('ngage.png')),
                   'manage.py': ((old_manager,manager_v012), archive.read('manage.py')),
                   'menu.bin': ((old_menu,), menu),
                   'route.py': ((old_route,), archive.read('route.py')),
                   'settings.py': (old_settings, settings)}
        fixed = {name: tile.sha(archive.read(name)) for name in ('start.sh','shortcuts.py')}
    fixed.update({'dmenu_ln.stock': tile.SELECTOR_SHA,
                  'stock-menu.bin': tile.STOCK_REFRESH_SHA})
    if set(files) != set(fixed) | set(updates) or any(
            files[name] != expected or tile.digest(KIT/name) != expected for name,expected in fixed.items()):
        return
    updated = files.copy()
    for name,(previous,data) in updates.items():
        accepted = (*previous,tile.sha(data))
        if files[name] not in accepted or tile.digest(KIT/name) not in accepted:
            return
        updated[name] = accepted[-1]

    # Both selectors fall back to stock if interrupted between the icon and hook writes.
    original = (KIT/'dmenu_ln.stock').read_bytes()
    prior = {**updated, 'menu.bin':old_menu, 'route.py':old_route}
    previous_hooks = tuple(tile.sha(tile.patched_selector(original, {**prior, 'ngage.png':icon}))
                           for icon in (old_icon,tile.ICON_SHA))
    new_hook = tile.patched_selector(original, updated)
    current_hook = tile.digest(tile.SELECTOR)
    if current_hook not in (tile.SELECTOR_SHA, *previous_hooks, tile.sha(new_hook)):
        return
    if tile.ICON.is_symlink() or (tile.ICON.exists() and tile.digest(tile.ICON) not in (old_icon,tile.ICON_SHA)):
        return
    for name,(previous,data) in updates.items():
        tile.atomic(KIT/name, data, expected=(*previous,updated[name]), mode=stat.S_IMODE((KIT/name).stat().st_mode))
    if files != updated:
        tile.atomic(manifest, json.dumps(updated).encode(), expected=(tile.sha(original_manifest),),
                    mode=stat.S_IMODE(manifest.stat().st_mode))
    for path,accepted,data in ((tile.ICON,(old_icon,),updates['ngage.png'][1]),
                               (tile.SELECTOR,previous_hooks,new_hook)):
        if tile.digest(path) in accepted:
            info = path.stat()
            tile.atomic(path, data, expected=accepted, owner=(info.st_uid, info.st_gid),
                        mode=stat.S_IMODE(info.st_mode))


def refresh_player_defaults():
    import tile_manager as tile

    previous = {
        'settings/display_scale.py': ('4efbca33ae251ed5e22a33f1c0fc98b60bef4e2fcfc54508000be1c21c248f2b',),
        'settings/control.py': ('6176f689ba25aabf8238fe61f2ce0df7708efb0d71ac1df57a95a0c3ee91d5f8',),
        'appearance/frames/Classic.png': ('d2eb1a94f170b2478ba9114f825059bfa40cab97768b0e15d77e9595877eb835',),
        'appearance/frames/QD-Copper.png': ('d4f7020436460fe266bef2a57025ffdaa18bb4d1e4d15dfe304e05d44769946f',),
        'appearance/frames/QD-Silver.png': ('ab93360dc446a927c927bea7d778e8a7f930be426556f38bc36770616ee88e67',),
        'appearance/session.sh': ('493a91d789e630d9fb433fcd5abb09cfa3052b9dc3c0c5a70e169eee14d91a16',
                                  '28320db76a6c825ca5037e6754e1b91d7a3154a5e65149b27610d2db218f7567',
                                  '8a80b1346c0e0499f89d6caa628fec97155a7b866ff1deb0d144e06e8f3187ad'),
        'appearance/visual.cfg': ('02ee30e330e8e22d01e530b1d3512bb82c59443d574451d320560e6605191e2c',),
        'settings/ports.py': ('8a1d3bc3c45ca4df61e14c33c29427a507a11b64ad74f6c3f0d55d8fc6a35671',
                              'a5958c7052ff7d8d983f15caca1882344d22c2a625140eb27983cb9c4ac796a9'),
        'appearance/shaders/N-Gage-Soft.glsl': ('69f423c3deb50faa552cd6833f9924cc8e6167451cc6c96b2bfd5a6e8ec38fc1',),
        'settings/game_display.py': ('28ca4a5ef66c9d2372d3c278dd6ac2fd9930bfd304f3562ffd3ccc56219a5d45',),
        'settings/controls_sheet.py': ('7712bd5d80018a2b2b0dcc56ba2d35f8165599cefd200bf1430e7b5b47b9c044',),
        'settings/controls_overlay.py': ('46a4c1edb1d22fdfb180a6c91eb1429e5651a0e7e53dba8dfe6d009f78eef383',),
    }
    with verified_zip(HERE/'runtime.zip') as archive:
        for name in ('settings/gamefiles.py','settings/display_scale.py'):
            with archive.open(name) as src:
                add_missing(src,RUNTIME/name)
        for frame in ('QD-Silver','QD-Copper','Classic','Neutral','hd/QD-Silver','hd/QD-Copper','hd/Classic'):
            for suffix in ('.png','.cfg'):
                name = 'appearance/frames/'+frame+suffix
                with archive.open(name) as src:
                    add_missing(src,RUNTIME/name)
        for name,old in previous.items():
            path = RUNTIME/name
            if tile.digest(path) in old:
                tile.atomic(path, archive.read(name), expected=old, mode=stat.S_IMODE(path.stat().st_mode))


def initial_setup():
    with setup_lock():
        system_check()
        rom=rom_source()
        if (RUNTIME/'.install-pending').is_dir():
            finish_install()
        elif not (RUNTIME/'.ngvm-test').exists() and not KIT.exists():
            with tempfile.TemporaryDirectory(dir=SD,prefix='.ngage-install-') as temp:
                first_install(Path(temp),rom)
        elif not (RUNTIME/'.ngvm-test').is_file():
            raise ValueError(language('Unrecognized installation on this card. Existing files were kept.',
                                      'На карте незнакомая установка. Существующие файлы сохранены.'))
        else:
            for dest in (RUNTIME/'sym.rom',RUNTIME/'warm-boot/sym.rom'):
                if dest.exists() and (dest.stat().st_size!=rom.stat().st_size or sha(dest)!=sha(rom)):
                    raise ValueError(language('Different firmware already exists: ','Уже есть другая прошивка: ')+str(dest))
                if not dest.exists():
                    with rom.open('rb') as src:add_missing(src,dest)
            required=('ngvm_cards_library.so','ngvm_quick_library.so','eka2l1/eka2l1_libretro.so','eka2l1/eka2l1_library.so','eka2l1/worker','settings/ports.py')
            missing=[name for name in required if not (RUNTIME/name).is_file()]
            if missing:
                with verified_zip(HERE/'runtime.zip') as z:
                    for name in missing:
                        with z.open(name) as src:add_missing(src,RUNTIME/name)
                        if name.endswith('/worker'):(RUNTIME/name).chmod(0o755)
            if not (RUNTIME/'eka2l1/system/eka2l1/devices.yml').is_file():
                raise ValueError(language('The existing EKA2L1 phone profile is incomplete. Your files were kept.',
                                          'Существующий профиль EKA2L1 неполон. Ваши файлы сохранены.'))
            repair_cpp_runtime()
            refresh_player_defaults()
            refresh_menu_artwork()
        for folder in (HERE/'Games',LIBRARY/'Keys',LIBRARY/'Imgs'):folder.mkdir(parents=True,exist_ok=True)
        return inventory()


def import_games(progress):
    with setup_lock():
        if not (RUNTIME/'.ngvm-test').is_file():
            raise ValueError(language('Run Initial N-Gage setup first.','Сначала пройдите начальную настройку N-Gage.'))
        (HERE/'Games').mkdir(exist_ok=True)
        for folder in ('Keys','Imgs'):(LIBRARY/folder).mkdir(parents=True,exist_ok=True)
        found=added=skipped=0
        problems=[]
        for title,game in games(HERE/'Games'):
            found+=1;progress(game.name)
            try:
                if (LIBRARY/'Removed'/(title+'.mmc')).exists() or (LIBRARY/'Removed'/title).is_dir():
                    skipped+=1
                elif import_game(title,game):added+=1
                else:skipped+=1
            except (ValueError,OSError,subprocess.CalledProcessError) as err:problems.append(game.name+': '+str(err))
        if found:
            installed={game_title(p).casefold():p for p in discover(LIBRARY)}
            with verified_zip(HERE/'profiles.zip') as z:
                for n in z.namelist():
                    parts=Path(n).parts
                    if len(parts)!=2 or parts[0] not in ('Keys','Imgs') or Path(n).suffix.lower() not in ('.keys','.png'):continue
                    dest=LIBRARY/n
                    if dest.stem.casefold() in installed and not dest.exists():
                        with z.open(n) as src:add_missing(src,dest)
            for game in installed.values():
                if game.is_dir():
                    try:
                        install_folder_cover(game,LIBRARY/'Imgs'/(game.name+'.png'))
                    except OSError as err:
                        problems.append(game.name+': '+str(err))
        if problems:(HERE/'import-errors.txt').write_text('\n'.join(problems),encoding='utf8')
        return found,added,skipped,len(problems)
