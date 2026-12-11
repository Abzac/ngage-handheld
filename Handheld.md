# Playing N-Gage games on the RG35XXSP

[Русский](Handheld.ru.md)

In **RetroArch → N-Gage**, highlight a game and press **Y** to select a core. Press **A** to confirm, **B** to return to the library, then **A** to launch. The choice is saved for that card name. New games default to NGVM.

| Action | Controls |
| --- | --- |
| View the game controls | **M + Start** pauses the game. Use Left/Right for more pages. **B** or **M + Start** resumes. |
| Open Quick Menu | Press **M**. **A** confirms and **B** goes back. |
| Adjust smoothing | Open **Shaders → Shader Parameters → Edge Softness (%)**. The image remains at 352 × 416. |
| Return to the game list | Use the game's Exit option if it closes the Symbian application. In EKA2L1 you can also use **M → Close Content**. |

A matching file in `Roms/N-Gage/Keys/` supplies per-game controls. With the default layout, **X** is Nokia OK, **R2 + D-pad** enters 2/4/6/8, **L2 + R2** enters 0, and tapping **R2** enters #. **Select** and **Start** are the left and right Nokia soft keys.

## Saves and recovery

Both cores read the original MMC image without modifying it. Saves are under `/mnt/mmc/saves_RA/Roms/N-Gage/`.

| Path relative to the save directory | Contents |
| --- | --- |
| `NGVM/<game>/<game>.mmc.sav` | The 1 MiB phone drive C. |
| `NGVM/<game>/E/<card SHA-256>.delta` | Changed 512-byte sectors of card E, compressed with gzip. Created when a write changes the card. |
| `EKA2L1/<game>/<card SHA-256>/` | The game's C, D and E directories, card installation archive and registration record. |

In **Apps → N-Gage Settings**, open the relevant core's saves section. NGVM can clear changes on E independently of C. Resetting an EKA2L1 game profile covers its drives and card revisions. Both sections make a backup before resetting and can restore it later. Shared backups are in `Backups/` under the save directory.

To rebuild the NGVM boot snapshot, open **NGVM options**. To return to the PORTS launcher on a supported installation, use **System Menu → Stock Menu**.
