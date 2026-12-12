# Game and firmware compatibility on the RG35XXSP

## Games tested on the RG35XXSP

The following checks reached gameplay on the Allwinner H700 handheld running Stock OS MOD 4.0.4. Each entry describes the part of the game we verified. The release includes controller profiles for 28 titles, including some with no recorded gameplay check yet.

| Game | Gameplay verified |
| --- | --- |
| Ashen | Walked and fired in Seven River City. Compared both cores in the first tunnel. |
| Asphalt: Urban GT | Drove the Miami race and the New York jump on both cores. |
| Asphalt: Urban GT 2 | Drove in San Francisco and used nitro with R1. |
| Pandemonium! | Played the platforming sections. Some sections slowed down. |
| Pathway to Glory: Ikusa Islands | Entered the first mission and moved the selection around the battlefield on NGVM. |
| Puzzle Bobble VS | Aimed and fired in the first round. Compared aiming on both cores. |
| Rayman 3 | Walked through the opening of the first level on both cores. Both also loaded the same saved slot with 96 lums and 6 cages. |
| Snakes | Played the first level. |
| The Sims Bustin' Out | Created a character, reached the farm and spoke to Uncle Hayseed. |
| Tom Clancy's Splinter Cell: Chaos Theory | Used goggles and inventory and interacted with the training door. |
| Tony Hawk's Pro Skater | Landed a switch kickflip. |

The handheld owner also reported playing through the opening worlds of **SonicN** and playing **Super Monkey Ball**. We have no paired frame-rate measurements for those sessions.

### Gameplay performance

These are distinct updates of the moving part of the picture per real second on the RG35XXSP. NGVM used dynamic MIPS with the default ceiling of 48. Each row compares the same scene and screen region on both cores.

| Game and measured scene | NGVM | EKA2L1 |
| --- | ---: | ---: |
| Ashen, tunnel walls while walking between two landmarks | 9.5 FPS | 14.9 FPS |
| Asphalt: Urban GT, road during the first 24 seconds of the Miami race | 19.6 FPS | 20.0 FPS |
| Asphalt: Urban GT, New York jump and side-view camera | 19.5 FPS | 20.4 FPS |
| Puzzle Bobble VS, aiming line while turning left and right | 9.8 FPS | 15.8 FPS |
| Rayman 3, playfield while walking at the start of level one | 21.1 FPS | 19.3 FPS |

Menus can run at a different rate within the same game. In the *Asphalt* showroom the rotating Hummer updated 23.8 times per second on NGVM and 44.1 on EKA2L1. The Miami race stayed close to 20 on both.

## Firmware compatibility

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

## Other screens and handhelds

The Apps UI draws a 640 × 480 layout on SDL's logical canvas. The SP display wrapper checks the physical framebuffer for exactly 640 × 480 before opening the library or launching a game. The installer also checks for a 640-pixel framebuffer width when the system reports it. The bundled frames are 640 × 480 PNGs with a 352 × 416 game window at (144, 32).

A port to a different display must fit the frame and the RetroArch game viewport together. For example, a 720 × 720 screen could center a 720 × 540 composition with 90 pixels above and below. The SP player has no such display profile.

The folder layout, game profiles and shared saves can be reused on another device. For a Linux port, check the target CPU and ABI, Python 3.10, SDL, graphics libraries, input events, RetroArch and storage paths. Another AArch64 board may be able to run the compiled cores if its libraries match. A different architecture needs target builds of the native components. The optional Stock OS tile is tied to specific Anbernic firmware. Android would also need its own frontend integration and native builds.
