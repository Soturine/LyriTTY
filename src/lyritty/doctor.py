"""Environment report. Contains no user paths, so it can be pasted into a bug report."""

from __future__ import annotations

import importlib
import platform
import sys
from dataclasses import asdict, dataclass
from typing import Any, Literal

from lyritty import __version__
from lyritty.errors import DependencyError


@dataclass(frozen=True, slots=True)
class Check:
    id: str
    status: Literal["ok", "missing", "warning"]
    detail: str
    needed_for: str
    hint: str = ""


def _library(module: str) -> str | None:
    """Its version, or None when it does not load. Installed is not enough: a missing system library shows only here."""
    try:
        return str(getattr(importlib.import_module(module), "__version__", "")) or "unknown version"
    except (ImportError, OSError):
        return None


def run(*, open_device: bool = False) -> dict[str, Any]:
    checks: list[Check] = []
    for name in ("textual", "numpy", "miniaudio", "sounddevice"):
        found = _library(name)
        # Windows and macOS packages carry PortAudio; on Linux it comes from the system
        hint = "Linux: install PortAudio, for example: sudo apt install libportaudio2" if name == "sounddevice" else ""
        checks.append(Check(name, "ok" if found else "missing", found or "", "play", "" if found else hint))
    qt = _library("PySide6") if _library("PySide6.QtGui") else None
    checks.append(
        Check(
            "qt", "ok" if qt else "missing", qt or "", "render, studio", "" if qt else 'pip install "lyritty[studio]"'
        )
    )
    checks += _ffmpeg()
    checks.append(_audio(open_device))
    encoding = (sys.stdout.encoding or "").lower()
    checks.append(
        Check(
            "terminal",
            "ok" if encoding.startswith("utf") else "warning",
            f"encoding {encoding or 'unknown'}",
            "play",
            "" if encoding.startswith("utf") else "Set PYTHONUTF8=1 or use Windows Terminal.",
        )
    )
    return {
        "lyritty": __version__,
        "python": platform.python_version(),
        "system": f"{platform.system()} {platform.release()}",
        "machine": platform.machine(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "checks": [asdict(c) for c in checks],
    }


def _ffmpeg() -> list[Check]:
    from lyritty.render import ffmpeg

    out = []
    try:
        ffmpeg.find("ffmpeg")
        out.append(Check("ffmpeg", "ok", ffmpeg.version(), "render, m4a/aac import"))
        have = ffmpeg.encoders()
        for name, choices, use in (
            ("h264", ("libx264", "h264_mf", "libopenh264", "h264_nvenc"), "mp4"),
            ("aac", ("aac",), "mp4 sound"),
            ("vp9", ("libvpx-vp9",), "webm"),
            ("opus", ("libopus",), "webm sound"),
        ):
            hit = next((c for c in choices if c in have), None)
            out.append(Check(f"encoder-{name}", "ok" if hit else "missing", hit or "", use))
    except DependencyError as exc:
        out.append(Check("ffmpeg", "missing", "", "render, m4a/aac import", exc.hint))
    try:
        ffmpeg.find("ffprobe")
        out.append(Check("ffprobe", "ok", "", "render"))
    except DependencyError as exc:
        out.append(Check("ffprobe", "missing", "", "render", exc.hint))
    return out


def _audio(open_device: bool) -> Check:
    hint = "Playback will be silent. Connect or enable an output device."
    try:
        import sounddevice as sd

        index = sd.default.device[1]
        info = sd.query_devices(index if index >= 0 else None, "output")
        api = sd.query_hostapis(info["hostapi"])["name"]
    except Exception as exc:  # any driver failure means "no usable device", never a crash of the report
        return Check("audio-output", "warning", type(exc).__name__, "sound", hint)
    detail = f"{api}, {info['max_output_channels']} channels, {info['default_samplerate']:.0f} Hz"
    if open_device:
        from lyritty.audio.output import SoundDeviceOutput, silence

        output = SoundDeviceOutput()
        try:
            output.start(lambda frames, _: silence(1000)[:frames])
            detail += ", opened"
        except DependencyError as exc:
            return Check("audio-output", "warning", detail, "sound", exc.message)
        finally:
            output.close()
    return Check("audio-output", "ok", detail, "sound")


def usable(report: dict[str, Any]) -> bool:
    """Whether the terminal player can run at all."""
    core = {"textual", "numpy", "miniaudio", "sounddevice"}
    return all(c["status"] == "ok" for c in report["checks"] if c["id"] in core)
