# Native helpers

There are three small C components. The Python app works without them, falling back to cuts, a live tint and no
boot screen, but they carry the motion, 3D and boot experience. The prebuilt ARM binaries live in `app/`, with
their digests in [`SHA256SUMS`](SHA256SUMS).

| Component | Output | Purpose | Toolchain |
|---|---|---|---|
| [`ui_transition/`](ui_transition/) | `app/artifacts/ui_transition.so` | NEON row compositor for slide and fade transitions, loaded with `ctypes` | clang 18 + lld, uClibc ARM sysroot matching the printer |
| [`tint_worker/`](tint_worker/) | `app/hero_tint_worker` | Bakes filament-tinted hero frames into the cache at nice +19. Exits if the app exits or `MemAvailable` drops below its floor (63 MiB, or 44 MiB in adaptive mode). | `arm-linux-gnueabihf-gcc`, static, zlib 1.3.1 (fetched and checksum-verified) |
| [`boot_player/`](boot_player/) | `app/boot-player` | Draws the boot and Wi-Fi wait screen straight to fb0 before Python starts, and hands its last frame to the app | `arm-linux-gnueabihf-gcc`, static |

All targets build for `-mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard`.

```sh
native/ui_transition/build.sh     # SYSROOT=/path/to/uclibc-sysroot (or LVGL_WORK=<dir containing sysroot/>)
native/tint_worker/build.sh       # also builds a host binary under native/tint_worker/build/ for tests
native/boot_player/build.sh       # regenerates boot-layout.h from app/hero_layout.py first
```

Each script writes into `app/` by default. Set `OUT=<dir>` to build elsewhere. After rebuilding, update
`native/SHA256SUMS` and run `scripts/verify.sh --update`.

## Boot assets

`boot_player/build_frames.py` bakes `app/boot-assets/` from the Home turntable: panel-native rotated frames,
the status plates, the pulse animation and the SSID glyph atlas. It needs Python 3 with Pillow and the icon
pipeline in [`tools/icons`](../tools/icons/) (run its `build.sh` first).

```sh
python3 native/boot_player/build_frames.py            # reads app/hero/kobra_printer, writes native/boot_player/out/
cp native/boot_player/out/*.raw native/boot_player/out/*.lvraw native/boot_player/out/hero.* app/boot-assets/
```

Rebake the boot assets whenever the hero pack changes, or the boot-to-Home handoff will no longer match pixel
for pixel.
