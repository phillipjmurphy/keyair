from pathlib import Path
import os
import tomllib

from PyQt6.QtCore import QFileSystemWatcher, QObject, QTimer, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QColor


class Appearance(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
        self.path = state / "omarchy/current/theme/colors.toml"
        self.watcher = QFileSystemWatcher(self)
        self.timer = QTimer(self, interval=100, singleShot=True)
        self.timer.timeout.connect(self.reload)
        self.watcher.fileChanged.connect(lambda _path: self.timer.start())
        self.watcher.directoryChanged.connect(lambda _path: self.timer.start())
        self.reload()

    def reload(self):
        try:
            data = tomllib.loads(self.path.read_text())
        except (OSError, ValueError):
            data = {}
        defaults = {"background": "#191b20", "lighter_background": "#23262d",
                    "foreground": "#e8e9ed", "accent": "#e9ac57"}
        self.palette = defaults.copy()
        for key in defaults:
            color = data.get(key)
            if isinstance(color, str) and QColor.isValidColorName(color):
                self.palette[key] = color
        self.dark = QColor(self.palette["background"]).lightnessF() < 0.5
        for p in (self.path, self.path.parent, self.path.parent.parent):
            if p.exists() and str(p) not in self.watcher.files() + self.watcher.directories():
                self.watcher.addPath(str(p))
        self.changed.emit()

    @pyqtProperty("QVariantMap", notify=changed)
    def colors(self):
        return self.palette

    @pyqtProperty(bool, notify=changed)
    def darkMode(self):
        return self.dark
