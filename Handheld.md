# Playing N-Gage games on the RG35XXSP

[Русский](Handheld.ru.md) · [First installation](distribution/INSTALL.md)

Open **Applications → Apps → TF-1 → N-Gage Menu**. The optional **RetroArch → N-Gage** tile also opens the game library on compatible firmware. Highlight a game and press **A** to play. Press **Y** to choose its emulator. New games default to EKA2L1. NGVM is available for each game.

| Action | Controls |
| --- | --- |
| See the current game's controls | **M + Start** pauses and opens the guide. Left/Right changes page. **B** resumes. |
| Open RetroArch Quick Menu | **M** opens the menu. **A** confirms and **B** goes back. |
| Adjust smoothing | **Shaders → Shader Parameters → Edge Softness**. The picture stays at 352 × 416. |
| End a session | Use the game's Exit option, or RetroArch **Close Content**. |

A folder game's **controls.keys** sits next to its **E** directory. A prepared MMC can use `Keys/<title>.keys` under **Roms/N-Gage**. With the default layout, **X** is Nokia OK, **R2 + D-pad** enters 2/4/6/8, **L2 + R2** enters 0 and tapping **R2** enters #. **Select** and **Start** are the Nokia soft keys.

## Saves and recovery

| On TF-1 | What to keep |
| --- | --- |
| `saves_RA/Roms/N-Gage/<game>/C/` | The game's internal phone drive. NGVM and EKA2L1 use the same files. |
| `saves_RA/Roms/N-Gage/<game>/NGVM-E/` | NGVM's compressed E-drive changes, keyed to the contents of the base card. |
| `Roms/N-Gage/<game>/E/` | The folder game's removable card. EKA2L1 can write directly here. |
| `saves_RA/Roms/N-Gage/EKA2L1/` | EKA2L1's per-image profile when using the optional MMC path. |

Open **Start → N-Gage Settings → Game saves** and select the title. **Back up saves** copies its shared phone drive and any separate emulator data in the save tree. **Restore a backup** lets you choose a date. The manager copies your current progress before restoring. You can also find backups for games you have taken off the shelf.

The **X** shortcut in the library uses the same backups in `saves_RA/Roms/N-Gage/Backups/Library/<game>/` and offers the latest one. To reset a single volume or recover a copy from an earlier reset, open the corresponding **Shared phone saves (C:)**, **NGVM card changes (E:)** or **EKA2L1 MMC profile** entry. These entries appear when the volume has data or a backup.

For a complete transfer, close the game and copy both **saves_RA/Roms/N-Gage/** and **Roms/N-Gage/** to your computer. EKA2L1 writes a folder game's E: data directly inside the game folder, outside the manager's backups. Keep the same title folder names when restoring.

With Fast Boot enabled, NGVM starts the phone once for each game's C: drive. After the system splash has closed and the phone services are ready, it records a snapshot and inserts the game card. The next launch resumes at card insertion. The game's own title screens still play.

The cache is `saves_RA/Roms/N-Gage/<game>/NGVM-boot-v1.gz`. NGVM recreates it if the firmware or the files Symbian used at boot have changed. Rebuild Fast Boot in NGVM Settings to start fresh. The game's progress lives in `C/` and stays available to both cores.

EKA2L1 starts the Symbian services it implements and launches the application directly. It shares the game's C: folder with NGVM and has its own startup path. The NGVM Fast Boot setting applies only to NGVM.
