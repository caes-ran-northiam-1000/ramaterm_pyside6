import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QDialog, QLineEdit, QScrollArea, QTabWidget, QWidget

from rot.core.commands import Command, CommandRegistry
from rot.core.settings import Settings, SettingsService
from rot.ui.palette import CommandPaletteDialog
from rot.ui.settings_page import SettingsPage


def test_settings_v1_migration_backs_up_and_writes_schema_two(tmp_path: Path):
    path = tmp_path / "settings.json"
    original = json.dumps(
        {"schema_version": 1, "theme": "paper", "sidebar_width": 300}
    )
    path.write_text(original, encoding="utf-8")

    result = SettingsService(path).load()

    assert result.warning is None
    assert result.settings.schema_version == 2
    assert result.settings.theme == "paper"
    assert result.settings.sidebar_width == 300
    backups = list(tmp_path.glob("settings.json.v1-backup-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == original
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == 2

    SettingsService(path).load()
    assert len(list(tmp_path.glob("settings.json.v1-backup-*"))) == 1


def test_settings_v1_migration_preserves_legacy_appearance(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps({"schema_version": 1, "appearance": "light"}), encoding="utf-8"
    )

    result = SettingsService(path).load()

    assert result.settings.theme == "paper"
    assert result.settings.schema_version == 2


def test_boolean_schema_version_is_rejected_without_v1_backup(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_text('{"schema_version": true}', encoding="utf-8")

    result = SettingsService(path).load()

    assert result.settings == Settings()
    assert result.warning
    assert not list(tmp_path.glob("settings.json.v1-backup-*"))
    assert list(tmp_path.glob("settings.json.invalid-*"))


def test_registry_overrides_conflicts_reasons_and_action_refresh(qapp):
    enabled = [False]
    commands = CommandRegistry()
    commands.register(Command("test.alpha", "Alpha", lambda: None, "Ctrl+R"))
    commands.register(Command("test.beta", "Beta", lambda: None, "Ctrl+Shift+R"))
    commands.register(
        Command(
            "test.gated",
            "Gated",
            lambda: None,
            "Ctrl+G",
            enabled=lambda: enabled[0],
            reason=lambda: "Open something first.",
        )
    )

    commands.set_overrides(
        {"test.alpha": "Ctrl+Alt+R", "test.beta": "Ctrl+Alt+R", "unknown": "Ctrl+U"}
    )

    assert commands.binding("test.alpha") == "Ctrl+Alt+R"
    assert commands.default_binding("test.alpha") == "Ctrl+R"
    assert "unknown" not in commands.overrides
    assert commands.conflicts() == {"Ctrl+Alt+R": ("test.alpha", "test.beta")}
    assert not commands.is_enabled("test.gated")
    assert commands.disabled_reason("test.gated") == "Open something first."

    parent = QWidget()
    action = commands.create_action("test.gated", parent)
    assert not action.isEnabled()
    assert action.toolTip() == "Open something first."
    enabled[0] = True
    commands.refresh_actions()
    assert action.isEnabled()
    assert action.statusTip() == ""
    parent.deleteLater()


def test_settings_page_is_one_scrolling_page_with_sections(qtbot, qapp):
    page = SettingsPage()
    qtbot.addWidget(page)

    assert page.findChildren(QTabWidget) == []
    assert isinstance(page.scroll, QScrollArea)
    assert page.scroll.widget().objectName() == "settingsContent"
    assert list(page._sections) == [
        "Appearance",
        "Workspace",
        "Editor",
        "Terminal",
        "Search and Git",
        "Keybindings",
    ]
    assert page.findChild(QLineEdit, "bindingFilter") is page.binding_filter


def test_settings_page_filters_keybindings(qtbot, qapp):
    page = SettingsPage()
    qtbot.addWidget(page)
    registry = CommandRegistry()
    registry.register(Command("test.alpha", "Alpha", lambda: None, "Ctrl+R"))
    registry.register(Command("test.beta", "Beta", lambda: None, "Ctrl+Shift+R"))
    page.set_commands(registry)

    page.binding_filter.setText("beta")

    visible = [row for row, _haystack in page._binding_rows if not row.isHidden()]
    assert len(visible) == 1
    assert "test.beta" in page._binding_rows[1][1]


def test_settings_page_keeps_applied_bindings_after_other_edits(
    qtbot, qapp, tmp_path: Path
):
    page = SettingsPage()
    qtbot.addWidget(page)
    page.set_settings(Settings())
    registry = CommandRegistry()
    registry.register(Command("test.alpha", "Alpha", lambda: None, "Ctrl+R"))
    registry.register(Command("test.beta", "Beta", lambda: None, "Ctrl+Shift+R"))
    page.set_commands(registry)

    page._binding_editors["test.alpha"].setKeySequence(QKeySequence("Ctrl+Alt+R"))
    with qtbot.waitSignal(page.keybindingsChanged, timeout=1000) as blocker:
        page._apply_keybindings()

    assert blocker.args == [{"test.alpha": "Ctrl+Alt+R"}]
    assert registry.binding("test.alpha") == "Ctrl+Alt+R"
    assert page._settings.keybindings == {"test.alpha": "Ctrl+Alt+R"}

    with qtbot.waitSignal(page.settingsChanged, timeout=1000) as emitted:
        page.drawer_width.setValue(300)

    assert emitted.args[0].sidebar_width == 300
    assert emitted.args[0].keybindings == {"test.alpha": "Ctrl+Alt+R"}


def test_settings_page_reports_and_clears_conflicts(qtbot, qapp):
    page = SettingsPage()
    qtbot.addWidget(page)
    registry = CommandRegistry()
    registry.register(Command("test.alpha", "Alpha", lambda: None, "Ctrl+R"))
    registry.register(Command("test.beta", "Beta", lambda: None, "Ctrl+Shift+R"))
    page.set_commands(registry)

    page._binding_editors["test.beta"].setKeySequence(QKeySequence("Ctrl+R"))
    page._update_conflict_label()

    assert page._bindings_conflicts() == {"Ctrl+R": ("test.alpha", "test.beta")}
    assert "Alpha" in page.conflict_label.text()
    assert "Beta" in page.conflict_label.text()

    page._clear_binding("test.beta")

    assert page._bindings_conflicts() == {}
    assert page.conflict_label.text() == "No shortcut conflicts."


def test_settings_page_reports_search_and_git_availability(qtbot, qapp, monkeypatch):
    page = SettingsPage()
    qtbot.addWidget(page)
    monkeypatch.setattr("rot.ui.settings_page.ripgrep_available", lambda: False)
    monkeypatch.setattr("rot.ui.settings_page.git_available", lambda _command: False)

    page.set_settings(Settings())

    assert "ripgrep not found" in page.search_engine_status.text()
    assert "Git was not found" in page.git_status.text()

    monkeypatch.setattr("rot.ui.settings_page.ripgrep_available", lambda: True)
    monkeypatch.setattr("rot.ui.settings_page.git_available", lambda _command: True)
    page.set_settings(Settings(git_executable="/opt/git"))

    assert page.search_engine_status.text() == "ripgrep found on PATH."
    assert page.git_status.text() == "Git executable found."


def test_command_palette_marks_disabled_commands_and_refuses_them(qapp, qtbot):
    registry = CommandRegistry()
    registry.register(
        Command(
            "test.blocked",
            "Blocked Command",
            lambda: None,
            "Ctrl+B",
            enabled=lambda: False,
            reason=lambda: "Nothing is selected.",
        )
    )
    registry.register(Command("test.ready", "Ready Command", lambda: None, "Ctrl+R"))

    dialog = CommandPaletteDialog(registry)
    qtbot.addWidget(dialog)
    rows = {}
    for index in range(dialog.list.count()):
        item = dialog.list.item(index)
        rows[item.data(Qt.ItemDataRole.UserRole).command_id] = item

    blocked = rows["test.blocked"]
    assert "Unavailable — Nothing is selected." in blocked.text()
    dialog._activate_item(blocked)
    assert dialog.result() == QDialog.DialogCode.Rejected

    ready = rows["test.ready"]
    assert "Ctrl+R" in ready.text()


@pytest.mark.parametrize(
    ("sequence", "portable"),
    [("Ctrl+Alt+R", "Ctrl+Alt+R"), ("Meta+K", "Meta+K")],
)
def test_registry_returns_portable_bindings(sequence: str, portable: str):
    registry = CommandRegistry()
    registry.register(Command("test.one", "One", lambda: None, sequence))

    assert registry.binding("test.one") == portable
