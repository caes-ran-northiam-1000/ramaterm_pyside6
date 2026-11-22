"""Blank shell app: Rama drawer chrome with an empty main page.

Single-file version of the `shell/` package. Run from the repo root:

    uv run python rama_base.py
"""

from __future__ import annotations

import sys

from PySide6.QtCore import QPoint, QRectF, QSettings, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QKeySequence, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from rot.theme import active_theme, refresh_qss, set_active_theme, set_ui_zoom
from rot.theme.service import ThemeService
from rot.theme.tokens import THEMES, T, Theme
from rot.ui import fonts, shell
from rot.ui.font_picker import FontPickerDialog
from rot.ui.settings_page import SettingsPage as _RotSettingsPage  # noqa: F401

# ---------------------------------------------------------------------------
# Preferences (QSettings-backed)
# ---------------------------------------------------------------------------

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


def load_prefs() -> dict:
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


def save_prefs(prefs: dict) -> None:
    settings = _settings()
    for key in DEFAULTS:
        if key in prefs:
            settings.setValue(key, prefs[key])
    settings.sync()


def save_theme(theme: str) -> None:
    settings = _settings()
    settings.setValue("theme", theme)
    settings.sync()


def save_geometry(window: QMainWindow) -> None:
    _settings().setValue("geometry", window.saveGeometry())


def restore_geometry(window: QMainWindow) -> None:
    settings = _settings()
    if settings.contains("geometry"):
        window.restoreGeometry(settings.value("geometry"))


# ---------------------------------------------------------------------------
# Settings page (trimmed-down: Appearance + Interface)
# ---------------------------------------------------------------------------

SECTION_TITLES = ("Appearance", "Interface")
COLUMN_WIDTH = 640


class ThemeCard(QPushButton):
    """Clickable preview of a theme's drawer, header and main surfaces."""

    def __init__(self, theme: Theme):
        super().__init__()
        self.theme = theme
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(170, 110)
        self.setAccessibleName(f"{theme.name} theme")

    def paintEvent(self, _event) -> None:
        c = self.theme.colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)

        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        painter.setClipPath(path)
        side = rect.width() * 0.28
        painter.fillRect(rect, QColor(c["window"]))
        painter.fillRect(QRectF(rect.left(), rect.top(), side, rect.height()), QColor(c["sidebar"]))
        painter.fillRect(
            QRectF(rect.left() + side, rect.top(), rect.width() - side, 18), QColor(c["card"])
        )
        painter.setClipping(False)

        checked = self.isChecked()
        painter.setPen(QPen(QColor(T["text"] if checked else c["border"]), 2 if checked else 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        body = QRectF(rect.left() + side, rect.top() + 18, rect.width() - side, rect.height() - 18)
        font = QFont(painter.font())
        font.setPointSizeF(11.5)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(c["text"]))
        painter.drawText(
            QRectF(body.left(), body.top(), body.width(), body.height() - 22),
            Qt.AlignmentFlag.AlignCenter,
            self.theme.name,
        )
        font.setPointSizeF(8.5)
        font.setWeight(QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor(c["muted"]))
        painter.drawText(
            QRectF(body.left(), body.bottom() - 26, body.width(), 16),
            Qt.AlignmentFlag.AlignCenter,
            self.theme.mode.capitalize(),
        )


class SettingsPage(QWidget):
    themeChosen = Signal(str)
    prefsChanged = Signal(dict)

    def __init__(self, prefs: dict):
        super().__init__()
        self.setObjectName("settingsPage")
        self._prefs = dict(prefs)
        self._loading = True
        self._sections: dict[str, QWidget] = {}

        self.scroll = QScrollArea()
        self.scroll.setObjectName("settingsScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.viewport().setAutoFillBackground(False)
        content = self._build_content()
        self.scroll.setWidget(content)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.scroll)

        self._loading = False
        self._load_prefs()
        self.set_active(active_theme())

    # -- construction helpers (mirrors rot.ui.settings_page structure)
    def _build_content(self) -> QWidget:
        content = QWidget()
        content.setObjectName("settingsContent")
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)

        column = QWidget()
        column.setObjectName("settingsColumn")
        column.setMaximumWidth(COLUMN_WIDTH)
        self.column_layout = QVBoxLayout(column)
        self.column_layout.setContentsMargins(44, 18, 44, 64)
        self.column_layout.setSpacing(0)
        content_layout.addStretch(1)
        content_layout.addWidget(column, 1)
        content_layout.addStretch(1)

        self.column_layout.addLayout(self._jump_bar())
        self.column_layout.addSpacing(26)

        self._appearance_section()
        self._interface_section()

        self.column_layout.addStretch(1)
        return content

    def _jump_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(2)
        for title in SECTION_TITLES:
            button = QPushButton(title)
            button.setObjectName("settingsJump")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, title=title: self._jump_to(title)
            )
            bar.addWidget(button)
        bar.addStretch(1)
        return bar

    def _jump_to(self, title: str) -> None:
        section = self._sections.get(title)
        if section is None:
            return
        if title == SECTION_TITLES[0]:
            self.scroll.verticalScrollBar().setValue(0)
            return
        content = self.scroll.widget()
        offset = section.mapTo(content, QPoint(0, 0)).y() - 16
        self.scroll.verticalScrollBar().setValue(max(0, offset))

    def _add_section(self, title: str, subtitle: str) -> tuple[QWidget, QVBoxLayout]:
        if self._sections:
            self.column_layout.addSpacing(30)
        divider = QFrame()
        divider.setObjectName("settingsDivider")
        divider.setFixedHeight(1)
        self.column_layout.addWidget(divider)
        self.column_layout.addSpacing(22)

        holder = QWidget()
        holder.setObjectName("settingsSection")
        body = QVBoxLayout(holder)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(6)
        heading = QLabel(title)
        heading.setObjectName("settingsHeading")
        sub = QLabel(subtitle)
        sub.setObjectName("sectionSub")
        sub.setWordWrap(True)
        body.addWidget(heading)
        body.addWidget(sub)
        body.addSpacing(14)
        self.column_layout.addWidget(holder)
        self._sections[title] = holder
        return holder, body

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldLabel")
        return label

    def _form(self) -> QVBoxLayout:
        form = QVBoxLayout()
        form.setSpacing(10)
        return form

    # -- sections
    def _appearance_section(self) -> None:
        _holder, layout = self._add_section(
            "Appearance", "Choose a theme for the whole shell."
        )
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.cards: dict[str, ThemeCard] = {}
        for index, theme in enumerate(THEMES.values()):
            card = ThemeCard(theme)
            card.clicked.connect(lambda _=False, key=theme.key: self.themeChosen.emit(key))
            self.group.addButton(card)
            self.cards[theme.key] = card
            grid.addWidget(card, index // 3, index % 3)
        grid.setColumnStretch(3, 1)
        layout.addLayout(grid)

    def _interface_section(self) -> None:
        _holder, layout = self._add_section(
            "Interface", "Font, scale, and drawer behavior for the whole app."
        )
        form = self._form()

        self.font_picker = QPushButton()
        self.font_picker.setObjectName("fontPicker")
        self.font_picker.setCursor(Qt.CursorShape.PointingHandCursor)
        self.font_picker.setMinimumWidth(300)
        self.font_picker.setMaximumWidth(420)
        self.font_picker.clicked.connect(self._pick_interface_font)
        form.addWidget(self._field_label("Interface font"))
        form.addWidget(self.font_picker)

        self.ui_scale = QDoubleSpinBox()
        self.ui_scale.setRange(50, 200)
        self.ui_scale.setSingleStep(5)
        self.ui_scale.setSuffix("%")
        self.ui_scale.valueChanged.connect(self._on_ui_scale)
        form.addWidget(self._field_label("Interface scale"))
        form.addWidget(self.ui_scale)

        self.drawer_width = QSpinBox()
        self.drawer_width.setRange(180, 560)
        self.drawer_width.setSuffix(" px")
        self.drawer_width.valueChanged.connect(self._emit_prefs)
        form.addWidget(self._field_label("Default drawer width"))
        form.addWidget(self.drawer_width)

        self.drawer_expanded = QCheckBox("Start with the drawer expanded")
        self.drawer_expanded.toggled.connect(self._emit_prefs)
        form.addSpacing(6)
        form.addWidget(self.drawer_expanded)

        layout.addLayout(form)

    # -- state
    def _font_choice(self) -> fonts.FontChoice:
        return fonts.FontChoice(
            self._prefs.get("ui_font_family", ""),
            self._prefs.get("ui_font_style", ""),
        )

    def _update_font_picker(self) -> None:
        choice = self._font_choice()
        self.font_picker.setText(choice.label)
        self.font_picker.setToolTip(f"Interface font: {choice.label}")
        self.font_picker.setFont(fonts.font(choice, 13))

    def _load_prefs(self) -> None:
        self._loading = True
        try:
            self._update_font_picker()
            self.ui_scale.setValue(self._prefs.get("ui_zoom", 1.0) * 100)
            self.drawer_width.setValue(int(self._prefs.get("drawer_width", 360)))
            self.drawer_expanded.setChecked(bool(self._prefs.get("drawer_expanded", True)))
        finally:
            self._loading = False

    def _pick_interface_font(self) -> None:
        selected = FontPickerDialog.choose(
            "interface",
            self,
            initial=self._font_choice(),
            title="Interface Font",
        )
        if selected is None:
            return
        self._prefs["ui_font_family"] = selected.family
        self._prefs["ui_font_style"] = selected.style
        self._update_font_picker()
        self.prefsChanged.emit(dict(self._prefs))

    def _on_ui_scale(self, value: float) -> None:
        if self._loading:
            return
        self._prefs["ui_zoom"] = value / 100.0
        self.prefsChanged.emit(dict(self._prefs))

    def _emit_prefs(self, *_args) -> None:
        if self._loading:
            return
        self._prefs["drawer_width"] = float(self.drawer_width.value())
        self._prefs["drawer_expanded"] = self.drawer_expanded.isChecked()
        self.prefsChanged.emit(dict(self._prefs))

    def update_prefs(self, prefs: dict) -> None:
        """Sync the page when prefs change elsewhere (e.g. drawer drag on close)."""
        self._prefs.update(prefs)
        self._loading = True
        try:
            if "drawer_width" in prefs:
                self.drawer_width.setValue(int(prefs["drawer_width"]))
            if "drawer_expanded" in prefs:
                self.drawer_expanded.setChecked(bool(prefs["drawer_expanded"]))
            if "ui_zoom" in prefs:
                self.ui_scale.setValue(prefs["ui_zoom"] * 100)
            if "ui_font_family" in prefs or "ui_font_style" in prefs:
                self._update_font_picker()
        finally:
            self._loading = False

    def set_active(self, key: str) -> None:
        card = self.cards.get(key)
        if card is not None:
            card.setChecked(True)
        for candidate in self.cards.values():
            candidate.update()

    def refresh_theme(self) -> None:
        for card in self.cards.values():
            card.update()
        self.font_picker.style().unpolish(self.font_picker)
        self.font_picker.style().polish(self.font_picker)
        self.font_picker.update()
        self._update_font_picker()


# ---------------------------------------------------------------------------
# Window
# ---------------------------------------------------------------------------


class RamaBaseWindow(shell.MainWindow):
    """The Rama shell chrome with an empty main page and empty drawer body."""

    def __init__(self, prefs: dict):
        super().__init__()
        self.setWindowTitle("Rama Base")
        self._prefs = dict(prefs)

        # Swap the full rot settings page for the trimmed-down one.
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
            set_ui_zoom(float(prefs["ui_zoom"]))
            refresh_qss(QApplication.instance())
        if "ui_font_family" in prefs or "ui_font_style" in prefs:
            self._apply_interface_font(prefs)
        save_prefs(prefs)

    def _apply_interface_font(self, prefs: dict) -> None:
        choice = fonts.FontChoice(
            prefs.get("ui_font_family", ""),
            prefs.get("ui_font_style", ""),
        )
        app = QApplication.instance()
        if app is not None:
            app.setFont(fonts.font(choice))

    def open_settings(self) -> None:
        self.page_title.setText("Settings")
        super().open_settings()

    def close_settings(self) -> None:
        super().close_settings()

    def closeEvent(self, event) -> None:
        save_geometry(self)
        self._prefs["drawer_expanded"] = bool(self.expanded)
        self._prefs["drawer_width"] = float(self.drawer.width())
        save_prefs(self._prefs)
        super().closeEvent(event)

    def set_theme(self, key: str) -> None:
        self.settings_page.set_active(key)
        self.settings_page.update_prefs({"theme": key})
        self._prefs["theme"] = key

    def refresh_theme(self) -> None:
        self.drawer.refresh_theme()
        self.settings_page.refresh_theme()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    qapp = QApplication(sys.argv[:1])
    qapp.setApplicationName("Rama Base")
    qapp.setOrganizationName("Rama")

    prefs = load_prefs()
    set_ui_zoom(float(prefs["ui_zoom"]))
    ThemeService(prefs["theme"]).apply(qapp)
    window = RamaBaseWindow(prefs)
    window._apply_interface_font(prefs)
    restore_geometry(window)
    window.show()

    def on_theme(key: str) -> None:
        set_active_theme(qapp, key)
        window.set_theme(key)
        save_theme(key)

    window.themeRequested.connect(on_theme)

    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
