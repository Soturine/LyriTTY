"""Motion of the interface: short, cancellable, and never in charge of anything.

Nothing here knows about the song. State changes first and at once; an animation only shows the way there, so a
click during one is never lost and turning motion off changes no behaviour.
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from PySide6.QtCore import QAbstractAnimation, QEasingCurve, QObject, Qt, QVariantAnimation
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget

FAST, SLOW = 110, 180
_wanted = True


def set_enabled(on: bool) -> None:
    """The person's own setting. Windows' "show animations" switch also counts."""
    global _wanted
    _wanted = on


def enabled() -> bool:
    return _wanted and _system_allows()


def _system_allows() -> bool:
    if sys.platform != "win32":
        return True
    import ctypes

    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)  # SPI_GETCLIENTAREAANIMATION
    return bool(on.value)


def run(
    owner: QObject,
    step: Callable[[float], None],
    *,
    start: float = 0.0,
    end: float = 1.0,
    ms: int = SLOW,
    done: Callable[[], None] | None = None,
) -> None:
    """Call `step` from `start` to `end`. A new run on the same owner replaces the one in progress."""
    stop(owner)
    if not enabled():
        step(end)
        if done is not None:
            done()
        return
    a = QVariantAnimation(owner)
    a.setObjectName("motion")
    a.setStartValue(float(start))
    a.setEndValue(float(end))
    a.setDuration(ms)
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    a.valueChanged.connect(step)
    if done is not None:
        a.finished.connect(done)
    a.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)


def stop(owner: QObject) -> None:
    for a in owner.findChildren(QVariantAnimation, "motion", Qt.FindChildOption.FindDirectChildrenOnly):
        a.blockSignals(True)
        a.setObjectName("")
        a.stop()
        a.deleteLater()


class _Veil(QLabel):
    """A picture of how a widget looked, fading away on top of how it looks now."""

    def __init__(self, over: QWidget, picture: QPixmap) -> None:
        super().__init__(over)
        self.setObjectName("veil")
        self.setPixmap(picture)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(over.rect())
        self._fade = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._fade)
        self.show()
        self.raise_()


def dissolve_from(widget: QWidget, before: QWidget) -> None:
    """`widget` has just taken the place of `before`: let the old one fade out over it."""
    if enabled() and widget.isVisible() and before.width() > 1:
        veil = _Veil(widget, before.grab())
        run(veil, veil._fade.setOpacity, start=1.0, end=0.0, ms=FAST, done=veil.deleteLater)


def crossfade(widget: QWidget, change: Callable[[], None], *, ms: int = SLOW) -> None:
    """Make a change at once and dissolve from the old picture to the new one."""
    for old in widget.findChildren(_Veil, options=Qt.FindChildOption.FindDirectChildrenOnly):
        stop(old)
        old.hide()
        old.deleteLater()
    if not enabled() or not widget.isVisible() or widget.width() < 2:
        change()
        return
    picture = widget.grab()
    change()
    veil = _Veil(widget, picture)
    run(veil, veil._fade.setOpacity, start=1.0, end=0.0, ms=ms, done=veil.deleteLater)
