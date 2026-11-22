from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from rot.core.session import (
    SCHEMA_VERSION,
    SessionStore,
    TabState,
    TerminalState,
    WindowState,
)
from rot.ui.main import MainWindow


class _CwdSession(QObject):
    finished = Signal()
    shell_name = "zsh"

    def __init__(self, root):
        super().__init__()
        self.root = Path(root)
        self.running = True
        self.closed = False

    def current_directory(self) -> Path:
        return self.root

    def close(self):
        self.running = False
        self.closed = True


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


def _window_state(**overrides) -> WindowState:
    values = dict(
        root="/tmp/project",
        window_id="window-1",
        geometry=(20, 30, 1200, 800),
        drawer_width=420,
        drawer_expanded=True,
        terminal_visible=True,
        editor_sizes=(600, 200),
        tabs=(TabState("/tmp/project/main.py", 4, 7, 12, 3, 9),),
        active_tab="/tmp/project/main.py",
        terminals=(TerminalState("Build", "/tmp/project"),),
        active_terminal=0,
    )
    values.update(overrides)
    return WindowState(**values)


def test_session_store_round_trips_windows(tmp_path: Path):
    path = tmp_path / "sessions.json"
    store = SessionStore(path)
    state = _window_state()

    store.save((state,))

    loaded = store.load()
    assert loaded.warning is None
    assert loaded.windows == (state,)


def test_terminal_scrollback_round_trips_through_json():
    state = _window_state(
        terminals=(TerminalState("Build", "/tmp/project", "YnVpbGQK"),),
    )

    loaded = WindowState.from_json(state.to_json())

    assert loaded.terminals[0].scrollback == "YnVpbGQK"
    assert loaded.terminals[0] == state.terminals[0]


def test_session_store_backs_up_invalid_files(tmp_path: Path):
    path = tmp_path / "sessions.json"
    path.write_text('{"schema_version": 99, "windows": []}', encoding="utf-8")

    loaded = SessionStore(path).load()

    assert loaded.windows == ()
    assert loaded.warning
    backups = list(tmp_path.glob("sessions.json.invalid-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8").startswith('{"schema_version": 99')


def test_session_store_recovers_from_malformed_tab(tmp_path: Path):
    path = tmp_path / "sessions.json"
    path.write_text(
        '{"schema_version": %d, "windows": [{"root": "/tmp", "window_id": "w",'
        ' "tabs": [{"line": 1}]}]}' % SCHEMA_VERSION,
        encoding="utf-8",
    )

    loaded = SessionStore(path).load()

    assert loaded.windows == ()
    assert "backed up" in (loaded.warning or "")


def test_session_store_clamps_out_of_range_values(tmp_path: Path):
    path = tmp_path / "sessions.json"
    path.write_text(
        '{"schema_version": %d, "windows": [{"root": "/tmp", "window_id": "w",'
        ' "drawer_width": 9999, "editor_sizes": [0, 0], "active_terminal": 5,'
        ' "terminals": []}]}' % SCHEMA_VERSION,
        encoding="utf-8",
    )

    state = SessionStore(path).load().windows[0]

    assert state.drawer_width == 560
    assert state.editor_sizes == (560, 260)
    assert state.active_terminal == 0


def test_session_store_forgets_closed_windows(tmp_path: Path):
    store = SessionStore(tmp_path / "sessions.json")
    store.save((_window_state(), _window_state(window_id="window-2")))

    store.forget("window-1")

    assert [window.window_id for window in store.load().windows] == ["window-2"]


def test_window_state_capture_and_restore(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _CwdSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    first = tmp_path / "first.py"
    first.write_text("one = 1\n", encoding="utf-8")
    second = tmp_path / "second.py"
    second.write_text("one = 1\ntwo = 2\nthree = 3\n", encoding="utf-8")

    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.viewer.open_file(first)
    window.viewer.open_file(second)
    window.viewer.editor.goto(2, 3)
    window.set_drawer_state(420, True)
    window.toggle_terminal()
    window.terminal_workspace.rename_session(0, "Shell")
    window.terminal_workspace.add_session(name="Build", cwd=tmp_path)

    state = window.window_state()

    assert state.drawer_width == 420
    assert state.terminal_visible
    assert [tab.path for tab in state.tabs] == [
        str(first.resolve()),
        str(second.resolve()),
    ]
    assert state.tabs[1].line == 2
    assert state.tabs[1].column == 3
    assert state.active_tab == str(second.resolve())
    assert state.terminals == (
        TerminalState("Shell", str(tmp_path.resolve())),
        TerminalState("Build", str(tmp_path.resolve())),
    )
    assert state.active_terminal == 1

    restored = MainWindow(tmp_path, restore=state)
    qtbot.addWidget(restored)
    restored.terminal_workspace.confirm_shutdown = lambda: True
    restored.show()
    qtbot.wait(60)

    assert restored.expanded
    assert restored.expanded_width == 420
    assert restored.shell_splitter.sizes()[0] == 420
    assert restored.viewer.tabs.count() == 2
    assert restored.viewer.path == second.resolve()
    assert restored.viewer.editor.textCursor().blockNumber() == 1
    assert restored.viewer.editor.textCursor().positionInBlock() == 2
    assert restored._terminal_visible
    assert not restored.terminal_workspace.isHidden()
    assert restored.terminal_workspace.tabs.count() == 2
    assert restored.terminal_workspace.tabs.tabText(0) == "Shell"
    assert restored.terminal_workspace.tabs.tabText(1) == "Build"
    assert "Restored" in restored.terminal_workspace.tabs.tabToolTip(0)
    assert restored.terminal_workspace.tabs.currentIndex() == 1

    window.close()
    restored.close()


def test_restore_skips_missing_files(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _CwdSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    existing = tmp_path / "kept.py"
    existing.write_text("kept = True\n", encoding="utf-8")
    state = _window_state(
        root=str(tmp_path),
        geometry=None,
        drawer_width=54,
        drawer_expanded=False,
        terminal_visible=False,
        tabs=(
            TabState(str(tmp_path / "gone.py")),
            TabState(str(existing)),
        ),
        active_tab=str(tmp_path / "gone.py"),
        terminals=(),
        active_terminal=0,
    )

    window = MainWindow(tmp_path, restore=state)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.show()
    qtbot.wait(40)

    assert window.viewer.tabs.count() == 1
    assert window.viewer.path == existing.resolve()
    assert not window.expanded
    assert window.drawer.width() == 54
    window.close()


def test_drawer_state_restores_expanded_width_after_collapse(qtbot, tmp_path: Path, monkeypatch):
    monkeypatch.setattr("rot.ui.terminal_workspace.PtySession", _CwdSession)
    monkeypatch.setattr("rot.ui.terminal_workspace.TerminalPanel", _FakePanel)
    window = MainWindow(tmp_path)
    qtbot.addWidget(window)
    window.terminal_workspace.confirm_shutdown = lambda: True
    window.show()
    qtbot.wait(40)
    window.set_drawer_state(430, True)
    window.toggle()
    qtbot.waitUntil(lambda: window.drawer.width() == 54, timeout=1000)

    state = window.window_state()

    assert state.drawer_width == 430
    assert not state.drawer_expanded
    window.close()
