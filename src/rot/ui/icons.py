from __future__ import annotations

import weakref
from functools import cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from shiboken6 import isValid

from rot.theme.tokens import T

GRID = 24.0
FILE_COLORS = {
    ".py": "#8fb3d9",
    ".md": "#9fc6a9",
    ".toml": "#c9b891",
    ".json": "#c9b891",
    ".lock": "#8a8a8a",
    ".sh": "#a9c7c1",
    ".html": "#d0a58e",
    ".css": "#b3a5d0",
    ".js": "#d6c88e",
}
FILE_COLORS_LIGHT = {
    ".py": "#3f6f9e",
    ".md": "#3f7d52",
    ".toml": "#8a6d2f",
    ".json": "#8a6d2f",
    ".lock": "#7a7a7a",
    ".sh": "#3f7f77",
    ".html": "#a05c3c",
    ".css": "#6a4f9e",
    ".js": "#8a7215",
}

_mode = "dark"


def set_icon_mode(mode: str) -> None:
    global _mode
    _mode = mode


def _search(p: QPainter) -> None:
    p.drawEllipse(QRectF(5, 5, 11, 11))
    p.drawLine(QPointF(14.4, 14.4), QPointF(19.5, 19.5))


def _chevron_left(p: QPainter) -> None:
    p.drawPolyline([QPointF(15, 5), QPointF(8, 12), QPointF(15, 19)])


def _chevron_right(p: QPainter) -> None:
    p.drawPolyline([QPointF(9, 5), QPointF(16, 12), QPointF(9, 19)])


def _chevron_down(p: QPainter) -> None:
    p.drawPolyline([QPointF(5, 9), QPointF(12, 16), QPointF(19, 9)])


def _chevron_up(p: QPainter) -> None:
    p.drawPolyline([QPointF(5, 15), QPointF(12, 8), QPointF(19, 15)])


def _plus(p: QPainter) -> None:
    p.drawLine(QPointF(12, 5), QPointF(12, 19))
    p.drawLine(QPointF(5, 12), QPointF(19, 12))


def _close(p: QPainter) -> None:
    p.drawLine(QPointF(6.5, 6.5), QPointF(17.5, 17.5))
    p.drawLine(QPointF(17.5, 6.5), QPointF(6.5, 17.5))


def _eraser(p: QPainter) -> None:
    p.save()
    p.translate(12, 12)
    p.rotate(-45)
    p.drawRoundedRect(QRectF(-7, -3.5, 14, 7), 2, 2)
    p.restore()
    p.drawLine(QPointF(7, 21), QPointF(21, 21))


def _copy(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(8.5, 8.5, 11, 11), 2.5, 2.5)
    p.drawRoundedRect(QRectF(4.5, 4.5, 11, 11), 2.5, 2.5)


def _save(p: QPainter) -> None:
    p.drawLine(QPointF(12, 4), QPointF(12, 15))
    p.drawPolyline([QPointF(7.5, 10.5), QPointF(12, 15), QPointF(16.5, 10.5)])
    p.drawPolyline([QPointF(4.5, 17), QPointF(4.5, 20), QPointF(19.5, 20), QPointF(19.5, 17)])


def _popout(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(4, 10, 10, 10), 2.5, 2.5)
    p.drawLine(QPointF(11, 13), QPointF(19.5, 4.5))
    p.drawPolyline([QPointF(14.5, 4.5), QPointF(19.5, 4.5), QPointF(19.5, 9.5)])


def _terminal(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3, 5, 18, 14), 3, 3)
    p.drawPolyline([QPointF(7, 10), QPointF(10, 12), QPointF(7, 14)])
    p.drawLine(QPointF(12.5, 14.5), QPointF(17, 14.5))


def _folder(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(4.5, 7)
    path.lineTo(9.5, 7)
    path.lineTo(11.5, 9)
    path.lineTo(19.5, 9)
    path.lineTo(19.5, 18.5)
    path.lineTo(4.5, 18.5)
    path.closeSubpath()
    p.drawPath(path)


def _file(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(6, 3.5)
    path.lineTo(14, 3.5)
    path.lineTo(18.5, 8)
    path.lineTo(18.5, 20.5)
    path.lineTo(6, 20.5)
    path.closeSubpath()
    p.drawPath(path)
    p.drawPolyline([QPointF(14, 3.5), QPointF(14, 8), QPointF(18.5, 8)])


def _panel(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3.5, 5, 17, 14), 2.5, 2.5)
    p.drawLine(QPointF(9.5, 5), QPointF(9.5, 19))


def _split_h(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3.5, 5, 17, 14), 2.5, 2.5)
    p.drawLine(QPointF(12, 5), QPointF(12, 19))


def _split_v(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3.5, 5, 17, 14), 2.5, 2.5)
    p.drawLine(QPointF(3.5, 12), QPointF(20.5, 12))


def _maximize(p: QPainter) -> None:
    p.drawPolyline([QPointF(11, 5), QPointF(5, 5), QPointF(5, 11)])
    p.drawPolyline([QPointF(5, 13), QPointF(5, 19), QPointF(11, 19)])
    p.drawPolyline([QPointF(13, 19), QPointF(19, 19), QPointF(19, 13)])
    p.drawPolyline([QPointF(19, 11), QPointF(19, 5), QPointF(13, 5)])


def _restore(p: QPainter) -> None:
    p.drawPolyline([QPointF(9, 4.5), QPointF(19.5, 4.5), QPointF(19.5, 15)])
    p.drawPolyline([QPointF(15, 9), QPointF(4.5, 9), QPointF(4.5, 19.5), QPointF(15, 19.5)])


def _settings(p: QPainter) -> None:
    for y, knob in ((7, 9), (12, 15), (17, 7)):
        p.drawLine(QPointF(4, y), QPointF(20, y))
        p.drawEllipse(QPointF(knob, y), 2.5, 2.5)


def _file_new(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(4.5, 3.5)
    path.lineTo(11.5, 3.5)
    path.lineTo(14.5, 6.5)
    path.lineTo(14.5, 12.5)
    path.lineTo(11.5, 12.5)
    path.lineTo(11.5, 19.5)
    path.lineTo(4.5, 19.5)
    path.closeSubpath()
    p.drawPath(path)
    p.drawPolyline([QPointF(11.5, 3.5), QPointF(11.5, 6.5), QPointF(14.5, 6.5)])
    p.drawLine(QPointF(19.5, 14.5), QPointF(19.5, 21))
    p.drawLine(QPointF(16.25, 17.75), QPointF(22.75, 17.75))


def _folder_new(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(3.5, 6.5)
    path.lineTo(8.5, 6.5)
    path.lineTo(10.5, 8.5)
    path.lineTo(16, 8.5)
    path.lineTo(16, 12)
    path.lineTo(13, 12)
    path.lineTo(13, 17.5)
    path.lineTo(3.5, 17.5)
    path.closeSubpath()
    p.drawPath(path)
    p.drawLine(QPointF(19.5, 14.25), QPointF(19.5, 20.75))
    p.drawLine(QPointF(16.25, 17.5), QPointF(22.75, 17.5))


def _collapse(p: QPainter) -> None:
    p.drawLine(QPointF(4, 4), QPointF(9.5, 9.5))
    p.drawPolyline([QPointF(4.5, 9), QPointF(4.5, 4.5), QPointF(9, 4.5)])
    p.drawLine(QPointF(20, 4), QPointF(14.5, 9.5))
    p.drawPolyline([QPointF(19.5, 9), QPointF(19.5, 4.5), QPointF(15, 4.5)])
    p.drawLine(QPointF(4, 20), QPointF(9.5, 14.5))
    p.drawPolyline([QPointF(4.5, 15), QPointF(4.5, 19.5), QPointF(9, 19.5)])
    p.drawLine(QPointF(20, 20), QPointF(14.5, 14.5))
    p.drawPolyline([QPointF(19.5, 15), QPointF(19.5, 19.5), QPointF(15, 19.5)])


def _branch(p: QPainter) -> None:
    p.drawEllipse(QPointF(7, 6), 2, 2)
    p.drawEllipse(QPointF(7, 18), 2, 2)
    p.drawEllipse(QPointF(17, 11), 2, 2)
    p.drawLine(QPointF(7, 8), QPointF(7, 16))
    path = QPainterPath(QPointF(17, 9))
    path.cubicTo(QPointF(17, 6), QPointF(13, 6), QPointF(9, 6))
    p.drawPath(path)


_DRAWINGS = {
    "search": _search,
    "chevron_left": _chevron_left,
    "chevron_right": _chevron_right,
    "chevron_down": _chevron_down,
    "chevron_up": _chevron_up,
    "plus": _plus,
    "close": _close,
    "eraser": _eraser,
    "copy": _copy,
    "save": _save,
    "popout": _popout,
    "terminal": _terminal,
    "folder": _folder,
    "file": _file,
    "panel": _panel,
    "split_h": _split_h,
    "split_v": _split_v,
    "maximize": _maximize,
    "restore": _restore,
    "settings": _settings,
    "file_new": _file_new,
    "folder_new": _folder_new,
    "collapse": _collapse,
    "branch": _branch,
}


@cache
def _icon(name: str, color: str, size: int) -> QIcon:
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size * 2 / GRID, size * 2 / GRID)
    pen = QPen(QColor(color), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    _DRAWINGS[name](painter)
    painter.end()
    pixmap.setDevicePixelRatio(2.0)
    return QIcon(pixmap)


def icon(name: str, color: str | None = None, size: int = 16) -> QIcon:
    return _icon(name, color or T["text2"], size)


def file_icon(name: str, color: str | None = None, size: int = 16) -> QIcon:
    suffix = Path(name).suffix.lower() if name else ""
    palette = FILE_COLORS_LIGHT if _mode == "light" else FILE_COLORS
    return _icon("file", color or palette.get(suffix, T["text2"]), size)


def folder_icon(color: str | None = None, size: int = 16) -> QIcon:
    return _icon("folder", color or T["text2"], size)


def terminal_icon(color: str | None = None, size: int = 16) -> QIcon:
    return _icon("terminal", color or T["text2"], size)


_TINTED: list[tuple[weakref.ref, str, int, str | None]] = []


def tint(button, name: str, size: int = 16, color: str | None = None) -> None:
    """Set an icon and remember it so a theme switch can repaint it."""
    _TINTED[:] = [entry for entry in _TINTED if entry[0]() is not button]
    _TINTED.append((weakref.ref(button), name, size, color))
    button.setIcon(icon(name, color, size))


def refresh_icons() -> None:
    alive = []
    for ref, name, size, color in _TINTED:
        button = ref()
        if button is None or not isValid(button):
            continue
        button.setIcon(icon(name, color, size))
        alive.append((ref, name, size, color))
    _TINTED[:] = alive
