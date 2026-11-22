"""Tiny preference store for the blank shell app (QSettings-backed)."""

from __future__ import annotations

from PySide6.QtCore import QSettings

DEFAULTS = {
    "theme": "midnight",
    "ui_zoom": 1.0,
    "ui_font_family": "",
    "ui_font_style": "",
    "drawer_expanded": True,
    "drawer_width": 360.0,
}


def _settings() -> QSettings:
    return QSettings("Rama", "Rama Shell")


def load() -> dict:
    settings = _settings()
    return {
        "theme": settings.value("theme", DEFAULTS["theme"], type=str),
        "ui_zoom": float(settings.value("ui_zoom", DEFAULTS["ui_zoom"])),
        "ui_font_family": settings.value(
            "ui_font_family", DEFAULTS["ui_font_family"], type=str
        ),
        "ui_font_style": settings.value(
            "ui_font_style", DEFAULTS["ui_font_style"], type=str
        ),
        "drawer_expanded": bool(
            settings.value("drawer_expanded", DEFAULTS["drawer_expanded"], type=bool)
        ),
        "drawer_width": float(settings.value("drawer_width", DEFAULTS["drawer_width"])),
    }


def save(prefs: dict) -> None:
    settings = _settings()
    for key in DEFAULTS:
        if key in prefs:
            settings.setValue(key, prefs[key])
    settings.sync()


def save_theme(theme: str) -> None:
    settings = _settings()
    settings.setValue("theme", theme)
    settings.sync()


def save_geometry(window) -> None:
    _settings().setValue("geometry", window.saveGeometry())


def restore_geometry(window) -> None:
    settings = _settings()
    if settings.contains("geometry"):
        window.restoreGeometry(settings.value("geometry"))


def save_drawer(window, prefs: dict) -> None:
    prefs["drawer_expanded"] = bool(window.expanded)
    prefs["drawer_width"] = float(window.drawer.width())
    save(prefs)
