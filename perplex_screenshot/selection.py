"""A drag selection on a frozen frame, mapped back to original pixels."""

from PyQt5.QtCore import Qt, QPoint, QRect, QRectF, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QWidget

from .style import font


def fit(frame, widget):
    size = frame.scaled(widget.size(), Qt.KeepAspectRatio)
    return QRect(widget.x() + (widget.width() - size.width()) // 2,
                 widget.y() + (widget.height() - size.height()) // 2,
                 max(1, size.width()), max(1, size.height()))


def pixel_rect(drag, canvas, image_size):
    """Include both endpoints and keep the last row/column when scaled down."""
    drag = drag.intersected(canvas)
    if drag.isEmpty():
        return QRect()
    x = drag.x() - canvas.x()
    y = drag.y() - canvas.y()
    w, h = image_size.width(), image_size.height()
    cw, ch = canvas.width(), canvas.height()
    left, top = x * w // cw, y * h // ch
    right = ((x + drag.width()) * w + cw - 1) // cw
    bottom = ((y + drag.height()) * h + ch - 1) // ch
    return QRect(left, top, right - left, bottom - top)


class AreaSelector(QWidget):
    selected = pyqtSignal(QImage)
    cancelled = pyqtSignal()

    def __init__(self, image):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setWindowTitle("Select an area")
        self.setCursor(Qt.CrossCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.frame = image
        self.anchor = None
        self.drag = QRect()
        self.finished = False

    def begin(self, screen):
        # A portal may return a panorama larger than the current display.
        # Fit the whole panorama on one surface, even on mixed-DPI setups.
        self.winId()
        self.windowHandle().setScreen(screen)
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    def canvas(self):
        return fit(self.frame.size(), self.rect())

    def pixels(self):
        return pixel_rect(self.drag, self.canvas(), self.frame.size())

    def _drag_to(self, point):
        visible = self.canvas()
        x = max(visible.left(), min(point.x(), visible.right()))
        y = max(visible.top(), min(point.y(), visible.bottom()))
        ax, ay = self.anchor.x(), self.anchor.y()
        self.drag = QRect(min(x, ax), min(y, ay), abs(x - ax) + 1, abs(y - ay) + 1)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.close()
        elif event.button() == Qt.LeftButton and self.canvas().contains(event.pos()):
            self.anchor = event.pos()
            self._drag_to(event.pos())

    def mouseMoveEvent(self, event):
        if self.anchor is not None:
            self._drag_to(event.pos())

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self.anchor is None or self.finished:
            return
        self._drag_to(event.pos())
        self.anchor = None
        if self.drag.width() < 2 or self.drag.height() < 2:
            self.drag = QRect()
            self.update()
            return
        crop = self.frame.copy(self.pixels())
        self.finished = True
        self.hide()
        self.selected.emit(crop)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        event.accept()
        if not self.finished:
            self.finished = True
            self.cancelled.emit()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#12152a"))
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(self.canvas(), self.frame)
        shade = QPainterPath()
        shade.setFillRule(Qt.OddEvenFill)
        shade.addRect(QRectF(self.rect()))
        if not self.drag.isEmpty():
            shade.addRect(QRectF(self.drag))
        p.fillPath(shade, QColor(9, 13, 37, 127))

        if self.drag.isEmpty():
            self._badge(p, "Drag to select an area    ·    Esc to cancel",
                        QPoint(self.width() // 2, 42))
        else:
            p.setPen(QPen(QColor("#5148e3"), 3))
            p.drawRect(self.drag.adjusted(-1, -1, 0, 0))
            p.setPen(QPen(Qt.white, 1))
            p.drawRect(self.drag.adjusted(0, 0, -1, -1))
            size = self.pixels()
            center_y = self.drag.top() - 24
            if center_y < 24:
                center_y = self.drag.bottom() + 26
            self._badge(p, f"{size.width()} × {size.height()} px",
                        QPoint(self.drag.center().x(), center_y))
        p.end()

    def _badge(self, p, text, center):
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(font(14, QFont.DemiBold))
        rect = QRect(0, 0, p.fontMetrics().horizontalAdvance(text) + 32, 36)
        rect.moveCenter(center)
        rect.moveLeft(max(6, min(rect.left(), self.width() - rect.width() - 6)))
        rect.moveTop(max(6, min(rect.top(), self.height() - rect.height() - 6)))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(27, 30, 55, 242))
        p.drawRoundedRect(rect, 9, 9)
        p.setPen(Qt.white)
        p.drawText(rect, Qt.AlignCenter, text)
