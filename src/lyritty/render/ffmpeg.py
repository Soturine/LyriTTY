"""Everything that talks to FFmpeg: discovery, capabilities, argument safety and process control."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections import deque
from functools import lru_cache
from pathlib import Path
from typing import IO, Any

from lyritty.errors import DependencyError, OutputError

NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HINT = "Install FFmpeg (Windows: winget install Gyan.FFmpeg) or set LYRITTY_FFMPEG to its folder."


@lru_cache(maxsize=4)
def find(tool: str) -> str:
    """Absolute path of ffmpeg/ffprobe: LYRITTY_FFMPEG, then next to a packaged app, then PATH."""
    name = tool + (".exe" if sys.platform == "win32" else "")
    folders = [os.environ.get("LYRITTY_FFMPEG", "")]
    if getattr(sys, "frozen", False):
        folders += [str(Path(sys.executable).parent / "ffmpeg"), str(Path(sys.executable).parent)]
    for folder in filter(None, folders):
        candidate = Path(folder) / name
        if candidate.is_file():
            return str(candidate.resolve())
    # An explicit PATH keeps Windows from preferring an ffmpeg.exe planted in the current folder.
    path = os.pathsep.join(p for p in os.environ.get("PATH", "").split(os.pathsep) if p and Path(p).is_absolute())
    found = shutil.which(name, path=path)
    if found is None or Path(found).resolve().parent == Path.cwd().resolve():
        raise DependencyError("ffmpeg-missing", f"{tool} was not found.", HINT)
    return found


def file_arg(path: Path) -> str:
    """An absolute `file:` URL-ish argument: never read as an option, another protocol or a sequence pattern."""
    return "file:" + str(path.resolve())


@lru_cache(maxsize=1)
def version() -> str:
    done = subprocess.run(
        [find("ffmpeg"), "-version"], capture_output=True, text=True, timeout=20, check=False, creationflags=NO_WINDOW
    )
    return (done.stdout.splitlines() or ["unknown"])[0][:120]


@lru_cache(maxsize=1)
def encoders() -> frozenset[str]:
    done = subprocess.run(
        [find("ffmpeg"), "-hide_banner", "-encoders"],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
        creationflags=NO_WINDOW,
    )
    return frozenset(re.findall(r"^ [VAS][\w.]{5} (\S+)", done.stdout, re.M))


def pick(*wanted: str) -> str:
    """First available encoder."""
    have = encoders()
    for name in wanted:
        if name in have:
            return name
    raise DependencyError("encoder-missing", f"This FFmpeg has none of these encoders: {', '.join(wanted)}.", HINT)


def redact(text: str) -> str:
    """Remove paths from FFmpeg messages before they reach a log or a report."""
    text = re.sub(r"(file:)?[A-Za-z]:[\\/][^'\"\n]*", "<path>", text)
    return re.sub(r"(file:)?/(?:home|Users|tmp|var|mnt|media)/[^'\"\n]*", "<path>", text)


def probe(path: Path) -> dict[str, Any]:
    """Container and stream facts, read back from the finished file."""
    argv = [
        find("ffprobe"),
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-count_frames",
        "-show_entries",
        "format=duration,size,format_name:stream=index,codec_type,codec_name,width,height,pix_fmt,r_frame_rate,"
        "avg_frame_rate,nb_read_frames,duration,start_time,sample_rate,channels",
        "-of",
        "json",
        file_arg(path),
    ]
    try:
        done = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            check=False,
            creationflags=NO_WINDOW,
        )
        data = json.loads(done.stdout) if done.returncode == 0 else None
    except (subprocess.TimeoutExpired, ValueError):
        data = None
    if not isinstance(data, dict) or not data.get("streams"):
        raise OutputError("verify-failed", "The exported file could not be read back.")
    return data


class Tail:
    """Keeps the last lines of a stream. Draining it on a thread is what prevents a full-pipe deadlock."""

    def __init__(self, stream: IO[bytes], lines: int = 40) -> None:
        import threading

        self._lines: deque[str] = deque(maxlen=lines)
        self._thread = threading.Thread(target=self._drain, args=(stream,), daemon=True)
        self._thread.start()

    def _drain(self, stream: IO[bytes]) -> None:
        for raw in stream:
            self._lines.append(raw[:500].decode("utf-8", "replace").rstrip())

    def text(self) -> str:
        self._thread.join(timeout=2)
        return redact("\n".join(self._lines))
