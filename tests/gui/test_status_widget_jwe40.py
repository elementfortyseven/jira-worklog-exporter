"""Tests for the JWE-40 motion layer in the export footer.

Covers the painted marquee (MarqueeProgressBar), the blinking terminal caret
(TerminalLog), the primary-button glow and the reduced-motion switch.
Animations run only on shown widgets, so the fixtures show the footer.
"""

from __future__ import annotations

from collections.abc import Generator

import pytest
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QProgressBar, QTextEdit

from jwe.gui.motion import CARET_BLINK_MS, MARQUEE_MS
from jwe.gui.widgets.status import MarqueeProgressBar, StatusWidget, TerminalLog


@pytest.fixture
def widget(qtbot) -> Generator[StatusWidget, None, None]:
    w = StatusWidget()
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    yield w
    w.stop_animations()


@pytest.fixture
def hidden_widget(qtbot) -> Generator[StatusWidget, None, None]:
    w = StatusWidget()
    qtbot.addWidget(w)
    yield w
    w.stop_animations()


# ---------------------------------------------------------------------------
# MarqueeProgressBar
# ---------------------------------------------------------------------------


class TestMarqueeStructure:
    def test_progress_bar_is_marquee_bar(self, widget: StatusWidget) -> None:
        assert isinstance(widget.progress_bar, MarqueeProgressBar)

    def test_marquee_bar_is_a_qprogressbar(self, widget: StatusWidget) -> None:
        assert isinstance(widget.progress_bar, QProgressBar)

    def test_objectname_unchanged(self, widget: StatusWidget) -> None:
        assert widget.progress_bar.objectName() == "exportProgress"

    def test_duration_matches_prototype(self, widget: StatusWidget) -> None:
        assert widget.progress_bar._anim.duration() == MARQUEE_MS

    def test_loops_forever(self, widget: StatusWidget) -> None:
        assert widget.progress_bar._anim.loopCount() == -1


class TestMarqueeLifecycle:
    def test_idle_after_construction(self, widget: StatusWidget) -> None:
        assert not widget.progress_bar.is_animating()

    def test_inactive_after_construction(self, widget: StatusWidget) -> None:
        assert not widget.progress_bar.is_marquee_active()

    def test_start_progress_display_animates(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget.progress_bar.is_animating()

    def test_start_progress_display_sets_indeterminate_range(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget.progress_bar.minimum() == 0
        assert widget.progress_bar.maximum() == 0

    def test_marquee_segment_moves(self, qtbot, widget: StatusWidget) -> None:
        widget.start_progress_display()
        first = widget.progress_bar.segment_rect().left()
        qtbot.waitUntil(lambda: widget.progress_bar.segment_rect().left() != first, timeout=2000)

    def test_progress_done_stops_animation(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_done()
        assert not widget.progress_bar.is_animating()

    def test_progress_done_deactivates_marquee(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_done()
        assert not widget.progress_bar.is_marquee_active()

    def test_progress_done_sets_full_determinate_bar(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_done()
        assert widget.progress_bar.maximum() == 1
        assert widget.progress_bar.value() == 1

    def test_stop_progress_display_stops_animation(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.stop_progress_display()
        assert not widget.progress_bar.is_animating()

    def test_stop_progress_display_deactivates_marquee(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.stop_progress_display()
        assert not widget.progress_bar.is_marquee_active()

    def test_restart_after_done_animates_again(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_done()
        widget.stop_progress_display()
        widget.start_progress_display()
        assert widget.progress_bar.is_animating()

    def test_hidden_footer_does_not_animate(self, hidden_widget: StatusWidget) -> None:
        hidden_widget.start_progress_display()
        assert hidden_widget.progress_bar.is_marquee_active()
        assert not hidden_widget.progress_bar.is_animating()

    def test_hiding_footer_pauses_marquee(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.hide()
        assert not widget.progress_bar.is_animating()

    def test_showing_footer_again_resumes_marquee(self, qtbot, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.hide()
        widget.show()
        qtbot.waitExposed(widget)
        assert widget.progress_bar.is_animating()


class TestMarqueeReducedMotion:
    def test_reduced_motion_start_does_not_animate(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.start_progress_display()
        assert not widget.progress_bar.is_animating()

    def test_reduced_motion_start_keeps_marquee_active(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.start_progress_display()
        assert widget.progress_bar.is_marquee_active()

    def test_reduced_motion_segment_is_centred(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.start_progress_display()
        seg = widget.progress_bar.segment_rect()
        bar = widget.progress_bar.rect()
        assert seg.center().x() == pytest.approx(bar.width() / 2, abs=0.5)

    def test_reduced_motion_segment_does_not_move(self, qtbot, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.start_progress_display()
        first = widget.progress_bar.segment_rect()
        qtbot.wait(100)
        assert widget.progress_bar.segment_rect() == first

    def test_disabling_motion_stops_running_marquee(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.set_motion_enabled(False)
        assert not widget.progress_bar.is_animating()

    def test_reenabling_motion_resumes_marquee(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.set_motion_enabled(False)
        widget.set_motion_enabled(True)
        assert widget.progress_bar.is_animating()

    def test_reenabling_motion_when_idle_does_not_animate(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.set_motion_enabled(True)
        assert not widget.progress_bar.is_animating()

    def test_bar_height_same_with_motion_off(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        animated = widget.progress_bar.height()
        widget.set_motion_enabled(False)
        assert widget.progress_bar.height() == animated == 6


# ---------------------------------------------------------------------------
# TerminalLog caret
# ---------------------------------------------------------------------------


class TestCaretStructure:
    def test_log_panel_is_terminal_log(self, widget: StatusWidget) -> None:
        assert isinstance(widget.log_panel, TerminalLog)

    def test_terminal_log_is_a_qtextedit(self, widget: StatusWidget) -> None:
        assert isinstance(widget.log_panel, QTextEdit)

    def test_objectname_unchanged(self, widget: StatusWidget) -> None:
        assert widget.log_panel.objectName() == "exportLog"

    def test_blink_interval(self, widget: StatusWidget) -> None:
        assert widget.log_panel._blink_timer.interval() == CARET_BLINK_MS


class TestCaretLifecycle:
    def test_idle_timer_inactive(self, widget: StatusWidget) -> None:
        assert not widget.log_panel.is_blinking()

    def test_idle_caret_hidden(self, widget: StatusWidget) -> None:
        assert not widget.log_panel.is_caret_visible()

    def test_start_progress_display_starts_blinking(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget.log_panel.is_blinking()

    def test_start_progress_display_shows_caret(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget.log_panel.is_caret_visible()

    def test_blink_tick_hides_caret(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.log_panel._on_blink()
        assert not widget.log_panel.is_caret_visible()

    def test_second_blink_tick_shows_caret_again(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.log_panel._on_blink()
        widget.log_panel._on_blink()
        assert widget.log_panel.is_caret_visible()

    def test_progress_done_stops_blinking(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_done()
        assert not widget.log_panel.is_blinking()

    def test_progress_done_hides_caret(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_done()
        assert not widget.log_panel.is_caret_visible()

    def test_stop_progress_display_stops_blinking(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.stop_progress_display()
        assert not widget.log_panel.is_blinking()

    def test_append_log_line_keeps_blinking(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.append_log_line("Fetching issues")
        assert widget.log_panel.is_blinking()

    def test_caret_not_in_plain_text(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.append_log_line("line one")
        widget.append_log_line("line two")
        assert widget.log_panel.toPlainText() == "line one\nline two"

    def test_caret_sits_right_of_last_character(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.append_log_line("Fetching issues")
        log = widget.log_panel
        cursor = QTextCursor(log.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        assert log.caret_rect().left() > log.cursorRect(cursor).left()

    def test_caret_size_matches_prototype(self, widget: StatusWidget) -> None:
        rect = widget.log_panel.caret_rect()
        assert (rect.width(), rect.height()) == (7, 13)

    def test_hidden_log_does_not_blink(self, hidden_widget: StatusWidget) -> None:
        hidden_widget.start_progress_display()
        assert not hidden_widget.log_panel.is_blinking()


class TestCaretReducedMotion:
    def test_reduced_motion_start_does_not_blink(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.start_progress_display()
        assert not widget.log_panel.is_blinking()

    def test_reduced_motion_start_shows_steady_caret(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.start_progress_display()
        assert widget.log_panel.is_caret_visible()

    def test_disabling_motion_stops_blinking(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.set_motion_enabled(False)
        assert not widget.log_panel.is_blinking()

    def test_disabling_motion_in_off_phase_leaves_caret_visible(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.log_panel._on_blink()  # caret currently off
        widget.set_motion_enabled(False)
        assert widget.log_panel.is_caret_visible()

    def test_reenabling_motion_resumes_blinking(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.set_motion_enabled(False)
        widget.set_motion_enabled(True)
        assert widget.log_panel.is_blinking()

    def test_reduced_motion_done_hides_caret(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.start_progress_display()
        widget.on_progress_done()
        assert not widget.log_panel.is_caret_visible()

    def test_log_height_same_with_motion_off(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        animated = widget.log_panel.height()
        widget.set_motion_enabled(False)
        assert widget.log_panel.height() == animated


# ---------------------------------------------------------------------------
# StatusWidget motion API and export-button glow
# ---------------------------------------------------------------------------


class TestSetMotionEnabledForwarding:
    def test_forwards_to_progress_bar(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        assert widget.progress_bar._motion is False

    def test_forwards_to_log_panel(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        assert widget.log_panel._motion is False

    def test_forwards_to_export_glow(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        widget.set_motion_enabled(False)
        assert widget.export_btn.graphicsEffect() is None

    def test_motion_enabled_by_default_on_bar(self, widget: StatusWidget) -> None:
        assert widget.progress_bar._motion is True

    def test_motion_enabled_by_default_on_log(self, widget: StatusWidget) -> None:
        assert widget.log_panel._motion is True


class TestStopAnimations:
    """Teardown contract: active before, stopped after (CLAUDE.md section 9)."""

    def test_stops_marquee(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget.progress_bar.is_animating(), "marquee must run before teardown"
        widget.stop_animations()
        assert not widget.progress_bar.is_animating()
        assert not widget.progress_bar.is_marquee_active()

    def test_stops_caret_timer(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget.log_panel.is_blinking(), "caret must blink before teardown"
        widget.stop_animations()
        assert not widget.log_panel.is_blinking()
        assert not widget.log_panel.is_caret_visible()

    def test_safe_when_idle(self, widget: StatusWidget) -> None:
        widget.stop_animations()
        assert not widget.progress_bar.is_animating()
        assert not widget.log_panel.is_blinking()


class TestExportButtonGlow:
    def test_disabled_export_button_has_no_glow(self, widget: StatusWidget) -> None:
        assert widget.export_btn.graphicsEffect() is None

    def test_enabled_export_button_has_glow(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        assert isinstance(widget.export_btn.graphicsEffect(), QGraphicsDropShadowEffect)

    def test_disabling_export_button_removes_glow(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        widget.set_export_enabled(False)
        assert widget.export_btn.graphicsEffect() is None

    def test_reduced_motion_enabled_export_button_has_no_glow(self, widget: StatusWidget) -> None:
        widget.set_motion_enabled(False)
        widget.set_export_enabled(True)
        assert widget.export_btn.graphicsEffect() is None

    def test_export_button_geometry_same_with_motion_off(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        glowing = widget.export_btn.geometry()
        widget.set_motion_enabled(False)
        assert widget.export_btn.geometry() == glowing
