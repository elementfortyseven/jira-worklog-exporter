"""Date-range and project filter widget (Stage 4; project chips JWE-38)."""

from __future__ import annotations

import re

from PySide6.QtCore import (
    QDate,
    QEvent,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QSettings,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDateEdit,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLayoutItem,
    QLineEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from jwe.gui.theme import tokens
from jwe.gui.theme.tokens import Space
from jwe.i18n import DEFAULT_LANG, t

# Same pattern as config.py and search.py -- do not diverge.
_PROJECT_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]+$")

_S = "filter"

_REMOVE_ICON_SZ = 8  # logical px of the chip's remove-x glyph
_CHIP_GAP = 7  # prototype .chips gap / .pchip inner gap (styles.css)
_REMOVE_IDLE_ALPHA = 0.7  # prototype .pchip button opacity; 1.0 on hover
# Fixed chip height; app.qss uses border-radius 12px (= half) for the pill.
# Qt drops QSS radii whose sum exceeds the widget size (no rounding at all),
# so the CSS "999px" pill trick does not work and the two values must match.
_CHIP_HEIGHT = 24


def _screen_dpr() -> float:
    """Return the primary screen's device-pixel ratio, or 1.0 if unavailable."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        return 1.0
    screen = app.primaryScreen()
    return screen.devicePixelRatio() if screen is not None else 1.0


def _remove_icon(color: QColor, dpr: float = 1.0) -> QIcon:
    """Return a QPainter-drawn diagonal-x QIcon for a chip's remove button."""
    phys = max(1, round(_REMOVE_ICON_SZ * dpr))
    pm = QPixmap(phys, phys)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(color)
    pen.setWidthF(1.3)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(1.0, 1.0), QPointF(7.0, 7.0))
    p.drawLine(QPointF(7.0, 1.0), QPointF(1.0, 7.0))
    p.end()
    return QIcon(pm)


def _split_tokens(text: str) -> list[str]:
    """Return the stripped, non-empty comma-separated tokens of *text*."""
    return [tok.strip() for tok in text.split(",") if tok.strip()]


class _FlowLayout(QLayout):
    """Left-to-right layout that wraps items onto new lines.

    Port of the official Qt "Flow Layout" example (PySide6
    examples/widgets/layouts/flowlayout), reduced to a single spacing value.
    """

    def __init__(self, parent: QWidget | None = None, spacing: int = _CHIP_GAP) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        """Place (or, with *test_only*, just measure) the items; return the used height."""
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        gap = self.spacing()
        x = area.x()
        y = area.y()
        line_height = 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + gap
            if next_x - gap > area.right() + 1 and line_height > 0:
                x = area.x()
                y = y + line_height + gap
                next_x = x + hint.width() + gap
                line_height = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y() + m.bottom()


class ProjectChip(QFrame):
    """Removable pill showing one project key (JWE-38 Commit B).

    The dynamic ``invalid`` property is set when the key does not match
    ``_PROJECT_KEY_RE``; QSS turns the chip red in that case.
    """

    remove_requested = Signal(int)

    def __init__(
        self,
        key: str,
        index: int,
        lang: str = DEFAULT_LANG,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("projectChip")
        self._key = key
        self._index = index
        self._invalid = _PROJECT_KEY_RE.match(key) is None
        self.setProperty("invalid", self._invalid)
        self.setFixedHeight(_CHIP_HEIGHT)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 4, 9, 4)
        layout.setSpacing(_CHIP_GAP)

        self.label = QLabel(key)
        self.label.setObjectName("projectChipLabel")

        self.remove_btn = QToolButton()
        self.remove_btn.setObjectName("projectChipRemove")
        self.remove_btn.setAutoRaise(True)
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.setIconSize(QSize(_REMOVE_ICON_SZ, _REMOVE_ICON_SZ))
        # Hover swaps the baked icon (QSS cannot change a QIcon's color);
        # same pattern as the title-bar close button.
        self.remove_btn.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.remove_btn.installEventFilter(self)
        self.remove_btn.clicked.connect(lambda: self.remove_requested.emit(self._index))

        layout.addWidget(self.label)
        layout.addWidget(self.remove_btn)

        self._apply_remove_icon(hover=False)
        self.retranslate_ui(lang)

    @property
    def key(self) -> str:
        """The project key this chip shows."""
        return self._key

    @property
    def index(self) -> int:
        """Position of the key among the field's tokens."""
        return self._index

    def _apply_remove_icon(self, hover: bool) -> None:
        color = QColor(tokens.Status.ERR if self._invalid else tokens.Accent.BASE)
        if not hover:
            color.setAlphaF(_REMOVE_IDLE_ALPHA)
        self.remove_btn.setIcon(_remove_icon(color, _screen_dpr()))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.remove_btn:
            if event.type() == QEvent.Type.HoverEnter:
                self._apply_remove_icon(hover=True)
            elif event.type() == QEvent.Type.HoverLeave:
                self._apply_remove_icon(hover=False)
        return super().eventFilter(watched, event)

    def retranslate_ui(self, lang: str) -> None:
        """Update the remove button's tooltip and accessible name for *lang*."""
        tip = t("filter.chip.remove", lang, project=self._key)
        self.remove_btn.setToolTip(tip)
        self.remove_btn.setAccessibleName(tip)


class ProjectChipsInput(QWidget):
    """Chip view over the comma-separated project-keys field (JWE-38 Commit B).

    *field* stays the single source of truth: chips are rebuilt from its text
    on every ``textChanged``, and committing or removing a chip only ever
    rewrites ``field.setText(...)``. Keys are not normalized (no upper-casing),
    so validation behaves exactly as before.
    """

    def __init__(self, field: QLineEdit, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("projectChipsInput")
        self._field = field
        self._lang = DEFAULT_LANG
        self._chips: list[ProjectChip] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.entry = QLineEdit()
        self.entry.setObjectName("projectEntry")
        layout.addWidget(self.entry)

        self.chips_box = QWidget()
        self.chips_box.setObjectName("projectChips")
        self._flow = _FlowLayout(self.chips_box)
        layout.addWidget(self.chips_box)

        self._field.textChanged.connect(lambda _: self._rebuild_chips())
        # editingFinished covers both Enter and focus loss (blur).
        self.entry.editingFinished.connect(self._commit_entry)
        self.entry.textEdited.connect(self._on_entry_edited)

        self._rebuild_chips()
        self.retranslate_ui(DEFAULT_LANG)

    def chips(self) -> list[ProjectChip]:
        """Return the chips currently shown, in field order."""
        return list(self._chips)

    # ------------------------------------------------------------------
    # Entry -> field
    # ------------------------------------------------------------------

    def _on_entry_edited(self, text: str) -> None:
        """Commit every part before the last comma; keep the remainder in the entry."""
        if "," not in text:
            return
        *complete, rest = text.split(",")
        self._commit_parts(complete)
        self.entry.setText(rest.lstrip())

    def _commit_entry(self) -> None:
        """Commit whatever is in the entry (Enter or blur), then clear it."""
        text = self.entry.text()
        if not text.strip():
            self.entry.clear()
            return
        self._commit_parts(text.split(","))
        self.entry.clear()

    def _commit_parts(self, parts: list[str]) -> None:
        """Append new, non-empty, not-yet-present keys to the field."""
        keys = _split_tokens(self._field.text())
        added = False
        for part in parts:
            key = part.strip()
            if key and key not in keys:
                keys.append(key)
                added = True
        if added:
            self._field.setText(", ".join(keys))

    def _on_remove_requested(self, index: int) -> None:
        keys = _split_tokens(self._field.text())
        if 0 <= index < len(keys):
            del keys[index]
            self._field.setText(", ".join(keys))

    # ------------------------------------------------------------------
    # Field -> chips
    # ------------------------------------------------------------------

    def _rebuild_chips(self) -> None:
        """Re-render one chip per key in the field.

        Old chips are released with deleteLater(): a removal arrives from the
        chip's own clicked signal, so deleting it synchronously would destroy
        the sender mid-emit.
        """
        for chip in self._chips:
            self._flow.removeWidget(chip)
            chip.hide()
            chip.deleteLater()
        self._chips = []
        for i, key in enumerate(_split_tokens(self._field.text())):
            chip = ProjectChip(key, i, self._lang)
            chip.remove_requested.connect(self._on_remove_requested)
            self._flow.addWidget(chip)
            self._chips.append(chip)
        self.chips_box.setVisible(bool(self._chips))

    # ------------------------------------------------------------------
    # i18n
    # ------------------------------------------------------------------

    def retranslate_ui(self, lang: str) -> None:
        """Update the entry placeholder and chip tooltips for *lang*."""
        self._lang = lang
        self.entry.setPlaceholderText(t("filter.project_keys.placeholder", lang))
        for chip in self._chips:
            chip.retranslate_ui(lang)


class FilterWidget(QWidget):
    """Date range, project key filter, and export scope configuration."""

    validation_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(Space.SECTION_GAP)

        today = QDate.currentDate()
        first_of_month = QDate(today.year(), today.month(), 1)
        last_of_month = first_of_month.addMonths(1).addDays(-1)

        # Left column: From / To. FieldsStayAtSizeHint keeps the date edits at
        # their natural width so the calendar dropdown stays next to the field
        # instead of stretching to the window edge.
        date_form = QFormLayout()
        date_form.setContentsMargins(0, 0, 0, 0)
        date_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)

        self.from_date = QDateEdit(first_of_month)
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("yyyy-MM-dd")
        self._lbl_from = QLabel()
        date_form.addRow(self._lbl_from, self.from_date)

        self.to_date = QDateEdit(last_of_month)
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("yyyy-MM-dd")
        self._lbl_to = QLabel()
        date_form.addRow(self._lbl_to, self.to_date)

        # Right column: Projects -- the chip input fills the remaining width.
        # project_keys_field stays the single source of truth for the keys
        # (validation, settings, get_project_keys); it is kept hidden and
        # ProjectChipsInput is its visible view (JWE-38 Commit B).
        project_form = QFormLayout()
        project_form.setContentsMargins(0, 0, 0, 0)

        self.project_keys_field = QLineEdit(self)
        self.project_keys_field.hide()
        self.project_chips = ProjectChipsInput(self.project_keys_field)
        self._lbl_projects = QLabel()
        project_form.addRow(self._lbl_projects, self.project_chips)

        layout.addLayout(date_form)
        layout.addLayout(project_form, 1)

        self.from_date.dateChanged.connect(lambda _: self._on_field_changed())
        self.to_date.dateChanged.connect(lambda _: self._on_field_changed())
        self.project_keys_field.textChanged.connect(lambda _: self._on_field_changed())

        self.retranslate_ui(DEFAULT_LANG)

    # ------------------------------------------------------------------
    # Field-change dispatcher
    # ------------------------------------------------------------------

    def _on_field_changed(self) -> None:
        """Update invalid styling first, then notify listeners.

        Keeping _update_invalid_state before validation_changed.emit() means
        external listeners already see the updated [invalid] property.
        setProperty/unpolish/polish do not emit dateChanged or textChanged,
        so there is no signal loop.
        """
        self._update_invalid_state()
        self.validation_changed.emit()

    def _update_invalid_state(self) -> None:
        """Set [invalid] on date and project-key fields; guard avoids spurious re-polish."""
        date_inv = self.from_date.date() > self.to_date.date()
        for widget in (self.from_date, self.to_date):
            if widget.property("invalid") != date_inv:
                widget.setProperty("invalid", date_inv)
                widget.style().unpolish(widget)
                widget.style().polish(widget)

        raw = self.project_keys_field.text().strip()
        proj_inv = bool(raw) and not all(
            _PROJECT_KEY_RE.match(tok.strip()) for tok in raw.split(",")
        )
        field = self.project_keys_field
        if field.property("invalid") != proj_inv:
            field.setProperty("invalid", proj_inv)
            field.style().unpolish(field)
            field.style().polish(field)

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def is_valid(self) -> bool:
        """Return True when date range is non-inverted and every project key is well-formed."""
        if self.from_date.date() > self.to_date.date():
            return False
        raw = self.project_keys_field.text().strip()
        if not raw:
            return True
        return all(_PROJECT_KEY_RE.match(token.strip()) for token in raw.split(","))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_project_keys(self) -> list[str]:
        """Return the parsed list of project keys; empty list when field is blank."""
        raw = self.project_keys_field.text().strip()
        if not raw:
            return []
        return [tok.strip() for tok in raw.split(",") if tok.strip()]

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def save_settings(self, settings: QSettings) -> None:
        """Persist project_keys only; dates are session-specific and not saved."""
        settings.setValue(f"{_S}/project_keys", self.project_keys_field.text())

    def load_settings(self, settings: QSettings) -> None:
        self.project_keys_field.setText(str(settings.value(f"{_S}/project_keys", "")))

    # ------------------------------------------------------------------
    # i18n
    # ------------------------------------------------------------------

    def retranslate_ui(self, lang: str) -> None:
        """Update all translatable strings for *lang*."""
        self._lbl_from.setText(t("filter.label.from", lang))
        self._lbl_to.setText(t("filter.label.to", lang))
        self._lbl_projects.setText(t("filter.label.projects", lang))
        self.project_keys_field.setPlaceholderText(t("filter.project_keys.placeholder", lang))
        self.project_chips.retranslate_ui(lang)
