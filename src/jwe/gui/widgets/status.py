"""Export footer widget anchored at the bottom of MainWindow (JWE-39 restyle).

The footer has four phases that mirror the prototype: idle (large export
button plus ready chip or hint), running (counters, cancel, marquee, log),
done (counters, export button on the right, full bar, result row) and
stopped (failed or cancelled: counters, export button, log, no bar).

JWE-40 adds the motion layer: a painted marquee on the progress bar, a
blinking terminal caret in the log, and the primary-button glow.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QObject,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFontInfo,
    QHideEvent,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QShowEvent,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from jwe.gui.motion import CARET_BLINK_MS, MARQUEE_MS, MARQUEE_SEGMENT, ButtonGlow
from jwe.gui.theme.tokens import Accent, Bg, Status, Text
from jwe.gui.widgets.chip import Chip
from jwe.i18n import DEFAULT_LANG, t

LogKind = Literal["plain", "accent", "muted", "ok", "error"]
"""Colour class of a log line (prototype .log .ac / .t / .ok, plus error)."""

_Phase = Literal["idle", "running", "done", "stopped"]

_LOG_COLORS: dict[str, str] = {
    "plain": Text.SECONDARY,
    "accent": Accent.BASE,
    "muted": Text.TERTIARY,
    "ok": Status.OK,
    "error": Status.ERR,
}

# Prototype .log: line-height 1.7, height 96px. CSS line-height is relative
# to the font size, while Qt's ProportionalHeight is relative to the font's
# line spacing (visibly larger), so TerminalLog sets a fixed line height of
# 1.7 x the font's pixel size instead.
_LOG_LINE_HEIGHT = 1.7
_LOG_HEIGHT = 96

# Prototype icons: play 13px (viewBox 14), file/folder 14px (viewBox 16).
_PLAY_ICON_SZ = 13
_PLAY_VIEWBOX = 14.0
_RESULT_ICON_SZ = 14
_RESULT_VIEWBOX = 16.0
_ICON_STROKE = 1.3

# The marquee segment travels from -40% to 100% of the bar width (prototype
# @keyframes jwe-marquee); with motion off it is frozen in the centre.
_MARQUEE_FROM = -0.40
_MARQUEE_SPAN = 1.40
_MARQUEE_STATIC_LEFT = (1.0 - MARQUEE_SEGMENT) / 2

# Prototype .log__caret: 7x13 px block, 2px after the last character.
_CARET_W = 7
_CARET_H = 13
_CARET_GAP = 2


def _screen_dpr() -> float:
    """Return the primary screen's device-pixel ratio, or 1.0 if unavailable."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        return 1.0
    screen = app.primaryScreen()
    return screen.devicePixelRatio() if screen is not None else 1.0


def _play_path() -> QPainterPath:
    """Prototype I.play: a right-pointing triangle in a 14x14 viewBox."""
    path = QPainterPath()
    path.moveTo(3.5, 2.4)
    path.lineTo(11.0, 7.0)
    path.lineTo(3.5, 11.6)
    path.closeSubpath()
    return path


def _file_path() -> QPainterPath:
    """Prototype I.file: a page with a folded corner in a 16x16 viewBox."""
    path = QPainterPath()
    path.moveTo(4.0, 2.2)
    path.lineTo(9.0, 2.2)
    path.lineTo(12.0, 5.2)
    path.lineTo(12.0, 13.0)
    path.quadTo(12.0, 13.8, 11.2, 13.8)
    path.lineTo(4.0, 13.8)
    path.quadTo(3.2, 13.8, 3.2, 13.0)
    path.lineTo(3.2, 3.0)
    path.quadTo(3.2, 2.2, 4.0, 2.2)
    path.closeSubpath()
    path.moveTo(9.0, 2.2)
    path.lineTo(9.0, 5.4)
    path.lineTo(12.0, 5.4)
    return path


def _folder_path() -> QPainterPath:
    """Prototype I.folder: a folder outline with a tab in a 16x16 viewBox."""
    path = QPainterPath()
    path.moveTo(2.0, 4.2)
    path.quadTo(2.0, 3.2, 3.0, 3.2)
    path.lineTo(6.0, 3.2)
    path.lineTo(7.3, 4.6)
    path.lineTo(13.0, 4.6)
    path.quadTo(14.0, 4.6, 14.0, 5.6)
    path.lineTo(14.0, 12.0)
    path.quadTo(14.0, 13.0, 13.0, 13.0)
    path.lineTo(3.0, 13.0)
    path.quadTo(2.0, 13.0, 2.0, 12.0)
    path.closeSubpath()
    return path


def _draw_icon(
    path: QPainterPath,
    viewbox: float,
    size: int,
    color: str,
    dpr: float,
    *,
    filled: bool,
) -> QPixmap:
    """Render *path* (in *viewbox* units) as a DPI-aware *size* px pixmap."""
    phys = max(1, round(size * dpr))
    pm = QPixmap(phys, phys)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(size / viewbox, size / viewbox)
    if filled:
        p.fillPath(path, QColor(color))
    else:
        pen = QPen(QColor(color))
        pen.setWidthF(_ICON_STROKE)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
    p.end()
    return pm


def _play_icon(dpr: float = 1.0) -> QIcon:
    """Export-button icon: accent ink when enabled, tertiary text when disabled."""
    icon = QIcon()
    path = _play_path()
    for color, mode in ((Accent.INK, QIcon.Mode.Normal), (Text.TERTIARY, QIcon.Mode.Disabled)):
        icon.addPixmap(
            _draw_icon(path, _PLAY_VIEWBOX, _PLAY_ICON_SZ, color, dpr, filled=True), mode
        )
    return icon


def _result_icon(kind: Literal["file", "folder"], hover: bool, dpr: float = 1.0) -> QIcon:
    """Result-button icon in the button text colour (accent while hovered)."""
    path = _file_path() if kind == "file" else _folder_path()
    color = Accent.BASE if hover else Text.PRIMARY
    return QIcon(_draw_icon(path, _RESULT_VIEWBOX, _RESULT_ICON_SZ, color, dpr, filled=False))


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
    """Export log with colour-coded lines and a blinking caret (JWE-39/40).

    Lines are kept as (text, colour) pairs and rendered with QTextCharFormat,
    not HTML, so message text is never interpreted as markup and
    ``toPlainText()`` returns exactly the appended text.

    The caret is painted onto the viewport, not inserted into the document,
    so ``toPlainText()`` stays clean. It is shown while the caret is active
    (export running) and blinks via a QTimer only while motion is enabled and
    the log is shown; with motion off it stays steady.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._lines: list[tuple[str, str]] = []
        self._caret_active = False
        self._caret_on = False
        self._motion = True
        self._shown = False
        self._blink_timer = QTimer(self)
        self._blink_timer.setInterval(CARET_BLINK_MS)
        self._blink_timer.timeout.connect(self._on_blink)

    def append_line(self, text: str, color: str, max_lines: int) -> None:
        """Append *text* in *color*; keep only the newest *max_lines* lines."""
        self._lines.append((text, color))
        if len(self._lines) > max_lines:
            del self._lines[: len(self._lines) - max_lines]
        self._render_lines()

    def clear(self) -> None:
        """Remove all lines (document and the kept line list)."""
        self._lines.clear()
        super().clear()

    def line_height_px(self) -> int:
        """Fixed line height: 1.7 x the (QSS-applied) font pixel size."""
        self.ensurePolished()
        return round(_LOG_LINE_HEIGHT * QFontInfo(self.font()).pixelSize())

    def _render_lines(self) -> None:
        doc = self.document()
        doc.clear()
        cursor = QTextCursor(doc)
        block_fmt = QTextBlockFormat()
        block_fmt.setLineHeight(
            self.line_height_px(),
            QTextBlockFormat.LineHeightTypes.FixedHeight.value,
        )
        for i, (text, color) in enumerate(self._lines):
            char_fmt = QTextCharFormat()
            char_fmt.setForeground(QColor(color))
            if i == 0:
                cursor.setBlockFormat(block_fmt)
            else:
                cursor.insertBlock(block_fmt)
            cursor.insertText(text, char_fmt)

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
    """Export button, cancel, idle chip, counters, progress bar, log, result row.

    Visibility follows the footer phase (idle/running/done/stopped); see the
    module docstring. ``_apply_phase()`` is the single place that sets it for
    row 1.
    """

    _MAX_LOG_LINES = 50

    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("exportFooter")
        # A Python QWidget subclass gets no styled background by default, so
        # the #exportFooter gradient and top border would not be painted.
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._lang: str = DEFAULT_LANG
        self._issues_seen: int = 0
        self._worklogs_written: int = 0
        self._phase: _Phase = "idle"
        self._export_ok: bool = False
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(22, 16, 22, 16)
        outer.setSpacing(12)

        # Row 1 (prototype .footer__main): counters, export button, idle chip,
        # status text, stretch, cancel. The export button sits left while idle
        # and moves behind the stretch once an export has run.
        # A nested layout, not a container widget: the buttons stay direct
        # children of the footer, so the export-button glow (JWE-40) can spill
        # into the footer margins instead of being clipped by a zero-margin row.
        self._main_row = QHBoxLayout()
        self._main_row.setContentsMargins(0, 0, 0, 0)
        self._main_row.setSpacing(16)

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
        self._counter_row.setVisible(False)
        self._main_row.addWidget(self._counter_row)

        self.export_btn = QPushButton()
        self.export_btn.setObjectName("primaryBtn")
        self.export_btn.setEnabled(False)
        self.export_btn.setIconSize(QSize(_PLAY_ICON_SZ, _PLAY_ICON_SZ))
        self.export_btn.setIcon(_play_icon(_screen_dpr()))
        self._export_glow = ButtonGlow(self.export_btn)
        self._main_row.addWidget(self.export_btn)

        self._idle_chip = Chip()
        self._idle_chip.setVisible(False)
        self._main_row.addWidget(self._idle_chip)
        self.status_label = QLabel(t("status.label.not_ready", DEFAULT_LANG))
        self.status_label.setObjectName("footerStatus")
        self._main_row.addWidget(self.status_label)
        self._main_row.addStretch(1)

        self.cancel_btn = QPushButton()
        self.cancel_btn.setObjectName("ghostBtn")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.cancel_requested)
        self._main_row.addWidget(self.cancel_btn)
        outer.addLayout(self._main_row)

        # Row 2: progress bar (hidden until export starts)
        self.progress_bar = MarqueeProgressBar()
        self.progress_bar.setObjectName("exportProgress")
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setTextVisible(False)
        # app.qss rounds the bar and its chunk with 3px (= half of this height);
        # Qt draws no rounding at all for oversized QSS radii such as 999px.
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setVisible(False)
        outer.addWidget(self.progress_bar)

        # Row 3: log panel (hidden until export starts)
        self.log_panel = TerminalLog()
        self.log_panel.setObjectName("exportLog")
        self.log_panel.setReadOnly(True)
        self.log_panel.setFixedHeight(_LOG_HEIGHT)
        self.log_panel.setVisible(False)
        outer.addWidget(self.log_panel)

        # Row 4: result row (hidden until export finishes; replaces the log)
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
        # Icons follow the button text colour; QPushButton has no hover icon
        # mode, so an eventFilter re-renders them on HoverEnter/HoverLeave.
        for btn in (self.open_csv_btn, self.open_folder_btn):
            btn.setIconSize(QSize(_RESULT_ICON_SZ, _RESULT_ICON_SZ))
            btn.setAttribute(Qt.WidgetAttribute.WA_Hover)
            btn.installEventFilter(self)
        self._set_result_icons(hover_btn=None)
        result_layout.addWidget(self._result_badge)
        result_layout.addWidget(self._result_done_label)
        result_layout.addWidget(self._result_path_label)
        result_layout.addStretch()
        result_layout.addWidget(self.open_csv_btn)
        result_layout.addWidget(self.open_folder_btn)
        self._result_row.setVisible(False)
        outer.addWidget(self._result_row)

        self.retranslate_ui(DEFAULT_LANG)
        self._apply_phase()

    # ------------------------------------------------------------------
    # Footer phase (idle / running / done / stopped)
    # ------------------------------------------------------------------

    @property
    def phase(self) -> str:
        """Current footer phase: idle, running, done or stopped."""
        return self._phase

    def _apply_phase(self) -> None:
        """Set row-1 visibility, export-button slot and size for the phase."""
        idle = self._phase == "idle"
        running = self._phase == "running"
        self._counter_row.setVisible(not idle)
        self.export_btn.setVisible(not running)
        self._place_export_btn(right=not idle and not running)
        self._set_export_btn_large(idle)
        self._sync_ready_state()

    def _sync_ready_state(self) -> None:
        """Show the ready chip (idle only) or the not-ready hint (not running)."""
        show_chip = self._phase == "idle" and self._export_ok
        self._idle_chip.setVisible(show_chip)
        self.status_label.setVisible(self._phase != "running" and not self._export_ok)
        if show_chip:
            self._idle_chip.set_state("ok", t("status.label.ready", self._lang))

    def _place_export_btn(self, right: bool) -> None:
        """Put the export button after the counters (left) or after cancel (right)."""
        at_right = self._main_row.indexOf(self.export_btn) == self._main_row.count() - 1
        if at_right == right:
            return
        self._main_row.removeWidget(self.export_btn)
        self._main_row.insertWidget(-1 if right else 1, self.export_btn)

    def _set_export_btn_large(self, large: bool) -> None:
        """Toggle the prototype's btn--lg padding via the ``large`` property."""
        if self.export_btn.property("large") == large:
            return
        self.export_btn.setProperty("large", large)
        style = self.export_btn.style()
        style.unpolish(self.export_btn)
        style.polish(self.export_btn)

    # ------------------------------------------------------------------
    # Public API (called by MainWindow._update_export_btn)
    # ------------------------------------------------------------------

    def set_export_enabled(self, enabled: bool) -> None:
        self._export_ok = enabled
        self.export_btn.setEnabled(enabled)
        self._sync_ready_state()

    def set_status_text(self, text: str) -> None:
        self.status_label.setText(text)

    def counts(self) -> tuple[int, int]:
        """Return the current (issues_seen, worklogs_written) counter values."""
        return self._issues_seen, self._worklogs_written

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
        """Enter the running phase: reset values, show counters, bar and log."""
        self._issues_seen = 0
        self._worklogs_written = 0
        self._issue_counter.update_count(0, self._lang)
        self._worklog_counter.update_count(0, self._lang)
        self.log_panel.clear()
        self.progress_bar.start_marquee()
        self.log_panel.set_caret_active(True)
        self.progress_bar.setVisible(True)
        self.log_panel.setVisible(True)
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setVisible(True)
        self._result_row.setVisible(False)
        self._phase = "running"
        self._apply_phase()

    def stop_progress_display(self) -> None:
        """Return to the idle phase: hide all progress widgets and reset content.

        Call this as the first step of _on_export_clicked to reset from any
        previous run before calling start_progress_display().
        """
        self._phase = "idle"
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
        self._apply_phase()

    def on_progress_done(self, success: bool = True) -> None:
        """Leave the running phase; counters and log stay visible to read.

        With *success* the bar fills in accent (done phase). Without it
        (export failed or was cancelled) the bar is hidden (stopped phase),
        so a partial run never looks like a completed one.
        """
        self.progress_bar.stop_marquee()
        self.log_panel.set_caret_active(False)
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(1 if success else 0)
        self.progress_bar.setVisible(success)
        self.cancel_btn.setVisible(False)
        self._phase = "done" if success else "stopped"
        self._apply_phase()

    def disable_cancel_btn(self) -> None:
        """Disable the cancel button (keep visible) to signal cancellation is pending."""
        self.cancel_btn.setEnabled(False)

    def hide_cancel_btn(self) -> None:
        """Hide the cancel button."""
        self.cancel_btn.setVisible(False)

    def show_result_buttons(self, csv_path: str) -> None:
        """Show the result row after a successful export; it replaces the log."""
        if csv_path:
            self._result_path_label.setText(Path(csv_path).name)
        self._result_done_label.setText(t("status.result.done", self._lang).upper())
        self.log_panel.setVisible(False)
        self._result_row.setVisible(True)

    # ------------------------------------------------------------------
    # Slots wired to ExportWorker signals
    # ------------------------------------------------------------------

    def on_progress_updated(self, issues_seen: int, worklogs_written: int) -> None:
        self._issues_seen = issues_seen
        self._worklogs_written = worklogs_written
        self._issue_counter.update_count(issues_seen, self._lang)
        self._worklog_counter.update_count(worklogs_written, self._lang)

    def append_log_line(self, text: str, kind: LogKind = "plain") -> None:
        """Append *text* in the colour of *kind*; keep at most _MAX_LOG_LINES lines."""
        self.log_panel.append_line(text, _LOG_COLORS[kind], self._MAX_LOG_LINES)
        sb = self.log_panel.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ------------------------------------------------------------------
    # Result-button icons
    # ------------------------------------------------------------------

    def _set_result_icons(self, hover_btn: QObject | None) -> None:
        dpr = _screen_dpr()
        self.open_csv_btn.setIcon(_result_icon("file", hover_btn is self.open_csv_btn, dpr))
        self.open_folder_btn.setIcon(_result_icon("folder", hover_btn is self.open_folder_btn, dpr))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.open_csv_btn or watched is self.open_folder_btn:
            if event.type() == QEvent.Type.HoverEnter:
                self._set_result_icons(hover_btn=watched)
            elif event.type() == QEvent.Type.HoverLeave:
                self._set_result_icons(hover_btn=None)
        return super().eventFilter(watched, event)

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
        if self._phase == "idle" and self._export_ok:
            self._idle_chip.set_state("ok", t("status.label.ready", lang))
        # status_label is managed by MainWindow via set_status_text; not retranslated here
