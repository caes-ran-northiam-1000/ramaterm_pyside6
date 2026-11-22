"""Blank main window built on the Rama drawer shell."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout

from rot.ui import shell
from shell import prefs as prefs_store
from shell.settings_page import SettingsPage


class ShellWindow(shell.MainWindow):
    """The Rama shell chrome with an empty main page and empty drawer body."""

    def __init__(self, prefs: dict):
        super().__init__()
        self.setWindowTitle("Rama Shell")
        self._prefs = dict(prefs)

        # Swap the full rot settings page for the trimmed-down shell one.
        self.stack.removeWidget(self.settings_page)
        self.settings_page.deleteLater()
        self.settings_page = SettingsPage(self._prefs)
        self.settings_page.themeChosen.connect(self.themeRequested)
        self.settings_page.prefsChanged.connect(self._on_prefs_changed)
        self.stack.addWidget(self.settings_page)

        # Blank main page.
        layout = QVBoxLayout(self.main_panel)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.addStretch(1)
        title = QLabel("Blank page")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel(
            "Toggle the drawer with the button or ⌘B. "
            "Settings live under “Settings & more”."
        )
        hint.setObjectName("emptyHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addStretch(1)

        # Drawer body stays empty; keep just the toggle + settings entry.
        toggle_action = QAction("Toggle Drawer", self)
        toggle_action.setShortcut(QKeySequence("Ctrl+B"))
        toggle_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        toggle_action.triggered.connect(self.toggle)
        self.addAction(toggle_action)

        settings_action = QAction("Settings", self)
        settings_action.setShortcut(QKeySequence("Ctrl+,"))
        settings_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        settings_action.triggered.connect(self.open_settings)
        self.addAction(settings_action)

        self.apply_prefs(self._prefs)

    # -- prefs plumbing -------------------------------------------------
    def apply_prefs(self, prefs: dict) -> None:
        self._prefs.update(prefs)
        if "drawer_width" in prefs or "drawer_expanded" in prefs:
            self.set_drawer_state(
                int(self._prefs.get("drawer_width", 360)),
                bool(self._prefs.get("drawer_expanded", True)),
            )

    def _on_prefs_changed(self, prefs: dict) -> None:
        self.apply_prefs(prefs)
        if "ui_zoom" in prefs:
            from rot.theme import refresh_qss, set_ui_zoom

            set_ui_zoom(float(prefs["ui_zoom"]))
            refresh_qss(QApplication.instance())
        if "ui_font_family" in prefs or "ui_font_style" in prefs:
            self._apply_interface_font(prefs)
        prefs_store.save(prefs)

    def open_settings(self) -> None:
        self.page_title.setText("Settings")
        super().open_settings()

    def close_settings(self) -> None:
        super().close_settings()

    def _apply_interface_font(self, prefs: dict) -> None:
        from rot.ui import fonts

        choice = fonts.FontChoice(
            prefs.get("ui_font_family", ""),
            prefs.get("ui_font_style", ""),
        )
        app = QApplication.instance()
        if app is not None:
            app.setFont(fonts.font(choice))

    def closeEvent(self, event) -> None:
        prefs_store.save_geometry(self)
        prefs_store.save_drawer(self, self._prefs)
        prefs_store.save(self._prefs)
        super().closeEvent(event)

    def set_theme(self, key: str) -> None:
        self.settings_page.set_active(key)
        self.settings_page.update_prefs({"theme": key})
        self._prefs["theme"] = key

    def refresh_theme(self) -> None:
        self.drawer.refresh_theme()
        self.settings_page.refresh_theme()
