"""Canonical lyric model. Times are integer milliseconds on the media timeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from lyritty.domain.codec import spec
from lyritty.errors import InputError

MAX_TIME_MS = 24 * 3600 * 1000
MAX_TEXT = 2000
MAX_WORDS = 1000
MAX_WORD_TEXT = 400

WordTiming = Literal["none", "source", "manual", "estimated"]


@dataclass(frozen=True, slots=True)
class Word:
    """A timed fragment. `text` keeps its own surrounding spaces so fragments join back into the line."""

    text: str = spec(max_len=MAX_WORD_TEXT)
    start_ms: int = spec(lo=0, hi=MAX_TIME_MS)
    end_ms: int | None = spec(None, lo=0, hi=MAX_TIME_MS)


@dataclass(frozen=True, slots=True)
class Cue:
    """One lyric line.

    `start_ms is None` means the line has no timing yet; it is never shown as synchronized.
    An empty `text` with a start is an explicit clear (instrumental gap).
    `word_timing` says where word times came from; "estimated" is never presented as real sync.
    """

    id: str = spec(max_len=64, pattern=r"[A-Za-z0-9_-]+")
    text: str = spec(max_len=MAX_TEXT)
    start_ms: int | None = spec(None, lo=0, hi=MAX_TIME_MS)
    end_ms: int | None = spec(None, lo=0, hi=MAX_TIME_MS)
    source_order: int = spec(0, lo=0, hi=1_000_000)
    words: tuple[Word, ...] = spec((), max_len=MAX_WORDS)
    word_timing: WordTiming = "none"
    offset_ms: int = spec(0, lo=-600_000, hi=600_000)
    translation: str = spec("", max_len=MAX_TEXT)

    def __post_init__(self) -> None:
        for value in (self.start_ms, self.end_ms):
            if value is not None and not 0 <= value <= MAX_TIME_MS:
                raise ValueError(f"cue {self.id}: time {value} is outside 0..{MAX_TIME_MS} ms")
        if self.start_ms is None:
            if self.end_ms is not None or self.words:
                raise ValueError(f"cue {self.id}: end or word times need a start time")
        elif self.end_ms is not None and self.end_ms <= self.start_ms:
            raise ValueError(f"cue {self.id}: end must be after start")
        if bool(self.words) != (self.word_timing != "none"):
            raise ValueError(f"cue {self.id}: word_timing does not match its words")
        if self.words:
            if "".join(w.text for w in self.words) != self.text:
                raise ValueError(f"cue {self.id}: words do not spell the line")
            last = -1
            for w in self.words:
                if w.start_ms < last or (w.end_ms is not None and w.end_ms < w.start_ms):
                    raise ValueError(f"cue {self.id}: word times go backwards")
                last = w.start_ms

    @property
    def is_timed(self) -> bool:
        return self.start_ms is not None


def check_length(cue: Cue) -> Cue:
    """Refuse a line that a project file could not hold, where it is made and not when it is saved."""
    if (
        max(len(cue.text), len(cue.translation)) > MAX_TEXT
        or len(cue.words) > MAX_WORDS
        or any(len(w.text) > MAX_WORD_TEXT for w in cue.words)
    ):
        raise InputError("line-too-long", f"Line {cue.source_order + 1} is too long.", "Split it into shorter lines.")
    return cue


@dataclass(frozen=True, slots=True)
class Lyrics:
    """Lines in display/source order (not necessarily time order) plus untouched source metadata."""

    cues: tuple[Cue, ...] = spec((), max_len=20_000)
    metadata: tuple[tuple[str, str], ...] = spec((), max_len=200)

    def __post_init__(self) -> None:
        if len({c.id for c in self.cues}) != len(self.cues):
            raise ValueError("cue ids must be unique")

    def index(self, cue_id: str) -> int:
        for i, cue in enumerate(self.cues):
            if cue.id == cue_id:
                return i
        raise KeyError(cue_id)

    def get(self, cue_id: str) -> Cue:
        return self.cues[self.index(cue_id)]

    @property
    def timed_count(self) -> int:
        return sum(c.is_timed for c in self.cues)


@dataclass(frozen=True, slots=True)
class Diagnostic:
    """A finding about user input. `line` is 1-based when it refers to a source file."""

    level: Literal["error", "warning", "info"]
    code: str
    message: str
    line: int | None = None
    cue_id: str | None = None
