# N-Gage for the Anbernic RG35XXSP

**Start with [INSTALL.md](INSTALL.md)** to install the offline player, add your Nokia firmware and games, and find your saves. [Инструкция на русском](INSTALL.ru.md).

Download **N-Gage-RG35XXSP-offline.zip** from the project's Releases page. Both emulator cores are included. Inside the ZIP, open **INSTALL.txt** or **INSTALL.ru.txt**. The **Copy to TF1** directory contains the two folders to copy to the card.

| Guide | When to use it |
| --- | --- |
| [COMPATIBILITY.md](COMPATIBILITY.md) | Check the tested Stock OS and Stock OS MOD versions and availability of the optional RetroArch tile. |
| [BEZELS.md](BEZELS.md) | Install the three frames from `N-Gage-optional-branded-frames.zip`. The main player already includes the shader and the Neutral frame. |
| [MMC.md](MMC.md) | Build an MMC image if you prefer one to a game folder. |
| [BUILD.md](BUILD.md) | Rebuild the release ZIP or the emulator binaries. |

For maintainers, `build.py` creates the player ZIP and `check_release.py` verifies it. `build_frames.py` creates the separate custom-frame ZIP. The installer and launcher scripts are in `on-device/`, the files installed for the emulators in `runtime/`, and the compiled H700 components in `prebuilt/H700/`.
