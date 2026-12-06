"""Offscreen tests for Chip (JWE-37) and its animated spinner (JWE-40)."""

from __future__ import annotations

import importlib.resources
from collections.abc import Generator

import pytest
from PySide6.QtGui import QPalette

from jwe.gui.motion import SPINNER_MS
from jwe.gui.theme.tokens import Accent, Status, Text, qss_vars
from jwe.gui.widgets.chip import Chip

# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def chip(qtbot) -> Chip:
    w = Chip()
    qtbot.addWidget(w)
    return w


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------


class TestConstruction:
    def test_objectname_is_chip(self, chip: Chip) -> None:
        assert chip.objectName() == "chip"

    def test_default_variant_is_neutral(self, chip: Chip) -> None:
        assert chip.property("variant") == "neutral"

    def test_default_dot_hidden(self, chip: Chip) -> None:
        assert chip._dot.isHidden()

    def test_default_spinner_hidden(self, chip: Chip) -> None:
        assert chip._spinner.isHidden()


# ---------------------------------------------------------------------------
# set_state
# ---------------------------------------------------------------------------


class TestSetState:
    def test_ok_sets_variant_property(self, chip: Chip) -> None:
        chip.set_state("ok", "Connected")
        assert chip.property("variant") == "ok"

    def test_ok_sets_uppercased_label(self, chip: Chip) -> None:
        chip.set_state("ok", "Connected")
        assert chip._label.text() == "CONNECTED"

    def test_ok_shows_dot(self, chip: Chip) -> None:
        chip.set_state("ok", "Connected")
        assert not chip._dot.isHidden()

    def test_ok_does_not_show_spinner(self, chip: Chip) -> None:
        chip.set_state("ok", "Connected")
        assert chip._spinner.isHidden()

    def test_testing_sets_variant_property(self, chip: Chip) -> None:
        chip.set_state("testing", "Testing")
        assert chip.property("variant") == "testing"

    def test_testing_shows_spinner(self, chip: Chip) -> None:
        chip.set_state("testing", "Testing")
        assert not chip._spinner.isHidden()

    def test_testing_does_not_show_dot(self, chip: Chip) -> None:
        chip.set_state("testing", "Testing")
        assert chip._dot.isHidden()

    def test_error_sets_variant_property(self, chip: Chip) -> None:
        chip.set_state("error", "Error")
        assert chip.property("variant") == "error"

    def test_error_shows_neither_indicator(self, chip: Chip) -> None:
        chip.set_state("error", "Error")
        assert chip._dot.isHidden()
        assert chip._spinner.isHidden()

    def test_switching_from_ok_to_testing_hides_dot(self, chip: Chip) -> None:
        chip.set_state("ok", "Connected")
        chip.set_state("testing", "Testing")
        assert chip._dot.isHidden()
        assert not chip._spinner.isHidden()


# ---------------------------------------------------------------------------
# Animated spinner (JWE-40)
# ---------------------------------------------------------------------------


@pytest.fixture
def shown_chip(qtbot) -> Generator[Chip, None, None]:
    """A visible chip: the spinner rotates only while it is shown."""
    w = Chip()
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    yield w
    w.stop_animation()


class TestSpinnerWidget:
    def test_spinner_objectname(self, chip: Chip) -> None:
        assert chip._spinner.objectName() == "chipSpinner"

    def test_spinner_width(self, chip: Chip) -> None:
        assert chip._spinner.width() == 12

    def test_spinner_height(self, chip: Chip) -> None:
        assert chip._spinner.height() == 12

    def test_spinner_duration_matches_prototype(self, chip: Chip) -> None:
        assert chip._spinner._anim.duration() == SPINNER_MS

    def test_spinner_loops_forever(self, chip: Chip) -> None:
        assert chip._spinner._anim.loopCount() == -1

    def test_spinner_idle_after_construction(self, chip: Chip) -> None:
        assert not chip._spinner.is_animating()

    def test_spinner_static_angle_is_zero(self, chip: Chip) -> None:
        assert chip._spinner.angle == 0.0


class TestSpinnerAnimation:
    def test_testing_starts_rotation(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        assert shown_chip._spinner.is_animating()

    def test_rotation_advances_angle(self, qtbot, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        qtbot.waitUntil(lambda: shown_chip._spinner.angle > 0.0, timeout=2000)

    def test_testing_to_ok_stops_rotation(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        shown_chip.set_state("ok", "Connected")
        assert not shown_chip._spinner.is_animating()

    def test_testing_to_error_stops_rotation(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        shown_chip.set_state("error", "Error")
        assert not shown_chip._spinner.is_animating()

    def test_testing_to_neutral_stops_rotation(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        shown_chip.set_state("neutral", "Idle")
        assert not shown_chip._spinner.is_animating()

    def test_stopping_resets_angle(self, qtbot, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        qtbot.waitUntil(lambda: shown_chip._spinner.angle > 0.0, timeout=2000)
        shown_chip.set_state("ok", "Connected")
        assert shown_chip._spinner.angle == 0.0

    def test_ok_does_not_rotate(self, shown_chip: Chip) -> None:
        shown_chip.set_state("ok", "Connected")
        assert not shown_chip._spinner.is_animating()

    def test_error_does_not_rotate(self, shown_chip: Chip) -> None:
        shown_chip.set_state("error", "Error")
        assert not shown_chip._spinner.is_animating()

    def test_hidden_chip_does_not_rotate(self, chip: Chip) -> None:
        chip.set_state("testing", "Testing")
        assert not chip._spinner.is_animating()

    def test_hiding_chip_pauses_rotation(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        shown_chip.hide()
        assert not shown_chip._spinner.is_animating()

    def test_showing_chip_again_resumes_rotation(self, qtbot, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        shown_chip.hide()
        shown_chip.show()
        qtbot.waitExposed(shown_chip)
        assert shown_chip._spinner.is_animating()

    def test_stop_animation_stops_rotation(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        assert shown_chip._spinner.is_animating()
        shown_chip.stop_animation()
        assert not shown_chip._spinner.is_animating()


class TestSpinnerReducedMotion:
    def test_reduced_motion_testing_does_not_rotate(self, shown_chip: Chip) -> None:
        shown_chip.set_motion_enabled(False)
        shown_chip.set_state("testing", "Testing")
        assert not shown_chip._spinner.is_animating()

    def test_reduced_motion_testing_still_shows_spinner(self, shown_chip: Chip) -> None:
        shown_chip.set_motion_enabled(False)
        shown_chip.set_state("testing", "Testing")
        assert shown_chip._spinner.isVisible()

    def test_disabling_motion_stops_running_spinner(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        shown_chip.set_motion_enabled(False)
        assert not shown_chip._spinner.is_animating()

    def test_reenabling_motion_resumes_spinner(self, shown_chip: Chip) -> None:
        shown_chip.set_state("testing", "Testing")
        shown_chip.set_motion_enabled(False)
        shown_chip.set_motion_enabled(True)
        assert shown_chip._spinner.is_animating()

    def test_reenabling_motion_outside_testing_does_not_rotate(self, shown_chip: Chip) -> None:
        shown_chip.set_state("ok", "Connected")
        shown_chip.set_motion_enabled(False)
        shown_chip.set_motion_enabled(True)
        assert not shown_chip._spinner.is_animating()

    def test_size_hint_same_with_motion_off(self, chip: Chip) -> None:
        chip.set_state("testing", "Testing")
        animated = chip.sizeHint()
        chip.set_motion_enabled(False)
        assert chip.sizeHint() == animated


# ---------------------------------------------------------------------------
# Label color follows the variant (bugfix: label was never re-polished)
# ---------------------------------------------------------------------------


@pytest.fixture
def themed_chip(qtbot) -> Chip:
    """Chip carrying the real app stylesheet, so variant rules resolve."""
    template = (
        importlib.resources.files("jwe.gui.theme").joinpath("app.qss").read_text(encoding="utf-8")
    )
    w = Chip()
    w.setStyleSheet(template % qss_vars())
    qtbot.addWidget(w)
    w.ensurePolished()
    w._label.ensurePolished()
    return w


def _label_color(chip: Chip) -> str:
    return chip._label.palette().color(QPalette.ColorRole.WindowText).name().upper()


class TestLabelColorFollowsVariant:
    def test_neutral_label_uses_secondary_text(self, themed_chip: Chip) -> None:
        assert _label_color(themed_chip) == Text.SECONDARY

    def test_ok_label_uses_status_ok(self, themed_chip: Chip) -> None:
        themed_chip.set_state("ok", "Ready")
        assert _label_color(themed_chip) == Status.OK

    def test_error_label_uses_status_err(self, themed_chip: Chip) -> None:
        themed_chip.set_state("error", "Error")
        assert _label_color(themed_chip) == Status.ERR

    def test_testing_label_uses_accent(self, themed_chip: Chip) -> None:
        themed_chip.set_state("testing", "Testing")
        assert _label_color(themed_chip) == Accent.BASE

    def test_switching_ok_to_error_recolors_label(self, themed_chip: Chip) -> None:
        themed_chip.set_state("ok", "Ready")
        themed_chip.set_state("error", "Error")
        assert _label_color(themed_chip) == Status.ERR

    def test_neutral_after_ok_restores_secondary_text(self, themed_chip: Chip) -> None:
        themed_chip.set_state("ok", "Ready")
        themed_chip.set_state("neutral", "3 selected")
        assert _label_color(themed_chip) == Text.SECONDARY
