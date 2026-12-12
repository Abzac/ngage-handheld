# N-Gage for Linux handhelds

Play first-generation Nokia N-Gage games from the Apps screen. The offline player targets the Allwinner H700 and adapts the game and bezel to the display. We expect other H700 handhelds with a compatible 64-bit Linux firmware to be the closest match. The download includes two emulators, a game browser and 28 game folders with covers and controller profiles. Bring your own phone firmware and games. A Windows or Linux computer is enough to copy the files.

The **Anbernic RG35XXSP (640 × 480)** is the only handheld we've tested. The player scales the menu, game and frame for other displays. We checked those layouts on a PC. [Display compatibility](distribution/COMPATIBILITY.md#other-screens-and-handhelds) · [Build for another Linux handheld](distribution/BUILD.md#port-to-another-linux-handheld)

**[Download the offline player (.zip)](https://github.com/Abzac/ngage-handheld/releases/latest/download/N-Gage-RG35XXSP-offline.zip)** · [All releases](https://github.com/Abzac/ngage-handheld/releases) · [Install on your card](distribution/INSTALL.md) · [Установка по-русски](distribution/INSTALL.ru.md)

| Grid | List and cover |
| --- | --- |
| ![Games in the N-Gage Menu grid on RG35XXSP](docs/images/library-grid.png) | ![N-Gage Menu list with the selected game's cover](docs/images/library-list.png) |

Explore first-generation games through screenshots and control guides, or download empty folders to fill with your own game files. [Browse the N-Gage game catalog](https://abzac.github.io/ngage-catalog/) · [Firmware and game files](https://github.com/Abzac/ngage-catalog#firmware-and-game-files)

## Game compatibility and performance

We expect any first-generation N-Gage game to run on the RG35XXSP with a complete copy of its game card and the library versions it needs. Copy the card contents into `Roms/N-Gage/<game>/E/` and keep the original layout, including any `System/Libs/` and `System/Programs/` directories and any DLLs beside the game's `.app`. [Games tested on the SP](distribution/COMPATIBILITY.md#games-tested-on-the-rg35xxsp)

Games start with **EKA2L1** by default. On the RG35XXSP it averaged **15.5 FPS** in the first tunnel in *Ashen* and **22.7 FPS** walking on the wooden bridge in *Rayman 3*. NGVM reached **9.5 FPS** in the same Ashen tunnel and can be a good alternative for some games. Highlight a game and press **Y** to compare the cores. The menu remembers your choice for each game.

On the Allwinner H700, expect roughly **15–20 FPS** during play, with lighter scenes approaching 25 FPS. Every game we've played on the SP so far has felt playable. That pace feels familiar from the original N-Gage, though we haven't measured the same scenes on the phone.

In *Asphalt: Urban GT*, both cores averaged about **20 FPS** during the first 24 seconds of the Miami race. [Scene-by-scene measurements](distribution/COMPATIBILITY.md#gameplay-performance)

The original game image is **176 × 208**. On the SP it fills **352 × 416** at 2× with the original 640 × 480 bezel. Across screen resolutions, **Pixel Perfect** uses integer scaling. **Fit Frame** allows fractional scaling to keep the entire bezel visible, and **Manual** offers half steps. Both cores preserve the game's proportions. [Screen sizes and example layouts](distribution/COMPATIBILITY.md#other-screens-and-handhelds)

| Rayman 3 · the bridge | Asphalt: Urban GT · Miami at 126 km/h |
| --- | --- |
| ![Rayman standing on the bridge in the first level](docs/images/rayman-bridge.png) | ![The car racing through Miami on lap one](docs/images/asphalt-miami.png) |

Both game frames were captured on the RG35XXSP and are shown here with the included **QD Silver** frame.

## Quick start

1. Extract **N-Gage-RG35XXSP-offline.zip**. Copy the contents of **Copy to TF1** to the card partition that already contains **Roms**. Save the [reference firmware from RetroBIOS](https://github.com/Abdess/retrobios/blob/main/bios/Nokia/N-Gage/SYM.ROM) or your own matching dump as **N-Gage/sym.rom**. Put each game's card files in `Roms/N-Gage/<game>/E/`. For example, Rayman should have `Roms/N-Gage/Rayman 3/E/System/Apps/RAYMAN3/RAYMAN3.APP`.
2. On the console open **Applications → Apps → TF-1 → N-Gage Menu**, press **A** at **Initial N-Gage setup**, return to the library and press **A** on a game.

After playing, back up `saves_RA/Roms/N-Gage/<game>/C/` for the shared phone save. For a full transfer copy both `saves_RA/Roms/N-Gage/` and `Roms/N-Gage/`. Keep the game folder names. See the [backup and controls guide](Handheld.md).

## Menu and display settings

Highlight a game and press **A** to play. **Y** selects its core, **Select** switches between the grid and list, and **Start → N-Gage Settings** opens the settings shown below.

![N-Gage Settings with Game saves selected](docs/images/menu-settings.png)

**Screen scaling** applies to both cores the next time you launch a game. Choose **Automatic → Pixel Perfect** for the largest whole-pixel game image that fits, or **Automatic → Fit Frame** to see the entire handset frame. Choose **Manual** and press **Left / Right** on **Magnification** for 1×, 1.5×, 2× and further half steps that fit your screen. The panel shows the resulting game dimensions.

- **Back up or restore progress.** Open **Game saves**, choose a title and select **Back up saves** or **Restore a backup**. A dated backup includes the phone save shared by both cores. Restoring it also backs up the current progress. **X** in the library offers a shortcut to the same backups.
- **Change the frame.** From the library, open **Start → Screen frame**, just below **Language**. Preview QD Silver (the default), QD Copper, Classic, Neutral or No frame. Press **A** to apply or **B** to keep your current frame. The selection applies to both cores and is also visible in RetroArch's On-Screen Overlay settings.
- **Adjust smoothing.** In **N-Gage Settings**, highlight **Edge softness** and press **Left / Right** to change it in 5% steps. The setting is shared by both cores. **0%** gives the sharpest pixels, **100%** the softest edges, and **85%** is the default.
- **Preview smoothing during play.** Press **M → Quick Menu → Shaders → Shader Parameters → Edge Softness (%)**. To keep the value, use **Shaders → Save Preset → Save Core Preset** before closing the game.

## Controller mappings

The player includes **28 game-specific profiles**. During play, press **M (Menu) + Start** to pause and see each SP button, its Nokia key and its action in the current game. Use **Left / Right** to turn pages and **B** to resume. A game without a profile uses the default keypad below on either core.

| SP control | Nokia key |
| --- | --- |
| D-pad | Phone D-pad |
| A / B | 5 / 7 |
| X / Y | OK (center) / 9 |
| L1 / R1 | 1 / 3 |
| Tap L2 / R2 | `*` / `#` |
| Hold R2 + D-pad ↑ / ↓ / ← / → | 2 / 8 / 4 / 6 |
| L2 + R2 | 0 |
| Select / Start | Left / right soft key shown at the bottom of the phone screen |

To customize a folder game, edit `Roms/N-Gage/<game>/controls.keys` beside its `E/` folder. For an MMC, place `<game>.mmc.keys` beside `<game>.mmc`. Both formats also look for `Roms/N-Gage/Keys/<game>.keys` if there is no profile beside the game. Both cores read the file on the next launch.

To make your own, copy a complete profile from another game. Each line contains the SP button, the Nokia key and the action text shown in the guide, separated by whitespace. These two lines come from the *Rayman 3* profile.

```text
A 5 Jump / press again for helicopter
B 7 Throw or charge fist
```

Keep one entry for each of the 14 controls, including `Select lsoft` and `Start rsoft`. Use `x` for Nokia OK, `star` for `*` and `hash` for `#`. For combinations, assign a shoulder button to `layer` and add a line for each combination, as in Ashen's `L2 layer Look and extras` and `L2+A 0 Objectives`. Save as plain UTF-8 without a BOM.

## Which system works?

The hardware reference is the 640 × 480 RG35XXSP (Allwinner H700) on Stock OS MOD 4.0.4. The **Apps** route uses the firmware's RetroArch and Python. The factory 64 GB V1.1.5 image contains the required Apps script support, Python modules and RetroArch binary. Both cores loaded and EKA2L1 initialized the supplied phone ROM with those factory libraries under QEMU. An end-to-end game run on clean factory hardware is still outstanding. The optional **RetroArch → N-Gage** tile requires a matching modified shell. PortMaster, SSH and a compiler are unnecessary for players. [Firmware compatibility and offline evidence](distribution/COMPATIBILITY.md#firmware-compatibility)

## More about the player

On the supported **RG35XXSP Stock OS MOD 4.0.4 / MU1** shell, you can also open games from **RetroArch → N-Gage**. Open **Start** in N-Gage Menu to install or remove the tile. The installer checks the shell and selector binaries before enabling it.

<img src="docs/images/platform-tile.png" width="320" alt="The N-Gage platform tile beside the other systems and Ports in the Anbernic menu">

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
| [eka2l1-libretro](../../../eka2l1-libretro) | Default Symbian core and the H700 frontend and worker for input, graphics, shared saves and application exit. |
| [unicorn](../../../unicorn) | ARM CPU emulation used by NGVM, tuned for the H700. |

The catalog owns the copyable Roms/N-Gage game folders. GitHub Actions checks out the exact catalog revision listed in [the component manifest](distribution/revisions.json) and packages them with the player. The release uses the tested binaries; the manual H700 rebuild workflow produces a separate candidate for testing.

The archive runs on the handheld. Windows and Linux can prepare the card and use the optional card-building tools. Desktop emulator packages are separate projects.
