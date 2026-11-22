import os
import re
import subprocess
from pathlib import Path

from PySide6.QtCore import (
    QDir,
    QEasingCurve,
    QModelIndex,
    QPoint,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    QSortFilterProxyModel,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QFontInfo, QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFileSystemModel,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)
from send2trash import send2trash

from rot.core.cloud import cloud_kind
from rot.core.path_policy import child_path, ensure_within
from rot.theme.tokens import ROW_H, T
from rot.ui import fonts, zoom
from rot.ui.git_page import tone_color
from rot.ui.icons import file_icon, folder_icon, tint

TREE_ICON = 14
CLOUD_ROLE = Qt.ItemDataRole.UserRole + 1
SEARCH_RESULT_LIMIT = 400


class _DirsFirstProxy(QSortFilterProxyModel):
    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = Path(root).resolve()
        self._tones: dict[str, str] = {}
        self._cloud: dict[str, str] = {}

    def set_git_files(self, tones: dict[str, str]) -> None:
        self._tones = tones
        self.layoutChanged.emit()

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.ForegroundRole and index.column() == 0:
            path = Path(self.sourceModel().filePath(self.mapToSource(index)))
            try:
                relative = path.resolve(strict=False).relative_to(self.root).as_posix()
            except ValueError:
                relative = ""
            tone = self._tones.get(relative)
            if tone:
                return tone_color(tone)
        if role == Qt.ItemDataRole.DecorationRole and index.column() == 0:
            source = self.mapToSource(index)
            if self.sourceModel().isDir(source):
                return folder_icon(size=TREE_ICON)
            return file_icon(self.sourceModel().fileName(source), size=TREE_ICON)
        if role == CLOUD_ROLE and index.column() == 0:
            source = self.mapToSource(index)
            if self.sourceModel().isDir(source):
                path = self.sourceModel().filePath(source)
                kind = self._cloud.get(path)
                if kind is None:
                    kind = cloud_kind(Path(path))
                    self._cloud[path] = kind
                return kind
        return super().data(index, role)

    def lessThan(self, left: QModelIndex, right: QModelIndex) -> bool:
        m = self.sourceModel()
        ld, rd = m.isDir(left), m.isDir(right)
        if ld != rd:
            return ld  # directories first (also when descending, order is flipped by Qt)
        return m.fileName(left).casefold() < m.fileName(right).casefold()


class _Delegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        s = super().sizeHint(option, index)
        s.setHeight(ROW_H)
        return s

    def paint(self, painter, option, index) -> None:
        kind = index.data(CLOUD_ROLE) if index.column() == 0 else None
        if kind not in ("cloud", "local"):
            super().paint(painter, option, index)
            return
        font = QFont(option.font)
        font.setPointSizeF(max(7.0, font.pointSizeF() - 3.0))
        metrics = QFontMetrics(font)
        label = "Cloud" if kind == "cloud" else "Local"
        chip_width = metrics.horizontalAdvance(label) + 10
        text_option = QStyleOptionViewItem(option)
        text_option.rect = QRect(option.rect)
        text_option.rect.setRight(option.rect.right() - chip_width - 6)
        super().paint(painter, text_option, index)

        chip = QRectF(
            option.rect.right() - chip_width - 4,
            option.rect.center().y() - 7,
            chip_width,
            14,
        )
        if kind == "cloud":
            background = QColor(T["accent"])
            background.setAlpha(38)
            foreground = QColor(T["accent"])
        else:
            background = QColor(T["text2"])
            background.setAlpha(20)
            foreground = QColor(T["muted"])
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(font)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(chip, 7, 7)
        painter.setPen(foreground)
        painter.drawText(chip, Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()


class _Tree(QTreeView):
    """Rounded row highlight for hover and selection."""

    blankDoubleClicked = Signal()

    def mouseDoubleClickEvent(self, event) -> None:
        if not self.indexAt(event.position().toPoint()).isValid():
            self.blankDoubleClicked.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def drawRow(self, painter: QPainter, option, index) -> None:
        selected = self.selectionModel().isSelected(index)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if selected or hover:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(T["selected"] if selected else T["tree_hover"]))
            painter.drawRoundedRect(option.rect.adjusted(6, 1, -6, -1), 7, 7)
            painter.restore()
        super().drawRow(painter, option, index)


class Sidebar(QWidget):
    fileActivated = Signal(str)
    newUntitledRequested = Signal()
    toggleRequested = Signal()
    searchRequested = Signal()
    fileSearchRequested = Signal()
    gitRequested = Signal()
    gitCommitRequested = Signal()
    gitSyncRequested = Signal()
    gitNewBranchRequested = Signal()
    gitSwitchBranchRequested = Signal(str)
    gitPullRequested = Signal()
    gitPushRequested = Signal()
    gitInitRequested = Signal()
    gitBranchesRequested = Signal()
    pathTrashed = Signal(str)
    pathRenamed = Signal(str, str)

    def __init__(self, root: Path):
        super().__init__()
        self.setObjectName("sidebar")
        self.root = root.resolve()
        self.beforeTrash = None  # optional synchronous lifecycle guard
        self._git_is_repo = False
        self._git_known = False
        self._git_branch = ""
        self._branches: list[str] = []
        self._collapsed = False
        self._show_hidden = False
        self._file_search = False
        self._all_files: list[str] | None = None
        self._last_search: tuple[str, bool, bool, bool] | None = None
        self._result_queue: list[str] = []
        self._fades: dict[QWidget, QPropertyAnimation] = {}
        self._insert_timer = QTimer(self)
        self._insert_timer.setInterval(8)
        self._insert_timer.timeout.connect(self._insert_chunk)

        self.model = QFileSystemModel(self)
        self.model.setFilter(QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot)  # no dotfiles
        self.model.setRootPath(str(root))
        self.proxy = _DirsFirstProxy(root, self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setDynamicSortFilter(True)
        self.proxy.sort(0)

        self.tree = _Tree()
        self.tree.setModel(self.proxy)
        self.tree.setRootIndex(self.proxy.mapFromSource(self.model.index(str(root))))
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(14)
        self.tree.setIconSize(QSize(TREE_ICON, TREE_ICON))
        self.tree.setAnimated(True)
        self.tree.setMouseTracking(True)
        self.tree.viewport().setMouseTracking(True)
        self.tree.setItemDelegate(_Delegate(self.tree))
        self.tree.setUniformRowHeights(True)
        self.tree.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        pal = self.tree.palette()
        pal.setColor(pal.ColorRole.Highlight, QColor(0, 0, 0, 0))  # we paint our own pill
        pal.setColor(pal.ColorRole.HighlightedText, QColor(T["text"]))
        self.tree.setPalette(pal)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._context_menu)
        self.tree.clicked.connect(self._activated)
        self.tree.activated.connect(self._activated)
        self.tree.blankDoubleClicked.connect(self._blank_double_clicked)
        self._base_point_size = QFontInfo(self.tree.font()).pointSizeF()

        toggle = self._button("panel", "Toggle sidebar (⌘B)", self.toggleRequested.emit)
        self.toggle_button = toggle
        search = self._button("search", "Find in current file (⌘F)", self.searchRequested.emit)
        self.search_button = search
        head = QHBoxLayout()
        head.setContentsMargins(6, 0, 6, 0)
        head.setSpacing(2)
        head.addWidget(toggle)
        head.addStretch(1)
        head.addWidget(search)

        self.tools = QWidget()
        self.tools.setObjectName("explorerTools")
        tools_layout = QHBoxLayout(self.tools)
        tools_layout.setContentsMargins(12, 1, 5, 0)
        tools_layout.setSpacing(1)
        self.section_label = QLabel("Files")
        self.section_label.setObjectName("sectionLabel")
        tools_layout.addWidget(self.section_label)
        tools_layout.addStretch(1)
        self.new_file_button = self._toolbar_button(
            "file_new", "New file", lambda: self._new_selected(folder=False)
        )
        self.new_folder_button = self._toolbar_button(
            "folder_new", "New folder", lambda: self._new_selected(folder=True)
        )
        self.search_files_button = self._toolbar_button(
            "search", "Search files", self.fileSearchRequested.emit
        )
        self.search_files_button.setCheckable(True)
        self.collapse_button = self._toolbar_button(
            "collapse", "Collapse all folders", self.tree.collapseAll
        )
        for button in (
            self.new_file_button,
            self.new_folder_button,
            self.search_files_button,
            self.collapse_button,
        ):
            tools_layout.addWidget(button)

        self.results_panel = QWidget()
        self.results_panel.setObjectName("fileSearchPanel")
        results_layout = QVBoxLayout(self.results_panel)
        results_layout.setContentsMargins(10, 2, 6, 6)
        results_layout.setSpacing(4)
        self.results_status = QLabel("")
        self.results_status.setObjectName("sectionSub")
        self.results_status.hide()
        self.results_list = QListWidget()
        self.results_list.setObjectName("fileSearchResults")
        self.results_list.setIconSize(QSize(16, 16))
        self.results_list.setUniformItemSizes(True)
        self.results_list.itemClicked.connect(self._open_result_item)
        self.results_list.itemActivated.connect(self._open_result_item)
        self.results_empty = QLabel("")
        self.results_empty.setObjectName("fileSearchEmpty")
        self.results_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.results_empty.setWordWrap(True)
        results_layout.addWidget(self.results_status)
        results_layout.addWidget(self.results_list, 1)
        results_layout.addWidget(self.results_empty)
        self.results_panel.hide()

        self.git_button = QPushButton("Git")
        self.git_button.setObjectName("gitBar")
        self.git_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.git_button.setToolTip("Git actions")
        tint(self.git_button, "branch", TREE_ICON)
        self.git_button.setIconSize(QSize(TREE_ICON, TREE_ICON))
        self.git_button.clicked.connect(self._show_git_menu)
        self.git_button.hide()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 8)
        lay.setSpacing(0)
        self.header = QWidget()
        self.header.setObjectName("paneHeader")
        self.header.setFixedHeight(28)
        self.header.setLayout(head)
        self._header_layout = head
        lay.addWidget(self.header)
        lay.addWidget(self.tools)
        lay.addWidget(self.git_button)
        lay.addWidget(self.results_panel, 1)
        lay.addWidget(self.tree, 1)

    def set_git_status(self, status) -> None:
        self._git_is_repo = status.is_repo
        self._git_known = True
        self._git_branch = status.branch
        if not status.is_repo:
            self.proxy.set_git_files({})
            self.git_button.setText("Set up Git")
            self.git_button.setToolTip(
                "Initialize a Git repository for this project"
            )
            self.git_button.setVisible(not self._file_search and not self._collapsed)
            return
        tones = {
            file.path: file.tone
            for file in status.files
            if file.kind != "ignored"
        }
        self.proxy.set_git_files(tones)
        self.git_button.setText(status.summary)
        self.git_button.setToolTip(
            f"Git actions · {status.summary}\n{status.upstream or 'No upstream'}"
        )
        self.git_button.setVisible(not self._file_search and not self._collapsed)

    def set_git_branches(self, names) -> None:
        self._branches = [str(name) for name in names]

    def _show_git_menu(self) -> None:
        menu = self._git_menu()
        self.gitBranchesRequested.emit()
        menu.exec(self.git_button.mapToGlobal(QPoint(0, self.git_button.height())))

    def _git_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction("Show Git Changes", self.gitRequested.emit)
        if not self._git_is_repo:
            menu.addSeparator()
            menu.addAction("Initialize Repository", self.gitInitRequested.emit)
            return menu
        menu.addSeparator()
        menu.addAction("Commit…", self.gitCommitRequested.emit)
        menu.addAction("Commit and Sync…", self.gitSyncRequested.emit)
        menu.addAction("New Branch…", self.gitNewBranchRequested.emit)
        branches = menu.addMenu("Switch Branch")
        names = list(dict.fromkeys([*self._branches, self._git_branch]))
        names = [name for name in names if name]
        current = self._git_branch
        if not names:
            empty = branches.addAction("No branches loaded")
            empty.setEnabled(False)
        for name in names:
            action = branches.addAction(
                name,
                lambda *_, value=name: self.gitSwitchBranchRequested.emit(value),
            )
            action.setCheckable(True)
            action.setChecked(name == current)
            if name == current:
                action.setEnabled(False)
        menu.addSeparator()
        menu.addAction("Pull (fast-forward only)", self.gitPullRequested.emit)
        menu.addAction("Push", self.gitPushRequested.emit)
        return menu

    def set_drawer_collapsed(self, collapsed: bool) -> None:
        self._collapsed = collapsed
        self.tree.setVisible(not collapsed and not self._file_search)
        self.results_panel.setVisible(not collapsed and self._file_search)
        self.tools.setVisible(not collapsed)
        self.git_button.setVisible(
            not collapsed and not self._file_search and self._git_known
        )
        self.header.setToolTip("File Explorer" if collapsed else "")

    def set_show_hidden(self, visible: bool) -> None:
        if visible == self._show_hidden:
            return
        flags = QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot
        if visible:
            flags |= QDir.Filter.Hidden
        self.model.setFilter(flags)
        self._show_hidden = visible
        self._all_files = None
        if self._file_search:
            self._all_files = self._scan_files()
            if self._last_search is not None:
                self.update_file_search(*self._last_search)

    # -- file search
    @property
    def file_search_active(self) -> bool:
        return self._file_search

    def begin_file_search(self) -> None:
        if self._file_search:
            return
        self._file_search = True
        self._all_files = self._scan_files()
        self.search_files_button.setChecked(True)
        self.section_label.setText("Results")
        for button in (self.new_file_button, self.new_folder_button, self.collapse_button):
            button.hide()
        self.git_button.hide()
        self.results_status.hide()
        self.results_list.clear()
        self.results_list.hide()
        self.results_empty.setText("Type to find files in this project.")
        self.results_empty.show()
        self._fade_widget(self.tree, 0.0, 120, self._reveal_results)

    def end_file_search(self) -> None:
        if not self._file_search:
            return
        self._file_search = False
        self._insert_timer.stop()
        self.search_files_button.setChecked(False)
        self.section_label.setText("Files")
        for button in (self.new_file_button, self.new_folder_button, self.collapse_button):
            button.show()
        self._fade_widget(self.results_panel, 0.0, 90, self._restore_tree)

    def update_file_search(
        self,
        text: str,
        case_sensitive: bool = False,
        whole_word: bool = False,
        regex: bool = False,
    ) -> None:
        if not self._file_search:
            return
        self._last_search = (text, case_sensitive, whole_word, regex)
        self._insert_timer.stop()
        self._result_queue.clear()
        if not text.strip():
            self._show_search_message("Type to find files in this project.")
            return
        try:
            pattern = self._file_pattern(text, case_sensitive, whole_word, regex)
        except re.error:
            self._show_search_message("Invalid regular expression.")
            return
        matches = []
        for full in self._all_files or ():
            relative = Path(full).relative_to(self.root).as_posix()
            if pattern.search(relative):
                matches.append(relative)
        needle = text.casefold()
        matches.sort(
            key=lambda rel: (
                0 if needle in Path(rel).name.casefold() else 1,
                rel.casefold(),
            )
        )
        total = len(matches)
        self.results_status.setText(
            f"{total} file(s)"
            if total <= SEARCH_RESULT_LIMIT
            else f"{SEARCH_RESULT_LIMIT} of {total} files"
        )
        self.results_status.show()
        self.results_empty.hide()
        self.results_list.show()
        self.results_list.clear()
        self._result_queue = matches[:SEARCH_RESULT_LIMIT]
        self._insert_chunk()
        if self._result_queue:
            self._insert_timer.start()
        elif self.results_list.count() == 0 and total == 0:
            self._show_search_message("No files match.")
        if self.results_panel.isVisible():
            self._fade_widget(self.results_panel, 1.0, 120, initial=0.55)

    def open_selected_result(self) -> None:
        item = self.results_list.currentItem() or self.results_list.item(0)
        if item is not None:
            self._open_result_item(item)

    def step_file_results(self, step: int) -> None:
        count = self.results_list.count()
        if count == 0:
            return
        current = self.results_list.currentRow()
        row = min(count - 1, max(0, current + step)) if current >= 0 else 0
        self.results_list.setCurrentRow(row)
        self.results_list.scrollToItem(self.results_list.item(row))

    def _file_pattern(
        self, text: str, case_sensitive: bool, whole_word: bool, regex: bool
    ) -> re.Pattern:
        pattern = text if regex else re.escape(text)
        if whole_word:
            pattern = rf"(?<![0-9A-Za-z_]){pattern}(?![0-9A-Za-z_])"
        return re.compile(pattern, 0 if case_sensitive else re.IGNORECASE)

    def _scan_files(self) -> list[str]:
        files: list[str] = []
        for directory, folders, names in os.walk(self.root):
            folders[:] = sorted(
                name
                for name in folders
                if name != ".git" and (self._show_hidden or not name.startswith("."))
            )
            for name in sorted(names):
                if not self._show_hidden and name.startswith("."):
                    continue
                files.append(os.path.join(directory, name))
        return files

    def _insert_chunk(self) -> None:
        if not self._result_queue:
            self._insert_timer.stop()
            if self.results_list.count() and self.results_list.currentRow() < 0:
                self.results_list.setCurrentRow(0)
            return
        batch, self._result_queue = (
            self._result_queue[:6],
            self._result_queue[6:],
        )
        for relative in batch:
            item = QListWidgetItem(file_icon(relative.rsplit("/", 1)[-1], size=16), relative)
            item.setData(Qt.ItemDataRole.UserRole, str(self.root / relative))
            item.setToolTip(relative)
            self.results_list.addItem(item)

    def _open_result_item(self, item: QListWidgetItem) -> None:
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            self.fileActivated.emit(str(path))

    def _show_search_message(self, message: str) -> None:
        self._result_queue.clear()
        self._insert_timer.stop()
        self.results_list.clear()
        self.results_list.hide()
        self.results_status.hide()
        self.results_empty.setText(message)
        self.results_empty.show()

    def _reveal_results(self) -> None:
        if not self._file_search:
            return
        self.tree.hide()
        self.results_panel.show()
        self._fade_widget(self.results_panel, 1.0, 150, initial=0.0)

    def _restore_tree(self) -> None:
        if self._file_search or self._collapsed:
            return
        self.results_panel.hide()
        self.results_list.clear()
        self.tree.show()
        if self._git_known:
            self.git_button.show()
        self._fade_widget(self.tree, 1.0, 150, initial=0.0)

    def _fade_widget(
        self,
        widget: QWidget,
        end: float,
        duration: int,
        finished=None,
        initial: float | None = None,
    ) -> None:
        previous = self._fades.pop(widget, None)
        if previous is not None:
            previous.stop()
        effect = widget.graphicsEffect()
        if not isinstance(effect, QGraphicsOpacityEffect):
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
        if initial is not None:
            effect.setOpacity(initial)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(duration)
        animation.setStartValue(effect.opacity())
        animation.setEndValue(end)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        if finished is not None:
            animation.finished.connect(finished)
        self._fades[widget] = animation
        animation.start()

    def refresh_theme(self) -> None:
        pal = self.tree.palette()
        pal.setColor(pal.ColorRole.HighlightedText, QColor(T["text"]))
        self.tree.setPalette(pal)
        self.proxy.layoutChanged.emit()
        self.tree.viewport().update()

    def set_font_choice(self, selected: fonts.FontChoice) -> None:
        size = self.tree.font().pointSizeF() or self._base_point_size
        self.tree.setFont(fonts.font(selected, size))
        self.tree.viewport().update()

    def apply_zoom(self) -> None:
        font = QFont(self.tree.font())
        if self._base_point_size > 0:
            font.setPointSizeF(self._base_point_size * zoom.factor())
            self.tree.setFont(font)
            self.tree.viewport().update()

    @staticmethod
    def _button(name: str, tip: str, slot) -> QToolButton:
        button = QToolButton()
        button.setObjectName("icon")
        button.setFixedSize(30, 30)
        tint(button, name)
        button.setIconSize(QSize(16, 16))
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.clicked.connect(lambda *_: slot())
        return button

    @staticmethod
    def _toolbar_button(name: str, tip: str, slot) -> QToolButton:
        button = QToolButton()
        button.setObjectName("explorerAction")
        button.setFixedSize(22, 22)
        button.setIconSize(QSize(16, 16))
        tint(button, name, 16)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda *_: slot())
        return button

    def _blank_double_clicked(self) -> None:
        self.newUntitledRequested.emit()

    # -- helpers
    def _path(self, idx: QModelIndex) -> Path:
        return Path(self.model.filePath(self.proxy.mapToSource(idx)))

    def _activated(self, idx: QModelIndex) -> None:
        p = self._path(idx)
        if p.is_file():
            self.fileActivated.emit(str(p))

    def _target_dir(self, path: Path | None) -> Path:
        if path is None:
            return self.root
        return path if path.is_dir() else path.parent

    def _error(self, e: Exception) -> None:
        QMessageBox.warning(self, "Rama Open Terminal", str(e))

    # -- context menu
    def _context_menu(self, pos) -> None:
        idx = self.tree.indexAt(pos)
        path = self._path(idx) if idx.isValid() else None
        m = QMenu(self)
        m.addAction("New File", lambda: self._new(path, folder=False))
        m.addAction("New Folder", lambda: self._new(path, folder=True))
        if path:
            m.addSeparator()
            m.addAction("Rename", lambda: self._rename(path))
            m.addAction(
                "Reveal in Finder",
                lambda: subprocess.run(["open", "-R", str(path)], check=False),
            )
            m.addAction("Copy Path", lambda: QApplication.clipboard().setText(str(path)))
            m.addSeparator()
            m.addAction("Move to Trash", lambda: self._trash(path))
        m.exec(self.tree.viewport().mapToGlobal(pos))

    def _new_selected(self, folder: bool) -> None:
        index = self.tree.currentIndex()
        self._new(self._path(index) if index.isValid() else None, folder)

    def _new(self, ctx: Path | None, folder: bool) -> None:
        name, ok = QInputDialog.getText(self, "New Folder" if folder else "New File", "Name:")
        if not ok or not name.strip():
            return
        try:
            parent = self._target_dir(ctx)
            target = child_path(self.root, parent, name)
            if folder:
                target.mkdir(parents=True, exist_ok=False)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch(exist_ok=False)
                self.fileActivated.emit(str(target))
        except (OSError, ValueError) as e:
            self._error(e)

    def _rename(self, path: Path) -> None:
        name, ok = QInputDialog.getText(self, "Rename", "Name:", text=path.name)
        if not ok or not name.strip() or name.strip() == path.name:
            return
        try:
            ensure_within(self.root, path)
            target = child_path(self.root, path.parent, name)
            if target.exists():
                raise FileExistsError(f"A file or folder named '{target.name}' already exists.")
            os.rename(path, target)
            self.pathRenamed.emit(str(path), str(target))
        except (OSError, ValueError) as e:
            self._error(e)

    def _trash(self, path: Path) -> None:
        try:
            ensure_within(self.root, path)
            if self.beforeTrash is not None and not self.beforeTrash(path):
                return
            send2trash(str(path))
            self.pathTrashed.emit(str(path))
        except Exception as e:  # noqa: BLE001 - send2trash raises platform-specific errors
            self._error(e)
