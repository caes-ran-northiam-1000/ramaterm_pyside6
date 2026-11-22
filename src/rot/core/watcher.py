"""Debounced filesystem notifications for open documents."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

DEBOUNCE_MS = 350


class FileWatcher(QObject):
    changed = Signal(str)

    def __init__(self, parent=None, debounce_ms: int = DEBOUNCE_MS):
        super().__init__(parent)
        self._fs = QFileSystemWatcher(self)
        self._fs.fileChanged.connect(self._schedule)
        self._timers: dict[str, QTimer] = {}
        self._debounce_ms = debounce_ms

    def watch(self, path: Path) -> None:
        key = str(path)
        if key not in self._fs.files():
            self._fs.addPath(key)

    def unwatch(self, path: Path) -> None:
        key = str(path)
        if key in self._fs.files():
            self._fs.removePath(key)
        timer = self._timers.pop(key, None)
        if timer is not None:
            timer.stop()
            timer.deleteLater()

    def stop(self) -> None:
        for path in tuple(self._fs.files()):
            self._fs.removePath(path)
        for timer in self._timers.values():
            timer.stop()
            timer.deleteLater()
        self._timers.clear()

    def _schedule(self, path: str) -> None:
        timer = self._timers.get(path)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(self._debounce_ms)
            timer.timeout.connect(lambda p=path: self.changed.emit(p))
            self._timers[path] = timer
        timer.start()
