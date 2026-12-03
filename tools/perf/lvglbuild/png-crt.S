/* Minimal uClibc entry point for the cross-built PNG verifier. */
    .syntax unified
    .text
    .global _start
    .type _start,%function
_start:
    mov     fp, #0
    mov     lr, #0
    ldr     r1, [sp]
    add     r2, sp, #4
    mov     r3, #0
    mov     r4, sp
    sub     sp, sp, #16
    str     r3, [sp]
    str     r3, [sp, #4]
    str     r4, [sp, #8]
    ldr     r0, =main
    bl      __uClibc_main
    udf     #0
    .size _start, .-_start
