from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from rot.core.commands import CommandRegistry
from rot.core.git_cli import is_available as git_available
from rot.core.rg import is_available as ripgrep_available
from rot.core.settings import Settings
from rot.theme import active_theme
from rot.theme.tokens import THEMES, T, Theme
from rot.ui import fonts
from rot.ui.font_picker import FontPickerDialog

SECTION_TITLES = (
    "Appearance",
    "Workspace",
    "Editor",
    "Terminal",
    "Search and Git",
    "Keybindings",
)
COLUMN_WIDTH = 820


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
    fontChosen = Signal(str, str, str)
    settingsChanged = Signal(object)
    keybindingsChanged = Signal(object)

    def __init__(self):
        super().__init__()
        self.setObjectName("settingsPage")
        self._settings = Settings()
        self._registry: CommandRegistry | None = None
        self._binding_editors: dict[str, QKeySequenceEdit] = {}
        self._binding_rows: list[tuple[QWidget, str]] = []
        self._sections: dict[str, QWidget] = {}
        self._loading = True
        self._edited_command = ""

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

        self._environment_timer = QTimer(self)
        self._environment_timer.setSingleShot(True)
        self._environment_timer.setInterval(500)
        self._environment_timer.timeout.connect(self._emit_settings)

        self._loading = False
        self.set_active(active_theme())
        self.set_fonts(fonts.current())

    # -- construction helpers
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
        self._workspace_section()
        self._editor_section()
        self._terminal_section()
        self._search_git_section()
        self._keybindings_section()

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
    def _subheading(layout: QVBoxLayout, title: str, subtitle: str = "") -> None:
        layout.addSpacing(18)
        label = QLabel(title)
        label.setObjectName("settingsSubheading")
        layout.addWidget(label)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("sectionSub")
            sub.setWordWrap(True)
            layout.addWidget(sub)
        layout.addSpacing(6)

    @staticmethod
    def _check(text: str, tip: str = "") -> QCheckBox:
        box = QCheckBox(text)
        if tip:
            box.setToolTip(tip)
            box.setAccessibleName(tip)
        return box

    @staticmethod
    def _field_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("fieldLabel")
        return label

    def _form(self) -> QFormLayout:
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        return form

    # -- sections
    def _appearance_section(self) -> None:
        _holder, layout = self._add_section(
            "Appearance", "Choose a theme, typography, and terminal text scale."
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

        self._subheading(
            layout, "Fonts", "Choose any installed family and face variant for each surface."
        )
        form = self._form()
        self.font_pickers: dict[str, QPushButton] = {}
        for area in fonts.AREAS:
            picker = QPushButton()
            picker.setObjectName("fontPicker")
            picker.setCursor(Qt.CursorShape.PointingHandCursor)
            picker.setMinimumWidth(300)
            picker.setMaximumWidth(420)
            picker.clicked.connect(lambda _=False, area=area: self._pick_font(area))
            form.addRow(self._field_label(fonts.LABELS[area]), picker)
            self.font_pickers[area] = picker
        layout.addLayout(form)

        self._subheading(layout, "Terminal text")
        form = self._form()
        self.terminal_font_size = QDoubleSpinBox()
        self.terminal_font_size.setRange(6.0, 32.0)
        self.terminal_font_size.setSingleStep(0.5)
        self.terminal_font_size.setDecimals(1)
        self.terminal_font_size.setSuffix(" pt")
        self.terminal_font_size.valueChanged.connect(self._emit_settings)
        self.terminal_line_height = QDoubleSpinBox()
        self.terminal_line_height.setRange(0.8, 2.0)
        self.terminal_line_height.setSingleStep(0.05)
        self.terminal_line_height.setDecimals(2)
        self.terminal_line_height.valueChanged.connect(self._emit_settings)
        form.addRow(self._field_label("Font size"), self.terminal_font_size)
        form.addRow(self._field_label("Line height"), self.terminal_line_height)
        layout.addLayout(form)

    def _workspace_section(self) -> None:
        _holder, layout = self._add_section(
            "Workspace", "Control what a new window restores and how the file tree starts."
        )
        form = self._form()
        self.restore_session = self._check(
            "Restore the previous workspace",
            "Restore windows, tabs, terminals, and layout when launched without a folder",
        )
        self.confirm_terminal_close = self._check(
            "Confirm before terminating a running terminal",
            "Ask before closing a terminal or project window while a command is running",
        )
        self.show_hidden_files = self._check(
            "Show hidden files", "Include dotfiles in the project tree"
        )
        self.drawer_expanded = self._check(
            "Start with the drawer expanded", "Used when a new workspace is opened"
        )
        self.terminal_visible = self._check(
            "Start with the terminal visible", "Used when a new workspace is opened"
        )
        self.drawer_width = QSpinBox()
        self.drawer_width.setRange(180, 560)
        self.drawer_width.setSuffix(" px")
        for box in (
            self.restore_session,
            self.confirm_terminal_close,
            self.show_hidden_files,
            self.drawer_expanded,
            self.terminal_visible,
        ):
            box.toggled.connect(self._emit_settings)
        self.drawer_width.valueChanged.connect(self._emit_settings)
        form.addRow(self.restore_session)
        form.addRow(self.confirm_terminal_close)
        form.addRow(self.show_hidden_files)
        form.addRow(self.drawer_expanded)
        form.addRow(self.terminal_visible)
        form.addRow(self._field_label("Default drawer width"), self.drawer_width)
        layout.addLayout(form)

    def _editor_section(self) -> None:
        _holder, layout = self._add_section(
            "Editor", "Set indentation, wrapping, and save behavior for every open file."
        )
        form = self._form()
        self.editor_tab_size = QSpinBox()
        self.editor_tab_size.setRange(1, 16)
        self.editor_tab_size.setSuffix(" columns")
        self.editor_insert_spaces = self._check(
            "Insert spaces for Tab", "Use spaces instead of tab characters"
        )
        self.editor_word_wrap = self._check("Word wrap")
        self.editor_line_numbers = self._check("Show line numbers")
        self.editor_auto_indent = self._check(
            "Auto-indent new lines", "Carry the current indentation to the next line"
        )
        self.editor_format_on_save = self._check(
            "Format Python files on save",
            "Run Ruff format after saving when the formatter is available",
        )
        self.editor_autosave = QComboBox()
        self.editor_autosave.addItem("Off", "off")
        self.editor_autosave.addItem("After 1 second", "after_delay")
        self.editor_large_file = QSpinBox()
        self.editor_large_file.setRange(1, 1000)
        self.editor_large_file.setSuffix(" MB")
        self.editor_tab_size.valueChanged.connect(self._emit_settings)
        for box in (
            self.editor_insert_spaces,
            self.editor_word_wrap,
            self.editor_line_numbers,
            self.editor_auto_indent,
            self.editor_format_on_save,
        ):
            box.toggled.connect(self._emit_settings)
        self.editor_autosave.currentIndexChanged.connect(self._emit_settings)
        self.editor_large_file.valueChanged.connect(self._emit_settings)
        form.addRow(self._field_label("Tab size"), self.editor_tab_size)
        form.addRow(self.editor_insert_spaces)
        form.addRow(self.editor_word_wrap)
        form.addRow(self.editor_line_numbers)
        form.addRow(self.editor_auto_indent)
        form.addRow(self.editor_format_on_save)
        form.addRow(self._field_label("Autosave"), self.editor_autosave)
        form.addRow(self._field_label("Open larger text files up to"), self.editor_large_file)
        layout.addLayout(form)

    def _terminal_section(self) -> None:
        _holder, layout = self._add_section(
            "Terminal",
            "New sessions use these defaults; view options apply to open sessions immediately.",
        )
        form = self._form()
        self.terminal_shell = QLineEdit()
        self.terminal_shell.setPlaceholderText("System login shell")
        self.terminal_shell.setToolTip("Shell executable, for example /bin/zsh")
        self.terminal_environment = QPlainTextEdit()
        self.terminal_environment.setObjectName("settingsEnvironment")
        self.terminal_environment.setPlaceholderText("KEY=VALUE, one per line")
        self.terminal_environment.setFixedHeight(86)
        self.terminal_environment.setToolTip(
            "Environment additions for new terminal sessions"
        )
        self.terminal_environment.setAccessibleName(
            "Terminal environment additions, one KEY=VALUE per line"
        )
        self.terminal_environment.textChanged.connect(
            lambda: self._environment_timer.start()
        )
        self.terminal_scrollback = QSpinBox()
        self.terminal_scrollback.setRange(100, 1_000_000)
        self.terminal_scrollback.setSingleStep(1000)
        self.terminal_cursor_style = QComboBox()
        for value, label in (("bar", "Bar"), ("block", "Block"), ("underline", "Underline")):
            self.terminal_cursor_style.addItem(label, value)
        self.terminal_copy_on_select = self._check(
            "Copy selection automatically", "Copy terminal selections to the clipboard"
        )
        self.terminal_shell_integration = self._check(
            "Enable shell integration",
            "Use OSC 133 prompt and command markers for exit status and duration",
        )
        self.terminal_dock_position = QComboBox()
        for value, label in (("bottom", "Bottom"), ("right", "Right")):
            self.terminal_dock_position.addItem(label, value)
        self.terminal_shell.editingFinished.connect(self._emit_settings)
        self.terminal_scrollback.valueChanged.connect(self._emit_settings)
        self.terminal_cursor_style.currentIndexChanged.connect(self._emit_settings)
        self.terminal_copy_on_select.toggled.connect(self._emit_settings)
        self.terminal_shell_integration.toggled.connect(self._emit_settings)
        self.terminal_dock_position.currentIndexChanged.connect(self._emit_settings)
        form.addRow(self._field_label("Default shell"), self.terminal_shell)
        form.addRow(self._field_label("Environment additions"), self.terminal_environment)
        form.addRow(self._field_label("Scrollback lines"), self.terminal_scrollback)
        form.addRow(self._field_label("Cursor style"), self.terminal_cursor_style)
        form.addRow(self.terminal_copy_on_select)
        form.addRow(self.terminal_shell_integration)
        form.addRow(self._field_label("Dock position"), self.terminal_dock_position)
        layout.addLayout(form)

    def _search_git_section(self) -> None:
        _holder, layout = self._add_section(
            "Search and Git", "Defaults for project search and the Git status adapter."
        )
        form = self._form()
        self.search_includes = QLineEdit()
        self.search_includes.setPlaceholderText("e.g. *.py src/**")
        self.search_excludes = QLineEdit()
        self.search_excludes.setPlaceholderText("e.g. *.min.js vendor/**")
        self.git_executable = QLineEdit()
        self.git_executable.setPlaceholderText("git (resolved from PATH)")
        self.git_refresh_seconds = QSpinBox()
        self.git_refresh_seconds.setRange(0, 600)
        self.git_refresh_seconds.setSuffix(" s")
        self.git_refresh_seconds.setSpecialValueText("Manual only")
        self.search_engine_status = QLabel("")
        self.search_engine_status.setObjectName("sectionSub")
        self.search_engine_status.setWordWrap(True)
        self.search_engine_status.setAccessibleName("ripgrep availability")
        self.git_status = QLabel("")
        self.git_status.setObjectName("sectionSub")
        self.git_status.setWordWrap(True)
        self.git_status.setAccessibleName("Git executable availability")
        for field in (self.search_includes, self.search_excludes, self.git_executable):
            field.editingFinished.connect(self._emit_settings)
        self.git_refresh_seconds.valueChanged.connect(self._emit_settings)
        form.addRow(self._field_label("Search engine"), self.search_engine_status)
        form.addRow(self._field_label("Default include globs"), self.search_includes)
        form.addRow(self._field_label("Default exclude globs"), self.search_excludes)
        form.addRow(self._field_label("Git executable"), self.git_executable)
        form.addRow(self._field_label("Git status"), self.git_status)
        form.addRow(self._field_label("Git status refresh"), self.git_refresh_seconds)
        layout.addLayout(form)

    def _keybindings_section(self) -> None:
        _holder, layout = self._add_section(
            "Keybindings",
            "Edit bindings for every registered command. Conflicts are resolved explicitly.",
        )
        self.binding_filter = QLineEdit()
        self.binding_filter.setObjectName("bindingFilter")
        self.binding_filter.setPlaceholderText("Filter commands")
        self.binding_filter.setClearButtonEnabled(True)
        self.binding_filter.setMaximumWidth(280)
        self.binding_filter.textChanged.connect(self._filter_bindings)
        layout.addWidget(self.binding_filter)
        layout.addSpacing(8)

        self.bindings_host = QWidget()
        self.bindings_host.setObjectName("bindingsHost")
        self.bindings_layout = QVBoxLayout(self.bindings_host)
        self.bindings_layout.setContentsMargins(0, 0, 0, 0)
        self.bindings_layout.setSpacing(0)
        layout.addWidget(self.bindings_host)

        layout.addSpacing(14)
        self.conflict_label = QLabel("")
        self.conflict_label.setObjectName("fieldLabel")
        self.conflict_label.setWordWrap(True)
        self.reset_bindings_button = QPushButton("Reset All to Defaults")
        self.reset_bindings_button.setObjectName("pill")
        self.reset_bindings_button.clicked.connect(self._reset_bindings)
        self.apply_bindings_button = QPushButton("Apply Keybindings")
        self.apply_bindings_button.setObjectName("pill")
        self.apply_bindings_button.clicked.connect(self._apply_keybindings)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(self.conflict_label, 1)
        row.addWidget(self.reset_bindings_button)
        row.addWidget(self.apply_bindings_button)
        layout.addLayout(row)

    # -- settings application
    def set_settings(self, settings: Settings) -> None:
        self._loading = True
        try:
            self._settings = settings
            self.restore_session.setChecked(settings.restore_session)
            self.confirm_terminal_close.setChecked(settings.confirm_terminal_close)
            self.show_hidden_files.setChecked(settings.show_hidden_files)
            self.drawer_expanded.setChecked(settings.drawer_expanded)
            self.terminal_visible.setChecked(settings.terminal_visible)
            self.drawer_width.setValue(settings.sidebar_width)
            self.editor_tab_size.setValue(settings.editor_tab_size)
            self.editor_insert_spaces.setChecked(settings.editor_insert_spaces)
            self.editor_word_wrap.setChecked(settings.editor_word_wrap)
            self.editor_line_numbers.setChecked(settings.editor_line_numbers)
            self.editor_auto_indent.setChecked(settings.editor_auto_indent)
            self.editor_format_on_save.setChecked(settings.editor_format_on_save)
            self._select_data(self.editor_autosave, settings.editor_autosave)
            self.editor_large_file.setValue(settings.editor_large_file_mb)
            self.terminal_shell.setText(settings.terminal_shell)
            self.terminal_environment.setPlainText(settings.terminal_environment)
            self.terminal_scrollback.setValue(settings.terminal_scrollback)
            self._select_data(self.terminal_cursor_style, settings.terminal_cursor_style)
            self.terminal_copy_on_select.setChecked(settings.terminal_copy_on_select)
            self.terminal_shell_integration.setChecked(settings.terminal_shell_integration)
            self._select_data(self.terminal_dock_position, settings.terminal_dock_position)
            self.terminal_font_size.setValue(settings.terminal_font_size)
            self.terminal_line_height.setValue(settings.terminal_line_height)
            self.search_includes.setText(settings.search_includes)
            self.search_excludes.setText(settings.search_excludes)
            self.git_executable.setText(settings.git_executable)
            self.git_refresh_seconds.setValue(settings.git_refresh_seconds)
            self.search_engine_status.setText(
                "ripgrep found on PATH."
                if ripgrep_available()
                else (
                    "ripgrep not found; project search is unavailable and "
                    "Quick Open uses a directory walk."
                )
            )
            self.git_status.setText(
                "Git executable found."
                if git_available(settings.git_executable)
                else "Git was not found; Git pages stay disabled until it is available."
            )
        finally:
            self._loading = False

    @staticmethod
    def _select_data(combo: QComboBox, value: str) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _emit_settings(self, *_args) -> None:
        if self._loading:
            return
        self._settings = replace(
            self._settings,
            sidebar_width=self.drawer_width.value(),
            restore_session=self.restore_session.isChecked(),
            confirm_terminal_close=self.confirm_terminal_close.isChecked(),
            show_hidden_files=self.show_hidden_files.isChecked(),
            drawer_expanded=self.drawer_expanded.isChecked(),
            terminal_visible=self.terminal_visible.isChecked(),
            editor_tab_size=self.editor_tab_size.value(),
            editor_insert_spaces=self.editor_insert_spaces.isChecked(),
            editor_word_wrap=self.editor_word_wrap.isChecked(),
            editor_line_numbers=self.editor_line_numbers.isChecked(),
            editor_auto_indent=self.editor_auto_indent.isChecked(),
            editor_format_on_save=self.editor_format_on_save.isChecked(),
            editor_autosave=self.editor_autosave.currentData(),
            editor_large_file_mb=self.editor_large_file.value(),
            terminal_shell=self.terminal_shell.text().strip(),
            terminal_environment=self.terminal_environment.toPlainText(),
            terminal_scrollback=self.terminal_scrollback.value(),
            terminal_cursor_style=self.terminal_cursor_style.currentData(),
            terminal_copy_on_select=self.terminal_copy_on_select.isChecked(),
            terminal_shell_integration=self.terminal_shell_integration.isChecked(),
            terminal_dock_position=self.terminal_dock_position.currentData(),
            terminal_font_size=self.terminal_font_size.value(),
            terminal_line_height=self.terminal_line_height.value(),
            search_includes=self.search_includes.text().strip(),
            search_excludes=self.search_excludes.text().strip(),
            git_executable=self.git_executable.text().strip(),
            git_refresh_seconds=self.git_refresh_seconds.value(),
        )
        self.settingsChanged.emit(self._settings)

    # -- fonts and themes
    def _pick_font(self, area: str) -> None:
        selected = FontPickerDialog.choose(area, self)
        if selected is not None:
            self.fontChosen.emit(area, selected.family, selected.style)

    def set_active(self, key: str) -> None:
        card = self.cards.get(key)
        if card is not None:
            card.setChecked(True)
        for candidate in self.cards.values():
            candidate.update()

    def set_fonts(self, values: dict[str, fonts.FontChoice]) -> None:
        for area, picker in self.font_pickers.items():
            selected = values.get(area) or fonts.choice(area)
            picker.setText(selected.label)
            picker.setToolTip(f"{fonts.LABELS[area]}: {selected.label}")
            picker.setFont(fonts.font(selected, 13))

    def refresh_theme(self) -> None:
        for card in self.cards.values():
            card.update()

    # -- keybindings
    def set_commands(self, registry: CommandRegistry) -> None:
        self._registry = registry
        self._populate_bindings()

    def _populate_bindings(self) -> None:
        registry = self._registry
        if registry is None:
            return
        while self.bindings_layout.count():
            item = self.bindings_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._binding_editors.clear()
        self._binding_rows.clear()

        for command in registry.commands():
            row = QWidget()
            row.setObjectName("bindingRow")
            row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            line = QHBoxLayout(row)
            line.setContentsMargins(10, 3, 6, 3)
            line.setSpacing(8)
            name = QLabel(command.title)
            name.setObjectName("bindingName")
            name.setToolTip(f"{command.title} ({command.command_id})")
            line.addWidget(name, 1)
            editor = QKeySequenceEdit(QKeySequence(registry.binding(command.command_id)))
            editor.setToolTip("Press a shortcut; press Backspace to clear")
            editor.setFixedWidth(168)
            editor.keySequenceChanged.connect(
                lambda sequence, command_id=command.command_id: self._binding_edited(
                    command_id, sequence
                )
            )
            line.addWidget(editor)
            self._binding_editors[command.command_id] = editor
            clear = QPushButton("Clear")
            clear.setObjectName("pill")
            clear.setToolTip(f"Clear the shortcut for {command.title}")
            clear.clicked.connect(
                lambda _checked=False, command_id=command.command_id: self._clear_binding(
                    command_id
                )
            )
            line.addWidget(clear)
            self.bindings_layout.addWidget(row)
            self._binding_rows.append(
                (row, f"{command.title} {command.command_id}".lower())
            )
        self._update_conflict_label()
        self._filter_bindings(self.binding_filter.text())

    def _filter_bindings(self, text: str) -> None:
        needle = text.strip().lower()
        for row, haystack in self._binding_rows:
            row.setVisible(not needle or needle in haystack)

    def _binding_edited(self, command_id: str, _sequence: QKeySequence) -> None:
        self._edited_command = command_id
        self._update_conflict_label()

    def _clear_binding(self, command_id: str) -> None:
        editor = self._binding_editors.get(command_id)
        if editor is not None:
            editor.setKeySequence(QKeySequence())
            self._edited_command = command_id
            self._update_conflict_label()

    def _effective_bindings(self) -> dict[str, str]:
        return {
            command_id: editor.keySequence().toString(
                QKeySequence.SequenceFormat.PortableText
            )
            for command_id, editor in self._binding_editors.items()
        }

    def _bindings_conflicts(self) -> dict[str, tuple[str, ...]]:
        used: dict[str, list[str]] = {}
        for command_id, sequence in self._effective_bindings().items():
            if sequence:
                used.setdefault(sequence, []).append(command_id)
        return {key: tuple(ids) for key, ids in used.items() if len(ids) > 1}

    def _update_conflict_label(self) -> None:
        conflicts = self._bindings_conflicts()
        if not conflicts:
            self.conflict_label.setText("No shortcut conflicts.")
            self.conflict_label.setStyleSheet("")
            return
        descriptions = []
        for sequence, command_ids in conflicts.items():
            titles = [self._registry.get(command_id).title for command_id in command_ids]
            descriptions.append(f"{sequence}: {', '.join(titles)}")
        self.conflict_label.setText("Conflicts — " + "; ".join(descriptions))
        self.conflict_label.setStyleSheet(f"color: {T['warn']};")

    def _reset_bindings(self) -> None:
        registry = self._registry
        if registry is None:
            return
        for command_id, editor in self._binding_editors.items():
            editor.setKeySequence(QKeySequence(registry.default_binding(command_id)))
        self._update_conflict_label()

    def _apply_keybindings(self) -> None:
        registry = self._registry
        if registry is None:
            return
        bindings = self._effective_bindings()
        while True:
            conflicts = self._bindings_conflicts()
            if not conflicts:
                break
            sequence, command_ids = next(iter(conflicts.items()))
            keep = self._edited_command if self._edited_command in command_ids else command_ids[0]
            titles = [registry.get(command_id).title for command_id in command_ids]
            box = QMessageBox(self)
            box.setWindowTitle("Shortcut Conflict")
            box.setText(f"{sequence} is assigned to {len(command_ids)} commands.")
            box.setInformativeText(
                f"{', '.join(titles)}\n\nAssign it to {registry.get(keep).title} "
                "and clear it from the other commands?"
            )
            use_button = box.addButton("Resolve", QMessageBox.ButtonRole.AcceptRole)
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(QMessageBox.StandardButton.Cancel)
            box.exec()
            if box.clickedButton() is not use_button:
                return
            for command_id in command_ids:
                if command_id != keep:
                    editor = self._binding_editors[command_id]
                    editor.setKeySequence(QKeySequence())
            bindings = self._effective_bindings()
        overrides = {
            command_id: sequence
            for command_id, sequence in bindings.items()
            if sequence != registry.default_binding(command_id)
        }
        registry.set_overrides(overrides)
        self._settings = replace(self._settings, keybindings=dict(overrides))
        self.keybindingsChanged.emit(overrides)
        self.conflict_label.setText("Keybindings applied.")
        self.conflict_label.setStyleSheet("")
