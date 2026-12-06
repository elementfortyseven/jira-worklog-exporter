"""Motion layer helpers (JWE-40): reduced-motion flag and additive neon glow.

Everything in here is polish on top of an app that already looks correct fully
static: the flag returned by :func:`motion_enabled` switches every animation
and graphics effect off, and nothing here changes widget geometry, so turning
motion off never shifts the layout.
"""

from __future__ import annotations

import contextlib
import logging
import os
from collections.abc import Mapping
from typing import cast

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QObject,
    QPropertyAnimation,
    QSettings,
)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QGraphicsDropShadowEffect,
    QLineEdit,
    QPushButton,
    QWidget,
)

from jwe.gui.theme.tokens import NEON_GLOW

logger = logging.getLogger(__name__)

# Environment variable that overrides the QSettings flag (1/true/yes/on = reduce).
REDUCED_MOTION_ENV = "JWE_REDUCED_MOTION"
# QSettings key of the persistent flag (bool, default false = motion on).
REDUCED_MOTION_KEY = "ui/reduced_motion"

# Timing values ported from docs/design/styles.css.
MARQUEE_MS = 1300  # @keyframes jwe-marquee, 1.3s ease-in-out
MARQUEE_SEGMENT = 0.38  # .progress__bar width: 38%
SPINNER_MS = 700  # @keyframes jwe-spin, .7s linear
CARET_BLINK_MS = 500  # jwe-blink 1s steps(1): half on, half off
GLOW_TRANSITION_MS = 150  # .btn transition: all .15s

# Glow strength (QGraphicsDropShadowEffect blur radius) per button state.
GLOW_BASE_BLUR = cast(int, NEON_GLOW["blur_radius"])
GLOW_HOVER_BLUR = 30
GLOW_PRESS_BLUR = 14

_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"0", "false", "no", "off"})

# Controls that get the focus glow; embedded line edits are lifted to these.
_FOCUS_TYPES = (QLineEdit, QComboBox, QAbstractSpinBox)


def _parse_flag(value: object) -> bool | None:
    """Parse a bool-ish value; None when it is empty or not recognised."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _TRUE:
            return True
        if text in _FALSE:
            return False
    return None


def motion_enabled(settings: QSettings, environ: Mapping[str, str] | None = None) -> bool:
    """Return True when animations and glow effects should run.

    ``JWE_REDUCED_MOTION`` wins when it holds a recognised value; otherwise the
    ``ui/reduced_motion`` QSettings flag decides. IniFormat stores bools as
    strings, so both forms are accepted. Default: motion on.
    """
    env = os.environ if environ is None else environ
    reduced = _parse_flag(env.get(REDUCED_MOTION_ENV, ""))
    if reduced is None:
        reduced = _parse_flag(settings.value(REDUCED_MOTION_KEY, False))
    enabled = reduced is not True
    logger.debug("Motion layer %s", "enabled" if enabled else "disabled (reduced motion)")
    return enabled


def make_glow(parent: QObject | None = None) -> QGraphicsDropShadowEffect:
    """Build the neon glow effect from the NEON_GLOW token."""
    effect = QGraphicsDropShadowEffect(parent)
    effect.setBlurRadius(GLOW_BASE_BLUR)
    effect.setColor(QColor(*cast(tuple[int, int, int, int], NEON_GLOW["color_rgba"])))
    effect.setXOffset(cast(int, NEON_GLOW["x_offset"]))
    effect.setYOffset(cast(int, NEON_GLOW["y_offset"]))
    return effect


class ButtonGlow(QObject):
    """Additive neon glow on a primary button, with hover/press transitions.

    The glow exists only while the button is enabled and motion is on. Enter,
    Leave, press and release animate the blur radius over GLOW_TRANSITION_MS,
    which QSS state selectors cannot express.
    """

    def __init__(self, button: QPushButton, parent: QObject | None = None) -> None:
        super().__init__(parent if parent is not None else button)
        self._button = button
        self._enabled = True
        self._hovered = False
        self._effect: QGraphicsDropShadowEffect | None = None
        self._anim: QPropertyAnimation | None = None
        button.installEventFilter(self)
        self._sync()

    @property
    def effect(self) -> QGraphicsDropShadowEffect | None:
        """The installed glow effect, or None while the glow is off."""
        return self._effect

    def set_enabled(self, enabled: bool) -> None:
        """Turn the glow on or off (reduced-motion switch)."""
        self._enabled = enabled
        self._sync()

    def is_animating(self) -> bool:
        """True while a hover/press transition is running."""
        return self._anim is not None and self._anim.state() == QAbstractAnimation.State.Running

    def target_blur(self) -> float | None:
        """End value of the current transition, or None without a glow."""
        if self._anim is None:
            return None
        return float(cast(float, self._anim.endValue()))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._button:
            kind = event.type()
            if kind == QEvent.Type.EnabledChange:
                self._sync()
            elif kind == QEvent.Type.Enter:
                self._hovered = True
                self._animate_to(GLOW_HOVER_BLUR)
            elif kind == QEvent.Type.Leave:
                self._hovered = False
                self._animate_to(GLOW_BASE_BLUR)
            elif kind == QEvent.Type.MouseButtonPress:
                self._animate_to(GLOW_PRESS_BLUR)
            elif kind == QEvent.Type.MouseButtonRelease:
                self._animate_to(GLOW_HOVER_BLUR if self._hovered else GLOW_BASE_BLUR)
        return super().eventFilter(watched, event)

    def _sync(self) -> None:
        want = self._enabled and self._button.isEnabled()
        if want and self._effect is None:
            effect = make_glow(self._button)
            anim = QPropertyAnimation(effect, b"blurRadius", effect)
            anim.setDuration(GLOW_TRANSITION_MS)
            anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            anim.setEndValue(float(GLOW_BASE_BLUR))
            self._effect = effect
            self._anim = anim
            self._button.setGraphicsEffect(effect)
        elif not want and self._effect is not None:
            if self._anim is not None:
                self._anim.stop()
            self._anim = None
            self._effect = None
            # Qt deletes the old effect (and its child animation) here.
            self._button.setGraphicsEffect(None)  # type: ignore[arg-type]

    def _animate_to(self, blur: float) -> None:
        if self._effect is None or self._anim is None:
            return
        self._anim.stop()
        self._anim.setStartValue(self._effect.blurRadius())
        self._anim.setEndValue(float(blur))
        self._anim.start()


class FocusGlow(QObject):
    """Neon glow on the focused input control inside *root*.

    Follows ``QApplication.focusChanged``; the glow is additive to the QSS
    ``:focus`` border. Line edits embedded in a QComboBox or QAbstractSpinBox
    (e.g. QDateEdit) are lifted to that control. Call :meth:`detach` before
    *root* closes so the app-wide signal no longer reaches it.
    """

    def __init__(self, root: QWidget, parent: QObject | None = None) -> None:
        super().__init__(parent if parent is not None else root)
        self._root = root
        self._enabled = True
        self._target: QWidget | None = None
        self._app: QApplication | None = None
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.focusChanged.connect(self._on_focus_changed)
            self._app = app

    @property
    def target(self) -> QWidget | None:
        """The widget currently carrying the focus glow, if any."""
        return self._target

    def is_enabled(self) -> bool:
        """True while the focus glow is switched on."""
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        """Turn the focus glow on or off (reduced-motion switch)."""
        self._enabled = enabled
        if enabled:
            self._on_focus_changed(None, QApplication.focusWidget())
        else:
            self._clear()

    def detach(self) -> None:
        """Disconnect from QApplication.focusChanged and drop any active glow."""
        if self._app is not None:
            with contextlib.suppress(RuntimeError):
                self._app.focusChanged.disconnect(self._on_focus_changed)
            self._app = None
        self._clear()

    @staticmethod
    def glow_target(widget: QWidget | None) -> QWidget | None:
        """Return the control that should glow when *widget* has focus."""
        if widget is None:
            return None
        parent = widget.parentWidget()
        if isinstance(parent, (QComboBox, QAbstractSpinBox)):
            widget = parent
        return widget if isinstance(widget, _FOCUS_TYPES) else None

    def _on_focus_changed(self, old: QWidget | None, new: QWidget | None) -> None:
        self._clear()
        if not self._enabled:
            return
        target = self.glow_target(new)
        if target is None or not self._root.isAncestorOf(target):
            return
        target.setGraphicsEffect(make_glow(target))
        self._target = target

    def _clear(self) -> None:
        target, self._target = self._target, None
        if target is not None:
            # The widget may already be destroyed when the window tears down.
            with contextlib.suppress(RuntimeError):
                target.setGraphicsEffect(None)  # type: ignore[arg-type]
