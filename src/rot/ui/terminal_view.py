import base64
import json
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication

from rot.core.pty_session import PtySession
from rot.core.terminal_output import append_bounded
from rot.theme.tokens import TERMINAL_FONT_SIZE, T
from rot.ui import fonts

WEB = Path(__file__).resolve().parent.parent / "web"
RESTORE_NOTICE = b"\r\n[restored scrollback - new shell]\r\n"


def _css_font_stack(family: str) -> str:
    name = family.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{name}", monospace'


def _apply_theme_tokens(html: str) -> str:
    for placeholder, key in (
        ("__WINDOW_SURFACE__", "window"),
        ("__FOREGROUND__", "text"),
        ("__CURSOR__", "accent"),
        ("__SELECTION__", "selected"),
        ("__SCROLLBAR__", "button"),
    ):
        html = html.replace(placeholder, T[key])
    html = html.replace("__TERMINAL_FONT_SIZE__", str(TERMINAL_FONT_SIZE))
    html = html.replace(
        "__TERMINAL_FONT_FAMILY__", json.dumps(_css_font_stack(fonts.family("terminal")))
    )
    return html


class _Bridge(QObject):
    output = Signal(str)  # base64 bytes -> JS
    inputReceived = Signal(str)  # keystrokes <- JS
    linkActivated = Signal(str)  # link text <- JS
    selectionChanged = Signal(str)
    resized = Signal(int, int)
    ready = Signal()

    @Slot(str)
    def sendInput(self, data: str) -> None:
        self.inputReceived.emit(data)

    @Slot(str)
    def openLink(self, text: str) -> None:
        self.linkActivated.emit(text)

    @Slot(str)
    def notifySelection(self, text: str) -> None:
        self.selectionChanged.emit(text)

    @Slot(int, int)
    def resizeTerm(self, cols: int, rows: int) -> None:
        self.resized.emit(cols, rows)

    @Slot()
    def viewReady(self) -> None:
        self.ready.emit()


class TerminalView(QWebEngineView):
    """xterm.js attached to a PtySession. Many views can share one session."""

    resized = Signal(int, int)
    truncated = Signal()
    linkActivated = Signal(str)
    searchResults = Signal(int)

    def __init__(self, session: PtySession, parent=None):
        super().__init__(parent)
        self.session = session
        self._ready = False
        self._font_choice = fonts.choice("terminal")
        self._font_size = TERMINAL_FONT_SIZE
        self._line_height = 1.0
        self._cursor_style = "bar"
        self._scrollback = 10_000
        self._copy_on_select = False
        self._pending_output = bytearray()
        self._flush_timer = QTimer(self)
        self._flush_timer.setSingleShot(True)
        self._flush_timer.setInterval(16)
        self._flush_timer.timeout.connect(self._flush_output)
        self.page().setBackgroundColor(QColor(T["window"]))
        settings = self.settings()
        settings.setAttribute(
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False
        )
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, False)
        self.bridge = _Bridge(self)
        self.channel = QWebChannel(self)
        self.channel.registerObject("bridge", self.bridge)
        self.page().setWebChannel(self.channel)
        self.bridge.inputReceived.connect(session.write_text)
        self.bridge.linkActivated.connect(self.linkActivated)
        self.bridge.resized.connect(self.resized)
        self.bridge.ready.connect(self._on_ready)
        self.bridge.selectionChanged.connect(self._on_selection)
        session.output.connect(self._on_output)
        html_path = WEB / "terminal.html"
        html = _apply_theme_tokens(html_path.read_text(encoding="utf-8"))
        resource = QFile(":/qtwebchannel/qwebchannel.js")
        if not resource.open(QIODevice.OpenModeFlag.ReadOnly):
            raise RuntimeError("Qt WebChannel JavaScript resource is unavailable")
        qwebchannel_js = bytes(resource.readAll()).decode("utf-8")
        resource.close()
        html = html.replace(
            "<!-- QWEBCHANNEL_SCRIPT -->",
            "<script>\n" + qwebchannel_js.replace("</script", "<\\/script") + "\n</script>",
        )
        self.setHtml(html, QUrl.fromLocalFile(str(html_path)))

    def _emit(self, data: bytes) -> None:
        if data:
            self.bridge.output.emit(base64.b64encode(data).decode("ascii"))

    def _flush_output(self) -> None:
        if self._ready and self._pending_output:
            payload = bytes(self._pending_output)
            self._pending_output.clear()
            self._emit(payload)

    def _on_ready(self) -> None:
        self._ready = True
        self.refresh_theme()
        self._apply_font()
        self._apply_display_options()
        preamble = getattr(self.session, "restore_scrollback", b"")
        if preamble:
            self._emit(bytes(preamble) + RESTORE_NOTICE)
        if self.session.buffer:
            self._emit(bytes(self.session.buffer))  # replay bounded scrollback
        self._pending_output.clear()  # scrollback already includes pre-ready output
        self._flush_timer.stop()

    def set_font_choice(self, selected: fonts.FontChoice) -> None:
        self._font_choice = selected
        if self._ready:
            self._apply_font()

    def set_font_size(self, size: float) -> None:
        self._font_size = size
        if self._ready:
            self._apply_font()

    def _apply_font(self) -> None:
        stack = _css_font_stack(self._font_choice.family)
        weight = fonts.weight(self._font_choice)
        self.page().runJavaScript(
            f"if (window.term) {{ term.options.fontFamily = {json.dumps(stack)};"
            f" term.options.fontWeight = {weight};"
            f" term.options.fontSize = {float(self._font_size)};"
            " window.doFit && window.doFit(); }"
        )

    def set_display_options(
        self,
        cursor_style: str = "bar",
        scrollback: int = 10_000,
        line_height: float = 1.0,
        copy_on_select: bool = False,
    ) -> None:
        self._cursor_style = cursor_style
        self._scrollback = scrollback
        self._line_height = line_height
        self._copy_on_select = copy_on_select
        if self._ready:
            self._apply_display_options()

    def _apply_display_options(self) -> None:
        self.page().runJavaScript(
            "if (window.term) {"
            f" term.options.cursorStyle = {json.dumps(self._cursor_style)};"
            f" term.options.scrollback = {int(self._scrollback)};"
            f" term.options.lineHeight = {float(self._line_height)};"
            " window.doFit && window.doFit(); }"
        )

    def _on_selection(self, text: str) -> None:
        if self._copy_on_select and text:
            QApplication.clipboard().setText(text)

    def refresh_theme(self) -> None:
        background = T["window"]
        self.page().setBackgroundColor(QColor(background))
        if not self._ready:
            return
        theme = {
            "background": background,
            "foreground": T["text"],
            "cursor": T["accent"],
            "selectionBackground": T["selected"],
        }
        self.page().runJavaScript(
            f"if (window.term) {{ term.options.theme = {json.dumps(theme)}; }}"
            f" document.documentElement.style.background = {json.dumps(background)};"
            f" document.body.style.background = {json.dumps(background)};"
        )

    def _on_output(self, data: bytes) -> None:
        if not self._ready:
            return  # session.buffer is replayed once the renderer is ready
        if append_bounded(self._pending_output, data):
            self.truncated.emit()
        if not self._flush_timer.isActive():
            self._flush_timer.start()

    def search(self, query: str, backwards: bool = False) -> None:
        flag = "true" if backwards else "false"
        self.page().runJavaScript(
            f"searchBuffer({json.dumps(query)}, {flag})", self.searchResults.emit
        )

    def search_next(self, backwards: bool = False) -> None:
        flag = "true" if backwards else "false"
        self.page().runJavaScript(f"searchNext({flag})", self.searchResults.emit)

    def refit(self) -> None:
        self.page().runJavaScript("window.doFit && window.doFit()")

    def get_selection(self, cb) -> None:
        self.page().runJavaScript("term.getSelection()", cb)

    def get_text(self, cb) -> None:
        self.page().runJavaScript("getText()", cb)

    def clear_screen(self) -> None:
        self.page().runJavaScript("term.clear()")

    def dispose(self) -> None:
        self._flush_timer.stop()
        self._pending_output.clear()
        try:
            self.session.output.disconnect(self._on_output)
        except (RuntimeError, TypeError):
            pass
