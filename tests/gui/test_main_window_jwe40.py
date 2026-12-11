"""Tests for the JWE-40 motion wiring in MainWindow.

Covers the reduced-motion flag (env and QSettings), the idle no-animation
guarantee, the export lifecycle stopping marquee and caret, and the
closeEvent teardown contract (CLAUDE.md section 9).
"""

from __future__ import annotations

from typing import Any

import pytest
from PySide6.QtCore import QSettings

from jwe.gui.main_window import MainWindow
from jwe.gui.motion import REDUCED_MOTION_ENV, REDUCED_MOTION_KEY


@pytest.fixture(autouse=True)
def _no_reduced_motion_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a developer's or runner's JWE_REDUCED_MOTION out of these tests."""
    monkeypatch.delenv(REDUCED_MOTION_ENV, raising=False)


# ---------------------------------------------------------------------------
# Flag resolution and forwarding
# ---------------------------------------------------------------------------


class TestMotionDefault:
    def test_window_flag_enabled(self, main_window: MainWindow) -> None:
        assert main_window._motion_enabled is True

    def test_status_marquee_motion_enabled(self, main_window: MainWindow) -> None:
        assert main_window.status_widget.progress_bar._motion is True

    def test_status_caret_motion_enabled(self, main_window: MainWindow) -> None:
        assert main_window.status_widget.log_panel._motion is True

    def test_conn_chip_motion_enabled(self, main_window: MainWindow) -> None:
        assert main_window.auth_widget.conn_chip._spinner._motion is True

    def test_focus_glow_enabled(self, main_window: MainWindow) -> None:
        assert main_window._focus_glow.is_enabled()


class TestReducedMotionFromEnv:
    @pytest.fixture
    def window(self, make_main_window: Any, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
        monkeypatch.setenv(REDUCED_MOTION_ENV, "1")
        w: MainWindow = make_main_window()
        return w

    def test_window_flag_disabled(self, window: MainWindow) -> None:
        assert window._motion_enabled is False

    def test_status_marquee_motion_disabled(self, window: MainWindow) -> None:
        assert window.status_widget.progress_bar._motion is False

    def test_status_caret_motion_disabled(self, window: MainWindow) -> None:
        assert window.status_widget.log_panel._motion is False

    def test_conn_chip_motion_disabled(self, window: MainWindow) -> None:
        assert window.auth_widget.conn_chip._spinner._motion is False

    def test_focus_glow_disabled(self, window: MainWindow) -> None:
        assert not window._focus_glow.is_enabled()

    def test_export_glow_disabled(self, window: MainWindow) -> None:
        assert window.status_widget._export_glow._enabled is False


class TestReducedMotionFromSettings:
    def test_setting_true_disables_motion(
        self, make_main_window: Any, isolated_settings: QSettings
    ) -> None:
        isolated_settings.setValue(REDUCED_MOTION_KEY, True)
        w: MainWindow = make_main_window()
        assert w._motion_enabled is False
        assert w.status_widget.progress_bar._motion is False

    def test_setting_false_keeps_motion(
        self, make_main_window: Any, isolated_settings: QSettings
    ) -> None:
        isolated_settings.setValue(REDUCED_MOTION_KEY, False)
        w: MainWindow = make_main_window()
        assert w._motion_enabled is True

    def test_env_zero_overrides_setting(
        self,
        make_main_window: Any,
        isolated_settings: QSettings,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        isolated_settings.setValue(REDUCED_MOTION_KEY, True)
        monkeypatch.setenv(REDUCED_MOTION_ENV, "0")
        w: MainWindow = make_main_window()
        assert w._motion_enabled is True


# ---------------------------------------------------------------------------
# Idle: no always-on animation
# ---------------------------------------------------------------------------


@pytest.fixture
def shown_window(qtbot, make_main_window: Any) -> MainWindow:
    w: MainWindow = make_main_window()
    w.show()
    qtbot.waitExposed(w)
    return w


class TestIdleWindowHasNoAnimation:
    def test_marquee_idle(self, shown_window: MainWindow) -> None:
        assert not shown_window.status_widget.progress_bar.is_animating()

    def test_caret_timer_idle(self, shown_window: MainWindow) -> None:
        assert not shown_window.status_widget.log_panel.is_blinking()

    def test_conn_spinner_idle(self, shown_window: MainWindow) -> None:
        assert not shown_window.auth_widget.conn_chip._spinner.is_animating()

    def test_selected_chip_spinner_idle(self, shown_window: MainWindow) -> None:
        assert not shown_window.selected_chip._spinner.is_animating()

    def test_export_glow_idle(self, shown_window: MainWindow) -> None:
        assert not shown_window.status_widget._export_glow.is_animating()


# ---------------------------------------------------------------------------
# Export lifecycle
# ---------------------------------------------------------------------------


class TestExportLifecycleStopsMotion:
    def test_running_export_animates_marquee(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        assert shown_window.status_widget.progress_bar.is_animating()

    def test_finished_stops_marquee(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        shown_window._on_export_finished("")
        assert not shown_window.status_widget.progress_bar.is_animating()

    def test_finished_stops_caret(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        shown_window._on_export_finished("")
        assert not shown_window.status_widget.log_panel.is_blinking()

    def test_failed_stops_marquee(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        shown_window._on_export_failed("boom")
        assert not shown_window.status_widget.progress_bar.is_animating()

    def test_failed_stops_caret(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        shown_window._on_export_failed("boom")
        assert not shown_window.status_widget.log_panel.is_blinking()

    def test_cancelled_stops_marquee(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        shown_window._on_export_cancelled()
        assert not shown_window.status_widget.progress_bar.is_animating()

    def test_cancelled_stops_caret(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        shown_window._on_export_cancelled()
        assert not shown_window.status_widget.log_panel.is_blinking()

    def test_cancel_pending_keeps_marquee_running(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        shown_window._on_cancel_clicked()
        assert shown_window.status_widget.progress_bar.is_animating()


# ---------------------------------------------------------------------------
# closeEvent teardown contract
# ---------------------------------------------------------------------------


class TestCloseEventStopsMotion:
    def test_close_stops_marquee(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        assert shown_window.status_widget.progress_bar.is_animating(), "must run before close"
        shown_window.close()
        assert not shown_window.status_widget.progress_bar.is_animating()
        assert not shown_window.status_widget.progress_bar.is_marquee_active()

    def test_close_stops_caret_timer(self, shown_window: MainWindow) -> None:
        shown_window.status_widget.start_progress_display()
        assert shown_window.status_widget.log_panel.is_blinking(), "must blink before close"
        shown_window.close()
        assert not shown_window.status_widget.log_panel.is_blinking()
        assert not shown_window.status_widget.log_panel.is_caret_visible()

    def test_close_stops_conn_spinner(self, shown_window: MainWindow) -> None:
        chip = shown_window.auth_widget.conn_chip
        chip.set_state("testing", "Testing")
        chip.show()  # hidden until the first connection test
        assert chip._spinner.is_animating(), "spinner must run before close"
        shown_window.close()
        assert not chip._spinner.is_animating()

    def test_close_detaches_focus_glow(self, shown_window: MainWindow) -> None:
        assert shown_window._focus_glow._app is not None
        shown_window.close()
        assert shown_window._focus_glow._app is None
