nasm -f elf32 kernel.asm -o kasm.o
gcc -m32 -c kernel.c -o kc.o
sudo ld -m elf_i386 -T link.ld -o kernel.bin kasm.o kc.o
sudo sh makeiso.sh
qemu-system-i386 -cdrom AOS.iso


read a