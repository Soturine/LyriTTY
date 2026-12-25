"""The project: everything needed to replay or render a piece, except the media itself."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Literal

from lyritty.domain.codec import spec
from lyritty.domain.cues import MAX_TIME_MS, Cue, Lyrics
from lyritty.domain.theme import BUILTIN, SLUG, Theme, builtin
from lyritty.domain.timeline import Timeline

SCHEMA_VERSION = 1
MAX_MARKERS = 500
MAX_CLIPS = 200


@dataclass(frozen=True, slots=True)
class Media:
    """Reference to a local file. `path` is relative to the project file whenever possible."""

    path: str = spec("", max_len=1024)
    sha256: str = spec("", pattern=r"([0-9a-f]{64})?")
    duration_ms: int = spec(0, lo=0, hi=MAX_TIME_MS)


@dataclass(frozen=True, slots=True)
class Marker:
    id: str = spec(pattern=SLUG)
    name: str = spec("", max_len=80)
    t_ms: int = spec(0, lo=0, hi=MAX_TIME_MS)


@dataclass(frozen=True, slots=True)
class Clip:
    """A named excerpt. Coordinates stay absolute; only the exported file starts at zero."""

    id: str = spec(pattern=SLUG)
    name: str = spec("", max_len=80)
    start_ms: int = spec(0, lo=0, hi=MAX_TIME_MS)
    end_ms: int = spec(15_000, lo=1, hi=MAX_TIME_MS)
    theme_id: str = spec("", pattern=f"({SLUG})?")
    profile: str = spec("", pattern=f"({SLUG})?")
    fade_in_ms: int = spec(0, lo=0, hi=10_000)
    fade_out_ms: int = spec(0, lo=0, hi=10_000)

    def __post_init__(self) -> None:
        if self.end_ms <= self.start_ms:
            raise ValueError("must end after it starts")


@dataclass(frozen=True, slots=True)
class Film:
    """Clean screen for recording the monitor with a phone or a screen recorder."""

    countdown_s: int = spec(3, lo=0, hi=30)
    loop: bool = True
    aspect: Literal["screen", "9:16", "1:1", "16:9"] = "9:16"
    margin: float = spec(6.0, lo=0, hi=30)
    dim: float = spec(0.0, lo=0, hi=0.8)


@dataclass(frozen=True, slots=True)
class RenderPrefs:
    profile: str = spec("vertical-1080", pattern=SLUG)
    audio: bool = True
    background: str = spec("", max_len=1024)
    background_dim: float = spec(0.45, lo=0, hi=1)
    credit: str = spec("", max_len=80)


@dataclass(frozen=True, slots=True)
class Project:
    schema_version: Literal[1] = 1
    title: str = spec("", max_len=200)
    artist: str = spec("", max_len=200)
    media: Media | None = None
    lyrics: Lyrics = field(default_factory=Lyrics)
    global_offset_ms: int = spec(0, lo=-600_000, hi=600_000)
    theme_id: str = spec("classic-terminal", pattern=SLUG)
    themes: tuple[Theme, ...] = spec((), max_len=64)
    markers: tuple[Marker, ...] = spec((), max_len=MAX_MARKERS)
    clips: tuple[Clip, ...] = spec((), max_len=MAX_CLIPS)
    film: Film = field(default_factory=Film)
    render: RenderPrefs = field(default_factory=RenderPrefs)

    def __post_init__(self) -> None:
        for name, items in (("theme", self.themes), ("marker", self.markers), ("clip", self.clips)):
            if len({i.id for i in items}) != len(items):
                raise ValueError(f"has repeated {name} ids")

    @property
    def duration_ms(self) -> int | None:
        return self.media.duration_ms if self.media and self.media.duration_ms else None

    def theme(self, theme_id: str = "") -> Theme:
        """Project themes shadow built-ins; an unknown id falls back to the first built-in."""
        wanted = theme_id or self.theme_id
        own = next((t for t in self.themes if t.id == wanted), None)
        return own or builtin(wanted) or BUILTIN[0]

    def has_theme(self, theme_id: str) -> bool:
        return any(t.id == theme_id for t in (*self.themes, *BUILTIN))

    def all_themes(self) -> tuple[Theme, ...]:
        own = {t.id for t in self.themes}
        return (*self.themes, *(t for t in BUILTIN if t.id not in own))

    def timeline(self) -> Timeline:
        return Timeline(self.lyrics.cues, self.duration_ms, self.global_offset_ms)

    def with_cues(self, cues: tuple[Cue, ...]) -> Project:
        return replace(self, lyrics=replace(self.lyrics, cues=cues))


def fresh_id(prefix: str, taken: set[str]) -> str:
    n = 1
    while f"{prefix}{n:04d}" in taken:
        n += 1
    return f"{prefix}{n:04d}"
