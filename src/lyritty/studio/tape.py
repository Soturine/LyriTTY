"""The tape: waveform with every line printed where it is sung. Drag lines, set the excerpt, scrub."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFontMetricsF,
    QHelpEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QPolygonF,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QToolTip, QWidget

from lyritty.audio.analysis import PEAK_HOP
from lyritty.audio.decode import RATE
from lyritty.domain import editing
from lyritty.i18n import t
from lyritty.studio import style
from lyritty.studio.document import Document
from lyritty.studio.widgets import timecode

RULER = 24
LANE = 28
EDGE = 6
SNAP = 8  # pixels
STEPS = (100, 200, 500, 1000, 2000, 5000, 10_000, 15_000, 30_000, 60_000, 300_000, 600_000)


@dataclass(slots=True)
class _Drag:
    kind: str  # scrub, in, out, range, cue, end
    cue_id: str = ""
    grab_ms: float = 0.0
    origin: object = None
    moved: bool = False


class Tape(QWidget):
    status = Signal(str)

    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self.accent = style.TEXT
        self._origin = 0.0  # ms at the left edge
        self._scale = 0.05  # pixels per ms
        self._fit = True
        self.snap = False
        self._snapped: float | None = None
        self._drag: _Drag | None = None
        self._lanes = 1
        self._wave: QPixmap | None = None
        self._wave_key: object = None
        self._last: object = None
        self.setMinimumHeight(150)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(t("st.tape"))
        self.setAccessibleDescription(t("st.tape_help"))
        doc.changed.connect(self._count_lanes)
        doc.selection_changed.connect(self._show_selection)
        doc.range_changed.connect(self.update)
        doc.opened.connect(self._opened)
        self._count_lanes()
        timer = QTimer(self)
        timer.timeout.connect(self._tick)
        timer.start(33)

    # -- geometry --------------------------------------------------------------------------------------------

    def _x(self, ms: float) -> float:
        return (ms - self._origin) * self._scale

    def _ms(self, x: float) -> float:
        return x / self._scale + self._origin

    @property
    def _duration(self) -> int:
        return max(1000, self.doc.player.duration_ms)

    def _count_lanes(self) -> None:
        cues = self.doc.timeline.cues
        overlap = any(b.start_ms < a.end_ms for a, b in pairwise(cues))
        self._lanes = 2 if overlap else 1
        self.update()

    def _opened(self) -> None:
        self._fit = True
        self._wave_key = None
        self._fit_all()

    def fit(self) -> None:
        self._fit = True
        self._fit_all()

    def _pull(self, ms: float, moving: tuple[str, ...] = (), *, playhead: bool = True) -> float:
        """With snapping on, the nearest interesting moment within a few pixels; otherwise `ms` itself."""
        self._snapped = None
        if not self.snap:
            return ms
        marks: list[float] = [m.t_ms for m in self.doc.project.markers]
        marks += [v for r in self.doc.timeline.cues if r.cue.id not in moving for v in (r.start_ms, r.end_ms)]
        if playhead:
            marks.append(self.doc.player.position_ms())
        best = min(marks, key=lambda v: abs(v - ms), default=ms)
        if abs(best - ms) * self._scale > SNAP:
            return ms
        self._snapped = best
        return best

    def _fit_all(self) -> None:
        self._origin, self._scale = 0.0, max(1e-4, self.width() / self._duration)
        self.update()

    def resizeEvent(self, event: QResizeEvent) -> None:
        if self._fit:
            self._fit_all()

    def zoom(self, factor: float, at_x: float | None = None) -> None:
        x = self.width() / 2 if at_x is None else at_x
        anchor = self._ms(x)
        fit = max(1e-4, self.width() / self._duration)
        self._scale = min(2.0, max(fit, self._scale * factor))
        self._fit = self._scale <= fit * 1.001
        self._scroll_to(anchor - x / self._scale)

    def _scroll_to(self, origin: float) -> None:
        self._origin = max(0.0, min(origin, self._duration - self.width() / self._scale))
        self.update()

    def _tick(self) -> None:
        now, playing = self.doc.player.position_ms(), self.doc.player.state == "playing"
        if (now, playing) == self._last:
            return
        self._last = (now, playing)
        if playing and self._drag is None:
            x = self._x(now)
            if not 0 <= x <= self.width() * 0.92:  # turn the page instead of sliding under the eye
                self._scroll_to(now - self.width() * 0.08 / self._scale)
        self.update()

    def _show_selection(self) -> None:
        if self.doc.selection and self._drag is None and self.doc.player.state != "playing":
            for r in self.doc.timeline.cues:
                if r.cue.id == self.doc.selection[0] and not 0 <= self._x(r.start_ms) <= self.width() - 40:
                    self._scroll_to(r.start_ms - self.width() * 0.3 / self._scale)
        self.update()

    def _boxes(self) -> list[tuple[str, QRectF, str, tuple[int, ...]]]:
        """Visible line boxes; overlapping lines go to a second row."""
        out, busy = [], [-1e18, -1e18]
        top = self.height() - self._lanes * LANE - 8
        for r in self.doc.timeline.cues:
            lane = 0 if r.start_ms >= busy[0] else 1
            busy[lane] = max(busy[lane], r.end_ms)
            x0, x1 = self._x(r.start_ms), self._x(r.end_ms)
            if x1 < 0 or x0 > self.width() or not r.cue.text:
                continue
            rect = QRectF(x0, top + lane * LANE, max(3.0, x1 - x0 - 1), LANE - 4)
            out.append((r.cue.id, rect, r.cue.text, tuple(w.start_ms for w in r.words)))
        return out

    # -- painting --------------------------------------------------------------------------------------------

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(style.CANVAS))
        self._paint_ruler(p)
        self._paint_wave(p)
        accent = QColor(self.accent)
        if self.doc.range_ms:
            a, b = (self._x(v) for v in self.doc.range_ms)
            shade = QColor(style.STAGE)
            shade.setAlphaF(0.62)
            mint = QColor(style.ACCENT)
            p.fillRect(QRectF(0, RULER, max(0.0, a), self.height() - RULER), shade)
            p.fillRect(QRectF(b, RULER, max(0.0, self.width() - b), self.height() - RULER), shade)
            band = QColor(mint)
            band.setAlphaF(0.2)
            p.fillRect(QRectF(a, 0, b - a, RULER), band)
            for x, side in ((a, 0), (b, -5)):
                p.fillRect(QRectF(x - 1, 0, 2, self.height()), mint)
                p.fillRect(QRectF(x + side, 0, 5, RULER), mint)
        for m in self.doc.project.markers:
            x = self._x(m.t_ms)
            if -200 < x < self.width():
                p.setPen(QPen(QColor(style.WARN), 1, Qt.PenStyle.DotLine))
                p.drawLine(QPointF(x, RULER), QPointF(x, self.height()))
                p.drawText(QPointF(x + 4, RULER + 14), m.name or timecode(m.t_ms))
        now = self.doc.player.position_ms()
        heard = {r.cue.id for r in self.doc.timeline.active_at(now)}
        metrics = QFontMetricsF(self.font())
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for cue_id, rect, text, words in self._boxes():
            chosen = cue_id in self.doc.selection
            body = QColor(accent)
            body.setAlphaF(0.34 if chosen else 0.22 if cue_id in heard else 0.09)
            p.setPen(QPen(accent, 1.4) if chosen else Qt.PenStyle.NoPen)
            p.setBrush(body)
            p.drawRoundedRect(rect, 3, 3)
            p.fillRect(QRectF(rect.left(), rect.top() + 1, min(2.0, rect.width()), rect.height() - 2), accent)
            p.setPen(QPen(accent, 1))
            for w in words[1:]:
                x = self._x(w)
                p.drawLine(QPointF(x, rect.bottom() - 5), QPointF(x, rect.bottom()))
            left = max(rect.left(), 0.0) + 6
            room = rect.right() - left - 4
            if room > 14:
                p.setPen(QColor(style.TEXT if chosen or cue_id in heard else style.MUTED))
                p.drawText(
                    QRectF(left, rect.top(), room, rect.height()),
                    Qt.AlignmentFlag.AlignVCenter,
                    metrics.elidedText(text, Qt.TextElideMode.ElideRight, room),
                )
        if self._snapped is not None:
            p.setPen(QPen(QColor(style.ACCENT), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(self._x(self._snapped), 0), QPointF(self._x(self._snapped), self.height()))
        x = self._x(now)
        p.fillRect(QRectF(x - 0.75, 0, 1.5, self.height()), QColor(style.TEXT))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(style.TEXT))
        corners = ((-6, 0), (6, 0), (6, 5), (0, 12), (-6, 5))
        p.drawPolygon(QPolygonF([QPointF(x + dx, y) for dx, y in corners]))
        if self.hasFocus():
            p.setPen(QPen(QColor(style.ACCENT), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.rect().adjusted(0, 0, -1, -1))

    def _paint_ruler(self, p: QPainter) -> None:
        p.setFont(style.mono(8))
        step = next((s for s in STEPS if s * self._scale >= 74), STEPS[-1])
        first = int(self._origin // step) * step
        p.setPen(QColor(style.MUTED))
        for ms in range(first, int(self._ms(self.width())) + step, step):
            x = self._x(ms)
            p.drawLine(QPointF(x, RULER - 6), QPointF(x, RULER))
            label = timecode(ms) if step < 1000 else timecode(ms).split(".")[0]
            p.drawText(QPointF(x + 4, RULER - 8), label)
        p.setFont(self.font())

    def _paint_wave(self, p: QPainter) -> None:
        analysis = self.doc.workspace.analysis()
        top, height = RULER + 4, self.height() - RULER - self._lanes * LANE - 16
        if height < 10:
            return
        if analysis is None:
            p.setPen(QColor(style.MUTED))
            p.drawText(QRectF(0, top, self.width(), height), Qt.AlignmentFlag.AlignCenter, t("st.no_audio"))
            return
        ratio = self.devicePixelRatioF()
        key = (id(analysis), self._origin, self._scale, self.width(), height, ratio)
        if key != self._wave_key:
            self._wave_key = key
            n = max(1, round(self.width() * ratio))
            pix = QPixmap(n, max(1, round(height * ratio)))
            pix.setDevicePixelRatio(ratio)
            pix.fill(Qt.GlobalColor.transparent)
            per_ms = RATE / 1000 / PEAK_HOP
            edges = ((np.arange(n + 1) / ratio / self._scale + self._origin) * per_ms).astype(int)
            peaks = analysis.peaks
            q = QPainter(pix)
            q.setPen(QPen(QColor(style.MUTED), 1 / ratio))
            mid = height / 2
            for i in range(n):
                a, b = edges[i], max(edges[i] + 1, edges[i + 1])
                if a >= len(peaks):
                    break
                lo, hi = peaks[a:b, 0].min() / 32768, peaks[a:b, 1].max() / 32768
                q.drawLine(QPointF(i / ratio, mid - hi * mid), QPointF(i / ratio, mid - lo * mid + 0.5))
            q.end()
            self._wave = pix
        if self._wave is not None:
            p.drawPixmap(QPointF(0, top), self._wave)

    # -- mouse -----------------------------------------------------------------------------------------------

    def _hit(self, pos: QPointF) -> _Drag:
        if self.doc.range_ms:
            for kind, ms in zip(("in", "out"), self.doc.range_ms, strict=True):
                if abs(pos.x() - self._x(ms)) <= EDGE:
                    return _Drag(kind)
        for cue_id, rect, _, _ in reversed(self._boxes()):
            if rect.adjusted(-2, 0, 2, 0).contains(pos):
                cue = self.doc.project.lyrics.get(cue_id)
                if cue.end_ms is not None and rect.right() - pos.x() <= EDGE and rect.width() > 3 * EDGE:
                    return _Drag("end", cue_id)
                return _Drag("cue", cue_id)
        return _Drag("range" if pos.y() < RULER else "scrub")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        hit = self._hit(event.position())
        hit.grab_ms = self._ms(event.position().x())
        if hit.kind in ("cue", "end"):
            extend = event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
            if extend:
                have = self.doc.selection
                self.doc.select([i for i in have if i != hit.cue_id] if hit.cue_id in have else [*have, hit.cue_id])
            elif hit.cue_id not in self.doc.selection:
                self.doc.select([hit.cue_id])
            hit.origin = self.doc.project
        elif hit.kind == "scrub":
            self.doc.player.seek(int(hit.grab_ms))
        self._drag = hit
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        drag = self._drag
        if drag is None:
            kind = self._hit(pos).kind
            self.setCursor(
                Qt.CursorShape.SizeHorCursor
                if kind in ("in", "out", "end")
                else Qt.CursorShape.OpenHandCursor
                if kind == "cue"
                else Qt.CursorShape.ArrowCursor
            )
            return
        ms = self._ms(pos.x())
        if not drag.moved and abs(ms - drag.grab_ms) * self._scale < 4:
            return
        drag.moved = True
        delta = round(ms - drag.grab_ms)
        if drag.kind == "scrub":
            self.doc.player.seek(int(ms))
        elif drag.kind == "range":
            ms = self._pull(ms)
            self.doc.set_range(int(min(ms, drag.grab_ms)), int(max(ms, drag.grab_ms)))
        elif drag.kind in ("in", "out") and self.doc.range_ms:
            a, b = self.doc.range_ms
            ms = self._pull(ms)
            a, b = (min(int(ms), b - 100), b) if drag.kind == "in" else (a, max(int(ms), a + 100))
            self.doc.set_range(a, b)
            self.status.emit(f"{timecode(a)}  {timecode(b)}  ({(b - a) / 1000:.2f} s)")
        elif drag.kind == "cue":
            start = drag.origin.lyrics.get(drag.cue_id).start_ms + drag.origin.global_offset_ms  # type: ignore[attr-defined]
            delta = round(self._pull(start + delta, self.doc.selection) - start)
            project = editing.nudge(drag.origin, self.doc.selection, delta)  # type: ignore[arg-type]
            self.doc.apply(project, t("edit.move"), "drag")
            self.status.emit(f"{delta:+d} ms")
        elif drag.kind == "end":
            cue = drag.origin.lyrics.get(drag.cue_id)  # type: ignore[attr-defined]
            end = max(cue.start_ms + 50, cue.end_ms + delta)
            self.doc.apply(editing.set_end(self.doc.project, drag.cue_id, end), t("edit.end"), "drag")
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        drag, self._drag, self._snapped = self._drag, None, None
        if drag is None:
            return
        self.doc.history.seal()
        if drag.kind == "range" and not drag.moved:
            self.doc.player.seek(int(drag.grab_ms))
        self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        hit = self._hit(event.position())
        if hit.cue_id:
            r = self.doc.timeline.cues[self.doc.timeline.index_of(hit.cue_id)]
            self.doc.set_range(max(0, r.start_ms), r.end_ms)

    def wheelEvent(self, event: QWheelEvent) -> None:
        step = event.angleDelta().y() or event.angleDelta().x()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom(1.2 ** (step / 120), event.position().x())
        else:
            self._scroll_to(self._origin - step / 120 * 90 / self._scale)

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.ToolTip and isinstance(event, QHelpEvent):
            for _, rect, text, _ in self._boxes():
                if rect.contains(QPointF(event.pos())):
                    QToolTip.showText(event.globalPos(), text, self)
                    return True
            QToolTip.hideText()
            return True
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key, shift = event.key(), bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        alt = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
        sign = -1 if key == Qt.Key.Key_Left else 1 if key == Qt.Key.Key_Right else 0
        if sign and alt and self.doc.selection:
            delta = sign * (100 if shift else 10)
            self.doc.apply(editing.nudge(self.doc.project, self.doc.selection, delta), t("edit.move"), "nudge")
            self.status.emit(f"{delta:+d} ms")
        elif sign:
            self.doc.player.seek_by(sign * (100 if shift else 1000))
        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom(1.4)
        elif key == Qt.Key.Key_Minus:
            self.zoom(1 / 1.4)
        elif key == Qt.Key.Key_0:
            self.fit()
        else:
            super().keyPressEvent(event)
