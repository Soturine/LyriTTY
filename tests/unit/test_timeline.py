"""FR-004, FR-005 (logic), FR-012, NFR-002. Oracles are the hand-worked example in timeline-and-rendering.md."""

from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from lyritty.domain.cues import Cue, Word
from lyritty.domain.timeline import FINAL_HOLD_MS, Timeline, check_timeline


def cue(id_, start, text="x", end=None, order=0, offset=0):
    return Cue(id_, text, start, end, order, offset_ms=offset)


def ids(timeline, t):
    return [r.cue.id for r in timeline.active_at(t)]


DOC = Timeline([cue("a", 0, order=0), cue("b", 2500, order=1), cue("c", 5000, order=2)], duration_ms=8000)


@pytest.mark.parametrize(
    ("t", "expected"),
    [
        (-1, []),
        (0, ["a"]),
        (2499, ["a"]),
        (2500, ["b"]),
        (2501, ["b"]),
        (4999, ["b"]),
        (5000, ["c"]),
        (1000, ["a"]),
        (7999, ["c"]),
        (8000, []),
    ],
)
def test_documented_boundaries(t, expected):
    assert ids(DOC, t) == expected


def test_unordered_sources_sort_by_time_and_equal_starts_keep_source_order():
    tl = Timeline([cue("late", 900, order=0), cue("one", 100, order=1), cue("two", 100, order=2)], 2000)
    assert [r.cue.id for r in tl.cues] == ["one", "two", "late"]
    assert ids(tl, 100) == ["one", "two"]
    assert ids(tl, 899) == ["one", "two"]  # both end at the next *strictly later* start
    assert ids(tl, 900) == ["late"]


def test_explicit_ends_create_gaps_and_overlaps():
    tl = Timeline([cue("a", 0, end=1000), cue("long", 2000, end=6000, order=1), cue("b", 3000, end=4000, order=2)])
    assert ids(tl, 999) == ["a"]
    assert ids(tl, 1000) == []
    assert ids(tl, 3500) == ["b", "long"]  # the latest start is in front
    assert ids(tl, 4000) == ["long"]
    assert [d.code for d in check_timeline(tl)] == ["cue-overlap"]


def test_last_line_without_duration_holds_for_a_fixed_time():
    tl = Timeline([cue("a", 1000)])
    assert ids(tl, 1000 + FINAL_HOLD_MS - 1) == ["a"]
    assert ids(tl, 1000 + FINAL_HOLD_MS) == []


def test_offsets_add_and_move_words_and_negative_time_is_reported():
    c = Cue("a", "hi yo", 1000, 2000, 0, (Word("hi ", 1000), Word("yo", 1500)), "source", offset_ms=-300)
    tl = Timeline([c], 5000, global_offset_ms=100)
    r = tl.cues[0]
    assert (r.start_ms, r.end_ms) == (800, 1800)
    assert [(w.start_ms, w.end_ms) for w in r.words] == [(800, 1300), (1300, 1800)]
    early = Timeline([cue("a", 100), cue("b", 5000, order=1)], 9000, global_offset_ms=-200)
    assert ids(early, 0) == ["a"]
    assert [d.code for d in check_timeline(early)] == ["cue-negative-start"]
    gone = Timeline([cue("a", 100, end=150)], 9000, global_offset_ms=-200)
    assert ids(gone, 0) == []
    assert [d.code for d in check_timeline(gone)] == ["cue-before-start"]


def test_warnings_for_lines_outside_the_audio():
    tl = Timeline([cue("a", 500, end=2000), cue("b", 1500, order=1), Cue("c", "?")], duration_ms=1000)
    assert {d.code for d in check_timeline(tl)} == {"cue-past-end", "cue-after-end", "cue-overlap", "cue-untimed"}


@pytest.mark.parametrize(
    ("line", "found"),
    [
        (cue("a", 0, end=1000), []),
        (cue("a", 999, end=1001), ["cue-past-end"]),
        (cue("a", 1000, end=1001), ["cue-after-end"]),
        (cue("a", 1, end=1000, offset=-1), []),
        (cue("a", 0, end=10, offset=-10), ["cue-before-start"]),
        (cue("a", 0, end=10, offset=-9), ["cue-negative-start"]),
        (Cue("a", "x y", 100, 200, 0, (Word("x ", 100), Word("y", 199)), "source"), []),
        (Cue("a", "x y", 100, 200, 0, (Word("x ", 99), Word("y", 150)), "source"), ["words-outside-cue"]),
        (Cue("a", "x y", 100, 200, 0, (Word("x ", 100), Word("y", 200)), "source"), ["words-outside-cue"]),
    ],
)
def test_warnings_begin_exactly_at_the_limit(line, found):
    diagnostics = check_timeline(Timeline([line], duration_ms=1000))
    assert [(d.code, d.level, d.cue_id) for d in diagnostics] == [(code, "warning", "a") for code in found]


cues_strategy = st.lists(
    st.tuples(st.integers(0, 3000), st.none() | st.integers(1, 2000), st.integers(-500, 500)), max_size=25
).map(
    lambda rows: [
        Cue(f"c{i}", "x", s, None if n is None else s + n, i, offset_ms=o) for i, (s, n, o) in enumerate(rows)
    ]
)


@given(cues_strategy, st.integers(-1000, 9000))
def test_lookup_matches_a_brute_force_scan(cues, t):
    tl = Timeline(cues, 4000)
    expected = {r.cue.id for r in tl.cues if r.start_ms <= t < r.end_ms}
    assert set(ids(tl, t)) == expected


@given(cues_strategy, st.integers(-2000, 2000), st.integers(-1000, 9000))
def test_a_global_offset_only_translates_time(cues, delta, t):
    fixed = [
        c if c.end_ms else Cue(c.id, "x", c.start_ms, c.start_ms + 700, c.source_order, offset_ms=c.offset_ms)
        for c in cues
    ]
    assert ids(Timeline(fixed, None, delta), t + delta) == ids(Timeline(fixed), t)


@given(st.integers(0, 10**7), st.sampled_from([Fraction(24), Fraction(30), Fraction(60), Fraction(30000, 1001)]))
def test_flooring_frame_time_never_changes_the_active_side_of_a_boundary(boundary, fps):
    """Frame n is evaluated at floor(1000*n/fps). For whole-ms boundaries that equals the exact rational test."""
    n = int(boundary * fps / 1000)
    for k in (n, n + 1):
        exact = Fraction(1000 * k) / fps
        assert (int(exact) >= boundary) == (exact >= boundary)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"start_ms": -1},
        {"start_ms": 5, "end_ms": 5},
        {"end_ms": 5},
        {"start_ms": 0, "words": (Word("y", 0),)},
        {"start_ms": 0, "words": (Word("x", 0),)},
        {"start_ms": 0, "words": (Word("", 9), Word("x", 3)), "word_timing": "source"},
    ],
)
def test_impossible_cues_cannot_be_built(kwargs):
    with pytest.raises(ValueError, match="cue a"):
        Cue("a", "x", **kwargs)
