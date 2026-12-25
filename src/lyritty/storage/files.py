"""Small file primitives: atomic replace, content hash and per-user folders."""

from __future__ import annotations

import contextlib
import hashlib
import os
import tempfile
import time
from pathlib import Path

import platformdirs

from lyritty.errors import OutputError


def cache_dir() -> Path:
    override = os.environ.get("LYRITTY_CACHE_DIR")
    return Path(override) if override else Path(platformdirs.user_cache_dir("LyriTTY", appauthor=False))


def config_dir() -> Path:
    override = os.environ.get("LYRITTY_CONFIG_DIR")
    return Path(override) if override else Path(platformdirs.user_config_dir("LyriTTY", appauthor=False))


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def move(source: Path, target: Path, *, over: bool = False) -> None:
    """Give finished work its final name. On Windows an antivirus may hold what was just written for a moment."""
    for wait in (0.05, 0.1, 0.2, 0.4, 0.0):
        try:
            if over:
                source.replace(target)
            else:
                source.rename(target)
            return
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def write_atomic(path: Path, data: bytes) -> None:
    """Write next to the target and rename, so a crash or full disk never leaves half a file."""
    tmp: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=f".{path.name[:40]}.", suffix=".tmp", dir=path.parent)
        tmp = Path(name)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        move(tmp, path, over=True)
        tmp = None
    except OSError as exc:
        raise OutputError(
            "write-failed",
            f"Cannot write {path.name}: {exc.strerror or exc}",
            "Check free space, permissions and whether another program has the file open.",
        ) from exc
    finally:
        if tmp is not None:
            with contextlib.suppress(OSError):
                tmp.unlink()
