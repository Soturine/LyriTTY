"""Non-musical test audio, generated on the fly so no media is ever committed."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

RATE = 48_000


def tones(seconds: float, bursts: list[tuple[float, float, float]] = (), rate: int = RATE) -> np.ndarray:
    """Mono float signal with (start_s, length_s, hz) bursts at half scale; silence elsewhere."""
    out = np.zeros(int(seconds * rate))
    for start, length, hz in bursts:
        a, n = int(start * rate), int(length * rate)
        out[a : a + n] += 0.5 * np.sin(2 * np.pi * hz * np.arange(n) / rate)
    return out


def write_wav(path: Path, mono: np.ndarray, rate: int = RATE) -> Path:
    data = (np.repeat(mono[:, None], 2, axis=1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())
    return path
