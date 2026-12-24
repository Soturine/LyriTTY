"""Theme files shared between users: plain JSON validated by the same strict codec as projects."""

from __future__ import annotations

import json
from pathlib import Path

from lyritty.domain.codec import from_json, to_json
from lyritty.domain.theme import Theme
from lyritty.errors import InputError
from lyritty.storage.files import write_atomic

SUFFIX = ".lyritheme.json"
KIND = "lyritty/theme"


def dump_theme(theme: Theme, path: Path) -> None:
    write_atomic(path, (json.dumps({"kind": KIND, **to_json(theme)}, ensure_ascii=False, indent=1) + "\n").encode())


def load_theme(path: Path) -> Theme:
    try:
        if path.stat().st_size > 256 * 1024:
            raise InputError("theme-too-large", "Theme files are limited to 256 KB.")
        raw = json.loads(path.read_text("utf-8-sig"))
    except OSError as exc:
        raise InputError("theme-unreadable", f"Cannot open theme: {exc.strerror or exc}") from exc
    except (ValueError, RecursionError) as exc:
        raise InputError("theme-not-json", "This is not a valid theme file.") from exc
    if not isinstance(raw, dict) or raw.pop("kind", None) != KIND:
        raise InputError("theme-kind", "This JSON file is not a LyriTTY theme.")
    return from_json(Theme, raw)
