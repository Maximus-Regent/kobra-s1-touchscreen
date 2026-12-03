# Instant navigation fallback

`instant_fx.c` is the frozen L17.1 source for `libinstant_fx.so`. The app tries this library when the default
NEON compositor is unavailable and `KOBRA_INSTANT_NAV_EFFECT` is explicitly set to `slide` or `fade`. The
fallback library is unbundled.

`instant_fx.c` requires the original FX60 `fx60.h` and `fx60.c` for frame geometry and the slide and fade row
kernels. A standalone build from this checkout needs those external sources. For the printer, use clang 18 and
LLD 18 with a matching ARM hard-float uClibc sysroot. Set `FX60_SRC` to the directory with both FX60 files and
`SYSROOT` to the sysroot directory. Run from the repository root in Bash.

```bash
flags=(--target=arm-linux-uclibcgnueabihf --sysroot="$SYSROOT"
       -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -O3 -Wall -Wextra -Werror -fPIC)
clang-18 "${flags[@]}" -I "$FX60_SRC" -c native/instant_fx/instant_fx.c -o instant_fx.o
clang-18 "${flags[@]}" -c "$FX60_SRC/fx60.c" -o fx60.o
ld.lld-18 -shared --hash-style=both --no-undefined -o libinstant_fx.so \
    instant_fx.o fx60.o "$SYSROOT/lib/libc.so.0" "$SYSROOT/lib/libgcc_s.so.1"
```
