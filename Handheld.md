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

Select a title in N-Gage Menu and press **X → Back up saves** or **Restore latest backup**. Library snapshots go in `saves_RA/Roms/N-Gage/Backups/Library/<game>/`. To preserve everything, including files an EKA2L1 game wrote into its own card folder, close the game and copy both the save tree and the game library to your computer. Reuse the same folder names when restoring.

With Fast Boot enabled, NGVM starts the phone once for each game's C: drive. After the system splash has closed and the phone services are ready, it records a snapshot and inserts the game card. The next launch resumes at card insertion. The game's own title screens still play.

The cache is `saves_RA/Roms/N-Gage/<game>/NGVM-boot-v1.gz`. NGVM recreates it if the firmware or the files Symbian used at boot have changed. Rebuild Fast Boot in NGVM Settings to start fresh. The game's progress lives in `C/` and stays available to both cores.

EKA2L1 starts the Symbian services it implements and launches the application directly. It shares the game's C: folder with NGVM and has its own startup path. The NGVM Fast Boot setting applies only to NGVM.
