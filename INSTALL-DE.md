# Perplex Screenshot installieren

Das gleiche DEB-Paket ist für Linux Mint, Ubuntu und Debian vorgesehen. Die
Bedienoberfläche ist auf Englisch.

## Installation

1. Öffne im Dateimanager den Ordner mit dem heruntergeladenen DEB-Paket.
2. Öffne dort ein Terminal und führe diesen Befehl aus.

   ```sh
   sudo apt install ./perplex-screenshot_1.0.0_all.deb
   ```

3. Starte **Perplex Screenshot** im Anwendungsmenü. Alternativ kannst du im Terminal `perplex-screenshot` eingeben.

APT installiert fehlende Abhängigkeiten aus den eingerichteten Paketquellen.
Das Programm selbst benötigt keine Administratorrechte.

## Bedienung

- **Full screen** nimmt den gesamten Bildschirm auf. **Area** lässt dich den Ausschnitt mit gedrückter linker Maustaste aufziehen.
- Unter **Delay** wählst du **Off** für die sofortige Aufnahme oder **3 s**, **5 s** oder **10 s**.
- Klicke einmal auf **New**. Bei **Area** wählst du den Ausschnitt nach Ablauf der Zeit im eingefrorenen Bild. Mit der rechten Maustaste oder **Esc** brichst du die Auswahl ab.
- **Copy** kopiert das Bild in die Zwischenablage. **Save as…** speichert es als PNG. Speichere die Aufnahme bei Bedarf vor der nächsten Aufnahme oder dem Schließen des Programms.
- **Info** zeigt den Entwickler Michael Lappenbusch und den Link [**© by www.perplex.click**](https://www.perplex.click/).

Unter Wayland benötigt das Programm das Screenshot-Portal der Desktop-Umgebung.
Bei einer Freigabeabfrage kann sich der Aufnahmezeitpunkt verschieben.
Wähle im Systemdialog bei Bedarf den ganzen Bildschirm und bestätige die
Freigabe. Die Bereichsauswahl erfolgt anschließend im Programm. Das System
kann eine eigene vollständige Aufnahme behalten, auch wenn du nur einen
Ausschnitt speicherst.

## Aus dem Quellcode starten

Entpacke das ZIP-Archiv und öffne im entpackten Projektordner ein Terminal.

```sh
sudo apt install python3 python3-pyqt5 libqt5svg5 qtwayland5 python3-gi gir1.2-glib-2.0 xdg-desktop-portal
/usr/bin/python3 -I ./perplex-screenshot
```

Mit `/usr/bin/python3 build.py` kannst du das DEB-Paket und das Quellcode-ZIP
im Unterordner `dist` neu erzeugen.

## Deinstallation

```sh
sudo apt remove perplex-screenshot
```
