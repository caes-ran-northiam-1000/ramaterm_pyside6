from pygments.lexers import get_lexer_for_filename
from pygments.token import Token
from pygments.util import ClassNotFound
from PySide6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat

_DARK_COLORS = {
    Token.Comment: ("#7a7a7a", "i"),
    Token.Keyword: ("#f0a243", ""),
    Token.Keyword.Constant: ("#e5b567", ""),
    Token.Operator.Word: ("#f0a243", ""),
    Token.Name.Builtin: ("#5aa9e6", ""),
    Token.Name.Function: ("#7fd0b0", ""),
    Token.Name.Class: ("#7fd0b0", "b"),
    Token.Name.Decorator: ("#c792ea", ""),
    Token.Literal.String: ("#a5d6a7", ""),
    Token.Literal.Number: ("#e5b567", ""),
    Token.Operator: ("#c8c8c8", ""),
}
_LIGHT_COLORS = {
    Token.Comment: ("#8a8a8a", "i"),
    Token.Keyword: ("#b5541c", ""),
    Token.Keyword.Constant: ("#8a6d2f", ""),
    Token.Operator.Word: ("#b5541c", ""),
    Token.Name.Builtin: ("#1f6fb2", ""),
    Token.Name.Function: ("#2a7d62", ""),
    Token.Name.Class: ("#2a7d62", "b"),
    Token.Name.Decorator: ("#7a4fa8", ""),
    Token.Literal.String: ("#3c7a3f", ""),
    Token.Literal.Number: ("#8a6d2f", ""),
    Token.Operator: ("#5c5c5c", ""),
}


def _make(color: str, style: str) -> QTextCharFormat:
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if "i" in style:
        f.setFontItalic(True)
    if "b" in style:
        f.setFontWeight(QFont.Weight.Bold)
    return f


_FORMATS = {k: _make(*v) for k, v in _DARK_COLORS.items()}


def set_theme_mode(mode: str) -> None:
    global _FORMATS
    palette = _LIGHT_COLORS if mode == "light" else _DARK_COLORS
    _FORMATS = {k: _make(*v) for k, v in palette.items()}


class PygmentsHighlighter(QSyntaxHighlighter):
    """Per-line highlighting (no cross-line state) - good enough for v0.1."""

    def __init__(self, doc):
        super().__init__(doc)
        self.lexer = None
        self._cache: dict = {}

    def set_lexer(self, filename: str, sample: str = "") -> None:
        try:
            self.lexer = get_lexer_for_filename(filename, sample[:2000])
        except ClassNotFound:
            self.lexer = None

    def refresh_theme(self) -> None:
        self._cache.clear()
        self.rehighlight()

    def _fmt(self, tok):
        if tok in self._cache:
            return self._cache[tok]
        t, fmt = tok, None
        while t is not None:
            if t in _FORMATS:
                fmt = _FORMATS[t]
                break
            t = t.parent
        self._cache[tok] = fmt
        return fmt

    def highlightBlock(self, text: str) -> None:
        if not self.lexer or not text:
            return
        for idx, tok, val in self.lexer.get_tokens_unprocessed(text):
            fmt = self._fmt(tok)
            if fmt:
                self.setFormat(idx, len(val), fmt)
