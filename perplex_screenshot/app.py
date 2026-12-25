"""Perplex Screenshot. All captures start with an explicit user action."""

from datetime import datetime
import sys

from PyQt5.QtCore import Qt, QLocale, QTimer
from PyQt5.QtGui import QFont, QIcon, QKeySequence
from PyQt5.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMessageBox,
                             QShortcut, QSizePolicy, QVBoxLayout, QWidget)

from . import NAME, VERSION, capture, storage
from .selection import AreaSelector
from .style import ASSETS, MUTED, STYLE, artwork, button, configure_font, font, symbol
from .widgets import Choices, Countdown, InfoDialog, Preview, label


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(NAME)
        self.setObjectName("workspace")
        self.setStyleSheet(STYLE)
        self.setWindowIcon(QIcon(str(ASSETS / "perplex-screenshot.svg")))
        self.resize(732, 530)
        self.busy = False
        self.selector = None
        self.portal = None
        self.interactive = False
        self.captured_at = None
        self.folder = storage.picture_folder()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._capture)
        self.countdown = Countdown(self.cancel)
        self.feedback = QTimer(self)
        self.feedback.setSingleShot(True)
        self.feedback.timeout.connect(self._metadata)
        self._layout()
        self._connect()
        self._hint()

    def _layout(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 21, 24, 19)
        layout.setSpacing(18)
        header = QHBoxLayout()
        header.setSpacing(11)
        logo = QLabel()
        logo.setPixmap(artwork("perplex-screenshot", 38, 38))
        header.addWidget(logo)
        header.addWidget(label(NAME, "headline", 21, QFont.DemiBold))
        header.addStretch(1)
        self.new = button("New", "primary", "new", "white")
        self.new.setFont(font(16, QFont.DemiBold))
        self.new.setFixedSize(116, 44)
        self.new.setToolTip("Take a new screenshot  (Ctrl+N)")
        header.addWidget(self.new)
        layout.addLayout(header)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.mode = Choices("Capture mode", [
            (0, "Full screen", "screen", "Capture the entire screen"),
            (1, "Area", "area", "Drag to select a rectangular area"),
        ])
        controls.addWidget(self.mode)
        controls.addSpacing(12)
        controls.addStretch(1)
        clock = QLabel()
        clock.setPixmap(symbol("clock", MUTED).pixmap(18, 18))
        controls.addWidget(clock)
        controls.addWidget(label("Delay", "muted", 14, QFont.Medium))
        controls.addSpacing(2)
        self.delay = Choices("Delay", [
            (s, f"{s} s" if s else "Off", None,
             f"Capture after {s} seconds" if s else "Capture immediately")
            for s in (0, 3, 5, 10)
        ])
        controls.addWidget(self.delay)
        layout.addLayout(controls)
        self.preview = Preview()
        layout.addWidget(self.preview, 1)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.info = button("Info", "quiet", "info", MUTED)
        self.info.setToolTip("About Perplex Screenshot  (F1)")
        footer.addWidget(self.info)
        self.status = label("", "status", 13)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        footer.addWidget(self.status, 1, Qt.AlignVCenter)
        self.copy = button("Copy", "secondary", "copy")
        self.copy.setToolTip("Copy to clipboard  (Ctrl+C)")
        self.save = button("Save as…", "secondary", "save")
        self.save.setToolTip("Save as a PNG file  (Ctrl+S)")
        for action in (self.copy, self.save):
            action.setEnabled(False)
            footer.addWidget(action)
        layout.addLayout(footer)
        self.new.setFocus()

    def _connect(self):
        self.new.clicked.connect(self.start)
        self.mode.group.buttonClicked.connect(self._hint)
        self.delay.group.buttonClicked.connect(self._hint)
        self.info.clicked.connect(self.show_info)
        self.copy.clicked.connect(self.copy_image)
        self.save.clicked.connect(self.save_image)
        for key, action in (("Ctrl+N", self.start), ("Ctrl+C", self.copy_image),
                            ("Ctrl+S", self.save_image), ("F1", self.show_info)):
            QShortcut(QKeySequence(key), self, activated=action)

    def _hint(self):
        self.preview.set_hint(self.mode.value() == 1, self.delay.value())

    def show_info(self):
        dialog = InfoDialog(self)
        dialog.exec_()
        dialog.deleteLater()

    def _screen(self):
        handle = self.windowHandle()
        return (handle.screen() if handle else None) or QApplication.primaryScreen()

    def start(self):
        if self.busy:
            return
        self.area = self.mode.value() == 1
        self._begin(self.delay.value(), interactive=False)

    def _begin(self, seconds, interactive):
        self.busy = True
        self.interactive = interactive
        self.feedback.stop()
        screen = self._screen()
        self.hide()
        # Even with delay off, let the compositor remove the main window.
        self.timer.start(seconds * 1000 if seconds else 260)
        if seconds:
            self.countdown.begin(seconds, screen)

    def _capture(self):
        if not self.busy:
            return
        if self.countdown.isVisible():
            # Also keep the capture clean if a busy desktop delayed a timer tick.
            self.countdown.stop()
            self.timer.start(260)
            return
        if capture.needs_portal():
            self.portal = capture.PortalRequest(self, self.interactive)
            self.portal.captured.connect(self._got_frame)
            self.portal.cancelled.connect(self.cancel)
            self.portal.failed.connect(self._error)
            self.portal.start()
        else:
            try:
                frame = capture.capture_desktop(QApplication.screens())
            except RuntimeError as exc:
                self._error(str(exc))
                return
            self._got_frame(frame)

    def _got_frame(self, frame):
        self.frame_time = datetime.now()
        if self.area:
            self.selector = AreaSelector(frame)
            self.selector.cancelled.connect(self.cancel)
            self.selector.selected.connect(self._use_image)
            self.selector.begin(self._screen())
        else:
            self._use_image(frame)

    def _use_image(self, image):
        if image.isNull():
            self._error("The screenshot is empty. Please try again.")
            return
        self.captured_at = self.frame_time
        self.preview.display(image)
        self.copy.setEnabled(True)
        self.save.setEnabled(True)
        self._restore()

    def _restore(self):
        self.timer.stop()
        self.countdown.stop()
        if self.selector is not None:
            self.selector.hide()
            self.selector.deleteLater()
            self.selector = None
        if self.portal is not None:
            if self.portal.active:
                self.portal.stop()
            self.portal.deleteLater()
            self.portal = None
        self.busy = False
        self._metadata()
        self.show()
        self.raise_()
        self.activateWindow()
        self.new.setFocus()

    def cancel(self):
        if self.busy:
            self._restore()
            self._message("Capture cancelled")

    def _error(self, text, can_retry=False):
        self._restore()
        box = QMessageBox(self)
        box.setWindowTitle("Capture unavailable")
        box.setIcon(QMessageBox.Warning)
        box.setTextFormat(Qt.PlainText)
        box.setText(text)
        box.setStandardButtons(QMessageBox.Close)
        retry = None
        if can_retry:
            box.setInformativeText("You can also use the system screenshot dialog. "
                                   "Choose the whole screen to continue.")
            retry = box.addButton("Use system dialog", QMessageBox.ActionRole)
        box.exec_()
        if retry is not None and box.clickedButton() is retry:
            self._begin(0, interactive=True)
        box.deleteLater()

    def _metadata(self):
        image = self.preview.image
        self.status.setProperty("success", False)
        self.status.setText("" if image.isNull() else
                            f"{image.width()} × {image.height()} px    ·    PNG")
        self.status.setToolTip("")
        self.status.style().polish(self.status)

    def _message(self, text, detail="", success=False):
        self.status.setProperty("success", success)
        self.status.style().polish(self.status)
        self.status.setText(text)
        self.status.setToolTip(detail)
        self.feedback.start(2600)

    def copy_image(self):
        if not self.preview.image.isNull():
            QApplication.clipboard().setImage(self.preview.image)
            self._message("Copied to clipboard", success=True)

    def save_image(self):
        if self.preview.image.isNull():
            return
        folder = self.folder if self.folder.is_dir() else storage.picture_folder()
        default = storage.suggest_path(folder, self.captured_at)
        target = storage.choose_path(self, default)
        if target is None:
            return
        try:
            storage.write_png(target, self.preview.image)
        except OSError as exc:
            QMessageBox.warning(self, "Save failed", f"Could not save this image.\n{exc}")
            return
        self.folder = target.parent
        self._message("Screenshot saved", str(target), success=True)

    def closeEvent(self, event):
        self.timer.stop()
        self.countdown.stop()
        if self.selector is not None:
            self.selector.hide()
            self.selector.deleteLater()
        if self.portal is not None and self.portal.active:
            self.portal.stop()
        event.accept()


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedKingdom))
    app = QApplication(sys.argv)
    app.setApplicationName(NAME)
    app.setApplicationVersion(VERSION)
    app.setDesktopFileName("perplex-screenshot")
    configure_font(app)
    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
