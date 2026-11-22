import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QWidget

from rot.core.commands import Command, CommandRegistry
from rot.core.documents import DocumentService, ExternalChangeError, UnsavedDocumentError
from rot.core.editor_backend import EditorBackend, EditorOptions
from rot.core.settings import Settings, SettingsService
from rot.theme.service import ThemeService
from rot.theme.tokens import THEMES
from rot.ui.viewer import CodeEditor


def test_settings_round_trip_and_invalid_file_recovery(tmp_path: Path):
    path = tmp_path / "settings.json"
    service = SettingsService(path)
    settings = Settings(theme="paper", sidebar_width=300)

    service.save(settings)
    assert service.load().settings == settings

    path.write_text('{"theme": "invalid"}', encoding="utf-8")
    recovered = service.load()
    assert recovered.settings == Settings()
    assert recovered.warning
    backups = list(tmp_path.glob("settings.json.invalid-*"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text(encoding="utf-8"))["theme"] == "invalid"


@pytest.mark.parametrize(
    "values",
    [
        {"theme": "sepia"},
        {"appearance": "sepia"},
        {"sidebar_width": 100},
        {"terminal_scrollback": True},
        {"schema_version": True},
        {"not_a_setting": 1},
        {"editor_font": 3},
        {"editor_font_style": ["Bold"]},
    ],
)
def test_settings_reject_invalid_values(tmp_path: Path, values: dict):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(values), encoding="utf-8")

    result = SettingsService(path).load()

    assert result.settings == Settings()
    assert result.warning
    assert list(tmp_path.glob("settings.json.invalid-*"))


def test_settings_ignore_legacy_inspector_width(tmp_path: Path):
    path = tmp_path / "settings.json"
    path.write_text('{"inspector_width": 320}', encoding="utf-8")

    assert SettingsService(path).load().settings == Settings()


def test_settings_round_trip_font_families(tmp_path: Path):
    path = tmp_path / "settings.json"
    service = SettingsService(path)
    settings = Settings(
        terminal_font="Menlo",
        browser_font="Helvetica",
        editor_font="Monaco",
        terminal_font_style="Bold",
        browser_font_style="Light",
        editor_font_style="Italic",
    )

    service.save(settings)

    assert service.load().settings == settings
    assert service.load().settings.terminal_font == "Menlo"
    assert service.load().settings.terminal_font_style == "Bold"


@pytest.mark.parametrize(
    ("legacy", "theme"),
    [("auto", "midnight"), ("dark", "midnight"), ("light", "paper")],
)
def test_settings_map_legacy_appearance_to_theme(tmp_path: Path, legacy: str, theme: str):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"appearance": legacy}), encoding="utf-8")

    assert SettingsService(path).load().settings.theme == theme


def test_command_registry_creates_real_actions(qtbot):
    called = []
    registry = CommandRegistry()
    registry.register(Command("test.run", "Run test", lambda: called.append(True), "Ctrl+R"))
    parent = QWidget()
    qtbot.addWidget(parent)

    action = registry.create_action("test.run", parent)
    action.trigger()
    assert called == [True]
    assert action.text() == "Run test"
    with pytest.raises(ValueError):
        registry.register(Command("test.run", "Duplicate", lambda: None))


def test_semantic_theme_generates_shared_qt_tokens():
    tokens = THEMES["midnight"].colors
    assert tokens["window"] == "#121212"
    assert tokens["sidebar"] == "#121212"
    assert tokens["border"] == "#242424"
    assert tokens["text"] == "#e8e8e8"
    assert ThemeService().tokens == tokens


def test_font_registry_exposes_every_installed_family(qapp):
    from rot.ui import fonts

    families = fonts.available_families()
    assert families == sorted(families, key=str.casefold)
    assert families
    assert fonts.family("editor") in families
    assert fonts.family("terminal") in families
    assert fonts.family("browser") in families
    try:
        fonts.set_family("editor", "Definitely Not An Installed Font")
        assert fonts.family("editor") == fonts.default_family("editor")
        fonts.set_family("editor", families[-1])
        assert fonts.family("editor") == families[-1]
    finally:
        fonts.configure()


def test_font_registry_supports_every_installed_variant(qapp):
    from PySide6.QtGui import QFontInfo

    from rot.ui import fonts

    families = fonts.available_families()
    family = "Helvetica Neue" if "Helvetica Neue" in families else next(
        f for f in families if len(fonts.styles(f)) > 1
    )
    variants = fonts.styles(family)
    bold = "Bold" if "Bold" in variants else variants[-1]
    try:
        fonts.set_choice("editor", family, bold)
        selected = fonts.choice("editor")
        assert selected.family == family
        assert selected.style == bold
        resolved = QFontInfo(fonts.font(selected, 12))
        assert resolved.family() == family
        assert resolved.styleName() == bold
        if "bold" in bold.casefold():
            assert fonts.weight(selected) >= 600
        assert fonts.choice("terminal") == fonts.default_choice("terminal")
    finally:
        fonts.configure()


def test_document_service_tracks_identity_and_rejects_external_overwrite(tmp_path: Path):
    path = tmp_path / "module.py"
    path.write_text("answer = 42\n", encoding="utf-8")
    service = DocumentService()
    document = service.open(path)

    assert service.open(path) is document
    document.text = "answer = 43\n"
    with pytest.raises(UnsavedDocumentError):
        service.open(path, reload=True)
    with pytest.raises(UnsavedDocumentError):
        service.close(document)
    path.write_text("answer = 100\n", encoding="utf-8")
    with pytest.raises(ExternalChangeError):
        service.save(document)
    service.save(document, allow_external_overwrite=True)

    assert path.read_text(encoding="utf-8") == "answer = 43\n"
    assert not document.is_dirty
    service.close(document)
    assert service.get(path) is None


def test_native_editor_satisfies_backend_contract(qtbot):
    editor = CodeEditor()
    qtbot.addWidget(editor)
    assert isinstance(editor, EditorBackend)

    editor.set_text("first line\nsecond line\n")
    editor.mark_clean()
    editor.goto(2, 3)
    assert editor.textCursor().blockNumber() == 1
    assert editor.textCursor().positionInBlock() == 2
    editor.set_options(EditorOptions(tab_size=2, word_wrap=True))
    assert not editor.is_dirty()
    editor.insertPlainText("!")
    assert editor.is_dirty()
