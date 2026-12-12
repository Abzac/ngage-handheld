# Install N-Gage Menu on an RG35XXSP

You need a working RG35XXSP, its existing TF-1 system card, the player download, a compatible Nokia firmware file and the unpacked contents of at least one first-generation N-Gage game. You can prepare the card in Windows Explorer or a Linux file manager. The two emulators are already compiled.

## 1. Copy the player and your game

1. Download **N-Gage-RG35XXSP-offline.zip** from the **ngage-handheld** release and extract it on your computer. Shut down the SP and open TF-1's games partition in a card reader. You have the right partition when you see your existing **Roms** directory. If Windows offers to format a different partition, choose **Cancel**.
2. Open **Copy to TF1** in the extracted ZIP. Copy the two folders inside, **N-Gage** and **Roms**, to that partition. Merge the Roms directories. On an existing library keep your customized covers and controls when your file manager asks. The card should contain **Roms/APPS/N-Gage Menu.sh** directly.
3. Put your first-generation Nokia firmware file in **N-Gage/sym.rom** on TF-1. Both cores use this single file. [Download the reference SYM.ROM from RetroBIOS](https://github.com/Abdess/retrobios/blob/main/bios/Nokia/N-Gage/SYM.ROM). [Find the matching firmware in the catalog](https://github.com/Abzac/ngage-catalog#firmware-and-game-files)
4. Open **Roms/N-Gage**. Pick a prepared title and copy the contents of its original game card into **E**. If your source already contains **System**, copy that directory into **E** and merge it with the empty **System**. If your source opens directly to **Apps**, **Libs** and other System subdirectories, copy those into **E/System**. Keep extra card-root files inside **E**. For a game without a template, create its title folder and **E** yourself. One folder holds one game.

Example on the card, after adding Rayman 3:

```text
TF-1 games partition/
├── N-Gage/
│   ├── sym.rom
│   └── Setup/
└── Roms/
    ├── APPS/N-Gage Menu.sh
    └── N-Gage/Rayman 3/
        ├── cover.png
        ├── controls.keys
        └── E/System/Apps/RAYMAN3/RAYMAN3.APP
```

The example shows the executable so you can check the depth. Copy the whole game's data, including its libraries and resources. Each empty template stays hidden until its game contains an APP under **E/System/Apps**.

## 2. Open N-Gage Menu and play

Eject TF-1 safely, return it to the SP and open **Applications (App Center) → Apps → TF-1 → N-Gage Menu**. The first launch offers **Initial N-Gage setup**. Press **A**. When setup finishes, return to the library and press **A** on a game. On later visits the menu opens the library directly. **Y** selects NGVM or EKA2L1 for the highlighted title. **Select** changes list/grid view. **Start** opens Settings, including the language choice. **M + Start** during play displays the controls.

To add another game, repeat step 4 and reopen the library. You can also use **Start → Import games from SD card** for separate sources in **N-Gage/Setup/Games**. That option copies a source into the library and needs space for a second copy. A folder already placed under **Roms/N-Gage** appears directly. For a ready .mmc or a card ZIP see the MMC guide.

## Updating an existing installation

Replace the supplied installer files in **N-Gage/Setup** and **Roms/APPS** with the files from the new download. Keep your own firmware, games, customized controls and covers. In the app run **Start → Initial N-Gage setup** again. This installs the four display frames and refreshes the public launcher and tile. Existing frame selections, per-game core choices and saves are kept. New game selections default to EKA2L1. An enabled tile stays enabled. The installer upgrades the recognized older EKA2L1 C++ library and keeps a copy beside it. Your game saves remain in the same folder.

## Files on the card

**N-Gage/** holds the player. **warm-boot/** contains the NGVM phone kernel, its working ROM and boot snapshots. **eka2l1/system/eka2l1/** holds the EKA2L1 device record, ROM and drive Z. **appearance/** holds frames and shaders, **settings/** holds preferences, **Setup/** holds the installer and **Menu/** holds the optional platform tile. During a game EKA2L1 creates temporary links in RAM to the persistent phone system, the game and its save.

## Where your progress lives

Both emulators read and write the same internal phone folder, for example **saves_RA/Roms/N-Gage/Rayman 3/C/**. Switching cores keeps that progress. For a full backup close the game and copy **saves_RA/Roms/N-Gage/** and **Roms/N-Gage/** to your computer. NGVM records writes to card E in the save tree. EKA2L1 can write to the game's actual E folder. On a replacement card use the same title folder names and restore both trees.

On the SP, open **Start → N-Gage Settings → Game saves**, choose a title and select **Back up saves** or **Restore a backup**. The dates shown here include backups made with **X** in the library.

## Where to get sym.rom

Use a backup from your Nokia N-Gage or a previous installation. The catalog links to the reference image and explains how to dump your phone. The installer checks the size (**18,612,224 bytes**) and MD5 (`64a95a4a884cf4cc15a566b856603193`). On Windows you can check the file with `Get-FileHash .\sym.rom -Algorithm MD5`. On Linux use `md5sum sym.rom`. [Firmware and game files in the N-Gage catalog](https://github.com/Abzac/ngage-catalog#firmware-and-game-files)

## If something is missing

| Symptom | What to check |
| --- | --- |
| Apps does not list N-Gage Menu | Check TF-1, and that **Roms/APPS/N-Gage Menu.sh** and **N-Gage/Setup** are in the positions shown above. A parent directory named **Copy to TF1** is one level too deep. |
| Setup asks for firmware | Check the filename, size, MD5 and exact path. Both cores need the same first-generation ROM. |
| A game is missing | Look for a real **.app** under **E/System/Apps**. **E/System/System** is one level too deep. Extract game installer formats such as SIS/BLZ before copying. |
| Setup stops or the app returns to Apps | Read the message on screen and **N-Gage/Setup/setup-error.txt**, **setup.log** or **menu.log** on the card. The matching 64-bit RetroArch and Python runtime are required. |
| The optional tile is unavailable | The on-device shell must match the supported version. Games can be launched directly from the Apps library. |
| Save slot appears empty | Restore the whole `<game>/C` folder while the game is closed and use the same game folder name. |

On compatible Stock OS MOD builds, **Start → Install N-Gage tile** enables a second entry under **RetroArch → N-Gage**. **Remove N-Gage tile** restores the original selector. See **Compatibility.md** and **BEZELS.md** in the download. The optional **MMC.md** guide and card builder are in **Optional tools**.
