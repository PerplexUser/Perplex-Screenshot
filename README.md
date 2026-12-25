# Perplex-Screenshot
# Since Windows 11 no longer includes the classic Snipping Tool—and because most Linux distributions also lack such a feature—I created this screenshot tool.
# Perplex Screenshot 1.0.0

A small English-language screenshot tool for Linux Mint, Ubuntu and Debian.

**Developer** Michael Lappenbusch  
[**© by www.perplex.click**](https://www.perplex.click/)

[Installationsanleitung auf Deutsch](INSTALL-DE.md)

![Perplex Screenshot main window](docs/overview.png)

## Install the Debian package

Open a terminal in the folder containing the downloaded package and run

```sh
sudo apt install ./perplex-screenshot_1.0.0_all.deb
```

Open **Perplex Screenshot** from the applications menu or run
`perplex-screenshot` in your desktop session. Run the application as your
regular user. The architecture-independent package uses your distribution's
Python 3, PyQt5, Qt SVG and Wayland plugins, PyGObject and XDG desktop portal.
APT resolves these dependencies from your configured package sources.

To uninstall, run `sudo apt remove perplex-screenshot`. Images you saved yourself
stay in their original folders.

## Take a screenshot

1. Choose **Full screen** or **Area**. Use **Delay** to select **Off**, **3 s**, **5 s** or **10 s**.
2. Click **New**. The app hides before capturing. If you picked a delay, a small timer appears with a **Cancel** button.
3. In **Area** mode, drag across the frozen image and release to capture the rectangle. Drag in either direction. Press **Esc** or right-click to cancel.
4. Choose **Copy** to put the image on the clipboard, or **Save as…** to write a PNG. The preview is scaled to fit. The saved image and clipboard keep the original pixels.

The preview holds one image. Save it before taking a new one or closing the app.
Cancelling a capture leaves the previous image intact. The app suggests a
timestamped filename, asks before overwriting and remembers the last folder
until you close it.

| Shortcut | Action |
| --- | --- |
| Ctrl+N | New screenshot |
| Ctrl+C | Copy the current image |
| Ctrl+S | Save as PNG |
| F1 | Show Info |
| Esc or right-click | Cancel an area selection |

![Info window with developer and copyright link](docs/info.png)

## Desktop integration and privacy

- On X11 the app reads the desktop through Qt. With multiple displays it combines the frames. For area selection the combined image fits on one display.
- On Wayland, including XWayland, the app requests a frame from the [XDG Screenshot portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Screenshot.html). A compatible screenshot backend for your desktop is required. The desktop may ask you to approve sharing. Its own dialog can use your system language and may affect the exact time at which the image is taken.
- If the direct request fails, **Use system dialog** is available for a manual retry on supported systems. Choose the entire screen there. For **Area**, the app then lets you crop the shared frame. Closing a permission prompt cancels the request.
- Area selection uses a full desktop frame. Some portals keep their own full-size file, even if you crop or cancel. The application leaves portal files alone. Check your desktop's screenshot folder when working with private content.
- Perplex Screenshot does not upload images, monitor the screen in the background or install a service. The credit link opens your browser only when clicked.

## Run the source

Use the distribution's Python interpreter (3.8 or later) and a graphical session.

```sh
sudo apt install python3 python3-pyqt5 libqt5svg5 qtwayland5 python3-gi gir1.2-glib-2.0 xdg-desktop-portal
/usr/bin/python3 -I ./perplex-screenshot
```

If your desktop cannot share a screenshot, check that its XDG portal backend
implements Screenshot. Examples include the GNOME and KDE portal backends.
The app reports failures and keeps your previous preview.

## Test and build

From this source directory, run

```sh
/usr/bin/python3 -m unittest discover -s tests -v
/usr/bin/python3 build.py
```

Tests use Qt's offscreen platform, test windows, generated frames and simulated
portal responses. They do not capture your desktop. The timers run for their
actual durations. The offscreen platform can print window-management warnings.

The build uses `dpkg-deb` from the `dpkg` package and Python's standard library.
It needs no administrator privileges. Both the installable package and source
ZIP appear under `dist/`. The source ZIP contains the launcher, all Python
modules, SVGs, packaging files, tests, documentation and this build script.

For a live integration check, open a window with visible text, capture it in
both modes and confirm that the countdown and app window are absent. Repeat
with a menu open during a delay. Check that the selected region is correct
at the desktop's scale setting, paste the result and reopen the saved PNG.
Under Wayland, also check cancellation in the system sharing prompt.
