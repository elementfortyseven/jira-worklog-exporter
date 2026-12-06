"""Tests for the JWE-40 motion helpers: reduced-motion flag, ButtonGlow, FocusGlow."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import cast

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDateEdit,
    QGraphicsDropShadowEffect,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from jwe.gui.motion import (
    GLOW_BASE_BLUR,
    GLOW_HOVER_BLUR,
    GLOW_PRESS_BLUR,
    GLOW_TRANSITION_MS,
    REDUCED_MOTION_ENV,
    REDUCED_MOTION_KEY,
    ButtonGlow,
    FocusGlow,
    make_glow,
    motion_enabled,
)
from jwe.gui.theme.tokens import NEON_GLOW

# ---------------------------------------------------------------------------
# motion_enabled
# ---------------------------------------------------------------------------


@pytest.fixture
def settings(tmp_path: Path) -> QSettings:
    return QSettings(str(tmp_path / "motion.ini"), QSettings.Format.IniFormat)


class TestMotionEnabled:
    def test_default_is_enabled(self, settings: QSettings) -> None:
        assert motion_enabled(settings, environ={}) is True

    def test_setting_true_disables(self, settings: QSettings) -> None:
        settings.setValue(REDUCED_MOTION_KEY, True)
        assert motion_enabled(settings, environ={}) is False

    def test_setting_false_keeps_enabled(self, settings: QSettings) -> None:
        settings.setValue(REDUCED_MOTION_KEY, False)
        assert motion_enabled(settings, environ={}) is True

    def test_setting_survives_ini_roundtrip(self, tmp_path: Path) -> None:
        # IniFormat hands the bool back as the string "true" after a reload.
        path = str(tmp_path / "roundtrip.ini")
        writer = QSettings(path, QSettings.Format.IniFormat)
        writer.setValue(REDUCED_MOTION_KEY, True)
        writer.sync()
        reader = QSettings(path, QSettings.Format.IniFormat)
        assert motion_enabled(reader, environ={}) is False

    @pytest.mark.parametrize("value", ["1", "true", "yes", "on", "TRUE", " On "])
    def test_env_truthy_disables(self, settings: QSettings, value: str) -> None:
        assert motion_enabled(settings, environ={REDUCED_MOTION_ENV: value}) is False

    @pytest.mark.parametrize("value", ["0", "false", "no", "off"])
    def test_env_falsy_overrides_setting(self, settings: QSettings, value: str) -> None:
        settings.setValue(REDUCED_MOTION_KEY, True)
        assert motion_enabled(settings, environ={REDUCED_MOTION_ENV: value}) is True

    def test_env_truthy_overrides_setting_false(self, settings: QSettings) -> None:
        settings.setValue(REDUCED_MOTION_KEY, False)
        assert motion_enabled(settings, environ={REDUCED_MOTION_ENV: "1"}) is False

    def test_env_empty_falls_back_to_setting(self, settings: QSettings) -> None:
        settings.setValue(REDUCED_MOTION_KEY, True)
        assert motion_enabled(settings, environ={REDUCED_MOTION_ENV: ""}) is False

    def test_env_unrecognised_falls_back_to_setting(self, settings: QSettings) -> None:
        settings.setValue(REDUCED_MOTION_KEY, True)
        assert motion_enabled(settings, environ={REDUCED_MOTION_ENV: "maybe"}) is False

    def test_env_unrecognised_without_setting_keeps_enabled(self, settings: QSettings) -> None:
        assert motion_enabled(settings, environ={REDUCED_MOTION_ENV: "maybe"}) is True

    def test_reads_process_environment_by_default(
        self, settings: QSettings, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(REDUCED_MOTION_ENV, "1")
        assert motion_enabled(settings) is False


# ---------------------------------------------------------------------------
# make_glow
# ---------------------------------------------------------------------------


class TestMakeGlow:
    def test_blur_radius_from_token(self, qapp) -> None:
        assert make_glow().blurRadius() == NEON_GLOW["blur_radius"]

    def test_color_from_token(self, qapp) -> None:
        color = make_glow().color()
        assert (color.red(), color.green(), color.blue(), color.alpha()) == NEON_GLOW["color_rgba"]

    def test_x_offset_from_token(self, qapp) -> None:
        assert make_glow().xOffset() == NEON_GLOW["x_offset"]

    def test_y_offset_from_token(self, qapp) -> None:
        assert make_glow().yOffset() == NEON_GLOW["y_offset"]

    def test_base_blur_constant_matches_token(self) -> None:
        assert NEON_GLOW["blur_radius"] == GLOW_BASE_BLUR


# ---------------------------------------------------------------------------
# ButtonGlow
# ---------------------------------------------------------------------------


@pytest.fixture
def button(qtbot) -> QPushButton:
    btn = QPushButton("Export")
    qtbot.addWidget(btn)
    return btn


def _send(glow: ButtonGlow, button: QPushButton, kind: QEvent.Type) -> None:
    """Deliver *kind* through the glow's event filter (no real mouse events, see section 9)."""
    glow.eventFilter(button, QEvent(kind))


class TestButtonGlowPresence:
    def test_enabled_button_gets_effect(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        assert isinstance(button.graphicsEffect(), QGraphicsDropShadowEffect)
        assert glow.effect is button.graphicsEffect()

    def test_disabled_button_gets_no_effect(self, button: QPushButton) -> None:
        button.setEnabled(False)
        glow = ButtonGlow(button)
        assert button.graphicsEffect() is None
        assert glow.effect is None

    def test_disabling_button_removes_effect(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        button.setEnabled(False)
        assert button.graphicsEffect() is None
        assert glow.effect is None

    def test_reenabling_button_restores_effect(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        button.setEnabled(False)
        button.setEnabled(True)
        assert isinstance(button.graphicsEffect(), QGraphicsDropShadowEffect)
        assert glow.effect is button.graphicsEffect()

    def test_set_enabled_false_removes_effect(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        glow.set_enabled(False)
        assert button.graphicsEffect() is None

    def test_set_enabled_true_restores_effect(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        glow.set_enabled(False)
        glow.set_enabled(True)
        assert isinstance(button.graphicsEffect(), QGraphicsDropShadowEffect)

    def test_reduced_motion_button_enable_adds_no_effect(self, button: QPushButton) -> None:
        button.setEnabled(False)
        glow = ButtonGlow(button)
        glow.set_enabled(False)
        button.setEnabled(True)
        assert button.graphicsEffect() is None

    def test_initial_blur_is_base(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        assert glow.effect is not None
        assert glow.effect.blurRadius() == GLOW_BASE_BLUR

    def test_effect_does_not_change_button_size_hint(self, button: QPushButton) -> None:
        before = button.sizeHint()
        ButtonGlow(button)
        assert button.sizeHint() == before


class TestButtonGlowTransitions:
    def test_transition_duration(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        assert glow._anim is not None
        assert glow._anim.duration() == GLOW_TRANSITION_MS

    def test_enter_animates_to_hover_blur(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        assert glow.target_blur() == GLOW_HOVER_BLUR
        assert glow.is_animating()

    def test_leave_animates_back_to_base_blur(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        _send(glow, button, QEvent.Type.Leave)
        assert glow.target_blur() == GLOW_BASE_BLUR

    def test_press_animates_to_press_blur(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        _send(glow, button, QEvent.Type.MouseButtonPress)
        assert glow.target_blur() == GLOW_PRESS_BLUR

    def test_release_while_hovered_returns_to_hover_blur(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        _send(glow, button, QEvent.Type.MouseButtonPress)
        _send(glow, button, QEvent.Type.MouseButtonRelease)
        assert glow.target_blur() == GLOW_HOVER_BLUR

    def test_release_after_leave_returns_to_base_blur(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        _send(glow, button, QEvent.Type.MouseButtonPress)
        _send(glow, button, QEvent.Type.Leave)
        _send(glow, button, QEvent.Type.MouseButtonRelease)
        assert glow.target_blur() == GLOW_BASE_BLUR

    def test_transition_reaches_hover_blur(self, qtbot, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        qtbot.waitUntil(lambda: not glow.is_animating(), timeout=2000)
        assert glow.effect is not None
        assert glow.effect.blurRadius() == pytest.approx(GLOW_HOVER_BLUR)

    def test_no_transition_without_events(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        assert not glow.is_animating()

    def test_reduced_motion_enter_starts_no_animation(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        glow.set_enabled(False)
        _send(glow, button, QEvent.Type.Enter)
        assert not glow.is_animating()
        assert glow.target_blur() is None

    def test_disabled_button_enter_starts_no_animation(self, button: QPushButton) -> None:
        button.setEnabled(False)
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        assert not glow.is_animating()

    def test_set_enabled_false_stops_running_transition(self, button: QPushButton) -> None:
        glow = ButtonGlow(button)
        _send(glow, button, QEvent.Type.Enter)
        assert glow.is_animating()
        glow.set_enabled(False)
        assert not glow.is_animating()


# ---------------------------------------------------------------------------
# FocusGlow
# ---------------------------------------------------------------------------


class _Form(QWidget):
    """Root with one control of every kind FocusGlow distinguishes."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.line_edit = QLineEdit()
        self.combo = QComboBox()
        self.combo.addItems(["a", "b"])
        self.date_edit = QDateEdit()
        self.button = QPushButton("Go")
        for w in (self.line_edit, self.combo, self.date_edit, self.button):
            layout.addWidget(w)


@pytest.fixture
def form(qtbot) -> _Form:
    w = _Form()
    qtbot.addWidget(w)
    return w


@pytest.fixture
def focus_glow(form: _Form) -> Generator[FocusGlow, None, None]:
    glow = FocusGlow(form)
    yield glow
    glow.detach()


def _inner_line_edit(date_edit: QDateEdit) -> QLineEdit:
    inner = date_edit.findChild(QLineEdit)
    assert inner is not None
    return cast(QLineEdit, inner)


class TestFocusGlowTarget:
    def test_line_edit_is_target(self, form: _Form) -> None:
        assert FocusGlow.glow_target(form.line_edit) is form.line_edit

    def test_combo_is_target(self, form: _Form) -> None:
        assert FocusGlow.glow_target(form.combo) is form.combo

    def test_date_edit_inner_line_edit_is_lifted(self, form: _Form) -> None:
        assert FocusGlow.glow_target(_inner_line_edit(form.date_edit)) is form.date_edit

    def test_button_is_not_target(self, form: _Form) -> None:
        assert FocusGlow.glow_target(form.button) is None

    def test_none_is_not_target(self) -> None:
        assert FocusGlow.glow_target(None) is None


class TestFocusGlowBehaviour:
    def test_line_edit_focus_in_gets_glow(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow._on_focus_changed(None, form.line_edit)
        assert isinstance(form.line_edit.graphicsEffect(), QGraphicsDropShadowEffect)
        assert focus_glow.target is form.line_edit

    def test_focus_out_removes_glow(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow._on_focus_changed(None, form.line_edit)
        focus_glow._on_focus_changed(form.line_edit, None)
        assert form.line_edit.graphicsEffect() is None
        assert focus_glow.target is None

    def test_focus_moves_glow_to_next_control(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow._on_focus_changed(None, form.line_edit)
        focus_glow._on_focus_changed(form.line_edit, form.combo)
        assert form.line_edit.graphicsEffect() is None
        assert isinstance(form.combo.graphicsEffect(), QGraphicsDropShadowEffect)

    def test_combo_focus_in_gets_glow(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow._on_focus_changed(None, form.combo)
        assert isinstance(form.combo.graphicsEffect(), QGraphicsDropShadowEffect)

    def test_date_edit_inner_focus_glows_date_edit(
        self, form: _Form, focus_glow: FocusGlow
    ) -> None:
        inner = _inner_line_edit(form.date_edit)
        focus_glow._on_focus_changed(None, inner)
        assert isinstance(form.date_edit.graphicsEffect(), QGraphicsDropShadowEffect)
        assert inner.graphicsEffect() is None

    def test_button_focus_gets_no_glow(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow._on_focus_changed(None, form.button)
        assert form.button.graphicsEffect() is None
        assert focus_glow.target is None

    def test_widget_outside_root_gets_no_glow(self, qtbot, focus_glow: FocusGlow) -> None:
        outsider = QLineEdit()
        qtbot.addWidget(outsider)
        focus_glow._on_focus_changed(None, outsider)
        assert outsider.graphicsEffect() is None

    def test_disabled_controller_adds_no_glow(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow.set_enabled(False)
        focus_glow._on_focus_changed(None, form.line_edit)
        assert form.line_edit.graphicsEffect() is None

    def test_disabling_removes_active_glow(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow._on_focus_changed(None, form.line_edit)
        focus_glow.set_enabled(False)
        assert form.line_edit.graphicsEffect() is None
        assert not focus_glow.is_enabled()

    def test_enabled_by_default(self, focus_glow: FocusGlow) -> None:
        assert focus_glow.is_enabled()

    def test_follows_app_focus_changed_signal(self, form: _Form, focus_glow: FocusGlow) -> None:
        app = cast(QApplication, QApplication.instance())
        app.focusChanged.emit(None, form.line_edit)
        assert isinstance(form.line_edit.graphicsEffect(), QGraphicsDropShadowEffect)
        app.focusChanged.emit(form.line_edit, None)

    def test_detach_stops_following_focus(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow.detach()
        app = cast(QApplication, QApplication.instance())
        app.focusChanged.emit(None, form.line_edit)
        assert form.line_edit.graphicsEffect() is None

    def test_detach_removes_active_glow(self, form: _Form, focus_glow: FocusGlow) -> None:
        focus_glow._on_focus_changed(None, form.line_edit)
        focus_glow.detach()
        assert form.line_edit.graphicsEffect() is None

    def test_detach_twice_is_safe(self, focus_glow: FocusGlow) -> None:
        focus_glow.detach()
        focus_glow.detach()

    def test_glow_does_not_change_line_edit_size_hint(
        self, form: _Form, focus_glow: FocusGlow
    ) -> None:
        before = form.line_edit.sizeHint()
        focus_glow._on_focus_changed(None, form.line_edit)
        assert form.line_edit.sizeHint() == before
