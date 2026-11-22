import re
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import (
    QRect,
    QRegularExpression,
    QRegularExpressionMatch,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
    QTextCursor,
    QTextDocument,
    QTextFormat,
)
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTabBar,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from rot.core import file_ops
from rot.core.diagnostics import Diagnostic, RuffRunner, format_text
from rot.core.documents import Document, DocumentService, ExternalChangeError
from rot.core.editor_backend import EditorOptions
from rot.core.highlighter import PygmentsHighlighter
from rot.core.recovery import RecoveryDraft, RecoveryEntry
from rot.core.session import TabState
from rot.core.settings import Settings
from rot.core.watcher import FileWatcher
from rot.theme.tokens import T
from rot.ui import fonts, zoom
from rot.ui.icons import file_icon, tint
from rot.ui.problems import ProblemsDialog

TAB_HEIGHT = 36
EDITOR_BASE_POINT_SIZE = 12
CLOSED_TAB_LIMIT = 10

_CAPTURE_REFERENCE = re.compile(r"\$\{(\d+)\}|\$(\d+)")


def _expand_captures(template: str, match: QRegularExpressionMatch) -> str:
    def substitute(reference: re.Match) -> str:
        index = int(reference.group(1) or reference.group(2))
        return match.captured(index) or ""

    return _CAPTURE_REFERENCE.sub(substitute, template)


class _EditorTabBar(QTabBar):
    """Editor tab strip that reports double-clicks on its empty area."""

    emptyDoubleClicked = Signal()

    def mouseDoubleClickEvent(self, event) -> None:
        if self.tabAt(event.position().toPoint()) < 0:
            self.emptyDoubleClicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)



class _Gutter(QWidget):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed

    def sizeHint(self):
        return QSize(self.ed.gutter_width(), 0)

    def paintEvent(self, e):
        self.ed.paint_gutter(e)


class CodeEditor(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        f = fonts.font(fonts.choice("editor"), EDITOR_BASE_POINT_SIZE)
        f.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(f)
        self._tab_size = 4
        self._insert_spaces = True
        self._auto_indent = True
        self._line_numbers = True
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * self._tab_size)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setCursorWidth(2)
        self.gutter = _Gutter(self)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self._highlight_current_line()
        self.blockCountChanged.connect(self._update_margin)
        self.updateRequest.connect(self._scroll_gutter)
        self._update_margin()
        self.highlighter = PygmentsHighlighter(self.document())

    def get_text(self) -> str:
        return self.toPlainText()

    def set_text(self, text: str) -> None:
        self.setPlainText(text)

    def is_dirty(self) -> bool:
        return self.document().isModified()

    def mark_clean(self) -> None:
        self.document().setModified(False)

    def goto(self, line: int, column: int = 1) -> None:
        block = self.document().findBlockByNumber(max(0, line - 1))
        if not block.isValid():
            block = self.document().lastBlock()
        cursor = QTextCursor(block)
        column_offset = min(max(0, column - 1), max(0, block.length() - 1))
        cursor.movePosition(
            QTextCursor.MoveOperation.Right,
            QTextCursor.MoveMode.MoveAnchor,
            column_offset,
        )
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def reveal_range(self, start: int, end: int) -> None:
        length = self.document().characterCount() - 1
        cursor = QTextCursor(self.document())
        cursor.setPosition(max(0, min(start, length)))
        cursor.setPosition(max(0, min(end, length)), QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def set_options(self, options: EditorOptions) -> None:
        if not 1 <= options.tab_size <= 16:
            raise ValueError("tab_size must be between 1 and 16")
        self._tab_size = options.tab_size
        self._insert_spaces = options.insert_spaces
        self._auto_indent = options.auto_indent
        self._line_numbers = options.line_numbers
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * self._tab_size)
        mode = (
            QPlainTextEdit.LineWrapMode.WidgetWidth
            if options.word_wrap
            else QPlainTextEdit.LineWrapMode.NoWrap
        )
        self.setLineWrapMode(mode)
        self.gutter.setVisible(self._line_numbers)
        self._update_margin()

    def _indent_unit(self) -> str:
        return " " * self._tab_size if self._insert_spaces else "\t"

    def _shift_blocks(self, indent: bool) -> None:
        cursor = self.textCursor()
        start_block = self.document().findBlock(cursor.selectionStart())
        end_block = self.document().findBlock(cursor.selectionEnd())
        if indent:
            cursor.beginEditBlock()
            block = start_block
            while block.isValid():
                edit = QTextCursor(block)
                edit.insertText(self._indent_unit())
                if block == end_block:
                    break
                block = block.next()
            cursor.endEditBlock()
            return
        unit = self._indent_unit()
        cursor.beginEditBlock()
        block = start_block
        while block.isValid():
            text = block.text()
            remove = 0
            if unit == "\t":
                remove = 1 if text.startswith("\t") else 0
            else:
                while remove < len(text) and remove < len(unit) and text[remove] == " ":
                    remove += 1
            if remove:
                edit = QTextCursor(block)
                edit.movePosition(
                    QTextCursor.MoveOperation.Right,
                    QTextCursor.MoveMode.KeepAnchor,
                    remove,
                )
                edit.removeSelectedText()
            if block == end_block:
                break
            block = block.next()
        cursor.endEditBlock()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Tab and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            if self.textCursor().hasSelection():
                self._shift_blocks(True)
            else:
                cursor = self.textCursor()
                if self._insert_spaces:
                    count = self._tab_size - cursor.positionInBlock() % self._tab_size
                    cursor.insertText(" " * count)
                else:
                    cursor.insertText("\t")
            event.accept()
            return
        if (
            event.key() == Qt.Key.Key_Backtab
            and event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self._shift_blocks(False)
            event.accept()
            return
        if (
            event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and self._auto_indent
            and not self.textCursor().hasSelection()
            and not event.modifiers() & (
                Qt.KeyboardModifier.ControlModifier
                | Qt.KeyboardModifier.AltModifier
                | Qt.KeyboardModifier.MetaModifier
            )
        ):
            cursor = self.textCursor()
            prefix = cursor.block().text()[: cursor.positionInBlock()]
            leading = prefix[: len(prefix) - len(prefix.lstrip(" \t"))]
            cursor.insertText("\n" + leading)
            event.accept()
            return
        super().keyPressEvent(event)

    def gutter_width(self) -> int:
        if not self._line_numbers:
            return 0
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 24 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_margin(self, *_):
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)

    def _scroll_gutter(self, rect, dy):
        if self.gutter.isHidden():
            return
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_margin()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))

    def _highlight_current_line(self) -> None:
        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor(T["line"]))
        selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        selection.cursor = self.textCursor()
        selection.cursor.clearSelection()
        self.setExtraSelections([selection])

    def refresh_theme(self) -> None:
        self._highlight_current_line()
        self.gutter.update()
        self.highlighter.refresh_theme()

    def set_font_choice(self, selected: fonts.FontChoice) -> None:
        font = fonts.font(selected, self.font().pointSizeF() or EDITOR_BASE_POINT_SIZE)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * self._tab_size)
        self._update_margin()
        self.gutter.update()

    def apply_zoom(self) -> None:
        font = QFont(self.font())
        font.setPointSizeF(EDITOR_BASE_POINT_SIZE * zoom.factor())
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * self._tab_size)
        self._update_margin()
        self.gutter.update()

    def paint_gutter(self, event):
        p = QPainter(self.gutter)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(event.rect(), QColor(T["window"]))
        current = self.textCursor().blockNumber()
        block = self.firstVisibleBlock()
        n = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                p.setPen(QColor(T["text"] if n == current else T["text2"]))
                p.drawText(
                    0,
                    top,
                    self.gutter.width() - 10,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight,
                    str(n + 1),
                )
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            n += 1


class ImageView(QLabel):
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pix = QPixmap()

    def load(self, path: Path) -> bool:
        self._pix = QPixmap(str(path))
        self._rescale()
        return not self._pix.isNull()

    def _rescale(self):
        if not self._pix.isNull():
            self.setPixmap(
                self._pix.scaled(
                    self.size() - QSize(24, 24),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale()


class _Unsupported(QWidget):
    def __init__(self):
        super().__init__()
        banner = QFrame()
        banner.setObjectName("banner")
        self.badge = QLabel("ⓘ")
        self.badge.setStyleSheet(f"color: {T['info']}; font-size: 18px;")
        self.msg = QLabel()
        self.msg.setWordWrap(True)
        self.btn = QPushButton("Open in default app")
        self.btn.setObjectName("pill")
        row = QHBoxLayout(banner)
        row.setContentsMargins(16, 14, 16, 14)
        row.addWidget(self.badge)
        row.addWidget(self.msg, 1)
        row.addWidget(self.btn)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.addWidget(banner)
        lay.addStretch(1)

    def refresh_theme(self) -> None:
        self.badge.setStyleSheet(f"color: {T['info']}; font-size: 18px;")


class _EmptyState(QWidget):
    def __init__(self):
        super().__init__()
        self.art = QLabel()
        self.art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("No file open")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("Choose a file in the sidebar to start editing.")
        hint.setObjectName("emptyHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chips = QHBoxLayout()
        chips.setSpacing(8)
        chips.addStretch(1)
        for keys, label in (("⌘B", "Files"), ("⌘F", "Find"), ("⌘`", "Terminal")):
            chip = QLabel(f"{keys}  {label}")
            chip.setObjectName("shortcutChip")
            chips.addWidget(chip)
        chips.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(8)
        lay.addStretch(1)
        lay.addWidget(self.art)
        lay.addWidget(title)
        lay.addWidget(hint)
        lay.addSpacing(10)
        lay.addLayout(chips)
        lay.addStretch(1)
        self.refresh_theme()

    def refresh_theme(self) -> None:
        self.art.setPixmap(file_icon("", color=T["faint"], size=44).pixmap(44, 44))


@dataclass
class _Document:
    key: str
    model: Document | None
    widget: QWidget
    view_kind: int
    editor: CodeEditor | None = None
    path: Path | None = None

    @property
    def name(self) -> str:
        return self.path.name if self.path is not None else "Untitled"

    @property
    def encoding(self) -> str:
        return self.model.encoding if self.model is not None else "UTF-8"

    @property
    def crlf(self) -> bool:
        return self.model.crlf if self.model is not None else False


@dataclass(frozen=True)
class _ClosedTab:
    path: str | None
    text: str = ""
    line: int = 1
    column: int = 1
    scroll: int = 0


class _CompareDialog(QDialog):
    """Read-only side-by-side view of the on-disk file and the editor buffer."""

    def __init__(self, parent, name: str, disk_text: str, editor_text: str):
        super().__init__(parent)
        self.setWindowTitle(f"Compare {name}")
        self.resize(920, 560)
        columns = QHBoxLayout(self)
        columns.setContentsMargins(16, 16, 16, 16)
        columns.setSpacing(12)
        for title, text in (("On Disk", disk_text), ("In Editor", editor_text)):
            column = QVBoxLayout()
            column.setSpacing(6)
            label = QLabel(title)
            label.setObjectName("fieldLabel")
            view = QPlainTextEdit()
            view.setReadOnly(True)
            view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
            font = fonts.font(fonts.choice("editor"), EDITOR_BASE_POINT_SIZE)
            font.setStyleHint(QFont.StyleHint.Monospace)
            view.setFont(font)
            view.setPlainText(text)
            column.addWidget(label)
            column.addWidget(view, 1)
            columns.addLayout(column, 1)
        close = QPushButton("Close")
        close.setObjectName("fontApply")
        close.clicked.connect(self.accept)
        columns.addWidget(
            close, 0, Qt.AlignmentFlag.AlignBottom
        )


class Viewer(QWidget):
    EMPTY, EDITOR, IMAGE, UNSUP = range(4)

    documentChanged = Signal()
    saved = Signal(str)

    def __init__(self, _root: Path):
        super().__init__()
        self.root = Path(_root)
        self.path: Path | None = None
        self._active_key: str | None = None
        self._documents: dict[str, _Document] = {}
        self._untitled_count = 0
        self._last_untitled_gesture = 0.0
        self._recent_paths: list[str] = []
        self.document_service = DocumentService()
        self._settings = Settings()
        self._format_on_save = False
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(1000)
        self._autosave_timer.timeout.connect(self._autosave)

        self.find_bar = QWidget(self)
        self.find_bar.setObjectName("findBar")
        self.find_bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("Find in file…")
        self.find_input.setClearButtonEnabled(True)
        self.find_input.returnPressed.connect(self.find_next)
        self.find_input.textChanged.connect(self._find_changed)
        self.replace_input = QLineEdit()
        self.replace_input.setPlaceholderText("Replace with…")
        self.replace_input.setClearButtonEnabled(True)
        self.replace_input.returnPressed.connect(self.replace)
        self.find_status = QLabel("")
        self.find_prev = QPushButton("↑")
        self.find_prev.setObjectName("pill")
        self.find_next_btn = QPushButton("↓")
        self.find_next_btn.setObjectName("pill")
        self.find_close = QPushButton("×")
        self.find_close.setObjectName("pill")
        self.find_prev.clicked.connect(lambda: self.find_next(backward=True))
        self.find_next_btn.clicked.connect(self.find_next)
        self.find_close.clicked.connect(self.hide_find)
        self.find_case = self._find_option("Aa", "Match case")
        self.find_word = self._find_option("W", "Whole word")
        self.find_regex = self._find_option(".*", "Regular expression")
        for option in (self.find_case, self.find_word, self.find_regex):
            option.toggled.connect(self._find_changed)
        self.replace_button = QPushButton("Replace")
        self.replace_button.setObjectName("pill")
        self.replace_all_button = QPushButton("All")
        self.replace_all_button.setObjectName("pill")
        self.replace_all_button.setToolTip("Replace all matches in this file")
        self.replace_button.clicked.connect(self.replace)
        self.replace_all_button.clicked.connect(self.replace_all)
        find_row = QHBoxLayout()
        find_row.setContentsMargins(0, 0, 0, 0)
        find_row.setSpacing(6)
        find_row.addWidget(self.find_input, 1)
        find_row.addWidget(self.find_status)
        find_row.addWidget(self.find_case)
        find_row.addWidget(self.find_word)
        find_row.addWidget(self.find_regex)
        find_row.addWidget(self.find_prev)
        find_row.addWidget(self.find_next_btn)
        find_row.addWidget(self.find_close)
        replace_row = QHBoxLayout()
        replace_row.setContentsMargins(0, 0, 0, 0)
        replace_row.setSpacing(6)
        replace_row.addWidget(self.replace_input, 1)
        replace_row.addWidget(self.replace_button)
        replace_row.addWidget(self.replace_all_button)
        fb = QVBoxLayout(self.find_bar)
        fb.setContentsMargins(12, 10, 12, 10)
        fb.setSpacing(4)
        fb.addLayout(find_row)
        fb.addLayout(replace_row)
        self.find_bar.hide()
        find_escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self.find_bar)
        find_escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        find_escape.activated.connect(self.hide_find)

        self.external_banner = QFrame()
        self.external_banner.setObjectName("banner")
        self.external_label = QLabel()
        self.external_label.setWordWrap(True)
        self.external_compare = QPushButton("Compare")
        self.external_compare.setObjectName("pill")
        self.external_reload = QPushButton("Reload")
        self.external_reload.setObjectName("pill")
        self.external_keep = QPushButton("Keep Mine")
        self.external_keep.setObjectName("pill")
        self.external_compare.clicked.connect(self._compare_external)
        self.external_reload.clicked.connect(self._reload_external)
        self.external_keep.clicked.connect(self._dismiss_external)
        banner_row = QHBoxLayout(self.external_banner)
        banner_row.setContentsMargins(14, 10, 14, 10)
        banner_row.setSpacing(6)
        banner_row.addWidget(self.external_label, 1)
        banner_row.addWidget(self.external_compare)
        banner_row.addWidget(self.external_reload)
        banner_row.addWidget(self.external_keep)
        self.external_banner.hide()
        self._banner_document: _Document | None = None
        self._watcher = FileWatcher(self)
        self._watcher.changed.connect(self._on_file_changed)

        self.tabs = _EditorTabBar(self)
        self.tabs.setObjectName("editorTabs")
        self.tabs.setAccessibleName("Editor tabs")
        self.tabs.setDocumentMode(True)
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setMovable(True)
        self.tabs.setTabsClosable(True)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.tabs.setIconSize(QSize(14, 14))
        self.tabs.setFixedHeight(TAB_HEIGHT)
        self.tabs.currentChanged.connect(self._activate_tab)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.emptyDoubleClicked.connect(self._tab_strip_double_clicked)

        self.stack = QStackedWidget()
        self.empty = _EmptyState()
        self.stack.addWidget(self.empty)

        self.position_label = QLabel("")
        self.position_label.setObjectName("editorPosition")
        self.diagnostics_button = QPushButton("")
        self.diagnostics_button.setObjectName("pill")
        self.diagnostics_button.hide()
        self.diagnostics_button.clicked.connect(self._show_problems)
        self._diagnostics: dict[str, tuple[tuple[Diagnostic, ...], str] | None] = {}
        self._diagnostics_runner = RuffRunner(self)
        self._diagnostics_runner.checked.connect(self._diagnostics_ready)
        self._diagnostics_runner.unavailable.connect(
            lambda: self.diagnostics_button.hide()
        )
        self.status_strip = QWidget()
        self.status_strip.setObjectName("editorStatus")
        status_row = QHBoxLayout(self.status_strip)
        status_row.setContentsMargins(12, 2, 14, 6)
        status_row.addStretch(1)
        status_row.addWidget(self.diagnostics_button)
        status_row.addWidget(self.position_label)
        self.status_strip.hide()

        self._closed_tabs: list[_ClosedTab] = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.external_banner)
        lay.addWidget(self.stack, 1)
        lay.addWidget(self.status_strip)

    # -- state
    def is_dirty(self) -> bool:
        document = self._active_document()
        return bool(document and document.editor and document.editor.document().isModified())

    @property
    def editor(self) -> CodeEditor | None:
        document = self._active_document()
        return document.editor if document else None

    def _active_document(self) -> _Document | None:
        if self._active_key is None:
            return None
        return self._documents.get(self._active_key)

    def confirm_discard(self) -> bool:
        document = self._active_document()
        return self.confirm_document_discard(document) if document else True

    def confirm_all_discard(self) -> bool:
        return all(self.confirm_document_discard(doc) for doc in self._documents.values())

    def confirm_discard_under(self, path: Path) -> bool:
        return all(
            self.confirm_document_discard(doc)
            for doc in self._documents.values()
            if doc.path is not None and self._path_is_within(doc.path, path)
        )

    def confirm_document_discard(self, document: _Document | None) -> bool:
        if not document or not document.editor or not document.editor.document().isModified():
            return True
        box = QMessageBox(self)
        box.setText(f"Save changes to {document.name}?")
        box.setStandardButtons(
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel
        )
        box.setDefaultButton(QMessageBox.StandardButton.Save)
        r = box.exec()
        if r == QMessageBox.StandardButton.Save:
            return self.save(document.key)
        return r == QMessageBox.StandardButton.Discard

    # -- find
    @staticmethod
    def _find_option(label: str, accessible: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName("findOption")
        button.setText(label)
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip(accessible)
        button.setAccessibleName(accessible)
        return button

    def _show_find_card(self) -> None:
        self._place_find_card()
        self.find_bar.show()
        self.find_bar.raise_()

    def _place_find_card(self) -> None:
        width = max(340, min(620, self.width() - 32))
        self.find_bar.setFixedWidth(width)
        self.find_bar.adjustSize()
        self.find_bar.move(self.width() - width - 16, 12)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.find_bar.isVisible():
            self._place_find_card()

    def show_find(self) -> None:
        if not self.editor:
            return
        self._show_find_card()
        self.find_input.setFocus()
        self.find_input.selectAll()
        self.find_next()

    def show_replace(self) -> None:
        if not self.editor:
            return
        self._show_find_card()
        if not self.find_input.text() and self.editor.textCursor().hasSelection():
            self.find_input.setText(self.editor.textCursor().selectedText())
        self.replace_input.setFocus()
        self.replace_input.selectAll()

    def hide_find(self) -> None:
        self.find_bar.hide()
        if self.editor:
            self.editor.setFocus()

    def _find_changed(self, _value=None) -> None:
        self.find_status.setText("")
        self.find_next()

    def _find_expression(self) -> QRegularExpression | None:
        needle = self.find_input.text()
        if not needle:
            return None
        pattern = needle if self.find_regex.isChecked() else QRegularExpression.escape(needle)
        if self.find_word.isChecked():
            pattern = rf"\b(?:{pattern})\b"
        expression = QRegularExpression(pattern)
        if not self.find_case.isChecked():
            expression.setPatternOptions(
                QRegularExpression.PatternOption.CaseInsensitiveOption
            )
        return expression

    def _find_expression_ready(self) -> QRegularExpression | None:
        expression = self._find_expression()
        if expression is None:
            self.find_status.setText("")
            return None
        if not expression.isValid():
            self.find_status.setText("Invalid pattern")
            return None
        return expression

    def find_next(self, backward: bool = False) -> None:
        editor = self.editor
        expression = self._find_expression_ready()
        if editor is None or expression is None:
            return
        flags = (
            QTextDocument.FindFlag.FindBackward
            if backward
            else QTextDocument.FindFlag(0)
        )
        if not editor.find(expression, flags):
            cursor = editor.textCursor()
            cursor.movePosition(
                QTextCursor.MoveOperation.Start if backward else QTextCursor.MoveOperation.End
            )
            editor.setTextCursor(cursor)
            if not editor.find(expression, flags):
                self.find_status.setText("No matches")
                return
        self.find_status.setText("Match")

    def replace(self) -> bool:
        editor = self.editor
        expression = self._find_expression_ready()
        if editor is None or expression is None:
            return False
        if not self._select_next_match(expression):
            return False
        editor.textCursor().insertText(self._replacement_text(expression))
        self.find_status.setText("Replaced")
        return True

    def replace_all(self) -> int:
        editor = self.editor
        expression = self._find_expression_ready()
        if editor is None or expression is None:
            return 0
        template = self.replace_input.text()
        matches: list[tuple[int, int, str]] = []
        block = editor.document().begin()
        while block.isValid():
            text = block.text()
            offset = 0
            while offset <= len(text):
                match = expression.match(text, offset)
                if not match.hasMatch():
                    break
                replacement = (
                    _expand_captures(template, match)
                    if self.find_regex.isChecked()
                    else template
                )
                matches.append(
                    (
                        block.position() + match.capturedStart(),
                        match.capturedLength(),
                        replacement,
                    )
                )
                if match.capturedLength() == 0:
                    if match.capturedEnd() >= len(text):
                        break
                    offset = match.capturedEnd() + 1
                else:
                    offset = match.capturedEnd()
            block = block.next()
        if not matches:
            self.find_status.setText("No matches")
            return 0
        cursor = editor.textCursor()
        cursor.beginEditBlock()
        for start, length, replacement in reversed(matches):
            cursor.setPosition(start)
            cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(replacement)
        cursor.endEditBlock()
        self.find_status.setText(f"Replaced {len(matches)}")
        return len(matches)

    def _select_next_match(self, expression: QRegularExpression) -> bool:
        editor = self.editor
        if editor is None:
            return False
        if self._selection_matches(expression):
            return True
        if editor.find(expression, QTextDocument.FindFlag(0)):
            return True
        cursor = editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        editor.setTextCursor(cursor)
        if editor.find(expression, QTextDocument.FindFlag(0)):
            return True
        self.find_status.setText("No matches")
        return False

    def _selection_matches(self, expression: QRegularExpression) -> bool:
        editor = self.editor
        if editor is None:
            return False
        cursor = editor.textCursor()
        if not cursor.hasSelection():
            return False
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        block = editor.document().findBlock(start)
        if not block.isValid() or end > block.position() + block.length() - 1:
            return False
        offset = start - block.position()
        match = expression.match(block.text(), offset)
        return (
            match.hasMatch()
            and match.capturedStart() == offset
            and match.capturedEnd() == offset + (end - start)
        )

    def _replacement_text(self, expression: QRegularExpression) -> str:
        template = self.replace_input.text()
        editor = self.editor
        if editor is None or not self.find_regex.isChecked():
            return template
        cursor = editor.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        block = editor.document().findBlock(start)
        if not block.isValid() or end > block.position() + block.length() - 1:
            return template
        offset = start - block.position()
        match = expression.match(block.text(), offset)
        if not match.hasMatch() or match.capturedStart() != offset:
            return template
        return _expand_captures(template, match)

    # -- navigation
    def goto_line(self, line: int | None = None) -> bool:
        editor = self.editor
        if editor is None:
            return False
        count = max(1, editor.blockCount())
        if line is None:
            current = editor.textCursor().blockNumber() + 1
            value, accepted = QInputDialog.getInt(
                self, "Go to Line", f"Line number (1–{count}):", current, 1, count
            )
            if not accepted:
                return False
            line = value
        editor.goto(max(1, min(line, count)))
        editor.setFocus()
        self._update_position_label()
        return True

    def _update_position_label(self) -> None:
        editor = self.editor
        if editor is None:
            self.position_label.setText("")
            return
        cursor = editor.textCursor()
        self.position_label.setText(
            f"Ln {cursor.blockNumber() + 1}, Col {cursor.positionInBlock() + 1}"
        )

    # -- tab lifecycle
    def close_others(self) -> None:
        for key in [key for key in self._documents if key != self._active_key]:
            index = self._tab_index(key)
            if index >= 0:
                self.close_tab(index)

    def close_tabs_to_right(self) -> None:
        index = self.tabs.currentIndex()
        if index < 0:
            return
        for tab_index in range(self.tabs.count() - 1, index, -1):
            self.close_tab(tab_index)

    def reopen_closed_tab(self) -> bool:
        while self._closed_tabs:
            entry = self._closed_tabs.pop()
            if entry.path is None:
                self.new_untitled(entry.text, modified=bool(entry.text))
                return True
            path = Path(entry.path)
            if not path.is_file() or not self.open_file(path):
                continue
            document = self._documents.get(str(path.resolve()))
            if document is not None and document.editor is not None:
                document.editor.goto(entry.line, entry.column)
                document.editor.verticalScrollBar().setValue(entry.scroll)
                self._update_position_label()
            return True
        return False

    # -- actions
    def open_file(self, path: Path) -> bool:
        try:
            path = path.expanduser().resolve(strict=True)
        except OSError as e:
            QMessageBox.warning(self, "Rama Open Terminal", f"Could not open file: {e}")
            return False
        if str(path) in self._documents:
            index = self._tab_index(str(path))
            self.tabs.setCurrentIndex(index)
            self._activate_tab(index)
            self._remember_recent(str(path))
            return True
        opened = self._load(path)
        if opened:
            self._remember_recent(str(path))
        return opened

    def reload(self) -> None:
        document = self._active_document()
        if (
            document
            and document.path is not None
            and self.confirm_document_discard(document)
        ):
            self._load(document.path, replace=True)

    def tab_states(self) -> tuple[TabState, ...]:
        """File-backed tabs in strip order, with cursor and scroll positions."""
        states = []
        for index in range(self.tabs.count()):
            document = self._documents.get(self.tabs.tabData(index))
            if document is None or document.path is None or document.editor is None:
                continue
            cursor = document.editor.textCursor()
            states.append(
                TabState(
                    path=str(document.path),
                    line=cursor.blockNumber() + 1,
                    column=cursor.positionInBlock() + 1,
                    scroll=document.editor.verticalScrollBar().value(),
                    selection_start=cursor.selectionStart(),
                    selection_end=cursor.selectionEnd(),
                )
            )
        return tuple(states)

    def active_path(self) -> str:
        return str(self.path) if self.path is not None else ""

    @property
    def recent_paths(self) -> tuple[str, ...]:
        return tuple(self._recent_paths)

    def _remember_recent(self, path: str) -> None:
        if path in self._recent_paths:
            self._recent_paths.remove(path)
        self._recent_paths.insert(0, path)
        del self._recent_paths[20:]

    def restore_tabs(self, states: tuple[TabState, ...], active: str = "") -> None:
        for state in states:
            path = Path(state.path)
            if not path.is_file() or not self.open_file(path):
                continue
            document = self._documents.get(str(path.resolve()))
            if document is None or document.editor is None:
                continue
            document.editor.goto(state.line, state.column)
            if state.selection_end > state.selection_start:
                limit = document.editor.document().characterCount() - 1
                cursor = document.editor.textCursor()
                cursor.setPosition(min(state.selection_start, limit))
                cursor.setPosition(
                    min(state.selection_end, limit), QTextCursor.MoveMode.KeepAnchor
                )
                document.editor.setTextCursor(cursor)
            document.editor.verticalScrollBar().setValue(state.scroll)
        if active:
            index = self._tab_index(active)
            if index >= 0:
                self.tabs.setCurrentIndex(index)

    # -- external changes and recovery
    def recovery_drafts(self) -> tuple[RecoveryDraft, ...]:
        drafts = []
        for document in self._documents.values():
            if document.editor is None:
                continue
            if not document.editor.document().isModified():
                continue
            drafts.append(
                RecoveryDraft(
                    document_id=document.key,
                    path=str(document.path) if document.path is not None else None,
                    text=document.editor.toPlainText(),
                    encoding=document.encoding,
                    crlf=document.crlf,
                )
            )
        return tuple(drafts)

    def recover(self, entries: tuple[RecoveryEntry, ...]) -> int:
        recovered = 0
        for entry in entries:
            document = self._recover_path_entry(entry)
            if document is not None:
                recovered += 1
            else:
                self.new_untitled(entry.text, modified=True)
                recovered += 1
        self.documentChanged.emit()
        return recovered

    def _recover_path_entry(self, entry: RecoveryEntry) -> _Document | None:
        if not entry.path:
            return None
        path = Path(entry.path)
        if not path.is_file() or not self.open_file(path):
            return None
        document = self._documents.get(str(path.resolve()))
        if document is None or document.editor is None:
            return None
        document.editor.setPlainText(entry.text)
        if document.model is not None:
            document.model.text = entry.text
            document.model.encoding = entry.encoding
            document.model.crlf = entry.crlf
        document.editor.document().setModified(True)
        return document

    def _on_file_changed(self, path_text: str) -> None:
        path = Path(path_text)
        document = self._document_for_path(path)
        if document is None or document.model is None:
            return
        if not path.exists():
            self._show_external_banner(document, deleted=True)
            return
        self._watcher.watch(path)
        if file_ops.file_identity(path) == document.model.disk_identity:
            return
        if document.editor is not None and not document.editor.document().isModified():
            self._load(path, replace=True)
            return
        self._show_external_banner(document, deleted=False)

    def _document_for_path(self, path: Path) -> _Document | None:
        try:
            resolved = path.resolve(strict=False)
        except OSError:
            return None
        for document in self._documents.values():
            if document.path is not None and document.path.resolve(strict=False) == resolved:
                return document
        return None

    def _show_external_banner(self, document: _Document, deleted: bool) -> None:
        self._banner_document = document
        if deleted:
            self.external_label.setText(
                f"{document.name} was deleted on disk. The editor keeps your buffer."
            )
            self.external_compare.hide()
            self.external_reload.hide()
            self.external_keep.setText("Dismiss")
        else:
            self.external_label.setText(f"{document.name} changed on disk.")
            self.external_compare.show()
            self.external_reload.show()
            self.external_keep.setText("Keep Mine")
        self.external_banner.show()

    def _hide_external_banner(self) -> None:
        self._banner_document = None
        self.external_banner.hide()

    def _compare_external(self) -> None:
        document = self._banner_document
        if document is None or document.path is None or document.editor is None:
            self._hide_external_banner()
            return
        try:
            disk_text, _encoding, _crlf = file_ops.read_text(document.path)
        except OSError:
            self._hide_external_banner()
            return
        _CompareDialog(
            self, document.name, disk_text, document.editor.toPlainText()
        ).exec()

    def _reload_external(self) -> None:
        document = self._banner_document
        self._hide_external_banner()
        if document is not None and document.path is not None and document.path.is_file():
            self._load(document.path, replace=True)

    def _dismiss_external(self) -> None:
        self._hide_external_banner()

    def update_path_after_move(self, old: Path, new: Path) -> None:
        old, new = old.resolve(strict=False), new.resolve(strict=False)
        self.document_service.move(old, new)
        for key, document in list(self._documents.items()):
            if document.path is None:
                continue
            try:
                relative = document.path.resolve(strict=False).relative_to(old)
            except ValueError:
                continue
            moved = new / relative
            index = self._tab_index(key)
            self._documents.pop(key)
            if document.path is not None:
                self._watcher.unwatch(document.path)
            document.path = moved
            if document.model is not None:
                document.model.path = moved
            new_key = str(moved)
            document.key = new_key
            self._documents[new_key] = document
            self._watcher.watch(moved)
            self.tabs.setTabData(index, new_key)
            self.tabs.setTabToolTip(index, str(moved))
            self.tabs.setTabIcon(index, file_icon(moved.name))
            self._update_tab_label(new_key)
            if self._active_key == key:
                self._active_key = new_key
                self.path = moved
                self._activate_document(document)

    def close_file(self) -> None:
        document = self._active_document()
        if document is not None and self.confirm_discard():
            self._remove_document(document.key)

    def close_paths_under(self, path: Path) -> None:
        for key, document in list(self._documents.items()):
            if document.path is not None and self._path_is_within(document.path, path):
                self._remove_document(key, remember=False)

    def has_open_path_under(self, path: Path) -> bool:
        return any(
            document.path is not None and self._path_is_within(document.path, path)
            for document in self._documents.values()
        )

    def _load(self, path: Path, replace: bool = False) -> bool:
        """Create a new tab, or replace its content only after a successful reload."""
        try:
            model = self.document_service.open(path, reload=replace, discard_dirty=replace)
        except OSError as e:
            QMessageBox.warning(self, "Rama Open Terminal", f"Could not open file: {e}")
            return False

        editor = None
        if model.text is not None:
            text = model.text
            editor = CodeEditor()
            self._configure_editor(editor)
            editor.highlighter.set_lexer(path.name, text)
            editor.setPlainText(text)
            editor.document().setModified(False)
            widget = editor
            view_kind = self.EDITOR
        elif model.kind == "image":
            image = ImageView()
            if image.load(path):
                widget = image
                view_kind = self.IMAGE
            else:
                widget = self._unsupported_page(path)
                view_kind = self.UNSUP
        else:
            widget = self._unsupported_page(path)
            view_kind = self.UNSUP

        key = str(path)
        document = _Document(
            key=key,
            model=model,
            widget=widget,
            view_kind=view_kind,
            editor=editor,
            path=path,
        )
        if editor:
            editor.document().modificationChanged.connect(
                lambda modified, d=document: self._document_modified(d, modified)
            )
            editor.textChanged.connect(
                lambda e=editor, d=document: self._document_text_changed(d, e)
            )
            editor.cursorPositionChanged.connect(self._update_position_label)
        existing = self._documents.get(key)
        if existing and replace:
            stack_index = self.stack.indexOf(existing.widget)
            self.stack.insertWidget(stack_index, widget)
            self.stack.removeWidget(existing.widget)
            existing.widget.setParent(None)
            existing.widget.deleteLater()
            self._documents[key] = document
            self._update_tab_label(key)
            self._activate_document(document)
        else:
            self._documents[key] = document
            self.stack.addWidget(widget)
            self.tabs.blockSignals(True)
            index = self.tabs.addTab(path.name)
            self.tabs.setTabIcon(index, file_icon(path.name))
            self.tabs.setTabData(index, key)
            self.tabs.setTabToolTip(index, str(path))
            self._install_close_button(index)
            self.tabs.setCurrentIndex(index)
            self.tabs.blockSignals(False)
            self._activate_tab(index)
        self._watcher.watch(path)
        self.documentChanged.emit()
        return True

    def _tab_strip_double_clicked(self) -> None:
        # A double-click can arrive as a burst of dblclick events; open one buffer per gesture.
        now = time.monotonic()
        if now - self._last_untitled_gesture < 0.35:
            return
        self._last_untitled_gesture = now
        self.new_untitled()

    def new_untitled(self, text: str = "", modified: bool = False) -> bool:
        """Open an unsaved editor buffer, reusing a blank untouched one."""
        if not text and not modified:
            for document in reversed(tuple(self._documents.values())):
                if document.path is not None or document.editor is None:
                    continue
                if document.editor.toPlainText() or document.editor.document().isModified():
                    continue
                index = self._tab_index(document.key)
                if index < 0:
                    continue
                self.tabs.setCurrentIndex(index)
                self._activate_tab(index)
                document.editor.setFocus()
                return False

        self._untitled_count += 1
        key = f"untitled:{self._untitled_count}"
        editor = CodeEditor()
        self._configure_editor(editor)
        editor.highlighter.set_lexer("untitled.txt", text)
        editor.setPlainText(text)
        editor.document().setModified(False)
        document = _Document(
            key=key,
            model=None,
            widget=editor,
            view_kind=self.EDITOR,
            editor=editor,
        )
        editor.document().modificationChanged.connect(
            lambda changed, d=document: self._document_modified(d, changed)
        )
        editor.textChanged.connect(
            lambda e=editor, d=document: self._document_text_changed(d, e)
        )
        editor.cursorPositionChanged.connect(self._update_position_label)
        if modified:
            editor.document().setModified(True)
        self._documents[key] = document
        self.stack.addWidget(editor)
        self.tabs.blockSignals(True)
        index = self.tabs.addTab("Untitled")
        self.tabs.setTabIcon(index, file_icon(""))
        self.tabs.setTabData(index, key)
        self.tabs.setTabToolTip(index, "Unsaved file")
        self._install_close_button(index)
        self.tabs.setCurrentIndex(index)
        self.tabs.blockSignals(False)
        self._activate_tab(index)
        self._update_tab_label(key)
        editor.setFocus()
        self.documentChanged.emit()
        return True

    def _save_untitled(self, document: _Document) -> bool:
        if document.editor is None:
            return False
        suggested = self.root / "Untitled.txt"
        filename, _ = QFileDialog.getSaveFileName(self, "Save File", str(suggested))
        if not filename:
            return False
        path = Path(filename).expanduser().resolve(strict=False)
        new_key = str(path)
        if new_key in self._documents and self._documents[new_key] is not document:
            QMessageBox.warning(self, "Rama Open Terminal", f"{path.name} is already open.")
            return False
        text = document.editor.toPlainText()
        model = Document(path, "text", "UTF-8", False, None, text, None)
        try:
            self.document_service.save(model)
        except (OSError, UnicodeError) as e:
            QMessageBox.warning(self, "Rama Open Terminal", f"Could not save: {e}")
            return False
        old_key = document.key
        index = self._tab_index(old_key)
        self._documents.pop(old_key, None)
        document.model = model
        document.path = path
        document.key = new_key
        self._documents[new_key] = document
        self._watcher.watch(path)
        self._remember_recent(new_key)
        self.tabs.setTabData(index, new_key)
        self.tabs.setTabToolTip(index, str(path))
        self.tabs.setTabIcon(index, file_icon(path.name))
        document.editor.highlighter.set_lexer(path.name, text)
        if self._active_key == old_key:
            self._active_key = new_key
            self.path = path
        document.editor.document().setModified(False)
        self._update_tab_label(new_key)
        self._after_save(path)
        return True

    def _unsupported_page(self, path: Path) -> _Unsupported:
        page = _Unsupported()
        page.msg.setText("This file is binary or too large to open in the editor.")
        page.btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))))
        return page

    def _activate_tab(self, index: int) -> None:
        if index < 0:
            self._clear_active()
            return
        key = self.tabs.tabData(index)
        document = self._documents.get(key) if isinstance(key, str) else None
        if document:
            self._activate_document(document)

    def _activate_document(self, document: _Document) -> None:
        self._active_key = document.key
        self.path = document.path
        self.stack.setCurrentWidget(document.widget)
        self.status_strip.show()
        self._update_position_label()
        self.hide_find()
        self._refresh_diagnostics_button()

    def _clear_active(self) -> None:
        self._active_key = None
        self.path = None
        self.hide_find()
        self.stack.setCurrentWidget(self.empty)
        self.position_label.setText("")
        self.diagnostics_button.hide()
        self.status_strip.hide()

    def _maybe_run_diagnostics(self, path: Path) -> None:
        if path.suffix.lower() != ".py":
            return
        key = str(path)
        if key in self._diagnostics:
            return
        self._diagnostics[key] = None
        self._diagnostics_runner.check(path)

    def _diagnostics_ready(self, path: str, diagnostics, error: str) -> None:
        if not path:
            return
        self._diagnostics[path] = (tuple(diagnostics), error)
        if self.path is not None and str(self.path) == path:
            self._refresh_diagnostics_button()

    def _refresh_diagnostics_button(self) -> None:
        if self.path is None:
            self.diagnostics_button.hide()
            return
        data = self._diagnostics.get(str(self.path))
        if data is None:
            self.diagnostics_button.hide()
            return
        diagnostics, error = data
        if error:
            self.diagnostics_button.hide()
            return
        self.diagnostics_button.setVisible(True)
        if diagnostics:
            count = len(diagnostics)
            self.diagnostics_button.setText(
                f"{count} problem{'s' if count != 1 else ''}"
            )
            self.diagnostics_button.setEnabled(True)
            tooltip = "\n".join(item.label for item in diagnostics[:8])
            if count > 8:
                tooltip += f"\n… and {count - 8} more"
            self.diagnostics_button.setToolTip(tooltip)
        else:
            self.diagnostics_button.setText("Ruff clean")
            self.diagnostics_button.setEnabled(False)
            self.diagnostics_button.setToolTip("No Ruff findings for this file")

    def _show_problems(self) -> None:
        if self.path is None:
            return
        data = self._diagnostics.get(str(self.path))
        if not data or not data[0]:
            return
        dialog = ProblemsDialog(str(self.path), data[0], self)
        dialog.locationChosen.connect(
            lambda line, column: self.editor and self.editor.goto(line, column)
        )
        dialog.exec()

    def _after_save(self, path: Path) -> None:
        self._maybe_format_after_save(path)
        if not self.any_dirty():
            self._autosave_timer.stop()
        self.saved.emit(str(path))
        self._diagnostics.pop(str(path), None)
        self._maybe_run_diagnostics(path)
        self._refresh_diagnostics_button()

    def check_diagnostics(self) -> None:
        if self.path is None:
            return
        self._diagnostics.pop(str(self.path), None)
        self._maybe_run_diagnostics(self.path)
        self._refresh_diagnostics_button()

    def _document_modified(self, document: _Document, _modified: bool) -> None:
        self._update_tab_label(document.key)
        if self._settings.editor_autosave == "after_delay":
            if self.any_dirty():
                self._autosave_timer.start()
            else:
                self._autosave_timer.stop()
        self.documentChanged.emit()

    def _document_text_changed(self, document: _Document, editor: CodeEditor) -> None:
        if document.model is not None:
            document.model.text = editor.toPlainText()
        self.documentChanged.emit()

    def _update_tab_label(self, key: str) -> None:
        index = self._tab_index(key)
        document = self._documents.get(key)
        if index >= 0 and document:
            modified = bool(document.editor and document.editor.document().isModified())
            self.tabs.setTabText(index, f"{document.name}{' •' if modified else ''}")

    def refresh_theme(self) -> None:
        for index in range(self.tabs.count()):
            data = self.tabs.tabData(index)
            if data:
                self.tabs.setTabIcon(index, file_icon(Path(data).name))
        for document in self._documents.values():
            if document.editor is not None:
                document.editor.refresh_theme()
            else:
                refresh = getattr(document.widget, "refresh_theme", None)
                if callable(refresh):
                    refresh()
        self.empty.refresh_theme()

    def apply_fonts(self) -> None:
        selected = fonts.choice("editor")
        for document in self._documents.values():
            if document.editor is not None:
                document.editor.set_font_choice(selected)

    def apply_preferences(self, settings: Settings) -> None:
        self._settings = settings
        self._format_on_save = settings.editor_format_on_save
        self.document_service.max_open_bytes = settings.editor_large_file_mb * 1024 * 1024
        options = self._editor_options()
        for document in self._documents.values():
            if document.editor is not None:
                document.editor.set_options(options)
        if settings.editor_autosave == "after_delay":
            if self.any_dirty():
                self._autosave_timer.start()
        else:
            self._autosave_timer.stop()

    def _editor_options(self) -> EditorOptions:
        settings = self._settings
        return EditorOptions(
            tab_size=settings.editor_tab_size,
            word_wrap=settings.editor_word_wrap,
            insert_spaces=settings.editor_insert_spaces,
            auto_indent=settings.editor_auto_indent,
            line_numbers=settings.editor_line_numbers,
        )

    def _configure_editor(self, editor: CodeEditor) -> None:
        editor.set_options(self._editor_options())

    def any_dirty(self) -> bool:
        return any(
            document.editor is not None and document.editor.document().isModified()
            for document in self._documents.values()
        )

    def _autosave(self) -> None:
        if self._settings.editor_autosave != "after_delay":
            return
        for document in tuple(self._documents.values()):
            if (
                document.path is not None
                and document.editor is not None
                and document.editor.document().isModified()
            ):
                self.save(document.key)

    def _maybe_format_after_save(self, path: Path) -> None:
        if not self._format_on_save or path.suffix.lower() != ".py":
            return
        document = self._document_for_path(path)
        if document is None or document.model is None or document.model.text is None:
            return
        formatted = format_text(path, document.model.text)
        if formatted is None or formatted == document.model.text:
            return
        document.model.text = formatted
        try:
            self.document_service.save(document.model, allow_external_overwrite=True)
        except (OSError, UnicodeError):
            return
        editor = document.editor
        if editor is not None:
            position = editor.textCursor().position()
            editor.blockSignals(True)
            editor.setPlainText(formatted)
            editor.blockSignals(False)
            cursor = editor.textCursor()
            cursor.setPosition(min(position, editor.document().characterCount() - 1))
            editor.setTextCursor(cursor)
            editor.document().setModified(False)
        self._watcher.watch(path)

    def apply_zoom(self) -> None:
        for document in self._documents.values():
            if document.editor is not None:
                document.editor.apply_zoom()

    def shutdown(self) -> None:
        self._diagnostics_runner.shutdown()

    def _tab_index(self, key: str) -> int:
        for index in range(self.tabs.count()):
            if self.tabs.tabData(index) == key:
                return index
        return -1

    def _install_close_button(self, index: int) -> None:
        button = QToolButton()
        button.setObjectName("tabClose")
        tint(button, "close", 10, "#8a8a8a")
        button.setIconSize(QSize(10, 10))
        button.setFixedSize(16, 16)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setToolTip("Close file")
        button.setAccessibleName("Close file")
        button.clicked.connect(lambda *_, b=button: self._close_button_clicked(b))
        self.tabs.setTabButton(index, QTabBar.ButtonPosition.RightSide, button)

    def _close_button_clicked(self, button: QToolButton) -> None:
        for index in range(self.tabs.count()):
            if self.tabs.tabButton(index, QTabBar.ButtonPosition.RightSide) is button:
                self.close_tab(index)
                return

    def close_tab(self, index: int) -> None:
        key = self.tabs.tabData(index)
        document = self._documents.get(key) if isinstance(key, str) else None
        if document and self.confirm_document_discard(document):
            self._remove_document(document.key)

    def _remember_closed(self, document: _Document) -> None:
        editor = document.editor
        if editor is None and document.path is None:
            return
        cursor = editor.textCursor() if editor is not None else None
        entry = _ClosedTab(
            path=str(document.path) if document.path is not None else None,
            text=editor.toPlainText() if editor is not None and document.path is None else "",
            line=cursor.blockNumber() + 1 if cursor else 1,
            column=cursor.positionInBlock() + 1 if cursor else 1,
            scroll=editor.verticalScrollBar().value() if editor is not None else 0,
        )
        self._closed_tabs.append(entry)
        excess = len(self._closed_tabs) - CLOSED_TAB_LIMIT
        if excess > 0:
            del self._closed_tabs[:excess]

    def _remove_document(self, key: str, *, remember: bool = True) -> None:
        index = self._tab_index(key)
        document = self._documents.pop(key, None)
        if index < 0 or document is None:
            return
        if remember:
            self._remember_closed(document)
        if document.path is not None:
            self._watcher.unwatch(document.path)
        if self._banner_document is document:
            self._hide_external_banner()
        if document.model is not None:
            self.document_service.close(document.model, discard_dirty=True)
        was_active = self._active_key == key
        if was_active:
            self._active_key = None
            self.path = None
        self.tabs.blockSignals(True)
        self.tabs.removeTab(index)
        self.stack.removeWidget(document.widget)
        document.widget.setParent(None)
        document.widget.deleteLater()
        if was_active:
            next_index = min(index, self.tabs.count() - 1)
        else:
            active_key = self._active_key
            next_index = (
                self._tab_index(active_key) if active_key is not None else self.tabs.currentIndex()
            )
        self.tabs.setCurrentIndex(next_index)
        self.tabs.blockSignals(False)
        if next_index >= 0:
            self._activate_tab(next_index)
        else:
            self._clear_active()
        self.documentChanged.emit()

    @staticmethod
    def _path_is_within(path: Path, parent: Path) -> bool:
        try:
            path.resolve(strict=False).relative_to(parent.resolve(strict=False))
            return True
        except ValueError:
            return False

    def save(self, key: str | None = None) -> bool:
        document = self._documents.get(key) if key is not None else self._active_document()
        if not document or not document.editor:
            return False
        if document.path is None:
            return self._save_untitled(document)
        document.model.text = document.editor.toPlainText()
        try:
            self.document_service.save(document.model)
        except ExternalChangeError:
            box = QMessageBox(self)
            box.setWindowTitle("File changed on disk")
            box.setText(f"{document.path.name} changed outside Rama Open Terminal.")
            box.setInformativeText(
                "Overwrite the external changes with your current editor contents?"
            )
            box.setStandardButtons(
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
            )
            box.setDefaultButton(QMessageBox.StandardButton.Cancel)
            if box.exec() != QMessageBox.StandardButton.Yes:
                return False
            try:
                self.document_service.save(document.model, allow_external_overwrite=True)
            except (OSError, UnicodeError) as e:
                QMessageBox.warning(self, "Rama Open Terminal", f"Could not save: {e}")
                return False
        except (OSError, UnicodeError) as e:
            QMessageBox.warning(self, "Rama Open Terminal", f"Could not save: {e}")
            return False
        document.editor.document().setModified(False)
        self._after_save(document.path)
        return True
