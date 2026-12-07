"""Exercise the real controls and network client against an isolated lamp."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
import time
import unittest

from PyQt6.QtCore import QPointF, Qt, QUrl
from PyQt6.QtQml import QQmlApplicationEngine
from PyQt6.QtQuick import QQuickItem
from PyQt6.QtQuickControls2 import QQuickStyle
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from appearance import Appearance
from controller import Controller
from light import Light, discovered_lights, read_state, to_kelvin, to_mired

app = QApplication([])
QQuickStyle.setStyle("Material")


def until(predicate):
    end = time.monotonic() + 5
    while not predicate():
        if time.monotonic() >= end:
            raise AssertionError("Timed out waiting for the device or UI")
        QTest.qWait(10)


class LampHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/elgato/accessory-info":
            self.respond({"productName": self.server.product})
        elif self.path == "/unexpected":
            self.server.redirect_visits += 1
            self.respond({})
        elif self.path == "/elgato/lights":
            if self.server.redirect:
                self.send_response(302)
                self.send_header("Location", "/unexpected")
                self.end_headers()
                return
            if self.server.oversized:
                self.respond({"padding": "x" * 20_000})
                return
            self.server.reads += 1
            self.respond({"lights": [self.server.state.copy()]})
        else:
            self.respond({}, 404)

    def do_PUT(self):
        if self.path != "/elgato/lights":
            self.respond({}, 404)
            return
        patch = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["lights"][0]
        self.server.writes.append(patch)
        self.server.gate.wait(1)
        if self.server.reject:
            self.respond({}, 400)
        else:
            self.server.state.update(patch)
            self.respond({})


class KeyAirTests(unittest.TestCase):
    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), LampHandler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        server.product = "Elgato Key Light Air"
        server.redirect = server.oversized = False
        server.redirect_visits = 0
        server.state = {"on": 0, "brightness": 38, "temperature": 250}
        server.writes, server.reads, server.reject = [], 0, False
        server.gate = threading.Event()
        server.gate.set()
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
        self.server = server
        self.c = Controller()
        self.d = Light("Studio light", "studio.local", *server.server_address)
        self.c.devices = [self.d]

    def connect(self):
        self.c.connect_light(self.d)
        until(lambda: self.c.ready)

    def settled(self):
        c = self.c
        return c.reply is None and not c.pending and not c.sending and not c.need_readback

    def test_mired_endpoints_and_invalid_response(self):
        self.assertEqual((to_mired(2900), to_mired(7000)), (344, 143))
        self.assertEqual((to_kelvin(344), to_kelvin(143)), (2900, 7000))
        for bad in ([], [{}], [{"on": True, "temperature": 220, "brightness": 50}]):
            with self.assertRaises(ValueError):
                read_state({"lights": bad})

    def test_discovery_deduplicates_and_limits_destinations(self):
        row = rb'=;eth0;IPv4;Studio\032light;_elg._tcp;local;studio.local;192.168.2.20;9123;"md=Elgato Key Light Air"'
        bad = [row.replace(b"192.168.2.20", ip) for ip in (b"8.8.8.8", b"127.0.0.1", b"224.0.0.251")]
        self.assertEqual(discovered_lights(b"\n".join([*bad, row, row])),
                         [Light("Studio light", "studio.local", "192.168.2.20", 9123)])

    def test_rejected_identity_and_dropped_writes(self):
        self.server.product = "Another accessory"
        self.c.connect_light(self.d)
        until(lambda: self.c.reply is None)
        self.c.setBrightness(40)
        self.assertFalse(self.c.ready)
        self.assertFalse(self.c.pending)
        self.assertEqual(self.server.writes, [])

    def test_slider_and_power_through_window(self):
        self.connect()
        look = Appearance()
        engine = QQmlApplicationEngine()
        messages = []
        engine.warnings.connect(lambda errors: messages.extend(e.toString() for e in errors))
        engine.setInitialProperties({"panel": self.c, "look": look})
        engine.load(QUrl.fromLocalFile(str(ROOT / "src/Main.qml")))
        window = engine.rootObjects()[0]
        QTest.qWait(80)
        # Discovery can supply the real, longer header after the window opens.
        device = Light("Elgato Key Light Air D001", self.d.host, self.d.address, self.d.port)
        self.c.light = device
        self.c.devices = [device]
        self.c.devicesChanged.emit()
        QTest.qWait(80)
        controls = window.findChild(QQuickItem, "controls")
        self.assertAlmostEqual(window.height(), controls.height() + 2 * controls.y(), delta=1)
        self.assertFalse(window.findChild(QQuickItem, "deviceName").property("truncated"))
        self.assertEqual(self.server.writes, [])
        for name, expected in (("brightnessSlider", "brightness"),
                               ("temperatureSlider", "temperature"), ("power", "on")):
            item = window.findChild(QQuickItem, name)
            self.assertIsNotNone(item)
            old_count = len(self.server.writes)
            if name == "power":
                point = item.mapToScene(QPointF(item.width()/2, item.height()/2)).toPoint()
                QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=point)
            else:
                item.forceActiveFocus()
                QTest.keyClick(window, Qt.Key.Key_Right)
            until(lambda: len(self.server.writes) > old_count and self.settled())
            self.assertEqual(list(self.server.writes[-1]), [expected])
        self.assertEqual(self.server.state, {"on": 1, "brightness": 39, "temperature": to_mired(4100)})
        self.assertTrue(window.findChild(QQuickItem, "power").property("checked"))
        self.assertFalse(messages, messages)
        window.close()
        del window, engine

    def test_writes_serialize_and_read_back(self):
        self.connect()
        self.server.gate.clear()
        self.c.setBrightness(40)
        until(lambda: len(self.server.writes) == 1)
        self.c.setBrightness(45)
        self.c.setBrightness(52)
        self.c.setTemperature(5600)
        self.assertEqual(self.c.values["brightness"], 52)
        self.server.gate.set()
        until(lambda: len(self.server.writes) == 2 and self.settled())
        self.assertEqual(self.server.writes, [{"brightness": 40}, {"brightness": 52, "temperature": 179}])
        self.assertGreaterEqual(self.server.reads, 2)
        self.assertEqual(self.c.state, self.server.state)

    def test_failed_write_recovers_without_replaying(self):
        self.connect()
        self.server.reject = True
        self.c.setPower(True)
        until(lambda: not self.c.ready and self.c.reply is None)
        self.server.reject = False
        self.connect()
        self.assertEqual(self.c.values["on"], False)
        self.assertEqual(self.server.writes, [{"on": 1}])

    def test_device_switch_discards_pending_edits(self):
        self.connect()
        self.c.setPower(True)
        self.c.connect_light(None)
        self.connect()
        QTest.qWait(150)
        self.assertEqual(self.server.writes, [])

    def test_http_redirect_is_not_followed(self):
        self.server.redirect = True
        self.c.connect_light(self.d)
        until(lambda: self.c.reply is None)
        self.assertFalse(self.c.ready)
        self.assertEqual(self.server.redirect_visits, 0)

    def test_oversized_read_disables_controls(self):
        self.server.oversized = True
        self.c.connect_light(self.d)
        until(lambda: self.c.reply is None)
        self.assertFalse(self.c.ready)
        self.assertFalse(self.c.pending)
