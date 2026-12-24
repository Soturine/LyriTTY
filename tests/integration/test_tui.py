"""FR-005..FR-009, NFR-006, NFR-007: the real Textual app driven by keys, with a device the test controls."""

import numpy as np
import pytest

from lyritty.audio.decode import RATE, Audio
from lyritty.audio.player import Player
from lyritty.domain.cues import Cue, Lyrics, Word
from lyritty.domain.project import Film, Project
from lyritty.domain.theme import BUILTIN, Motion, builtin
from lyritty.domain.timeline import Timeline
from lyritty.errors import DependencyError
from lyritty.motion import graphemes
from lyritty.motion.evaluator import evaluate
from lyritty.storage import projects
from lyritty.tui.app import Help, LyrittyTui
from lyritty.tui.stage import Stage
from lyritty.workspace import Workspace
from tests.helpers.clock import ManualDevice

SONG = Lyrics((Cue("a", "Night turns", 1000), Cue("b", "Chasing light", 3000, source_order=1)))


def make(lyrics=SONG, **kw):
    pcm = np.zeros((10 * RATE, 2), np.int16)
    ws = Workspace(Project(title="Demo", lyrics=lyrics, film=Film(countdown_s=0)), audio=Audio(pcm, "wav"))
    device = ManualDevice()
    return LyrittyTui(ws, Player(pcm, device, device.clock), **kw), device


def screen(app):
    """The characters really on the terminal, read back from the compositor."""
    width, height = app.size
    strips = app.screen._compositor.render_strips()
    return "\n".join("".join(seg.text for seg in strip)[:width] for strip in strips[:height])


async def test_lyrics_follow_the_audio_through_seek_and_pause():
    app, device = make()
    async with app.run_test(size=(80, 24)) as pilot:
        device.run(1500)
        await pilot.pause(0.1)
        assert app.state.line.text == "Night turns"
        assert "Night" in screen(app)
        await pilot.press("space")
        assert app.player.state == "paused"
        device.run(3000)
        await pilot.pause(0.1)
        assert app.state.line.text == "Night turns"
        await pilot.press("space", "right")
        device.run(50)
        await pilot.pause(0.1)
        assert app.state.line.text == "Chasing light"
        await pilot.press("r")
        await pilot.pause(0.1)
        assert app.state.status == "before"


async def test_theme_offset_undo_save_and_quit_guard(tmp_path):
    app, _ = make(autoplay=False)
    app.workspace.project_file = tmp_path / "p.lyritty.json"
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("t")
        assert app.look.id == BUILTIN[1].id
        await pilot.press("right_square_bracket", "right_square_bracket")
        assert app.history.project.global_offset_ms == 100
        await pilot.press("backspace")
        assert app.history.project.global_offset_ms == 0
        await pilot.press("right_square_bracket", "q")
        assert app.is_running
        await pilot.press("ctrl+s")
        saved = projects.load(tmp_path / "p.lyritty.json").project
        assert (saved.global_offset_ms, saved.theme_id) == (50, BUILTIN[1].id)
        await pilot.press("q")
    assert app.return_code == 0


async def test_tap_sync_stamps_what_is_heard():
    app, device = make(
        Lyrics((Cue("a", "one"), Cue("b", "two", source_order=1), Cue("c", "three", source_order=2))), sync=True
    )
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("space")
        for gap in (1020, 1000, 500):
            device.run(gap)
            await pilot.press("enter")
        got = [c.start_ms for c in app.history.project.lyrics.cues]
        assert got == [pytest.approx(x, abs=11) for x in (1000, 2000, 2500)]
        await pilot.press("backspace")
        assert app.history.project.lyrics.cues[2].start_ms is None


async def test_film_mode_shows_only_lyrics_and_escape_leaves():
    app, device = make(film=True, loop=(1000, 2000))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause(0.1)
        assert not app.query_one("#top").display
        assert app.player.state == "playing"
        device.run(1700)
        assert 1000 <= app.player.position_ms() < 2000
        await pilot.press("escape")
        await pilot.pause(0.05)
        assert app.query_one("#top").display


async def test_countdown_delays_the_take():
    app, _ = make(film=True, autoplay=False)
    app.workspace.project = app.history.project
    app.history.reset(Project(title="x", lyrics=SONG, film=Film(countdown_s=30)))
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("space")
        await pilot.pause(0.1)
        assert app.player.state != "playing"
        assert "30" in screen(app)


async def test_missing_device_continues_with_an_explicit_silent_label(monkeypatch):
    app, device = make(autoplay=False)

    def refuse(fill):
        raise DependencyError("audio-device", "No audio output could be opened.")

    monkeypatch.setattr(device, "start", refuse)
    async with app.run_test(size=(100, 24)) as pilot:
        await pilot.press("space")
        await pilot.pause(0.4)
        assert app.silent
        assert app.player.state == "playing"
        assert "SILENT" in str(app.query_one("#top").render())


async def test_help_opens_and_small_or_resized_terminals_survive():
    app, device = make()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.press("question_mark")
        await pilot.pause(0.1)
        assert isinstance(app.screen, Help)
        await pilot.press("escape")
        for size in ((20, 6), (3, 2), (200, 60)):
            await pilot.resize_terminal(*size)
            device.run(300)
            await pilot.pause(0.1)
        assert app.is_running


WORDS = (Word("Chasing ", 0), Word("light", 1000, 2000))
TIMED = Timeline([Cue("a", "Chasing light", 0, 4000, words=WORDS, word_timing="source")], 5000)


@pytest.mark.parametrize("theme", BUILTIN, ids=lambda t: t.id)
@pytest.mark.parametrize("size", [(120, 30), (30, 10), (8, 3), (1, 1)])
def test_every_theme_fills_exactly_the_terminal(theme, size):
    w, h = size
    for t in (-10, 0, 700, 1500, 4500):
        lines = Stage(theme).lines(evaluate(TIMED, theme.motion, t), w, h, [0.0, 0.5, 1.0] * 8, columns=w // 2 or 1)
        assert len(lines) == h
        if w >= 8:
            assert {graphemes.cells(x.plain) for x in lines} == {w}


def test_terminal_and_video_reveal_the_same_letters():
    """Parity is semantic: count the letters the terminal shows and compare with the shared state."""
    theme = builtin("classic-terminal")
    for t in range(0, 4000, 130):
        state = evaluate(TIMED, theme.motion, t)
        text = "".join(x.plain for x in Stage(theme).lines(state, 60, 9))
        shown = text.replace("█", "").strip().removeprefix(">").strip()
        assert shown == graphemes.prefix("Chasing light", state.visible).strip()


def test_no_color_still_marks_the_sung_part():
    motion = Motion(reveal="cut", highlight="word", cursor="none")
    from dataclasses import replace

    theme = replace(builtin("minimal-karaoke"), motion=motion)
    line = next(x for x in Stage(theme, color=False).lines(evaluate(TIMED, motion, 500), 40, 5) if "Chasing" in x.plain)
    styles = {line.plain[s.start : s.end]: s.style for s in line.spans}
    assert styles["Chasing "].bold
    assert not styles["light"].bold
    assert all(s.style.color is None and s.style.bgcolor is None for s in line.spans)
