"""Export settings and the frame clock. All frame times are exact fractions; nothing accumulates."""

from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Literal, cast

from lyritty.errors import InputError

Format = Literal["mp4", "webm", "webm-alpha", "gif", "png"]
Quality = Literal["draft", "standard", "high"]
SUFFIX: dict[Format, str] = {"mp4": ".mp4", "webm": ".webm", "webm-alpha": ".webm", "gif": ".gif", "png": ""}
RATES = {
    "24": Fraction(24),
    "25": Fraction(25),
    "30": Fraction(30),
    "60": Fraction(60),
    "15": Fraction(15),
    "12": Fraction(12),
    "23.976": Fraction(24000, 1001),
    "29.97": Fraction(30000, 1001),
    "59.94": Fraction(60000, 1001),
}
MAX_SIDE = 4096
MAX_GIF_MS = 30_000


@dataclass(frozen=True, slots=True)
class RenderSpec:
    width: int = 1080
    height: int = 1920
    fps: Fraction = Fraction(30)
    format: Format = "mp4"
    quality: Quality = "standard"

    def __post_init__(self) -> None:
        for side in (self.width, self.height):
            if not 64 <= side <= MAX_SIDE or side % 2:
                raise InputError("bad-size", f"Width and height must be even numbers from 64 to {MAX_SIDE}.")
        if self.fps not in RATES.values():
            raise InputError("bad-fps", "Frame rate must be one of: " + ", ".join(RATES))
        if self.format == "gif" and (max(self.width, self.height) > 960 or self.fps > 30):
            raise InputError("gif-too-big", "GIF export is limited to 960 px and 30 fps.", "Use MP4 for larger videos.")

    def frame_count(self, start_ms: int, end_ms: int) -> int:
        """Nearest whole number of frames, so picture and sound differ by at most half a frame."""
        return max(1, int(Fraction(end_ms - start_ms, 1000) * self.fps + Fraction(1, 2)))

    def time_of(self, frame: int, start_ms: int) -> int:
        """Media time shown by `frame`. Flooring to whole ms is exact for whole-ms cue boundaries."""
        return start_ms + int(Fraction(frame * 1000) / self.fps)


@dataclass(frozen=True, slots=True)
class Profile:
    id: str
    name: str
    spec: RenderSpec


PROFILES: tuple[Profile, ...] = (
    Profile("vertical-1080", "Vertical 9:16 · 1080x1920 · 30 fps", RenderSpec()),
    Profile("vertical-1080-60", "Vertical 9:16 · 1080x1920 · 60 fps", RenderSpec(fps=Fraction(60))),
    Profile("vertical-720", "Vertical 9:16 · 720x1280 · 30 fps", RenderSpec(720, 1280)),
    Profile("square-1080", "Square 1:1 · 1080x1080 · 30 fps", RenderSpec(1080, 1080)),
    Profile("landscape-1080", "Landscape 16:9 · 1920x1080 · 30 fps", RenderSpec(1920, 1080)),
    Profile("draft", "Quick draft 9:16 · 360x640 · 15 fps", RenderSpec(360, 640, Fraction(15), quality="draft")),
    Profile("gif-vertical", "GIF 9:16 · 360x640 · 15 fps · silent", RenderSpec(360, 640, Fraction(15), "gif")),
    Profile("overlay-alpha", "Transparent WebM · 1920x1080 · 30 fps", RenderSpec(1920, 1080, format="webm-alpha")),
)


def profile(profile_id: str) -> Profile:
    for p in PROFILES:
        if p.id == profile_id:
            return p
    raise InputError(
        "unknown-profile", f"Unknown export profile '{profile_id}'.", "Use one of: " + ", ".join(p.id for p in PROFILES)
    )


def customize(spec: RenderSpec, *, size: str = "", fps: str = "", fmt: str = "", quality: str = "") -> RenderSpec:
    """Apply textual overrides from the CLI or the studio, with clear errors."""
    if size:
        w, x, h = size.lower().partition("x")
        if not (x and w.isdecimal() and h.isdecimal()):
            raise InputError("bad-size", "Write the size as WIDTHxHEIGHT, for example 1080x1920.")
        spec = replace(spec, width=int(w), height=int(h))
    if fps:
        if fps not in RATES:
            raise InputError("bad-fps", "Frame rate must be one of: " + ", ".join(RATES))
        spec = replace(spec, fps=RATES[fps])
    if fmt:
        if fmt not in SUFFIX:
            raise InputError("bad-format", "Format must be one of: " + ", ".join(SUFFIX))
        spec = replace(spec, format=fmt)
    if quality:
        if quality not in ("draft", "standard", "high"):
            raise InputError("bad-quality", "Quality must be draft, standard or high.")
        spec = replace(spec, quality=cast(Quality, quality))
    return spec
