# RG35XXSP firmware compatibility

| System | Apps → N-Gage Menu | Optional RetroArch platform tile |
| --- | --- | --- |
| RG35XXSP, Stock OS MOD 4.0.4, supported MU1 shell | Reference hardware. Both cores and folder games were exercised on this configuration. | Available when the shell and selector match the checks in the installer. |
| RG35XXSP, Stock OS MOD base v3.9.9 (20260522) | The same release completed first setup and drew the library with this image's ARM userspace on a PC. | The base vendor binaries checked here differ from the supported pair. |
| RG35XXSP, factory English 64 GB image V1.1.5-260522 | Apps and the listed runtime requirements are present in the inspected image. Under QEMU on a PC, the factory ARM Python imported the GUI dependencies, loaded both libretro cores and initialized the EKA2L1 phone from sym.rom. Display, sound, physical controls and a complete game launch still need a clean-stock hardware check. | The factory shell and selector have different hashes. Use the Apps entry. |
| Other H700 models, 16 GB edition, older images and other operating systems | Untested. The release expects the 640 × 480 SP display, input devices, writable TF-1 and Anbernic vendor paths. | Untested. |

Use the tested 64 GB image layout or another supported installation with a writable ROMS partition on TF-1. Anbernic describes limitations on adding ROMs to its 16 GB edition. **Applications → Apps** is the baseline. N-Gage Menu runs its own library, calls the stock RetroArch executable directly and does not source PortMaster scripts or require a network service.

## What was checked in the factory image

The English 64 GB image is listed by [Anbernic](https://anbernic.com/ru/pages/system-update). Its local split archive contains **35XXSP-en-64G-V1.1.5-260522.img**. The checks below read the ROMS, rootfs and appfs filesystems on a computer. The separate MOD v3.9.9 image and v4.0.4 updater were excluded from these findings.

- ROMS contains **Roms/APPS/Clock.sh**, several other shell apps and **Roms/PORTS/**. The vendor shell references **/mnt/mmc/Roms/APPS**. Its dispatcher executes the selected command using `sh /tmp/.next`.
- The root filesystem contains **/usr/bin/python3.10**, **PIL**, **sdl2**, **libpython3.10.so.1.0**, SDL2, Mesa EGL/GL, **swrast_dri.so** and the Mesa EGL vendor file. The installed package database reports Pillow 9.0.1. The Apps UI actually imports Pillow and PySDL2. Folder-backed NGVM links to CPython 3.10.
- The vendor partition contains **/deep/retro/retroarch64** and **/bin/default.ttf**. It is accessed as **/mnt/vendor** at runtime. SHA-256 of RetroArch64 is `2ae9f42c75fa526bb180372c59d710f8c291bf982eeb83a2c2ddbbe1d33809de`.
- Factory **bin/muos1.bin** has SHA-256 `73b3f1943b8b1c504cd45adc510f34ab4786fd241e9ed3f518b078d6c63bfc39`. Factory **ctrl/dmenu_ln** has SHA-256 `ea8809868a442af40e9d727b9c10d7a41a3e094be0451460c3558e4401bfc1c7`. The tile installer checks the supported pair before enabling modification.

## Same player ZIP on stock and MOD

The two inspected base images contain byte-identical AArch64 glibc 2.35. An earlier player ZIP bundled a GNU C++ library requiring GLIBC_2.38. The current ZIP carries the target GCC 13.4.0 runtime privately beside EKA2L1. It provides GLIBCXX_3.4.32 and requires only GLIBC_2.17 symbols from libc. The system libc stays in place.

On each image's ARM libraries, QEMU on a PC loaded NGVM, the EKA2L1 core and its frontend, initialized the Nokia device from the owner's ROM, ran the install and imported a sample card into a template. Repeating setup preserved a sentinel save and custom controls. N-Gage Menu rendered the library through SDL's dummy video driver. These checks cover installation, library discovery and binary compatibility. LCD, input, audio and game performance require hardware.

Windows and Linux are supported for copying the player, preparing library folders and building MMCs. The included executable cores are for AArch64 Linux on the SP.
