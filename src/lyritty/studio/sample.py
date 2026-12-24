"""Small moving samples of a theme, drawn by the same painter as the video."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from PySide6.QtCore import QElapsedTimer, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QButtonGroup, QGridLayout, QSizePolicy, QWidget

from lyritty.domain import editing
from lyritty.domain.cues import Cue, Lyrics
from lyritty.domain.project import Project
from lyritty.domain.theme import Theme
from lyritty.errors import LyrittyError
from lyritty.i18n import t
from lyritty.motion.evaluator import evaluate
from lyritty.render.painter import FramePainter, Levels
from lyritty.studio import anim, style
from lyritty.studio.document import Document

LINE_MS = 3000


class Sample:
    """A few lines shown in one theme, at any moment of a loop. The bars are a drawn example, not somebody's music."""

    def __init__(self, theme: Theme, lines: Sequence[str]) -> None:
        self.theme = theme
        cues = tuple(Cue(f"s{i}", x, i * LINE_MS, source_order=i) for i, x in enumerate(lines))
        project = Project(lyrics=Lyrics(cues))
        for c in cues:
            if c.text:
                project = editing.estimate_words(project, c.id)
        self.timeline = project.timeline()
        self.length_ms = max(1, len(cues)) * LINE_MS
        self._painter: FramePainter | None = None

    def bars(self, t_ms: int) -> Levels:
        n = self.theme.visualizer.bands
        x = np.arange(n)
        return np.clip(0.42 + 0.3 * np.sin(x * 0.9 + t_ms / 260) + 0.22 * np.sin(x * 2.3 - t_ms / 410), 0.05, 1)

    def paint(self, p: QPainter, rect: QRectF, ratio: float, t_ms: int, *, still: bool, bars: bool = True) -> None:
        w, h = max(1, round(rect.width() * ratio)), max(1, round(rect.height() * ratio))
        if self._painter is None or (self._painter.width, self._painter.height) != (w, h):
            try:
                self._painter = FramePainter(self.theme, w, h, title="LyriTTY")
            except LyrittyError:
                return
        state = evaluate(self.timeline, self.theme.motion, t_ms % self.length_ms, reduced_motion=still)
        p.save()
        p.translate(rect.topLeft())
        p.scale(1 / ratio, 1 / ratio)
        self._painter.paint(p, state, self.bars(t_ms) if bars else None)
        p.restore()


class ThemeCard(QAbstractButton):
    """One theme as it really looks. It plays while the pointer or the keyboard is on it."""

    REST_MS = LINE_MS - 700  # the whole line is there, some of it already sung

    def __init__(self, sample: Sample) -> None:
        super().__init__()
        self.sample = sample
        self.setText(sample.theme.name)
        self.setAccessibleName(sample.theme.name)
        self.setToolTip(sample.theme.name)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._still: QImage | None = None
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self.update)

    def sizeHint(self) -> QSize:
        return QSize(100, 150)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return round((width - 6) * 1.25) + 30

    def _frame(self) -> QRectF:
        return QRectF(3, 3, self.width() - 6, self.height() - 30)

    def play(self, on: bool) -> None:
        if on and anim.enabled():
            self._clock.start()
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def enterEvent(self, event: object) -> None:
        self.play(True)

    def leaveEvent(self, event: object) -> None:
        self.play(False)

    def hideEvent(self, event: object) -> None:
        self.play(False)

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        frame, ratio = self._frame(), self.devicePixelRatioF()
        if self._timer.isActive():
            self.sample.paint(p, frame, ratio, self._clock.elapsed(), still=False)
        else:
            size = QSize(round(frame.width() * ratio), round(frame.height() * ratio))
            if self._still is None or self._still.size() != size:
                self._still = QImage(size, QImage.Format.Format_RGB32)
                q = QPainter(self._still)
                self.sample.paint(q, QRectF(0, 0, size.width(), size.height()), 1.0, self.REST_MS, still=False)
                q.end()
            p.drawImage(frame, self._still)
        chosen = self.isChecked()
        if chosen or self.hasFocus():
            p.setPen(QPen(QColor(style.ACCENT if chosen else style.TEXT), 2))
        else:
            p.setPen(QPen(QColor(style.LINE), 1))
        p.drawRoundedRect(frame.adjusted(-1.5, -1.5, 1.5, 1.5), 4, 4)
        p.setPen(QColor(style.TEXT if chosen else style.MUTED))
        label = QRectF(2, frame.bottom() + 5, self.width() - 4, 20)
        text = p.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, round(label.width()))
        p.drawText(label, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, text)


class ThemeGallery(QWidget):
    """Every theme of the piece, showing the piece's own words."""

    chosen = Signal(str)

    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self.setAccessibleName(t("st.theme"))
        self.group = QButtonGroup(self)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        self.cards: list[ThemeCard] = []
        self._key: object = None
        self._columns = 0

    def _words(self) -> tuple[str, ...]:
        """The chosen line and the ones after it, or a stand-in while there are none."""
        cues = [c for c in self.doc.project.lyrics.cues if c.text]
        at = next((i for i, c in enumerate(cues) if c.id in self.doc.selection), 0)
        return tuple(c.text for c in cues[at : at + 2]) or (t("st.sample_line"),)

    def sync(self) -> None:
        """Rebuild only what changed, and only while somebody can see it."""
        if not self.isVisible():
            return
        themes, words = self.doc.project.all_themes(), self._words()
        key = (themes, words)
        if key != self._key:
            kept = {(c.sample.theme, words): c for c in self.cards} if self._key and self._key[1] == words else {}  # type: ignore[index]
            self._key = key
            old, self.cards = self.cards, []
            for theme in themes:
                card = kept.pop((theme, words), None)
                if card is None:
                    card = ThemeCard(Sample(theme, words))
                    card.clicked.connect(lambda _=False, i=theme.id: self.chosen.emit(i))
                    self.group.addButton(card)
                self.cards.append(card)
            for card in old:
                if card not in self.cards:
                    self.group.removeButton(card)
                    card.hide()
                    card.deleteLater()
            self._columns = 0
        self._place()
        current = self.doc.project.theme().id
        for card in self.cards:
            card.setChecked(card.sample.theme.id == current)

    def _place(self) -> None:
        columns = max(2, self.width() // 118)
        if columns == self._columns:
            return
        self._columns = columns
        for i, card in enumerate(self.cards):
            self.grid.addWidget(card, i // columns, i % columns)
        for c in range(max(columns, self.grid.columnCount())):
            self.grid.setColumnStretch(c, 1 if c < columns else 0)

    def showEvent(self, event: object) -> None:
        self.sync()

    def resizeEvent(self, event: object) -> None:
        self._place()


class LivePoster(QWidget):
    """The start page's picture: example lyrics being typed right now, in one theme after another."""

    def __init__(self, lines: Sequence[str], themes: Sequence[Theme]) -> None:
        super().__init__()
        self.setAccessibleName(t("st.preview"))
        self.samples = [Sample(x, lines) for x in themes]
        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self.update)

    def showEvent(self, event: object) -> None:
        if anim.enabled():
            self._timer.start()

    def hideEvent(self, event: object) -> None:
        self._timer.stop()

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        room = QRectF(self.rect())
        h = min(room.height(), room.width() * 16 / 9)
        frame = QRectF(0, 0, h * 9 / 16, h)
        frame.moveCenter(room.center())
        now = self._clock.elapsed() if self._timer.isActive() else LINE_MS - 600
        turn, at = divmod(now, self.samples[0].length_ms)
        sample = self.samples[turn % len(self.samples)]
        sample.paint(p, frame, self.devicePixelRatioF(), at, still=False, bars=False)
        fade = 1 - min(1.0, at / 260) if self._timer.isActive() else 0.0
        if fade > 0:
            veil = QColor(style.STAGE)
            veil.setAlphaF(math.sin(fade * math.pi / 2))
            p.fillRect(frame, veil)
        p.setPen(QPen(QColor(style.LINE), 1))
        p.drawRect(frame.adjusted(0, 0, -1, -1))
