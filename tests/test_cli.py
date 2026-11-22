from pathlib import Path

import pytest
from PySide6.QtWidgets import QMessageBox

import rot.__main__ as cli
from rot.core.recovery import RecoveryDraft, RecoveryStore
from rot.core.session import SessionStore, WindowState


class _FakeApplication:
    def __init__(self, _args):
        pass

    def setApplicationName(self, _name):
        pass

    def setOrganizationName(self, _name):
        pass

    def exec(self):
        return 0


def _patch_startup(monkeypatch, tmp_path: Path, opened):
    monkeypatch.setattr(cli, "QApplication", _FakeApplication)

    def record_open(root, restore=None):
        opened.append(root if restore is None else (root, restore))

    monkeypatch.setattr(cli.registry, "open_window", record_open)
    monkeypatch.setattr(cli.ThemeService, "apply", lambda _self, _app: None)
    monkeypatch.setattr(cli.SettingsService, "default_path", lambda: tmp_path / "settings.json")


def test_rot_cli_opens_requested_project(tmp_path: Path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    opened = []
    _patch_startup(monkeypatch, tmp_path, opened)

    with pytest.raises(SystemExit) as result:
        cli.main([str(root)])

    assert result.value.code == 0
    assert opened == [root]


def test_rot_cli_restores_saved_windows_without_a_path(tmp_path: Path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    state = WindowState(root=str(root), window_id="window-1")
    SessionStore(tmp_path / "sessions.json").save((state,))
    opened = []
    _patch_startup(monkeypatch, tmp_path, opened)

    with pytest.raises(SystemExit) as result:
        cli.main([])

    assert result.value.code == 0
    assert opened == [(root, state)]


def test_rot_cli_offers_hot_exit_recovery(tmp_path: Path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir()
    source = root / "draft.py"
    source.write_text("saved = 1\n", encoding="utf-8")
    RecoveryStore(tmp_path / "recovery").replace_window(
        "window-1",
        str(root.resolve()),
        (RecoveryDraft(str(source.resolve()), str(source.resolve()), "unsaved = 2\n"),),
    )
    opened = []
    recovered = []
    _patch_startup(monkeypatch, tmp_path, opened)
    monkeypatch.setattr(
        cli.QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )
    monkeypatch.setattr(cli.registry, "recover", recovered.append)

    with pytest.raises(SystemExit) as result:
        cli.main([])

    assert result.value.code == 0
    assert len(recovered) == 1
    assert recovered[0][0].text == "unsaved = 2\n"
