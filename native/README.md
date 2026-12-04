# Native helpers

The app bundles several small C components. The Python app works without them, falling back to normal rail navigation, cuts,
full-render slide preparation, a live tint, the compact top-bar status and no boot screen, but they carry the motion, 3D and boot experience. The prebuilt ARM binaries live in `app/`, with
their digests in [`SHA256SUMS`](SHA256SUMS).

| Component | Output | Purpose | Toolchain |
|---|---|---|---|
| [`ui_transition/`](ui_transition/) | `app/artifacts/ui_transition.so` | NEON row compositor for slide and fade transitions and rotation and copies of partial KMS damage. Also runs the native rail flip loop for slides and fades with the GIL released | clang 18 + lld, uClibc ARM sysroot matching the printer |
| [`fx_snapshot/`](fx_snapshot/) | `app/fx_snapshot.so` | `lv_snapshot_take_to_draw_buf` for the stock LVGL, which doesn't export it. Required for cached rail slides, snapshot fades and clipped repair; the deploy packager rejects a build without the pinned binary | clang 18 + LLD 18, uClibc ARM sysroot, LVGL at the pinned commit, stock ARM LVGL for the import check |
| [`hero_codec/`](hero_codec/) | `app/libhero_codec.so` | Decodes raw LZ4 blocks, prepares filament masks and recolours spool icons without the Python GIL | clang 18 + lld, uClibc ARM sysroot, LZ4 1.10.0 (checksum-verified) |
| [`hero_display/`](hero_display/) | `app/libhero_display.so` | Composites the live status face onto the printer's own screen in the Home hero, using the pack's per-frame gain and uv layers | clang 18 + lld, uClibc ARM sysroot (plus host `cc` for tests) |
| [`thumb_pixels/`](thumb_pixels/) | `app/libthumb_pixels.so` | Prepares thumbnail pixels and runs the area scaler when the vendor Lanczos scaler is unavailable | clang 18 + lld, uClibc ARM sysroot (plus host `cc` for the scalar fixture) |
| [`snapshot_repair/`](snapshot_repair/) | `app/artifacts/snapshot_repair.so` | Clipped LVGL redraw of a stale slide destination into its retained CMA snapshot page | clang 18 + lld, uClibc ARM sysroot, pinned LVGL source and stock `lv_conf.h` |
| [`tint_worker/`](tint_worker/) | `app/hero_tint_worker` | Bakes filament-tinted hero frames into the cache at nice +19. Exits if the app exits or `MemAvailable` drops below its floor (63 MiB, or 44 MiB in adaptive mode). | `arm-linux-gnueabihf-gcc`, static, zlib 1.3.1 and LZ4 1.10.0 (checksum-verified) |
| [`boot_player/`](boot_player/) | `app/boot-player` | Draws the boot and Wi-Fi wait screen straight to fb0 before Python starts, and hands its last frame to the app | `arm-linux-gnueabihf-gcc`, static |

The tint worker and the Python fallback use LZ4 fast for LZ4 cache entries. The offline Home pack uses
LZ4-HC to reduce its shipped size. Both encoders produce blocks readable by the same decoder.

All targets build for `-mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard`.

```sh
native/ui_transition/build.sh     # SYSROOT=/path/to/uclibc-sysroot (or LVGL_WORK=<dir containing sysroot/>)
native/fx_snapshot/build.sh       # LVGL_WORK holds sysroot/, lvgl-src/, lv_port_linux/ and stock/; checks the pinned SHA-256
native/hero_codec/build.sh        # also builds a host library under native/hero_codec/build/
native/hero_display/build.sh      # SYSROOT=... as above; also builds a host copy under native/hero_display/build/
native/thumb_pixels/build.sh      # SYSROOT=... as above; also builds a host copy under native/thumb_pixels/build/
native/snapshot_repair/build.sh   # LVGL_CONFIG=<dir with the stock lv_conf.h>; LVGL_WORK holds sysroot/, lvgl-src/, stock/
native/tint_worker/build.sh       # also builds a host binary under native/tint_worker/build/ for tests
native/boot_player/build.sh       # regenerates boot-layout.h from app/hero_layout.py first
```

Each script writes into `app/` by default. Set `OUT=<dir>` to build elsewhere. After rebuilding, update
`native/SHA256SUMS` and run `scripts/verify.sh --update`.

For host thumbnail tests, set `KOBRA_THUMB_PIXELS_LIB` to the absolute path of
`native/thumb_pixels/build/libthumb_pixels.so` after building with `--host-only`.

## Boot assets

`boot_player/build_frames.py` bakes `app/boot-assets/` from the Home turntable: panel-native rotated frames,
the status plates, the pulse animation and the SSID glyph atlas. It uses the shipped A8 icon pack in
`app/assets/icons/` and the fixed 24 px coverage mask `boot_player/loader-circle.a8` for the boot-only loader.
The mask was fitted from `boot_player/loader-circle.svg`, which is kept as a source reference.
Install Python 3 with Pillow and Raqm (Ubuntu 24.04's `python3-pil`) and liblz4 to bake from the shipped Home pack.

```sh
python3 native/boot_player/build_frames.py            # reads app/hero/kobra_printer, writes native/boot_player/out/
cp native/boot_player/out/*.raw native/boot_player/out/*.lvraw native/boot_player/out/hero.* app/boot-assets/
bash scripts/verify.sh --update
python3 -B tools/tests/check-home-pack.py
```

Rebake after changing the Home pack, boot fonts or boot icon inputs. The Home pack test rebuilds the boot assets
in a temporary directory and compares them byte for byte with the checked-in bundle.
