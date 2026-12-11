nasm -f elf32 kernel.asm -o obj/kasm.o
gcc -m32 -c kernel.c -o obj/kc.o -ffreestanding
gcc -m32 -c include/kb.c -o obj/kb.o -ffreestanding
gcc -m32 -c include/screen.c -o obj/screen.o -ffreestanding
gcc -m32 -c include/string.c -o obj/string.o -ffreestanding
gcc -m32 -c include/system.c -o obj/system.o -ffreestanding

sudo ld -m elf_i386 -T link.ld -o kernel.bin obj/kasm.o obj/kc.o obj/kb.o obj/screen.o obj/string.o obj/system.o
sudo sh makeiso.sh
qemu-system-i386 -cdrom AOS.iso


read a