"""Application-wide UI zoom, driven by the shell's zoom commands."""

from PySide6.QtWidgets import QApplication

STEP = 1.1
MINIMUM = 0.8
MAXIMUM = 1.6

_factor = 1.0


def factor() -> float:
    return _factor


def zoom_in() -> float:
    return _set(_factor * STEP)


def zoom_out() -> float:
    return _set(_factor / STEP)


def reset() -> float:
    return _set(1.0)


def _set(value: float) -> float:
    global _factor
    _factor = round(min(MAXIMUM, max(MINIMUM, value)), 3)
    _apply()
    return _factor


def _apply() -> None:
    app = QApplication.instance()
    if app is None:
        return

    from rot import theme

    theme.set_ui_zoom(_factor)
    theme.refresh_qss(app)
    for widget in app.allWidgets():
        apply = getattr(widget, "apply_zoom", None)
        if not callable(apply):
            continue
        try:  # windows pending deletion may still be listed
            apply()
        except RuntimeError:
            continue
