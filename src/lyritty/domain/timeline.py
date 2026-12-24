"""Resolves cues into half-open [start, end) intervals and answers "what is active at t?"."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass

from lyritty.domain.cues import Cue, Diagnostic, Word

FINAL_HOLD_MS = 5000


@dataclass(frozen=True, slots=True)
class ResolvedWord:
    text: str
    start_ms: int
    end_ms: int


@dataclass(frozen=True, slots=True)
class ResolvedCue:
    """A cue with offsets applied. `start_ms` may be negative when an offset pushed it before the media."""

    cue: Cue
    start_ms: int
    end_ms: int
    words: tuple[ResolvedWord, ...]


class Timeline:
    """Immutable view over timed cues.

    Order is (effective start, source_order). An open end becomes the next strictly later start; the last one
    holds until the media ends, or for FINAL_HOLD_MS when the duration is unknown. When several cues overlap,
    the foreground is the one that started last; equal starts keep source order (first is primary).
    """

    def __init__(self, cues: Iterable[Cue], duration_ms: int | None = None, global_offset_ms: int = 0) -> None:
        self.duration_ms = duration_ms
        self.global_offset_ms = global_offset_ms
        everything = tuple(cues)
        self.untimed = tuple(c for c in everything if not c.is_timed)
        shifted = sorted(
            (
                (c.start_ms + global_offset_ms + c.offset_ms, c.source_order, c)
                for c in everything
                if c.start_ms is not None
            ),
            key=lambda item: item[:2],
        )
        starts = [s for s, _, _ in shifted]
        resolved: list[ResolvedCue] = []
        for start, _, cue in shifted:
            shift = global_offset_ms + cue.offset_ms
            if cue.end_ms is not None:
                end = cue.end_ms + shift
            else:
                following = bisect_right(starts, start)
                if following < len(starts):
                    end = starts[following]
                elif duration_ms is not None and duration_ms > start:
                    end = duration_ms
                else:
                    end = start + FINAL_HOLD_MS
            resolved.append(ResolvedCue(cue, start, end, _resolve_words(cue.words, shift, end)))
        self.cues = tuple(resolved)
        self._starts = starts
        self._max_end: list[int] = []
        high = -(1 << 62)
        for r in resolved:
            high = max(high, r.end_ms)
            self._max_end.append(high)
        self._position = {r.cue.id: i for i, r in enumerate(resolved)}
        n = len(resolved)
        self._next_text = [n] * (n + 1)
        for i in range(n - 1, -1, -1):
            self._next_text[i] = i if resolved[i].cue.text else self._next_text[i + 1]

    def active_at(self, t_ms: int) -> tuple[ResolvedCue, ...]:
        """Active cues, foreground first: latest start, then source order."""
        i = bisect_right(self._starts, t_ms) - 1
        found: list[ResolvedCue] = []
        while i >= 0 and self._max_end[i] > t_ms:
            if self.cues[i].end_ms > t_ms:
                found.append(self.cues[i])
            i -= 1
        found.sort(key=lambda r: (-r.start_ms, r.cue.source_order))
        return tuple(found)

    def previous_before(self, t_ms: int) -> int:
        """Index of the last cue with start <= t, or -1."""
        return bisect_right(self._starts, t_ms) - 1

    def next_text(self, index: int) -> ResolvedCue | None:
        """First cue at or after `index` that has text."""
        i = self._next_text[min(max(index, 0), len(self.cues))]
        return self.cues[i] if i < len(self.cues) else None

    def index_of(self, cue_id: str) -> int:
        return self._position[cue_id]

    def __len__(self) -> int:
        return len(self.cues)


def _resolve_words(words: tuple[Word, ...], shift: int, cue_end: int) -> tuple[ResolvedWord, ...]:
    out = []
    for i, w in enumerate(words):
        start = w.start_ms + shift
        if w.end_ms is not None:
            end = w.end_ms + shift
        elif i + 1 < len(words):
            end = words[i + 1].start_ms + shift
        else:
            end = max(cue_end, start)
        out.append(ResolvedWord(w.text, start, end))
    return tuple(out)


def check_timeline(timeline: Timeline) -> list[Diagnostic]:
    """Timing findings. They are warnings: overlaps and gaps can be artistic choices."""
    out: list[Diagnostic] = []
    duration = timeline.duration_ms

    def warn(code: str, message: str, cue: Cue) -> None:
        out.append(Diagnostic("warning", code, message, cue_id=cue.id))

    previous: ResolvedCue | None = None
    for r in timeline.cues:
        if r.end_ms <= 0:
            warn("cue-before-start", "The offset moves this line entirely before the audio; it is never shown.", r.cue)
        elif r.start_ms < 0:
            warn("cue-negative-start", "The offset moves the start of this line before the audio.", r.cue)
        if duration is not None and r.start_ms >= duration:
            warn("cue-after-end", "This line starts after the audio ends.", r.cue)
        elif duration is not None and r.cue.end_ms is not None and r.end_ms > duration:
            warn("cue-past-end", "This line ends after the audio ends.", r.cue)
        if r.words and (r.words[0].start_ms < r.start_ms or r.words[-1].start_ms >= r.end_ms):
            warn("words-outside-cue", "Some word times are outside this line's interval.", r.cue)
        if previous is not None and previous.end_ms > r.start_ms and previous.start_ms != r.start_ms:
            warn("cue-overlap", f"This line starts while '{previous.cue.id}' is still showing.", r.cue)
        previous = r
    for cue in timeline.untimed:
        out.append(Diagnostic("warning", "cue-untimed", "This line has no time yet.", cue_id=cue.id))
    return out
