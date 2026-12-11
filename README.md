# N-Gage on the Anbernic RG35XXSP

Browse N-Gage games by their covers, choose an emulator for each title and bring up its controls while playing. This project connects RetroArch, the H700 handheld menu and your own MMC game library. It was developed on the RG35XXSP with Stock OS MOD 4.0.4.

| The N-Gage platform tile | Inside the game library |
| --- | --- |
| ![N-Gage tile alongside PORTS on the RG35XXSP](docs/images/platform-tile.png) | ![Game selection on the RG35XXSP with Asphalt Urban GT 2 cover](docs/images/game-library.png) |

## What to get

| Companion project | Purpose |
| --- | --- |
| [ngvm-libretro](../../../ngvm-libretro) | Native NGVM core, guest kernel, optional Fast Boot and per-game save data. Its H700 build uses the [unicorn](../../../unicorn) fork based on version 2.1.4. |
| [eka2l1-libretro](../../../eka2l1-libretro) | Alternative emulator. Use its H700 frontend, worker, Mesa runtime and core together when enabling the second choice. |
| [ngage-catalog](../../../ngage-catalog) | Bilingual game guide, card identification and optional per-game profiles in `keymaps.zip`. |
| **ngage-handheld** (this repository) | Menu integration, controls overlay, save management and the display shader. |

You supply the Nokia system data and the games. The scripts use the firmware's AArch64 RetroArch, Python 3 and Pillow. A system-wide RetroArch configuration change is unnecessary.

## Install on an existing H700 N-Gage setup

This checkout contains the integration sources. A fresh stock card still needs a compatible runtime bundle with the built cores, guest assets and runtime configuration. The following paths describe the working SP layout; copying these scripts alone to a blank card will not provision it.

1. Quit RetroArch. Back up the existing N-Gage runtime, menu kit and `/mnt/mmc/saves_RA/Roms/N-Gage/` before updating an installation. Keep your existing runtime configuration and per-game profiles.
2. Place the core runtime at `/mnt/mmc/N-Gage-PoC/` (the historical directory name used by the launcher). NGVM loads its card or fast-boot core and `a53-poll-hit/libunicorn.so.2` from there. Install the optional EKA2L1 runtime in its `eka2l1/` subdirectory.
3. On a matching setup, merge the Python files from `settings/` into the runtime's `settings/`, and merge `appearance/` into its `appearance/`. Keep shell scripts executable. Copy `settings/Play-Card.sh` to the runtime root. For the settings entry, place `settings/N-Gage-Settings.sh` in `/mnt/mmc/Roms/APPS/` as `N-Gage Settings.sh`; its optional icon is `Imgs/N-Gage Settings.png`. The app expects the existing runtime marker, logs directory and device configuration.
4. Put one card per game in `/mnt/mmc/Roms/N-Gage/`. Example: `Asphalt Urban GT 2.mmc`, optional `Imgs/Asphalt Urban GT 2.png` and `Keys/Asphalt Urban GT 2.keys`. The basename must match. Games without a profile use the core's default layout.
5. For **PORTS**, install `tile/shortcuts.py` in the existing `/mnt/mmc/N-Gage-Menu/` kit. Run `python3 /mnt/mmc/N-Gage-Menu/shortcuts.py show` on the SP to generate the shortcuts. Launch the game from PORTS. On a configured system the menu refresh hook does this when PORTS opens.

## Optional platform tile

The native tile requires the **version-matched menu kit** and selector for this firmware. The shell binary is supplied by the device. The scripts under `tile/` implement mode switching, launch routing and shortcut refresh. They do not form a standalone firmware installer. On an installation with the matching kit already present, open **Applications → Apps → TF-1 → N-Gage Settings**, choose **N-Gage Menu**, then open **RetroArch → N-Gage**. Highlight a game and press **Y** to select its core. Choose **Stock Menu** in Settings to restore the PORTS entries. Retain the kit's original menu and selector backups for rollback.

## While playing

- **M + Start** pauses and shows the controls for the current game. Left/right changes page; **B** returns.
- **Select / Start** are the Nokia left/right soft keys. In the N-Gage Quick Menu, **A** confirms and **B** goes back.
- The 176 × 208 image is displayed at **352 × 416**. Adjust **Edge Softness** in Shader Parameters. The shader works independently of the optional frame artwork.
- Saves are separated by emulator under `/mnt/mmc/saves_RA/Roms/N-Gage/{NGVM,EKA2L1}/`. Use the corresponding Settings section to back up, reset or restore progress. NGVM Fast Boot is specific to NGVM.

See the [device guide](Handheld.md) for controls and save recovery. A [Russian translation](Handheld.ru.md) is available. N-Gage Settings starts in English. To select Russian explicitly, launch it with `NGAGE_LANGUAGE=ru`.
