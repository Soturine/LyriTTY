"""CP0 spike: how far is each playback backend's *reported* position from what the device mixer really gets?

Independent oracle: a WASAPI loopback capture (PyAudioWPatch) of the default output. We play near-silent tone
bursts (-60 dBFS) at known source times, find their onsets in the capture and ask each backend what position it
reported at that very moment. The capture point is the Windows mixer, so DAC/speaker/Bluetooth latency after it is
NOT included.

Usage: python audio_clock_probe.py <miniaudio|sounddevice|qt> [seconds]
Dev-only: needs PyAudioWPatch and numpy; not part of the application.
"""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np

RATE = 48000
FIRST, EVERY = 0.75, 0.5
FREQ, AMP = 3000.0, 0.001


def make_signal(seconds: float) -> np.ndarray:
    pcm = np.zeros(int(seconds * RATE), dtype=np.float32)
    burst = AMP * np.sin(2 * np.pi * FREQ * np.arange(int(0.04 * RATE)) / RATE)
    at = FIRST
    while at + 0.1 < seconds:
        i = int(at * RATE)
        pcm[i : i + len(burst)] += burst.astype(np.float32)
        at += EVERY
    return np.repeat(pcm[:, None], 2, axis=1)


class Loopback:
    def __init__(self) -> None:
        import pyaudiowpatch as pa

        self.pa = pa.PyAudio()
        dev = self.pa.get_default_wasapi_loopback()
        self.name = dev["name"]
        self.rate = int(dev["defaultSampleRate"])
        self.channels = dev["maxInputChannels"]
        self.chunks: list[tuple[float, np.ndarray]] = []
        self.adc_lag: list[float] = []
        self.stream = self.pa.open(
            format=pa.paFloat32,
            channels=self.channels,
            rate=self.rate,
            input=True,
            input_device_index=dev["index"],
            frames_per_buffer=480,
            stream_callback=self._cb,
        )
        self._cont = pa.paContinue

    def _cb(self, data, frames, info, status):
        now = time.perf_counter()
        self.adc_lag.append(info["current_time"] - info["input_buffer_adc_time"])
        self.chunks.append((now, np.frombuffer(data, np.float32).reshape(-1, self.channels)[:, 0]))
        return None, self._cont

    def close(self) -> None:
        self.stream.stop_stream()
        self.stream.close()
        self.pa.terminate()

    def onsets(self) -> list[float]:
        """Wall-clock times of burst onsets. Chunk arrival jitter is removed with a local lower envelope."""
        if not self.chunks:
            return []
        ends = np.cumsum([len(c) for _, c in self.chunks])
        arrivals = np.array([t for t, _ in self.chunks])
        origins = arrivals - ends / self.rate

        def origin(sample: float) -> float:
            # Loopback delivers nothing while the device is idle, so the stream origin is only valid locally.
            near = np.abs(ends - sample) < 0.4 * self.rate
            return float(np.min(origins[near]))

        signal = np.concatenate([c for _, c in self.chunks])
        win = int(0.005 * self.rate)
        n = np.arange(win)
        ref = np.exp(-2j * np.pi * FREQ * n / self.rate)
        hop = max(1, win // 5)
        frames = np.lib.stride_tricks.sliding_window_view(signal, win)[::hop]
        mag = np.abs(frames @ ref) / win * 2
        hot = mag > max(AMP * 0.15, mag.max() * 0.4)
        out, last = [], -1.0
        for i in np.flatnonzero(hot):
            at = i * hop + win * 0.6
            t = origin(at) + at / self.rate
            if t - last > 0.2:
                out.append(float(t))
            last = t
        return out


def play_miniaudio(pcm: np.ndarray, log: list, stop: threading.Event) -> None:
    import miniaudio

    buf_ms = 60
    data = (pcm * 32767).astype(np.int16)
    anchor = [None]

    def gen():
        pos = 0
        need = yield b""
        while pos < len(data):
            anchor[0] = (time.perf_counter(), pos)
            chunk = data[pos : pos + need]
            pos += need
            need = yield chunk.tobytes()

    dev = miniaudio.PlaybackDevice(
        output_format=miniaudio.SampleFormat.SIGNED16, nchannels=2, sample_rate=RATE, buffersize_msec=buf_ms
    )
    g = gen()
    next(g)
    dev.start(g)
    while not stop.is_set():
        a = anchor[0]
        if a:
            now = time.perf_counter()
            log.append((now, a[1] / RATE + (now - a[0]) - buf_ms / 1000))
        time.sleep(0.004)
    dev.close()


def play_sounddevice(pcm: np.ndarray, log: list, stop: threading.Event) -> None:
    import sounddevice as sd

    pos = [0]
    anchor = [None]

    def cb(out, frames, info, status):
        p = pos[0]
        chunk = pcm[p : p + frames]
        out[: len(chunk)] = chunk
        out[len(chunk) :] = 0
        anchor[0] = (info.outputBufferDacTime - info.currentTime + time.perf_counter(), p)
        pos[0] = p + frames

    api = next(i for i, a in enumerate(sd.query_hostapis()) if "WASAPI" in a["name"])
    device = sd.query_hostapis(api)["default_output_device"]
    with sd.OutputStream(
        samplerate=RATE,
        channels=2,
        dtype="float32",
        callback=cb,
        device=device,
        latency="low",
        extra_settings=sd.WasapiSettings(auto_convert=True),
    ) as s:
        print("latency", s.latency, file=sys.stderr)
        while not stop.is_set():
            a = anchor[0]
            if a:
                now = time.perf_counter()
                log.append((now, a[1] / RATE + (now - a[0])))
            time.sleep(0.004)


def play_qt(pcm: np.ndarray, log: list, stop: threading.Event) -> None:
    from PySide6.QtCore import QCoreApplication, QTimer, QUrl
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "probe.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((pcm * 32767).astype(np.int16).tobytes())
        app = QCoreApplication([])
        player, out = QMediaPlayer(), QAudioOutput()
        player.setAudioOutput(out)
        player.setSource(QUrl.fromLocalFile(str(path)))
        timer = QTimer()

        def tick():
            if stop.is_set():
                player.stop()
                player.setSource(QUrl())
                app.quit()
                return
            if player.position() > 0:
                log.append((time.perf_counter(), player.position() / 1000))

        timer.timeout.connect(tick)
        timer.start(4)
        player.play()
        app.exec()


def main() -> int:
    backend = sys.argv[1]
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0
    pcm = make_signal(seconds + 1)
    cap = Loopback()
    log: list[tuple[float, float]] = []
    stop = threading.Event()
    threading.Timer(seconds, stop.set).start()
    try:
        {"miniaudio": play_miniaudio, "sounddevice": play_sounddevice, "qt": play_qt}[backend](pcm, log, stop)
    finally:
        cap.close()
    t = np.array([x[0] for x in log])
    p = np.array([x[1] for x in log])
    errors = []
    for k, wall in enumerate(cap.onsets()):  # bursts are identified by order, so large offsets cannot alias
        if not (t[0] < wall < t[-1]):
            continue
        reported = float(np.interp(wall, t, p))
        errors.append((reported - (FIRST + k * EVERY)) * 1000)
    e = np.array(errors)
    res = {
        "backend": backend,
        "device": cap.name,
        "bursts": len(e),
        "capture_adc_lag_ms": float(np.median(cap.adc_lag)) * 1000 if cap.adc_lag else None,
    }
    if len(e):
        a = np.abs(e)
        res |= {
            "mean_ms": e.mean(),
            "p50_abs": np.percentile(a, 50),
            "p95_abs": np.percentile(a, 95),
            "max_abs": a.max(),
            "std_ms": e.std(),
        }
    print(json.dumps({k: round(v, 2) if isinstance(v, float) else v for k, v in res.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
