# ADOS

ADOS, C ve Assembly kullanılarak geliştirilen küçük bir 32-bit x86 işletim sistemi denemesidir. Proje GRUB 2 ve Multiboot2 ile başlar; VGA metin ekranında çalışan temel bir komut satırı sunar.

> **Durum:** Eğitim ve geliştirme amaçlı erken aşamadadır. Günlük kullanım için hazır bir işletim sistemi değildir.

## Özellikler

- 32-bit x86 başlangıç kodu (NASM).
- GRUB 2 / Multiboot2 ile açılış.
- VGA 80×25 metin ekranı.
- Ekranı temizleme, satır sonu ve ekran kaydırma.
- PS/2 klavyeden temel karakter girişi.
- Shift ve Caps Lock desteği.
- Backspace ve Enter desteği.
- Komut satırı komutları:
  - `help` — kullanılabilir komutları gösterir.
  - `clear` — ekranı temizler.
  - `cmd` — komut satırının çalıştığını bildirir.
  - `version` — sürümü gösterir.
  - `about` — proje hakkında bilgi verir.

## Gereksinimler

Debian/Ubuntu tabanlı Linux için:

```bash
sudo apt update
sudo apt install build-essential gcc-multilib nasm binutils grub-pc-bin grub-common xorriso qemu-system-x86
```

Paket isimleri dağıtım sürümüne göre değişebilir.

## Derleme

Depoyu klonla ve proje klasörüne gir:

```bash
git clone https://github.com/Higer23/ADOS.git
cd ADOS
```

`build.sh` dosyasını çalıştırılabilir yap ve derle:

```bash
chmod +x build.sh
./build.sh
```

Başarılı derlemeden sonra `AOS.iso` oluşturulur. QEMU ile çalıştırmak için:

```bash
qemu-system-i386 -cdrom AOS.iso
```

Derleme betiği QEMU'yu kendiliğinden başlatmaz.

## Temizleme

Oluşturulan derleme dosyalarını silmek için:

```bash
./build.sh clean
```

## Proje yapısı

Depoda yalnızca iki ana dosya bulunur:

```text
ADOS/
├── README.md
└── build.sh
```

`build.sh`, C ve Assembly kaynaklarını `.ados-build/` klasöründe otomatik oluşturur, derler ve ISO dosyasını hazırlar. Bu klasör kaynak deposuna eklenmek zorunda değildir; derleme çıktısıdır.

## Klavye

Klavye sürücüsü temel PS/2 Set 1 tarama kodlarını ve US-QWERTY eşlemesini kullanır. Almanca QWERTZ klavyelerde bazı semboller farklı tuşlardan çıkabilir. USB klavyenin PS/2 uyumluluğu emülatör veya donanım ayarlarına bağlıdır.

## Bilinen sınırlar

- Bellek yönetimi, dosya sistemi, süreçler ve kullanıcı modu henüz yoktur.
- Klavye sürücüsü kesme yerine polling kullanır.
- Klavye düzeni şu an US-QWERTY'dir.
- Gerçek donanımda çalışması ayrıca test edilmelidir.

## Lisans

Depoda bir lisans dosyası bulunmadığı sürece kod için açık bir yeniden kullanım lisansı tanımlanmış sayılmaz. Dağıtım yapmadan önce bir lisans seçip ekleyebilirsin.
