"""Audio outputs. An output pulls blocks from the player and tells it *when* each block will be heard."""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

import numpy as np

from lyritty.audio.decode import CHANNELS, RATE, Pcm
from lyritty.errors import DependencyError

#: fill(frames, heard_at) -> block. `heard_at` is on the time.perf_counter() clock.
Fill = Callable[[int, float], Pcm]


class Output(Protocol):
    name: str
    audible: bool

    @property
    def alive(self) -> bool: ...

    def start(self, fill: Fill) -> None: ...

    def close(self) -> None: ...


def _load_portaudio() -> None:
    with contextlib.suppress(Exception):  # reported by start(), when it matters
        import sounddevice  # noqa: F401


class SoundDeviceOutput:
    """PortAudio. Its callback carries the DAC time of each block, which is what makes the clock trustworthy
    (see tools/spikes/audio_clock_probe.py)."""

    audible = True

    def __init__(self) -> None:
        self.name = "audio device"
        self._stream: Any = None
        # Loading PortAudio lists every device, which can take a second. Do it before the user presses play.
        threading.Thread(target=_load_portaudio, name="load-portaudio", daemon=True).start()

    def start(self, fill: Fill) -> None:
        try:
            import sounddevice as sd
        except (ImportError, OSError) as exc:
            raise DependencyError("audio-backend", "The audio library could not be loaded.") from exc

        def callback(out: Any, frames: int, info: Any, status: Any) -> None:
            now = time.perf_counter()
            delay = info.outputBufferDacTime - info.currentTime
            if not 0 <= delay < 2:  # some host APIs report no usable DAC time
                delay = float(self._stream.latency) if self._stream is not None else 0.0
            out[:] = fill(frames, now + delay)

        if self._open(sd, callback):
            return
        # The device list dates from when PortAudio was loaded; look again in case a headset was plugged in since.
        with contextlib.suppress(Exception):
            sd._terminate()
            sd._initialize()
        if self._open(sd, callback):
            return
        raise DependencyError(
            "audio-device",
            "No audio output could be opened.",
            "Connect or enable a playback device, or continue without sound.",
        )

    def _open(self, sd: Any, callback: Any) -> bool:
        for device, extra in self._candidates(sd):
            try:
                self._stream = sd.OutputStream(
                    samplerate=RATE,
                    channels=CHANNELS,
                    dtype="int16",
                    device=device,
                    latency="low",
                    callback=callback,
                    extra_settings=extra,
                )
                self._stream.start()
                self.name = str(sd.query_devices(self._stream.device)["name"])
                return True
            except sd.PortAudioError:
                self.close()
        return False

    @staticmethod
    def _candidates(sd: Any) -> list[tuple[int | None, Any]]:
        out: list[tuple[int | None, Any]] = []
        with contextlib.suppress(Exception):
            for api in sd.query_hostapis():
                if "WASAPI" in api["name"] and api["default_output_device"] >= 0:
                    out.append((api["default_output_device"], sd.WasapiSettings(auto_convert=True)))
        out.append((None, None))
        return out

    @property
    def alive(self) -> bool:
        return self._stream is not None and bool(self._stream.active)

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            with contextlib.suppress(Exception):
                stream.close()


class SilentOutput:
    """Keeps time without sound, for silent projects or machines with no device. The UI must say it is silent."""

    audible = False
    name = "silent clock"

    def __init__(self, block: int = RATE // 100) -> None:
        self._block = block
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, fill: Fill) -> None:
        stop = self._stop = threading.Event()

        def run() -> None:
            origin, sent = time.perf_counter(), 0
            while not stop.is_set():
                due = origin + sent / RATE
                wait = due - time.perf_counter()
                if wait > 0:
                    stop.wait(wait)
                elif wait < -1:  # the machine slept; do not race to catch up
                    origin -= wait
                fill(self._block, due + self._block / RATE)
                sent += self._block

        self._thread = threading.Thread(target=run, name="lyritty-silent-clock", daemon=True)
        self._thread.start()

    @property
    def alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=1)


def silence(duration_ms: int) -> Pcm:
    """A silent buffer that costs no memory whatever its length."""
    return np.broadcast_to(np.zeros((1, CHANNELS), dtype=np.int16), (max(1, duration_ms * RATE // 1000), CHANNELS))
