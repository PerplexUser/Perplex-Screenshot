"""Controls, capture preview, countdown and credits."""

from PyQt5.QtCore import Qt, QTimer, QSize, QElapsedTimer, QRect, QRectF, QUrl
from PyQt5.QtGui import (QColor, QDesktopServices, QFont, QImage, QPainter,
                         QPen, QPixmap, QBrush)
from PyQt5.QtWidgets import (QButtonGroup, QDialog, QFrame, QHBoxLayout,
                             QLabel, QMessageBox, QSizePolicy, QVBoxLayout, QWidget)

from . import COPYRIGHT, DEVELOPER, NAME, VERSION, WEBSITE
from .style import INK, MUTED, STYLE, artwork, button, font, symbol


def label(text, style="muted", size=14, weight=QFont.Normal):
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setFont(font(size, weight))
    return widget


class Choices(QFrame):
    def __init__(self, title, choices):
        super().__init__()
        self.setObjectName("segments")
        self.setAccessibleName(title)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self.group = QButtonGroup(self)
        for key, text, glyph, hint in choices:
            option = button(text, "option", glyph, MUTED)
            option.setToolTip(hint)
            option.setAccessibleName(hint)
            option.setCheckable(True)
            option.setFixedHeight(34)
            text_width = option.fontMetrics().horizontalAdvance(text)
            option.setMinimumWidth(max(49, text_width + (58 if glyph else 28)))
            self.group.addButton(option, key)
            layout.addWidget(option)
        self.group.buttons()[0].setChecked(True)

    def value(self):
        return self.group.checkedId()


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(310, 152)
        self.image = QImage()
        self.landscape = artwork("landscape", 204, 124)
        self.message = ""
        self.cached = QPixmap()
        self.cache_size = QSize()
        pattern = QPixmap(18, 18)
        pattern.fill(QColor("#f8f9fd"))
        p = QPainter(pattern)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e0e3f1"))
        p.drawEllipse(QRectF(8, 8, 2, 2))
        p.end()
        self.pattern = QBrush(pattern)

    def set_hint(self, area, delay):
        if area:
            self.message = ("Click New, then drag to select an area."
                            if not delay else
                            f"Click New, then select an area after {delay} seconds.")
        else:
            timing = f" in {delay} seconds" if delay else ""
            self.message = f"Click New to capture the entire screen{timing}."
        if self.image.isNull():
            self.setAccessibleName(self.message)
            self.update()

    def display(self, image):
        self.image = image
        self.cached = QPixmap()
        self.setAccessibleName(f"Screenshot preview, {image.width()} by {image.height()} pixels")
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#dfe3ef"), 1))
        p.setBrush(self.pattern)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 14, 14)
        if self.image.isNull():
            self._empty(p)
        else:
            self._preview(p)
        p.end()

    def _empty(self, p):
        h = min(115, max(48, self.height() - 112))
        w = round(h * 204 / 124)
        y = (self.height() - h - 68) // 2
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawPixmap(QRect((self.width() - w) // 2, y, w, h), self.landscape)
        p.setPen(QColor(INK))
        p.setFont(font(19, QFont.DemiBold))
        p.drawText(0, y + h + 13, self.width(), 26, Qt.AlignCenter, "Ready to capture")
        p.setPen(QColor(MUTED))
        p.setFont(font(14))
        p.drawText(0, y + h + 44, self.width(), 22, Qt.AlignCenter, self.message)

    def _preview(self, p):
        dpi = self.devicePixelRatioF()
        available = (self.size() - QSize(28, 28)) * dpi
        size = self.image.size().scaled(available, Qt.KeepAspectRatio)
        size = size.boundedTo(self.image.size()).expandedTo(QSize(1, 1))
        if self.cached.isNull() or self.cache_size != size:
            resized = self.image.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self.cached = QPixmap.fromImage(resized)
            self.cache_size = size
        self.cached.setDevicePixelRatio(dpi)
        x = round((self.width() - size.width() / dpi) / 2)
        y = round((self.height() - size.height() / dpi) / 2)
        p.drawPixmap(x, y, self.cached)


class Countdown(QFrame):
    """A small, non-focusing timer. It disappears before the frame is read."""

    def __init__(self, cancel):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint |
                         Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setObjectName("countdown")
        self.setStyleSheet(STYLE)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 9, 10, 9)
        layout.setSpacing(12)
        clock = QLabel()
        clock.setPixmap(symbol("clock", "white").pixmap(18, 18))
        layout.addWidget(clock)
        self.message = label("", "countLabel", 14, QFont.Medium)
        self.message.setMinimumWidth(114)
        layout.addWidget(self.message)
        abort = button("Cancel", "cancel")
        abort.setFixedSize(72, 30)
        abort.clicked.connect(cancel)
        layout.addWidget(abort)
        self.elapsed = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def begin(self, seconds, screen):
        self.duration = seconds * 1000
        self.elapsed.start()
        self._tick()
        self.adjustSize()
        area = screen.availableGeometry()
        self.move(area.center().x() - self.width() // 2, area.top() + 18)
        self.show()
        self.timer.start(40)

    def _tick(self):
        remaining = self.duration - self.elapsed.elapsed()
        if remaining <= 320:
            self.stop()
            return
        self.message.setText(f"Capture in {(remaining + 999) // 1000} s")

    def stop(self):
        self.timer.stop()
        self.hide()


class InfoDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Info")
        self.setObjectName("about")
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(344)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 30, 32, 24)
        layout.setSpacing(6)
        logo = QLabel()
        logo.setPixmap(artwork("perplex-screenshot", 60, 60))
        layout.addWidget(logo, 0, Qt.AlignCenter)
        layout.addSpacing(5)
        layout.addWidget(label(NAME, "headline", 20, QFont.DemiBold), 0, Qt.AlignCenter)
        layout.addWidget(label("Version " + VERSION, size=13), 0, Qt.AlignCenter)
        layout.addSpacing(14)
        layout.addWidget(label("Developer", size=13), 0, Qt.AlignCenter)
        self.developer = label(DEVELOPER, "headline", 16, QFont.DemiBold)
        layout.addWidget(self.developer, 0, Qt.AlignCenter)
        layout.addSpacing(4)
        self.credit = label(f'<a href="{WEBSITE}" style="color:#5045d8;">'
                            f'<b>{COPYRIGHT}</b></a>')
        self.credit.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.credit.setOpenExternalLinks(False)
        self.credit.setToolTip(WEBSITE)
        self.credit.linkActivated.connect(self._website)
        layout.addWidget(self.credit, 0, Qt.AlignCenter)
        layout.addSpacing(16)
        done = button("Close", "primary")
        done.setMinimumWidth(112)
        done.setDefault(True)
        done.clicked.connect(self.accept)
        layout.addWidget(done, 0, Qt.AlignCenter)

    def _website(self, _href):
        if not QDesktopServices.openUrl(QUrl(WEBSITE)):
            QMessageBox.information(self, "Website", "Open this link in a browser:\n" + WEBSITE)
