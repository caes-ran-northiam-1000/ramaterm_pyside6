from rot.theme import build_qss
from rot.theme.tokens import TERMINAL_FONT_SIZE, THEMES, T
from rot.ui.terminal_view import WEB, _apply_theme_tokens


def test_ui_zoom_scales_qss_font_sizes():
    import rot.theme as theme_module

    base = build_qss()
    assert "font-size: 12px" in base
    try:
        theme_module.set_ui_zoom(1.25)
        scaled = build_qss()
        assert "font-size: 15px" in scaled  # 12px surfaces
        assert "font-size: 25px" in scaled  # 20px section title
    finally:
        theme_module.set_ui_zoom(1.0)
    assert build_qss() == base


def test_shell_panes_use_shared_surfaces_without_old_card_borders():
    qss = build_qss()

    assert "QFrame#drawer" in qss
    assert f"background: {T['sidebar']};" in qss
    assert f"border-right: 1px solid {T['border']};" in qss
    assert f"background: {T['card']};" in qss
    assert "QWidget#mainPane" not in qss
    assert "QWidget#windowContent" not in qss
    assert "border: 10px" not in qss
    assert "#383838" not in qss
    assert "#1e1e1e" not in qss
    assert "#d7a866" not in qss
    assert T["window"] == "#121212"
    assert T["sidebar"] == "#121212"
    assert T["border"] == "#242424"
    assert "QWidget#inspector" not in qss
    assert "QWidget#terminalDock" in qss
    assert f"QWidget#popupHeader {{\n    background: {T['card']};" in qss
    assert "QWidget#settingsPage" in qss
    assert "QPushButton#settings:hover" in qss


def test_theme_catalog_has_dark_and_light_choices():
    assert list(THEMES) == [
        "midnight",
        "graphite",
        "slate",
        "paper",
        "frost",
        "obsidian",
        "charcoal",
        "smoke",
        "silver",
        "ash",
        "amethyst",
        "sage",
    ]
    modes = [theme.mode for theme in THEMES.values()]
    assert modes.count("dark") == 7
    assert modes.count("light") == 5
    assert [theme.name for theme in THEMES.values()] == [
        "Midnight",
        "Graphite",
        "Slate",
        "Paper",
        "Frost",
        "Obsidian",
        "Charcoal",
        "Smoke",
        "Silver",
        "Ash",
        "Amethyst",
        "Sage",
    ]


def test_every_theme_builds_its_own_stylesheet():
    for theme in THEMES.values():
        qss = build_qss(theme.colors)
        assert f"background: {theme.colors['window']};" in qss
        assert f"background: {theme.colors['sidebar']};" in qss
        assert theme.colors["text"] in qss


def test_terminal_surfaces_and_colors_use_shared_theme():
    from rot.ui import fonts

    rendered = _apply_theme_tokens((WEB / "terminal.html").read_text(encoding="utf-8"))

    assert f"background: {T['window']};" in rendered
    assert f"background: '{T['window']}'" in rendered
    assert f"foreground: '{T['text']}'" in rendered
    assert f"background: {T['button']};" in rendered
    assert fonts.family("terminal") in rendered
    assert TERMINAL_FONT_SIZE == 10.4
    assert "fontSize: 10.4" in rendered
    assert "__" not in rendered


def test_terminal_session_tabs_have_inset_rounded_active_state():
    qss = build_qss()

    assert "QWidget#terminalHeader" in qss
    assert "border: 1px solid" in qss
    assert "QTabBar#terminalSessionTabs::tab" in qss
    assert "border-radius: 9px;" in qss
    assert "text-align: center;" in qss
    assert f"background: {T['button']};" in qss


def test_settings_page_picker_emits_family_and_variant(qtbot, monkeypatch):
    from rot.ui import fonts
    from rot.ui.settings_page import SettingsPage

    page = SettingsPage()
    qtbot.addWidget(page)

    assert set(page.font_pickers) == set(fonts.AREAS)
    picked = fonts.FontChoice("Helvetica Neue", "Bold")
    monkeypatch.setattr(
        "rot.ui.settings_page.FontPickerDialog.choose",
        lambda area, parent=None: picked,
    )
    chosen: list[tuple[str, str, str]] = []
    page.fontChosen.connect(lambda area, family, variant: chosen.append((area, family, variant)))
    page.font_pickers["editor"].click()
    assert chosen == [("editor", "Helvetica Neue", "Bold")]


def test_font_picker_dialog_lists_families_faces_and_applies(qtbot):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QDialog

    from rot.ui import fonts
    from rot.ui.font_picker import FontPickerDialog

    dialog = FontPickerDialog("editor")
    qtbot.addWidget(dialog)
    families = fonts.available_families()
    assert dialog.family_list.count() == len(families)
    assert dialog.style_list.count() >= 1

    family = "Helvetica Neue" if "Helvetica Neue" in families else families[0]
    row = next(
        index
        for index in range(dialog.family_list.count())
        if dialog.family_list.item(index).data(Qt.ItemDataRole.UserRole) == family
    )
    dialog.family_list.setCurrentRow(row)
    assert dialog.style_list.count() == len(fonts.styles(family))
    assert dialog.preview.font().family() == family

    styles = fonts.styles(family)
    bold_row = next(
        (index for index, style in enumerate(styles) if style == "Bold"), 0
    )
    dialog.style_list.setCurrentRow(bold_row)
    selected = dialog.selected_choice()
    assert selected == fonts.FontChoice(family, styles[bold_row])
    assert dialog.preview.font().styleName() == styles[bold_row]

    dialog.search.setText("helv")
    visible = [
        dialog.family_list.item(index).text()
        for index in range(dialog.family_list.count())
        if not dialog.family_list.item(index).isHidden()
    ]
    assert visible and all("helv" in name.casefold() for name in visible)

    dialog.apply_button.click()
    assert dialog.result() == QDialog.DialogCode.Accepted


def test_switching_theme_updates_tokens_and_stylesheet(qapp):
    from rot.theme import active_theme, set_active_theme

    original = active_theme()
    try:
        set_active_theme(qapp, "frost")
        assert active_theme() == "frost"
        assert T["window"] == "#f5f7f9"
        assert T["text"] == "#22262b"
        qss = build_qss()
        assert "background: #f5f7f9;" in qss
        assert "background: #fcfdfd;" in qss
    finally:
        set_active_theme(qapp, original)
    assert T["window"] == THEMES["midnight"].colors["window"]
