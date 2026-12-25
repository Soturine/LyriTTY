"""Themes are data only: colors, type, layout, motion and effects. No code, no URLs, no file paths."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from lyritty.domain.codec import spec

HEX = r"#[0-9A-Fa-f]{6}"
SLUG = r"[a-z0-9][a-z0-9-]{0,47}"


def _color(default: str) -> str:
    return spec(default, pattern=HEX)  # type: ignore[no-any-return]


@dataclass(frozen=True, slots=True)
class Palette:
    background: str = _color("#060A08")
    background_end: str = _color("#060A08")
    text: str = _color("#D7FFE3")
    dim: str = _color("#4F7F62")
    accent: str = _color("#5CFF9A")
    cursor: str = _color("#5CFF9A")
    frame: str = _color("#2C5B40")


@dataclass(frozen=True, slots=True)
class Typography:
    families: tuple[str, ...] = spec(("Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Menlo"), max_len=8)
    #: Percent of the frame's shorter side.
    size: float = spec(9.0, lo=2, hi=24)
    weight: int = spec(400, lo=100, hi=900)
    spacing: float = spec(0.0, lo=-10, hi=60)
    line_height: float = spec(1.3, lo=0.9, hi=2.5)
    uppercase: bool = False


@dataclass(frozen=True, slots=True)
class Layout:
    align: Literal["left", "center", "right"] = "center"
    vertical: Literal["top", "center", "bottom"] = "center"
    margin: float = spec(8.0, lo=0, hi=30)
    prefix: str = spec("", max_len=8)
    #: Terminal window chrome around the frame: none, a thin border, or a title bar with a border.
    chrome: Literal["none", "border", "window"] = "none"


@dataclass(frozen=True, slots=True)
class Motion:
    reveal: Literal["cut", "typewriter", "word", "fade", "slide"] = "typewriter"
    ms_per_char: int = spec(45, lo=1, hi=1000)
    #: Typing never takes longer than this share of the line, so the full text is always readable.
    max_fill: float = spec(0.7, lo=0.05, hi=1.0)
    highlight: Literal["none", "word", "sweep"] = "none"
    cursor: Literal["none", "block", "bar", "underscore"] = "block"
    blink_ms: int = spec(530, lo=0, hi=5000)
    enter_ms: int = spec(180, lo=0, hi=3000)
    exit_ms: int = spec(0, lo=0, hi=3000)
    pulse: float = spec(0.0, lo=0, hi=1)
    glitch: float = spec(0.0, lo=0, hi=1)
    lines_before: int = spec(0, lo=0, hi=4)
    lines_after: int = spec(0, lo=0, hi=4)


@dataclass(frozen=True, slots=True)
class Effects:
    glow: float = spec(0.0, lo=0, hi=1)
    scanlines: float = spec(0.0, lo=0, hi=1)
    vignette: float = spec(0.0, lo=0, hi=1)


@dataclass(frozen=True, slots=True)
class Visualizer:
    kind: Literal["none", "bars", "mirror", "wave", "blocks"] = "none"
    bands: int = spec(28, lo=4, hi=64)
    height: float = spec(9.0, lo=1, hi=60)
    position: Literal["top", "bottom"] = "bottom"
    opacity: float = spec(0.7, lo=0.05, hi=1)


@dataclass(frozen=True, slots=True)
class Theme:
    id: str = spec("custom", pattern=SLUG)
    name: str = spec("Custom", max_len=60)
    format: Literal[1] = 1
    author: str = spec("", max_len=80)
    license: str = spec("", max_len=80)
    palette: Palette = Palette()
    type: Typography = Typography()
    layout: Layout = Layout()
    motion: Motion = Motion()
    effects: Effects = Effects()
    visualizer: Visualizer = Visualizer()


def calm(theme: Theme) -> Theme:
    """The reduced-motion version of a theme: same look, nothing that moves, blinks or flickers."""
    return replace(
        theme,
        motion=replace(theme.motion, reveal="cut", blink_ms=0, enter_ms=0, exit_ms=0, pulse=0.0, glitch=0.0),
        effects=replace(theme.effects, scanlines=0.0),
        visualizer=replace(theme.visualizer, kind="none"),
    )


BUILTIN: tuple[Theme, ...] = (
    Theme(
        id="classic-terminal",
        name="Classic Terminal",
        layout=Layout(align="left", prefix="> "),
        motion=Motion(lines_before=2),
        effects=Effects(glow=0.25, scanlines=0.12, vignette=0.2),
        visualizer=Visualizer(kind="blocks", opacity=0.45),
    ),
    Theme(
        id="neon-typewriter",
        name="Neon Typewriter",
        palette=Palette("#0B0718", "#1B0B2E", "#F6F1FF", "#7A6A9C", "#FF4FA3", "#35E6FF", "#4A2E70"),
        type=Typography(size=10.0, weight=600),
        motion=Motion(ms_per_char=38, cursor="bar", pulse=0.35, highlight="word", lines_after=0),
        effects=Effects(glow=0.75, vignette=0.25),
        visualizer=Visualizer(kind="mirror", opacity=0.6),
    ),
    Theme(
        id="minimal-karaoke",
        name="Minimal Karaoke",
        palette=Palette("#101214", "#101214", "#F4F4F0", "#74787C", "#FFD166", "#FFD166", "#2A2E32"),
        type=Typography(families=("Segoe UI Semibold", "Inter", "Noto Sans", "Helvetica Neue"), size=9.6, weight=600),
        motion=Motion(
            reveal="fade", highlight="sweep", cursor="none", enter_ms=160, exit_ms=120, lines_before=1, lines_after=1
        ),
    ),
    Theme(
        id="amber-crt",
        name="Amber CRT",
        palette=Palette("#120A02", "#1C1004", "#FFC46B", "#8F6426", "#FFE0A8", "#FFB23E", "#5C3C10"),
        layout=Layout(align="left", chrome="border", prefix="$ "),
        motion=Motion(ms_per_char=55, cursor="underscore", lines_before=3),
        effects=Effects(glow=0.5, scanlines=0.3, vignette=0.45),
        visualizer=Visualizer(kind="wave", opacity=0.55),
    ),
    Theme(
        id="high-contrast",
        name="High Contrast",
        palette=Palette("#000000", "#000000", "#FFFFFF", "#A6A6A6", "#FFE600", "#FFE600", "#FFFFFF"),
        type=Typography(size=11.0, weight=700),
        motion=Motion(reveal="cut", highlight="word", cursor="none", lines_after=1),
    ),
    Theme(
        id="retro-dos",
        name="Retro DOS",
        palette=Palette("#0A1A8C", "#0A1A8C", "#FFFFFF", "#9FB0EE", "#FFFF66", "#FFFFFF", "#C8D2FF"),
        type=Typography(families=("Lucida Console", "Consolas", "DejaVu Sans Mono"), size=8.0, uppercase=True),
        layout=Layout(align="left", chrome="window", prefix="C:\\>"),
        motion=Motion(ms_per_char=30, cursor="underscore", blink_ms=400, lines_before=2),
        visualizer=Visualizer(kind="blocks", bands=20, opacity=0.6),
    ),
    Theme(
        id="paper-tape",
        name="Paper Tape",
        palette=Palette("#F3EFE4", "#E9E2D0", "#1C1B19", "#807A6C", "#B3261E", "#B3261E", "#BDB59F"),
        type=Typography(families=("Courier New", "Courier", "DejaVu Sans Mono"), size=9.2, weight=700),
        motion=Motion(ms_per_char=60, cursor="none", lines_before=1, highlight="word"),
        visualizer=Visualizer(kind="none"),
    ),
    Theme(
        id="cold-boot",
        name="Cold Boot",
        palette=Palette("#05080F", "#0A1626", "#DCEBFF", "#5B7596", "#6FC3FF", "#6FC3FF", "#21405F"),
        type=Typography(size=9.4),
        layout=Layout(chrome="window"),
        motion=Motion(reveal="typewriter", glitch=0.5, cursor="block", exit_ms=140, highlight="sweep"),
        effects=Effects(glow=0.35, scanlines=0.15, vignette=0.3),
        visualizer=Visualizer(kind="bars"),
    ),
    Theme(
        id="code-desk",
        name="Code Desk",
        palette=Palette("#1C2130", "#1C2130", "#D8DEEC", "#7C88A5", "#8FB8FF", "#FFC777", "#46506B"),
        type=Typography(size=8.2, line_height=1.45),
        layout=Layout(align="left", chrome="window"),
        motion=Motion(ms_per_char=34, cursor="bar", highlight="word", lines_before=2, lines_after=1),
    ),
    Theme(
        id="late-edition",
        name="Late Edition",
        palette=Palette("#173A34", "#0C211E", "#F5ECDB", "#8FAAA1", "#FFB07C", "#FFB07C", "#3D635B"),
        type=Typography(
            families=("Georgia", "Noto Serif", "DejaVu Serif", "Times New Roman"), size=11.5, line_height=1.2
        ),
        layout=Layout(align="left", vertical="bottom", margin=9),
        motion=Motion(reveal="word", highlight="none", cursor="none", exit_ms=160),
    ),
)


def builtin(theme_id: str) -> Theme | None:
    return next((t for t in BUILTIN if t.id == theme_id), None)
