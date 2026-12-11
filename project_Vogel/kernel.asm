bits 32

section .multiboot
align 8
header_start:
    dd 0xe85250d6                ; Multiboot 2 Magic Number
    dd 0                         ; Architektur 0 (Protected Mode i386)
    dd header_end - header_start ; Header-Länge
    ; Checksumme: -(Magic + Architektur + Länge)
    dd 0x100000000 - (0xe85250d6 + 0 + (header_end - header_start))

    ; End-Tag (Pflicht)
    dw 0    ; Typ: End
    dw 0    ; Flags
    dd 8    ; Größe
header_end:

section .bss
align 16
stack_bottom:
    resb 16384
stack_top:

section .text
global start
extern kmain

start:
    mov esp, stack_top
    cli
    call kmain

.hang:
    hlt
    jmp .hang
