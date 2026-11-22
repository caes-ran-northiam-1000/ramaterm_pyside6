"""Floating search cards shown over the workspace."""
from __future__ import annotations

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from rot.ui.icons import tint

ANIM_MS = 180


class SearchPopover(QFrame):
    """Rounded card that fades and slides when opened or closed."""

    closed = Signal()

    def __init__(self, title: str, body: QWidget, parent=None):
        super().__init__(parent)
        self.setObjectName("searchPopup")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._group = QParallelAnimationGroup(self)
        self._opacity_anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._pos_anim = QPropertyAnimation(self, b"pos", self)
        for animation in (self._opacity_anim, self._pos_anim):
            animation.setDuration(ANIM_MS)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._group.addAnimation(animation)
        self._group.finished.connect(self._finished)
        self._on_finished = None

        header = QWidget()
        header.setObjectName("searchPopupHeader")
        header_row = QHBoxLayout(header)
        header_row.setContentsMargins(14, 8, 8, 0)
        header_row.setSpacing(6)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("searchPopupTitle")
        header_row.addWidget(self.title_label)
        header_row.addStretch(1)
        self.close_button = QToolButton()
        self.close_button.setObjectName("explorerAction")
        self.close_button.setFixedSize(22, 22)
        self.close_button.setIconSize(QSize(16, 16))
        tint(self.close_button, "close", 16)
        self.close_button.setToolTip("Close (Esc)")
        self.close_button.setAccessibleName("Close search")
        self.close_button.clicked.connect(self.request_close)
        header_row.addWidget(self.close_button)

        body.setObjectName("searchPopupBody")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(header)
        layout.addWidget(body, 1)

        self._escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._escape.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._escape.activated.connect(self.request_close)
        self.hide()

    def request_close(self) -> None:
        self.closed.emit()

    def show_animated(self) -> None:
        self._group.stop()
        self._on_finished = None
        self._effect.setOpacity(0.0)
        self.raise_()
        self.show()
        target = self.pos()
        self._pos_anim.setStartValue(target - QPoint(0, 8))
        self._pos_anim.setEndValue(target)
        self._opacity_anim.setStartValue(0.0)
        self._opacity_anim.setEndValue(1.0)
        self._group.start()

    def hide_animated(self, on_hidden=None) -> None:
        self._group.stop()
        if not self.isVisible():
            self.hide()
            if on_hidden is not None:
                on_hidden()
            return
        self._on_finished = on_hidden
        self._pos_anim.setStartValue(self.pos())
        self._pos_anim.setEndValue(self.pos() - QPoint(0, 8))
        self._opacity_anim.setStartValue(self._effect.opacity())
        self._opacity_anim.setEndValue(0.0)
        self._group.start()

    def _finished(self) -> None:
        if self._effect.opacity() > 0.01:
            return
        self.hide()
        self._effect.setOpacity(1.0)
        callback, self._on_finished = self._on_finished, None
        if callback is not None:
            callback()

    def is_running(self) -> bool:
        return self._group.state() == QAbstractAnimation.State.Running


class FileSearchPopup(SearchPopover):
    changed = Signal(str, bool, bool, bool)
    openRequested = Signal()
    stepRequested = Signal(int)

    def __init__(self, parent=None):
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(8)

        self.query = QLineEdit()
        self.query.setObjectName("searchPopupInput")
        self.query.setPlaceholderText("Search files by name or path…")
        self.query.setClearButtonEnabled(True)
        self.case_toggle = _option("Aa", "Match case")
        self.word_toggle = _option("ab", "Whole word")
        self.regex_toggle = _option(".*", "Regular expression")
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(self.query, 1)
        for option in (self.case_toggle, self.word_toggle, self.regex_toggle):
            row.addWidget(option)
        hint = QLabel(
            "Matches appear in the file drawer. Enter opens the first one."
        )
        hint.setObjectName("searchPopupHint")
        hint.setWordWrap(True)
        layout.addLayout(row)
        layout.addWidget(hint)

        super().__init__("Search", body, parent)
        self.query.textChanged.connect(lambda _text: self._emit())
        self.query.returnPressed.connect(self.openRequested.emit)
        self.query.installEventFilter(self)
        for option in (self.case_toggle, self.word_toggle, self.regex_toggle):
            option.toggled.connect(lambda _checked: self._emit())

    def focus_query(self) -> None:
        self.query.setFocus()
        self.query.selectAll()

    def _emit(self) -> None:
        self.changed.emit(
            self.query.text(),
            self.case_toggle.isChecked(),
            self.word_toggle.isChecked(),
            self.regex_toggle.isChecked(),
        )

    def eventFilter(self, watched, event) -> bool:
        if watched is self.query and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Down:
                self.stepRequested.emit(1)
                return True
            if event.key() == Qt.Key.Key_Up:
                self.stepRequested.emit(-1)
                return True
        return super().eventFilter(watched, event)


def _option(label: str, accessible: str) -> QToolButton:
    button = QToolButton()
    button.setObjectName("findOption")
    button.setText(label)
    button.setCheckable(True)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setToolTip(accessible)
    button.setAccessibleName(accessible)
    return button
