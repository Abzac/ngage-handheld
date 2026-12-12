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

These are distinct updates of the moving part of the picture per real second on the RG35XXSP. Repeated RetroArch frames do not count. NGVM used dynamic MIPS with the default ceiling of 48.

| Game and measured scene | NGVM | EKA2L1 |
| --- | ---: | ---: |
| Ashen, tunnel walls while walking between two landmarks | 9.5 FPS | 15.5 FPS |
| Asphalt: Urban GT, road during the first 24 seconds of the Miami race | 19.6 FPS | 20.0 FPS |
| Asphalt: Urban GT, New York jump and side-view camera | 19.5 FPS | 20.4 FPS |
| Puzzle Bobble VS, aiming line while turning left and right | 9.8 FPS | 15.8 FPS |
| Rayman 3, walking in the opening meadow with a fresh profile | 21.1 FPS | 22.8 FPS |
| Rayman 3, walking back and forth on the wooden bridge | — | 22.7 FPS |

The EKA2L1 recheck used core `3c919dc1a` with RetroArch and ALSA playback on the SP. We counted changes in each scene's game area as the core sent frames to RetroArch. An independent sample of one line on the display counted 15.4 updates per second in the Ashen tunnel, 19.9 in Miami and 21.1 on the Rayman bridge. A line can stay still while another part of the picture changes.

The three Ashen passes ranged from 15.3 to 15.9 FPS, up from 14.9 FPS across the earlier runs. In Miami the Hummer produced 480 road updates in 24.04 seconds. The median interval was 50 ms in both the current and earlier runs. The 95th percentile was 67 ms in this run and 84 ms in the earlier one.

In the Rayman meadow, three eight-second walks ranged from 22.6 to 23.1 FPS. The earlier series averaged 19.3 FPS in the same area. The median frame interval was about 50 ms in both series, while the 95th percentile fell from 101 to 52 ms. On the bridge, the same walking pattern produced 22.1 to 23.3 FPS. These short runs describe the tested scenes; they do not isolate the effect of any particular upstream change.

Menus can run at a different rate within the same game. In the *Asphalt* showroom the rotating Hummer updated 23.8 times per second on NGVM and 44.1 on EKA2L1. The Miami race stayed close to 20 on both.

## Firmware compatibility

| System | Apps → N-Gage Menu | Optional RetroArch platform tile |
| --- | --- | --- |
| RG35XXSP, Stock OS MOD 4.0.4, supported MU1 shell | Reference hardware. Both cores and folder games were exercised on this configuration. | Available when the shell and selector match the checks in the installer. |
| RG35XXSP, Stock OS MOD base v3.9.9 (20260522) | The same release completed first setup and drew the library with this image's ARM userspace on a PC. | The base vendor binaries checked here differ from the supported pair. |
| RG35XXSP, factory English 64 GB image V1.1.5-260522 | Apps and the listed runtime requirements are present in the inspected image. Under QEMU on a PC, the factory ARM Python imported the GUI dependencies, loaded both libretro cores and initialized the EKA2L1 phone from sym.rom. Display, sound, physical controls and a complete game launch still need a clean-stock hardware check. | The factory shell and selector have different hashes. Use the Apps entry. |
| Other H700 models, 16 GB edition, older images and other operating systems | Untested. Check the input devices, AArch64 runtime, writable TF-1 and Anbernic vendor paths. | Untested. |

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

Release 0.1.4 targets the 640 × 480 SP screen. The adaptive-display build reads the output size at launch. In the default **Automatic → Pixel Perfect** mode, it picks the largest integer scale that fits the complete 176 × 208 game. The bezel scales with the game and its outer edges can extend past the display. **Automatic → Fit Frame** keeps the entire handset visible, with margins where needed. Both modes preserve proportions. The table gives PC-checked layouts. Physical testing of the player has been limited to the RG35XXSP.

| Screen | Game at default scale | Scale | Game with the full frame fitted |
| --- | --- | --- | --- |
| 320 × 240 | 176 × 208 | 1× | 176 × 208 (1×) |
| 640 × 480 | 352 × 416 | 2× | 352 × 416 (2×) |
| 720 × 720 | 528 × 624 | 3× | 396 × 468 (2.25×) |
| 1280 × 720 | 528 × 624 | 3× | 528 × 624 (3×) |
| 1280 × 960 | 704 × 832 | 4× | 704 × 832 (4×) |
| 1920 × 1080 | 880 × 1040 | 5× | 792 × 936 (4.5×) |

On the physical SP, Rayman 3 ran from Apps with QD Silver at 176 × 208 (Manual 1×) and at 352 × 416 (Automatic → Pixel Perfect). At 2× the game starts at pixel (144, 32) and the bezel uses the original 640 × 480 PNG. Both cores launched with the same saved shader strength.

Open **N-Gage Menu → Start → N-Gage Settings → Screen scaling**. Set **Scale control** to **Manual** for a fixed magnification from 1× in half steps. When moving the card to a smaller display, the player limits the active scale to what fits and remembers your chosen value for a larger display. If the panel is smaller than the original game, Pixel Perfect and Manual scale it down proportionally. The menu and controls guide fit within the screen in every mode. Set **Edge softness** to **0%** for crisp edges at integer scales.

RetroArch 1.22 positions the game using a centered custom viewport. The launcher reads visible framebuffer dimensions, or the SDL display mode when a framebuffer is unavailable. A porter can set `NGAGE_DISPLAY_SIZE=1280x720` in the launcher environment for a rotated panel, external output or a particular video backend. Use the actual output resolution seen by RetroArch. The 32-bit framebuffer workaround is restricted to the original 640 × 480 mode.

The folder layout, game profiles and shared saves can be reused on another device. For a Linux port, check the target CPU and ABI, Python 3.10, SDL, graphics libraries, input events, RetroArch and storage paths. Another AArch64 board may be able to run the compiled cores if its libraries match. A different architecture needs target builds of the native components. The optional Stock OS tile is tied to specific Anbernic firmware. Android would also need its own frontend integration and native builds.

The Linux RG353PS and ARC-S use the Rockchip RK3566 (Cortex-A55). The Linux configuration of the RG552 uses an RK3399 with two Cortex-A72 and four Cortex-A53 cores. These are candidates for a port. On either, first check the userspace ABI and load the core, then run a game with working display, input and sound. Battery life and frame rates need measurements on those devices. [RG353PS specifications](https://anbernic.com/products/rg353ps) · [ARC-S specifications](https://win.anbernic.com/product/333.html) · [RG552 specifications](https://win.anbernic.com/product/352.html)
