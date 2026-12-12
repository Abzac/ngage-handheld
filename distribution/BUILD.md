# Building the RG35XXSP release

## Build the download

From the ngage-handheld checkout, run on Linux, macOS or Windows with Python 3.9 or later:

```sh
python distribution/build.py
python distribution/check_release.py dist/N-Gage-RG35XXSP-offline.zip
```

Use `python3` if that is the Python 3 command on your system. No SDK, Nokia firmware, games or network connection is needed to package the pinned binaries. The output is one ZIP and SHA256SUMS. Refresh the pinned game templates as described in `distribution/inputs/README.md`. The Windows and Linux fixture checks use only the Python standard library. The prebuilt binaries are the RG35XXSP reference set. The GitHub Actions workflow runs the same packaging and fixture checks. Manual runs produce artifacts. A pushed `v*` tag also creates a GitHub Release.

## Rebuild or update the emulators

Use a Linux build environment; on Windows, WSL2 or a Linux VM can host the toolchain. The installer and card builder themselves run without it. Keep the four companion repositories beside this one. Pin the revisions before replacing a tested binary set.

1. **Unicorn**. In the Unicorn fork configure a Release build for Linux AArch64 and the ARM guest. On a native AArch64 Linux environment use `cmake -S . -B build -DUNICORN_ARCH=arm -DUNICORN_BUILD_TESTS=OFF -DBUILD_SHARED_LIBS=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_FLAGS="-O3 -mcpu=cortex-a53"`, then `cmake --build build --target unicorn`. When cross-compiling, supply a Linux AArch64 CMake toolchain targeting the SP's glibc ABI. Keep the produced `libunicorn.so.2` and matching headers.
2. **NGVM**. In the ngvm-libretro checkout run `NGVM_BUILD_PAGED=1 UNICORN_SOURCE=/path/to/unicorn UNICORN_LIBRARY=/path/to/libunicorn.so.2 sh libretro/build-h700.sh /path/to/output`. It needs GNU Make, AArch64 Linux GCC and development libraries for zlib and libc, and the bare-metal ARM toolchain (arm-none-eabi GCC, binutils and libgcc) for the phone kernel. Set `CC` to an AArch64 Linux compiler when cross-compiling. Keep the generated warm kernel, build ID and recorder together; changing one invalidates old boot snapshots.
   The folder-backed core also needs the target CPython development headers, its embedding library and `python3-config --embed`. The shipped SP build uses `libpython3.10.so.1.0`. Copy the two build outputs in `library/` to `distribution/runtime/library/`. Rebuild the guest and the host module together. The adapter verifies its file-server entry points against the actual guest kernel.

3. **EKA2L1**. Initialize its submodules with `git submodule update --init --recursive`. Follow its README and `h700/build-source.sh` with CMake, Ninja, GCC/G++ 13 and the AArch64 Linux sysroot. The output core needs the matching H700 frontend and worker. Use `h700/build-player.sh` to compile those against the new core on Linux AArch64 (or an ABI-compatible cross sysroot) with Mesa development libraries. Use the AArch64 GNU C++ library from the target toolchain. The verified input is `libstdcxx-devel_linux-aarch64-13.4.0-h54ca4b8_20.conda` (conda-forge/noarch, SHA-256 `8bebed8bee0f1c89752d576b9bebcf6324368d4381e2c1c2aab7922c2dc6b19b`). Run `aarch64-conda-linux-gnu-strip --strip-unneeded -o libstdc++.so.6 lib/gcc/aarch64-conda-linux-gnu/13.4.0/libstdc++.so.6.0.32` on its library. It supplies GLIBCXX_3.4.32 and runs with the factory libc. The bundled EKA2L1 core and worker load that private library. The installer's seed step derives the Nokia device from the owner's ROM.
4. Replace the corresponding files in `distribution/prebuilt/H700.zip`; replace `distribution/runtime/warm-boot/warm_id.h` with the ID from the same NGVM build. Record the new component hashes and source revisions. Rebuild and check the package. Before tagging a release, boot both cores on H700, check playback and controls, relaunch with a save, and try Apps and the optional compatible tile. A cross-build alone cannot verify the LCD or sound.

See `distribution/notices/` for bundled component notices. The packaging workflow consumes prebuilt ARM binaries. Building all emulator binaries from a blank toolchain is a separate verification step. Engine packaging, game data and user saves have separate lifecycles.

## Planned

Optional Wi-Fi updates from GitHub Releases through N-Gage Menu. Keep the offline path, select assets by hardware/ABI, verify the release manifest, stage an update before switching and preserve games, saves and rollback data. This version does not contact an update server.
