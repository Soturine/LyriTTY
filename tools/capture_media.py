"""Make the pictures and the short films of the README from the real program.

    python tools/capture_media.py [docs/media]

Uses only the example lyrics that come with LyriTTY (written for this repository) and a generated noise that is not
music. The Studio is the real window, drawn without showing it on the screen. The vertical film is a real export.
FFmpeg turns the frames into GIFs. The recording of the VS Code terminal is described in docs/media/README.md.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from time import monotonic

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
work = Path(tempfile.mkdtemp(prefix="lyritty-media-"))
os.environ |= {"LYRITTY_CONFIG_DIR": str(work / "config"), "LYRITTY_CACHE_DIR": str(work / "cache")}

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from tests.helpers.media import write_wav

import lyritty.workspace as workspace
from lyritty import i18n, settings
from lyritty.audio.output import SilentOutput
from lyritty.domain.theme import BUILTIN
from lyritty.studio import anim, style
from lyritty.studio.sample import Sample
from lyritty.studio.window import DEMO, Window

RATE = 48000


def signal(path: Path, seconds: int = 30) -> None:
    """Noise whose colour changes eight times a second: something for the bars to follow, and nobody's music."""
    rng = np.random.default_rng(4)
    size, bands = RATE // 8, 12
    at = np.fft.rfftfreq(size, 1 / RATE)
    band = np.clip(np.log2(np.maximum(at, 40) / 40) / 8.5 * bands, 0, bands - 1).astype(int)
    parts, gains = [], np.zeros(bands)
    for i in range(seconds * 8):
        beat = 1.0 if i % 4 == 0 else 0.35
        gains = np.maximum(gains * 0.55, beat * rng.uniform(0.05, 1, bands) ** 2)
        shape = gains[band] / np.sqrt(np.maximum(at, 40))
        part = np.fft.irfft(np.fft.rfft(rng.normal(0, 1, size)) * shape, size)
        parts.append(part)
    sound = np.concatenate(parts)
    write_wav(path, sound / np.abs(sound).max() * 0.6)


def gif(frames: Path, out: Path, fps: int) -> None:
    look = (
        "split[a][b];[a]palettegen=max_colors=256:stats_mode=full[p];"
        "[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    )
    source = ["-framerate", str(fps), "-i", str(frames / "%04d.png")] if frames.is_dir() else ["-i", str(frames)]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *source, "-vf", look, str(out)], check=True)


def themes(out: Path) -> None:
    """Every theme that comes with LyriTTY, drawn by the same painter as the videos."""
    w, h, gap, label, columns = 272, 400, 16, 36, 5
    found = BUILTIN
    rows = -(-len(found) // columns)
    sheet = QImage(columns * (w + gap) + gap, rows * (h + label) + gap, QImage.Format.Format_RGB32)
    sheet.fill(QColor("#0e1214"))
    p = QPainter(sheet)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont("Segoe UI")
    font.setPixelSize(15)
    p.setFont(font)
    lines = ("Night turns into color", "We follow the signal home", "Chasing every little light")
    for i, theme in enumerate(found):
        x, y = gap + i % columns * (w + gap), gap + i // columns * (h + label)
        Sample(theme, lines).paint(p, QRectF(x, y, w, h), 1.0, 5200, still=False)
        p.setPen(QColor("#a9b4b8"))
        p.drawText(QRectF(x, y + h, w, label - 8), Qt.AlignmentFlag.AlignVCenter, theme.name)
    p.end()
    sheet.save(str(out / "themes.png"))


def window(app: QApplication, size: tuple[int, int]) -> Window:
    signal(work / "signal.wav")
    (work / "signal.elrc").write_text(DEMO.read_text("utf-8"), "utf-8")
    w = Window(settings.Settings(), workspace.open_path(work / "signal.wav"))
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.show()
    w.resize(*size)
    w.doc.apply(replace(w.doc.project, title="Signal", theme_id="neon-typewriter"), "x")
    w.doc.history.mark_saved()
    w.doc.select([w.doc.project.lyrics.cues[1].id])
    w.doc.set_range(4000, 14000)
    return w


def studio(out: Path) -> None:
    app = QApplication.instance() or QApplication([])
    style.apply(app, "off")
    anim._system_allows = lambda: True
    for language, name in (("en", "studio.png"), ("pt-BR", "studio.pt-BR.png")):
        i18n.use(language)
        w = window(app, (1366, 768))
        w.tabs.setCurrentIndex(1)
        w.doc.player.seek(6200)
        QTest.qWait(900)
        w.grab().save(str(out / name))
        w.confirm_leave = lambda: True
        w.doc.player.close()
        w.hide()

    i18n.use("en")
    frames = work / "studio"
    frames.mkdir()
    w = window(app, (1180, 700))
    w.tabs.setCurrentIndex(1)
    w.doc.player.seek(3800)
    QTest.qWait(600)
    w.doc.play_pause()
    fps, seconds = 10, 9
    picks = {28: "late-edition", 50: "amber-crt", 72: "paper-tape"}
    start = monotonic()
    for i in range(fps * seconds):
        if i in picks:
            w.look.gallery.chosen.emit(picks[i])
        w.grab().save(str(frames / f"{i:04d}.png"))
        QTest.qWait(max(1, round((start + (i + 1) / fps - monotonic()) * 1000)))
    print(f"studio.gif: {fps * seconds} frames in {monotonic() - start:.1f} s of real time")
    gif(frames, out / "studio.gif", fps)
    w.confirm_leave = lambda: True
    w.doc.player.close()
    w.hide()


def film(out: Path) -> None:
    clip = work / "clip.mp4"
    signal(work / "signal.wav")
    source = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    command = ["render", str(work / "signal.wav"), "--lyrics", str(DEMO), "--theme", "classic-terminal",
               "--start", "0:01",
               "--end", "0:10", "--size", "360x640", "--fps", "15", "-o", str(clip), "--overwrite"]  # fmt: skip
    subprocess.run([sys.executable, "-m", "lyritty", *command], check=True, env=source)
    gif(clip, out / "vertical.gif", 15)


if __name__ == "__main__":
    workspace.SoundDeviceOutput = SilentOutput
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "media")
    target.mkdir(parents=True, exist_ok=True)
    studio(target)
    themes(target)
    film(target)
    for f in sorted(target.iterdir()):
        print(f"{f.stat().st_size / 1024:8.0f} KB  {f.name}")
