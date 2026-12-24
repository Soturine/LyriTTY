"""Small shared widgets."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QIcon, QPixmap, QValidator
from PySide6.QtWidgets import QColorDialog, QLabel, QPushButton, QSpinBox, QWidget

from lyritty.domain.cues import MAX_TIME_MS
from lyritty.studio import style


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


class ColorButton(QPushButton):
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


def primary(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setProperty("primary", True)
    return button


def human_size(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MB" if n >= 1024 * 1024 else f"{max(1, n // 1024)} KB"


__all__ = ["ColorButton", "TimeSpin", "human_size", "muted", "parse_timecode", "primary", "timecode"]
