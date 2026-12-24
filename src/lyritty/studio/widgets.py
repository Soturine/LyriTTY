"""Small shared widgets."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QEnterEvent, QIcon, QPainter, QPaintEvent, QPixmap, QValidator
from PySide6.QtWidgets import QColorDialog, QLabel, QPushButton, QSizePolicy, QSpinBox, QVBoxLayout, QWidget

from lyritty.domain.cues import MAX_TIME_MS
from lyritty.studio import anim, style
from lyritty.studio.icons import icon


def timecode(ms: int) -> str:
    sign, ms = ("-" if ms < 0 else ""), abs(int(ms))
    return f"{sign}{ms // 60_000}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def parse_timecode(text: str) -> int | None:
    m = re.fullmatch(r"\s*(?:(\d{1,4}):)?(\d{1,6})(?:[.,](\d{0,3}))?\s*", text)
    if not m or (m[1] and int(m[2]) >= 60):
        return None
    return (int(m[1] or 0) * 60 + int(m[2])) * 1000 + int((m[3] or "0").ljust(3, "0"))


class TimeSpin(QSpinBox):
    """Milliseconds shown as m:ss.mmm; arrows move 10 ms, Page Up/Down 100 ms."""

    def __init__(self, name: str) -> None:
        super().__init__()
        self.setRange(0, MAX_TIME_MS)
        self.setSingleStep(10)
        self.setFont(style.mono(10))
        self.setKeyboardTracking(False)
        self.setAccessibleName(name)

    def textFromValue(self, value: int) -> str:
        return timecode(value)

    def valueFromText(self, text: str) -> int:
        return parse_timecode(text) or 0

    def validate(self, text: str, pos: int) -> Any:
        if parse_timecode(text) is not None:
            return QValidator.State.Acceptable, text, pos
        ok = re.fullmatch(r"[\d:., ]*", text)
        return (QValidator.State.Intermediate if ok else QValidator.State.Invalid), text, pos


class Button(QPushButton):
    """A push button that warms up under the pointer instead of switching color."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._warmth = 0.0

    def _warm(self, value: float) -> None:
        self._warmth = value
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:
        anim.run(self, self._warm, start=self._warmth, end=1.0, ms=anim.FAST)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        anim.run(self, self._warm, start=self._warmth, end=0.0, ms=anim.FAST)
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        if self._warmth > 0 and self.isEnabled() and not self.isDown():
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, round(24 * self._warmth)))
            p.drawRoundedRect(QRectF(self.rect()), 6, 6)


def quiet(name: str, label: str) -> Button:
    """An icon on its own. The label is what a screen reader says and what the tooltip shows."""
    b = Button()
    b.setProperty("quiet", True)
    b.setIcon(icon(name, on=style.ACCENT))
    b.setIconSize(QSize(18, 18))
    b.setAccessibleName(label)
    b.setToolTip(label)
    return b


class Section(QWidget):
    """A heading that opens and closes what is under it."""

    def __init__(self, title: str, body: QWidget, *, open_: bool = False) -> None:
        super().__init__()
        self.head, self.body = Button(title), body
        self.head.setProperty("section", True)
        self.head.setCheckable(True)
        self.head.setIconSize(QSize(16, 16))
        self.head.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.head)
        box.addWidget(body)
        self.head.setChecked(open_)
        body.setVisible(open_)
        self._point(open_)
        self.head.toggled.connect(self._toggle)

    def _point(self, on: bool) -> None:
        self.head.setIcon(icon("chevron_down" if on else "chevron", style.MUTED))

    def _toggle(self, on: bool) -> None:
        self._point(on)
        full = self.body.sizeHint().height()
        now = self.body.height() if self.body.isVisible() else 0
        self.body.setVisible(True)

        def settle() -> None:
            self.body.setMaximumHeight(16_777_215)
            self.body.setVisible(on)

        anim.run(self, lambda h: self.body.setMaximumHeight(round(h)), start=now, end=full if on else 0, done=settle)


class ColorButton(Button):
    picked = Signal(str)

    def __init__(self, name: str) -> None:
        super().__init__()
        self._name = name
        self._color = "#000000"
        self.clicked.connect(self._choose)

    def set_color(self, color: str) -> None:
        self._color = color
        swatch = QPixmap(28, 16)
        swatch.fill(QColor(color))
        self.setIcon(QIcon(swatch))
        self.setText(color.upper())
        self.setAccessibleName(f"{self._name}: {color}")

    def _choose(self) -> None:
        color = QColorDialog.getColor(QColor(self._color), self, self._name)
        if color.isValid():
            self.picked.emit(color.name())


def muted(text: str, parent: QWidget | None = None) -> QLabel:
    label = QLabel(text, parent)
    label.setProperty("muted", True)
    label.setWordWrap(True)
    return label


def heading(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("heading", True)
    return label


def primary(text: str) -> Button:
    button = Button(text)
    button.setProperty("primary", True)
    return button


def human_size(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MB" if n >= 1024 * 1024 else f"{max(1, n // 1024)} KB"


__all__ = [
    "Button", "ColorButton", "Section", "TimeSpin", "heading", "human_size", "muted", "parse_timecode", "primary",
    "quiet", "timecode",
]  # fmt: skip
