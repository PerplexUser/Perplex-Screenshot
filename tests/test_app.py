"""Offscreen interaction tests. The desktop itself is never read."""

import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_SCALE_FACTOR"] = "1"

import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from PyQt5.QtCore import QPoint, QRect, QSize, Qt, QTimer, QUrl
from PyQt5.QtGui import QColor, QImage, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QFileDialog, QPushButton, QLabel, QMessageBox

from perplex_screenshot import capture, storage
from perplex_screenshot.app import MainWindow
from perplex_screenshot.selection import AreaSelector, fit, pixel_rect
from perplex_screenshot.style import configure_font
from perplex_screenshot.widgets import InfoDialog

APP = QApplication.instance() or QApplication([])
APP.setQuitOnLastWindowClosed(False)
configure_font(APP)


def wait_for(predicate, milliseconds=1500):
    until = time.monotonic() + milliseconds / 1000
    while not predicate() and time.monotonic() < until:
        QTest.qWait(8)
    if not predicate():
        raise AssertionError("Timed out waiting for Qt")


def sample(w=400, h=300, color="#219978"):
    image = QImage(w, h, QImage.Format_RGB32)
    image.fill(QColor(color))
    return image


class Tile:
    def __init__(self, x, y, image):
        self.origin = QPoint(x, y)
        self.image = image

    def geometry(self):
        return QRect(self.origin, self.image.size())

    def grabWindow(self, window):
        assert window == 0
        return QPixmap.fromImage(self.image)


class Geometry(unittest.TestCase):
    def test_multi_monitor_native_pixels(self):
        left = sample(210, 230, "#cc5500")
        left.setDevicePixelRatio(2)
        right = sample(720, 340, "#f7e600")
        joined = capture.capture_desktop([Tile(0, 0, right), Tile(-210, 10, left)])
        self.assertEqual(joined.size(), QSize(930, 340))
        self.assertEqual(joined.pixelColor(10, 5), QColor("black"))
        self.assertEqual(joined.pixelColor(209, 10), QColor("#cc5500"))
        self.assertEqual(joined.pixelColor(210, 10), QColor("#f7e600"))
        self.assertEqual(joined.devicePixelRatio(), 1)

    def test_missing_screen(self):
        with self.assertRaises(RuntimeError):
            capture.capture_desktop([])
        with self.assertRaises(RuntimeError):
            capture.capture_desktop([Tile(0, 0, QImage())])

    def test_letterbox_and_mixed_scale_mapping(self):
        original = QSize(3840, 2160)
        canvas = fit(original, QRect(0, 0, 800, 600))
        self.assertEqual(canvas, QRect(0, 75, 800, 450))
        self.assertEqual(pixel_rect(canvas, canvas, original), QRect(0, 0, 3840, 2160))
        self.assertEqual(pixel_rect(QRect(200, 75, 400, 225), canvas, original),
                         QRect(960, 0, 1920, 1080))
        self.assertTrue(pixel_rect(QRect(0, 0, 25, 30), canvas, original).isEmpty())
        self.assertEqual(pixel_rect(QRect(799, 524, 30, 30), canvas, original).bottomRight(),
                         QPoint(3839, 2159))

    def test_reverse_drag_including_edges(self):
        frame = sample(800, 600)
        frame.setPixelColor(799, 599, QColor("#f0f0f0"))
        selector = AreaSelector(frame)
        selector.resize(800, 600)
        result = []
        selector.selected.connect(result.append)
        selector.show()
        QTest.mousePress(selector, Qt.LeftButton, Qt.NoModifier, QPoint(799, 599))
        QTest.mouseRelease(selector, Qt.LeftButton, Qt.NoModifier, QPoint(600, 500))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], frame.copy(600, 500, 200, 100))
        selector.deleteLater()


class DesktopFlow(unittest.TestCase):
    def setUp(self):
        self.main = MainWindow()
        self.main.show()
        self.target = QLabel()
        self.target.setStyleSheet("background: #298694")
        self.target.setFixedSize(400, 300)
        self.target.show()
        QTest.qWait(30)
        self.positions = []
        self.original_capture = capture.capture_desktop
        self.patch_capture = patch.object(capture, "capture_desktop", self.grab_test_window)
        self.patch_session = patch.object(capture, "needs_portal", return_value=False)
        self.patch_session.start()
        self.patch_capture.start()

    def grab_test_window(self, screens):
        # The offscreen Qt driver supports real window IDs but has no root window.
        self.positions.append((time.monotonic(), self.main.isVisible(),
                               self.main.countdown.isVisible()))
        frame = screens[0].grabWindow(self.target.winId()).toImage()
        return self.original_capture([Tile(0, 0, frame)])

    def tearDown(self):
        self.patch_capture.stop()
        self.patch_session.stop()
        self.target.close()
        self.main.close()
        self.main.deleteLater()
        self.target.deleteLater()
        QTest.qWait(5)

    def click(self, widget):
        QTest.mouseClick(widget, Qt.LeftButton)

    def full(self):
        self.click(self.main.new)
        self.assertFalse(self.main.isVisible())
        wait_for(lambda: not self.main.busy)
        self.assertTrue(self.main.isVisible())

    def test_full_screen_copy_and_save(self):
        w = self.main
        self.assertFalse(w.copy.isEnabled())
        self.assertFalse(w.save.isEnabled())
        self.assertEqual(w.new.text(), "New")
        self.assertEqual(w.info.text(), "Info")
        self.assertFalse(w.preview.landscape.isNull())
        self.full()
        self.assertEqual(len(self.positions), 1)
        self.assertEqual(self.positions[0][1:], (False, False))
        self.assertEqual(w.preview.image.size(), QSize(400, 300))
        self.assertEqual(w.preview.image.pixelColor(100, 145), QColor("#298694"))
        self.assertTrue(w.copy.isEnabled() and w.save.isEnabled())
        self.click(w.copy)
        self.assertEqual(APP.clipboard().image(), w.preview.image)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "Süd test.png"
            with patch.object(storage, "choose_path", return_value=out):
                self.click(w.save)
            self.assertEqual(out.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(QImage(str(out)), w.preview.image)
            self.assertEqual(w.folder, out.parent)
            self.assertEqual(w.status.text(), "Screenshot saved")

    def test_area_uses_the_frozen_frame(self):
        w = self.main
        self.click(w.mode.group.button(1))
        self.click(w.new)
        wait_for(lambda: w.selector is not None)
        self.target.setStyleSheet("background: red")
        QTest.qWait(25)
        selector = w.selector
        canvas = selector.canvas()
        a = canvas.topLeft() + QPoint(40, 30)
        b = canvas.topLeft() + QPoint(239, 159)
        QTest.mousePress(selector, Qt.LeftButton, Qt.NoModifier, a)
        QTest.mouseMove(selector, b)
        QTest.mouseRelease(selector, Qt.LeftButton, Qt.NoModifier, b)
        self.assertIsNone(w.selector)
        self.assertEqual(len(self.positions), 1)
        self.assertEqual(w.preview.image.size(), pixel_rect(QRect(a, b), canvas, QSize(400, 300)).size())
        self.assertEqual(w.preview.image.pixelColor(10, 10), QColor("#298694"))

    def test_cancel_area_preserves_the_previous_image(self):
        w = self.main
        self.full()
        before = w.preview.image.cacheKey()
        self.click(w.mode.group.button(1))
        for escape in (True, False):
            self.click(w.new)
            wait_for(lambda: w.selector is not None)
            if escape:
                QTest.keyClick(w.selector, Qt.Key_Escape)
            else:
                QTest.mouseClick(w.selector, Qt.RightButton)
            self.assertTrue(w.isVisible())
            self.assertFalse(w.busy)
            self.assertEqual(w.preview.image.cacheKey(), before)

    def test_cancel_timer_prevents_capture(self):
        w = self.main
        self.click(w.delay.group.button(10))
        self.click(w.new)
        self.assertTrue(w.countdown.isVisible())
        self.assertEqual(w.timer.interval(), 10000)
        self.click(w.countdown.findChild(QPushButton))
        self.assertTrue(w.isVisible())
        self.assertFalse(w.timer.isActive())
        self.assertFalse(w.countdown.isVisible())
        self.assertFalse(self.positions)

    def test_all_delays_and_single_click(self):
        w = self.main
        for seconds in (0, 3, 5, 10):
            self.positions.clear()
            self.click(w.delay.group.button(seconds))
            started = time.monotonic()
            self.click(w.new)
            w.start()  # A second activation must be ignored until restoration.
            wait_for(lambda: not w.busy, (seconds + 2) * 1000)
            self.assertEqual(len(self.positions), 1)
            grabbed, visible, timer_visible = self.positions[0]
            elapsed = grabbed - started
            print(f"\nDelay {seconds} s, test frame at {elapsed:.3f} s", flush=True)
            self.assertGreaterEqual(elapsed, seconds - .025)
            self.assertLess(elapsed, seconds + 1.0)
            self.assertFalse(visible or timer_visible)

    def test_info_link(self):
        dialog = InfoDialog(self.main)
        self.assertEqual(dialog.windowTitle(), "Info")
        self.assertEqual(dialog.developer.text(), "Michael Lappenbusch")
        self.assertIn("<b>© by www.perplex.click</b>", dialog.credit.text())
        self.assertIn('href="https://www.perplex.click/"', dialog.credit.text())
        with patch("perplex_screenshot.widgets.QDesktopServices.openUrl", return_value=True) as opener:
            dialog.credit.linkActivated.emit("https://www.perplex.click/")
            opener.assert_called_once_with(QUrl("https://www.perplex.click/"))
        dialog.deleteLater()


class SaveTests(unittest.TestCase):
    def test_unique_names_and_extensions(self):
        with tempfile.TemporaryDirectory() as folder:
            now = datetime(2026, 12, 25, 17, 0, 0)
            path = storage.suggest_path(Path(folder), now)
            self.assertEqual(path.name, "Screenshot_2026-12-25_17-00-00.png")
            path.touch()
            self.assertTrue(storage.suggest_path(Path(folder), now).name.endswith("_2.png"))
            self.assertEqual(storage.png_path("file.PNG"), Path("file.PNG"))
            self.assertEqual(storage.png_path("file.pdf"), Path("file.pdf.png"))

    def test_dialog_save_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            initial = Path(folder) / "initial.png"
            def accept():
                for widget in APP.topLevelWidgets():
                    if isinstance(widget, QFileDialog) and widget.isVisible():
                        widget.accept()
            def reject():
                for widget in APP.topLevelWidgets():
                    if isinstance(widget, QFileDialog) and widget.isVisible():
                        widget.reject()
            QTimer.singleShot(60, accept)
            self.assertEqual(storage.choose_path(None, initial), initial)
            initial.write_bytes(b"untouched")
            with patch.object(QMessageBox, "question", return_value=QMessageBox.No) as ask:
                QTimer.singleShot(60, accept)
                QTimer.singleShot(160, reject)
                self.assertIsNone(storage.choose_path(None, initial))
                ask.assert_called_once()
            self.assertEqual(initial.read_bytes(), b"untouched")

    def test_invalid_export_and_invalid_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "safe.png"
            file.write_bytes(b"untouched")
            with self.assertRaises(OSError):
                storage.write_png(file, QImage())
            self.assertEqual(file.read_bytes(), b"untouched")
            with self.assertRaises(OSError):
                storage.write_png(Path(folder) / "no-folder" / "new.png", sample())


if __name__ == "__main__":
    unittest.main()
