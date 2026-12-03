# Third-party notices

This repository is private, and its own code is all rights reserved. It bundles or derives from the following
third-party works, each under its own license.

| Component | Where | License |
|---|---|---|
| [Inter](https://rsms.me/inter/) typeface (Medium, SemiBold, Bold, ExtraBold) | `app/fonts/` | SIL Open Font License 1.1, see [`app/fonts/OFL-LICENSE.txt`](app/fonts/OFL-LICENSE.txt) |
| [Lucide](https://lucide.dev/) icons, SVG sources, pixel-fitted packs and the icon font subset | `tools/icons/src/`, `app/assets/icons/`, `app/assets/lucide-sub.ttf` | ISC, see [`tools/icons/LICENSE`](tools/icons/LICENSE) and [`app/assets/LUCIDE-LICENSE.txt`](app/assets/LUCIDE-LICENSE.txt) |
| [LVGL](https://github.com/lvgl/lvgl) snapshot implementation (`lv_snapshot.c`) | `native/fx_snapshot/`, compiled into `app/fx_snapshot.so` | MIT, see [`native/fx_snapshot/LVGL-LICENCE.txt`](native/fx_snapshot/LVGL-LICENCE.txt) |
| [zlib](https://zlib.net/) 1.3.1 | statically linked into `app/hero_tint_worker` (downloaded and checksum-verified at build time) | zlib License |

Not included, but used at runtime from the printer:

- the Rinkhals LVGL Python binding and Python runtime ([Rinkhals](https://github.com/rinkhals-community/Rinkhals), under its own license);
- vendor libraries under `/ac_lib` (`libswscale`, `libavutil`, `ffmpeg`, the CJK font) that ship with the
  Anycubic firmware.

The 3D renders depict the Anycubic Kobra S1 Combo and ACE Pro. Anycubic, Kobra and ACE are trademarks of their
respective owners. This project isn't affiliated with or endorsed by Anycubic.
