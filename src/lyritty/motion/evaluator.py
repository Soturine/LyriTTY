"""Pure motion: (timeline, motion settings, t) -> FrameState.

The terminal, the studio preview and the video renderer all draw this same state. Nothing here reads a clock.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import Literal

from lyritty.domain.cues import WordTiming
from lyritty.domain.theme import Motion
from lyritty.domain.timeline import ResolvedCue, Timeline
from lyritty.motion import graphemes

Status = Literal["empty", "unsynced", "before", "active", "gap", "after"]


@dataclass(frozen=True, slots=True)
class LineState:
    cue_id: str
    text: str
    translation: str = ""


@dataclass(frozen=True, slots=True)
class FrameState:
    t_ms: int
    status: Status
    line: LineState | None = None
    #: Graphemes already revealed, and how many exist.
    visible: int = 0
    total: int = 0
    #: Graphemes already sung. Equals `total` when the line has no word times: the whole line is highlighted.
    sung: int = 0
    word_timing: WordTiming = "none"
    #: (first grapheme, end grapheme) of the word being sung, if any.
    current_word: tuple[int, int] | None = None
    progress: float = 0.0
    opacity: float = 1.0
    #: 1.0 = one line-height below its resting place, 0.0 = in place.
    slide: float = 0.0
    pulse: float = 0.0
    glitch: float = 0.0
    seed: int = 0
    cursor: bool = False
    companions: tuple[LineState, ...] = ()
    before: tuple[LineState, ...] = ()
    after: tuple[LineState, ...] = ()
    next_in_ms: int | None = None

    def semantic(self) -> tuple[object, ...]:
        """What must be identical on every surface (fonts and pixels legitimately differ)."""
        return (
            self.status,
            self.line,
            self.visible,
            self.total,
            self.sung,
            self.current_word,
            self.cursor,
            self.companions,
            self.before,
            self.after,
        )


def _ease_out(x: float) -> float:
    return 1.0 - (1.0 - min(1.0, max(0.0, x))) ** 3


def evaluate(timeline: Timeline, motion: Motion, t_ms: int, *, reduced_motion: bool = False) -> FrameState:
    if not timeline.cues:
        if not timeline.untimed:
            return FrameState(t_ms, "empty")
        head = tuple(LineState(c.id, c.text, c.translation) for c in timeline.untimed[: motion.lines_after + 1])
        return FrameState(t_ms, "unsynced", after=head)

    active = timeline.active_at(t_ms)
    if not active or not active[0].cue.text:
        return _idle(timeline, motion, t_ms, blank=active[0] if active else None, reduced=reduced_motion)

    r = active[0]
    text = r.cue.text
    total = graphemes.count(text)
    elapsed, length = t_ms - r.start_ms, r.end_ms - r.start_ms
    visible, typing = _revealed(r, motion, t_ms, total, reduced_motion)
    sung, current = _sung(r, motion, t_ms, total)

    opacity = 1.0
    slide = glitch = pulse = 0.0
    if not reduced_motion:
        enter = min(motion.enter_ms, length // 2)
        leave = min(motion.exit_ms, length // 2)
        if motion.reveal in ("fade", "slide") and enter > 0:
            opacity = _ease_out(elapsed / enter)
            if motion.reveal == "slide":
                slide = 1.0 - opacity
        if leave > 0 and r.end_ms - t_ms < leave:
            opacity = min(opacity, (r.end_ms - t_ms) / leave)
        if motion.glitch > 0 and elapsed < 160:
            glitch = motion.glitch * (1 - elapsed / 160)
        if motion.pulse > 0:
            origin = max((w.start_ms for w in r.words if w.start_ms <= t_ms), default=r.start_ms)
            pulse = motion.pulse * max(0.0, 1 - (t_ms - origin) / 260)

    index = timeline.index_of(r.cue.id)
    companion_ids = {a.cue.id for a in active}
    return FrameState(
        t_ms,
        "active",
        _line(r),
        visible,
        total,
        sung,
        r.cue.word_timing,
        current,
        progress=min(1.0, max(0.0, elapsed / max(1, length))),
        opacity=opacity,
        slide=slide,
        pulse=pulse,
        glitch=glitch,
        seed=zlib.crc32(f"{r.cue.id}:{t_ms // 50}".encode()),
        cursor=_cursor(motion, elapsed, typing, reduced_motion),
        companions=tuple(_line(a) for a in active[1:] if a.cue.text),
        before=_around(timeline, index, -1, motion.lines_before, companion_ids),
        after=_around(timeline, index, +1, motion.lines_after, companion_ids),
        next_in_ms=_next_in(timeline, t_ms),
    )


def _idle(timeline: Timeline, motion: Motion, t_ms: int, blank: ResolvedCue | None, reduced: bool) -> FrameState:
    i = timeline.previous_before(t_ms)
    first = timeline.next_text(0)
    if timeline.next_text(i + 1) is None:
        status: Status = "after"
    elif first is None or timeline.index_of(first.cue.id) > i:
        status = "before"
    else:
        status = "gap"
    since = t_ms - (blank.start_ms if blank else (timeline.cues[i].end_ms if i >= 0 else 0))
    return FrameState(
        t_ms,
        status,
        cursor=status != "after" and _cursor(motion, max(0, since), False, reduced),
        before=_around(timeline, i + 1, -1, motion.lines_before, set()),
        after=_around(timeline, i, +1, motion.lines_after, set()),
        next_in_ms=_next_in(timeline, t_ms),
    )


def _line(r: ResolvedCue) -> LineState:
    return LineState(r.cue.id, r.cue.text, r.cue.translation)


def _around(timeline: Timeline, index: int, step: int, n: int, skip: set[str]) -> tuple[LineState, ...]:
    """Up to `n` neighbouring lines with text, in reading order."""
    out: list[LineState] = []
    i = index + step
    while len(out) < n and 0 <= i < len(timeline.cues):
        r = timeline.cues[i]
        if r.cue.text and r.cue.id not in skip:
            out.append(_line(r))
        i += step
    return tuple(out if step > 0 else reversed(out))


def _next_in(timeline: Timeline, t_ms: int) -> int | None:
    following = timeline.next_text(timeline.previous_before(t_ms) + 1)
    return None if following is None else following.start_ms - t_ms


def _revealed(r: ResolvedCue, motion: Motion, t_ms: int, total: int, reduced: bool) -> tuple[int, bool]:
    if reduced or motion.reveal not in ("typewriter", "word"):
        return total, False
    if r.words:
        shown = 0
        for w in r.words:
            n = graphemes.count(w.text)
            if t_ms < w.start_ms:
                break
            if motion.reveal == "word":
                shown += n
                continue
            span = min(n * motion.ms_per_char, max(1, w.end_ms - w.start_ms))
            typed = min(n, (t_ms - w.start_ms) * n // max(1, span) + 1)
            shown += typed
            if typed < n:
                break
        return min(shown, total), shown < total
    if motion.reveal == "word":  # no word times: show the line rather than invent them
        return total, False
    span = min(total * motion.ms_per_char, int((r.end_ms - r.start_ms) * motion.max_fill))
    if span <= 0 or t_ms - r.start_ms >= span:
        return total, False
    return (t_ms - r.start_ms) * total // span, True


def _sung(r: ResolvedCue, motion: Motion, t_ms: int, total: int) -> tuple[int, tuple[int, int] | None]:
    if motion.highlight == "none" or not r.words:
        return total, None
    at = 0
    for w in r.words:
        n = graphemes.count(w.text)
        if t_ms < w.start_ms:
            return at, None
        if t_ms < w.end_ms:
            if motion.highlight == "word":
                return at + n, (at, at + n)
            done = (t_ms - w.start_ms) * n // max(1, w.end_ms - w.start_ms)
            return at + done, (at, at + n)
        at += n
    return total, None


def _cursor(motion: Motion, since_ms: int, typing: bool, reduced: bool) -> bool:
    if motion.cursor == "none":
        return False
    if reduced or typing or motion.blink_ms <= 0:
        return True
    return (since_ms // motion.blink_ms) % 2 == 0
