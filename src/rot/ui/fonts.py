from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QFont, QFontDatabase, QFontInfo
from PySide6.QtWidgets import QApplication

from rot.theme.tokens import MONO

AREAS = ("terminal", "browser", "editor")
LABELS = {"terminal": "Terminal", "browser": "File browser", "editor": "Editor"}

_STYLE_WEIGHTS = {
    "ultralight": 100,
    "extralight": 200,
    "thin": 200,
    "light": 300,
    "regular": 400,
    "normal": 400,
    "book": 400,
    "medium": 500,
    "semibold": 600,
    "demibold": 600,
    "bold": 700,
    "extrabold": 800,
    "heavy": 900,
    "black": 900,
}


@dataclass(frozen=True)
class FontChoice:
    """A family plus one of its face variants (Thin, Bold Italic, ...)."""

    family: str = ""
    style: str = ""

    @property
    def label(self) -> str:
        if not self.family:
            return "System default"
        name = display_name(self.family)
        if not self.style or self.style.casefold() == "regular":
            return name
        return f"{name} {self.style}"


_chosen: dict[str, FontChoice] = {area: FontChoice() for area in AREAS}


def available_families() -> list[str]:
    return sorted(QFontDatabase.families(), key=str.casefold)


def styles(family: str) -> list[str]:
    if not family or family not in available_families():
        return []
    return list(QFontDatabase.styles(family))


def display_name(family: str) -> str:
    if family == ".AppleSystemUIFont":
        return "System UI"
    return family


def default_family(area: str) -> str:
    installed = available_families()
    if area == "browser":
        app = QApplication.instance()
        candidates = [app.font().family() if app is not None else ""]
        candidates.append(
            QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
        )
        for candidate in candidates:
            if candidate in installed:
                return candidate
    for family in MONO:
        if family in installed:
            return family
    fixed = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()
    if fixed in installed:
        return fixed
    return installed[0] if installed else ""


def default_choice(area: str) -> FontChoice:
    return FontChoice(default_family(area), "")


def choice(area: str) -> FontChoice:
    chosen = _chosen.get(area, FontChoice())
    if chosen.family and chosen.family in available_families():
        if not chosen.style or chosen.style in styles(chosen.family):
            return chosen
        return FontChoice(chosen.family, "")
    return default_choice(area)


def family(area: str) -> str:
    return choice(area).family


def style(area: str) -> str:
    return choice(area).style


def set_choice(area: str, family_name: str, style_name: str = "") -> None:
    if area not in AREAS:
        raise ValueError(f"Unknown font area: {area}")
    if not family_name or family_name not in available_families():
        _chosen[area] = FontChoice()
        return
    valid_style = style_name if style_name in styles(family_name) else ""
    _chosen[area] = FontChoice(family_name, valid_style)


def set_family(area: str, family_name: str) -> None:
    set_choice(area, family_name)


def configure(
    terminal: str = "",
    browser: str = "",
    editor: str = "",
    terminal_style: str = "",
    browser_style: str = "",
    editor_style: str = "",
) -> None:
    _chosen["terminal"] = FontChoice(terminal, terminal_style)
    _chosen["browser"] = FontChoice(browser, browser_style)
    _chosen["editor"] = FontChoice(editor, editor_style)


def current() -> dict[str, FontChoice]:
    return {area: choice(area) for area in AREAS}


def font(selected: FontChoice, point_size: float = 0) -> QFont:
    resolved = QFont()
    if selected.family:
        resolved.setFamilies([selected.family])
    if selected.style:
        resolved.setStyleName(selected.style)
    if point_size > 0:
        resolved.setPointSizeF(point_size)
    return resolved


def weight(selected: FontChoice) -> int:
    app = QApplication.instance()
    if app is None:
        return _style_weight(selected.style)
    return int(QFontInfo(font(selected, 12)).weight())


def _style_weight(style_name: str) -> int:
    words = style_name.casefold().replace("-", " ").split()
    for word in words:
        if word in _STYLE_WEIGHTS:
            return _STYLE_WEIGHTS[word]
    return 400
