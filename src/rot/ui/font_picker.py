from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from rot.ui import fonts

PREVIEW_TEXT = "The quick brown fox jumps over the lazy dog\n0123456789 {} [] () — !?"


class FontPickerDialog(QDialog):
    """Shell-styled family and face chooser backed by the installed fonts."""

    def __init__(
        self,
        area: str,
        parent: QWidget | None = None,
        initial: fonts.FontChoice | None = None,
        title: str | None = None,
    ):
        super().__init__(parent)
        self.area = area
        heading_text = title or f"{fonts.LABELS[area]} Font"
        self.setObjectName("fontPickerDialog")
        self.setWindowTitle(heading_text)
        self.setModal(True)
        self.setMinimumSize(680, 480)
        self.resize(760, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(10)

        heading = QLabel(heading_text)
        heading.setObjectName("sectionTitle")
        subtitle = QLabel("Pick any installed family and face variant, then apply.")
        subtitle.setObjectName("sectionSub")
        layout.addWidget(heading)
        layout.addWidget(subtitle)
        layout.addSpacing(6)

        self.search = QLineEdit()
        self.search.setObjectName("fontSearch")
        self.search.setPlaceholderText("Search families…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter_families)
        layout.addWidget(self.search)

        body = QHBoxLayout()
        body.setSpacing(16)

        family_column = QVBoxLayout()
        family_column.setSpacing(6)
        family_label = QLabel("FAMILY")
        family_label.setObjectName("sectionLabel")
        self.family_list = QListWidget()
        self.family_list.setObjectName("fontFamilyList")
        self.family_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.family_list.setUniformItemSizes(True)
        self.family_list.currentItemChanged.connect(self._family_changed)
        family_column.addWidget(family_label)
        family_column.addWidget(self.family_list, 1)
        body.addLayout(family_column, 3)

        face_column = QVBoxLayout()
        face_column.setSpacing(6)
        face_label = QLabel("FACE")
        face_label.setObjectName("sectionLabel")
        self.style_list = QListWidget()
        self.style_list.setObjectName("fontStyleList")
        self.style_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.style_list.currentItemChanged.connect(self._refresh_preview)
        self.style_list.itemDoubleClicked.connect(lambda *_: self.accept())
        face_column.addWidget(face_label)
        face_column.addWidget(self.style_list, 1)

        preview_frame = QFrame()
        preview_frame.setObjectName("fontPreview")
        preview_layout = QVBoxLayout(preview_frame)
        preview_layout.setContentsMargins(16, 14, 16, 14)
        self.preview = QLabel(PREVIEW_TEXT)
        self.preview.setObjectName("fontPreviewText")
        self.preview.setWordWrap(True)
        self.preview.setMinimumHeight(96)
        preview_layout.addWidget(self.preview)
        face_column.addWidget(preview_frame)
        body.addLayout(face_column, 2)

        layout.addLayout(body, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.summary = QLabel()
        self.summary.setObjectName("sectionSub")
        footer.addWidget(self.summary, 1)
        cancel = QPushButton("Cancel")
        cancel.setObjectName("back")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.apply_button = QPushButton("Apply")
        self.apply_button.setObjectName("fontApply")
        self.apply_button.setDefault(True)
        self.apply_button.clicked.connect(self.accept)
        footer.addWidget(cancel)
        footer.addWidget(self.apply_button)
        layout.addLayout(footer)

        self._populate_families(initial or fonts.choice(area))

    @classmethod
    def choose(
        cls,
        area: str,
        parent: QWidget | None = None,
        initial: fonts.FontChoice | None = None,
        title: str | None = None,
    ) -> fonts.FontChoice | None:
        dialog = cls(area, parent, initial, title)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.selected_choice()
        return None

    def _populate_families(self, initial: fonts.FontChoice) -> None:
        self.family_list.blockSignals(True)
        for family in fonts.available_families():
            self.family_list.addItem(self._family_item(family))
        self.family_list.blockSignals(False)

        family = initial.family if initial.family in fonts.available_families() else ""
        target = next(
            (
                row
                for row in range(self.family_list.count())
                if self.family_list.item(row).data(Qt.ItemDataRole.UserRole) == family
            ),
            0,
        )
        self.family_list.setCurrentRow(target)
        item = self.family_list.currentItem()
        if item is not None:
            self.family_list.scrollToItem(item, QListWidget.ScrollHint.PositionAtCenter)
        self._populate_styles(initial.style)

    def _family_item(self, family: str):
        item = QListWidgetItem(fonts.display_name(family))
        item.setData(Qt.ItemDataRole.UserRole, family)
        item.setFont(fonts.font(fonts.FontChoice(family), 13))
        item.setSizeHint(QSize(0, 34))
        item.setToolTip(family)
        return item

    def _current_family(self) -> str:
        item = self.family_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else ""

    def _family_changed(self, *_args) -> None:
        self._populate_styles("")
        if self.style_list.count():
            self.style_list.setCurrentRow(0)

    def _populate_styles(self, preferred: str) -> None:
        family = self._current_family()
        self.style_list.blockSignals(True)
        self.style_list.clear()
        for style in fonts.styles(family):
            item = QListWidgetItem(style or "Regular")
            item.setData(Qt.ItemDataRole.UserRole, style)
            item.setFont(fonts.font(fonts.FontChoice(family, style), 12))
            item.setSizeHint(QSize(0, 32))
            self.style_list.addItem(item)
        self.style_list.blockSignals(False)
        rows = [
            row
            for row in range(self.style_list.count())
            if self.style_list.item(row).data(Qt.ItemDataRole.UserRole) == preferred
        ]
        if rows:
            self.style_list.setCurrentRow(rows[0])
        self._refresh_preview()

    def _filter_families(self, text: str) -> None:
        needle = text.strip().casefold()
        current = self.family_list.currentRow()
        first_visible = -1
        current_visible = False
        for row in range(self.family_list.count()):
            item = self.family_list.item(row)
            visible = needle in item.text().casefold() or needle in str(
                item.data(Qt.ItemDataRole.UserRole)
            ).casefold()
            item.setHidden(not visible)
            if visible:
                if first_visible < 0:
                    first_visible = row
                if row == current:
                    current_visible = True
        if not current_visible and first_visible >= 0:
            self.family_list.setCurrentRow(first_visible)

    def _refresh_preview(self, *_args) -> None:
        family = self._current_family()
        style_item = self.style_list.currentItem()
        style = style_item.data(Qt.ItemDataRole.UserRole) if style_item else ""
        if not family:
            return
        selected = fonts.FontChoice(family, style)
        self.preview.setFont(fonts.font(selected, 20))
        self.summary.setText(f"{fonts.display_name(family)} · {style or 'Regular'}")

    def selected_choice(self) -> fonts.FontChoice | None:
        family = self._current_family()
        if not family:
            return None
        style_item = self.style_list.currentItem()
        style = style_item.data(Qt.ItemDataRole.UserRole) if style_item else ""
        return fonts.FontChoice(family, style)
