"""Transport over a decoded buffer. The position is derived from what the device was told to play and when.

Every block handed to the output leaves a segment (heard_at, first frame, length, speed). Asking for the position
finds the segment being heard now; between blocks it interpolates, and if the device stalls it stops at the end of
the last block instead of running ahead. A seek forgets every segment under the same lock that adds them, so blocks
queued before it can never be mistaken for the new position.

Pausing stops handing out sound at once, but what the device already holds (its latency) is still heard. So the
position keeps moving through those blocks and rests where the sound really stops; playing again continues from
there. Nothing is skipped, nothing is heard twice, and the position never jumps.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import numpy as np

from lyritty.audio.decode import CHANNELS, RATE, Pcm
from lyritty.audio.output import Output

State = Literal["stopped", "playing", "paused", "ended"]
SPEEDS = (0.5, 0.75, 1.0, 1.25, 1.5)
#: A device that asks for nothing for this long is gone (unplugged, or taken by another program).
LOST_S = 1.5
#: How long a block is remembered after it was heard. Must exceed the largest delay a user can set.
REMEMBER_S = 5.0


@dataclass(frozen=True, slots=True)
class _Segment:
    heard_at: float
    first: float
    frames: int
    speed: float

    @property
    def ends(self) -> float:
        return self.heard_at + self.frames / RATE


class Player:
    def __init__(self, pcm: Pcm, output: Output, clock: Callable[[], float] = time.perf_counter) -> None:
        self._pcm = pcm
        self._output = output
        self._clock = clock
        self._lock = threading.Lock()
        self._segments: deque[_Segment] = deque()
        self._cursor = 0.0  # next source frame to hand out
        self._state: State = "stopped"
        self._opened = False
        self._last_fill = 0.0
        self._loop: tuple[int, int] | None = None
        self._speed = 1.0
        self._volume = 1.0
        self._muted = False
        self._gain = 0.0
        self._ends_at: float | None = None
        self._once = False
        #: User calibration for delay the system does not report (Bluetooth, HDMI). Positive = sound arrives later.
        self.latency_ms = 0

    # -- transport -------------------------------------------------------------------------------------------

    @property
    def output(self) -> Output:
        return self._output

    @property
    def duration_ms(self) -> int:
        return len(self._pcm) * 1000 // RATE

    @property
    def state(self) -> State:
        with self._lock:
            if self._state == "playing" and self._ends_at is not None and self._clock() >= self._ends_at:
                self._state = "ended"
            return self._state

    def play(self) -> None:
        if self._opened and self._device_gone():
            self._output.close()
            self._opened = False
        with self._lock:
            if self._state == "playing" and self._ends_at is None:
                return
            draining = self._state == "paused" and not self._drained(self._heard_now())
            self._ends_at = None
            finished = self._loop is not None and self._once and self._cursor == self._loop[1]
            if finished or self._cursor >= len(self._pcm):
                if draining:  # paused and resumed while the very end was still sounding
                    self._ends_at = self._segments[-1].ends
                else:
                    self._jump(self._loop[0] if finished and self._loop else 0)
            elif not draining:
                self._segments.clear()
            self._state = "playing"
        if not self._opened:
            self._opened = True
            try:
                self._output.start(self._fill)
            except Exception:
                self._opened = False
                with self._lock:
                    self._state = "stopped"
                raise
            self._last_fill = self._clock()

    def pause(self) -> None:
        """Hand out no more sound. The position settles once the device has played what it already holds."""
        with self._lock:
            if self._state == "playing":
                self._state = "paused"
                self._ends_at = None

    def _device_gone(self) -> bool:
        return not self._output.alive or self._clock() - self._last_fill > LOST_S

    def paused_by_lost_device(self) -> bool:
        """Asked regularly by the interface. If the device vanished while playing, pause where the sound stopped;
        the next play() opens whatever device there is then."""
        if not self._opened or self.state != "playing" or not self._device_gone():
            return False
        at = self.position_ms()
        with self._lock:
            self._state = "paused"
            self._ends_at = None
            self._jump(at * RATE // 1000)
        self._output.close()
        self._opened = False
        return True

    def toggle(self) -> None:
        if self.state == "playing":
            self.pause()
        else:
            self.play()

    def stop(self) -> None:
        with self._lock:
            self._state = "stopped"
            self._ends_at = None
            self._jump(self._loop[0] if self._loop else 0)

    def seek(self, t_ms: int) -> None:
        with self._lock:
            self._jump(t_ms * RATE // 1000)
            if self._state == "ended" or (self._state == "playing" and self._ends_at is not None):
                self._state = "paused" if self._cursor >= len(self._pcm) else "playing"
            self._ends_at = None

    def seek_by(self, delta_ms: int) -> None:
        self.seek(self.position_ms() + delta_ms)

    def set_loop(self, start_ms: int | None, end_ms: int | None = None, *, once: bool = False) -> None:
        """Stay inside an excerpt: over and over, or `once`, ending exactly where it ends."""
        with self._lock:
            if start_ms is None or end_ms is None:
                self._loop = None
                return
            a = max(0, start_ms * RATE // 1000)
            b = min(len(self._pcm), end_ms * RATE // 1000)
            self._loop = (a, b) if b - a >= RATE // 20 else None
            self._once = once

    @property
    def loop_ms(self) -> tuple[int, int] | None:
        with self._lock:
            return None if self._loop is None else (self._loop[0] * 1000 // RATE, self._loop[1] * 1000 // RATE)

    @property
    def speed(self) -> float:
        return self._speed

    def set_speed(self, speed: float) -> None:
        """Varispeed: pitch follows, like tape. Meant for tapping fast lines, not for listening."""
        with self._lock:
            self._speed = min(2.0, max(0.25, speed))

    @property
    def volume(self) -> float:
        return self._volume

    def set_volume(self, volume: float) -> None:
        self._volume = min(1.0, max(0.0, volume))

    @property
    def muted(self) -> bool:
        return self._muted

    def set_muted(self, muted: bool) -> None:
        self._muted = muted

    def close(self) -> None:
        with self._lock:
            self._state = "stopped"
        self._output.close()

    # -- clock -----------------------------------------------------------------------------------------------

    def position_ms(self) -> int:
        """Media position being heard now."""
        now = self._heard_now()
        with self._lock:
            best = next((s for s in reversed(self._segments) if s.heard_at <= now), None)
            if best is None and self._segments:
                best = self._segments[0]
            if best is None or (self._state != "playing" and self._drained(now)):
                frame = self._cursor
            else:
                played = min(float(best.frames), max(0.0, (now - best.heard_at) * RATE))
                frame = best.first + played * best.speed
        return min(self.duration_ms, int(frame * 1000 / RATE))

    def _heard_now(self) -> float:
        return self._clock() - self.latency_ms / 1000

    def _drained(self, now: float) -> bool:
        return not self._segments or now >= self._segments[-1].ends

    def _jump(self, frame: float) -> None:
        self._cursor = float(min(len(self._pcm), max(0, frame)))
        self._segments.clear()

    # -- audio thread ----------------------------------------------------------------------------------------

    def _fill(self, frames: int, heard_at: float) -> Pcm:
        out = np.zeros((frames, CHANNELS), dtype=np.int16)
        self._last_fill = self._clock()
        with self._lock:
            target = 0.0 if self._muted else self._volume
            if self._state != "playing" or self._ends_at is not None:
                self._gain = 0.0
                return out
            while self._segments and self._segments[0].ends < self._last_fill - REMEMBER_S:
                self._segments.popleft()
            done = 0
            while done < frames:
                loop = self._loop
                limit = float(loop[1]) if loop and self._cursor < loop[1] else float(len(self._pcm))
                n = min(frames - done, max(0, int(np.ceil((limit - self._cursor) / self._speed))))
                if n > 0:
                    out[done : done + n] = self._read(self._cursor, n)
                    self._segments.append(_Segment(heard_at + done / RATE, self._cursor, n, self._speed))
                    self._cursor += n * self._speed
                    done += n
                if self._cursor >= limit:
                    if loop and limit == loop[1] and not self._once:
                        self._cursor = float(loop[0])
                        continue
                    self._cursor = limit
                    self._ends_at = heard_at + done / RATE
                    break
            gain, self._gain = self._gain, target
        if gain == target == 1.0:
            return out
        ramp = np.full(frames, target, dtype=np.float32)  # 5 ms ramps keep play, mute and volume free of clicks
        k = min(frames, RATE // 200)
        ramp[:k] = np.linspace(gain, target, k, dtype=np.float32)
        return (out * ramp[:, None]).astype(np.int16)

    def _read(self, start: float, n: int) -> Pcm:
        if self._speed == 1.0:
            a = int(start)
            chunk = self._pcm[a : a + n]
            if len(chunk) == n:
                return chunk
            return np.concatenate([chunk, np.zeros((n - len(chunk), CHANNELS), dtype=np.int16)])
        at = start + np.arange(n) * self._speed
        i = np.minimum(at.astype(np.int64), len(self._pcm) - 1)
        j = np.minimum(i + 1, len(self._pcm) - 1)
        part = (at - i)[:, None]
        mixed: Pcm = (self._pcm[i] * (1 - part) + self._pcm[j] * part).astype(np.int16)
        return mixed
