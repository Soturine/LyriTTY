"""A device the test drives by hand: nothing plays and no time passes unless the test says so."""

from __future__ import annotations

import numpy as np

RATE = 48_000


class ManualDevice:
    name = "manual"
    audible = True

    def __init__(self, block: int = 480, latency_s: float = 0.02) -> None:
        self.now = 100.0
        self.block = block
        self.latency = latency_s
        self.fill = None
        self.heard: list[np.ndarray] = []
        self.at: list[float] = []  # when each block is heard
        self.stalled = False
        self.closed = False
        self.alive = True
        self.starts = 0
        self._next = 0.0

    def clock(self) -> float:
        return self.now

    def start(self, fill) -> None:
        self.fill = fill
        self._next = self.now
        self.starts += 1

    def close(self) -> None:
        self.closed = True

    def run(self, ms: float) -> None:
        """Advance time, requesting blocks exactly when a real device would."""
        end = self.now + ms / 1000
        while self.fill and self._next <= end + 1e-9:
            self.now = max(self.now, self._next)
            if not self.stalled:
                self.at.append(self.now + self.latency)
                self.heard.append(self.fill(self.block, self.now + self.latency).copy())
            self._next += self.block / RATE
        self.now = end
