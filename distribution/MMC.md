# Optional MMC card builder

Use a folder under `Roms/N-Gage/<title>/E/` for ordinary play. Both cores support it. An MMC image is useful when sharing a card layout between compatible NGVM installations or keeping one read-only base file. The .mmc produced here is a FAT16 volume with the NGVM launch record.

**Windows or Linux, in a browser.** In the extracted player release open **Optional tools/Make N-Gage cards.html** in a current desktop browser. Choose your unpacked game or a ZIP containing its card files. Save the generated image as `<title>.mmc`. The browser does the conversion locally. Choose the folder that contains **System**, usually **E**.

**Command line.** From **Optional tools** run `python mkdrive.py --from "path/to/Rayman 3/E" --out "Rayman 3.mmc"` (on Linux use `python3`). A ZIP with a card filesystem is also supported. Use Python 3.9 or later. A game installer first needs its files extracted.

Copy the resulting MMC into **Roms/N-Gage/** and reopen N-Gage Menu. Images can use `Keys/<title>.keys` and `Imgs/<title>.png` under the same library. If a launchable folder and an MMC share a title, the library opens the folder. Both cores use `saves_RA/Roms/N-Gage/<title>/C/` for the internal phone drive. Keep sufficient free space for the output and, on EKA2L1's MMC path, its installed card profile.
