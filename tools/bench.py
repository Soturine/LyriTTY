"""Speed and clock measurements on this computer. Takes under a minute; results are only valid for the machine named.

    python tools/bench.py [--device] [-o FILE.json]

--device opens the default sound output and plays silence through the real player. The clock figures show how evenly
the reported position advances. They are not the delay between the speaker and the picture, which needs a microphone.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import tempfile
import time
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path

import numpy as np


def spread(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    pick = lambda q: round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 3)  # noqa: E731
    return {"n": len(ordered), "p50": pick(0.5), "p95": pick(0.95), "max": round(ordered[-1], 3)}


def timed(n: int, work: Callable[[int], object]) -> list[float]:
    out = []
    for i in range(n):
        t = time.perf_counter()
        work(i)
        out.append((time.perf_counter() - t) * 1000)
    return out


def lyrics_file(folder: Path, lines: int, seconds: int) -> Path:
    path = folder / "bench.lrc"
    step = seconds / lines
    rows = [
        f"[{int(i * step) // 60:02d}:{i * step % 60:05.2f}]Line number {i} with ação and words" for i in range(lines)
    ]
    path.write_text("\n".join(rows), "utf-8")
    return path


def software(folder: Path) -> dict[str, object]:
    from lyritty.audio.analysis import analyze
    from lyritty.audio.decode import Audio
    from lyritty.domain.theme import builtin
    from lyritty.motion.evaluator import evaluate
    from lyritty.render.painter import FramePainter
    from lyritty.render.pipeline import Job, render
    from lyritty.render.qt import ensure_app
    from lyritty.render.spec import RenderSpec
    from lyritty.tui.stage import Stage
    from lyritty.workspace import open_path

    ensure_app()
    result: dict[str, object] = {}
    source = lyrics_file(folder, 5000, 5000)
    started = time.perf_counter()
    big = open_path(source)
    line = big.project.timeline()
    result["open_5000_lines_ms"] = round((time.perf_counter() - started) * 1000, 1)
    rng = np.random.default_rng(7)
    theme = builtin("neon-typewriter")
    assert theme is not None
    spots = [int(x) for x in rng.integers(0, 5_000_000, 2000)]
    cost = timed(2000, lambda i: evaluate(line, theme.motion, spots[i]))
    result["state_at_random_time_5000_lines_ms"] = spread(cost)

    pcm = (rng.normal(0, 3000, (48_000 * 240, 2))).astype(np.int16)
    started = time.perf_counter()
    analysis = analyze(Audio(pcm, folder / "none.wav"))
    result["analyse_4_min_audio_ms"] = round((time.perf_counter() - started) * 1000)
    result["audio_memory_4_min_mb"] = round(pcm.nbytes / 1024 / 1024)

    ws = open_path(lyrics_file(folder, 60, 120))
    short = ws.project.timeline()
    for name in ("minimal-karaoke", "neon-typewriter", "amber-crt"):
        look = builtin(name)
        assert look is not None
        painter = FramePainter(look, 1080, 1920)
        painter.image(evaluate(short, look.motion, 0))
        cost = timed(60, lambda i, p=painter, k=look: p.image(  # type: ignore[misc]
            evaluate(short, k.motion, 2000 + i * 33),
            analysis.bands_at(2000 + i * 33, k.visualizer.bands)))  # fmt: skip
        result[f"paint_1080x1920_{name}_ms"] = spread(cost)
    stage = Stage(theme)
    result["terminal_frame_120x40_ms"] = spread(
        timed(300, lambda i: stage.lines(evaluate(short, theme.motion, i * 33), 120, 40))
    )
    for name in ("minimal-karaoke", "neon-typewriter"):
        look = builtin(name)
        assert look is not None
        job = Job(ws.project, look, RenderSpec(fps=Fraction(30)), folder / f"{name}.mp4", 0, 8000)
        done = render(job)
        result[f"export_8s_1080x1920_30fps_{name}"] = {
            "seconds": round(done.elapsed_s, 2), "frames_per_second": round(done.frames / done.elapsed_s, 1),
            "encoder": done.encoder,
        }  # fmt: skip
    result["process_peak_memory_mb"] = peak_memory_mb()
    return result


def peak_memory_mb() -> int | str:
    """The most this process ever held, with everything above: 5000 lines, 4 minutes of audio, exports."""
    if os.name != "nt":
        return "NOT_MEASURED"
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = (("cb", wintypes.DWORD), ("faults", wintypes.DWORD), *((f"n{i}", ctypes.c_size_t) for i in range(8)))

    counters = Counters(cb=ctypes.sizeof(Counters))
    ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    process = wintypes.HANDLE(ctypes.windll.kernel32.GetCurrentProcess())
    if not ctypes.windll.psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
        return "NOT_MEASURED"
    return round(counters.n0 / 1024 / 1024)


def device() -> dict[str, object]:
    from lyritty.audio.output import SoundDeviceOutput
    from lyritty.audio.player import Player

    pcm = np.zeros((48_000 * 60, 2), np.int16)
    player = Player(pcm, SoundDeviceOutput())
    result: dict[str, object] = {}
    time.sleep(2)  # the app is open for a moment before anyone presses play
    try:
        started = time.perf_counter()
        player.play()
        while player.position_ms() < 5 and time.perf_counter() - started < 3:
            time.sleep(0.001)
        result["start_to_first_sound_ms"] = round((time.perf_counter() - started) * 1000)
        time.sleep(0.5)
        points = []
        for _ in range(2000):
            points.append((time.perf_counter() * 1000, player.position_ms()))
            time.sleep(0.004)
        x, y = np.array(points).T
        rate, base = np.polyfit(x - x[0], y, 1)
        error = y - ((x - x[0]) * rate + base)
        result["clock_vs_straight_line_ms"] = {
            **spread([abs(float(e)) for e in error]), "std": round(float(error.std()), 3),
            "speed": round(float(rate), 6), "went_back": int((np.diff(y) < 0).sum()),
        }  # fmt: skip
        settle = []
        for target in (30_000, 5_000, 45_000, 12_000, 20_000, 50_000):
            t = time.perf_counter()
            player.seek(target)
            while not target <= player.position_ms() < target + 1500 and time.perf_counter() - t < 2:
                time.sleep(0.001)
            settle.append((time.perf_counter() - t) * 1000)
            time.sleep(0.25)
        result["seek_until_position_reports_target_ms"] = spread(settle)
        player.pause()
        held = player.position_ms()
        time.sleep(0.4)
        result["moved_while_paused_ms"] = player.position_ms() - held
        result["output"] = player.output.name
    finally:
        player.close()
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--device", action="store_true")
    parser.add_argument("-o", "--out", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["LYRITTY_CACHE_DIR"] = tmp
        root = Path(__file__).resolve().parents[1]
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
        report = {
            "commit": head.stdout.strip(),
            "system": platform.platform(), "processor": platform.processor(), "threads": os.cpu_count(),
            "python": platform.python_version(), "software": software(Path(tmp)),
            "device": device() if args.device else "NOT_MEASURED",
        }  # fmt: skip
    text = json.dumps(report, indent=1, ensure_ascii=False)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", "utf-8")


if __name__ == "__main__":
    main()
