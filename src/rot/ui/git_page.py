"""Git changes page: status, staging, commit, branches, sync, and diffs."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from rot.core.git_cli import GitAdapter, GitFile, GitStatus
from rot.theme.tokens import T

TONE_COLORS = {
    "dark": {
        "added": "#7fce9a",
        "modified": "#d9c07a",
        "deleted": "#e08c8c",
        "conflict": "#d39ad3",
        "muted": "#7a7a7a",
    },
    "light": {
        "added": "#2e7d4f",
        "modified": "#8a6d1f",
        "deleted": "#aa3f3f",
        "conflict": "#7a4a9e",
        "muted": "#8a8a8a",
    },
}
REFRESH_MS = 8000


def tone_color(tone: str) -> QColor:
    light = QColor(T["window"]).lightness() > 128
    palette = TONE_COLORS["light" if light else "dark"]
    return QColor(palette.get(tone, palette["muted"]))


class DiffDialog(QDialog):
    def __init__(self, title: str, text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Diff — {title}")
        self.resize(920, 620)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        font = QFont("Menlo")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(11)
        view.setFont(font)
        view.setPlainText(text or "No differences.")
        close = QPushButton("Close")
        close.setObjectName("pill")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.addWidget(view, 1)
        layout.addLayout(row)


class GitPage(QWidget):
    statusChanged = Signal(object)
    branchesChanged = Signal(object)

    def __init__(self, root: Path, parent=None):
        super().__init__(parent)
        self.root = Path(root).resolve()
        self._status = GitStatus()
        self._files: dict[str, GitFile] = {}
        self._pending_diff: str = ""
        self._busy = False
        self._refresh_seconds = REFRESH_MS // 1000

        self.adapter = GitAdapter(self.root, self)
        self.adapter.statusChanged.connect(self._on_status)
        self.adapter.actionStarted.connect(self._on_action_started)
        self.adapter.actionFinished.connect(self._on_action_finished)
        self.adapter.diffReady.connect(self._on_diff)
        self.adapter.branchesReady.connect(self._on_branches)

        self.timer = QTimer(self)
        self.timer.setInterval(REFRESH_MS)
        self.timer.timeout.connect(self._auto_refresh)

        self.branch_label = QLabel("Git")
        self.branch_label.setObjectName("settingsHeading")
        self.sync_label = QLabel("")
        self.sync_label.setObjectName("fieldLabel")
        self.refresh_button = self._pill("Refresh", "Reload Git status", self.refresh)
        self.pull_button = self._pill("Pull", "Pull with --ff-only", self.adapter.pull)
        self.push_button = self._pill("Push", "Push the current branch", self.adapter.push)

        self.branch_combo = QComboBox()
        self.branch_combo.setMinimumWidth(180)
        self.switch_button = self._pill(
            "Switch", "Switch to the selected branch", self._switch
        )
        self.new_branch_button = self._pill(
            "New Branch…", "Create and switch to a branch", self.prompt_new_branch
        )

        self.message = QLineEdit()
        self.message.setPlaceholderText("Commit message")
        self.message.returnPressed.connect(self._commit)
        self.stage_all = QCheckBox("Stage all changes")
        self.commit_button = self._pill("Commit", "Commit staged changes", self._commit)
        self.sync_button = self._pill(
            "Commit & Sync",
            "Commit, pull from the remote, then push",
            self._commit_sync,
        )

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["", "Path", "State"])
        self.tree.setColumnWidth(0, 26)
        self.tree.setColumnWidth(1, 320)
        self.tree.header().setStretchLastSection(True)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.setRootIsDecorated(False)
        self.tree.itemActivated.connect(lambda *_: self._diff())

        self.stage_button = self._pill("Stage", "Stage selected files", self._stage)
        self.unstage_button = self._pill("Unstage", "Unstage selected files", self._unstage)
        self.discard_button = self._pill("Discard…", "Discard unstaged changes", self._discard)
        self.diff_button = self._pill("View Diff", "Show the selected file's diff", self._diff)

        self.status_label = QLabel("")
        self.status_label.setObjectName("fieldLabel")

        first = QHBoxLayout()
        first.setSpacing(6)
        first.addWidget(self.branch_label)
        first.addWidget(self.sync_label, 1)
        first.addWidget(self.refresh_button)
        first.addWidget(self.pull_button)
        first.addWidget(self.push_button)
        second = QHBoxLayout()
        second.setSpacing(6)
        second.addWidget(self.branch_combo, 1)
        second.addWidget(self.switch_button)
        second.addWidget(self.new_branch_button)
        third = QHBoxLayout()
        third.setSpacing(6)
        third.addWidget(self.message, 1)
        third.addWidget(self.stage_all)
        third.addWidget(self.commit_button)
        third.addWidget(self.sync_button)
        actions = QHBoxLayout()
        actions.setSpacing(6)
        actions.addWidget(self.stage_button)
        actions.addWidget(self.unstage_button)
        actions.addWidget(self.discard_button)
        actions.addStretch(1)
        actions.addWidget(self.diff_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)
        layout.addLayout(first)
        layout.addLayout(second)
        layout.addLayout(third)
        layout.addLayout(actions)
        layout.addWidget(self.status_label)
        layout.addWidget(self.tree, 1)
        self._set_repo_enabled(False)

    @staticmethod
    def _pill(text: str, tip: str, slot) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("pill")
        button.setToolTip(tip)
        button.clicked.connect(lambda *_: slot())
        return button

    def refresh(self) -> None:
        self.adapter.refresh()
        self.adapter.branches()

    def configure(self, executable: str = "", refresh_seconds: int = REFRESH_MS // 1000) -> None:
        self.adapter.set_executable(executable)
        self._refresh_seconds = refresh_seconds
        if refresh_seconds > 0:
            self.timer.setInterval(refresh_seconds * 1000)
            if self.isVisible():
                self.timer.start()
        else:
            self.timer.stop()
        if self.isVisible():
            self.refresh()

    def shutdown(self) -> None:
        self.timer.stop()
        self.adapter.shutdown()

    def focus_commit(self) -> None:
        self.message.setFocus()
        self.message.selectAll()

    def init_repository(self) -> None:
        self.adapter.init()

    def prompt_new_branch(self) -> None:
        name, ok = QInputDialog.getText(self, "New Branch", "Branch name:")
        if ok and name.strip():
            self.adapter.create_branch(name)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh()
        if self._refresh_seconds > 0:
            self.timer.start()
        else:
            self.timer.stop()

    def hideEvent(self, event) -> None:
        self.timer.stop()
        super().hideEvent(event)

    def _auto_refresh(self) -> None:
        if not self._busy:
            self.adapter.refresh()

    def _set_repo_enabled(self, enabled: bool) -> None:
        for widget in (
            self.branch_combo,
            self.switch_button,
            self.new_branch_button,
            self.message,
            self.stage_all,
            self.commit_button,
            self.sync_button,
            self.stage_button,
            self.unstage_button,
            self.discard_button,
            self.diff_button,
            self.pull_button,
            self.push_button,
        ):
            widget.setEnabled(enabled and not self._busy)

    def _on_status(self, status: GitStatus) -> None:
        self._status = status
        self.statusChanged.emit(status)
        self._files = {file.path: file for file in status.files}
        self._set_repo_enabled(status.is_repo)
        self.tree.clear()
        if not status.is_repo:
            self.branch_label.setText("Not a Git repository")
            self.sync_label.setText("")
            self.branch_combo.clear()
            self.status_label.setText(
                "Git actions are unavailable for this project."
            )
            return
        self.branch_label.setText(status.branch or "detached HEAD")
        sync = []
        if status.upstream:
            sync.append(status.upstream)
        if status.ahead:
            sync.append(f"{status.ahead} ahead")
        if status.behind:
            sync.append(f"{status.behind} behind")
        if not sync:
            sync.append("no upstream")
        sync.append(f"{status.changed} changed")
        self.sync_label.setText("  ·  ".join(sync))
        for file in status.files:
            item = QTreeWidgetItem([file.status, file.path, file.label])
            item.setData(0, Qt.ItemDataRole.UserRole, file.path)
            item.setForeground(0, tone_color(file.tone))
            item.setForeground(1, tone_color(file.tone))
            item.setToolTip(1, file.path)
            item.setToolTip(2, file.label)
            self.tree.addTopLevelItem(item)
        if not status.files:
            self.status_label.setText("Working tree clean.")
        elif status.changed:
            self.status_label.setText(
                f"{status.changed} changed · {status.staged_count} staged"
            )
        self._sync_branch_combo(status.branch)

    def _sync_branch_combo(self, current: str) -> None:
        names = [self.branch_combo.itemText(index) for index in range(self.branch_combo.count())]
        if not names:
            self.adapter.branches()
            return
        if current and current not in names:
            self.branch_combo.addItem(current)
        index = self.branch_combo.findText(current)
        if index >= 0:
            self.branch_combo.setCurrentIndex(index)

    def _on_branches(self, names) -> None:
        self.branchesChanged.emit(tuple(names))
        current = self._status.branch or self.branch_combo.currentText()
        self.branch_combo.blockSignals(True)
        self.branch_combo.clear()
        self.branch_combo.addItems(list(names))
        if current and self.branch_combo.findText(current) < 0:
            self.branch_combo.insertItem(0, current)
        index = self.branch_combo.findText(current)
        if index >= 0:
            self.branch_combo.setCurrentIndex(index)
        self.branch_combo.blockSignals(False)

    def _on_action_started(self, label: str) -> None:
        if label in ("Diff", "Branches"):
            return
        self._busy = True
        self._set_repo_enabled(self._status.is_repo)
        self.status_label.setText(f"{label}…")

    def _on_action_finished(self, label: str, ok: bool, output: str) -> None:
        self._busy = False
        self._set_repo_enabled(self._status.is_repo)
        if label in ("Diff", "Branches"):
            return
        detail = output.strip().splitlines()[-1] if output.strip() else ""
        if ok:
            self.status_label.setText(f"{label} completed." + (f" {detail}" if detail else ""))
            if label in ("Commit", "Commit and Sync"):
                self.message.clear()
                self.stage_all.setChecked(False)
            if label in ("New Branch", "Switch Branch"):
                self.adapter.branches()
        else:
            self.status_label.setText(f"{label} failed.")
            if label != "Status":
                QMessageBox.warning(
                    self, f"Git {label}", output.strip() or "The Git command failed."
                )

    def _selected(self) -> tuple[GitFile, ...]:
        result = []
        for item in self.tree.selectedItems():
            path = item.data(0, Qt.ItemDataRole.UserRole)
            file = self._files.get(str(path))
            if file is not None:
                result.append(file)
        return tuple(result)

    def _stage(self) -> None:
        files = self._selected()
        if not files:
            self.status_label.setText("Select files to stage.")
            return
        self.adapter.stage(tuple(file.path for file in files))

    def _unstage(self) -> None:
        files = tuple(file for file in self._selected() if file.staged)
        if not files:
            self.status_label.setText("Select staged files to unstage.")
            return
        self.adapter.unstage(tuple(file.path for file in files))

    def _commit(self) -> None:
        message = self._commit_message()
        if message:
            self.adapter.commit(message, self.stage_all.isChecked())

    def _commit_sync(self) -> None:
        message = self._commit_message()
        if message:
            self.adapter.commit_and_sync(message, self.stage_all.isChecked())

    def _commit_message(self) -> str:
        message = self.message.text().strip()
        if not message:
            self.status_label.setText("Enter a commit message.")
            self.message.setFocus()
        return message

    def _discard(self) -> None:
        files = tuple(file for file in self._selected() if file.discardable)
        if not files:
            self.status_label.setText(
                "Select modified tracked files to discard. Untracked files are left untouched."
            )
            return
        listing = "\n".join(file.path for file in files[:15])
        if len(files) > 15:
            listing += f"\n… and {len(files) - 15} more"
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Discard Changes")
        box.setText(f"Discard unstaged changes in {len(files)} file(s)?")
        box.setInformativeText(
            f"{listing}\n\nThis cannot be undone. Staged changes are kept."
        )
        box.setStandardButtons(
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel
        )
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if box.exec() == QMessageBox.StandardButton.Discard:
            self.adapter.discard(tuple(file.path for file in files))

    def _diff(self) -> None:
        files = self._selected()
        if not files:
            self.status_label.setText("Select a file to view its diff.")
            return
        file = files[0]
        self._pending_diff = file.path
        self.adapter.diff(file.path, staged=file.staged and not file.unstaged)

    def _on_diff(self, path: str, text: str, _scope: str) -> None:
        if path != self._pending_diff:
            return
        DiffDialog(path, text, self).exec()

    def _switch(self) -> None:
        branch = self.branch_combo.currentText().strip()
        if not branch or branch == self._status.branch:
            self.status_label.setText("Choose a different branch.")
            return
        self.switch_branch(branch)

    def switch_branch(self, branch: str) -> None:
        branch = branch.strip()
        if not self._status.is_repo:
            self.status_label.setText("Not a Git repository.")
            return
        if not branch or branch == self._status.branch:
            return
        if self._status.changed:
            box = QMessageBox(self)
            box.setWindowTitle("Switch Branch")
            box.setText("The working tree has changes. Switch branches anyway?")
            switch = box.addButton("Switch Branch", QMessageBox.ButtonRole.AcceptRole)
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(QMessageBox.StandardButton.Cancel)
            box.exec()
            if box.clickedButton() is not switch:
                return
        self.adapter.checkout(branch)
