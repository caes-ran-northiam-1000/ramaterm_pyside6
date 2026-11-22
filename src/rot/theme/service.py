from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from PySide6.QtWidgets import QApplication

from rot.theme import set_active_theme
from rot.theme.tokens import DEFAULT_THEME, THEMES


class ThemeService:
    """Provides the active semantic theme to Qt and local web surfaces."""

    def __init__(self, theme: str = DEFAULT_THEME):
        if theme not in THEMES:
            raise ValueError(f"Unknown theme: {theme}")
        self.theme = theme

    @property
    def tokens(self) -> Mapping[str, str]:
        return MappingProxyType(THEMES[self.theme].colors)

    def apply(self, app: QApplication) -> None:
        set_active_theme(app, self.theme)
