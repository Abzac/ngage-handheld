"""Exercise the unpacked release with synthetic card data, without hardware."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

archive=Path(sys.argv[1])
from check_paths import check
from build import CATALOG
check(archive.name,archive.read_bytes())
with tempfile.TemporaryDirectory() as work, zipfile.ZipFile(archive) as release:
    work=Path(work)
    assert release.testzip() is None
    assert all(not n.lower().endswith(('.mmc','.rom','.sav')) for n in release.namelist())
    release.extractall(work)
    setup=work/'Copy to TF1/N-Gage/Setup'
    assert (setup/'loading-mark.png').read_bytes() == (Path(__file__).parent/'on-device/loading-mark.png').read_bytes()
    assert b'/mnt/mmc/N-Gage/Setup' in (work/'Copy to TF1/Roms/APPS/N-Gage Menu.sh').read_bytes()
    assert b'\r' not in (work/'Copy to TF1/Roms/APPS/N-Gage Menu.sh').read_bytes()
    import runpy
    tile = runpy.run_path(str(setup/'tile_manager.py'))
    with zipfile.ZipFile(setup/'menu.zip') as menu_zip, zipfile.ZipFile(setup/'runtime.zip') as runtime_zip:
        assert tile['sha'](menu_zip.read('ngage.png')) == tile['ICON_SHA']
        assert menu_zip.read('manage.py') == (setup/'tile_manager.py').read_bytes()
        assert runtime_zip.read('settings/QD-transparent.png') == (work/'Copy to TF1/Roms/APPS/Imgs/N-Gage Menu.png').read_bytes()
        assert runtime_zip.read('settings/menu.py') == (setup/'ui/menu.py').read_bytes()
        assert runtime_zip.read('settings/display_scale.py') == (setup/'ui/display_scale.py').read_bytes()
        assert runtime_zip.read('settings/save_layout.py') == (setup/'ui/save_layout.py').read_bytes()
        assert runtime_zip.read('settings/gamefiles.py') == (setup/'gamefiles.py').read_bytes()
    apps=work/'Copy to TF1/Roms/APPS'
    assert [app.name for app in apps.glob('*.sh')]==['N-Gage Menu.sh']
    sys.path.insert(0,str(setup))
    from library_scan import discover
    downloads=work/'catalog-downloads'
    subprocess.run([sys.executable,str(CATALOG/'build_templates.py'),'--out',str(downloads)],check=True)
    with zipfile.ZipFile(downloads/'N-Gage-game-folders.zip') as templates, zipfile.ZipFile(setup/'profiles.zip') as profiles:
        assert templates.testzip() is None
        assert all(release.read('Copy to TF1/'+n)==templates.read(n) for n in templates.namelist())
        folders=work/'Copy to TF1/Roms/N-Gage'
        titles=json.loads((CATALOG/'template-titles.json').read_bytes())
        assert {p.name for p in folders.iterdir()}==set(titles.values()) and not discover(folders)
        assert set(downloads.glob('*.zip'))=={downloads/(i+'.zip') for i in titles}|{downloads/'N-Gage-game-folders.zip'}
        fallback_images=list((CATALOG/'media/import-covers').glob('*.png'))
        assert fallback_images
        assert set(profiles.namelist())=={'Keys/'+t+'.keys' for t in titles.values()}|{'Imgs/'+p.name for p in fallback_images}
        assert all(profiles.read('Imgs/'+p.name)==p.read_bytes() for p in fallback_images)
        for game_id,title in titles.items():
            folder=folders/title
            source=CATALOG/'Roms/N-Gage'/title
            with zipfile.ZipFile(downloads/(game_id+'.zip')) as single:
                root='Roms/N-Gage/'+title+'/'
                assert set(single.namelist())=={root+'cover.png',root+'controls.keys',root+'E/System/'}
                assert all(single.read(n)==templates.read(n) for n in single.namelist())
                assert single.read(root+'cover.png')==(source/'cover.png').read_bytes()
                assert single.read(root+'controls.keys')==(source/'controls.keys').read_bytes().replace(b'\r\n',b'\n')
            assert profiles.read('Keys/'+title+'.keys')==(folder/'controls.keys').read_bytes()
            assert {p.name for p in folder.iterdir()}=={'E','controls.keys','cover.png'}
            assert (folder/'cover.png').read_bytes().startswith(b'\x89PNG') and (folder/'controls.keys').stat().st_size>0
            assert (folder/'E/System').is_dir() and not list((folder/'E/System').iterdir())
        app=folders/'Rayman 3/E/System/Apps/RAYMAN3/RAYMAN3.APP'
        app.parent.mkdir(parents=True)
        app.write_bytes(b'fixture')
        assert discover(folders)==[folders/'Rayman 3']
        sys.path.insert(0,str(setup/'ui'))
        from gamefiles import backup_game, game_backups, latest_backup, restore_saves, saved_games, title_paths
        card=folders/'Rayman 3'
        paths,history=title_paths(card.name,setup.parent)
        paths['shared-C'].mkdir(parents=True)
        slot=paths['shared-C']/'slot.dat'
        assert backup_game(card,setup.parent) is None
        slot.write_bytes(b'old progress')
        first=backup_game(card,setup.parent)
        assert first==latest_backup(card,setup.parent)
        slot.write_bytes(b'new progress')
        paths['card-changes'].mkdir()
        delta=paths['card-changes']/'card.delta'
        delta.write_bytes(b'card changes')
        # A previous library backup may predate the first write to E:.
        restore_saves(paths,history,first)
        undo=latest_backup(card,setup.parent)
        assert slot.read_bytes()==b'old progress' and delta.read_bytes()==b'card changes'
        assert (undo/'shared-C/slot.dat').read_bytes()==b'new progress'
        assert (undo/'card-changes/card.delta').read_bytes()==delta.read_bytes()
        restore_saves(paths,history,undo)
        assert slot.read_bytes()==b'new progress' and app.read_bytes()==b'fixture'
        (history/'save-20991231-235959-000000-0000').mkdir()
        assert len(game_backups(history))==3
        card.rename(work/'shelved')
        paths['shared-C'].parent.rename(work/'offline-saves')
        assert 'Rayman 3' in saved_games(setup.parent,{})
        restore_saves(paths,history,first)
        assert slot.read_bytes()==b'old progress'
    for part,sha in json.loads((setup/'checksums.json').read_bytes()).items():
        assert hashlib.sha256((setup/part).read_bytes()).hexdigest()==sha
        with zipfile.ZipFile(setup/part) as inner:
            assert inner.testzip() is None
            assert not any(n.lower().endswith(('.mmc','.rom','.sav')) for n in inner.namelist())
    with zipfile.ZipFile(setup/'runtime.zip') as runtime:
        from check_display import check_display
        display_runtime=work/'display'
        for member in ('test.cfg','cards-exit.cfg','appearance/session.sh','settings/display_scale.py',
                       'appearance/visual.cfg','appearance/frames/QD-Silver.cfg'):
            runtime.extract(member,display_runtime)
        for member in ('appearance/frames/QD-Silver.png','appearance/frames/hd/QD-Silver.png','appearance/frames/hd/QD-Silver.cfg'):
            runtime.extract(member,display_runtime)
        check_display(display_runtime)
        import runpy
        choose=runpy.run_path(str(display_runtime/'settings/display_scale.py'))['frame_for_viewport']
        frames=display_runtime/'appearance/frames'
        regular=frames/'QD-Silver.cfg'
        hd=frames/'hd/QD-Silver.cfg'
        assert choose(frames,regular,352)==regular and choose(frames,regular,528)==hd
        assert choose(frames,hd,176)==regular
        regular.with_suffix('.png').write_bytes(b'owner artwork')
        assert choose(frames,regular,528)==regular
        assert runtime.read('library/library_scan.py')==(setup/'library_scan.py').read_bytes()
        for module in ('library_volume.py','mkdrive.py'):
            runtime.extract('library/'+module,work)
        assert 'settings/N-Gage-Settings.sh' not in runtime.namelist()
        for frame in ('QD-Silver','QD-Copper','Classic','Neutral','hd/QD-Silver','hd/QD-Copper','hd/Classic'):
            prefix = 'appearance/frames/'+frame
            assert f'overlay0_overlay = "{Path(frame).name}.png"'.encode() in runtime.read(prefix+'.cfg')
            png = runtime.read(prefix+'.png')
            dimensions=tuple(int.from_bytes(png[i:i+4],'big') for i in (16,20))
            assert png.startswith(b'\x89PNG\r\n\x1a\n') and dimensions==((1440,1080) if frame.startswith('hd/') else (640,480))
        assert b'overlay="$ui/frames/QD-Silver.cfg"' in runtime.read('appearance/session.sh')
        assert b'Abdess/retrobios/blob/main/bios/Nokia/N-Gage/SYM.ROM' in (setup.parent/'PUT SYM.ROM HERE.txt').read_bytes()
        for suffix in ('glsl', 'glslp'):
            assert runtime.read('appearance/shaders/N-Gage-Soft.' + suffix)
        assert 'library/paged_card.py' in runtime.namelist()
        cpp=runtime.read('eka2l1/libstdc++.so.6')
        assert b'GLIBCXX_3.4.32\0' in cpp
        assert max(map(int,re.findall(rb'GLIBC_2\.(\d+)\0',cpp)))<=35, 'C++ runtime needs a newer libc than Stock OS'
        for path in ('library/folder_library.so','library/folder_paged_library.so','ngvm_cards_library.so','ngvm_quick_library.so','eka2l1/eka2l1_libretro.so','a53-poll-hit/libunicorn.so.2'):
            elf=runtime.read(path)
            assert elf[:6]==b'\x7fELF\x02\x01' and int.from_bytes(elf[18:20],'little')==183
    app=work/'example/System/Apps/Demo/Demo.app'
    app.parent.mkdir(parents=True)
    app.write_bytes(b'fake application for packaging only')
    image=work/'Example.mmc'
    subprocess.run([sys.executable,str(work/'Optional tools/mkdrive.py'),'--from',str(work/'example'),'--out',str(image)],check=True)
    with image.open('rb') as f:header=f.read(512)
    assert header[64:74]==b'NGVMRUN\0E:' and header[510:]==b'\x55\xaa'
    sys.path.insert(0,str(work/'library'))
    from library_volume import FolderDrive
    game=work/'example'
    before=hashlib.sha256(FolderDrive.open(game)[:]).digest()
    (game/'cover.png').write_bytes(b'launcher artwork')
    (game/'controls.keys').write_text('launcher controls')
    assert hashlib.sha256(FolderDrive.open(game)[:]).digest()==before
    (game/'E').mkdir()
    (game/'System').rename(game/'E/System')
    assert hashlib.sha256(FolderDrive.open(game)[:]).digest()==before
    (game/'E/extra.txt').write_text('real card extra')
    explicit=FolderDrive.open(game)[:]
    assert b'real card extra' in explicit and b'launcher artwork' not in explicit
    assert b'__CARD_ENGINE__' not in (work/'Optional tools/Make N-Gage cards.html').read_bytes()
print('Validated install layout, checksums, both AArch64 cores, FAT16 creation and folder metadata isolation.')
