"""One in-flight device request, with any subsequent edits coalesced by field."""
import json

from PyQt6.QtCore import (QObject, QProcess, QTimer, QUrl, pyqtProperty,
                          pyqtSignal, pyqtSlot)
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkProxy, QNetworkRequest

from light import discovered_lights, read_state, to_kelvin, to_mired


class Controller(QObject):
    changed = pyqtSignal()
    devicesChanged = pyqtSignal()
    MAX_RESPONSE = 16_384

    def __init__(self, parent=None):
        super().__init__(parent)
        self.devices = []
        self.light = None
        self.state = {}
        self.pending = {}
        self.sending = {}
        self.reply = None
        self.scanner = None
        self.message = self.tr("Searching for lights…")
        self.preferred = ""
        self.network = QNetworkAccessManager(self)
        self.network.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self.network.setRedirectPolicy(QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        self.debounce = QTimer(self, singleShot=True, interval=100)
        self.debounce.timeout.connect(self.flush)
        self.watch = QTimer(self, interval=5000)
        self.watch.timeout.connect(self.sync)
        self.need_readback = False

    @pyqtProperty("QStringList", notify=devicesChanged)
    def names(self):
        return [device.name for device in self.devices]

    @pyqtProperty(int, notify=devicesChanged)
    def selected(self):
        return self.devices.index(self.light) if self.light in self.devices else -1

    @pyqtProperty(str, notify=changed)
    def status(self):
        return self.message

    @pyqtProperty(bool, notify=changed)
    def ready(self):
        return bool(self.state)

    @pyqtProperty(bool, notify=changed)
    def scanning(self):
        return self.scanner is not None

    @pyqtProperty("QVariantMap", notify=changed)
    def values(self):
        values = self.state | self.sending | self.pending
        if not self.state:
            return {"on": False, "brightness": 0, "kelvin": 2900}
        return {"on": bool(values["on"]), "brightness": values["brightness"],
                "kelvin": to_kelvin(values["temperature"])}

    @pyqtSlot(bool)
    def setActive(self, active):
        if active:
            self.watch.start()
            self.sync()
        else:
            self.watch.stop()

    def close(self):
        self.watch.stop()
        self.debounce.stop()
        scan, self.scanner = self.scanner, None
        if scan is not None and scan.state() != QProcess.ProcessState.NotRunning:
            scan.kill()
            scan.waitForFinished(1000)
        reply, self.reply = self.reply, None
        if reply is not None:
            reply.abort()

    @pyqtSlot()
    def sync(self):
        if self.reply is not None or self.pending or self.scanner is not None:
            return
        if self.light and self.state:
            self.request("read")
        else:
            self.discover()

    @pyqtSlot()
    def discover(self):
        if self.scanner is not None:
            return
        self.scan(retry=True)

    def scan(self, retry):
        scan = QProcess(self)
        self.scanner = scan
        output = bytearray()
        def receive():
            if scan is self.scanner and len(output) <= 131072:
                output.extend(bytes(scan.readAllStandardOutput()))
                if len(output) > 131072:
                    scan.kill()
        def complete(success):
            if scan is not self.scanner:
                return
            receive()
            self.scanner = None
            scan.deleteLater()
            if not success or len(output) > 131072:
                if not self.light:
                    self.message = self.tr("Discovery unavailable. Check Avahi and refresh.")
                self.changed.emit()
                return
            devices = discovered_lights(bytes(output))
            # A sleepy device sometimes omits its resolution on the first mDNS pass.
            if not devices and retry:
                self.scan(retry=False)
                return
            if not devices and self.light:
                devices = [self.light]
            # Retain the selected device across rescans, including DHCP changes.
            identity = self.light.host if self.light else self.preferred
            target = next((d for d in devices if d.host == identity), None)
            if target is None and devices:
                target = devices[0]
            self.devices = devices
            if target != self.light or not self.state:
                self.connect_light(target)
            elif self.reply is None and not self.pending:
                self.request("read")
            self.devicesChanged.emit()
            self.changed.emit()
        scan.readyReadStandardOutput.connect(receive)
        scan.finished.connect(lambda code, _status: complete(code == 0))
        scan.errorOccurred.connect(lambda err: complete(False)
                                   if err == QProcess.ProcessError.FailedToStart else None)
        deadline = QTimer(scan, singleShot=True, interval=8000)
        deadline.timeout.connect(scan.kill)
        deadline.start()
        self.changed.emit()
        scan.start("/usr/bin/avahi-browse", ["-rptk", "_elg._tcp"])

    @pyqtSlot(int)
    def select(self, index):
        if 0 <= index < len(self.devices) and self.devices[index] != self.light:
            self.connect_light(self.devices[index])
            self.devicesChanged.emit()

    def connect_light(self, light):
        self.debounce.stop()
        self.pending.clear()
        self.sending.clear()
        self.need_readback = False
        reply, self.reply = self.reply, None
        if reply is not None:
            reply.abort()
        self.state = {}
        self.light = light
        if light is None:
            self.message = self.tr("No lights found. Check power and Wi-Fi, then refresh.")
        else:
            self.preferred = light.host
            self.message = self.tr("Connecting…")
            self.request("identify")
        self.changed.emit()

    @pyqtSlot(bool)
    def setPower(self, on):
        self.edit("on", int(on))

    @pyqtSlot(int)
    def setBrightness(self, value):
        if 1 <= value <= 100:
            self.edit("brightness", value)

    @pyqtSlot(int)
    def setTemperature(self, kelvin):
        if 2900 <= kelvin <= 7000:
            self.edit("temperature", to_mired(kelvin))

    def edit(self, key, value):
        if not self.state:
            return
        self.pending[key] = value
        if not self.debounce.isActive():
            self.debounce.start()
        self.changed.emit()

    def flush(self):
        if self.reply is None and self.pending and self.light:
            self.sending, self.pending = self.pending, {}
            self.request("write")

    def request(self, kind):
        url = QUrl()
        url.setScheme("http")
        url.setHost(self.light.address)
        url.setPort(self.light.port)
        url.setPath("/elgato/accessory-info" if kind == "identify" else "/elgato/lights")
        req = QNetworkRequest(url)
        req.setRawHeader(b"Accept", b"application/json")
        req.setRawHeader(b"Accept-Encoding", b"identity")
        if kind == "write":
            req.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
            data = {"numberOfLights": 1, "lights": [self.sending]}
            reply = self.network.put(req, json.dumps(data).encode())
        else:
            reply = self.network.get(req)
        self.reply = reply
        reply.setReadBufferSize(self.MAX_RESPONSE + 1)
        reply.readyRead.connect(lambda: reply.abort() if reply.bytesAvailable() > self.MAX_RESPONSE else None)
        deadline = QTimer(reply, singleShot=True, interval=3500)
        deadline.timeout.connect(reply.abort)
        deadline.start()
        reply.finished.connect(lambda: self.finished(reply, kind))

    def finished(self, reply, kind):
        reply.deleteLater()
        if self.reply is not reply:
            return
        self.reply = None
        try:
            if reply.error() != reply.NetworkError.NoError or reply.attribute(
                    QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200:
                raise ValueError("Device unavailable")
            raw = bytes(reply.readAll())
            if len(raw) > self.MAX_RESPONSE:
                raise ValueError("Oversized response")
            # A successful PUT can have an empty body. Confirm with a GET.
            if kind == "write":
                self.state.update(self.sending)
                self.sending.clear()
                self.need_readback = True
            else:
                body = json.loads(raw)
                if not isinstance(body, dict):
                    raise ValueError("Invalid response")
                if kind == "identify":
                    if not str(body.get("productName", "")).startswith("Elgato Key Light"):
                        raise ValueError("Unexpected accessory")
                    self.request("read")
                    return
                self.state = read_state(body)
                self.message = self.light.address
                self.need_readback = False
        except (ValueError, RecursionError):
            self.state.clear()
            self.pending.clear()
            self.sending.clear()
            self.need_readback = False
            self.message = self.tr("Light unavailable. Check the connection or refresh.")
        self.changed.emit()
        if self.pending and not self.debounce.isActive():
            self.flush()
        elif self.need_readback and not self.pending:
            self.request("read")
