"""Basic UX settings page for the blank shell app."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from rot.theme import active_theme
from rot.theme.tokens import THEMES, T, Theme
from rot.ui import fonts
from rot.ui.font_picker import FontPickerDialog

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
