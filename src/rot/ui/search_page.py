"""Project-wide search, result navigation, and replace previews."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from rot.core.rg import (
    ProjectSearch,
    ReplacePreview,
    SearchMatch,
    SearchOptions,
    SearchSummary,
    apply_replace_preview,
    build_replace_preview,
)

MAX_VISIBLE_RESULTS = 5000


class _ReplaceWorker(QObject):
    ready = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        root: Path,
        query: str,
        replacement: str,
        options: SearchOptions,
    ):
        super().__init__()
        self.root = root
        self.query = query
        self.replacement = replacement
        self.options = options

    def run(self) -> None:
        try:
            preview = build_replace_preview(
                self.root, self.query, self.replacement, self.options
            )
        except Exception as error:  # noqa: BLE001
            self.failed.emit(str(error))
            return
        self.ready.emit(preview)


class ReplacePreviewDialog(QDialog):
    def __init__(self, preview: ReplacePreview, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Project Replace Preview")
        self.resize(760, 500)
        summary = QLabel(
            f"{preview.total_replacements} replacement(s) in "
            f"{len(preview.changes)} file(s)."
        )
        summary.setObjectName("fieldLabel")
        listing = QListWidget()
        for change in preview.changes:
            suffix = (
                f"  (lines {', '.join(str(line) for line in change.samples)})"
                if change.samples
                else ""
            )
            listing.addItem(
                QListWidgetItem(
                    f"{change.path}  —  {change.replacements} replacement(s){suffix}"
                )
            )
        skipped = (
            QLabel(f"{len(preview.skipped)} file(s) will be skipped.")
            if preview.skipped
            else QWidget()
        )
        cancel = QPushButton("Cancel")
        cancel.setObjectName("pill")
        apply_button = QPushButton("Replace All")
        apply_button.setObjectName("pill")
        cancel.clicked.connect(self.reject)
        apply_button.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(apply_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.addWidget(summary)
        layout.addWidget(listing, 1)
        if preview.skipped:
            layout.addWidget(skipped)
        layout.addLayout(buttons)


class SearchPage(QWidget):
    resultActivated = Signal(str, int, int)
    previewReady = Signal(object)
    replaceApplied = Signal(object)

    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = Path(root)
        self._groups: dict[str, QTreeWidgetItem] = {}
        self._shown = 0
        self._running = False
        self._pending: tuple[str, str, SearchOptions] | None = None
        self._replace_thread: QThread | None = None
        self._replace_worker: _ReplaceWorker | None = None

        self.search = ProjectSearch(self)
        self.search.matchFound.connect(self._on_match)
        self.search.finished.connect(self._on_finished)
        self.search.failed.connect(self._on_failed)

        self.query = QLineEdit()
        self.query.setPlaceholderText("Search project…")
        self.query.setClearButtonEnabled(True)
        self.query.returnPressed.connect(self.start_search)
        self.replace_input = QLineEdit()
        self.replace_input.setPlaceholderText("Replace with… ($1 expands in regex mode)")
        self.replace_input.setClearButtonEnabled(True)
        self.include_input = QLineEdit()
        self.include_input.setPlaceholderText("Include globs, e.g. *.py tests/**")
        self.exclude_input = QLineEdit()
        self.exclude_input.setPlaceholderText("Exclude globs, e.g. *.min.js")
        self.case_toggle = self._option("Aa", "Match case")
        self.word_toggle = self._option("W", "Whole word")
        self.regex_toggle = self._option(".*", "Regular expression")
        for option in (self.case_toggle, self.word_toggle, self.regex_toggle):
            option.toggled.connect(self._on_option_changed)
        self.search_button = QPushButton("Search")
        self.search_button.setObjectName("pill")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("pill")
        self.cancel_button.setEnabled(False)
        self.replace_button = QPushButton("Replace All…")
        self.replace_button.setObjectName("pill")
        self.search_button.clicked.connect(self.start_search)
        self.cancel_button.clicked.connect(self.cancel_search)
        self.replace_button.clicked.connect(self.replace_all)
        self.status = QLabel("")

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Location", "Line", "Match"])
        self.tree.setColumnWidth(0, 320)
        self.tree.setColumnWidth(1, 64)
        self.tree.header().setStretchLastSection(True)
        self.tree.itemActivated.connect(self._activate)

        first_row = QHBoxLayout()
        first_row.setSpacing(6)
        first_row.addWidget(self.query, 1)
        first_row.addWidget(self.search_button)
        first_row.addWidget(self.cancel_button)
        second_row = QHBoxLayout()
        second_row.setSpacing(6)
        second_row.addWidget(self.replace_input, 1)
        second_row.addWidget(self.replace_button)
        third_row = QHBoxLayout()
        third_row.setSpacing(6)
        third_row.addWidget(self.include_input, 1)
        third_row.addWidget(self.exclude_input, 1)
        third_row.addWidget(self.case_toggle)
        third_row.addWidget(self.word_toggle)
        third_row.addWidget(self.regex_toggle)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)
        layout.addLayout(first_row)
        layout.addLayout(second_row)
        layout.addLayout(third_row)
        layout.addWidget(self.status)
        layout.addWidget(self.tree, 1)

    @staticmethod
    def _option(label: str, accessible: str) -> QPushButton:
        button = QPushButton(label)
        button.setObjectName("pill")
        button.setCheckable(True)
        button.setToolTip(accessible)
        button.setAccessibleName(accessible)
        button.setFixedWidth(38)
        return button

    @property
    def running(self) -> bool:
        return self._running

    def focus_query(self) -> None:
        self.query.setFocus()
        self.query.selectAll()

    def focus_replace(self) -> None:
        self.replace_input.setFocus()
        self.replace_input.selectAll()

    def options(self) -> SearchOptions:
        return SearchOptions(
            case_sensitive=self.case_toggle.isChecked(),
            whole_word=self.word_toggle.isChecked(),
            regex=self.regex_toggle.isChecked(),
            includes=self._globs(self.include_input.text()),
            excludes=self._globs(self.exclude_input.text()),
        )

    def apply_default_globs(self, includes: str, excludes: str) -> None:
        if includes:
            self.include_input.setText(includes)
        if excludes:
            self.exclude_input.setText(excludes)

    @staticmethod
    def _globs(text: str) -> tuple[str, ...]:
        return tuple(part for part in text.replace(",", " ").split() if part)

    def start_search(self) -> None:
        query = self.query.text()
        if not query.strip():
            self.status.setText("Enter a search term.")
            return
        self.tree.clear()
        self._groups.clear()
        self._shown = 0
        self._running = True
        self.cancel_button.setEnabled(True)
        self.search_button.setEnabled(False)
        self.status.setText("Searching…")
        self.search.start(self.root, query, self.options())

    def cancel_search(self) -> None:
        if self._running:
            self.status.setText("Cancelling…")
            self.search.cancel()

    def _on_option_changed(self, _checked: bool) -> None:
        if self.query.text().strip():
            self.start_search()

    def _on_match(self, match: SearchMatch) -> None:
        if self._shown >= MAX_VISIBLE_RESULTS:
            self.search.cancel()
            return
        path = match.path if match.path.is_absolute() else self.root / match.path
        absolute = str(path.resolve(strict=False))
        group = self._groups.get(absolute)
        if group is None:
            try:
                label = str(path.resolve(strict=False).relative_to(self.root.resolve()))
            except ValueError:
                label = absolute
            group = QTreeWidgetItem([label, "", ""])
            self.tree.addTopLevelItem(group)
            self._groups[absolute] = group
        child = QTreeWidgetItem(["", str(match.line), match.text.strip()])
        child.setData(
            0, Qt.ItemDataRole.UserRole, (absolute, match.line, match.column)
        )
        group.addChild(child)
        self._shown += 1

    def _on_finished(self, summary: SearchSummary) -> None:
        self._running = False
        self.cancel_button.setEnabled(False)
        self.search_button.setEnabled(True)
        self.tree.expandAll()
        if summary.cancelled:
            self.status.setText(
                f"Cancelled — {summary.matches} match(es) in {summary.files} file(s)."
            )
        elif summary.matches:
            self.status.setText(
                f"{summary.matches} match(es) in {summary.files} file(s)."
            )
        else:
            self.status.setText("No matches.")

    def _on_failed(self, message: str) -> None:
        self._running = False
        self.cancel_button.setEnabled(False)
        self.search_button.setEnabled(True)
        self.status.setText(message)

    def _activate(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        payload = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(payload, tuple) and len(payload) == 3:
            path, line, column = payload
            self.resultActivated.emit(str(path), int(line), int(column))

    def replace_all(self) -> None:
        query = self.query.text()
        if not query.strip():
            self.status.setText("Enter a search term.")
            return
        if self._replace_thread is not None:
            return
        self._pending = (query, self.replace_input.text(), self.options())
        self.replace_button.setEnabled(False)
        self.status.setText("Building replacement preview…")
        thread = QThread(self)
        worker = _ReplaceWorker(self.root, *self._pending)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.ready.connect(self._preview_ready)
        worker.failed.connect(self._preview_failed)
        worker.ready.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(self._replace_finished)
        thread.start()
        self._replace_thread = thread
        self._replace_worker = worker

    def _replace_finished(self) -> None:
        thread = self._replace_thread
        self._replace_thread = None
        worker = self._replace_worker
        self._replace_worker = None
        if worker is not None:
            worker.deleteLater()
        if thread is not None:
            thread.deleteLater()

    def _preview_ready(self, preview: ReplacePreview) -> None:
        self.replace_button.setEnabled(True)
        self.previewReady.emit(preview)
        if not preview.changes:
            self.status.setText("No matches to replace.")
            return
        self.status.setText(
            f"Preview: {preview.total_replacements} replacement(s) in "
            f"{len(preview.changes)} file(s)."
        )
        dialog = ReplacePreviewDialog(preview, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.apply_preview(preview)

    def _preview_failed(self, message: str) -> None:
        self.replace_button.setEnabled(True)
        self.status.setText(f"Could not build the replacement preview: {message}")

    def apply_preview(self, preview: ReplacePreview) -> tuple[str, ...]:
        self.replace_button.setEnabled(True)
        if self._pending is None:
            return ()
        failures = apply_replace_preview(self.root, preview, *self._pending)
        self.replaceApplied.emit(failures)
        if failures:
            self.status.setText(
                f"{len(failures)} file(s) could not be replaced: {failures[0]}"
            )
        else:
            self.status.setText(
                f"Replaced {preview.total_replacements} match(es) in "
                f"{len(preview.changes)} file(s)."
            )
            self.start_search()
        return failures

    def shutdown(self) -> None:
        self.search.shutdown()
        thread = self._replace_thread
        if thread is not None:
            thread.quit()
            thread.wait(3000)
