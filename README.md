# Notizen

Alles funktioniert und eine Windows version wird gemacht damit das Projekt auch in Microsoft(R) Windows(R) im zusammenhang von Higer23 geht.

# ADOS – Ein kleines 32-Bit-Betriebssystem

ADOS ist ein Lernprojekt für die Entwicklung eines eigenen Betriebssystem-Kernels. Es startet über **GRUB 2 / Multiboot2**, verwendet einen selbst geschriebenen Kernel in **C** und **x86-Assembly** und stellt eine textbasierte Shell bereit.

> **Projektstatus:** ADOS ist ein experimentelles Betriebssystem. Es ist für QEMU und zum Lernen gedacht, nicht für den produktiven Einsatz oder wichtige Daten.

## Funktionen

- 32-Bit-x86-Kernel mit Multiboot2-Start
- VGA-Textmodus mit 80 × 25 Zeichen
- Automatischer Zeilenumbruch und Scrollen
- PS/2-Tastatureingabe mit Shift, Caps Lock, Enter und Backspace
- Begrenzter Eingabepuffer gegen Überschreiben des Kernel-Speichers
- Shell mit Befehlen und einfacher Argumentverarbeitung
- Echtzeituhr-Abfrage über CMOS/RTC
- Neustart und Anhalten der virtuellen Maschine
- Ein-Kommando-Build: Die benötigten C-, Assembly- und Linker-Dateien werden beim Bauen automatisch erzeugt

## Verfügbare Shell-Befehle

| Befehl | Funktion |
|---|---|
| `help` | Zeigt alle Befehle |
| `clear` | Löscht den Bildschirm |
| `about` | Projektinformationen |
| `version` | Kernel-Version |
| `echo TEXT` | Gibt Text aus |
| `date` | Liest Datum und Uhrzeit der RTC |
| `color` | Ändert die Textfarbe |
| `reboot` | Startet die virtuelle Maschine neu |
| `halt` | Hält die CPU an |

## Voraussetzungen

Empfohlen wird Debian oder Ubuntu. Installiere die Werkzeuge:

```bash
sudo apt update
sudo apt install build-essential gcc-multilib nasm binutils grub-pc-bin grub-common xorriso qemu-system-x86
```

Je nach Linux-Distribution können Paketnamen abweichen.

## Bauen

Repository herunterladen:

```bash
git clone https://github.com/iqdreas/ADOS.git
cd ADOS
```

Build-Skript ausführbar machen und starten:

```bash
chmod +x build.sh
./build.sh
```

Bei erfolgreichem Build liegt die startfähige ISO-Datei unter `AOS.iso`.

## In QEMU starten

```bash
qemu-system-i386 -cdrom AOS.iso
```

Optional mit mehr Arbeitsspeicher:

```bash
qemu-system-i386 -m 128M -cdrom AOS.iso
```

Das Build-Skript startet QEMU absichtlich nicht automatisch. So kannst du die ISO selbst starten oder in einer anderen virtuellen Maschine testen.

## Aufräumen

```bash
./build.sh clean
```

Dadurch werden generierte Quelldateien, Objektdateien, Kernel und ISO entfernt. `README.md` und `build.sh` bleiben erhalten.

## Repository-Struktur

Im Git-Repository werden nur zwei Dateien benötigt:

```text
ADOS/
├── README.md
└── build.sh
```

`build.sh` erstellt beim Build automatisch den Ordner `.ados-build/` mit den temporären Quell- und Build-Dateien. Diese generierten Dateien müssen nicht eingecheckt werden.

## Tastaturlayout

Die aktuelle Tastaturtabelle ist **US-QWERTY**. Auf einer deutschen QWERTZ-Tastatur können einzelne Zeichen deshalb an anderen Positionen liegen. Die Eingabe arbeitet mit klassischen PS/2-Set-1-Scancodes; die Unterstützung hängt bei echter Hardware vom Controller bzw. dessen Kompatibilitätsmodus ab.

## Technische Grenzen

ADOS besitzt derzeit noch keinen vollständigen Interrupt-Controller-/IDT-Aufbau, keinen Scheduler, keinen Prozess- oder Benutzermodus, keine dynamische Speicherverwaltung, keinen Dateisystemtreiber, keine Netzwerkunterstützung und keine grafische Oberfläche. Die Tastatur wird durch Polling abgefragt. Die RTC-Ausgabe hängt von der virtuellen Hardware-Uhr ab.

## Sicherheit und Tests

Starte ADOS zunächst ausschließlich in einer virtuellen Maschine. Das Projekt wurde als Lern- und Entwicklungsbasis erstellt. Ein erfolgreicher Compiler-Lauf allein beweist noch nicht, dass es auf jeder virtuellen oder echten Hardware korrekt startet. Vor einer Veröffentlichung sollten ISO-Start, Tastatur, RTC, Neustart und Halt in QEMU getestet werden.

## Lizenz

Solange im Repository keine Lizenzdatei vorhanden ist, ist keine ausdrückliche Open-Source-Lizenz festgelegt. Ergänze eine passende Lizenzdatei, wenn du anderen die Nutzung, Änderung oder Weitergabe erlauben möchtest.

-README.md von Higer23
