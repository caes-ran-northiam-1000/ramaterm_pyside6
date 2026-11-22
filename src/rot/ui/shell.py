import sys

from PySide6.QtCore import QEasingCurve, Qt, QVariantAnimation, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from rot.theme import active_theme
from rot.ui.icons import icon, tint
from rot.ui.settings_page import SettingsPage

FULL_WIDTH = 360
RETRACT_RATIO = 0.85                                # retracts 85% (within 80-90%)
MIN_WIDTH = int(FULL_WIDTH * (1 - RETRACT_RATIO))   # ~54 px left visible
MAX_WIDTH = 560
EXPANDED_MIN = 220                                  # smallest width kept when dragging back open
COLLAPSE_AT = MIN_WIDTH + 40                        # below this a drag counts as collapsed
HEADER_HEIGHT = 56
ANIM_MS = 280


class Drawer(QFrame):
    """Animated drawer holding the toggle, the hosted file tree and settings entry."""

    def __init__(self):
        super().__init__()
        self.setObjectName("drawer")
        self.setMinimumWidth(MIN_WIDTH)
        self.setMaximumWidth(MAX_WIDTH)

        self.toggle_btn = QToolButton(self)
        self.toggle_btn.setObjectName("toggle")
        tint(self.toggle_btn, "panel")
        self.toggle_btn.setIconSize(self.toggle_btn.iconSize() * 1.0)
        self.toggle_btn.setFixedSize(36, 36)
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.setToolTip("Toggle sidebar (⌘B)")
        self.toggle_btn.setAccessibleName("Toggle sidebar")

        self.body = QWidget(self)
        self.body.setObjectName("drawerBody")

        # ---- "Settings & more" pinned to the bottom ----
        self.settings_btn = QPushButton(self)
        self.settings_btn.setObjectName("settings")
        self.settings_btn.setFixedHeight(40)
        self.settings_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_btn.setToolTip("Settings & more")

        self.settings_icon = QLabel(self.settings_btn)
        self.settings_icon.setPixmap(icon("settings", size=20).pixmap(20, 20))
        self.settings_icon.setGeometry(5, 8, 24, 24)
        self.settings_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.settings_text = QLabel("Settings & more", self.settings_btn)
        self.settings_text.setObjectName("settingsText")
        self.settings_text.setGeometry(40, 0, 220, 40)
        self.settings_text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.text_fx = QGraphicsOpacityEffect(self.settings_text)
        self.settings_text.setGraphicsEffect(self.text_fx)

    def refresh_theme(self) -> None:
        self.settings_icon.setPixmap(icon("settings", size=20).pixmap(20, 20))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Centered when retracted, right-aligned when expanded
        cx = max(MIN_WIDTH // 2, self.width() - 34)
        self.toggle_btn.move(cx - 18, 14)
        self.body.setGeometry(0, 52, self.width(), max(0, self.height() - 104))

        # Settings button pinned to the bottom, stretches with the drawer
        self.settings_btn.setGeometry(10, self.height() - 50, max(34, self.width() - 20), 40)

        # Label fades in/out with the drawer width instead of popping
        fade = (self.width() - 180) / 120
        self.text_fx.setOpacity(min(1.0, max(0.0, fade)))


class MainWindow(QMainWindow):
    settingsShown = Signal()
    workspaceShown = Signal()
    themeRequested = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Rama Open Terminal")
        self.resize(1100, 700)
        self.setMinimumSize(600, 400)

        self.expanded = True

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.shell_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.shell_splitter.setObjectName("shellSplitter")
        self.shell_splitter.setChildrenCollapsible(False)
        self.shell_splitter.setHandleWidth(6)
        root.addWidget(self.shell_splitter)

        self.drawer = Drawer()
        self.shell_splitter.addWidget(self.drawer)

        self.right = QWidget()
        right_layout = QVBoxLayout(self.right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self.header = QFrame()
        self.header.setObjectName("header")
        self.header.setFixedHeight(HEADER_HEIGHT)
        self.header_layout = QHBoxLayout(self.header)
        self.header_layout.setContentsMargins(12, 10, 12, 10)
        self.header_layout.setSpacing(4)

        self.back_btn = QPushButton("‹  Back")
        self.back_btn.setObjectName("back")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.hide()
        self.page_title = QLabel("Appearance")
        self.page_title.setObjectName("pageTitle")
        self.page_title.hide()
        self.header_layout.addWidget(self.back_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self.header_layout.addWidget(self.page_title, 0, Qt.AlignmentFlag.AlignVCenter)
        self.header_layout.addStretch(1)

        self.main_panel = QFrame()
        self.main_panel.setObjectName("main")
        self.settings_page = SettingsPage()
        self.settings_page.themeChosen.connect(self.themeRequested)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.main_panel)
        self.stack.addWidget(self.settings_page)

        right_layout.addWidget(self.header)
        right_layout.addWidget(self.stack, 1)
        self.shell_splitter.addWidget(self.right)
        self.shell_splitter.setStretchFactor(0, 0)
        self.shell_splitter.setStretchFactor(1, 1)
        self.shell_splitter.setSizes([FULL_WIDTH, 740])
        self.shell_splitter.splitterMoved.connect(self._drawer_dragged)
        self._expanded_width = FULL_WIDTH

        self.anim = QVariantAnimation(self)
        self.anim.setDuration(ANIM_MS)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(lambda value: self._set_drawer_width(int(value)))

        self.drawer.toggle_btn.clicked.connect(self.toggle)
        self.drawer.settings_btn.clicked.connect(self.open_settings)
        self.back_btn.clicked.connect(self.close_settings)

    def toggle(self):
        self.expanded = not self.expanded
        self.anim.stop()
        start = self.drawer.width()
        end = self._expanded_width if self.expanded else MIN_WIDTH
        # Shorter duration when interrupted mid-way, so speed feels consistent
        distance = abs(end - start) / max(1, FULL_WIDTH - MIN_WIDTH)
        self.anim.setDuration(int(ANIM_MS * max(0.35, distance)))
        self.anim.setStartValue(start)
        self.anim.setEndValue(end)
        self.anim.start()
        self.drawer_state_changed()

    def _set_drawer_width(self, width: int) -> None:
        sizes = self.shell_splitter.sizes()
        total = sum(sizes)
        if total <= 0:
            return
        width = max(MIN_WIDTH, min(width, MAX_WIDTH))
        self.shell_splitter.setSizes([width, max(1, total - width)])

    def _drawer_dragged(self, _pos: int, _index: int) -> None:
        width = self.drawer.width()
        expanded = width > COLLAPSE_AT
        if expanded:
            self._expanded_width = max(EXPANDED_MIN, width)
        if expanded != self.expanded:
            self.expanded = expanded
            self.drawer_state_changed()

    @property
    def expanded_width(self) -> int:
        return self._expanded_width

    def set_drawer_state(self, width: int, expanded: bool) -> None:
        """Restore a saved drawer width and collapsed state without animation."""
        self.anim.stop()
        self._expanded_width = max(EXPANDED_MIN, min(MAX_WIDTH, width))
        self.expanded = expanded
        target = self._expanded_width if expanded else MIN_WIDTH
        total = sum(self.shell_splitter.sizes())
        if total <= 0:
            total = max(900, target + 500)
        self.shell_splitter.setSizes([target, max(1, total - target)])
        self.drawer_state_changed()

    def drawer_state_changed(self) -> None:
        """Hook for subclasses that host content inside the drawer."""

    def open_settings(self) -> None:
        if self.stack.currentWidget() is self.settings_page:
            return
        self.settings_page.set_active(active_theme())
        self.stack.setCurrentWidget(self.settings_page)
        self.page_title.show()
        self.back_btn.show()
        self.settingsShown.emit()

    def close_settings(self) -> None:
        self.stack.setCurrentWidget(self.main_panel)
        self.page_title.hide()
        self.back_btn.hide()
        self.workspaceShown.emit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    from rot.theme.service import ThemeService

    ThemeService().apply(app)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
