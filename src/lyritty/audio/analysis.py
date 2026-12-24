"""Offline analysis of the decoded audio: waveform peaks and band levels.

Levels sit on a fixed grid over the media, so the same instant always gives the same picture in the terminal, in the
preview and in the file, for the whole track or a clip. Digital silence is exactly zero. Nothing here is random.
"""

from __future__ import annotations

import contextlib
import hashlib
import zipfile
import zlib
from dataclasses import dataclass
from io import BytesIO
from itertools import pairwise
from pathlib import Path

import numpy as np
import numpy.typing as npt

from lyritty.audio.decode import RATE, Audio
from lyritty.storage.files import cache_dir, write_atomic

VERSION = 1
HOP = RATE // 60
WINDOW = 2048
FLOOR_DB, CEIL_DB = -62.0, -14.0
RELEASE = 0.80
LOW_HZ, HIGH_HZ = 45.0, 15_000.0
MAX_CACHE_BYTES = 200 * 1024 * 1024

Levels = npt.NDArray[np.uint8]


@dataclass(frozen=True, slots=True)
class Analysis:
    levels: Levels  # (grid steps, bands), 0..255
    peaks: npt.NDArray[np.int16]  # (columns, 2) min/max of the mono mix, PEAK_HOP samples each

    def bands_at(self, t_ms: int, bands: int) -> npt.NDArray[np.float64]:
        """Levels 0..1 at `t_ms`, regrouped to `bands`. Outside the media: zeros."""
        i = t_ms * 60 // 1000
        if t_ms < 0 or not 0 <= i < len(self.levels):
            return np.zeros(bands)
        row = self.levels[i].astype(np.float64) / 255
        edges = np.linspace(0, len(row), bands + 1)
        return np.array([row[int(a) : max(int(a) + 1, int(np.ceil(b)))].max() for a, b in pairwise(edges)])


BANDS = 64
PEAK_HOP = RATE // 100


def analyze(audio: Audio) -> Analysis:
    mono = (audio.pcm.astype(np.float32).mean(axis=1) / 32768).astype(np.float32)
    return Analysis(_levels(mono), _peaks(mono))


def _peaks(mono: npt.NDArray[np.float32]) -> npt.NDArray[np.int16]:
    n = -(-len(mono) // PEAK_HOP)
    padded = np.zeros(n * PEAK_HOP, dtype=np.float32)
    padded[: len(mono)] = mono
    blocks = padded.reshape(n, PEAK_HOP)
    return (np.stack([blocks.min(axis=1), blocks.max(axis=1)], axis=1) * 32767).astype(np.int16)


def _levels(mono: npt.NDArray[np.float32]) -> Levels:
    steps = -(-len(mono) // HOP)
    half = WINDOW // 2
    padded = np.concatenate([np.zeros(half, np.float32), mono, np.zeros(WINDOW + HOP, np.float32)])
    window = np.hanning(WINDOW).astype(np.float32)
    scale = 2.0 / float(window.sum())
    freqs = np.fft.rfftfreq(WINDOW, 1 / RATE)
    edges = np.geomspace(LOW_HZ, HIGH_HZ, BANDS + 1)
    # Low bands are narrower than one FFT bin; each still reads at least its nearest bin.
    first = np.searchsorted(freqs, edges[:-1]).clip(1, len(freqs) - 2)
    last = np.maximum(np.searchsorted(freqs, edges[1:]), first + 1)
    raw = np.empty((steps, BANDS), dtype=np.float32)
    for lo in range(0, steps, 512):
        idx = np.arange(lo, min(steps, lo + 512))
        frames = padded[(idx[:, None] * HOP) + np.arange(WINDOW)[None, :]]
        spectrum = np.abs(np.fft.rfft(frames * window, axis=1)).astype(np.float32) * scale
        for b in range(BANDS):
            raw[idx, b] = spectrum[:, first[b] : last[b]].max(axis=1)
    db = 20 * np.log10(np.maximum(raw, 1e-7)) + np.linspace(-4, 8, BANDS)  # gentle tilt: highs carry less energy
    level = np.clip((db - FLOOR_DB) / (CEIL_DB - FLOOR_DB), 0, 1).astype(np.float32)
    level[raw <= 1e-6] = 0
    held = np.zeros(BANDS, dtype=np.float32)
    for i in range(steps):  # instant attack, smooth release
        held = np.maximum(level[i], held * RELEASE)
        held[held < 0.004] = 0
        level[i] = held
    out: Levels = (level * 255).round().astype(np.uint8)
    return out


def analyze_cached(audio: Audio, content_sha256: str) -> Analysis:
    """Cache keyed by content and algorithm, so a changed file or a new version never reuses old peaks."""
    key = hashlib.sha256(f"{content_sha256}:{VERSION}:{RATE}:{BANDS}".encode()).hexdigest()[:32]
    folder = cache_dir() / "analysis"
    path = folder / f"{key}.npz"
    steps, columns = -(-audio.frames // HOP), -(-audio.frames // PEAK_HOP)
    if content_sha256:
        with (
            contextlib.suppress(OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile, zlib.error),
            np.load(path, allow_pickle=False) as z,
        ):
            levels, peaks = z["levels"], z["peaks"]
            if levels.shape == (steps, BANDS) and levels.dtype == np.uint8 and peaks.shape == (columns, 2):
                path.touch()
                return Analysis(levels, peaks)
    result = analyze(audio)
    if content_sha256:
        buffer = BytesIO()
        np.savez_compressed(buffer, levels=result.levels, peaks=result.peaks)
        with contextlib.suppress(Exception):  # a cache that cannot be written only costs time
            write_atomic(path, buffer.getvalue())
            _evict(folder)
    return result


def _evict(folder: Path) -> None:
    files = sorted(folder.glob("*.npz"), key=lambda p: p.stat().st_mtime, reverse=True)
    used = 0
    for p in files:
        used += p.stat().st_size
        if used > MAX_CACHE_BYTES:
            p.unlink(missing_ok=True)


def clear_cache() -> tuple[int, int]:
    """Delete cached analyses only. Returns (files, bytes) removed."""
    n = size = 0
    folder = cache_dir() / "analysis"
    for p in folder.glob("*.npz") if folder.is_dir() else ():
        size += p.stat().st_size
        p.unlink(missing_ok=True)
        n += 1
    return n, size
