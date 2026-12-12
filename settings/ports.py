"""Common launch entry for the N-Gage tile, Apps and existing Ports shortcuts."""
import os
from pathlib import Path
import sys
from control import ROOT, activity_lock, game_active, options


def selected_card(selection, root=ROOT):
    sys.path.insert(0, str(root/'library'))
    from library_scan import applications, discover, title
    library = root.parent/'Roms/N-Gage'
    choice = Path(selection)
    if choice.parent not in (library, Path('.')):
        raise SystemExit('Expected an N-Gage library entry')
    # Apps and the tile already resolved this particular game folder.
    # Keep full discovery for MMCs, aliases and case-insensitive lookups.
    folder = library / choice.name
    if choice.name and not choice.name.startswith('.') and applications(folder):
        return folder
    entries = {title(p).casefold(): p for p in discover(library)}
    game = entries.get(choice.name.casefold())
    if game is None and choice.suffix.casefold() == '.mmc':
        game = entries.get(choice.stem.casefold())
    if game is None:
        raise SystemExit('Game missing from the N-Gage library')
    return game


def main(selection, engine='eka2l1'):
    if engine not in ('ngvm', 'eka2l1'):
        raise SystemExit('Unknown N-Gage core')
    if not (ROOT/'.ngvm-test').is_file():
        raise SystemExit('Missing N-Gage runtime')
    with activity_lock() as lock:
        if game_active():
            raise SystemExit('Close the current game first')
        game = selected_card(selection)
        from library_scan import title
        from library_play import play
        name = title(game)
        pref = options()
        env = dict(os.environ, HOME=str(ROOT/'home'), XDG_CONFIG_HOME=str(ROOT/'home'),
                   XDG_DATA_HOME=str(ROOT/'home'), XDG_CACHE_HOME=str(ROOT/'tmp'),
                   TMPDIR=str(ROOT/'tmp'), NGVM_GAME_MIPS='42',
                   NGVM_DYNAMIC_MIPS='1' if pref['dynamic_mips'] else '0',
                   NGVM_BLOCK_BUDGET='1', NGVM_GUEST_SPANS='1', ROAD_SHORT_POLL='1',
                   ROAD_KNOWN_HIT='1', LD_LIBRARY_PATH=str(ROOT/'a53-poll-hit'))
        for key in ('NGVM_AUDIT','NGVM_RATE_REPLAY','NGVM_STAGE1_TRIAL','NGVM_LAB_INPUT',
                    'NGVM_LAB_TIMING','NGVM_WARM_BOOT','NGVM_CARD_KEYS','NGVM_SAVE_FILE'):
            env.pop(key, None)
        candidates = [game/'controls.keys'] if game.is_dir() else [Path(str(game)+'.keys')]
        candidates.append(game.parent/'Keys'/(name+'.keys'))
        profile = next((p for p in candidates if p.is_file()), None)
        if profile:
            env['NGVM_CARD_KEYS'] = str(profile)
        with (ROOT/'logs'/('play-card-'+name+'.log')).open('w', buffering=1) as log:
            return play(ROOT, game, profile, env, log, engine, pref['fastboot'])


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:]))
