"""Offline export: painted frames -> FFmpeg -> verified file.

The target file appears only after FFmpeg finished and ffprobe confirmed size, frame count and sound. Cancelling,
failing or running out of disk leaves any previous file untouched and removes the temporary folder.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from lyritty import __version__
from lyritty.audio.analysis import Analysis
from lyritty.audio.decode import CHANNELS, RATE, Audio
from lyritty.domain.codec import to_json
from lyritty.domain.project import Project
from lyritty.domain.theme import Theme, calm
from lyritty.errors import Cancelled, InputError, LyrittyError, OutputError
from lyritty.motion.evaluator import FrameState, evaluate
from lyritty.render import ffmpeg
from lyritty.render.spec import MAX_GIF_MS, SUFFIX, RenderSpec
from lyritty.storage.files import move

STALL_S = 120
GIF_PASS_S = 600
Progress = Callable[[int, int, float], None]
"""progress(done_frames, total_frames, elapsed_seconds)"""

_X264 = {"draft": ("ultrafast", 28), "standard": ("medium", 19), "high": ("slow", 15)}
_VP9 = {"draft": 40, "standard": 31, "high": 24}


@dataclass(frozen=True, slots=True)
class Job:
    project: Project
    theme: Theme
    spec: RenderSpec
    out: Path
    start_ms: int
    end_ms: int
    audio: Audio | None = None
    analysis: Analysis | None = None
    background: Path | None = None
    fade_in_ms: int = 0
    fade_out_ms: int = 0
    reduced_motion: bool = False
    overwrite: bool = False
    manifest: bool = True


@dataclass(frozen=True, slots=True)
class Result:
    out: Path
    frames: int
    seconds: float
    elapsed_s: float
    has_audio: bool
    encoder: str
    sha256: str
    manifest: Path | None = field(default=None)


def render(job: Job, progress: Progress | None = None, cancel: threading.Event | None = None) -> Result:
    from lyritty.render.qt import ensure_app

    cancel = cancel or threading.Event()
    _check(job)
    ensure_app()
    started = time.perf_counter()
    out = job.out
    _refuse_existing(job)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".lyritty-render-", dir=out.parent))
    except OSError as exc:
        raise OutputError("write-failed", f"Cannot write to the output folder: {exc.strerror or exc}") from exc
    try:
        spec = job.spec
        frames = spec.frame_count(job.start_ms, job.end_ms)
        with_audio = job.audio is not None and spec.format in ("mp4", "webm", "webm-alpha")
        if with_audio and job.audio is not None:
            _write_audio(job, job.audio, tmp / "audio.wav")
        made, encoder, family = _encode(job, tmp, frames, with_audio, progress, cancel, started)
        facts = _verify(job, made, frames, with_audio)
        if cancel.is_set():
            raise Cancelled
        _refuse_existing(job)
        digest = _publish(made, out, job.overwrite)
        manifest = _write_manifest(job, frames, encoder, family, facts, digest) if job.manifest else None
        return Result(
            out, frames, float(frames / spec.fps), time.perf_counter() - started, with_audio, encoder, digest, manifest
        )
    except OSError as exc:
        raise OutputError(
            "write-failed", f"Export failed: {exc.strerror or exc}", "Check free disk space and folder permissions."
        ) from exc
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _refuse_existing(job: Job) -> None:
    if job.out.exists() and not job.overwrite:
        raise OutputError(
            "output-exists", f"{job.out.name} already exists.", "Choose another name or explicitly allow overwriting."
        )


def _check(job: Job) -> None:
    length = job.end_ms - job.start_ms
    if job.start_ms < 0 or length < 100:
        raise InputError("bad-range", "The excerpt must be at least 0.1 s long and start inside the audio.")
    if job.fade_in_ms + job.fade_out_ms > length:
        raise InputError("bad-fade", "The fades are longer than the excerpt.")
    if job.spec.format == "gif" and length > MAX_GIF_MS:
        raise InputError("gif-too-long", f"GIF export is limited to {MAX_GIF_MS // 1000} s.", "Use MP4 instead.")
    if set(job.out.name) & set('<>:"|?*'):  # ":" would silently write to a hidden NTFS stream
        raise InputError("bad-name", "The file name has characters that Windows does not allow.")
    wanted = SUFFIX[job.spec.format]
    if wanted and job.out.suffix.lower() != wanted:
        raise InputError("bad-extension", f"This format needs a {wanted} file name.")
    if not wanted and job.out.suffix:
        raise InputError("bad-extension", "A PNG sequence is written to a folder; give a name without extension.")


def _write_audio(job: Job, audio: Audio, path: Path) -> None:
    """The exact samples of the excerpt, from the same buffer the player uses."""
    pcm = audio.slice_ms(job.start_ms, job.end_ms)
    gain = np.ones(len(pcm), dtype=np.float32)
    for ms, tail in ((job.fade_in_ms, False), (job.fade_out_ms, True)):
        n = min(len(pcm), ms * RATE // 1000)
        if n:
            curve = np.linspace(0, 1, n, dtype=np.float32)
            if tail:
                gain[-n:] *= curve[::-1]
            else:
                gain[:n] *= curve
    data = pcm if not (job.fade_in_ms or job.fade_out_ms) else (pcm * gain[:, None]).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def _input_args(spec: RenderSpec) -> list[str]:
    pix = "bgra" if spec.format in ("webm-alpha", "png") else "bgr0"
    return [
        "-f",
        "rawvideo",
        "-pix_fmt",
        pix,
        "-s",
        f"{spec.width}x{spec.height}",
        "-r",
        f"{spec.fps.numerator}/{spec.fps.denominator}",
        "-i",
        "pipe:0",
    ]


def _encoder_args(spec: RenderSpec) -> tuple[list[str], str, str]:
    """(output options, encoder name, file name inside the temporary folder)."""
    to709 = "scale=in_range=pc:out_range=tv:out_color_matrix=bt709"
    tags = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    if spec.format == "mp4":
        encoder = ffmpeg.pick("libx264", "h264_mf", "libopenh264", "h264_nvenc")
        preset, crf = _X264[spec.quality]
        if encoder == "libx264":
            rate = ["-preset", preset, "-crf", str(crf), "-profile:v", "high"]
        else:
            bits = (
                spec.width
                * spec.height
                * float(spec.fps)
                * {"draft": 0.05, "standard": 0.12, "high": 0.2}[spec.quality]
            )
            rate = ["-b:v", str(int(bits))]
        return (
            ["-vf", f"{to709},format=yuv420p", "-c:v", encoder, *rate, *tags, "-movflags", "+faststart"],
            encoder,
            "v.mp4",
        )
    if spec.format in ("webm", "webm-alpha"):
        encoder = ffmpeg.pick("libvpx-vp9")
        alpha = spec.format == "webm-alpha"
        pix = "yuva420p" if alpha else "yuv420p"
        speed = ["-deadline", "realtime" if spec.quality == "draft" else "good", "-cpu-used", "4", "-row-mt", "1"]
        return (
            [
                "-vf",
                f"{to709},format={pix}",
                "-c:v",
                encoder,
                "-crf",
                str(_VP9[spec.quality]),
                "-b:v",
                "0",
                *speed,
                *(["-auto-alt-ref", "0"] if alpha else []),
                *tags,
            ],
            encoder,
            "v.webm",
        )
    if spec.format == "gif":  # lossless intermediate; the palette passes read it back from disk, not memory
        return ["-c:v", ffmpeg.pick("ffv1"), "-pix_fmt", "bgr0"], "gif", "v.mkv"
    return ["-c:v", ffmpeg.pick("png"), "-pix_fmt", "rgba", "-start_number", "0"], "png", "seq/%06d.png"


def _encode(
    job: Job,
    tmp: Path,
    frames: int,
    with_audio: bool,
    progress: Progress | None,
    cancel: threading.Event,
    started: float,
) -> tuple[Path, str, str]:
    from lyritty.render.painter import FramePainter

    spec = job.spec
    options, encoder, name = _encoder_args(spec)
    if spec.format == "png":
        (tmp / "seq").mkdir()
    argv = [
        ffmpeg.find("ffmpeg"),
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-protocol_whitelist",
        "file,pipe",
        *_input_args(spec),
    ]
    if with_audio:
        argv += ["-i", "audio.wav", "-map", "0:v:0", "-map", "1:a:0"]
        argv += ["-c:a", ffmpeg.pick("aac") if spec.format == "mp4" else ffmpeg.pick("libopus"), "-b:a", "192k"]
    argv += [*options, "-map_metadata", "-1", name]
    painter = FramePainter(
        job.theme,
        spec.width,
        spec.height,
        reduced_motion=job.reduced_motion,
        transparent=spec.format in ("webm-alpha", "png"),
        background=job.background,
        background_dim=job.project.render.background_dim,
        title=_title(job.project),
        credit=job.project.render.credit,
    )
    # Relative names plus cwd: no user path ever reaches FFmpeg's option or pattern parsing.
    proc = subprocess.Popen(
        argv,
        cwd=tmp,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        creationflags=ffmpeg.NO_WINDOW,
    )
    if proc.stdin is None or proc.stderr is None:
        raise OutputError("encoder-failed", "FFmpeg could not be started.")
    tail = ffmpeg.Tail(proc.stderr)
    beat = [time.monotonic()]
    finished = threading.Event()

    def watch() -> None:  # a blocked pipe write can only be interrupted by ending the process
        while not finished.wait(0.1):
            if cancel.is_set() or time.monotonic() - beat[0] > STALL_S:
                proc.kill()
                return

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    broken = False
    try:
        try:
            _feed(job, painter, proc.stdin, frames, progress, beat, started)
            proc.stdin.close()
        except OSError:
            broken = True
        try:
            code = proc.wait(timeout=STALL_S)
        except subprocess.TimeoutExpired:
            proc.kill()
            code = proc.wait()
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    finally:
        finished.set()
        with contextlib.suppress(OSError):
            proc.stdin.close()
        watcher.join(timeout=2)
    if cancel.is_set():
        raise Cancelled
    if code != 0 or broken:
        raise OutputError(
            "encoder-failed",
            "FFmpeg stopped before the video was complete.",
            (tail.text() or "No details were reported.")[-600:],
        )
    if spec.format == "gif":
        _gif(tmp, cancel)
        return tmp / "v.gif", encoder, painter.font_family
    return tmp / ("seq" if spec.format == "png" else name), encoder, painter.font_family


def _feed(
    job: Job, painter: Any, pipe: Any, frames: int, progress: Progress | None, beat: list[float], started: float
) -> None:
    from PySide6.QtGui import QImage

    spec, project = job.spec, job.project
    motion = calm(job.theme).motion if job.reduced_motion else job.theme.motion
    timeline = project.timeline()
    bands = job.theme.visualizer.bands
    show_levels = job.analysis is not None and painter.theme.visualizer.kind != "none"
    length = job.end_ms - job.start_ms
    last_key: object = None
    last: QImage | None = None
    for n in range(frames):
        t = spec.time_of(n, job.start_ms)
        state = evaluate(timeline, motion, t, reduced_motion=job.reduced_motion)
        levels = job.analysis.bands_at(t, bands) if show_levels and job.analysis is not None else None
        fade = _fade(t - job.start_ms, length, job.fade_in_ms, job.fade_out_ms)
        key = (_look(state), None if levels is None else levels.tobytes(), fade)
        if key != last_key or last is None:
            last = painter.image(state, levels, fade)
            if spec.format in ("webm-alpha", "png"):
                last = last.convertToFormat(QImage.Format.Format_ARGB32)
            last_key = key
        pipe.write(last.constBits())
        beat[0] = time.monotonic()
        if progress is not None:
            progress(n + 1, frames, time.perf_counter() - started)


def _look(s: FrameState) -> tuple[object, ...]:
    """Everything the painter reads. Equal looks reuse the previous picture."""
    return (*s.semantic(), s.opacity, s.slide, s.pulse, s.glitch, s.seed if s.glitch else 0, s.word_timing)


def _fade(t: int, length: int, fade_in: int, fade_out: int) -> float:
    value = 1.0
    if fade_in:
        value = min(value, t / fade_in)
    if fade_out:
        value = min(value, (length - t) / fade_out)
    return max(0.0, min(1.0, value))


def _gif(tmp: Path, cancel: threading.Event) -> None:
    base = [ffmpeg.find("ffmpeg"), "-hide_banner", "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file,pipe"]
    for args in (
        ["-i", "v.mkv", "-vf", "palettegen=stats_mode=diff", "palette.png"],
        ["-i", "v.mkv", "-i", "palette.png", "-lavfi", "paletteuse=dither=bayer:bayer_scale=4", "v.gif"],
    ):
        proc = subprocess.Popen(
            [*base, *args],
            cwd=tmp,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=ffmpeg.NO_WINDOW,
        )
        if proc.stderr is None:
            raise OutputError("encoder-failed", "FFmpeg could not be started.")
        tail = ffmpeg.Tail(proc.stderr)
        until = time.monotonic() + GIF_PASS_S
        while proc.poll() is None:
            if cancel.wait(0.1) or time.monotonic() > until:
                proc.kill()
                proc.wait()
        if cancel.is_set():
            raise Cancelled
        if proc.returncode != 0:
            raise OutputError("encoder-failed", "The GIF could not be created.", tail.text()[-600:])


def _verify(job: Job, made: Path, frames: int, with_audio: bool) -> dict[str, Any]:
    if job.spec.format == "png":
        count = sum(1 for _ in made.glob("*.png"))
        if count != frames:
            raise OutputError("verify-failed", f"Expected {frames} images, found {count}.")
        return {"images": count}
    facts = ffmpeg.probe(made)
    video: dict[str, Any] = next((s for s in facts["streams"] if s["codec_type"] == "video"), {})
    sound = next((s for s in facts["streams"] if s["codec_type"] == "audio"), None)
    counted = int(video.get("nb_read_frames") or 0)
    if (video.get("width"), video.get("height")) != (job.spec.width, job.spec.height) or counted != frames:
        raise OutputError("verify-failed", f"The exported video is not as requested ({counted} of {frames} frames).")
    if with_audio != (sound is not None):
        raise OutputError("verify-failed", "The exported file has the wrong sound track.")
    container = float(facts["format"].get("duration") or 0)
    if abs(container - float(frames / job.spec.fps)) > 0.15:
        raise OutputError("verify-failed", "The exported video has the wrong length.")
    return {
        "duration_s": round(container, 3),
        "bytes": int(facts["format"].get("size") or 0),
        "video": {k: video.get(k) for k in ("codec_name", "pix_fmt", "avg_frame_rate", "nb_read_frames")},
        "audio": None if sound is None else {k: sound.get(k) for k in ("codec_name", "sample_rate", "channels")},
    }


def _publish(made: Path, out: Path, overwrite: bool) -> str:
    if made.is_dir():
        digest = hashlib.sha256()
        for p in sorted(made.iterdir()):
            digest.update(p.read_bytes())
        if out.exists():
            if not overwrite or not _only_frames(out):
                raise OutputError("output-exists", f"{out.name} exists and is not a LyriTTY image sequence.")
            old = made.with_name("old")  # inside the temporary folder: gone at the end, and back again on failure
            move(out, old)
            try:
                move(made, out)
            except OSError:
                move(old, out)
                raise
        else:
            move(made, out)
        return digest.hexdigest()
    with made.open("rb") as f:
        value = hashlib.file_digest(f, "sha256").hexdigest()
    move(made, out, over=True)
    return value


def _only_frames(folder: Path) -> bool:
    return folder.is_dir() and all(p.suffix == ".png" and p.stem.isdecimal() for p in folder.iterdir())


def _title(project: Project) -> str:
    return " - ".join(filter(None, (project.artist, project.title)))


def _write_manifest(
    job: Job, frames: int, encoder: str, family: str, facts: dict[str, Any], digest: str
) -> Path | None:
    """How this file was made, without any path from the user's machine."""
    body = to_json(job.project)
    if body.get("media"):
        body["media"]["path"] = ""
    body["render"]["background"] = ""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False).encode()
    media = job.project.media
    spec = job.spec
    data = {
        "kind": "lyritty/render-manifest",
        "format": 1,
        "lyritty": __version__,
        "project_sha256": hashlib.sha256(canonical).hexdigest(),
        "media_sha256": media.sha256 if media and job.audio is not None else None,
        "excerpt_ms": [job.start_ms, job.end_ms],
        "fades_ms": [job.fade_in_ms, job.fade_out_ms],
        "theme": job.theme.id,
        "reduced_motion": job.reduced_motion,
        "font_family": family,
        "video": {
            "width": spec.width,
            "height": spec.height,
            "fps": f"{spec.fps.numerator}/{spec.fps.denominator}",
            "format": spec.format,
            "quality": spec.quality,
            "frames": frames,
            "encoder": encoder,
        },
        "ffmpeg": ffmpeg.version(),
        "probe": facts,
        "output": {"name": job.out.name, "sha256": digest},
    }
    path = job.out.with_name(job.out.name + ".render.json")
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
    except OSError:
        return None
    return path


def still(job: Job, t_ms: int) -> Path:
    """One frame as PNG or JPEG, for a cover image."""
    from lyritty.render.painter import FramePainter
    from lyritty.render.qt import ensure_app

    ensure_app()
    if job.out.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        raise InputError("bad-extension", "Save the image as .png or .jpg.")
    _refuse_existing(job)
    painter = FramePainter(
        job.theme,
        job.spec.width,
        job.spec.height,
        reduced_motion=job.reduced_motion,
        background=job.background,
        background_dim=job.project.render.background_dim,
        title=_title(job.project),
        credit=job.project.render.credit,
    )
    state = evaluate(job.project.timeline(), painter.theme.motion, t_ms, reduced_motion=job.reduced_motion)
    levels = job.analysis.bands_at(t_ms, job.theme.visualizer.bands) if job.analysis else None
    return _save_image(painter.image(state, levels), job.out)


def contact_sheet(job: Job, columns: int = 4, rows: int = 2) -> Path:
    """A grid of evenly spaced frames for comparing clips and themes at a glance."""
    from PySide6.QtGui import QImage, QPainter

    from lyritty.render.painter import FramePainter
    from lyritty.render.qt import ensure_app

    ensure_app()
    _refuse_existing(job)
    n = columns * rows
    w, h = job.spec.width // columns, job.spec.height // columns
    painter = FramePainter(
        job.theme,
        w,
        h,
        reduced_motion=job.reduced_motion,
        background=job.background,
        background_dim=job.project.render.background_dim,
        title=_title(job.project),
        credit=job.project.render.credit,
    )
    sheet = QImage(w * columns, h * rows, QImage.Format.Format_RGB32)
    timeline = job.project.timeline()
    p = QPainter(sheet)
    for i in range(n):
        t = job.start_ms + (job.end_ms - job.start_ms) * (2 * i + 1) // (2 * n)
        levels = job.analysis.bands_at(t, job.theme.visualizer.bands) if job.analysis else None
        state = evaluate(timeline, painter.theme.motion, t, reduced_motion=job.reduced_motion)
        p.drawImage(i % columns * w, i // columns * h, painter.image(state, levels))
    p.end()
    return _save_image(sheet, job.out)


def _save_image(image: Any, out: Path) -> Path:
    tmp = out.with_name(f".{out.stem}.tmp{out.suffix}")
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        if not image.save(str(tmp)):
            raise OutputError("write-failed", "The image could not be written.")
        move(tmp, out, over=True)
    except OSError as exc:
        raise OutputError("write-failed", f"The image could not be written: {exc.strerror or exc}") from exc
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
    return out


__all__ = ["Job", "LyrittyError", "Progress", "Result", "contact_sheet", "render", "still"]
