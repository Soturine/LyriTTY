"""FR-013, FR-014, FR-017, FR-019, NFR-005. The exported file is decoded again and checked against hand-set times."""

import json
import re
import subprocess
import threading
import time
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("PySide6.QtGui")

from lyritty.audio.decode import RATE, decode
from lyritty.domain.cues import Cue, Lyrics
from lyritty.domain.project import Clip, Project
from lyritty.domain.theme import Effects, Motion, Theme, Visualizer, builtin
from lyritty.errors import Cancelled, OutputError
from lyritty.render import batch, ffmpeg, pipeline
from lyritty.render.pipeline import Job, render
from lyritty.render.spec import PROFILES, RenderSpec, customize
from lyritty.workspace import Workspace
from tests.helpers.errors import refused
from tests.helpers.media import tones, write_wav

pytestmark = [pytest.mark.ffmpeg, pytest.mark.qt]

SMALL = RenderSpec(180, 320, Fraction(30), quality="draft")
PLAIN = replace(
    builtin("high-contrast"), motion=Motion(reveal="cut", cursor="none"), effects=Effects(), visualizer=Visualizer()
)


def project(*rows, **kw):
    cues = tuple(Cue(f"c{i}", text, a, b, i) for i, (text, a, b) in enumerate(rows))
    return Project(lyrics=Lyrics(cues), **kw)


def frames(path, w=180, h=320):
    raw = subprocess.run(
        [ffmpeg.find("ffmpeg"), "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"],
        capture_output=True,
        check=True,
    ).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w)


def lit(path, **kw):
    """Which frames show text, judged only from decoded brightness."""
    return [bool((f > 160).sum() > 20) for f in frames(path, **kw)]


def job(tmp_path, proj, start, end, name="out.mp4", spec=SMALL, theme=PLAIN, **kw):
    return Job(proj, theme, spec, tmp_path / name, start, end, **kw)


def test_text_appears_on_the_exact_frame_and_sound_stays_with_it(tmp_path):
    """Cue and tone both at 2.000 s. Excerpt 1.000-3.500 s, so both must land at 1.000 s = frame 30."""
    audio = decode(write_wav(tmp_path / "a.wav", tones(4.0, [(2.0, 0.5, 1000)])))
    result = render(job(tmp_path, project(("HELLO", 2000, 2500)), 1000, 3500, audio=audio))
    assert result.frames == 75
    assert result.has_audio
    seen = lit(result.out)
    assert len(seen) == 75
    assert [i for i, on in enumerate(seen) if on] == list(range(30, 45))
    sound = decode(result.out.rename(tmp_path / "copy.mp4")).pcm[:, 0]
    loud = np.flatnonzero(np.abs(sound) > 4000)
    assert loud[0] / RATE == pytest.approx(1.0, abs=0.005)
    assert loud[-1] / RATE == pytest.approx(1.5, abs=0.005)
    assert len(sound) / RATE == pytest.approx(2.5, abs=0.05)


@pytest.mark.parametrize(("fps", "first"), [("24", 12), ("60", 30), ("29.97", 15)])
def test_cue_frame_is_the_first_one_at_or_after_its_time(tmp_path, fps, first):
    """500 ms: ceil(0.5*24)=12, ceil(0.5*60)=30, ceil(0.5*29.97)=15 (frame 14 is 467 ms, 15 is 500.5 ms)."""
    spec = customize(SMALL, fps=fps)
    out = render(job(tmp_path, project(("X", 500, 900)), 0, 1000, spec=spec)).out
    assert lit(out).index(True) == first


def test_a_clip_starting_inside_a_line_shows_it_from_the_first_frame(tmp_path):
    out = render(job(tmp_path, project(("LONG", 0, 5000)), 2000, 2500)).out
    assert all(lit(out))


@pytest.mark.parametrize(("fmt", "name", "codec"), [("webm", "o.webm", "vp9"), ("gif", "o.gif", "gif")])
def test_other_containers(tmp_path, fmt, name, codec):
    audio = decode(write_wav(tmp_path / "a.wav", tones(1.0, [(0, 1, 500)])))
    out = render(job(tmp_path, project(("X", 0, 900)), 0, 500, name, replace(SMALL, format=fmt), audio=audio)).out
    streams = {s["codec_type"]: s for s in ffmpeg.probe(out)["streams"]}
    assert streams["video"]["codec_name"] == codec
    assert ("audio" in streams) == (fmt == "webm")


def test_png_sequence_and_transparency(tmp_path):
    from PySide6.QtGui import QImage

    out = render(job(tmp_path, project(("X", 0, 900)), 0, 200, "seq", replace(SMALL, format="png"))).out
    names = sorted(p.name for p in out.iterdir())
    assert names == [f"{i:06d}.png" for i in range(6)]
    img = QImage(str(out / names[0]))
    assert img.hasAlphaChannel()
    assert img.pixelColor(1, 1).alpha() == 0
    alphas = {img.pixelColor(x, y).alpha() for x in range(0, 180, 2) for y in range(120, 200, 2)}
    assert 255 in alphas


def test_replacing_an_image_sequence_gives_the_old_one_back_when_the_new_one_cannot_be_placed(tmp_path, monkeypatch):
    def again(end):
        one = replace(SMALL, format="png")
        return render(job(tmp_path, project(("X", 0, 900)), 0, end, "seq", one, overwrite=True)).out

    out = again(200)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    real = Path.rename

    def rename(self, target):
        if self.name == "seq" and Path(target) == out:
            raise PermissionError(13, "a picture is open in another program")
        return real(self, target)

    monkeypatch.setattr(Path, "rename", rename)
    with refused("write-failed"):
        again(400)
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    monkeypatch.undo()
    assert len(list(again(400).iterdir())) == 2 * len(before)
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".lyritty")] == []


@pytest.mark.parametrize(("name", "format"), [("seq", "png"), ("o.mp4", "mp4")])
def test_a_finished_export_waits_for_an_antivirus_that_still_reads_it(tmp_path, monkeypatch, name, format):
    """Windows refuses to move files while another program looks at them, usually for a few milliseconds."""
    refusals = []

    def busy(real):
        def move(self, target):
            if Path(target).name in (name, "old") and refusals.count(Path(target).name) < 2:
                refusals.append(Path(target).name)
                raise PermissionError(13, "Access is denied")
            return real(self, target)

        return move

    spec = replace(SMALL, format=format)
    first = render(job(tmp_path, project(("X", 0, 900)), 0, 200, name, spec)).sha256
    monkeypatch.setattr(Path, "rename", busy(Path.rename))
    monkeypatch.setattr(Path, "replace", busy(Path.replace))
    result = render(job(tmp_path, project(("Y", 0, 900)), 0, 200, name, spec, overwrite=True))
    assert result.sha256 != first
    assert sorted(refusals) == (["old", "old"] if format == "png" else []) + [name, name]
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".lyritty")] == []


def test_alpha_webm_keeps_transparency(tmp_path):
    spec = replace(SMALL, format="webm-alpha")
    out = render(job(tmp_path, project(("X", 0, 900)), 0, 300, "o.webm", spec)).out
    raw = subprocess.run(
        [
            ffmpeg.find("ffmpeg"),
            "-v",
            "error",
            "-c:v",
            "libvpx-vp9",
            "-i",
            str(out),
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    ).stdout
    alpha = np.frombuffer(raw, np.uint8).reshape(320, 180, 4)[..., 3]
    assert alpha[0, 0] == 0
    assert alpha.max() > 200


def test_cancel_removes_everything_and_keeps_the_previous_file(tmp_path):
    target = tmp_path / "out.mp4"
    target.write_bytes(b"previous")
    stop = threading.Event()

    def progress(done, total, elapsed):
        if done == 10:
            stop.set()

    with pytest.raises(Cancelled):
        render(job(tmp_path, project(("X", 0, 9000)), 0, 20_000, overwrite=True), progress, stop)
    assert target.read_bytes() == b"previous"
    assert [p.name for p in tmp_path.iterdir()] == ["out.mp4"]


def test_cancel_also_interrupts_the_last_step_of_a_gif(tmp_path):
    source = ["-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=6", "-c:v", "ffv1", "v.mkv"]
    subprocess.run([ffmpeg.find("ffmpeg"), "-v", "error", *source], cwd=tmp_path, check=True)
    stop = threading.Event()
    threading.Timer(0.3, stop.set).start()
    begun = time.perf_counter()
    with pytest.raises(Cancelled):
        pipeline._gif(tmp_path, stop)
    assert time.perf_counter() - begun < 1.5
    (tmp_path / "v.mkv").unlink()  # the encoder has really gone: Windows refuses this while it is open


def test_existing_output_needs_explicit_permission(tmp_path):
    (tmp_path / "out.mp4").write_bytes(b"mine")
    with refused("output-exists"):
        render(job(tmp_path, project(("X", 0, 900)), 0, 300))
    assert (tmp_path / "out.mp4").read_bytes() == b"mine"
    folder = tmp_path / "photos"
    folder.mkdir()
    (folder / "family.png").write_bytes(b"x")
    with pytest.raises(OutputError, match="not a LyriTTY"):
        render(job(tmp_path, project(("X", 0, 900)), 0, 200, "photos", replace(SMALL, format="png"), overwrite=True))
    assert (folder / "family.png").exists()


def test_a_dying_encoder_is_reported_without_paths_and_leaves_no_file(tmp_path, monkeypatch):
    real = pipeline._encoder_args
    monkeypatch.setattr(pipeline, "_encoder_args", lambda s: (["-c:v", "no_such_encoder"], *real(s)[1:]))
    with pytest.raises(OutputError) as err:
        render(job(tmp_path, project(("X", 0, 900)), 0, 3000))
    assert err.value.code == "encoder-failed"
    assert str(tmp_path) not in err.value.hint
    assert list(tmp_path.iterdir()) == []


def test_wrong_frame_count_is_never_published(tmp_path, monkeypatch):
    real = pipeline._feed

    def lossy(job, painter, pipe, frames, *rest):
        real(job, painter, pipe, frames - 3, *rest)

    monkeypatch.setattr(pipeline, "_feed", lossy)
    with refused("verify-failed"):
        render(job(tmp_path, project(("X", 0, 900)), 0, 1000))
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("name", ["-y.mp4", "a%03d.mp4", "som ação 漢字.mp4", "a'b;c&d.mp4", "x[0-v].mp4"])
def test_hostile_file_names_are_just_names(tmp_path, name):
    render(job(tmp_path, project(("X", 0, 900)), 0, 200, name, manifest=False))
    assert [p.name for p in tmp_path.iterdir()] == [name]


def test_a_video_with_reduced_motion_holds_still_while_a_line_is_shown(tmp_path):
    path = write_wav(tmp_path / "s.wav", tones(2, [(0.2, 0.5, 200), (1.0, 0.4, 3000)]))
    work = Workspace(project(("one", 0, 2000)))
    work.attach_audio(path)
    change = {}
    for still in (False, True):
        made = render(job(tmp_path, work.project, 0, 1500, f"{still}.mp4", theme=builtin("classic-terminal"),
                          audio=work.audio, analysis=work.analysis(), reduced_motion=still))  # fmt: skip
        change[still] = int(np.abs(np.diff(frames(made.out).astype(int), axis=0)).max())
    assert change[False] > 60, change
    assert change[True] < 25, change


def test_fades_touch_picture_and_sound(tmp_path):
    audio = decode(write_wav(tmp_path / "a.wav", tones(2.0, [(0, 2, 1000)])))
    theme = replace(PLAIN, palette=replace(PLAIN.palette, background="#FFFFFF", background_end="#FFFFFF"))
    out = render(job(tmp_path, project(("X", 0, 1900)), 0, 1000, theme=theme, audio=audio, fade_in_ms=500)).out
    light = [f.mean() for f in frames(out)]
    assert light[0] < 5
    assert light[8] == pytest.approx(light[20] * 8 / 15, abs=25)
    sound = np.abs(decode(out).pcm[:, 0].astype(int))
    assert sound[: RATE // 50].max() < 1500
    assert sound[RATE * 7 // 10 : RATE * 8 // 10].max() > 14_000


def test_manifest_describes_the_file_without_any_path(tmp_path):
    p = project(("X", 0, 900), title="T")
    result = render(job(tmp_path, p, 0, 300))
    text = result.manifest.read_text("utf-8")
    data = json.loads(text)
    assert data["output"]["sha256"] == result.sha256
    assert (data["video"]["frames"], data["excerpt_ms"]) == (9, [0, 300])
    assert not re.search(r"[A-Za-z]:\\|/Users/|/home/|" + re.escape(tmp_path.name), text)
    again = render(job(tmp_path, p, 0, 300, "b.mp4"))
    assert json.loads(again.manifest.read_text("utf-8"))["project_sha256"] == data["project_sha256"]


@pytest.mark.parametrize(
    ("code", "change"),
    [
        ("bad-size", {"size": "101x100"}),
        ("bad-size", {"size": "8x8"}),
        ("bad-size", {"size": "9999x100"}),
        ("bad-size", {"size": "a"}),
        ("bad-fps", {"fps": "31"}),
        ("bad-format", {"fmt": "avi"}),
        ("bad-quality", {"quality": "best"}),
    ],
)
def test_impossible_settings_are_refused(code, change):
    with refused(code):
        customize(SMALL, **change)


def test_bad_ranges_and_extensions(tmp_path):
    p = project(("X", 0, 900))
    for kw in ({"start": -5, "end": 500}, {"start": 0, "end": 50}):
        with refused("bad-range"):
            render(job(tmp_path, p, kw["start"], kw["end"]))
    with refused("bad-extension"):
        render(job(tmp_path, p, 0, 500, "x.avi"))
    with refused("bad-name"):
        render(job(tmp_path, p, 0, 500, "x[0:v].mp4"))
    with refused("gif-too-long"):
        render(job(tmp_path, p, 0, 31_000, "x.gif", replace(SMALL, format="gif")))


def test_batch_isolates_failures_names_safely_and_can_resume(tmp_path, monkeypatch):
    clips = (Clip("clip-1", "Refrão / A", 0, 300), Clip("clip-2", "refrão  A", 300, 600), Clip("clip-3", "CON", 0, 200))
    ws = Workspace(project(("X", 0, 900), clips=clips, themes=(replace(PLAIN, id="plain"),), theme_id="plain"))
    monkeypatch.setitem(batch.__dict__, "profile", lambda _: replace(PROFILES[0], spec=SMALL))
    out = tmp_path / "out"
    out.mkdir()
    items = batch.plan(ws, out)
    names = [i.job.out.name for i in items]
    assert len({n.lower() for n in names}) == 3
    assert names[2] == "CON-.mp4"
    (out / names[1]).write_bytes(b"busy")
    batch.run(items, jobs=2)
    assert [i.status for i in items] == ["done", "failed", "done"]
    assert "already exists" in items[1].error
    (out / names[1]).unlink()
    stamp = (out / names[0]).stat().st_mtime_ns
    batch.run(items)
    assert [i.status for i in items] == ["done"] * 3
    assert (out / names[0]).stat().st_mtime_ns == stamp
    many = batch.plan(ws, out, themes=["plain", "neon-typewriter"], clips=["clip-3"])
    assert [i.job.out.name for i in many] == ["CON-plain.mp4", "CON-neon-typewriter.mp4"]


def test_preview_is_the_same_picture_scaled(tmp_path):
    """A small preview and the export agree on layout: downscaled export ~ native preview."""
    from PySide6.QtCore import Qt

    from lyritty.motion.evaluator import evaluate
    from lyritty.render.painter import FramePainter
    from lyritty.render.qt import ensure_app

    ensure_app()
    p = project(("Night turns into color", 0, 4000), ("We follow the signal home", 4000, 8000))
    for theme_id in ("classic-terminal", "minimal-karaoke"):
        theme: Theme = replace(builtin(theme_id), effects=Effects())
        state = evaluate(p.timeline(), theme.motion, 5000)
        big = (
            FramePainter(theme, 1080, 1920)
            .image(state)
            .scaled(270, 480, mode=Qt.TransformationMode.SmoothTransformation)
        )
        small = FramePainter(theme, 270, 480).image(state)
        a = np.frombuffer(big.constBits(), np.uint8).reshape(480, 270, 4)[..., :3].astype(int)
        b = np.frombuffer(small.constBits(), np.uint8).reshape(480, 270, 4)[..., :3].astype(int)
        rows = [np.flatnonzero((x.max(2) > 110).any(1)) for x in (a, b)]
        cols = [np.flatnonzero((x.max(2) > 110).any(0)) for x in (a, b)]
        for i in (0, -1):
            assert abs(rows[0][i] - rows[1][i]) <= 3
            assert abs(cols[0][i] - cols[1][i]) <= 5


@pytest.mark.parametrize(
    "text", ["漢字かな交じり文 " * 6, "שלום עולם " * 5, "👩‍👩‍👧‍👦" * 20, "a" * 400, "e\u0301" * 30]
)
def test_any_script_or_length_stays_inside_the_frame(text):
    from lyritty.motion.evaluator import evaluate
    from lyritty.render.painter import FramePainter
    from lyritty.render.qt import ensure_app

    ensure_app()
    p = project((text.strip(), 0, 9000))
    theme = replace(PLAIN, motion=Motion(reveal="typewriter", ms_per_char=1, cursor="block"))
    painter = FramePainter(theme, 270, 480)
    for t in (3, 8000):
        img = painter.image(evaluate(p.timeline(), theme.motion, t))
        a = np.frombuffer(img.constBits(), np.uint8).reshape(480, 270, 4)[..., :3].max(2)
        assert a.max() > 100
        assert a[:, :8].max() < 60
        assert a[:, -8:].max() < 60
        assert a[:8].max() < 60
        assert a[-8:].max() < 60
