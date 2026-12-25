"""FR-012, C-27: edits are pure, reversible and keep word times honest."""

import contextlib
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from lyritty.domain import editing as ed
from lyritty.domain.cues import MAX_TIME_MS, Cue, Lyrics, Word
from lyritty.domain.project import Clip, Marker, Media, Project
from lyritty.errors import InputError
from lyritty.lyrics.lrc import parse_lrc
from lyritty.storage import projects
from tests.helpers.errors import refused


def project(*cues, **kw):
    return Project(lyrics=Lyrics(tuple(cues)), media=Media("a.wav", "", 20_000), **kw)


WORDS = (Word("Night ", 1000), Word("turns ", 1500), Word("blue", 2000, 2400))
TIMED = Cue("a", "Night turns blue", 1000, 3000, 0, WORDS, "source")


def starts(p):
    return [c.start_ms for c in p.lyrics.cues]


def test_tap_removes_offsets_so_the_line_shows_when_it_was_tapped():
    p = project(Cue("a", "x", offset_ms=0), global_offset_ms=250)
    p = ed.tap_line(p, "a", 5000)
    assert p.lyrics.get("a").start_ms == 4750
    assert p.timeline().cues[0].start_ms == 5000


def test_word_taps_fill_one_word_at_a_time_without_pretending_the_rest_is_timed():
    p = project(Cue("a", "one two three"))
    p = ed.tap_word(p, "a", 1000)
    assert [w.text for w in p.lyrics.get("a").words] == ["one two three"]
    p = ed.tap_word(ed.tap_word(p, "a", 1400), "a", 1900)
    c = p.lyrics.get("a")
    assert [(w.text, w.start_ms) for w in c.words] == [("one ", 1000), ("two ", 1400), ("three", 1900)]
    assert (c.start_ms, c.word_timing) == (1000, "manual")


def test_estimated_words_are_labelled_and_cover_the_line():
    p = ed.estimate_words(project(Cue("a", "ab cdef", 0, 700)), "a")
    c = p.lyrics.get("a")
    assert c.word_timing == "estimated"
    assert [(w.start_ms, w.end_ms) for w in c.words] == [(0, 300), (300, 700)]


def test_split_uses_the_word_time_when_the_cut_is_on_a_word():
    p, new = ed.split_cue(project(TIMED), "a", 6)
    first, second = p.lyrics.cues
    assert (first.text, first.words) == ("Night", (Word("Night", 1000),))
    assert (second.id, second.text, second.start_ms, second.end_ms) == (new, "turns blue", 1500, 3000)
    assert second.words == WORDS[1:]


def test_merge_restores_a_split():
    p, new = ed.split_cue(project(TIMED), "a", 6)
    merged = ed.merge_cues(p, ["a", new]).lyrics.cues[0]
    assert merged == TIMED


def test_split_and_merge_refuse_nonsense():
    with refused("bad-split"):
        ed.split_cue(project(TIMED), "a", 0)
    with refused("bad-merge"):
        ed.merge_cues(project(TIMED), ["a"])


def test_editing_text_keeps_word_times_only_when_words_still_match():
    p = project(TIMED)
    same = ed.set_text(p, "a", "Light turns red").lyrics.get("a")
    assert [w.start_ms for w in same.words] == [1000, 1500, 2000]
    assert ed.set_text(p, "a", "Light").lyrics.get("a").words == ()


def test_word_nudge_stops_at_its_neighbours():
    p = ed.nudge_word(project(TIMED), "a", 1, +9999)
    assert [w.start_ms for w in p.lyrics.get("a").words] == [1000, 2000, 2000]
    p = ed.nudge_word(project(TIMED), "a", 1, -9999)
    assert [w.start_ms for w in p.lyrics.get("a").words] == [1000, 1000, 2000]


def test_end_must_follow_start():
    with refused("end-before-start"):
        ed.set_end(project(TIMED), "a", 1000)
    with refused("cue-untimed"):
        ed.set_end(project(Cue("a", "x")), "a", 1000)
    assert ed.set_start(project(TIMED), "a", 5000).lyrics.get("a").end_ms is None


@given(st.integers(-5000, 5000))
def test_nudge_there_and_back_is_identity_unless_it_hit_zero(delta):
    p = project(TIMED)
    back = ed.nudge(ed.nudge(p, ["a"], delta), ["a"], -delta)
    if delta >= -1000:
        assert back == p
    else:
        assert ed.nudge(p, ["a"], delta).lyrics.get("a").start_ms == 0


def test_reorder_insert_delete_renumber_source_order():
    p = project(Cue("a", "1", 0), Cue("b", "2", 0, source_order=1))
    p, new = ed.insert_cue(ed.move_cue(p, "b", 0), 1, "mid")
    assert [(c.id, c.source_order) for c in p.lyrics.cues] == [("b", 0), (new, 1), ("a", 2)]
    assert [c.id for c in ed.delete_cues(p, [new]).lyrics.cues] == ["b", "a"]


def test_markers_and_clips():
    p = ed.add_marker(ed.add_marker(project(), 900, "B"), 100, "A")
    assert [m.name for m in p.markers] == ["A", "B"]
    p, clip = ed.new_clip(p, 1000, 4000)
    p = ed.put_clip(p, Clip(clip.id, "Chorus", 2000, 5000))
    assert [(c.name, c.start_ms) for c in p.clips] == [("Chorus", 2000)]
    with pytest.raises(ValueError, match="must end after"):
        ed.new_clip(p, 4000, 4000)


def test_edits_stop_at_the_limits_of_a_project_file():
    long = Project(lyrics=Lyrics((Cue("a", "x" * 1500, 0), Cue("b", "y" * 1500, 10, source_order=1))))
    for change in (
        lambda: ed.merge_cues(long, ["a", "b"]),
        lambda: ed.set_text(long, "a", "x" * 2001),
        lambda: ed.set_translation(long, "a", "x" * 2001),
    ):
        with refused("line-too-long"):
            change()
    full = replace(long, markers=tuple(Marker(f"m{i}") for i in range(500)))
    with refused("too-many-marks"):
        ed.add_marker(full, 5)
    full = replace(long, clips=tuple(Clip(f"c{i}") for i in range(200)))
    with refused("too-many-marks"):
        ed.new_clip(full, 0, 500)
    assert ed.put_clip(full, replace(full.clips[3], name="again")).clips[3].name == "again"


STEPS = st.tuples(
    st.sampled_from(
        ["nudge", "start", "end", "offset", "tap", "tap_word", "estimate", "split", "merge", "all", "word"]
    ),
    st.integers(0, 3),
    st.integers(-90_000_000, 90_000_000)
    | st.integers(-3000, 9000)
    | st.integers(MAX_TIME_MS - 5000, MAX_TIME_MS + 5),  # the last moment a line can have
)


def test_a_line_at_the_last_possible_moment_cannot_end_later():
    p = ed.set_start(project(Cue("a", "x")), "a", MAX_TIME_MS)
    with refused("end-before-start"):
        ed.set_end(p, "a", MAX_TIME_MS + 1)
    p = ed.set_end(ed.set_start(p, "a", MAX_TIME_MS - 1), "a", MAX_TIME_MS + 1)
    assert p.lyrics.cues[0].end_ms == MAX_TIME_MS


@given(st.lists(STEPS, max_size=12))
def test_whatever_is_edited_the_project_can_be_saved_and_opened_again(steps):
    lyrics = parse_lrc("[00:01.00]<00:01.00>one <00:01.50>two\n[00:03.00]três\n[00:04.00]a b c\nno time").lyrics
    p = Project(lyrics=lyrics)
    for name, i, n in steps:
        ids = [c.id for c in p.lyrics.cues]
        cue = ids[i % len(ids)]
        with contextlib.suppress(InputError):
            p = {
                "nudge": lambda p=p, c=cue, n=n: ed.nudge(p, [c], n),
                "start": lambda p=p, c=cue, n=n: ed.set_start(p, c, n),
                "end": lambda p=p, c=cue, n=n: ed.set_end(p, c, n),
                "offset": lambda p=p, c=cue, n=n: ed.set_offset(p, c, n),
                "tap": lambda p=p, c=cue, n=n: ed.tap_line(p, c, n),
                "tap_word": lambda p=p, c=cue, n=n: ed.tap_word(p, c, n),
                "estimate": lambda p=p, c=cue: ed.estimate_words(p, c),
                "split": lambda p=p, c=cue, n=n: ed.split_cue(p, c, 2, n)[0],
                "merge": lambda p=p, ids=ids: ed.merge_cues(p, ids[:2]),
                "all": lambda p=p, n=n: ed.set_global_offset(p, n),
                "word": lambda p=p, c=cue, n=n: ed.nudge_word(p, c, 0, n),
            }[name]()
    assert projects.loads(projects.dumps(p), Path()).project == p


def test_history_undo_redo_branching_merging_and_dirty():
    p0 = project(TIMED)
    h = ed.History(p0)
    assert not h.dirty
    for d in (10, 20, 30):
        h.apply(ed.nudge(p0, ["a"], d), "Move line", "drag:a")
    h.seal()
    h.apply(ed.set_text(h.project, "a", "z"), "Edit text")
    assert h.undo_label == "Edit text"
    assert h.undo()
    assert starts(h.project) == [1030]
    assert h.undo()  # the whole drag is one step
    assert h.project == p0
    assert not h.dirty
    assert not h.undo()
    assert h.redo()
    assert starts(h.project) == [1030]
    h.apply(ed.nudge(h.project, ["a"], 1), "Move line")
    assert not h.redo()  # a new edit drops the old future
    h.mark_saved()
    assert not h.dirty
    h.undo()
    assert h.dirty
