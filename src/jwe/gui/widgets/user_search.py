"""User search and selection shuttle widget (Stage 3; restyled JWE-38 Commit A)."""

from __future__ import annotations

import logging
from collections.abc import Callable

from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFontMetricsF, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from jwe.api.user import User
from jwe.gui.theme import tokens
from jwe.gui.workers.user_search import UserSearchWorker
from jwe.i18n import DEFAULT_LANG, t

logger = logging.getLogger(__name__)

# Custom item-data roles (account_id keeps Qt.ItemDataRole.UserRole for compat).
_NAME_ROLE = Qt.ItemDataRole.UserRole + 1
_EMAIL_ROLE = Qt.ItemDataRole.UserRole + 2
_INITIALS_ROLE = Qt.ItemDataRole.UserRole + 3

_ROW_HEIGHT = 52
_AVATAR_SZ = 30  # logical px
_SEARCH_ICON_SZ = 14  # logical px

# Row-hover / selected-row visuals mirror existing app.qss literals so the
# delegate does not introduce new rgba values (JWE-38 constraint):
#   hover    -> app.qss QPushButton background rgba(126,166,206,0.04)
#   selected bg -> app.qss QListWidget::item:selected rgba(34,211,238,0.12)
#   selected border -> app.qss #sectionIcon border rgba(34,211,238,0.22)
_ROW_HOVER_BG = QColor(126, 166, 206, 10)
_ROW_SELECTED_BG = QColor(34, 211, 238, 31)
_ROW_SELECTED_BORDER = QColor(34, 211, 238, 56)


def _screen_dpr() -> float:
    """Return the primary screen's device-pixel ratio, or 1.0 if unavailable."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        return 1.0
    screen = app.primaryScreen()
    return screen.devicePixelRatio() if screen is not None else 1.0


def _initials(display_name: str) -> str:
    """Return up to two uppercase initials from *display_name*."""
    parts = [p for p in display_name.strip().split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][0].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def _avatar_pixmap(initials: str, dpr: float = 1.0) -> QPixmap:
    """Paint an accent-gradient avatar circle with *initials* onto a QPixmap."""
    phys = max(1, round(_AVATAR_SZ * dpr))
    pm = QPixmap(phys, phys)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(0, 0, _AVATAR_SZ, _AVATAR_SZ)

    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor(tokens.Accent.BASE))
    grad.setColorAt(1.0, QColor(tokens.Accent.DEEP))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(grad)
    p.drawEllipse(rect)

    p.setPen(QColor(tokens.Accent.INK))
    font = p.font()
    font.setPointSizeF(10.0)
    font.setBold(True)
    p.setFont(font)
    p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), initials)

    p.end()
    return pm


def _search_icon(color: QColor, dpr: float = 1.0) -> QIcon:
    """Return a QPainter-drawn magnifying-glass QIcon."""
    phys = max(1, round(_SEARCH_ICON_SZ * dpr))
    pm = QPixmap(phys, phys)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(color)
    pen.setWidthF(1.3)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QRectF(0.5, 0.5, 8.5, 8.5))
    p.drawLine(QPointF(8.7, 8.7), QPointF(13.0, 13.0))
    p.end()
    return QIcon(pm)


class UserRowDelegate(QStyledItemDelegate):
    """Paints a user row: avatar-initial circle, name, muted email.

    Hover/selected backgrounds are painted here (driven by ``option.state``)
    rather than in QSS, per JWE-38 -- the QListWidget stylesheet rules cover
    only the list container and scrollbar.
    """

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(option.rect)

        if option.state & QStyle.StateFlag.State_Selected:
            painter.setPen(QPen(_ROW_SELECTED_BORDER, 1))
            painter.setBrush(_ROW_SELECTED_BG)
            painter.drawRoundedRect(rect.adjusted(2, 1, -2, -1), 6, 6)
        elif option.state & QStyle.StateFlag.State_MouseOver:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_ROW_HOVER_BG)
            painter.drawRoundedRect(rect.adjusted(2, 1, -2, -1), 6, 6)

        initials = str(index.data(_INITIALS_ROLE) or "?")
        name = str(index.data(_NAME_ROLE) or "")
        email = str(index.data(_EMAIL_ROLE) or "")

        avatar = _avatar_pixmap(initials, _screen_dpr())
        avatar_top = rect.top() + (rect.height() - _AVATAR_SZ) / 2
        avatar_pos = QPointF(rect.left() + 10, avatar_top)
        painter.drawPixmap(avatar_pos, avatar)

        text_left = avatar_pos.x() + _AVATAR_SZ + 10
        text_width = max(0.0, rect.right() - text_left - 10)

        name_font = painter.font()
        name_font.setBold(False)
        painter.setFont(name_font)
        name_fm = QFontMetricsF(name_font)
        name_rect = QRectF(text_left, rect.top() + rect.height() / 2 - 17, text_width, 17)
        painter.setPen(QColor(tokens.Text.PRIMARY))
        painter.drawText(
            name_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            name_fm.elidedText(name, Qt.TextElideMode.ElideRight, int(text_width)),
        )

        email_font = painter.font()
        email_font.setPointSizeF(max(8.0, email_font.pointSizeF() - 1))
        painter.setFont(email_font)
        email_fm = QFontMetricsF(email_font)
        email_rect = QRectF(text_left, rect.top() + rect.height() / 2, text_width, 17)
        painter.setPen(QColor(tokens.Text.TERTIARY))
        painter.drawText(
            email_rect,
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            email_fm.elidedText(email, Qt.TextElideMode.ElideRight, int(text_width)),
        )

        painter.restore()

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        size = super().sizeHint(option, index)
        return QSize(size.width(), _ROW_HEIGHT)


class UserSearchWidget(QWidget):
    """Search for Jira users and build the selected-users list."""

    selection_changed = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        search_fn: Callable[[str], list[User]] | None = None,
    ) -> None:
        super().__init__(parent)
        self._lang: str = DEFAULT_LANG
        self._connected: bool = search_fn is not None
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(400)
        self._build_ui()
        self._debounce_timer.timeout.connect(self._on_debounce_fired)
        self._search_worker = UserSearchWorker()
        self._search_thread = QThread()
        self._search_worker.moveToThread(self._search_thread)
        self._search_worker.results.connect(self._on_search_results)
        self._search_worker.failed.connect(self._on_search_failed)
        # Thread is started lazily on the first debounce, not here.  Tests that
        # never type in the search field get no running thread, which avoids
        # __del__-time hangs when the widget is held in a local variable without
        # closeEvent firing (same pattern as ExportWorker in MainWindow).
        if search_fn is not None:
            self._search_worker.set_search_fn(search_fn)

    def set_search_fn(self, fn: Callable[[str], list[User]] | None) -> None:
        """Bind or clear the search function; toggles field enabled state and wording."""
        self._search_worker.set_search_fn(fn)
        self._connected = fn is not None
        self.search_field.setEnabled(self._connected)
        self._update_search_placeholder()
        self._update_empty_states()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        # Search field
        self.search_field = QLineEdit()
        self._search_icon_action = self.search_field.addAction(
            _search_icon(QColor(tokens.Text.TERTIARY), _screen_dpr()),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        outer.addWidget(self.search_field)

        # Status label sits directly under the search field
        self.search_status_label = QLabel("")
        outer.addWidget(self.search_status_label)

        # Shuttle row: left list | button column | right list
        shuttle_row = QWidget()
        shuttle_layout = QHBoxLayout(shuttle_row)
        shuttle_layout.setContentsMargins(0, 0, 0, 0)
        shuttle_layout.setSpacing(6)

        self.results_list = QListWidget()
        self.results_list.setObjectName("userList")
        self.results_list.setMinimumHeight(150)
        self.results_list.setMinimumWidth(200)
        self.results_list.setSpacing(2)
        self.results_list.setItemDelegate(UserRowDelegate(self.results_list))
        self.results_list.setMouseTracking(True)
        shuttle_layout.addWidget(self.results_list)

        btn_widget = QWidget()
        btn_layout = QVBoxLayout(btn_widget)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.btn_add_one = QPushButton()
        self.btn_add_all = QPushButton()
        self.btn_rem_one = QPushButton()
        self.btn_rem_all = QPushButton()
        for btn in (self.btn_add_one, self.btn_add_all, self.btn_rem_one, self.btn_rem_all):
            btn.setObjectName("shuttleBtn")
            btn.setFixedWidth(40)
            btn_layout.addWidget(btn)
        shuttle_layout.addWidget(btn_widget)

        self.selected_list = QListWidget()
        self.selected_list.setObjectName("userList")
        self.selected_list.setMinimumHeight(150)
        self.selected_list.setMinimumWidth(200)
        self.selected_list.setSpacing(2)
        self.selected_list.setItemDelegate(UserRowDelegate(self.selected_list))
        self.selected_list.setMouseTracking(True)
        shuttle_layout.addWidget(self.selected_list)

        outer.addWidget(shuttle_row)

        # Empty-state overlays, centered over each list's viewport.
        self._results_empty_label = self._make_empty_overlay(self.results_list)
        self._selected_empty_label = self._make_empty_overlay(self.selected_list)
        self.results_list.viewport().installEventFilter(self)
        self.selected_list.viewport().installEventFilter(self)

        self.search_field.textChanged.connect(self._on_search_text_changed)
        self.btn_add_one.clicked.connect(self._move_add_one)
        self.btn_add_all.clicked.connect(self._move_add_all)
        self.btn_rem_one.clicked.connect(self._move_rem_one)
        self.btn_rem_all.clicked.connect(self._move_rem_all)
        self.results_list.itemDoubleClicked.connect(self._on_result_double_clicked)
        self.selected_list.itemDoubleClicked.connect(self._on_selected_double_clicked)

        self.retranslate_ui(DEFAULT_LANG)

    @staticmethod
    def _make_empty_overlay(list_widget: QListWidget) -> QLabel:
        overlay = QLabel(list_widget.viewport())
        overlay.setObjectName("userListEmpty")
        overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        overlay.setWordWrap(True)
        overlay.hide()
        return overlay

    @staticmethod
    def _reposition_overlay(list_widget: QListWidget, overlay: QLabel) -> None:
        overlay.setGeometry(list_widget.viewport().rect())

    def eventFilter(self, watched: QWidget, event: QEvent) -> bool:  # type: ignore[override]
        if event.type() == QEvent.Type.Resize:
            if watched is self.results_list.viewport():
                self._reposition_overlay(self.results_list, self._results_empty_label)
            elif watched is self.selected_list.viewport():
                self._reposition_overlay(self.selected_list, self._selected_empty_label)
        return super().eventFilter(watched, event)

    # ------------------------------------------------------------------
    # Empty-state overlays
    # ------------------------------------------------------------------

    def _results_empty_text(self) -> str:
        if not self._connected:
            return t("user_search.search.placeholder_disconnected", self._lang)
        if not self.search_field.text().strip():
            return t("user_search.empty.type_to_search", self._lang)
        return t("user_search.empty.no_results", self._lang)

    def _update_empty_states(self) -> None:
        if self.results_list.count() == 0:
            self._results_empty_label.setText(self._results_empty_text())
            self._reposition_overlay(self.results_list, self._results_empty_label)
            self._results_empty_label.show()
        else:
            self._results_empty_label.hide()

        if self.selected_list.count() == 0:
            self._selected_empty_label.setText(t("user_search.empty.none_selected", self._lang))
            self._reposition_overlay(self.selected_list, self._selected_empty_label)
            self._selected_empty_label.show()
        else:
            self._selected_empty_label.hide()

    def _update_search_placeholder(self) -> None:
        key = (
            "user_search.search.placeholder"
            if self._connected
            else "user_search.search.placeholder_disconnected"
        )
        self.search_field.setPlaceholderText(t(key, self._lang))

    # ------------------------------------------------------------------
    # Debounce / search
    # ------------------------------------------------------------------

    def _on_search_text_changed(self, text: str) -> None:
        if not text.strip():
            self._debounce_timer.stop()
            self.results_list.clear()
            self.search_status_label.clear()
            self._update_empty_states()
            return
        self._debounce_timer.start(400)

    def _ensure_thread_started(self) -> None:
        if not self._search_thread.isRunning():
            self._search_thread.start()

    def _on_debounce_fired(self) -> None:
        query = self.search_field.text().strip()
        if not query:
            return
        self._ensure_thread_started()
        self.search_status_label.setText(t("user_search.status.searching", self._lang))
        self._search_worker.query_requested.emit(query)

    def _on_search_results(self, users: list[User]) -> None:
        self.search_status_label.clear()
        self.results_list.clear()
        for user in users:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, user.account_id)
            item.setData(_NAME_ROLE, user.display_name)
            item.setData(_EMAIL_ROLE, user.email)
            item.setData(_INITIALS_ROLE, _initials(user.display_name))
            item.setSizeHint(QSize(-1, _ROW_HEIGHT))
            self.results_list.addItem(item)
        self._update_empty_states()

    def _on_search_failed(self, message: str) -> None:
        self.results_list.clear()
        self.search_status_label.setText(message)
        self._update_empty_states()

    # ------------------------------------------------------------------
    # Shuttle helpers
    # ------------------------------------------------------------------

    def _ids_in_selected(self) -> set[str]:
        return {
            self.selected_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.selected_list.count())
        }

    @staticmethod
    def _copy_item(source: QListWidgetItem) -> QListWidgetItem:
        new = QListWidgetItem()
        new.setData(Qt.ItemDataRole.UserRole, source.data(Qt.ItemDataRole.UserRole))
        new.setData(_NAME_ROLE, source.data(_NAME_ROLE))
        new.setData(_EMAIL_ROLE, source.data(_EMAIL_ROLE))
        new.setData(_INITIALS_ROLE, source.data(_INITIALS_ROLE))
        new.setSizeHint(QSize(-1, _ROW_HEIGHT))
        return new

    def _move_add_one(self) -> None:
        selected = self.results_list.selectedItems()
        if not selected:
            return
        existing = self._ids_in_selected()
        rows = sorted(
            [self.results_list.row(item) for item in selected], reverse=True
        )
        changed = False
        for row in rows:
            item = self.results_list.item(row)
            if item is None:
                continue
            account_id: str = item.data(Qt.ItemDataRole.UserRole)
            if account_id not in existing:
                self.selected_list.addItem(self._copy_item(item))
                existing.add(account_id)
                self.results_list.takeItem(row)
                changed = True
            # duplicate: leave in left list, no-op
        if changed:
            self._update_empty_states()
            self.selection_changed.emit()

    def _move_add_all(self) -> None:
        if self.results_list.count() == 0:
            return
        existing = self._ids_in_selected()
        changed = False
        for row in range(self.results_list.count() - 1, -1, -1):
            item = self.results_list.item(row)
            if item is None:
                continue
            account_id = item.data(Qt.ItemDataRole.UserRole)
            if account_id not in existing:
                self.selected_list.addItem(self._copy_item(item))
                existing.add(account_id)
                changed = True
            self.results_list.takeItem(row)  # always clear from left
        if changed:
            self._update_empty_states()
            self.selection_changed.emit()

    def _move_rem_one(self) -> None:
        selected = self.selected_list.selectedItems()
        if not selected:
            return
        rows = sorted(
            [self.selected_list.row(item) for item in selected], reverse=True
        )
        for row in rows:
            self.selected_list.takeItem(row)
        self._update_empty_states()
        self.selection_changed.emit()

    def _move_rem_all(self) -> None:
        if self.selected_list.count() == 0:
            return
        self.selected_list.clear()
        self._update_empty_states()
        self.selection_changed.emit()

    def _on_result_double_clicked(self, item: QListWidgetItem) -> None:
        account_id: str = item.data(Qt.ItemDataRole.UserRole)
        if account_id in self._ids_in_selected():
            return  # already selected, leave in left list
        row = self.results_list.row(item)
        self.selected_list.addItem(self._copy_item(item))
        self.results_list.takeItem(row)
        self._update_empty_states()
        self.selection_changed.emit()

    def _on_selected_double_clicked(self, item: QListWidgetItem) -> None:
        row = self.selected_list.row(item)
        self.selected_list.takeItem(row)
        self._update_empty_states()
        self.selection_changed.emit()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def is_valid(self) -> bool:
        """Return True when at least one user is in the selected list."""
        return self.selected_list.count() > 0

    def get_selected_account_ids(self) -> list[str]:
        """Return account IDs of all users in the selected list."""
        return [
            self.selected_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.selected_list.count())
        ]

    # ------------------------------------------------------------------
    # Thread lifecycle (called from MainWindow.closeEvent)
    # ------------------------------------------------------------------

    def stop_running_threads(self) -> None:
        """Stop the debounce timer and the persistent search worker thread."""
        self._debounce_timer.stop()
        if self._search_thread.isRunning():
            self._search_thread.quit()
            if not self._search_thread.wait(2000):
                logger.warning(
                    "Search thread did not stop within timeout: %r",
                    self._search_thread,
                )

    # ------------------------------------------------------------------
    # i18n
    # ------------------------------------------------------------------

    def retranslate_ui(self, lang: str) -> None:
        """Update translatable strings for *lang*."""
        self._lang = lang
        self._update_search_placeholder()
        self.btn_add_one.setText(t("user_search.btn.add_one", lang))
        self.btn_add_all.setText(t("user_search.btn.add_all", lang))
        self.btn_rem_one.setText(t("user_search.btn.rem_one", lang))
        self.btn_rem_all.setText(t("user_search.btn.rem_all", lang))
        self._update_empty_states()
