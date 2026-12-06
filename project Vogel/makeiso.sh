# 1. Verzeichnisse anlegen
mkdir -p isodir/boot/grub

# 2. Deinen kompilierten Kernel kopieren
cp kernel.bin isodir/boot/kernel.bin

# 3. GRUB-Konfiguration erstellen
cat << 'EOF' > isodir/boot/grub/grub.cfg
set timeout=0
set default=0

menuentry "AOS" {
    multiboot2 /boot/kernel.bin
    boot
}
EOF

# 4. Bootfähiges ISO bauen
grub-mkrescue -o AOS.iso isodir