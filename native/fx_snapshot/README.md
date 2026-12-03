# Snapshot companion

`fx_snapshot.so` supplies `lv_snapshot_take_to_draw_buf` for the stock Rinkhals LVGL, which doesn't export it.
`app/instant_nav.py` loads it from the app root when LVGL lacks the symbol. Without it, the app logs
`Using normal rail navigation` and disables snapshot capture: no cached rail slides, no snapshot fades and no
clipped repair. The deploy packager therefore requires the pinned binary, and the deploy health check rolls back
a build that logs that fallback.

`snapshot.c` compiles the upstream LVGL snapshot implementation, `lv_snapshot.c`, unchanged from LVGL commit
`b9fafb836e1645d5936d48f34be0991d68c40d03`, with `LV_USE_SNAPSHOT` forced on. `lv_conf.h` comes from
lv_port_linux commit `82904b3c672ac03ea7e03e34d05ee174b3052307`. `lv_snapshot.c` is MIT licensed by LVGL Kft
([`LVGL-LICENCE.txt`](LVGL-LICENCE.txt)).

```sh
native/fx_snapshot/build.sh     # LVGL_WORK holds sysroot/, lvgl-src/, lv_port_linux/ and stock/
```

The script checks the LVGL commit and the copied source, verifies the output SHA-256
`b0cab191175b3bdb39dfaafbcb27fb680cf95830a22f84d0b856883d3922a76d`, and checks every imported symbol against the
stock ARM LVGL before writing `app/fx_snapshot.so`. Two independent builds with clang and LLD 18.1.3 reproduced it.

The binary embeds the absolute path of `lv_snapshot.c` from the original build, because LVGL's `LV_ASSERT` records
the source file name. The pinned hash therefore reproduces only when `LVGL_WORK` resolves to the same absolute path
as that build. A different checkout path builds an equivalent library with a different SHA-256, and the script stops
at the hash check. A future rebuild with `-ffile-prefix-map` would remove the path, but it needs a new pin and a new
panel check.
