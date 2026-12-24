"""FrameState -> terminal lines. Pure, so the exact screen can be tested without a terminal."""

from __future__ import annotations

import colorsys
import math
from collections.abc import Sequence
from functools import lru_cache

from rich.style import Style
from rich.text import Text

from lyritty.domain.theme import Theme
from lyritty.motion import graphemes
from lyritty.motion.evaluator import FrameState, LineState
from lyritty.tui import letters

BLOCKS = " ▁▂▃▄▅▆▇█"
CURSOR = {"block": "█", "bar": "▏", "underscore": "▁", "none": ""}
#: The same cursors beside large letters, three cells wide.
LARGE_CURSOR = {
    "none": (),
    "block": ("▄▄ ", "██ ", "██ ", "██ ", "   "),
    "bar": ("▄  ", "█  ", "█  ", "█  ", "   "),
    "underscore": ("   ", "   ", "   ", "▄▄▄", "   "),
}
ASPECT = {"9:16": 9 / 16, "1:1": 1.0, "16:9": 16 / 9}


@lru_cache(maxsize=4096)
def mix(color: str, toward: str, amount: float) -> str:
    """`color` moved toward another by 0..1."""
    amount = min(1.0, max(0.0, amount))
    a = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(toward[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b, strict=True))


@lru_cache(maxsize=256)
def basic_color(color: str) -> str:
    """The closest of the six bright colors every color terminal has. Grays become white."""
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, _, saturation = colorsys.rgb_to_hls(r, g, b)
    if saturation < 0.15:
        return "bright_white"
    ends = ((20, "red"), (70, "yellow"), (165, "green"), (195, "cyan"), (265, "blue"), (345, "magenta"), (361, "red"))
    return "bright_" + next(name for end, name in ends if hue * 360 < end)


def portrait(width: int, height: int, aspect: str) -> int:
    """Columns that make the text area look like `aspect`, with cells about twice as tall as wide."""
    ratio = ASPECT.get(aspect)
    return width if ratio is None else max(16, min(width, round(height * 2 * ratio)))


class Stage:
    """Renders into exactly `width` x `height` cells.

    `basic` is for terminals with 16 colors: the theme keeps its accent, and everything else uses the terminal's own
    text and background. Rounding every theme color to 16 could leave gray text on gray.
    """

    def __init__(self, theme: Theme, *, color: bool = True, basic: bool = False, big: bool = False) -> None:
        self.theme = theme
        self.color = color
        self.basic = basic
        self.big = big

    def _style(self, color: str, *, opacity: float = 1.0, bold: bool = False, dim: bool = False) -> Style:
        if not self.color:
            return Style(bold=bold, dim=dim)
        if self.basic:
            strong = color in (self.theme.palette.accent, self.theme.palette.cursor)
            return Style(color=basic_color(color) if strong else None, bold=bold, dim=dim or opacity < 0.5)
        bg = self.theme.palette.background
        return Style(color=mix(bg, color, opacity) if opacity < 1 else color, bgcolor=bg, bold=bold)

    def lines(
        self, s: FrameState, width: int, height: int, levels: Sequence[float] | None = None, columns: int | None = None
    ) -> list[Text]:
        columns = min(width, columns or width)
        inner = max(4, columns - 2 * max(1, columns // 16))
        vis = self._visualizer(levels, inner, height) if levels is not None else []
        room = max(1, height - (len(vis) + 1 if vis else 0))
        body = self._lyrics(s, inner, room)
        out = [Text() for _ in range(height)]
        for i, line in enumerate(body):
            out[i] = line
        top_vis = self.theme.visualizer.position == "top"
        if vis:
            if top_vis:
                out = [*vis, Text(), *out[: height - len(vis) - 1]]
            else:
                out[height - len(vis) :] = vis
        blank = self._style(self.theme.palette.text)
        left = (width - inner) // 2
        return [self._pad(line, inner, left, width, blank) for line in out[:height]]

    def film(
        self,
        s: FrameState,
        width: int,
        height: int,
        levels: Sequence[float] | None = None,
        columns: int | None = None,
        *,
        title: str = "",
        progress: float | None = None,
    ) -> list[Text]:
        """The clean screen, with the title on top and a thin line for the elapsed part only when asked for."""
        columns = min(width, columns or width)
        inner = max(4, columns - 2 * max(1, columns // 16))
        left, blank = (width - inner) // 2, self._style(self.theme.palette.text)
        top: list[Text] = []
        end: list[Text] = []
        if title and height >= 5:
            text = Text(title, style=self._style(self.theme.palette.dim, dim=True))
            text.truncate(inner, overflow="ellipsis")
            top = [self._pad(text, inner, left, width, blank)]
        if progress is not None and height >= 4:
            done = round(inner * min(1.0, max(0.0, progress)))
            bar = Text("━" * done, style=self._style(self.theme.palette.accent))
            bar.append("─" * (inner - done), self._style(self.theme.palette.dim, dim=True))
            end = [self._pad(bar, inner, left, width, blank)]
        return [*top, *self.lines(s, width, height - len(top) - len(end), levels, columns), *end]

    def _pad(self, line: Text, inner: int, left: int, width: int, blank: Style) -> Text:
        used = graphemes.cells(line.plain)
        align = self.theme.layout.align
        indent = {"left": 0, "center": (inner - used) // 2, "right": inner - used}[align]
        indent = left + max(0, indent)
        full = Text(" " * indent, style=blank, no_wrap=True)
        full.append_text(line)
        full.append(" " * max(0, width - indent - used), style=blank)
        return full

    def _lyrics(self, s: FrameState, inner: int, room: int) -> list[Text]:
        pal = self.theme.palette
        active = (self._big(s, inner, room) if self.big else None) or self._active(s, inner)
        for t in self._secondary(s):
            active += self._plain(t, inner, self._style(pal.dim, opacity=s.opacity, dim=True))
        active = active[:room]
        before = [x for line in s.before for x in self._neighbour(line, inner)]
        after = [x for line in s.after for x in self._neighbour(line, inner)]
        anchor = self.theme.layout.vertical
        top = {
            "top": min(len(before), room // 3),
            "center": (room - len(active)) // 2,
            "bottom": room - len(active) - len(after),
        }[anchor]
        top = max(0, top)
        lines = [Text() for _ in range(room)]
        for i, x in enumerate(reversed(before)):
            if top - 1 - i >= 0:
                lines[top - 1 - i] = x
        lines[top : top + len(active)] = active
        for i, x in enumerate(after):
            at = top + len(active) + i
            if at < room:
                lines[at] = x
        return lines[:room]

    def _case(self, text: str) -> str:
        if self.theme.type.uppercase and graphemes.count(text.upper()) == graphemes.count(text):
            return text.upper()
        return text

    def _active(self, s: FrameState, inner: int) -> list[Text]:
        pal, motion, layout = self.theme.palette, self.theme.motion, self.theme.layout
        prefix = self._case(layout.prefix)
        text = self._case(s.line.text) if s.line else ""
        hang = graphemes.cells(prefix)
        if hang > inner // 3:
            prefix, hang = "", 0
        gs = graphemes.split(text)
        timed = s.word_timing != "none" and motion.highlight != "none"
        out: list[Text] = []
        ranges = graphemes.wrap(text, inner - hang - 1)
        cursor = CURSOR[motion.cursor] if s.cursor else ""
        placed = False
        for n, (a, b) in enumerate(ranges):
            line = Text()
            if prefix:
                indent = prefix if n == 0 else (" " * hang if layout.align == "left" else "")
                line.append(indent, self._style(pal.dim, opacity=s.opacity, dim=True))
            show = min(b, s.visible)
            sung = min(max(a, s.sung), show) if timed else a
            if sung > a:
                line.append("".join(gs[a:sung]), self._style(pal.accent, opacity=s.opacity, bold=True))
            if show > sung:
                line.append("".join(gs[sung:show]), self._style(pal.text, opacity=s.opacity, bold=not timed))
            hidden = sum(graphemes.cells(g) for g in gs[max(show, a) : b])
            here = cursor and not placed and s.visible <= b
            if here:
                placed = True
                line.append(cursor, self._style(pal.cursor, bold=True))
                hidden = max(0, hidden - 1)
            if hidden:  # keeps centred text still while it is being typed
                line.append(" " * hidden, self._style(pal.text))
            out.append(line)
        return out

    def _big(self, s: FrameState, inner: int, room: int) -> list[Text] | None:
        """The line in large letters, or None when it would not fit whole: small text is better than half a line."""
        text = self._case(s.line.text) if s.line else ""
        if not text or not letters.fits(text):
            return None
        ranges = letters.wrap(text, inner - 3)
        if ranges is None or len(ranges) * letters.ROWS > room:
            return None
        pal, motion = self.theme.palette, self.theme.motion
        timed = s.word_timing != "none" and motion.highlight != "none"
        sung = self._style(pal.accent, opacity=s.opacity)
        plain, cursor = self._style(pal.text, opacity=s.opacity), self._style(pal.cursor)
        gs = graphemes.split(text)
        shape = LARGE_CURSOR[motion.cursor] if s.cursor else ()
        placed = not shape
        out: list[Text] = []
        for a, b in ranges:
            here = not placed and s.visible <= b
            placed = placed or here
            for row in range(letters.ROWS):
                line = Text()
                for i in range(a, b):
                    if here and i == max(a, s.visible):
                        line.append(shape[row], cursor)
                    art = letters.cells(gs[i])[row]
                    shown = i < s.visible
                    line.append(art if shown else " " * len(art), sung if timed and i < s.sung else plain)
                if here and s.visible >= b:
                    line.append(shape[row], cursor)
                elif here:  # the cursor stands where the next letter will be, so centered lines keep still
                    line.right_crop(3)
                    line.append("   ", plain)
                else:
                    line.append("   ", plain)
                out.append(line)
        return out

    def _secondary(self, s: FrameState) -> list[str]:
        out = [s.line.translation] if s.line and s.line.translation else []
        for other in s.companions:
            out += filter(None, (other.text, other.translation))
        return [self._case(x) for x in out[:3]]

    def _neighbour(self, line: LineState, inner: int) -> list[Text]:
        text = self._case(self.theme.layout.prefix) + self._case(line.text)
        return self._plain(text, inner, self._style(self.theme.palette.dim, dim=True))

    def _plain(self, text: str, inner: int, style: Style) -> list[Text]:
        gs = graphemes.split(text)
        return [Text("".join(gs[a:b]), style=style) for a, b in graphemes.wrap(text, inner)]

    def _visualizer(self, levels: Sequence[float], inner: int, height: int) -> list[Text]:
        v = self.theme.visualizer
        rows = min(6, height // 5)
        if v.kind == "none" or rows < 1 or not len(levels):
            return []
        slot = max(1, inner // len(levels))
        bar = max(1, slot - 1) if slot > 1 else 1
        gap = slot - bar
        style = self._style(self.theme.palette.accent, opacity=0.35 + 0.65 * v.opacity)
        out = []
        for row in range(rows):
            floor = rows - 1 - row
            text = ""
            for level in levels[: inner // slot]:
                eighths = math.ceil(float(level) * rows * 8 - 1e-9) - floor * 8
                cell = BLOCKS[min(8, max(1 if floor == 0 else 0, eighths))]
                text += cell * bar + " " * gap
            out.append(Text(text[: len(text) - gap] if gap else text, style=style))
        return out
