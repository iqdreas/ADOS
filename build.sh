#!/bin/sh
# ADOS build system - erzeugt alle benoetigten Quelldateien automatisch.
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BUILD_DIR="$ROOT_DIR/.ados-build"
SRC_DIR="$BUILD_DIR/src"
OBJ_DIR="$BUILD_DIR/obj"
ISO_DIR="$BUILD_DIR/isodir"

cd "$ROOT_DIR"

usage() {
    echo "Verwendung: ./build.sh [clean]"
}

if [ "${1:-}" = "clean" ]; then
    rm -rf "$BUILD_DIR" "$ROOT_DIR/AOS.iso" "$ROOT_DIR/kernel.bin"
    echo "Build-Dateien wurden entfernt."
    exit 0
fi

if [ "$#" -ne 0 ]; then
    usage >&2
    exit 2
fi

require_tool() {
    if ! command -v "$1" >/dev/null 2>&1; then
        echo "Fehler: Das Programm '$1' wurde nicht gefunden." >&2
        echo "Bitte installiere die in README.md genannten Pakete." >&2
        exit 1
    fi
}

for tool in gcc ld nasm grub-mkrescue; do
    require_tool "$tool"
done

mkdir -p "$SRC_DIR" "$OBJ_DIR" "$ISO_DIR/boot/grub"

cat > "$SRC_DIR/boot.asm" <<'ASM'
bits 32

section .multiboot
align 8
mb2_header:
    dd 0xe85250d6
    dd 0
    dd mb2_header_end - mb2_header
    dd -(0xe85250d6 + 0 + (mb2_header_end - mb2_header))
    dw 0
    dw 0
    dd 8
mb2_header_end:

section .bss
align 16
stack_bottom:
    resb 16384
stack_top:

section .text
global _start
extern kernel_main

_start:
    cli
    mov esp, stack_top
    xor ebp, ebp
    push ebx
    push eax
    call kernel_main

.hang:
    cli
    hlt
    jmp .hang
ASM

cat > "$SRC_DIR/linker.ld" <<'LD'
OUTPUT_FORMAT(elf32-i386)
ENTRY(_start)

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
LD

cat > "$SRC_DIR/kernel.c" <<'C'
/*
 * ADOS Kernel
 * Ein kompakter, freistehender 32-Bit-Kernel fuer Lernzwecke.
 */
typedef unsigned char  u8;
typedef unsigned short u16;
typedef unsigned int   u32;
typedef signed int     i32;

#define VGA_WIDTH  80
#define VGA_HEIGHT 25
#define VGA_MEMORY ((volatile u16 *)0xB8000)
#define INPUT_LIMIT 127

static u16 cursor_x = 0;
static u16 cursor_y = 0;
static u8 text_attribute = 0x0F;

/* -------------------- Hardware-Zugriff -------------------- */

static inline u8 inb(u16 port)
{
    u8 value;
    __asm__ volatile ("inb %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}

static inline void outb(u16 port, u8 value)
{
    __asm__ volatile ("outb %0, %1" : : "a"(value), "Nd"(port));
}

static void cpu_halt(void)
{
    for (;;) {
        __asm__ volatile ("cli; hlt");
    }
}

/* -------------------- VGA-Konsole -------------------- */

static void update_cursor(void)
{
    u16 position = (u16)(cursor_y * VGA_WIDTH + cursor_x);
    outb(0x3D4, 14);
    outb(0x3D5, (u8)(position >> 8));
    outb(0x3D4, 15);
    outb(0x3D5, (u8)position);
}

static void put_cell(u16 x, u16 y, char ch)
{
    VGA_MEMORY[y * VGA_WIDTH + x] =
        (u16)(((u16)text_attribute << 8) | (u8)ch);
}

static void scroll_screen(void)
{
    u32 i;

    for (i = 0; i < (VGA_WIDTH * (VGA_HEIGHT - 1)); ++i)
        VGA_MEMORY[i] = VGA_MEMORY[i + VGA_WIDTH];

    for (i = VGA_WIDTH * (VGA_HEIGHT - 1); i < VGA_WIDTH * VGA_HEIGHT; ++i)
        VGA_MEMORY[i] = (u16)(((u16)text_attribute << 8) | ' ');

    cursor_y = VGA_HEIGHT - 1;
}

static void normalize_cursor(void)
{
    if (cursor_x >= VGA_WIDTH) {
        cursor_x = 0;
        ++cursor_y;
    }

    if (cursor_y >= VGA_HEIGHT)
        scroll_screen();
}

static void console_clear(void)
{
    u32 i;
    for (i = 0; i < VGA_WIDTH * VGA_HEIGHT; ++i)
        VGA_MEMORY[i] = (u16)(((u16)text_attribute << 8) | ' ');

    cursor_x = 0;
    cursor_y = 0;
    update_cursor();
}

static void console_putc(char ch)
{
    if (ch == '\n') {
        cursor_x = 0;
        ++cursor_y;
    } else if (ch == '\r') {
        cursor_x = 0;
    } else if (ch == '\b') {
        if (cursor_x > 0) {
            --cursor_x;
        } else if (cursor_y > 0) {
            --cursor_y;
            cursor_x = VGA_WIDTH - 1;
        }
        put_cell(cursor_x, cursor_y, ' ');
    } else if (ch == '\t') {
        u8 count = (u8)(4 - (cursor_x % 4));
        while (count--)
            console_putc(' ');
        return;
    } else if ((u8)ch >= 32) {
        put_cell(cursor_x, cursor_y, ch);
        ++cursor_x;
    }

    normalize_cursor();
    update_cursor();
}

static void console_write(const char *text)
{
    if (!text)
        return;

    while (*text)
        console_putc(*text++);
}

static void console_write_line(const char *text)
{
    console_write(text);
    console_putc('\n');
}

static void console_write_u32(u32 value)
{
    char digits[11];
    u32 count = 0;

    if (value == 0) {
        console_putc('0');
        return;
    }

    while (value && count < sizeof(digits)) {
        digits[count++] = (char)('0' + (value % 10));
        value /= 10;
    }

    while (count)
        console_putc(digits[--count]);
}

/* -------------------- Zeichenketten -------------------- */

static int str_equal(const char *a, const char *b)
{
    u32 i = 0;

    if (!a || !b)
        return 0;

    while (a[i] && b[i]) {
        if (a[i] != b[i])
            return 0;
        ++i;
    }

    return a[i] == b[i];
}

static int str_starts_with(const char *text, const char *prefix)
{
    u32 i = 0;
    while (prefix[i]) {
        if (text[i] != prefix[i])
            return 0;
        ++i;
    }
    return 1;
}

static char *skip_spaces(char *text)
{
    while (*text == ' ' || *text == '\t')
        ++text;
    return text;
}

/* -------------------- PS/2-Tastatur -------------------- */

static const char keymap[128] = {
    [1] = 27,
    [2] = '1', [3] = '2', [4] = '3', [5] = '4', [6] = '5',
    [7] = '6', [8] = '7', [9] = '8', [10] = '9', [11] = '0',
    [12] = '-', [13] = '=', [14] = '\b', [15] = '\t',
    [16] = 'q', [17] = 'w', [18] = 'e', [19] = 'r', [20] = 't',
    [21] = 'y', [22] = 'u', [23] = 'i', [24] = 'o', [25] = 'p',
    [26] = '[', [27] = ']', [28] = '\n',
    [30] = 'a', [31] = 's', [32] = 'd', [33] = 'f', [34] = 'g',
    [35] = 'h', [36] = 'j', [37] = 'k', [38] = 'l',
    [39] = ';', [40] = '\'', [41] = '`', [43] = '\\',
    [44] = 'z', [45] = 'x', [46] = 'c', [47] = 'v', [48] = 'b',
    [49] = 'n', [50] = 'm', [51] = ',', [52] = '.', [53] = '/',
    [55] = '*', [57] = ' '
};

static const char shifted_keymap[128] = {
    [1] = 27,
    [2] = '!', [3] = '@', [4] = '#', [5] = '$', [6] = '%',
    [7] = '^', [8] = '&', [9] = '*', [10] = '(', [11] = ')',
    [12] = '_', [13] = '+', [14] = '\b', [15] = '\t',
    [16] = 'Q', [17] = 'W', [18] = 'E', [19] = 'R', [20] = 'T',
    [21] = 'Y', [22] = 'U', [23] = 'I', [24] = 'O', [25] = 'P',
    [26] = '{', [27] = '}', [28] = '\n',
    [30] = 'A', [31] = 'S', [32] = 'D', [33] = 'F', [34] = 'G',
    [35] = 'H', [36] = 'J', [37] = 'K', [38] = 'L',
    [39] = ':', [40] = '"', [41] = '~', [43] = '|',
    [44] = 'Z', [45] = 'X', [46] = 'C', [47] = 'V', [48] = 'B',
    [49] = 'N', [50] = 'M', [51] = '<', [52] = '>', [53] = '?',
    [55] = '*', [57] = ' '
};

static char keyboard_read_char(void)
{
    static u8 shift = 0;
    static u8 caps_lock = 0;

    for (;;) {
        u8 scan;

        if ((inb(0x64) & 1) == 0)
            continue;

        scan = inb(0x60);

        if (scan == 0xE0)
            continue;

        if (scan == 0x2A || scan == 0x36) {
            shift = 1;
            continue;
        }

        if (scan == 0xAA || scan == 0xB6) {
            shift = 0;
            continue;
        }

        if (scan == 0x3A) {
            caps_lock = (u8)!caps_lock;
            continue;
        }

        if (scan & 0x80)
            continue;

        if (scan >= 128)
            continue;

        {
            char ch = shift ? shifted_keymap[scan] : keymap[scan];

            if (ch >= 'a' && ch <= 'z' && (shift ^ caps_lock))
                ch = (char)(ch - 'a' + 'A');

            if (ch)
                return ch;
        }
    }
}

static void keyboard_read_line(char *buffer, u32 capacity)
{
    u32 length = 0;

    if (capacity == 0)
        return;

    buffer[0] = '\0';

    for (;;) {
        char ch = keyboard_read_char();

        if (ch == '\n') {
            console_putc('\n');
            buffer[length] = '\0';
            return;
        }

        if (ch == '\b') {
            if (length > 0) {
                --length;
                buffer[length] = '\0';
                console_putc('\b');
            }
            continue;
        }

        if (ch >= 32 && length < capacity - 1) {
            buffer[length++] = ch;
            buffer[length] = '\0';
            console_putc(ch);
        }
    }
}

/* -------------------- Echtzeituhr (CMOS/RTC) -------------------- */

static u8 cmos_read(u8 reg)
{
    outb(0x70, reg);
    return inb(0x71);
}

static u8 from_bcd(u8 value)
{
    return (u8)(((value >> 4) * 10) + (value & 0x0F));
}

static void rtc_wait_update(void)
{
    while (cmos_read(0x0A) & 0x80)
        ;
}

static void command_date(void)
{
    u8 second, minute, hour, day, month, year, status_b;

    rtc_wait_update();
    second = cmos_read(0x00);
    minute = cmos_read(0x02);
    hour = cmos_read(0x04);
    day = cmos_read(0x07);
    month = cmos_read(0x08);
    year = cmos_read(0x09);
    status_b = cmos_read(0x0B);

    if ((status_b & 0x04) == 0) {
        second = from_bcd(second);
        minute = from_bcd(minute);
        hour = (u8)((from_bcd((u8)(hour & 0x7F))) | (hour & 0x80));
        day = from_bcd(day);
        month = from_bcd(month);
        year = from_bcd(year);
    }

    if ((status_b & 0x02) == 0) {
        u8 pm = (u8)(hour & 0x80);
        hour &= 0x7F;
        if (pm)
            hour = (u8)((hour + 12) % 24);
        else if (hour == 12)
            hour = 0;
    }

    console_write("RTC: ");
    if (day < 10) console_putc('0');
    console_write_u32(day);
    console_putc('.');
    if (month < 10) console_putc('0');
    console_write_u32(month);
    console_putc('.');
    console_write_u32(2000 + year);
    console_write("  ");
    if (hour < 10) console_putc('0');
    console_write_u32(hour);
    console_putc(':');
    if (minute < 10) console_putc('0');
    console_write_u32(minute);
    console_putc(':');
    if (second < 10) console_putc('0');
    console_write_u32(second);
    console_putc('\n');
}

/* -------------------- Systemfunktionen -------------------- */

static void system_reboot(void)
{
    u32 timeout = 100000;

    console_write_line("Neustart wird ausgefuehrt...");

    while (inb(0x64) & 0x02) {
        if (--timeout == 0)
            break;
    }

    outb(0x64, 0xFE);
    cpu_halt();
}

static void command_help(void)
{
    console_write_line("");
    console_write_line("Verfuegbare Befehle:");
    console_write_line("  help          - Diese Hilfe anzeigen");
    console_write_line("  clear         - Bildschirm leeren");
    console_write_line("  about         - Projektinformationen");
    console_write_line("  version       - Kernel-Version anzeigen");
    console_write_line("  echo TEXT     - Text ausgeben");
    console_write_line("  date          - Datum und Uhrzeit der RTC");
    console_write_line("  color         - Textfarbe wechseln");
    console_write_line("  reboot        - System neu starten");
    console_write_line("  halt          - CPU anhalten");
}

static void shell_execute(char *line)
{
    char *argument = skip_spaces(line);

    if (*argument == '\0')
        return;

    if (str_equal(argument, "help")) {
        command_help();
    } else if (str_equal(argument, "clear")) {
        console_clear();
    } else if (str_equal(argument, "about")) {
        console_write_line("ADOS ist ein experimenteller 32-Bit-x86-Kernel.");
        console_write_line("Geschrieben in C und Assembly zu Lernzwecken.");
    } else if (str_equal(argument, "version")) {
        console_write_line("ADOS Kernel 0.3-dev | x86 32-bit | Multiboot2");
    } else if (str_starts_with(argument, "echo ")) {
        console_write_line(argument + 5);
    } else if (str_equal(argument, "echo")) {
        console_putc('\n');
    } else if (str_equal(argument, "date")) {
        command_date();
    } else if (str_equal(argument, "color")) {
        text_attribute = (text_attribute == 0x0F) ? 0x0A : 0x0F;
        console_write_line("Textfarbe wurde umgeschaltet.");
    } else if (str_equal(argument, "reboot")) {
        system_reboot();
    } else if (str_equal(argument, "halt")) {
        console_write_line("ADOS wurde angehalten. Neustart ueber QEMU.");
        cpu_halt();
    } else {
        console_write("Unbekannter Befehl: ");
        console_write_line(argument);
        console_write_line("Gib 'help' ein, um die Hilfe zu sehen.");
    }
}

void kernel_main(u32 multiboot_magic, u32 multiboot_info)
{
    char input[INPUT_LIMIT + 1];

    (void)multiboot_info;

    console_clear();
    console_write_line("========================================");
    console_write_line("                 ADOS");
    console_write_line("       Advanced Development OS");
    console_write_line("========================================");
    console_write_line("Kernel erfolgreich gestartet.");
    console_write("Multiboot2: ");

    if (multiboot_magic == 0x36D76289)
        console_write_line("OK");
    else
        console_write_line("Warnung: Magic-Wert unerwartet");

    console_write_line("Schreibe 'help' fuer alle Befehle.");

    for (;;) {
        console_write("\nADOS> ");
        keyboard_read_line(input, sizeof(input));
        shell_execute(input);
    }
}
C

CFLAGS="-m32 -std=gnu99 -ffreestanding -fno-pie -fno-pic -fno-stack-protector -fno-builtin -fno-asynchronous-unwind-tables -Wall -Wextra -Werror -O2"

echo "[1/4] Assembly wird uebersetzt..."
nasm -f elf32 "$SRC_DIR/boot.asm" -o "$OBJ_DIR/boot.o"

echo "[2/4] Kernel wird kompiliert..."
gcc $CFLAGS -c "$SRC_DIR/kernel.c" -o "$OBJ_DIR/kernel.o"

echo "[3/4] Kernel wird gelinkt..."
ld -m elf_i386 -T "$SRC_DIR/linker.ld" -nostdlib \
    -o "$ROOT_DIR/kernel.bin" "$OBJ_DIR/boot.o" "$OBJ_DIR/kernel.o"

if command -v grub-file >/dev/null 2>&1; then
    if ! grub-file --is-x86-multiboot2 "$ROOT_DIR/kernel.bin"; then
        echo "Fehler: Der Kernel wurde nicht als Multiboot2 erkannt." >&2
        exit 1
    fi
fi

echo "[4/4] ISO wird erstellt..."
cp "$ROOT_DIR/kernel.bin" "$ISO_DIR/boot/kernel.bin"

cat > "$ISO_DIR/boot/grub/grub.cfg" <<'GRUB'
set timeout=0
set default=0

menuentry "ADOS" {
    multiboot2 /boot/kernel.bin
    boot
}
GRUB

grub-mkrescue -o "$ROOT_DIR/AOS.iso" "$ISO_DIR"

echo ""
echo "Build erfolgreich abgeschlossen."
echo "ISO-Datei: $ROOT_DIR/AOS.iso"
echo "Starten:   qemu-system-i386 -m 128M -cdrom AOS.iso"
