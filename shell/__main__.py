"""Entry point for the blank shell app.

Run from the repo root:

    uv run python -m shell
"""

import sys

from PySide6.QtWidgets import QApplication

from rot.theme import set_ui_zoom
from rot.theme.service import ThemeService
from shell import prefs as prefs_store
from shell.window import ShellWindow


def main() -> None:
    qapp = QApplication(sys.argv[:1])
    qapp.setApplicationName("Rama Shell")
    qapp.setOrganizationName("Rama")

    prefs = prefs_store.load()
    set_ui_zoom(float(prefs["ui_zoom"]))
    ThemeService(prefs["theme"]).apply(qapp)
    window = ShellWindow(prefs)
    window._apply_interface_font(prefs)
    prefs_store.restore_geometry(window)
    window.show()

    def on_theme(key: str) -> None:
        from rot.theme import set_active_theme

        set_active_theme(qapp, key)
        window.set_theme(key)
        prefs_store.save_theme(key)

    window.themeRequested.connect(on_theme)

    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
