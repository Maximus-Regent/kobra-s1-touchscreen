.syntax unified
.text
.arm
.global _start
.type _start, %function
_start:
    mov r5, sp
    ldr r1, [r5]
    add r2, r5, #4
    mov r3, #0
    bic sp, sp, #7
    sub sp, sp, #16
    str r3, [sp]
    str r3, [sp, #4]
    str r5, [sp, #8]
    ldr r0, =main
    bl __uClibc_main
    mov r7, #1
    svc #0
.size _start, .-_start
.section .note.GNU-stack,"",%progbits
