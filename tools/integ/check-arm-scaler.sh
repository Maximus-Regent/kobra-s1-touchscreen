#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/evidence/arm-scaler"
sysroot=/home/z/lvglbuild-work/sysroot
cat >start.S <<'ASM'
    .text
    .global _start
    .type _start, %function
_start:
    mov fp, #0
    mov lr, #0
    pop {r1}
    mov r2, sp
    mov r3, #0
    push {r2}
    push {r0}
    push {r3}
    ldr r0, =main
    bl __uClibc_main
    udf #0
ASM
cat >lookup.c <<'C'
extern int printf(const char *, ...);
extern void *dlopen(const char *, int);
extern void *dlsym(void *, const char *);
extern char *dlerror(void);

static void lookup(void *library, const char *name)
{
    dlerror();
    void *value = dlsym(library, name);
    const char *error = dlerror();
    printf("%s: %p%s%s\n", name, value, error ? " " : "", error ? error : "");
}

int main(void)
{
    void *util = dlopen("./libavutil.so.57", 0x102);
    if (!util) {
        printf("libavutil: %s\n", dlerror());
        return 1;
    }
    lookup(util, "av_get_pix_fmt");
    void *scale = dlopen("./libswscale.so.6", 2);
    if (!scale) {
        printf("libswscale: %s\n", dlerror());
        return 2;
    }
    lookup(scale, "sws_getContext");
    lookup(scale, "sws_freeContext");
    lookup(scale, "sws_scale");
    return 0;
}
C
flags=(-target armv7a-unknown-linux-gnueabihf "--sysroot=$sysroot" -mcpu=cortex-a7
       -mfpu=neon-vfpv4 -mfloat-abi=hard -marm)
clang-18 "${flags[@]}" -fno-builtin -c lookup.c -o lookup.o
clang-18 "${flags[@]}" -c start.S -o start.o
ld.lld-18 -e _start -dynamic-linker /lib/ld-uClibc.so.1 -z noexecstack \
    -o lookup start.o lookup.o -L "$sysroot/lib" -l:libc.so.0 -l:libgcc_s.so.1
readelf -d libavutil.so.57 libswscale.so.6 > dynamic.txt
readelf --dyn-syms --wide libavutil.so.57 libswscale.so.6 > symbols.txt
qemu-arm -L "$sysroot" -E "LD_LIBRARY_PATH=$PWD" ./lookup | tee qemu.log
