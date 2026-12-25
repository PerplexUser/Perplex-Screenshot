"""Small vector controls and shared visual styles."""

from pathlib import Path

from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QFontDatabase, QIcon, QImageReader, QPixmap
from PyQt5.QtWidgets import QPushButton

ASSETS = Path(__file__).with_name("assets")
INK = "#20233b"
MUTED = "#60667f"
ACCENT = "#554be2"

PATHS = {
    "new": '<path d="M12 4v16M4 12h16"/>',
    "screen": '<rect x="2" y="3.5" width="20" height="14" rx="2.5"/>'
              '<path d="M12 18v3M8 21h8"/>',
    "area": '<path d="M3 7V5Q3 3 5 3H7M11 3h2M17 3h2q2 0 2 2v2M21 11v2'
            'M21 17v2q0 2-2 2h-2M13 21h-2M7 21H5q-2 0-2-2v-2M3 13v-2"/>'
            '<path d="M12 9v6M9 12h6"/>',
    "clock": '<circle cx="12" cy="12" r="9.5"/><path d="M12 6.5V12l4 2.2"/>',
    "info": '<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5M12 7.5v.1"/>',
    "save": '<path d="M12 2.5V15M7 10l5 5 5-5M3 15v4q0 2 2 2h14q2 0 2-2v-4"/>',
    "copy": '<rect x="8" y="8" width="13" height="13" rx="2.5"/>'
            '<path d="M4.5 15H4q-1.5 0-1.5-2V5Q2.5 2.5 5 2.5h8q2 0 2 2v.5"/>',
    "close": '<path d="M6 6l12 12M6 18L18 6"/>',
}


def font(size, weight=QFont.Normal):
    f = QFont()
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


def configure_font(app):
    installed = set(QFontDatabase().families())
    for face in ("Inter", "Ubuntu", "Noto Sans", "DejaVu Sans"):
        if face in installed:
            f = QFont(face)
            f.setPixelSize(14)
            app.setFont(f)
            break


def artwork(name, width, height):
    reader = QImageReader(str(ASSETS / (name + ".svg")))
    reader.setScaledSize(QSize(2 * width, 2 * height))
    pixmap = QPixmap.fromImage(reader.read())
    pixmap.setDevicePixelRatio(2)
    return pixmap


def symbol(name, color=INK, padded=False):
    width = 23 if padded else 18
    view_width = 31 if padded else 24
    icon = QIcon()
    for mode, state, stroke in (
        (QIcon.Normal, QIcon.Off, color), (QIcon.Normal, QIcon.On, ACCENT),
        (QIcon.Disabled, QIcon.Off, "#969cb2"),
    ):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width * 2}" '
               f'height="36" viewBox="0 0 {view_width} 24" fill="none" '
               f'stroke="{stroke}" stroke-width="2" stroke-linecap="round" '
               f'stroke-linejoin="round">{PATHS[name]}</svg>')
        pixmap = QPixmap()
        pixmap.loadFromData(svg.encode(), "SVG")
        pixmap.setDevicePixelRatio(2)
        icon.addPixmap(pixmap, mode, state)
    return icon


def button(text, role, glyph=None, color=INK):
    widget = QPushButton(text)
    widget.setObjectName(role)
    widget.setCursor(Qt.PointingHandCursor)
    widget.setFixedHeight(40)
    widget.setFont(font(14, QFont.DemiBold if role == "primary" else QFont.Medium))
    if glyph:
        widget.setIcon(symbol(glyph, color, padded=True))
        widget.setIconSize(QSize(23, 18))
    return widget


STYLE = """
#workspace, #about { background: white; }
#headline { color: #1d2039; }
#muted { color: #60667f; }
#status { color: #60667f; }
#status[success="true"] { color: #147357; }
#segments { background: #f0f2f8; border: 1px solid #e6e8f1; border-radius: 11px; }
QPushButton#option {
    padding: 0 12px; color: #535970; border: 1px solid transparent;
    border-radius: 8px; background: transparent;
}
QPushButton#option:hover { background: #e6e9f4; color: #282d49; }
QPushButton#option:checked {
    background: white; color: #5045d8; border: 1px solid #dcdff0;
    border-bottom: 2px solid #d4d7e8;
}
QPushButton#primary {
    border: 1px solid #5247de; border-radius: 10px;
    background: #554be2; color: white; padding: 0 18px;
}
QPushButton#primary:hover { background: #473ccd; }
QPushButton#primary:pressed { background: #382eba; }
QPushButton#secondary {
    border: 1px solid #d9deeb; border-radius: 9px;
    background: white; color: #272d49; padding: 0 15px;
}
QPushButton#secondary:hover { background: #f4f4ff; border-color: #b6b5f0; }
QPushButton#secondary:pressed { background: #e7e6ff; }
QPushButton#secondary:disabled { background: #f6f7fa; border-color: #ebedf4; color: #9097ad; }
QPushButton#quiet {
    background: transparent; color: #505773; padding: 0 8px;
    border: 1px solid transparent; border-radius: 9px;
}
QPushButton#quiet:hover { background: #f0f2f8; }
QPushButton#primary:focus { border: 2px solid #3026ac; }
QPushButton#option:focus, QPushButton#secondary:focus, QPushButton#quiet:focus {
    border: 1px solid #756bec;
}
#countdown { background: #222541; border: 1px solid #444864; }
#countLabel { color: white; }
QPushButton#cancel { background: #3e425f; border: none; border-radius: 6px; color: white; }
QPushButton#cancel:hover { background: #55597a; }
"""
