# N-Gage on the Anbernic RG35XXSP

Play first-generation Nokia N-Gage games from the Apps screen on your RG35XXSP. One offline download includes two ready-to-run emulators, a game browser and 28 game folders with covers and controller profiles. Bring your own Nokia firmware and games. A Windows or Linux computer is enough to copy the files.

**[Download the player from Releases](../../releases/latest)** · **[Install on your card](distribution/INSTALL.md)** · **[Установка по-русски](distribution/INSTALL.ru.md)**

| Grid | List and cover |
| --- | --- |
| ![Games in the N-Gage Menu grid on RG35XXSP](docs/images/library-grid.png) | ![N-Gage Menu list with the selected game's cover](docs/images/library-list.png) |

1. Extract **N-Gage-RG35XXSP-offline.zip**. Copy the contents of **Copy to TF1** to the card partition that already contains **Roms**. Place your **sym.rom** in **N-Gage/**. Put each game's card files in `Roms/N-Gage/<game>/E/`. For example, Rayman should have `Roms/N-Gage/Rayman 3/E/System/Apps/RAYMAN3/RAYMAN3.APP`.
2. On the console open **Applications → Apps → TF-1 → N-Gage Menu**, press **A** at **Initial N-Gage setup**, return to the library and press **A** on a game. **Y** chooses a core per game. **M + Start** shows its controls.

After playing, back up `saves_RA/Roms/N-Gage/<game>/C/` for the shared phone save. For a full transfer copy both `saves_RA/Roms/N-Gage/` and `Roms/N-Gage/`. Keep the game folder names. See the [backup and controls guide](Handheld.md).

## Which system works?

The hardware reference is the 640 × 480 RG35XXSP (Allwinner H700) on Stock OS MOD 4.0.4. The **Apps** route uses the firmware's RetroArch and Python. The factory 64 GB V1.1.5 image contains the required Apps script support, Python modules and RetroArch binary. Both cores loaded and EKA2L1 initialized the supplied phone ROM with those factory libraries under QEMU. An end-to-end game run on clean factory hardware is still outstanding. The optional **RetroArch → N-Gage** tile requires a matching modified shell. PortMaster, SSH and a compiler are unnecessary for players. [Firmware compatibility and offline evidence](distribution/COMPATIBILITY.md)

## More about the player

- [Installation, firmware identification and adding games](distribution/INSTALL.md)
- [Controls, shared saves and recovery](Handheld.md) · [Русская версия](Handheld.ru.md)
- [Display frames](distribution/BEZELS.md) and [optional MMC tools](distribution/MMC.md)
- [Rebuild the distribution or the emulator binaries](distribution/BUILD.md)

## Source projects

| Repository | What it provides |
| --- | --- |
| **ngage-handheld** | The player ZIP, Apps launcher, optional platform tile, display settings, shared save paths and release build. |
| [ngage-catalog](../../../ngage-catalog) | Bilingual game guide, screenshots, downloadable game folders, controller profiles and card recipes. |
| [ngvm-libretro](../../../ngvm-libretro) | Native NGVM core, on-demand card reads, shared phone storage, Fast Boot, audio and timing improvements. |
| [eka2l1-libretro](../../../eka2l1-libretro) | Alternative Symbian core and the H700 frontend and worker for input, graphics, shared saves and application exit. |
| [unicorn](../../../unicorn) | ARM CPU emulation used by NGVM, tuned for the H700. |

The catalog owns the copyable Roms/N-Gage game folders. GitHub Actions checks out the exact catalog revision listed in [the component manifest](distribution/revisions.json) and packages them with the player. The release uses the tested binaries; the manual H700 rebuild workflow produces a separate candidate for testing.

The archive runs on the handheld. Windows and Linux can prepare the card and use the optional card-building tools. Desktop emulator packages are separate projects.
