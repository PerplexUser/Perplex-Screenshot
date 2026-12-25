"""Simulate a screenshot portal, including real GIO D-Bus message encoding."""

import os
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from gi.repository import Gio, GLib
from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QImage
from PyQt5.QtWidgets import QApplication

from perplex_screenshot import capture as cap

APP = QApplication.instance() or QApplication([])


def wire(message):
    flags = Gio.DBusCapabilityFlags.NONE
    message.set_serial(1)
    return Gio.DBusMessage.new_from_blob(message.to_blob(flags), flags)


class TestBus:
    def __init__(self):
        self.subscribed = {}
        self.calls = []
        self.pending = None
        self.last_id = 0

    def get_unique_name(self):
        return ":1.77"

    def signal_subscribe(self, service, interface, name, path, arg, flags, callback):
        assert (service, interface, name) == (cap.SERVICE, cap.REQUEST, "Response")
        self.last_id += 1
        self.subscribed[self.last_id] = (path, callback)
        return self.last_id

    def signal_unsubscribe(self, subscription):
        del self.subscribed[subscription]

    def call(self, service, path, interface, method, params, reply_type, flags,
             timeout, cancellable, callback):
        msg = Gio.DBusMessage.new_method_call(service, path, interface, method)
        if params:
            msg.set_body(params)
        self.calls.append(wire(msg))
        if method == "Screenshot":
            assert self.subscribed, "Response must already be subscribed"
            self.pending = callback

    def call_finish(self, reply):
        return GLib.Variant("(o)", (reply,))

    def respond(self, code, uri=""):
        path, callback = next(iter(self.subscribed.values()))
        msg = Gio.DBusMessage.new_signal(path, cap.REQUEST, "Response")
        options = {"uri": GLib.Variant("s", uri)} if uri else {}
        msg.set_body(GLib.Variant("(ua{sv})", (code, options)))
        callback(self, ":1.99", path, cap.REQUEST, "Response", wire(msg).get_body(), None)


class PortalTests(unittest.TestCase):
    def begin(self, interactive=False):
        self.bus = TestBus()
        self.captures, self.errors, self.cancellations = [], [], []
        self.request = cap.PortalRequest(interactive=interactive)
        self.request.captured.connect(self.captures.append)
        self.request.failed.connect(lambda *args: self.errors.append(args))
        self.request.cancelled.connect(lambda: self.cancellations.append(True))
        with patch.object(Gio, "bus_get") as connect, patch.object(
                Gio, "bus_get_finish", return_value=self.bus):
            self.request.start()
            connect.call_args[0][2](None, None)
        call = self.bus.calls[0]
        self.assertEqual(call.get_member(), "Screenshot")
        self.assertEqual(call.get_interface(), "org.freedesktop.portal.Screenshot")
        self.assertEqual(call.get_signature(), "sa{sv}")
        parent, options = call.get_body().unpack()
        self.assertEqual(parent, "")
        self.assertEqual(options["interactive"], interactive)
        self.assertEqual(self.request.handle,
                         f"{cap.DESKTOP}/request/1_77/{options['handle_token']}")

    def test_xwayland_detection(self):
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "wayland"}, clear=True):
            self.assertTrue(cap.needs_portal())
        with patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0"}, clear=True):
            self.assertTrue(cap.needs_portal())
        with patch.dict(os.environ, {"XDG_SESSION_TYPE": "x11"}, clear=True):
            self.assertFalse(cap.needs_portal())

    def test_success_and_early_reply(self):
        with tempfile.TemporaryDirectory() as folder:
            filename = Path(folder) / "Example % # ü.png"
            frame = QImage(315, 120, QImage.Format_RGB32)
            frame.fill(0xffabcdef)
            self.assertTrue(frame.save(str(filename)))
            self.begin()
            self.bus.respond(0, filename.as_uri())
            self.bus.pending(self.bus, self.request.handle)
            self.assertEqual(self.captures, [frame])
            self.assertFalse(self.errors)
            self.assertFalse(self.bus.subscribed)
            self.assertTrue(filename.exists())

    def test_alternate_request_handle_and_user_cancel(self):
        self.begin()
        self.bus.pending(self.bus, "/org/example/request/2")
        self.assertEqual(self.request.handle, "/org/example/request/2")
        self.assertEqual(len(self.bus.subscribed), 1)
        self.bus.respond(1)
        self.assertEqual(self.cancellations, [True])
        self.assertFalse(self.errors or self.captures or self.bus.subscribed)

    def test_retry_is_optional_and_not_recursive(self):
        for interactive in (False, True):
            self.begin(interactive)
            self.bus.respond(2)
            self.assertEqual(self.errors[0][1], not interactive)
            self.assertFalse(self.request.active)
            self.assertEqual(len(self.bus.calls), 1)

    def test_timeout_closes_request(self):
        self.begin()
        self.request._expire()
        self.assertEqual(self.bus.calls[-1].get_member(), "Close")
        self.assertTrue(self.errors)
        self.assertFalse(self.request.active or self.bus.subscribed)

    def test_reject_remote_or_missing_images(self):
        for path in ("", "file://elsewhere/tmp/test.png", "https://example.org/a.png",
                     QUrl.fromLocalFile("/nonexistent/missing.png").toString()):
            self.begin()
            self.bus.respond(0, path)
            self.assertTrue(self.errors)
            self.assertFalse(self.captures or self.bus.subscribed)


if __name__ == "__main__":
    unittest.main()
