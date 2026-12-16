#!/bin/sh
# ADOS - iki dosyalı, kendi kaynaklarını oluşturan derleme betiği
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BUILD_DIR="$ROOT_DIR/.ados-build"
SRC_DIR="$BUILD_DIR/src"
OBJ_DIR="$BUILD_DIR/obj"

cd "$ROOT_DIR"

if [ "${1:-}" = "clean" ]; then
    rm -rf "$BUILD_DIR" "$ROOT_DIR/AOS.iso" "$ROOT_DIR/kernel.bin"
    echo "ADOS build files removed."
    exit 0
fi

if [ "$#" -gt 0 ]; then
    echo "Usage: ./build.sh [clean]" >&2
    exit 2
fi

for tool in nasm gcc ld grub-mkrescue; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "Error: '$tool' is required but was not found." >&2
        echo "Install the build dependencies listed in README.md." >&2
        exit 1
    fi
done

mkdir -p "$SRC_DIR/include" "$OBJ_DIR" "$BUILD_DIR/isodir/boot/grub"

cat > "$SRC_DIR/types.h" <<'EOF'
#ifndef ADOS_TYPES_H
#define ADOS_TYPES_H

typedef unsigned char  uint8;
typedef unsigned short uint16;
typedef unsigned int   uint32;
typedef char *string;

#endif
EOF

cat > "$SRC_DIR/system.h" <<'EOF'
#ifndef ADOS_SYSTEM_H
#define ADOS_SYSTEM_H
#include "types.h"

uint8 inportb(uint16 port);
void outportb(uint16 port, uint8 value);

#endif
EOF

cat > "$SRC_DIR/system.c" <<'EOF'
#include "system.h"

uint8 inportb(uint16 port)
{
    uint8 value;
    __asm__ __volatile__("inb %1, %0" : "=a"(value) : "dN"(port));
    return value;
}

void outportb(uint16 port, uint8 value)
{
    __asm__ __volatile__("outb %0, %1" : : "a"(value), "dN"(port));
}
EOF

cat > "$SRC_DIR/string.h" <<'EOF'
#ifndef ADOS_STRING_H
#define ADOS_STRING_H
#include "types.h"

uint16 strlength(string text);
uint8 strEql(string first, string second);

#endif
EOF

cat > "$SRC_DIR/string.c" <<'EOF'
#include "string.h"

uint16 strlength(string text)
{
    uint16 length = 0;
    if (text == 0)
        return 0;

    while (text[length] != '\0')
        ++length;

    return length;
}

uint8 strEql(string first, string second)
{
    uint16 i = 0;

    if (first == 0 || second == 0)
        return 0;

    while (first[i] != '\0' && second[i] != '\0') {
        if (first[i] != second[i])
            return 0;
        ++i;
    }

    return (uint8)(first[i] == second[i]);
}
EOF

cat > "$SRC_DIR/screen.h" <<'EOF'
#ifndef ADOS_SCREEN_H
#define ADOS_SCREEN_H
#include "types.h"
#include "system.h"

void clearScreen(void);
void printch(char character);
void print(string text);

#endif
EOF

cat > "$SRC_DIR/screen.c" <<'EOF'
#include "screen.h"

#define VGA_MEMORY ((volatile uint8 *)0xB8000)
#define SCREEN_WIDTH 80
#define SCREEN_HEIGHT 25
#define VGA_COLOR 0x0F

static uint16 cursor_x = 0;
static uint16 cursor_y = 0;

static void updateCursor(void)
{
    uint16 position = (uint16)(cursor_y * SCREEN_WIDTH + cursor_x);

    outportb(0x3D4, 14);
    outportb(0x3D5, (uint8)(position >> 8));
    outportb(0x3D4, 15);
    outportb(0x3D5, (uint8)(position & 0xFF));
}

static void putCharacter(uint16 x, uint16 y, char character)
{
    uint16 index = (uint16)((y * SCREEN_WIDTH + x) * 2);
    VGA_MEMORY[index] = (uint8)character;
    VGA_MEMORY[index + 1] = VGA_COLOR;
}

static void scrollScreen(void)
{
    uint16 row;

    for (row = 1; row < SCREEN_HEIGHT; ++row) {
        uint16 column;
        for (column = 0; column < SCREEN_WIDTH; ++column) {
            uint16 source = (uint16)((row * SCREEN_WIDTH + column) * 2);
            uint16 target = (uint16)(((row - 1) * SCREEN_WIDTH + column) * 2);
            VGA_MEMORY[target] = VGA_MEMORY[source];
            VGA_MEMORY[target + 1] = VGA_MEMORY[source + 1];
        }
    }

    for (row = 0; row < SCREEN_WIDTH; ++row)
        putCharacter(row, SCREEN_HEIGHT - 1, ' ');

    cursor_y = SCREEN_HEIGHT - 1;
}

static void keepCursorInBounds(void)
{
    if (cursor_x >= SCREEN_WIDTH) {
        cursor_x = 0;
        ++cursor_y;
    }

    if (cursor_y >= SCREEN_HEIGHT)
        scrollScreen();
}

void clearScreen(void)
{
    uint16 row;

    for (row = 0; row < SCREEN_HEIGHT; ++row) {
        uint16 column;
        for (column = 0; column < SCREEN_WIDTH; ++column)
            putCharacter(column, row, ' ');
    }

    cursor_x = 0;
    cursor_y = 0;
    updateCursor();
}

void printch(char character)
{
    if (character == '\n') {
        cursor_x = 0;
        ++cursor_y;
    } else if (character == '\r') {
        cursor_x = 0;
    } else if (character == '\b') {
        if (cursor_x > 0) {
            --cursor_x;
        } else if (cursor_y > 0) {
            --cursor_y;
            cursor_x = SCREEN_WIDTH - 1;
        }
        putCharacter(cursor_x, cursor_y, ' ');
    } else if (character == '\t') {
        uint8 spaces = (uint8)(4 - (cursor_x % 4));
        while (spaces-- > 0)
            printch(' ');
        return;
    } else if ((uint8)character >= 32) {
        putCharacter(cursor_x, cursor_y, character);
        ++cursor_x;
    }

    keepCursorInBounds();
    updateCursor();
}

void print(string text)
{
    uint16 i = 0;

    if (text == 0)
        return;

    while (text[i] != '\0') {
        printch(text[i]);
        ++i;
    }
}
EOF

cat > "$SRC_DIR/kb.h" <<'EOF'
#ifndef ADOS_KB_H
#define ADOS_KB_H
#include "types.h"

string readStr(void);

#endif
EOF

cat > "$SRC_DIR/kb.c" <<'EOF'
#include "kb.h"
#include "screen.h"
#include "system.h"

#define KEYBOARD_DATA 0x60
#define KEYBOARD_STATUS 0x64
#define INPUT_SIZE 256

static char keyCharacter(uint8 code, uint8 shift, uint8 caps)
{
    static const char normal[59] = {
        0, 27, '1','2','3','4','5','6','7','8','9','0','-','=','\b','\t',
        'q','w','e','r','t','y','u','i','o','p','[',']','\n',0,
        'a','s','d','f','g','h','j','k','l',';','\'','`',0,'\\',
        'z','x','c','v','b','n','m',',','.','/',0,'*',0,' '
    };
    static const char upper[59] = {
        0, 27, '!','@','#','$','%','^','&','*','(',')','_','+','\b','\t',
        'Q','W','E','R','T','Y','U','I','O','P','{','}','\n',0,
        'A','S','D','F','G','H','J','K','L',':','"','~',0,'|',
        'Z','X','C','V','B','N','M','<','>','?',0,'*',0,' '
    };
    char result;

    if (code >= sizeof(normal))
        return 0;

    result = (shift ? upper : normal)[code];

    if (result >= 'a' && result <= 'z' && (shift ^ caps))
        result = (char)(result - 'a' + 'A');

    return result;
}

string readStr(void)
{
    static char buffer[INPUT_SIZE];
    uint16 length = 0;
    uint8 shift = 0;
    uint8 caps = 0;

    buffer[0] = '\0';

    for (;;) {
        uint8 code;

        if ((inportb(KEYBOARD_STATUS) & 1) == 0)
            continue;

        code = inportb(KEYBOARD_DATA);

        if (code == 0x2A || code == 0x36) {
            shift = 1;
            continue;
        }
        if (code == 0xAA || code == 0xB6) {
            shift = 0;
            continue;
        }
        if (code == 0x3A) {
            caps = (uint8)!caps;
            continue;
        }

        /* Release codes and extended-key prefix are not printable. */
        if ((code & 0x80) != 0 || code == 0xE0)
            continue;

        {
            char value = keyCharacter(code, shift, caps);

            if (value == '\n') {
                printch('\n');
                buffer[length] = '\0';
                return buffer;
            }

            if (value == '\b') {
                if (length > 0) {
                    --length;
                    buffer[length] = '\0';
                    printch('\b');
                }
                continue;
            }

            if (value >= 32 && length < INPUT_SIZE - 1) {
                buffer[length++] = value;
                buffer[length] = '\0';
                printch(value);
            }
        }
    }
}
EOF

cat > "$SRC_DIR/kernel.c" <<'EOF'
#include "screen.h"
#include "kb.h"
#include "string.h"

void kmain(void)
{
    clearScreen();
    print("Welcome to ADOS!\n");
    print("Type 'help' to see available commands.\n");

    for (;;) {
        string command;

        print("\nADOS> ");
        command = readStr();

        if (strEql(command, "help")) {
            print("\nCommands:\n");
            print("  help    - Show commands\n");
            print("  clear   - Clear the screen\n");
            print("  cmd     - Check the shell\n");
            print("  version - Show version\n");
            print("  about   - About ADOS\n");
        } else if (strEql(command, "clear")) {
            clearScreen();
        } else if (strEql(command, "cmd")) {
            print("\nADOS command shell is running.\n");
        } else if (strEql(command, "version")) {
            print("\nADOS 0.2 (development build)\n");
        } else if (strEql(command, "about")) {
            print("\nADOS is a small educational x86 operating-system project.\n");
        } else if (command[0] != '\0') {
            print("\nUnknown command. Type 'help' for help.\n");
        }
    }
}
EOF

cat > "$SRC_DIR/kernel.asm" <<'EOF'
bits 32

section .multiboot
align 8
header_start:
    dd 0xe85250d6
    dd 0
    dd header_end - header_start
    dd -(0xe85250d6 + 0 + (header_end - header_start))
    dw 0
    dw 0
    dd 8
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
    cli
    mov esp, stack_top
    xor ebp, ebp
    call kmain

.hang:
    cli
    hlt
    jmp .hang
EOF

cat > "$BUILD_DIR/link.ld" <<'EOF'
OUTPUT_FORMAT(elf32-i386)
ENTRY(start)

SECTIONS
{
    . = 1M;

    .multiboot ALIGN(8) :
    {
        KEEP(*(.multiboot))
    }

    .text ALIGN(4K) :
    {
        *(.text*)
    }

    .rodata ALIGN(4K) :
    {
        *(.rodata*)
    }

    .data ALIGN(4K) :
    {
        *(.data*)
    }

    .bss ALIGN(4K) :
    {
        *(COMMON)
        *(.bss*)
    }
}
EOF

echo "[1/4] Assembling boot code..."
nasm -f elf32 "$SRC_DIR/kernel.asm" -o "$OBJ_DIR/kernel_asm.o"

FLAGS="-m32 -std=gnu99 -ffreestanding -fno-pie -fno-stack-protector -fno-builtin -Wall -Wextra"

echo "[2/4] Compiling C sources..."
gcc $FLAGS -I"$SRC_DIR" -c "$SRC_DIR/kernel.c" -o "$OBJ_DIR/kernel.o"
gcc $FLAGS -I"$SRC_DIR" -c "$SRC_DIR/kb.c" -o "$OBJ_DIR/kb.o"
gcc $FLAGS -I"$SRC_DIR" -c "$SRC_DIR/screen.c" -o "$OBJ_DIR/screen.o"
gcc $FLAGS -I"$SRC_DIR" -c "$SRC_DIR/string.c" -o "$OBJ_DIR/string.o"
gcc $FLAGS -I"$SRC_DIR" -c "$SRC_DIR/system.c" -o "$OBJ_DIR/system.o"

echo "[3/4] Linking kernel..."
ld -m elf_i386 -T "$BUILD_DIR/link.ld" -nostdlib -o "$ROOT_DIR/kernel.bin" \
    "$OBJ_DIR/kernel_asm.o" "$OBJ_DIR/kernel.o" "$OBJ_DIR/kb.o" \
    "$OBJ_DIR/screen.o" "$OBJ_DIR/string.o" "$OBJ_DIR/system.o"

echo "[4/4] Creating bootable ISO..."
cp "$ROOT_DIR/kernel.bin" "$BUILD_DIR/isodir/boot/kernel.bin"

cat > "$BUILD_DIR/isodir/boot/grub/grub.cfg" <<'EOF'
set timeout=0
set default=0

menuentry "ADOS" {
    multiboot2 /boot/kernel.bin
    boot
}
EOF

grub-mkrescue -o "$ROOT_DIR/AOS.iso" "$BUILD_DIR/isodir"

echo "Build completed successfully: AOS.iso"
echo "Run with: qemu-system-i386 -cdrom AOS.iso"
