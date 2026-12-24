"""Decode a local audio file to one canonical form: 48 kHz stereo int16.

Playback, waveform, visualizer and exported sound all use this same buffer, so a cue timed by ear lands on the same
sample in the video. MP3, WAV, FLAC and Ogg Vorbis need nothing installed; other formats go through FFmpeg.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt

from lyritty.errors import DependencyError, InputError
from lyritty.render import ffmpeg

RATE = 48_000
CHANNELS = 2
MAX_MINUTES = 90
MAX_FILE_BYTES = 2 * 1024**3
NATIVE = (".mp3", ".wav", ".flac", ".ogg")
VIA_FFMPEG = (".m4a", ".aac", ".mp4", ".opus", ".oga", ".wma", ".aiff", ".aif", ".mka", ".webm")
SUFFIXES = NATIVE + VIA_FFMPEG

Pcm = npt.NDArray[np.int16]


@dataclass(frozen=True, slots=True)
class Audio:
    pcm: Pcm  # shape (frames, 2)
    source: str

    @property
    def frames(self) -> int:
        return len(self.pcm)

    @property
    def duration_ms(self) -> int:
        return self.frames * 1000 // RATE

    def slice_ms(self, start_ms: int, end_ms: int) -> Pcm:
        """Exact samples of [start, end); silence where the interval leaves the media."""
        a, b = start_ms * RATE // 1000, end_ms * RATE // 1000
        out = np.zeros((max(0, b - a), CHANNELS), dtype=np.int16)
        lo, hi = max(0, a), min(self.frames, b)
        if hi > lo:
            out[lo - a : hi - a] = self.pcm[lo:hi]
        return out


def decode(path: Path) -> Audio:
    suffix = path.suffix.lower()
    if suffix not in SUFFIXES:
        raise InputError(
            "audio-format", f"Unsupported audio type '{path.suffix}'.", "Use one of: " + ", ".join(SUFFIXES)
        )
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise InputError("audio-missing", f"Cannot open audio: {exc.strerror or exc}") from exc
    if size == 0:
        raise InputError("audio-empty", "The audio file is empty.")
    if size > MAX_FILE_BYTES:
        raise InputError("audio-too-large", "Audio files are limited to 2 GB.")
    if suffix in NATIVE:
        pcm = _decode_native(path)
        if pcm is None:  # e.g. a WAV or MP3 variant the small decoders do not know
            pcm = _decode_ffmpeg(path, fallback=True)
    else:
        pcm = _decode_ffmpeg(path)
    if len(pcm) == 0:
        raise InputError("audio-empty", "No sound could be decoded from this file.")
    return Audio(pcm, suffix.lstrip("."))


def _too_long() -> InputError:
    return InputError("audio-too-long", f"Audio is limited to {MAX_MINUTES} minutes.")


def _decode_native(path: Path) -> Pcm | None:
    import miniaudio

    try:
        data = path.read_bytes()  # miniaudio's own file API cannot open non-ASCII paths on Windows
        reader = {
            ".mp3": miniaudio.mp3_get_info,
            ".wav": miniaudio.wav_get_info,
            ".flac": miniaudio.flac_get_info,
            ".ogg": miniaudio.vorbis_get_info,
        }[path.suffix.lower()]
        if reader(data).duration > MAX_MINUTES * 60:
            raise _too_long()
        decoded = miniaudio.decode(data, miniaudio.SampleFormat.SIGNED16, CHANNELS, RATE)
    except OSError as exc:
        raise InputError("audio-missing", f"Cannot read audio: {exc.strerror or exc}") from exc
    except miniaudio.MiniaudioError:
        return None
    return np.frombuffer(decoded.samples, dtype=np.int16).reshape(-1, CHANNELS)


def _decode_ffmpeg(path: Path, *, fallback: bool = False) -> Pcm:
    corrupt = InputError(
        "audio-corrupt",
        "This file could not be decoded as audio.",
        "It may be damaged or protected. Try exporting it again as WAV or MP3.",
    )
    try:
        exe = ffmpeg.find("ffmpeg")
    except DependencyError as exc:
        if fallback:
            raise corrupt from exc
        raise
    argv = [
        exe,
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        ffmpeg.file_arg(path),
        "-map",
        "0:a:0",
        "-vn",
        "-sn",
        "-dn",
        "-t",
        str(MAX_MINUTES * 60 + 1),
        "-f",
        "s16le",
        "-ac",
        str(CHANNELS),
        "-ar",
        str(RATE),
        "pipe:1",
    ]
    try:
        done = subprocess.run(argv, capture_output=True, timeout=600, check=False, creationflags=ffmpeg.NO_WINDOW)
    except subprocess.TimeoutExpired as exc:
        raise corrupt from exc
    if done.returncode != 0 or not done.stdout:
        raise corrupt
    pcm = np.frombuffer(done.stdout[: len(done.stdout) // 4 * 4], dtype=np.int16).reshape(-1, CHANNELS)
    if len(pcm) > MAX_MINUTES * 60 * RATE:
        raise _too_long()
    return pcm
