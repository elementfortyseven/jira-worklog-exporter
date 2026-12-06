"""Export footer widget anchored at the bottom of MainWindow (JWE-39 restyle).

JWE-40 adds the motion layer: a painted marquee on the progress bar, a
blinking terminal caret in the log, and the primary-button glow.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QHideEvent,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QShowEvent,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from jwe.gui.motion import CARET_BLINK_MS, MARQUEE_MS, MARQUEE_SEGMENT, ButtonGlow
from jwe.gui.theme.tokens import Accent, Bg
from jwe.gui.widgets.chip import Chip
from jwe.i18n import DEFAULT_LANG, t

# The marquee segment travels from -40% to 100% of the bar width (prototype
# @keyframes jwe-marquee); with motion off it is frozen in the centre.
_MARQUEE_FROM = -0.40
_MARQUEE_SPAN = 1.40
_MARQUEE_STATIC_LEFT = (1.0 - MARQUEE_SEGMENT) / 2

# Prototype .log__caret: 7x13 px block, 2px after the last character.
_CARET_W = 7
_CARET_H = 13
_CARET_GAP = 2


class MarqueeProgressBar(QProgressBar):
    """Export progress bar with a painted indeterminate marquee (JWE-40).

    While the marquee is active the bar paints itself (track plus a gradient
    segment) and never calls the base paintEvent, so Fusion's own busy
    animation is not started. Once stopped, the base class paints the
    determinate state via the QSS ``::chunk`` rule. The segment moves only
    while motion is enabled and the bar is shown; otherwise it is frozen in
    the centre.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._active = False
        self._motion = True
        self._shown = False
        self._phase = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(MARQUEE_MS)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.valueChanged.connect(self._on_phase)

    def start_marquee(self) -> None:
        """Switch to the indeterminate state and start the marquee."""
        self.setRange(0, 0)
        self._active = True
        self._sync()
        self.update()

    def stop_marquee(self) -> None:
        """Stop the marquee; the caller sets the determinate range/value."""
        self._active = False
        self._sync()
        self.update()

    def set_motion_enabled(self, enabled: bool) -> None:
        """Allow or forbid the marquee movement (reduced-motion switch)."""
        self._motion = enabled
        self._sync()
        self.update()

    def is_marquee_active(self) -> bool:
        """True between start_marquee() and stop_marquee()."""
        return self._active

    def is_animating(self) -> bool:
        """True while the marquee animation is running."""
        return self._anim.state() == QAbstractAnimation.State.Running

    def segment_rect(self) -> QRectF:
        """Geometry of the marquee segment for the current phase."""
        rect = QRectF(self.rect())
        width = rect.width()
        if self.is_animating():
            left = rect.left() + width * (_MARQUEE_FROM + _MARQUEE_SPAN * self._phase)
        else:
            left = rect.left() + width * _MARQUEE_STATIC_LEFT
        return QRectF(left, rect.top(), width * MARQUEE_SEGMENT, rect.height())

    def showEvent(self, event: QShowEvent) -> None:
        self._shown = True
        self._sync()
        super().showEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        self._shown = False
        self._sync()
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._active:
            super().paintEvent(event)
            return
        rect = QRectF(self.rect())
        radius = rect.height() / 2
        track = QPainterPath()
        track.addRoundedRect(rect, radius, radius)

        segment = self.segment_rect()
        accent = QColor(Accent.BASE)
        clear = QColor(accent)
        clear.setAlpha(0)
        gradient = QLinearGradient(segment.topLeft(), segment.topRight())
        gradient.setColorAt(0.0, clear)
        gradient.setColorAt(0.5, accent)
        gradient.setColorAt(1.0, clear)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipPath(track)
        painter.fillPath(track, QColor(Bg.INPUT))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(segment, radius, radius)
        painter.end()

    def _on_phase(self, value: object) -> None:
        self._phase = float(cast(float, value))
        self.update()

    def _sync(self) -> None:
        want = self._active and self._motion and self._shown
        if want and not self.is_animating():
            self._anim.start()
        elif not want and self.is_animating():
            self._anim.stop()


class TerminalLog(QTextEdit):
    """Export log with a blinking terminal caret after the last line (JWE-40).

    The caret is painted onto the viewport, not inserted into the document,
    so ``toPlainText()`` stays clean. It is shown while the caret is active
    (export running) and blinks via a QTimer only while motion is enabled and
    the log is shown; with motion off it stays steady.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._caret_active = False
        self._caret_on = False
        self._motion = True
        self._shown = False
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(CARET_BLINK_MS)
        self._blink_timer.timeout.connect(self._on_blink)

    def set_caret_active(self, active: bool) -> None:
        """Show (and blink) the caret while an export runs; hide it otherwise."""
        self._caret_active = active
        self._caret_on = active
        self._sync()
        self.viewport().update()

    def set_motion_enabled(self, enabled: bool) -> None:
        """Allow or forbid blinking (reduced-motion switch); a steady caret stays."""
        self._motion = enabled
        if self._caret_active:
            self._caret_on = True
        self._sync()
        self.viewport().update()

    def is_caret_visible(self) -> bool:
        """True when the caret is painted in the current blink phase."""
        return self._caret_active and self._caret_on

    def is_blinking(self) -> bool:
        """True while the blink timer runs."""
        return self._blink_timer.isActive()

    def caret_rect(self) -> QRect:
        """Viewport rectangle of the caret, just after the last character."""
        cursor = QTextCursor(self.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        line = self.cursorRect(cursor)
        top = line.center().y() - _CARET_H // 2
        return QRect(line.right() + _CARET_GAP, top, _CARET_W, _CARET_H)

    def showEvent(self, event: QShowEvent) -> None:
        self._shown = True
        self._sync()
        super().showEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        self._shown = False
        self._sync()
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if not self.is_caret_visible():
            return
        painter = QPainter(self.viewport())
        painter.fillRect(self.caret_rect(), QColor(Accent.BASE))
        painter.end()

    def _on_blink(self) -> None:
        self._caret_on = not self._caret_on
        self.viewport().update(self.caret_rect())

    def _sync(self) -> None:
        want = self._caret_active and self._motion and self._shown
        if want and not self._blink_timer.isActive():
            self._blink_timer.start()
        elif not want and self._blink_timer.isActive():
            self._blink_timer.stop()
            self._caret_on = self._caret_active


class _Counter(QWidget):
    """Stacked accent number + uppercase unit label (JWE-39)."""

    def __init__(self, unit_key: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._unit_key = unit_key

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.num_lbl = QLabel("0")
        self.num_lbl.setObjectName("counterN")

        self.unit_lbl = QLabel()
        self.unit_lbl.setObjectName("counterL")

        layout.addWidget(self.num_lbl)
        layout.addWidget(self.unit_lbl)

    def update_count(self, n: int, lang: str) -> None:
        self.num_lbl.setText(str(n))
        self.unit_lbl.setText(t(self._unit_key, lang).upper())

    def retranslate(self, lang: str, current_n: int) -> None:
        self.num_lbl.setText(str(current_n))
        self.unit_lbl.setText(t(self._unit_key, lang).upper())


class StatusWidget(QWidget):
    """Export button, cancel, idle chip, counters, progress bar, log, result row."""

    _MAX_LOG_LINES = 50

    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("exportFooter")
        self._lang: str = DEFAULT_LANG
        self._issues_seen: int = 0
        self._worklogs_written: int = 0
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(8)

        # Row 1: export button + cancel button + idle chip + status label.
        # A nested layout, not a container widget: the buttons stay direct
        # children of the footer, so the export-button glow (JWE-40) can spill
        # into the footer margins instead of being clipped by a zero-margin row.
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setSpacing(12)
        self.export_btn = QPushButton()
        self.export_btn.setObjectName("primaryBtn")
        self.export_btn.setEnabled(False)
        self._export_glow = ButtonGlow(self.export_btn)
        btn_layout.addWidget(self.export_btn)
        self.cancel_btn = QPushButton()
        self.cancel_btn.setObjectName("ghostBtn")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.cancel_requested)
        btn_layout.addWidget(self.cancel_btn)
        self._idle_chip = Chip()
        self._idle_chip.setVisible(False)
        btn_layout.addWidget(self._idle_chip)
        self.status_label = QLabel(t("status.label.not_ready", DEFAULT_LANG))
        btn_layout.addWidget(self.status_label, 1)
        outer.addLayout(btn_layout)

        # Row 2: counters (hidden until export starts)
        self._counter_row = QWidget()
        counter_layout = QHBoxLayout(self._counter_row)
        counter_layout.setContentsMargins(0, 0, 0, 0)
        counter_layout.setSpacing(22)
        self._issue_counter = _Counter("status.counter.issues_unit")
        self._worklog_counter = _Counter("status.counter.worklogs_unit")
        # Backward-compat aliases: existing tests and MainWindow reference these.
        self.issue_label = self._issue_counter.num_lbl
        self.worklog_label = self._worklog_counter.num_lbl
        counter_layout.addWidget(self._issue_counter)
        counter_layout.addWidget(self._worklog_counter)
        counter_layout.addStretch()
        self._counter_row.setVisible(False)
        outer.addWidget(self._counter_row)

        # Row 3: progress bar (hidden until export starts)
        self.progress_bar = MarqueeProgressBar()
        self.progress_bar.setObjectName("exportProgress")
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setTextVisible(False)
        # app.qss rounds the bar and its chunk with 3px (= half of this height);
        # Qt draws no rounding at all for oversized QSS radii such as 999px.
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setVisible(False)
        outer.addWidget(self.progress_bar)

        # Row 4: log panel (hidden until export starts)
        self.log_panel = TerminalLog()
        self.log_panel.setObjectName("exportLog")
        self.log_panel.setReadOnly(True)
        self.log_panel.setFixedHeight(80)
        self.log_panel.setVisible(False)
        outer.addWidget(self.log_panel)

        # Row 5: result row (hidden until export finishes)
        self._result_row = QWidget()
        result_layout = QHBoxLayout(self._result_row)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.setSpacing(10)
        self._result_badge = QLabel("✓")
        self._result_badge.setObjectName("resultBadge")
        self._result_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._result_badge.setFixedSize(22, 22)
        self._result_done_label = QLabel()
        self._result_done_label.setObjectName("resultDone")
        self._result_path_label = QLabel()
        self._result_path_label.setObjectName("resultPath")
        self.open_csv_btn = QPushButton()
        self.open_folder_btn = QPushButton()
        result_layout.addWidget(self._result_badge)
        result_layout.addWidget(self._result_done_label)
        result_layout.addWidget(self._result_path_label)
        result_layout.addStretch()
        result_layout.addWidget(self.open_csv_btn)
        result_layout.addWidget(self.open_folder_btn)
        self._result_row.setVisible(False)
        outer.addWidget(self._result_row)

        self.retranslate_ui(DEFAULT_LANG)

    # ------------------------------------------------------------------
    # Public API (called by MainWindow._update_export_btn)
    # ------------------------------------------------------------------

    def set_export_enabled(self, enabled: bool) -> None:
        self.export_btn.setEnabled(enabled)
        self._idle_chip.setVisible(enabled)
        self.status_label.setVisible(not enabled)
        if enabled:
            self._idle_chip.set_state("ok", t("status.ready", self._lang))

    def set_status_text(self, text: str) -> None:
        self.status_label.setText(text)

    # ------------------------------------------------------------------
    # Motion layer (JWE-40)
    # ------------------------------------------------------------------

    def set_motion_enabled(self, enabled: bool) -> None:
        """Forward the reduced-motion switch to marquee, caret and button glow."""
        self.progress_bar.set_motion_enabled(enabled)
        self.log_panel.set_motion_enabled(enabled)
        self._export_glow.set_enabled(enabled)

    def stop_animations(self) -> None:
        """Stop the marquee and the caret timer (called from MainWindow.closeEvent)."""
        self.progress_bar.stop_marquee()
        self.log_panel.set_caret_active(False)

    # ------------------------------------------------------------------
    # Progress display lifecycle
    # ------------------------------------------------------------------

    def start_progress_display(self) -> None:
        """Show progress widgets, reset values, and start the progress bar marquee."""
        self._issues_seen = 0
        self._worklogs_written = 0
        self._issue_counter.update_count(0, self._lang)
        self._worklog_counter.update_count(0, self._lang)
        self.log_panel.clear()
        self.progress_bar.start_marquee()
        self.log_panel.set_caret_active(True)
        self._counter_row.setVisible(True)
        self.progress_bar.setVisible(True)
        self.log_panel.setVisible(True)
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setVisible(True)
        self._result_row.setVisible(False)

    def stop_progress_display(self) -> None:
        """Hide all progress widgets and reset content.

        Call this as the first step of _on_export_clicked to reset from any
        previous run before calling start_progress_display().
        """
        self._counter_row.setVisible(False)
        self.progress_bar.setVisible(False)
        self.log_panel.setVisible(False)
        self.progress_bar.stop_marquee()
        self.log_panel.set_caret_active(False)
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self._issues_seen = 0
        self._worklogs_written = 0
        self._issue_counter.update_count(0, self._lang)
        self._worklog_counter.update_count(0, self._lang)
        self.log_panel.clear()
        self.cancel_btn.setVisible(False)
        self._result_row.setVisible(False)

    def on_progress_done(self) -> None:
        """Stop the marquee and the caret; keep counter and log visible for the user to read."""
        self.progress_bar.stop_marquee()
        self.log_panel.set_caret_active(False)
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(1)

    def disable_cancel_btn(self) -> None:
        """Disable the cancel button (keep visible) to signal cancellation is pending."""
        self.cancel_btn.setEnabled(False)

    def hide_cancel_btn(self) -> None:
        """Hide the cancel button."""
        self.cancel_btn.setVisible(False)

    def show_result_buttons(self, csv_path: str) -> None:
        """Make the result row visible after a successful export."""
        if csv_path:
            self._result_path_label.setText(Path(csv_path).name)
        self._result_done_label.setText(t("status.result.done", self._lang).upper())
        self._result_row.setVisible(True)

    # ------------------------------------------------------------------
    # Slots wired to ExportWorker signals
    # ------------------------------------------------------------------

    def on_progress_updated(self, issues_seen: int, worklogs_written: int) -> None:
        self._issues_seen = issues_seen
        self._worklogs_written = worklogs_written
        self._issue_counter.update_count(issues_seen, self._lang)
        self._worklog_counter.update_count(worklogs_written, self._lang)

    def append_log_line(self, text: str) -> None:
        """Append *text* to the log panel; keep at most _MAX_LOG_LINES lines."""
        current = self.log_panel.toPlainText()
        lines = current.splitlines() if current else []
        lines.append(text)
        if len(lines) > self._MAX_LOG_LINES:
            lines = lines[-self._MAX_LOG_LINES:]
        self.log_panel.setPlainText("\n".join(lines))
        sb = self.log_panel.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ------------------------------------------------------------------
    # i18n
    # ------------------------------------------------------------------

    def retranslate_ui(self, lang: str) -> None:
        """Update all translatable strings for *lang*."""
        self._lang = lang
        self.export_btn.setText(t("status.btn.export", lang))
        self.cancel_btn.setText(t("status.btn.cancel", lang))
        self.open_csv_btn.setText(t("status.btn.open_csv", lang))
        self.open_folder_btn.setText(t("status.btn.open_folder", lang))
        self._issue_counter.retranslate(lang, self._issues_seen)
        self._worklog_counter.retranslate(lang, self._worklogs_written)
        self._result_done_label.setText(t("status.result.done", lang).upper())
        if self._idle_chip.isVisible():
            self._idle_chip.set_state("ok", t("status.ready", lang))
        # status_label is managed by MainWindow via set_status_text; not retranslated here
