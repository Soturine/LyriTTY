"""FR-006, FR-013, NFR-002, NFR-006, NFR-007. Counts are worked out by hand from each line and speed."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from lyritty.domain.cues import Cue, Word
from lyritty.domain.theme import BUILTIN, Motion, calm
from lyritty.domain.timeline import Timeline
from lyritty.motion import graphemes
from lyritty.motion.evaluator import evaluate

TYPE = Motion(reveal="typewriter", ms_per_char=100, max_fill=1.0, cursor="block", blink_ms=500)


def tl(*cues, duration=10_000):
    return Timeline(cues, duration)


def test_graphemes_never_split_what_a_reader_sees_as_one_letter():
    family = "👩‍👩‍👧‍👦"
    assert graphemes.split("e\u0301" + family + "🇧🇷") == ("e\u0301", family, "🇧🇷")
    assert graphemes.prefix("a" + family + "b", 2) == "a" + family
    assert graphemes.cells("漢字") == 4
    assert graphemes.utf16_offsets("a😀b") == [0, 1, 3, 4]


def test_wrap_breaks_at_spaces_then_by_cells():
    text = "one two three"
    assert [text[a:b] for a, b in graphemes.wrap(text, 7)] == ["one two", "three"]
    assert graphemes.wrap("漢字漢", 4) == [(0, 2), (2, 3)]
    assert graphemes.wrap("", 5) == [(0, 0)]
    assert graphemes.wrap("👩‍👩‍👧‍👦", 1) == [(0, 1)]


@pytest.mark.parametrize(
    ("t", "visible"), [(1000, 0), (1099, 0), (1100, 1), (1450, 4), (1499, 4), (1500, 5), (3000, 5)]
)
def test_typewriter_reveals_one_grapheme_per_step(t, visible):
    assert evaluate(tl(Cue("a", "hello", 1000, 4000)), TYPE, t).visible == visible


def test_typing_is_compressed_so_short_lines_can_still_be_read():
    m = Motion(reveal="typewriter", ms_per_char=1000, max_fill=0.5)
    line = tl(Cue("a", "abcd", 0, 1000))
    assert evaluate(line, m, 499).visible == 3
    assert evaluate(line, m, 500).visible == 4


def test_word_times_drive_typing_and_highlight():
    words = (Word("Hey ", 1000), Word("you", 2000, 2300))
    line = tl(Cue("a", "Hey you", 1000, 3000, words=words, word_timing="source"))
    m = Motion(reveal="typewriter", ms_per_char=100, highlight="sweep")
    assert evaluate(line, m, 1000).visible == 1
    assert evaluate(line, m, 1999).visible == 4  # waits for the next word
    assert evaluate(line, m, 2000).visible == 5
    half = evaluate(line, m, 1500)
    assert (half.sung, half.current_word) == (2, (0, 4))  # half of the 1000 ms word, 4 graphemes
    assert evaluate(line, m, 2300).sung == 7
    assert evaluate(line, m, 2300).current_word is None


def test_line_without_word_times_is_highlighted_whole_and_never_claims_words():
    s = evaluate(tl(Cue("a", "Hey you", 0, 1000)), Motion(reveal="word", highlight="sweep"), 10)
    assert (s.visible, s.sung, s.total, s.word_timing, s.current_word) == (7, 7, 7, "none", None)


def test_statuses_through_a_song():
    song = tl(Cue("a", "one", 1000, 2000), Cue("gap", "", 2000, 3000, 1), Cue("b", "two", 4000, 5000, 2))
    got = {t: evaluate(song, TYPE, t).status for t in (0, 1000, 1999, 2000, 3500, 4000, 5000)}
    assert got == {0: "before", 1000: "active", 1999: "active", 2000: "gap", 3500: "gap", 4000: "active", 5000: "after"}
    assert evaluate(song, TYPE, 2000).next_in_ms == 2000
    assert evaluate(Timeline(()), TYPE, 0).status == "empty"
    untimed = evaluate(Timeline((Cue("a", "x"),)), TYPE, 5000)
    assert (untimed.status, untimed.line) == ("unsynced", None)


def test_context_and_companions():
    song = tl(
        Cue("a", "one", 0),
        Cue("b", "two", 1000, source_order=1),
        Cue("b2", "dois", 1000, source_order=2),
        Cue("c", "three", 2000, source_order=3),
    )
    s = evaluate(song, Motion(lines_before=2, lines_after=1), 1500)
    assert s.line.text == "two"
    assert [x.text for x in s.companions] == ["dois"]
    assert [x.text for x in s.before] == ["one"]
    assert [x.text for x in s.after] == ["three"]


def test_cursor_is_solid_while_typing_then_blinks():
    line = tl(Cue("a", "hello", 0, 9000))
    assert [evaluate(line, TYPE, t).cursor for t in (0, 499, 500, 1000, 1499)] == [True, True, False, True, True]


def test_reduced_motion_removes_everything_that_moves():
    wild = Motion(reveal="slide", enter_ms=500, exit_ms=500, pulse=1, glitch=1, blink_ms=100)
    line = tl(Cue("a", "hello", 0, 1000))
    for t in range(0, 1000, 50):
        s = evaluate(line, wild, t, reduced_motion=True)
        assert (s.visible, s.opacity, s.slide, s.pulse, s.glitch, s.cursor) == (5, 1.0, 0.0, 0.0, 0.0, True)
        assert evaluate(line, calm(BUILTIN[7]).motion, t).glitch == 0
    for theme in map(calm, BUILTIN):
        assert (theme.visualizer.kind, theme.effects.scanlines, theme.motion.blink_ms) == ("none", 0.0, 0), theme.id


def test_what_a_frame_says_about_its_line():
    song = Timeline(
        (Cue("a", "one", 1000, 2000, 0, translation="um"), Cue("b", "two", 3000, 4000, 1, translation="dois")), 5000
    )
    s = evaluate(song, Motion(lines_after=1), 1250)
    assert (s.t_ms, s.line.translation, s.after[0].cue_id, s.after[0].translation) == (1250, "um", "b", "dois")
    assert (s.progress, s.next_in_ms) == (0.25, 1750)
    assert evaluate(song, Motion(), 1999).progress == 0.999
    assert s.seed == evaluate(song, Motion(), 1299).seed != evaluate(song, Motion(), 1300).seed
    untimed = Timeline(tuple(Cue(x, x, translation=x * 2, source_order=i) for i, x in enumerate("xyz")))
    s = evaluate(untimed, Motion(lines_after=1), 70)
    assert (s.t_ms, [(x.cue_id, x.text, x.translation) for x in s.after]) == (70, [("x", "x", "xx"), ("y", "y", "yy")])


def test_a_line_slides_in_and_fades_out_at_exact_moments():
    line, m = tl(Cue("a", "hello", 0, 1000)), Motion(reveal="slide", enter_ms=200, exit_ms=100)
    got = {t: evaluate(line, m, t) for t in (0, 100, 200, 899, 900, 950, 999)}
    assert [(s.opacity, s.slide) for s in got.values()] == [
        (0.0, 1.0),
        (0.875, 0.125),
        (1.0, 0.0),
        (1.0, 0.0),
        (1.0, 0.0),
        (0.5, 0.0),
        (0.01, 0.0),
    ]


motions = st.builds(
    Motion,
    reveal=st.sampled_from(["cut", "typewriter", "word", "fade", "slide"]),
    ms_per_char=st.integers(1, 300),
    max_fill=st.floats(0.05, 1),
    highlight=st.sampled_from(["none", "word", "sweep"]),
    glitch=st.floats(0, 1),
    pulse=st.floats(0, 1),
    enter_ms=st.integers(0, 900),
    exit_ms=st.integers(0, 900),
    lines_before=st.integers(0, 4),
    lines_after=st.integers(0, 4),
)


@st.composite
def songs(draw):
    cues = []
    for i in range(draw(st.integers(0, 6))):
        start = draw(st.integers(0, 4000))
        parts = draw(st.lists(st.sampled_from(["é", "ação ", "漢字", "👩‍👩‍👧‍👦 ", "ok "]), min_size=1, max_size=4))
        words, at = [], start
        for p in parts:
            words.append(Word(p, at))
            at += draw(st.integers(0, 400))
        timed = draw(st.booleans())
        cues.append(
            Cue(f"c{i}", "".join(parts), start, None, i, tuple(words) if timed else (), "source" if timed else "none")
        )
    return Timeline(cues, 6000)


@given(songs(), motions, st.lists(st.integers(-500, 7000), min_size=1, max_size=8))
def test_state_depends_only_on_time_not_on_the_path_taken(song, motion, times):
    once = {t: evaluate(song, motion, t) for t in times}
    for t in reversed(times):
        assert evaluate(song, motion, t) == once[t]


@given(songs(), motions, st.integers(-500, 7000))
def test_state_is_always_drawable(song, motion, t):
    s = evaluate(song, motion, t)
    assert 0 <= s.visible <= s.total
    assert 0 <= s.sung <= s.total
    for x in (s.opacity, s.slide, s.pulse, s.glitch, s.progress):
        assert 0 <= x <= 1
    if s.line:
        assert s.total == graphemes.count(s.line.text)


@given(songs(), motions)
def test_within_a_line_text_never_untypes(song, motion):
    compared = 0
    for r in song.cues:
        last = -1
        for t in range(r.start_ms, r.end_ms, 37):
            s = evaluate(song, motion, t)
            if s.line and s.line.cue_id == r.cue.id:
                assert s.visible >= last
                last = s.visible
                compared += 1
    assert compared or not song.cues  # every song with lines puts at least one of them in front


def _luminance(color):
    channel = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channel]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a, b):
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("theme", BUILTIN, ids=lambda t: t.id)
def test_builtin_themes_are_readable_and_never_strobe(theme):
    p = theme.palette
    for bg in (p.background, p.background_end):
        assert _contrast(p.text, bg) >= 7
        assert _contrast(p.accent, bg) >= 4.5
        assert _contrast(p.dim, bg) >= 3
    assert theme.motion.cursor == "none" or theme.motion.blink_ms == 0 or theme.motion.blink_ms >= 334  # < 3 flashes/s
