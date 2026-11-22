import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette

from rot.theme.tokens import DEFAULT_THEME, R_DOCK, THEMES, T

_active = DEFAULT_THEME
_ui_zoom = 1.0


def active_theme() -> str:
    return _active


def set_ui_zoom(factor: float) -> None:
    global _ui_zoom
    _ui_zoom = factor


def refresh_qss(app) -> None:
    app.setStyleSheet(build_qss())


def build_qss(tokens=None) -> str:
    colors = tokens or T
    qss = _shell_qss(colors) + _widget_qss(colors)
    if _ui_zoom == 1.0:
        return qss
    return re.sub(
        r"font-size:\s*([0-9.]+)px",
        lambda match: f"font-size: {max(1, round(float(match.group(1)) * _ui_zoom))}px",
        qss,
    )


def _shell_qss(c) -> str:
    return f"""
QMainWindow, QWidget {{ background: {c["window"]}; color: {c["text"]}; }}
QFrame#drawer {{
    background: {c["sidebar"]};
    border: none;
    border-right: 1px solid {c["border"]};
}}
QWidget#drawerBody {{ background: transparent; }}
QFrame#header {{
    background: {c["card"]};
    border: none;
    border-bottom: 1px solid {c["border"]};
}}
QWidget#main, QWidget#settingsPage {{ background: {c["window"]}; }}
QScrollArea#settingsScroll, QWidget#settingsContent,
QWidget#settingsColumn, QWidget#settingsSection, QWidget#bindingsHost {{
    background: transparent;
    border: none;
}}
QPushButton#settingsJump {{
    background: transparent;
    color: {c["text2"]};
    border: none;
    border-radius: 7px;
    padding: 3px 8px;
    font-size: 12px;
}}
QPushButton#settingsJump:hover {{ background: {c["hover"]}; color: {c["text"]}; }}
QFrame#settingsDivider {{ background: {c["border"]}; border: none; }}
QToolButton#toggle {{
    background: {c["button"]};
    border: 1px solid {c["border"]};
    border-radius: 10px;
}}
QToolButton#toggle:hover {{ background: {c["hover"]}; }}
QPushButton#settings {{
    background: transparent;
    border: none;
    border-radius: 9px;
    text-align: left;
}}
QPushButton#settings:hover {{ background: {c["hover"]}; }}
QPushButton#gitBar {{
    background: {c["card"]};
    border: 1px solid {c["border"]};
    border-radius: 9px;
    color: {c["text2"]};
    font-size: 11px;
    padding: 4px 9px;
    margin: 0 10px 5px 10px;
    text-align: left;
}}
QPushButton#gitBar:hover {{
    background: {c["hover"]};
    border-color: {c["focus"]};
    color: {c["text"]};
}}
QLabel#settingsText {{ color: {c["text2"]}; font-size: 12px; }}
QPushButton#back {{
    background: transparent;
    border: none;
    border-radius: 8px;
    color: {c["text2"]};
    font-size: 13px;
    padding: 6px 12px;
}}
QPushButton#back:hover {{ background: {c["hover"]}; color: {c["text"]}; }}
QLabel#pageTitle {{ color: {c["text"]}; font-size: 14px; font-weight: 600; }}
QLabel#sectionTitle {{ color: {c["text"]}; font-size: 20px; font-weight: 600; }}
QLabel#settingsHeading {{ color: {c["text"]}; font-size: 15px; font-weight: 600; }}
QLabel#settingsSubheading {{ color: {c["text"]}; font-size: 12px; font-weight: 600; }}
QLabel#fieldLabel {{ color: {c["text2"]}; font-size: 13px; }}
QLabel#sectionSub {{ color: {c["muted"]}; font-size: 12px; }}
QLabel#bindingName {{ color: {c["text"]}; font-size: 12px; }}
QWidget#bindingRow {{ background: transparent; border-radius: 8px; }}
QWidget#bindingRow:hover {{ background: {c["hover"]}; }}
QPushButton#fontPicker {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 9px;
    padding: 7px 14px;
    text-align: left;
}}
QPushButton#fontPicker:hover {{ border-color: {c["focus"]}; }}
QPushButton#fontPicker:pressed {{ background: {c["button"]}; }}
QDialog#fontPickerDialog {{ background: {c["window"]}; }}
QListWidget#fontFamilyList, QListWidget#fontStyleList {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 12px;
    padding: 6px;
    outline: 0;
}}
QListWidget#fontFamilyList::item, QListWidget#fontStyleList::item {{
    color: {c["text"]};
    border-radius: 8px;
    padding: 6px 10px;
}}
QListWidget#fontFamilyList::item:hover, QListWidget#fontStyleList::item:hover {{
    background: {c["hover"]};
}}
QListWidget#fontFamilyList::item:selected, QListWidget#fontStyleList::item:selected {{
    background: {c["active"]};
    color: {c["text"]};
}}
QFrame#fontPreview {{
    background: {c["card"]};
    border: 1px solid {c["border"]};
    border-radius: 12px;
}}
QLabel#fontPreviewText {{ color: {c["text"]}; }}
QPushButton#fontApply {{
    background: {c["accent"]};
    color: {c["window"]};
    border: none;
    border-radius: 9px;
    padding: 7px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#fontApply:hover {{ background: {c["text"]}; }}
"""


def _widget_qss(c) -> str:
    return f"""
QWidget#root {{ background: {c["window"]}; }}
QWidget#sidebar, QTreeView {{
    background: {c["sidebar"]};
    color: {c["text"]};
    border: none;
    outline: 0;
}}
QTreeView::item {{
    border-radius: 8px;
    padding: 0 8px;
}}
QFrame#headerDivider {{ background: {c["border"]}; border: none; }}
QTabBar#editorTabs {{
    background: transparent;
    border: none;
}}
QTabBar#editorTabs::tab {{
    background: transparent;
    color: {c["text2"]};
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 4px 9px;
    margin: 2px;
    font-size: 12px;
}}
QTabBar#editorTabs::tab:hover {{
    background: {c["hover"]};
    border-color: {c["border"]};
    color: {c["text"]};
}}
QTabBar#editorTabs::tab:selected {{
    background: {c["active"]};
    border-color: {c["active_border"]};
    color: {c["text"]};
}}
QTabBar#editorTabs::scroller {{ width: 16px; }}
QToolButton#tabClose {{
    background: transparent;
    border: none;
    border-radius: 5px;
}}
QToolButton#tabClose:hover {{ background: {c["close_hover"]}; }}
QWidget#terminalDock {{
    background: {c["card"]};
    border: 1px solid {c["border"]};
    border-radius: {R_DOCK}px;
}}
QWidget#terminalHost {{ background: transparent; }}
QWidget#terminalGroup {{
    background: transparent;
    border: none;
}}
QWidget#terminalHeader {{
    background: {c["card"]};
    border: none;
    border-bottom: 1px solid {c["border"]};
}}
QWidget#terminalHeader[active="true"] {{
    background: {c["hover"]};
    border-bottom: 1px solid {c["active_border"]};
}}
QWidget#terminalHeader[corner="both"] {{
    border-top-left-radius: {R_DOCK}px;
    border-top-right-radius: {R_DOCK}px;
}}
QWidget#terminalHeader[corner="left"] {{
    border-top-left-radius: {R_DOCK}px;
    border-top-right-radius: 0;
}}
QWidget#terminalHeader[corner="right"] {{
    border-top-left-radius: 0;
    border-top-right-radius: {R_DOCK}px;
}}
QWidget#terminalHeader[corner="none"] {{
    border-top-left-radius: 0;
    border-top-right-radius: 0;
}}
QWidget#terminalEmpty {{ background: {c["window"]}; }}
QLabel#terminalEmptyHint {{ color: {c["muted"]}; font-size: 12px; }}
QSplitter#terminalSplit::handle:horizontal {{
    width: 6px;
    background: {c["window"]};
    border: none;
    border-left: 1px solid {c["border"]};
}}
QSplitter#terminalSplit::handle:horizontal:hover {{ background: {c["hover"]}; }}
QSplitter#terminalSplit::handle:vertical {{
    height: 6px;
    background: {c["window"]};
    border: none;
    border-top: 1px solid {c["border"]};
}}
QSplitter#terminalSplit::handle:vertical:hover {{ background: {c["hover"]}; }}
QWidget#terminalSearchBar {{
    background: {c["card"]};
    border-bottom: 1px solid {c["border"]};
}}
QLineEdit#terminalSearchInput {{
    background: {c["hover"]};
    border-radius: 8px;
    padding: 2px 8px;
    min-height: 18px;
}}
QLabel#terminalNotice {{
    background: {c["hover"]};
    color: {c["text2"]};
    border-bottom: 1px solid {c["border"]};
    padding: 3px 10px;
    font-size: 11px;
}}
QTabBar#terminalSessionTabs {{
    background: transparent;
    border: none;
}}
QTabBar#terminalSessionTabs::tab {{
    background: transparent;
    color: {c["text2"]};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 2px 8px;
    margin: 2px 1px;
    min-width: 0;
    min-height: 16px;
    font-size: 11px;
    text-align: center;
}}
QTabBar#terminalSessionTabs::tab:hover {{
    background: {c["hover"]};
    border-color: {c["border"]};
    color: {c["text"]};
}}
QTabBar#terminalSessionTabs::tab:selected {{
    background: {c["active"]};
    border-color: {c["active_border"]};
    color: {c["text"]};
}}
QPlainTextEdit {{
    background: {c["window"]};
    color: {c["text"]};
    border: none;
    border-radius: 12px;
    selection-background-color: {c["selected"]};
    selection-color: {c["text"]};
    padding: 6px 2px;
}}
QLineEdit {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 12px;
    padding: 6px 12px;
    selection-background-color: {c["selected"]};
}}
QLineEdit:focus {{ border: 1px solid {c["focus"]}; }}
QPlainTextEdit#settingsEnvironment {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 9px;
    padding: 6px 8px;
}}
QPlainTextEdit#settingsEnvironment:focus {{ border-color: {c["focus"]}; }}
QCheckBox {{ color: {c["text"]}; spacing: 8px; }}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border: 1px solid {c["muted"]};
    border-radius: 4px;
    background: {c["card"]};
}}
QCheckBox::indicator:hover {{ border-color: {c["focus"]}; }}
QCheckBox::indicator:checked {{
    background: {c["accent"]};
    border-color: {c["accent"]};
}}
QCheckBox::indicator:disabled {{
    background: {c["window"]};
    border-color: {c["border"]};
}}
QComboBox {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 9px;
    padding: 5px 10px;
    min-height: 20px;
}}
QComboBox:hover {{ border-color: {c["focus"]}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    selection-background-color: {c["active"]};
    selection-color: {c["text"]};
    outline: 0;
}}
QLabel {{ background: transparent; }}
QLabel#meta {{ color: {c["text2"]}; font-size: 11px; }}
QLabel#sectionLabel {{ color: {c["muted"]}; font-size: 10px; font-weight: 600; }}
QLabel#emptyTitle {{ color: {c["text"]}; font-size: 15px; font-weight: 600; }}
QLabel#emptyHint {{ color: {c["muted"]}; font-size: 12px; }}
QLabel#shortcutChip {{
    color: {c["text2"]};
    font-size: 11px;
    background: {c["chip"]};
    border: 1px solid {c["border"]};
    border-radius: 8px;
    padding: 3px 9px;
}}
QWidget#popupHeader {{
    background: {c["card"]};
    border: none;
    border-radius: 12px;
}}
QPushButton#pill, QToolButton#icon, QToolButton#terminalAction, QToolButton#terminalNewSession {{
    background: transparent;
    color: {c["text"]};
    border: none;
    border-radius: 10px;
    padding: 2px 8px;
}}
QPushButton#pill:hover, QToolButton#icon:hover,
QToolButton#terminalAction:hover, QToolButton#terminalNewSession:hover {{
    background: {c["button"]};
}}
QToolButton#icon:checked {{ background: {c["active"]}; }}
QToolButton#explorerAction {{
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 2px;
}}
QToolButton#explorerAction:hover {{ background: {c["button"]}; }}
QToolButton#explorerAction:pressed {{ background: {c["active"]}; }}
QWidget#explorerTools {{ background: transparent; }}
QWidget#fileSearchPanel {{ background: transparent; }}
QListWidget#fileSearchResults {{
    background: transparent;
    border: none;
    outline: 0;
}}
QListWidget#fileSearchResults::item {{ border-radius: 7px; padding: 3px 6px; }}
QListWidget#fileSearchResults::item:hover {{ background: {c["hover"]}; }}
QListWidget#fileSearchResults::item:selected {{
    background: {c["active"]};
    color: {c["text"]};
}}
QLabel#fileSearchEmpty {{ color: {c["muted"]}; font-size: 12px; padding: 14px 8px; }}
QFrame#searchPopup {{
    background: {c["card"]};
    border: 1px solid {c["border"]};
    border-radius: 16px;
}}
QWidget#searchPopupHeader, QWidget#searchPopupBody {{ background: transparent; }}
QLabel#searchPopupTitle {{ color: {c["text"]}; font-size: 13px; font-weight: 600; }}
QLabel#searchPopupHint {{ color: {c["muted"]}; font-size: 11px; }}
QLineEdit#searchPopupInput {{
    background: {c["hover"]};
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 5px 10px;
}}
QLineEdit#searchPopupInput:focus {{ border-color: {c["focus"]}; }}
QToolButton#findOption {{
    color: {c["text2"]};
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 2px 6px;
    font-size: 11px;
}}
QToolButton#findOption:hover {{ background: {c["button"]}; color: {c["text"]}; }}
QToolButton#findOption:checked {{
    background: {c["active"]};
    border-color: {c["active_border"]};
    color: {c["text"]};
}}
QWidget#findBar {{
    background: {c["card"]};
    border: 1px solid {c["border"]};
    border-radius: 14px;
}}
QToolButton#terminalAction:checked {{ background: {c["active"]}; }}
QToolButton#terminalAction:!enabled {{ color: {c["muted"]}; }}
QToolButton#icon:!enabled, QPushButton#pill:disabled {{ color: {c["text2"]}; }}
QMenu {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 12px;
    padding: 6px;
}}
QMenu::item {{
    background: transparent;
    border-radius: 8px;
    padding: 6px 16px;
}}
QMenu::item:selected {{ background: {c["button"]}; }}
QMenu::item:disabled {{ color: {c["muted"]}; }}
QMenu::separator {{
    height: 1px;
    background: {c["border"]};
    margin: 4px 8px;
}}
QFrame#banner {{
    background: {c["banner"]};
    border: 1px solid {c["border"]};
    border-radius: 14px;
}}
QSplitter#workspaceSplitter::handle:vertical {{
    height: 8px;
    background: {c["window"]};
    margin: 0 12px;
    border-radius: 4px;
}}
QSplitter#workspaceSplitter::handle:vertical:hover {{ background: {c["border"]}; }}
QSplitter#shellSplitter::handle:horizontal {{
    width: 6px;
    background: {c["window"]};
    border: none;
    border-top: 56px solid {c["card"]};
}}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 6px 3px 6px 0; }}
QScrollBar::handle:vertical {{
    background: {c["button"]};
    border-radius: 6px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{ background: {c["scroll_hover"]}; }}
QScrollBar::add-line, QScrollBar::sub-line,
QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; width: 0; background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0 6px 3px 6px; }}
QScrollBar::handle:horizontal {{
    background: {c["button"]};
    border-radius: 6px;
    min-width: 28px;
}}
QScrollBar::handle:horizontal:hover {{ background: {c["scroll_hover"]}; }}
QToolTip {{
    background: {c["card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    padding: 4px 8px;
}}
"""


def _is_light(colors) -> bool:
    return QColor(colors["window"]).lightness() > 128


def apply_theme(app, tokens=None, mode: str | None = None) -> None:
    colors = tokens or T
    light = (_is_light(colors) if mode is None else mode == "light")
    app.setStyle("Fusion")
    try:  # Qt 6.8+
        scheme = Qt.ColorScheme.Light if light else Qt.ColorScheme.Dark
        app.styleHints().setColorScheme(scheme)
    except Exception:  # noqa: BLE001, S110 - older Qt lacks setColorScheme
        pass
    p = QPalette()
    for role, key in [
        (QPalette.ColorRole.Window, "window"),
        (QPalette.ColorRole.WindowText, "text"),
        (QPalette.ColorRole.Base, "window"),
        (QPalette.ColorRole.AlternateBase, "card"),
        (QPalette.ColorRole.Text, "text"),
        (QPalette.ColorRole.Button, "button"),
        (QPalette.ColorRole.ButtonText, "text"),
        (QPalette.ColorRole.ToolTipBase, "card"),
        (QPalette.ColorRole.ToolTipText, "text"),
        (QPalette.ColorRole.PlaceholderText, "muted"),
    ]:
        p.setColor(role, QColor(colors[key]))
    p.setColor(QPalette.ColorRole.Highlight, QColor(colors["selected"]))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor(colors["text"]))
    app.setPalette(p)
    app.setStyleSheet(build_qss(colors))


def set_active_theme(app, key: str) -> None:
    """Switch every window to a theme and refresh custom-painted surfaces."""
    global _active
    theme = THEMES[key]
    T.clear()
    T.update(theme.colors)
    _active = key

    from rot.core.highlighter import set_theme_mode
    from rot.ui import icons

    icons.set_icon_mode(theme.mode)
    set_theme_mode(theme.mode)
    apply_theme(app, T, theme.mode)
    icons.refresh_icons()
    for widget in app.allWidgets():
        refresh = getattr(widget, "refresh_theme", None)
        if not callable(refresh):
            continue
        try:  # windows pending deletion may still be listed
            refresh()
        except RuntimeError:
            continue
