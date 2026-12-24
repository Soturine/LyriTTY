"""Per-user preferences. Local file only; a broken file falls back to defaults instead of blocking the app."""

from __future__ import annotations

import contextlib
import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from lyritty.domain.codec import from_json, spec, to_json
from lyritty.errors import LyrittyError
from lyritty.storage.files import config_dir, write_atomic

MAX_RECENT = 12


@dataclass(frozen=True, slots=True)
class Settings:
    language: Literal["auto", "en", "pt-BR"] = "auto"
    reduced_motion: bool = False
    latency_ms: int = spec(0, lo=-1000, hi=1000)
    output_folder: str = spec("", max_len=1024)
    recent: tuple[str, ...] = spec((), max_len=MAX_RECENT)
    safe_top: float = spec(10.0, lo=0, hi=45)
    safe_bottom: float = spec(20.0, lo=0, hi=45)
    safe_side: float = spec(6.0, lo=0, hi=45)
    lyrics_lookup: bool = False
    contrast: Literal["auto", "on", "off"] = "auto"
    snap: bool = False
    #: Page or e-mail sent to lrclib.net with a lyrics search, as that service asks. Empty: no searches.
    contact: str = spec("", max_len=120)
    #: Where the Studio's window and its dividers were, as Qt wrote them (base64).
    window: str = spec("", max_len=2000)
    dividers: tuple[str, ...] = spec((), max_len=4)


def _path() -> Path:
    return config_dir() / "settings.json"


def load() -> Settings:
    with contextlib.suppress(OSError, ValueError, LyrittyError):
        return from_json(Settings, json.loads(_path().read_text("utf-8")))
    return Settings()


def save(settings: Settings) -> None:
    with contextlib.suppress(LyrittyError):  # preferences are never worth interrupting the user's work
        write_atomic(_path(), (json.dumps(to_json(settings), ensure_ascii=False, indent=1) + "\n").encode())


def remember(settings: Settings, path: Path) -> Settings:
    text = str(path.resolve())
    recent = (text, *(r for r in settings.recent if r != text))[:MAX_RECENT]
    return replace(settings, recent=recent)
