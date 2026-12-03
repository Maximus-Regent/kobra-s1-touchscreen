#!/usr/bin/env bash
# Exercise symbol lookup and malloc_trim with the printer's copied ARM libc.
set -euo pipefail
sysroot=/home/z/lvglbuild-work/sysroot
work=$(mktemp -d /home/z/memory-uclibc.XXXXXX)
trap 'rm -r -- "$work"' EXIT
cat > "$work/start.S" <<'ASM'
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
cat > "$work/probe.c" <<'C'
#define _GNU_SOURCE
#include <assert.h>
#include <dlfcn.h>
#include <malloc.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    typedef int (*trim_fn)(size_t);
    assert(dlsym(RTLD_DEFAULT, "__uClibc_main"));
    trim_fn trim = (trim_fn)dlsym(RTLD_DEFAULT, "malloc_trim");
    assert(trim);
    mallopt(M_TRIM_THRESHOLD, -1);
    void *blocks[32];
    for (unsigned i = 0; i < 32; i++) {
        blocks[i] = malloc(64 * 1024);
        assert(blocks[i]);
        memset(blocks[i], 1, 64 * 1024);
    }
    for (unsigned i = 0; i < 32; i++) free(blocks[i]);
    struct mallinfo before = mallinfo();
    int result = trim(0);
    struct mallinfo after = mallinfo();
    printf("uClibc malloc_trim: return %d, arena before %d bytes, arena after %d bytes\n",
           result, before.arena, after.arena);
    assert(after.arena <= before.arena);
    return 0;
}
C
flags=(-target armv7a-unknown-linux-gnueabihf "--sysroot=$sysroot" -mcpu=cortex-a7
       -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -nostdlibinc -isystem "$sysroot/usr/include")
clang-18 "${flags[@]}" -fno-builtin -c "$work/probe.c" -o "$work/probe.o"
clang-18 "${flags[@]}" -c "$work/start.S" -o "$work/start.o"
ld.lld-18 -e _start -dynamic-linker /lib/ld-uClibc.so.1 -z noexecstack \
    -o "$work/trim" "$work/start.o" "$work/probe.o" -L "$sysroot/lib" -l:libc.so.0 -l:libgcc_s.so.1
readelf -d "$work/trim" | awk '/NEEDED/'
qemu-arm -L "$sysroot" "$work/trim"
