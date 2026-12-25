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
from lyritty.tui import letters
from lyritty.tui.app import Capture, Help, LyrittyTui
from lyritty.tui.stage import Stage, basic_color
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
        for _ in range(50):  # a busy computer may take longer to draw the label
            await pilot.pause(0.1)
            if "SILENT" in str(app.query_one("#top").render()):
                break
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


# -- capture (lyritty film) --------------------------------------------------------------------------------------


async def test_capture_shows_extras_only_when_asked():
    app, device = make(capture=Capture(countdown_s=0))
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.pause(0.1)
        device.run(1500)
        await pilot.pause(0.1)
        assert "Demo" not in screen(app)
        assert "━" not in screen(app)
        await pilot.press("i", "p")
        device.run(50)
        await pilot.pause(0.1)
        rows = screen(app).split("\n")
        assert "Demo" in rows[0]
        assert "━" in rows[-1]
        await pilot.press("i", "p")
        await pilot.pause(0.1)
        assert "Demo" not in screen(app)


async def test_escape_closes_a_program_opened_to_film():
    app, _ = make(capture=Capture(countdown_s=0))
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.press("escape")
    assert app.return_code == 0


@pytest.mark.parametrize(
    ("layout", "size", "wide"),
    [("auto", (100, 10), True), ("auto", (100, 45), False), ("full", (100, 10), False), ("beside", (100, 45), True)],
)
async def test_text_uses_the_shape_that_can_be_read(layout, size, wide):
    line = "one two three four five six seven eight nine ten eleven"
    app, device = make(Lyrics((Cue("a", line, 0),)), capture=Capture(layout, countdown_s=0), theme_id="high-contrast")
    async with app.run_test(size=size) as pilot:
        await pilot.pause(0.1)
        device.run(5000)
        await pilot.pause(0.1)
        rows = [r for r in screen(app).split("\n") if r.strip()]
        assert (max(len(r.strip()) for r in rows) > 50) is wide


async def test_lead_in_is_heard_before_the_first_line_appears():
    app, device = make(loop=(3000, 5000), capture=Capture(countdown_s=0, pre_roll_ms=1500))
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.pause(0.05)
        assert app.player.loop_ms == (1500, 5000)
        device.run(1000)
        await pilot.pause(0.1)
        assert app.player.state == "playing"
        assert app.player.position_ms() == pytest.approx(2500, abs=40)
        assert "Night" not in screen(app)  # being heard, but outside the excerpt
        device.run(1800)
        await pilot.pause(0.1)
        assert "Chasing" in screen(app)


async def test_one_take_stops_exactly_at_the_end_and_can_be_repeated():
    app, device = make(loop=(1000, 2000), capture=Capture(countdown_s=0, once=True))
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.pause(0.1)
        device.run(3000)
        await pilot.pause(0.1)
        assert app.player.state == "ended"
        assert app.player.position_ms() == 2000
        assert "Night turns" in screen(app)  # the last picture stays until the person moves on
        await pilot.press("space")
        await pilot.pause(0.1)
        device.run(400)
        assert app.player.state == "playing"
        assert app.player.position_ms() == pytest.approx(1400, abs=40)


async def test_repeating_shows_nothing_of_the_take_before():
    app, device = make(loop=(1000, 5000), capture=Capture(countdown_s=0), theme_id="neon-typewriter")
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.pause(0.1)
        device.run(3500)
        await pilot.pause(0.1)
        assert "Chasing" in screen(app)
        await pilot.press("r")
        await pilot.pause(0.1)
        device.run(300)
        await pilot.pause(0.1)
        assert "N" in screen(app)
        assert "Chasing" not in screen(app)


async def test_project_that_does_not_repeat_plays_once():
    app, device = make(film=True, loop=(1000, 2000))
    app.history.reset(Project(title="x", lyrics=SONG, film=Film(countdown_s=0, loop=False)))
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.pause(0.1)
        device.run(3000)
        assert app.player.state == "ended"
        await pilot.press("escape")  # back in the player the excerpt repeats, as always
        await pilot.press("r")
        await pilot.pause(0.05)
        device.run(2500)
        assert app.player.state == "playing"


async def test_page_keys_go_from_line_to_line():
    app, _ = make(autoplay=False)
    async with app.run_test(size=(80, 20)) as pilot:
        seen = []
        for key in ("pagedown", "pagedown", "pageup", "pageup"):
            await pilot.press(key)
            seen.append(app.player.position_ms())
        assert seen == [1000, 3000, 1000, 1000]


@pytest.mark.parametrize("theme", BUILTIN, ids=lambda t: t.id)
def test_sixteen_colors_never_hide_the_words(theme):
    state = evaluate(TIMED, theme.motion, 1200)
    for row in Stage(theme, basic=True).lines(state, 60, 12, [0.5] * theme.visualizer.bands):
        for span in [row.style, *(s.style for s in row.spans)]:
            assert getattr(span, "bgcolor", None) is None  # the terminal's own background
            color = getattr(span, "color", None)
            assert color is None or color.name.startswith("bright_")


def test_basic_colors_keep_the_hue():
    got = [basic_color(c) for c in ("#FF4FA3", "#5CFF9A", "#FFD166", "#6FC3FF", "#F0F0F0")]
    assert got == ["bright_magenta", "bright_green", "bright_yellow", "bright_blue", "bright_white"]


# -- large letters -----------------------------------------------------------------------------------------------

TYPEABLE = "".join(map(chr, range(32, 127))) + "ÀÁÂÃÇÉÊÍÓÔÕÖÚÜÑàáâãçéêíóôõöúüñß¿¡…’“”–"


def test_large_letters_cover_english_and_portuguese():
    missing = [c for c in TYPEABLE if not letters.fits(c)]
    assert missing == list("@[\\]^`{|}~")  # not in lyrics; they fall back to the terminal's own text
    shapes = {}
    for c in TYPEABLE:
        if c in missing:
            continue
        art = letters.cells(c)
        assert len(art) == letters.ROWS
        assert len({len(row) for row in art}) == 1
        assert c == " " or any(row.strip() for row in art)
        shapes.setdefault(art, []).append(c)
    same = {"".join(v) for v in shapes.values() if len(v) > 1}
    assert same == {'"“”', "'’", "-–"}  # every other letter can be told apart


def big_rows(text, t_ms, width, height, theme="neon-typewriter", **kw):
    motion = builtin(theme).motion
    timeline = Timeline([Cue("a", text, 0, 4000)], 5000)
    return Stage(builtin(theme), big=True).lines(evaluate(timeline, motion, t_ms, **kw), width, height)


@pytest.mark.parametrize(
    ("text", "size"),
    [
        ("水の中", (120, 30)),
        ("party 🎉", (120, 30)),
        ("extraordinariamente", (60, 30)),
        ("one two three four", (60, 9)),
    ],
    ids=["script", "emoji", "wide-word", "low-panel"],
)
def test_text_that_does_not_fit_in_large_letters_stays_whole_in_small_ones(text, size):
    rows = "\n".join(r.plain for r in big_rows(text, 3900, *size, reduced_motion=True))
    for word in text.split():
        assert word in rows


def test_large_letters_keep_their_place_while_they_are_typed():
    def left_edges(t_ms):
        rows = [r.plain for r in big_rows("Night turns", t_ms, 80, 20)]
        assert all(graphemes.cells(r) == 80 for r in rows)
        return min(len(r) - len(r.lstrip()) for r in rows if r.strip())

    assert len({left_edges(t) for t in (200, 300, 500, 2000, 3900)}) == 1


async def test_large_letters_belong_to_filming_only():
    app, device = make(film=True)
    async with app.run_test(size=(100, 24)) as pilot:
        await pilot.press("g")
        await pilot.pause(0.1)
        device.run(1900)
        await pilot.pause(0.1)
        assert "█" in screen(app)
        assert "Night" not in screen(app)
        await pilot.press("escape")
        await pilot.pause(0.1)
        assert "Night" in screen(app)


async def test_whole_song_repeats_while_filming():
    app, device = make(capture=Capture(countdown_s=0))
    async with app.run_test(size=(80, 20)) as pilot:
        await pilot.pause(0.1)
        device.run(11_000)  # the song has ten seconds
        assert app.player.state == "playing"
        assert 800 < app.player.position_ms() < 1100
