"""Small pill-shaped status indicator (JWE-37) with an animated spinner (JWE-40)."""

from __future__ import annotations

from typing import cast

from PySide6.QtCore import QAbstractAnimation, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QHideEvent, QPainter, QPaintEvent, QPen, QShowEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from jwe.gui.motion import SPINNER_MS
from jwe.gui.theme.tokens import Accent

_INDICATOR_SZ = 8
_SPINNER_SZ = 12
_SPINNER_PEN = 2.0
# Track alpha mirrors the former QSS ring border rgba(34,211,238,0.22).
_SPINNER_TRACK_ALPHA = 0.22
# Fixed chip height; app.qss rounds #chip with border-radius 12px (= half).
# Qt drops QSS radii whose sum exceeds the widget size (no rounding at all),
# so the CSS "999px" pill trick draws square corners; the two values must match.
_CHIP_HEIGHT = 24


class _Spinner(QWidget):
    """12x12 ring with a rotating accent arc (JWE-40).

    The arc is the CSS ``border-top-color`` quarter of the prototype's
    ``.spin`` ring. It rotates only while started, motion is enabled and the
    widget is shown; otherwise it is painted static at angle 0, so turning
    motion off changes no geometry.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("chipSpinner")
        self.setFixedSize(_SPINNER_SZ, _SPINNER_SZ)
        self._angle = 0.0
        self._running = False
        self._motion = True
        self._shown = False
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(360.0)
        self._anim.setDuration(SPINNER_MS)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._on_angle)

    @property
    def angle(self) -> float:
        """Current rotation of the arc in degrees."""
        return self._angle

    def start(self) -> None:
        """Request rotation (runs while motion is enabled and the widget is shown)."""
        self._running = True
        self._sync()

    def stop(self) -> None:
        """Stop rotating and return to the static angle."""
        self._running = False
        self._sync()

    def set_motion_enabled(self, enabled: bool) -> None:
        """Allow or forbid the rotation (reduced-motion switch)."""
        self._motion = enabled
        self._sync()

    def is_animating(self) -> bool:
        """True while the rotation animation is running."""
        return self._anim.state() == QAbstractAnimation.State.Running

    def showEvent(self, event: QShowEvent) -> None:
        self._shown = True
        self._sync()
        super().showEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        self._shown = False
        self._sync()
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        inset = _SPINNER_PEN / 2
        rect = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        accent = QColor(Accent.BASE)
        track = QColor(accent)
        track.setAlphaF(_SPINNER_TRACK_ALPHA)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(track, _SPINNER_PEN))
        painter.drawEllipse(rect)
        center = rect.center()
        painter.translate(center)
        painter.rotate(self._angle)
        painter.translate(-center)
        painter.setPen(QPen(accent, _SPINNER_PEN))
        # Qt angles are 1/16 degree, counter-clockwise from 3 o'clock: 45..135
        # degrees is the top quarter, matching the CSS border-top arc.
        painter.drawArc(rect, 45 * 16, 90 * 16)
        painter.end()

    def _on_angle(self, value: object) -> None:
        self._angle = float(cast(float, value))
        self.update()

    def _sync(self) -> None:
        want = self._running and self._motion and self._shown
        if want and not self.is_animating():
            self._anim.start()
        elif not want:
            if self.is_animating():
                self._anim.stop()
            if self._angle != 0.0:
                self._angle = 0.0
                self.update()


class Chip(QFrame):
    """Pill with an optional leading indicator and a label.

    ``variant`` is a dynamic property (``ok`` | ``error`` | ``testing`` |
    ``neutral``) driving colors via QSS; the leading indicator is a solid
    dot for ``ok`` and a spinner ring for ``testing``, which rotates while
    motion is enabled (JWE-40) and stays static otherwise.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("chip")
        self.setProperty("variant", "neutral")
        self.setFixedHeight(_CHIP_HEIGHT)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        self._dot = QLabel()
        self._dot.setObjectName("chipDot")
        self._dot.setFixedSize(_INDICATOR_SZ, _INDICATOR_SZ)
        self._dot.hide()

        self._spinner = _Spinner()
        self._spinner.hide()

        self._label = QLabel()
        self._label.setObjectName("chipLabel")

        layout.addWidget(self._dot)
        layout.addWidget(self._spinner)
        layout.addWidget(self._label)

    def set_state(self, variant: str, label: str) -> None:
        """Set the chip's variant (ok|error|testing|neutral) and label text."""
        self.setProperty("variant", variant)
        self._label.setText(label.upper())
        self._dot.setVisible(variant == "ok")
        self._spinner.setVisible(variant == "testing")
        if variant == "testing":
            self._spinner.start()
        else:
            self._spinner.stop()
        self.style().unpolish(self)
        self.style().polish(self)
        # The label's color rule is a descendant selector on the chip's
        # variant; Qt does not re-polish children, so do it explicitly.
        self._label.style().unpolish(self._label)
        self._label.style().polish(self._label)

    def set_motion_enabled(self, enabled: bool) -> None:
        """Allow or forbid the spinner rotation (reduced-motion switch)."""
        self._spinner.set_motion_enabled(enabled)

    def stop_animation(self) -> None:
        """Stop the spinner rotation (teardown; the ring stays as painted)."""
        self._spinner.stop()
