import json
import time
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QWidget

from rot.core.recovery import RecoveryDraft, RecoveryEntry, RecoveryStore
from rot.ui.main import MainWindow
from rot.ui.viewer import Viewer


class _FakeSession(QObject):
    finished = Signal()
    shell_name = "zsh"

    def __init__(self, _root):
        super().__init__()
        self.running = True

    def close(self):
        self.running = False


class _FakePanel(QWidget):
    toggleRequested = Signal()
    focusRequested = Signal()

    def __init__(self, session, _root):
        super().__init__()
        self.session = session

    def set_collapsed(self, _collapsed):
        pass

    def set_session_active(self, _active):
        pass

    def shutdown(self):
        pass


def test_recovery_store_replaces_window_snapshots_atomically(tmp_path: Path):
    store = RecoveryStore(tmp_path / "recovery")
    store.replace_window(
        "win-1",
        "/project",
        (
            RecoveryDraft("/project/a.py", "/project/a.py", "a = 1\n"),
            RecoveryDraft("untitled:1", None, "scratch\n"),
        ),
    )

    entries = store.entries()
    assert {entry.document_id for entry in entries} == {"/project/a.py", "untitled:1"}
    assert {entry.text for entry in entries} == {"a = 1\n", "scratch\n"}
    assert all(entry.window_id == "win-1" for entry in entries)
    assert all(entry.project == "/project" for entry in entries)

    store.replace_window("win-1", "/project", (RecoveryDraft("untitled:1", None, "draft\n"),))

    entries = store.entries()
    assert len(entries) == 1
    assert entries[0].text == "draft\n"
    assert len(list((tmp_path / "recovery").glob("*.txt"))) == 1


def test_recovery_store_keeps_other_windows(tmp_path: Path):
    store = RecoveryStore(tmp_path / "recovery")
    store.replace_window("win-1", "/one", (RecoveryDraft("a.py", "/one/a.py", "one"),))
    store.replace_window("win-2", "/two", (RecoveryDraft("b.py", "/two/b.py", "two"),))

    store.clear_window("win-1")

    entries = store.entries()
    assert [entry.window_id for entry in entries] == ["win-2"]

    store.clear()
    assert store.entries() == ()
    assert not (tmp_path / "recovery" / "manifest.json").exists()


def test_recovery_store_prunes_expired_entries(tmp_path: Path):
    store = RecoveryStore(tmp_path / "recovery")
    store.replace_window("win-1", "/project", (RecoveryDraft("a.py", "/project/a.py", "keep"),))
    store.replace_window("win-2", "/project", (RecoveryDraft("b.py", "/project/b.py", "drop"),))
    manifest = json.loads((tmp_path / "recovery" / "manifest.json").read_text())
    for entry in manifest["entries"]:
        if entry["window_id"] == "win-2":
            entry["timestamp"] = time.time() - 40 * 24 * 60 * 60
    (tmp_path / "recovery" / "manifest.json").write_text(json.dumps(manifest))

    store.prune()

    assert [entry.window_id for entry in store.entries()] == ["win-1"]


def test_recovery_store_ignores_missing_text_files(tmp_path: Path):
    store = RecoveryStore(tmp_path / "recovery")
    store.replace_window("win-1", "/project", (RecoveryDraft("a.py", "/project/a.py", "text"),))
    for text_file in (tmp_path / "recovery").glob("*.txt"):
        text_file.unlink()

    assert store.entries() == ()


def test_viewer_snapshots_only_dirty_buffers(qtbot, tmp_path: Path):
    path = tmp_path / "draft.py"
    path.write_text("saved = 1\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    viewer.open_file(path)

    assert viewer.recovery_drafts() == ()

    viewer.editor.moveCursor(QTextCursor.MoveOperation.End)
    viewer.editor.insertPlainText("unsaved = 2\n")
    drafts = viewer.recovery_drafts()

    assert len(drafts) == 1
    assert drafts[0].document_id == str(path.resolve())
    assert drafts[0].path == str(path.resolve())
    assert drafts[0].text == "saved = 1\nunsaved = 2\n"
    assert drafts[0].encoding == "UTF-8"


def test_viewer_recovers_file_and_untitled_buffers(qtbot, tmp_path: Path):
    path = tmp_path / "recovered.py"
    path.write_text("disk = 1\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    entries = (
        RecoveryEntry(
            window_id="win-1",
            project=str(tmp_path),
            document_id=str(path.resolve()),
            path=str(path.resolve()),
            text="recovered = True\n",
            encoding="UTF-8",
            crlf=False,
            timestamp=time.time(),
        ),
        RecoveryEntry(
            window_id="win-1",
            project=str(tmp_path),
            document_id="untitled:4",
            path=None,
            text="scratch buffer\n",
            encoding="UTF-8",
            crlf=False,
            timestamp=time.time(),
        ),
    )

    assert viewer.recover(entries) == 2

    assert viewer.tabs.count() == 2
    assert viewer.tabs.tabText(0).endswith("•")
    assert viewer.tabs.tabText(1) == "Untitled •"
    viewer.tabs.setCurrentIndex(0)
    assert viewer.editor.toPlainText() == "recovered = True\n"
    assert viewer.is_dirty()
    viewer.tabs.setCurrentIndex(1)
    assert viewer.editor.toPlainText() == "scratch buffer\n"
    assert viewer.is_dirty()


def test_viewer_recovery_falls_back_to_untitled_for_missing_files(qtbot, tmp_path: Path):
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    entry = RecoveryEntry(
        window_id="win-1",
        project=str(tmp_path),
        document_id=str(tmp_path / "gone.py"),
        path=str(tmp_path / "gone.py"),
        text="kept = True\n",
        encoding="UTF-8",
        crlf=False,
        timestamp=time.time(),
    )

    assert viewer.recover((entry,)) == 1

    assert viewer.tabs.count() == 1
    assert viewer.tabs.tabText(0) == "Untitled •"
    assert viewer.editor.toPlainText() == "kept = True\n"


def test_main_window_snapshots_and_clears_recovery(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _FakeSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    store = RecoveryStore(tmp_path / "recovery")
    source = tmp_path / "code.py"
    source.write_text("value = 1\n", encoding="utf-8")
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.recovery_store = store
    window.viewer.open_file(source)
    window.viewer.editor.insertPlainText("pending = 2\n")

    window._snapshot_recovery()

    entries = store.entries()
    assert len(entries) == 1
    assert entries[0].window_id == window.window_id
    assert "pending = 2" in entries[0].text

    assert window.viewer.save()
    window._snapshot_recovery()
    assert store.entries() == ()
    window.close()


def test_external_change_reloads_a_clean_document(qtbot, tmp_path: Path):
    path = tmp_path / "clean.py"
    path.write_text("version = 1\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    viewer.open_file(path)
    qtbot.wait(60)

    path.write_text("version = 2\n", encoding="utf-8")

    qtbot.waitUntil(lambda: viewer.editor.toPlainText() == "version = 2\n", timeout=4000)
    assert not viewer.is_dirty()
    assert viewer.external_banner.isHidden()


def test_external_change_warns_on_a_dirty_document(qtbot, tmp_path: Path):
    path = tmp_path / "dirty.py"
    path.write_text("value = 1\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    viewer.open_file(path)
    viewer.editor.insertPlainText("mine = True\n")
    qtbot.wait(60)

    path.write_text("value = 2\n", encoding="utf-8")
    qtbot.waitUntil(lambda: not viewer.external_banner.isHidden(), timeout=4000)

    assert "changed on disk" in viewer.external_label.text()
    assert not viewer.external_compare.isHidden()
    assert viewer.external_keep.text() == "Keep Mine"

    viewer.external_reload.click()

    assert viewer.editor.toPlainText() == "value = 2\n"
    assert viewer.external_banner.isHidden()
    assert not viewer.is_dirty()


def test_external_deletion_keeps_the_buffer(qtbot, tmp_path: Path):
    path = tmp_path / "doomed.py"
    path.write_text("value = 1\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    viewer.open_file(path)
    viewer.editor.moveCursor(QTextCursor.MoveOperation.End)
    viewer.editor.insertPlainText("mine = True\n")
    qtbot.wait(60)

    path.unlink()
    qtbot.waitUntil(lambda: not viewer.external_banner.isHidden(), timeout=4000)

    assert "deleted on disk" in viewer.external_label.text()
    assert viewer.external_compare.isHidden()
    assert viewer.external_reload.isHidden()
    assert viewer.editor.toPlainText() == "value = 1\nmine = True\n"


def test_own_save_does_not_raise_an_external_change_banner(qtbot, tmp_path: Path):
    path = tmp_path / "own.py"
    path.write_text("value = 1\n", encoding="utf-8")
    viewer = Viewer(tmp_path)
    qtbot.addWidget(viewer)
    viewer.show()
    viewer.open_file(path)
    viewer.editor.moveCursor(QTextCursor.MoveOperation.End)
    viewer.editor.insertPlainText("mine = True\n")
    qtbot.wait(60)

    assert viewer.save()
    qtbot.wait(600)

    assert viewer.external_banner.isHidden()
    assert viewer.editor.toPlainText() == "value = 1\nmine = True\n"
