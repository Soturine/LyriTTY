"""Draws a FrameState with Qt. The studio preview and the exported video both call this, at any size.

Everything is measured from the shorter side of the frame, so a 270x480 preview is the 1080x1920 frame scaled down.
Text is shaped once per line by QTextLayout and revealed by drawing glyph ranges, so letters never reflow while typing.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontInfo,
    QFontMetricsF,
    QGlyphRun,
    QImage,
    QImageReader,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QTextLayout,
    QTextOption,
)

from lyritty.domain.theme import Theme, calm
from lyritty.errors import InputError
from lyritty.motion import graphemes
from lyritty.motion.evaluator import FrameState, LineState

Levels = npt.NDArray[np.float64]
MAX_IMAGE_PIXELS = 50_000_000


@dataclass(slots=True)
class _Block:
    """A shaped, wrapped line of lyrics."""

    layout: QTextLayout
    offsets: list[int]
    font: QFont
    metrics: QFontMetricsF
    width: float
    height: float
    runs: dict[tuple[int, int], list[QGlyphRun]]

    def glyphs(self, start: int, end: int) -> list[QGlyphRun]:
        """Glyph runs for graphemes [start, end)."""
        key = (start, end)
        if key not in self.runs:
            if len(self.runs) > 512:
                self.runs.clear()
            a, b = self.offsets[start], self.offsets[end]
            self.runs[key] = self.layout.glyphRuns(a, b - a) if b > a else []
        return self.runs[key]

    def caret(self, grapheme: int) -> tuple[float, float]:
        """Caret x and line top after `grapheme` graphemes."""
        at = self.offsets[grapheme]
        line = self.layout.lineForTextPosition(at)
        if not line.isValid():
            line = self.layout.lineAt(self.layout.lineCount() - 1)
        x: Any = line.cursorToX(at)
        return float(x[0] if isinstance(x, tuple) else x), line.y()


class FramePainter:
    def __init__(
        self,
        theme: Theme,
        width: int,
        height: int,
        *,
        reduced_motion: bool = False,
        transparent: bool = False,
        background: Path | None = None,
        background_dim: float = 0.45,
        title: str = "",
        credit: str = "",
    ) -> None:
        self.theme = calm(theme) if reduced_motion else theme
        self.width, self.height = width, height
        self.transparent = transparent
        self.title, self.credit = title, credit
        self._unit = min(width, height) / 100
        self._blocks: OrderedDict[tuple[str, float, float], _Block] = OrderedDict()
        self._content = self._content_rect()
        self._back = self._backdrop(background, background_dim)
        self._front = self._overlay()

    # -- public ----------------------------------------------------------------------------------------------

    @property
    def font_family(self) -> str:
        """The family actually used on this machine, for the render manifest."""
        return QFontInfo(self._font(self._size)).family()

    def image(self, state: FrameState, levels: Levels | None = None, fade: float = 1.0) -> QImage:
        fmt = QImage.Format.Format_ARGB32_Premultiplied if self.transparent else QImage.Format.Format_RGB32
        img = QImage(self.width, self.height, fmt)
        p = QPainter(img)
        self.paint(p, state, levels, fade)
        p.end()
        return img

    def paint(self, p: QPainter, state: FrameState, levels: Levels | None = None, fade: float = 1.0) -> None:
        """Draw one frame with its top-left corner at the painter's origin. `fade` 0..1 dims the whole frame."""
        p.save()
        p.setClipRect(QRectF(0, 0, self.width, self.height))
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(0, 0, self._back)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        if levels is not None and self.theme.visualizer.kind != "none":
            self._visualizer(p, levels)
        self._lyrics(p, state)
        if self._front is not None:
            p.drawImage(0, 0, self._front)
        if fade < 1:
            shade = QColor(0, 0, 0, round(255 * (1 - max(0.0, fade))))
            p.fillRect(QRectF(0, 0, self.width, self.height), shade)
        p.restore()

    # -- static layers ---------------------------------------------------------------------------------------

    def _content_rect(self) -> QRectF:
        u, layout, vis = self._unit, self.theme.layout, self.theme.visualizer
        m = layout.margin * u
        rect = QRectF(m, m, self.width - 2 * m, self.height - 2 * m)
        if layout.chrome == "border":
            rect.adjust(3 * u, 3 * u, -3 * u, -3 * u)
        elif layout.chrome == "window":
            rect.adjust(3 * u, 9 * u, -3 * u, -3 * u)
        if self.credit:
            rect.setBottom(rect.bottom() - 5 * u)
        if vis.kind != "none":
            band = min(rect.height() / 2, vis.height * u)
            if vis.position == "top":
                self._vis_rect = QRectF(rect.left(), rect.top(), rect.width(), band)
                rect.setTop(rect.top() + band + 3 * u)
            else:
                self._vis_rect = QRectF(rect.left(), rect.bottom() - band, rect.width(), band)
                rect.setBottom(rect.bottom() - band - 3 * u)
        return rect

    def _backdrop(self, image: Path | None, dim: float) -> QImage:
        fmt = QImage.Format.Format_ARGB32_Premultiplied if self.transparent else QImage.Format.Format_RGB32
        out = QImage(self.width, self.height, fmt)
        pal, u = self.theme.palette, self._unit
        frame = QRectF(0, 0, self.width, self.height)
        if self.transparent:
            out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.transparent:
            g = QLinearGradient(0, 0, 0, self.height)
            g.setColorAt(0, QColor(pal.background))
            g.setColorAt(1, QColor(pal.background_end))
            p.fillRect(frame, QBrush(g))
            if image is not None:
                picture = _load_image(image, self.width, self.height)
                x = (self.width - picture.width()) / 2
                y = (self.height - picture.height()) / 2
                p.drawImage(QPointF(x, y), picture)
                veil = QColor(pal.background)
                veil.setAlphaF(dim)
                p.fillRect(frame, veil)
        layout = self.theme.layout
        if layout.chrome != "none":
            m = layout.margin * u
            box = QRectF(m, m, self.width - 2 * m, self.height - 2 * m)
            p.setPen(QPen(QColor(pal.frame), max(1.0, 0.35 * u)))
            p.drawRoundedRect(box, 1.2 * u, 1.2 * u)
            if layout.chrome == "window":
                bar = m + 6 * u
                p.drawLine(QPointF(box.left(), bar), QPointF(box.right(), bar))
                font = self._font(2.7 * u)
                p.setFont(font)
                p.setPen(QColor(pal.dim))
                text = QFontMetricsF(font).elidedText(
                    self.title or "lyritty", Qt.TextElideMode.ElideRight, box.width() - 6 * u
                )
                p.drawText(
                    QRectF(box.left() + 3 * u, m, box.width() - 6 * u, 6 * u),
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    text,
                )
        if self.credit:
            font = self._font(2.8 * u)
            p.setFont(font)
            p.setPen(QColor(pal.dim))
            p.drawText(
                QRectF(0, self.height - (layout.margin + 5) * u, self.width, 5 * u),
                Qt.AlignmentFlag.AlignCenter,
                self.credit,
            )
        p.end()
        return out

    def _overlay(self) -> QImage | None:
        """Scanlines and vignette: fixed texture, never animated."""
        fx = self.theme.effects
        if self.transparent or (fx.scanlines <= 0 and fx.vignette <= 0):
            return None
        img = QImage(self.width, self.height, QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        if fx.vignette > 0:
            g = QRadialGradient(self.width / 2, self.height / 2, math.hypot(self.width, self.height) / 2)
            g.setColorAt(0.45, QColor(0, 0, 0, 0))
            g.setColorAt(1.0, QColor(0, 0, 0, round(200 * fx.vignette)))
            p.fillRect(img.rect(), QBrush(g))
        if fx.scanlines > 0:
            step = max(2, round(self._unit * 0.37))
            line = max(1, step // 2)
            color = QColor(0, 0, 0, round(150 * fx.scanlines))
            for y in range(0, self.height, step):
                p.fillRect(0, y, self.width, line, color)
        p.end()
        return img

    # -- text ------------------------------------------------------------------------------------------------

    @property
    def _size(self) -> float:
        return self.theme.type.size * self._unit

    def _font(self, pixels: float) -> QFont:
        t = self.theme.type
        font = QFont()
        font.setFamilies(list(t.families))
        font.setPixelSize(max(4, round(pixels)))
        font.setWeight(QFont.Weight(t.weight))
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        if t.spacing:
            font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 100 + t.spacing)
        return font

    def _shape(self, text: str, pixels: float, max_height: float, hang: str = "") -> _Block:
        """Shape and wrap `text`, shrinking it when a long line would not fit."""
        key = (hang + "\0" + text, pixels, max_height)
        if key in self._blocks:
            self._blocks.move_to_end(key)
            return self._blocks[key]
        size = pixels
        while True:
            block = self._build(text, size, hang, anywhere=size < pixels * 0.6)
            fits = block.height <= max_height and block.width <= self._content.width() + 1
            if fits or size <= pixels * 0.3:
                break
            size *= 0.9
        self._blocks[key] = block
        if len(self._blocks) > 96:
            self._blocks.popitem(last=False)
        return block

    def _build(self, text: str, pixels: float, hang: str, *, anywhere: bool) -> _Block:
        """`hang` is a leading prefix; left-aligned continuation lines start after it.
        `anywhere` lets a word that is wider than the frame break inside."""
        font = self._font(pixels)
        layout = QTextLayout(text, font)
        layout.setCacheEnabled(True)
        option = QTextOption()
        mode = QTextOption.WrapMode
        option.setWrapMode(mode.WrapAtWordBoundaryOrAnywhere if anywhere else mode.WordWrap)
        align = {
            "left": Qt.AlignmentFlag.AlignLeft,
            "center": Qt.AlignmentFlag.AlignHCenter,
            "right": Qt.AlignmentFlag.AlignRight,
        }[self.theme.layout.align]
        option.setAlignment(align)
        layout.setTextOption(option)
        metrics = QFontMetricsF(font)
        step = metrics.height() * self.theme.type.line_height
        y = widest = 0.0
        hanging = metrics.horizontalAdvance(hang) if hang and self.theme.layout.align == "left" else 0.0
        if hanging > self._content.width() / 3:
            hanging = 0.0
        layout.beginLayout()
        while (line := layout.createLine()).isValid():
            indent = hanging if y > 0 else 0.0
            line.setLineWidth(self._content.width() - indent)
            line.setPosition(QPointF(indent, y))
            widest = max(widest, line.naturalTextWidth())
            y += step
        layout.endLayout()
        return _Block(layout, graphemes.utf16_offsets(text), font, metrics, widest, y, {})

    def _display(self, text: str) -> str:
        """Upper-casing is skipped when it would change the letter count (e.g. ß), to keep reveal positions exact."""
        if self.theme.type.uppercase:
            upper = text.upper()
            if graphemes.count(upper) == graphemes.count(text):
                return upper
        return text

    def _lyrics(self, p: QPainter, s: FrameState) -> None:
        pal, area = self.theme.palette, self._content
        if s.status == "empty":
            if self.title:
                block = self._shape(self._display(self.title), self._size, area.height())
                self._draw(
                    p, block, area.top() + (area.height() - block.height) / 2, ((0, block_len(block), pal.text),)
                )
            return
        gap = self._size * 0.35
        main = self._active_text(s)
        block = self._shape(main, self._size, area.height() * 0.6, self._display(self.theme.layout.prefix))
        extra = [self._shape(t, self._size * 0.6, area.height() * 0.25) for t in self._secondary(s)]
        height = block.height + sum(b.height + gap for b in extra)
        anchor = self.theme.layout.vertical
        context = len(s.before) * self._size
        if anchor == "top":
            top = area.top() + min(context, area.height() / 3)
        elif anchor == "bottom":
            top = area.bottom() - height - len(s.after) * self._size
        else:
            top = area.top() + (area.height() - height) / 2
        self._context(p, s.before, top - gap, up=True)
        self._context(p, s.after, top + height + gap, up=False)

        shift = s.slide * block.metrics.height()
        n_prefix = graphemes.count(self.theme.layout.prefix)
        upto = n_prefix + s.visible
        sung = n_prefix + min(s.sung, s.visible)
        lead = QColor(pal.dim).name()
        body = pal.text
        if s.word_timing != "none" and self.theme.motion.highlight != "none":
            parts = [(0, n_prefix, lead), (n_prefix, sung, pal.accent), (sung, upto, body)]
        else:
            parts = [(0, n_prefix, lead), (n_prefix, upto, body)]
        p.setOpacity(s.opacity)
        glow = self.theme.effects.glow * (0.7 + 0.3 * s.pulse) if self.theme.effects.glow else 0.0
        if s.glitch > 0:
            self._glitch(p, block, top + shift, n_prefix, upto, s)
        self._draw(p, block, top + shift, parts, glow)
        if s.cursor:
            self._cursor(p, block, top + shift, upto)
        y = top + block.height + gap + shift
        for b in extra:
            self._draw(p, b, y, ((0, block_len(b), pal.dim),))
            y += b.height + gap
        p.setOpacity(1.0)

    def _active_text(self, s: FrameState) -> str:
        return self._display(self.theme.layout.prefix) + (self._display(s.line.text) if s.line else "")

    def _secondary(self, s: FrameState) -> list[str]:
        lines = [s.line.translation] if s.line and s.line.translation else []
        for other in s.companions:
            lines.append(other.text)
            if other.translation:
                lines.append(other.translation)
        return lines[:3]

    def _context(self, p: QPainter, lines: Sequence[LineState], y: float, *, up: bool) -> None:
        """Neighbouring lines, dimmer with distance; anything that would leave the area is not drawn."""
        order = list(reversed(lines)) if up else list(lines)
        prefix = self._display(self.theme.layout.prefix)
        for i, line in enumerate(order):
            block = self._shape(
                prefix + self._display(line.text), self._size * 0.62, self._content.height() * 0.25, prefix
            )
            top = y - block.height if up else y
            if top < self._content.top() - 1 or top + block.height > self._content.bottom() + 1:
                return
            p.setOpacity(max(0.35, 1 - 0.22 * i))
            self._draw(p, block, top, ((0, block_len(block), self.theme.palette.dim),))
            y = top - self._size * 0.2 if up else top + block.height + self._size * 0.2
        p.setOpacity(1.0)

    def _draw(
        self, p: QPainter, block: _Block, y: float, parts: Sequence[tuple[int, int, str]], glow: float = 0.0
    ) -> None:
        origin = QPointF(self._content.left(), y)
        if glow > 0 and any(b > a for a, b, _ in parts):
            self._glow(p, block, origin, parts, glow)
        for a, b, color in parts:
            if b > a:
                p.setPen(QColor(color))
                for run in block.glyphs(a, b):
                    p.drawGlyphRun(origin, run)

    def _glow(
        self, p: QPainter, block: _Block, origin: QPointF, parts: Sequence[tuple[int, int, str]], amount: float
    ) -> None:
        """Soft halo: the text drawn tiny and scaled back up. Cheap and resolution independent."""
        k = max(4.0, self._size / 9)
        pad = self._size * 0.6
        box = QRectF(0, origin.y() - pad, self.width, block.height + 2 * pad)
        small = QImage(
            max(1, math.ceil(box.width() / k)),
            max(1, math.ceil(box.height() / k)),
            QImage.Format.Format_ARGB32_Premultiplied,
        )
        small.fill(Qt.GlobalColor.transparent)
        q = QPainter(small)
        q.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        q.scale(1 / k, 1 / k)
        q.translate(0, -box.top())
        for a, b, color in parts:
            if b > a:
                q.setPen(QColor(color))
                for run in block.glyphs(a, b):
                    q.drawGlyphRun(origin, run)
        q.end()
        p.save()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setOpacity(p.opacity() * min(1.0, amount))
        target = QRectF(box.left(), box.top(), small.width() * k, small.height() * k)
        p.drawImage(target, small, QRectF(small.rect()))
        p.restore()

    def _glitch(self, p: QPainter, block: _Block, y: float, a: int, b: int, s: FrameState) -> None:
        """Two offset ghosts, decided by the state's seed: the same frame always looks the same."""
        reach = self._size * 0.18 * s.glitch
        for shift, color in (
            ((s.seed % 7 - 3) / 3, self.theme.palette.accent),
            ((s.seed // 7 % 7 - 3) / 3, self.theme.palette.cursor),
        ):
            p.setPen(QColor(color))
            before = p.opacity()
            p.setOpacity(before * 0.45 * s.glitch)
            for run in block.glyphs(a, b):
                p.drawGlyphRun(QPointF(self._content.left() + reach * shift, y), run)
            p.setOpacity(before)

    def _cursor(self, p: QPainter, block: _Block, y: float, at: int) -> None:
        x, line_top = block.caret(at)
        m = block.metrics
        w = m.horizontalAdvance("0")
        left, top = self._content.left() + x + w * 0.12, y + line_top
        kind = self.theme.motion.cursor
        if kind == "block":
            rect = QRectF(left, top + m.height() * 0.08, w * 0.9, m.height() * 0.84)
        elif kind == "bar":
            rect = QRectF(left, top + m.height() * 0.05, max(2.0, w * 0.14), m.height() * 0.9)
        else:
            rect = QRectF(left, top + m.ascent() + m.descent() * 0.3, w * 0.9, max(2.0, m.height() * 0.08))
        p.fillRect(rect, QColor(self.theme.palette.cursor))

    # -- visualizer ------------------------------------------------------------------------------------------

    def _visualizer(self, p: QPainter, levels: Levels) -> None:
        v, r = self.theme.visualizer, self._vis_rect
        color = QColor(self.theme.palette.accent)
        p.setOpacity(v.opacity)
        n = len(levels)
        slot = r.width() / n
        width = slot * 0.62
        if v.kind == "wave":
            path = QPainterPath()
            for sign in (-1, 1):
                for i, level in enumerate(levels):
                    x = r.left() + slot * (i + 0.5)
                    point = QPointF(x, r.center().y() + sign * float(level) * r.height() / 2)
                    if i == 0:
                        path.moveTo(point)
                    else:
                        path.lineTo(point)
            p.setPen(
                QPen(
                    color,
                    max(1.5, 0.45 * self._unit),
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        else:
            base = max(1.0, 0.25 * self._unit)
            cells = 8
            for i, level in enumerate(levels):
                x = r.left() + slot * i + (slot - width) / 2
                h = float(level) * r.height()
                if v.kind == "blocks":
                    unit = r.height() / cells
                    for c in range(math.ceil(float(level) * cells - 1e-9)):
                        p.fillRect(QRectF(x, r.bottom() - (c + 1) * unit, width, unit * 0.72), color)
                    p.fillRect(QRectF(x, r.bottom() - base, width, base), color)
                elif v.kind == "mirror":
                    h = max(h, base)
                    p.fillRect(QRectF(x, r.center().y() - h / 2, width, h), color)
                else:
                    h = max(h, base)
                    p.fillRect(QRectF(x, r.bottom() - h, width, h), color)
        p.setOpacity(1.0)


def block_len(block: _Block) -> int:
    return len(block.offsets) - 1


def _load_image(path: Path, width: int, height: int) -> QImage:
    """Decode a local picture, scaled to cover the frame. Size is checked before pixels are allocated."""
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and size.width() * size.height() > MAX_IMAGE_PIXELS:
        raise InputError("image-too-large", "The background image is limited to 50 megapixels.")
    img = reader.read()
    if img.isNull():
        raise InputError("image-unreadable", "The background image could not be read.", "Use a PNG or JPEG file.")
    return img.scaled(
        width, height, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation
    )


def draw_safe_area(p: QPainter, width: int, height: int, top: float, bottom: float, side: float) -> None:
    """Preview-only guide. Percentages are the user's; apps change their layouts without notice."""
    p.save()
    pen = QPen(QColor(255, 255, 255, 110), 1, Qt.PenStyle.DashLine)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    x, y0, y1 = width * side / 100, height * top / 100, height * (1 - bottom / 100)
    p.drawRect(QRectF(x, y0, width - 2 * x, y1 - y0))
    p.restore()
