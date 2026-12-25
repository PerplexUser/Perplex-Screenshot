"""One-shot desktop capture. No polling, history or background recording."""

import os
from pathlib import Path
from uuid import uuid4

from PyQt5.QtCore import QObject, QRect, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QGuiApplication, QImage, QImageReader, QPainter
from gi.repository import Gio, GLib


def needs_portal():
    # A Qt app on XWayland may report "xcb" even in a Wayland session.
    return (QGuiApplication.platformName().startswith("wayland")
            or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
            or bool(os.environ.get("WAYLAND_DISPLAY")))


def capture_desktop(screens):
    """Combine the X11 outputs at their native pixel sizes, including offsets."""
    tiles = []
    bounds = QRect()
    for screen in screens:
        frame = screen.grabWindow(0).toImage()
        if frame.isNull():
            raise RuntimeError("Could not read the screen. Check your desktop session.")
        frame.setDevicePixelRatio(1.0)
        # On X11, Qt scales each monitor's size, but keeps the native origin.
        area = QRect(screen.geometry().topLeft(), frame.size())
        bounds = bounds.united(area)
        tiles.append((area, frame))
    if not tiles:
        raise RuntimeError("No screen is connected.")
    if len(tiles) == 1:
        return tiles[0][1]
    result = QImage(bounds.size(), QImage.Format_RGB32)
    if result.isNull():
        raise RuntimeError("Not enough memory to capture all screens.")
    result.fill(0)
    painter = QPainter(result)
    for area, frame in tiles:
        painter.drawImage(area.topLeft() - bounds.topLeft(), frame)
    painter.end()
    return result


SERVICE = "org.freedesktop.portal.Desktop"
DESKTOP = "/org/freedesktop/portal/desktop"
SCREENSHOT = "org.freedesktop.portal.Screenshot"
REQUEST = "org.freedesktop.portal.Request"


def portal_image(uri):
    """Read only a local file released by the portal. The portal owns the file."""
    url = QUrl(uri)
    if not url.isLocalFile() or url.host() not in ("", "localhost"):
        raise ValueError("The desktop did not provide a local screenshot.")
    path = Path(url.path())
    if not path.is_absolute() or not path.is_file():
        raise ValueError("The screenshot file is missing or inaccessible.")
    reader = QImageReader(str(path))
    image = reader.read()
    if image.isNull():
        raise ValueError("Could not open the screenshot. " + reader.errorString())
    image.setDevicePixelRatio(1.0)
    return image


class PortalRequest(QObject):
    """A single asynchronous XDG screenshot request with a bounded lifetime."""

    captured = pyqtSignal(QImage)
    cancelled = pyqtSignal()
    failed = pyqtSignal(str, bool)  # message, can offer the system dialog

    def __init__(self, parent=None, interactive=False):
        super().__init__(parent)
        self.interactive = interactive
        self.token = "perplex_" + uuid4().hex
        self.bus = None
        self.handle = None
        self.subscription = None
        self.active = False
        self.cancellable = Gio.Cancellable()
        # A private context also works with Qt builds without GLib integration.
        self.context = GLib.MainContext.new()
        self.pump = QTimer(self)
        self.pump.timeout.connect(self._dispatch)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self._expire)

    def start(self):
        self.active = True
        self.pump.start(16)
        self.timeout.start(120000)
        self.context.push_thread_default()
        try:
            Gio.bus_get(Gio.BusType.SESSION, self.cancellable, self._connected)
        finally:
            self.context.pop_thread_default()

    def _dispatch(self):
        self.context.push_thread_default()
        try:
            for _ in range(10):
                if not self.active or not self.context.iteration(False):
                    break
        finally:
            self.context.pop_thread_default()

    def _connected(self, _source, result):
        if not self.active:
            return
        try:
            self.bus = Gio.bus_get_finish(result)
            self._request()
        except GLib.Error as exc:
            self._fail("Could not reach the desktop portal. " + exc.message)

    def _listen(self, path):
        if self.subscription is not None:
            self.bus.signal_unsubscribe(self.subscription)
        self.handle = path
        self.subscription = self.bus.signal_subscribe(
            SERVICE, REQUEST, "Response", path, None,
            Gio.DBusSignalFlags.NONE, self._response,
        )

    def _request(self):
        # Subscribe before calling Screenshot so a fast response is never lost.
        sender = self.bus.get_unique_name()[1:].replace(".", "_")
        self._listen(f"{DESKTOP}/request/{sender}/{self.token}")
        options = {
            "handle_token": GLib.Variant("s", self.token),
            "interactive": GLib.Variant("b", self.interactive),
        }
        self.bus.call(
            SERVICE, DESKTOP, SCREENSHOT, "Screenshot",
            GLib.Variant("(sa{sv})", ("", options)), GLib.VariantType.new("(o)"),
            Gio.DBusCallFlags.NONE, 15000, self.cancellable, self._handle_reply,
        )

    def _handle_reply(self, bus, result):
        if not self.active:
            return
        try:
            path, = bus.call_finish(result).unpack()
            if path != self.handle:
                self._listen(path)
        except GLib.Error as exc:
            self._fail("The desktop could not take a screenshot. " + exc.message,
                       allow_dialog=True)

    def _response(self, _bus, _name, path, _interface, _member, data, *_unused):
        if not self.active or path != self.handle:
            return
        code, result = data.unpack()
        if code == 1:
            self._finish()
            self.cancelled.emit()
        elif code != 0:
            self._fail("The desktop did not share a screenshot. "
                       "Check your screen capture permissions.", allow_dialog=True)
        else:
            try:
                image = portal_image(result.get("uri", ""))
            except (OSError, ValueError, TypeError) as exc:
                self._fail(str(exc))
                return
            self._finish()
            self.captured.emit(image)

    def _fail(self, message, allow_dialog=False):
        self._finish()
        self.failed.emit(message, allow_dialog and not self.interactive)

    def _finish(self):
        self.active = False
        self.pump.stop()
        self.timeout.stop()
        self.cancellable.cancel()
        if self.subscription is not None:
            self.bus.signal_unsubscribe(self.subscription)
            self.subscription = None

    def stop(self):
        if self.active and self.handle:
            self.bus.call(SERVICE, self.handle, REQUEST, "Close", None, None,
                          Gio.DBusCallFlags.NONE, 2000, None, None)
        self._finish()

    def _expire(self):
        self.stop()
        self.failed.emit("The desktop portal did not respond in time.", False)
