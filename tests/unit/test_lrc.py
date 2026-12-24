"""FR-002, FR-003, FR-004, FR-011. Expected times are written by hand from the LRC text."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from lyritty.domain.cues import Cue, Lyrics, Word
from lyritty.errors import InputError
from lyritty.lyrics.files import decode_text, export_lyrics, load_lyrics, parse_text
from lyritty.lyrics.lrc import parse_lrc, write_lrc


def codes(parsed, level=None):
    return [(d.code, d.line) for d in parsed.diagnostics if level in (None, d.level)]


@pytest.mark.parametrize(
    ("tag", "ms"),
    [
        ("[00:12]", 12_000),
        ("[00:12.3]", 12_300),
        ("[00:12.34]", 12_340),
        ("[00:12.345]", 12_345),
        ("[1:02.05]", 62_050),
        ("[100:00.00]", 6_000_000),
        ("[00:00.00]", 0),
        ("[00:59.999]", 59_999),
    ],
)
def test_timestamp_precision(tag, ms):
    assert parse_lrc(f"{tag}x").lyrics.cues[0].start_ms == ms


def test_one_line_with_many_times_becomes_many_cues_with_distinct_ids():
    cues = parse_lrc("[00:10.00][00:50.00][00:30.00]chorus").lyrics.cues
    assert [(c.start_ms, c.text) for c in cues] == [(10_000, "chorus"), (50_000, "chorus"), (30_000, "chorus")]
    assert len({c.id for c in cues}) == 3


@pytest.mark.parametrize("bad", ["[00:61.00]x", "[0a:10.00]x", "[-00:01.00]x", "[00:10.1234]x", "[00:10.00x", "[12]x"])
def test_malformed_time_is_an_error_with_its_line_and_never_a_time(bad):
    parsed = parse_lrc("[00:01.00]ok\n" + bad)
    assert ("bad-time", 2) in codes(parsed, "error")
    assert parsed.lyrics.cues[0].start_ms == 1000
    assert parsed.lyrics.cues[1].start_ms is None


def test_a_bad_second_tag_keeps_the_good_first_one_and_does_not_leak_into_the_text():
    parsed = parse_lrc("[00:01.00][00:99.00]hello")
    assert [(c.start_ms, c.text) for c in parsed.lyrics.cues] == [(1000, "hello")]
    assert codes(parsed, "error") == [("bad-time", 1)]


def test_metadata_unknown_tags_offset_sign_and_blank_lines():
    parsed = parse_lrc("[ar:Someone]\r\n[x-tool:abc]\r\n[offset:+250]\r\n\r\n[00:01.00]a\r\n[00:02.00]\r\n")
    assert parsed.lyrics.metadata == (("ar", "Someone"), ("x-tool", "abc"))
    assert parsed.offset_ms == -250  # LRC "+" means earlier
    assert [(c.start_ms, c.text) for c in parsed.lyrics.cues] == [(1000, "a"), (2000, "")]


def test_bracketed_words_inside_a_line_are_lyrics_not_tags():
    assert parse_lrc("[00:01.00][softly] hey").lyrics.cues[0].text == "[softly] hey"


def test_enhanced_words_keep_spacing_and_close_on_a_bare_tag():
    cue = parse_lrc("[00:01.00]<00:01.00>Night <00:01.50>turns <00:02.25>in<00:02.50>to<00:03.00>").lyrics.cues[0]
    assert cue.text == "Night turns into"
    assert cue.words == (Word("Night ", 1000), Word("turns ", 1500), Word("in", 2250), Word("to", 2500, 3000))
    assert cue.word_timing == "source"


def test_enhanced_space_before_the_tag_is_kept_too():
    cue = parse_lrc("[00:01.00]<00:01.00>one <00:02.00> two").lyrics.cues[0]
    assert cue.text == "one two"
    assert [w.start_ms for w in cue.words] == [1000, 2000]


@pytest.mark.parametrize("body", ["<00:02.00>a <00:01.00>b", "<00:61.00>a", "<00:01.0000>a", "x <00:01.00>a"])
def test_bad_word_times_degrade_to_line_timing_and_say_so(body):
    parsed = parse_lrc("[00:01.00]" + body)
    cue = parsed.lyrics.cues[0]
    assert cue.start_ms == 1000
    assert cue.words == ()
    assert "<" not in cue.text
    assert parsed.errors


def test_repeated_enhanced_line_shifts_words():
    cues = parse_lrc("[00:01.00][00:11.00]<00:01.00>a <00:01.40>b").lyrics.cues
    assert [w.start_ms for w in cues[1].words] == [11_000, 11_400]


def test_encodings(tmp_path):
    text = "[00:01.00]Coração, ação e pão"
    for name, data in {
        "bom.lrc": text.encode("utf-8-sig"),
        "u16.lrc": text.encode("utf-16"),
        "ansi.lrc": text.encode("cp1252"),
    }.items():
        p = tmp_path / name
        p.write_bytes(data)
        parsed = load_lyrics(p)
        assert parsed.lyrics.cues[0].text == "Coração, ação e pão"
        assert ("encoding-guess" in [d.code for d in parsed.diagnostics]) == (name == "ansi.lrc")


def test_terminal_escape_sequences_never_survive_import():
    text, diags = decode_text(b"[00:01.00]\x1b]0;pwned\x07\x1b[31mred\xc2\x9b2J")
    assert "\x1b" not in text
    assert "\x07" not in text
    assert "\x9b" not in text
    assert diags[0].code == "control-characters"


def test_limits_and_unknown_types(tmp_path):
    with pytest.raises(InputError, match="limited"):
        parse_text("[00:01.00]x\n" * 20_001)
    with pytest.raises(InputError, match="Unsupported"):
        load_lyrics(tmp_path / "x.docx")
    empty = tmp_path / "e.lrc"
    empty.write_bytes(b"")
    assert [d.code for d in load_lyrics(empty).errors] == ["no-lyrics"]


def test_plain_text_is_untimed_not_invented():
    parsed = parse_text("one\n\n two \n", ".txt")
    assert [(c.text, c.start_ms) for c in parsed.lyrics.cues] == [("one", None), ("two", None)]


def test_srt_and_vtt_import():
    srt = "1\n00:00:01,500 --> 00:00:03,000\n<i>Hello</i>\nthere\n\n2\n00:00:05,000 --> 00:00:04,000\nbad\n"
    parsed = parse_text(srt, ".srt")
    assert parsed.lyrics.cues[0] == Cue("c0001", "Hello there", 1500, 3000, 0)
    assert parsed.lyrics.cues[1].start_ms is None
    assert codes(parsed, "error") == [("bad-time", 7)]
    vtt = parse_text("WEBVTT\n\n00:01.000 --> 00:02.000 align:start\nA &amp; B\n", ".vtt").lyrics.cues[0]
    assert (vtt.start_ms, vtt.end_ms, vtt.text) == (1000, 2000, "A & B")


def test_ass_karaoke_times_accumulate():
    ass = (
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,{\\k50}One, {\\kf25}two{\\k10}\n"
    )
    cue = parse_text(ass, ".ass").lyrics.cues[0]
    assert cue.text == "One, two"
    assert cue.words == (Word("One, ", 1000, 1500), Word("two", 1500, 1750))


def test_exports_report_what_they_lose():
    lyrics = Lyrics((Cue("a", "x y", 1000, 2000, 0, (Word("x ", 1000), Word("y", 1500)), "manual"), Cue("b", "later")))
    _, lost = export_lyrics(lyrics, "lrc")
    assert {d.code for d in lost} == {"lost-untimed", "lost-words"}
    text, lost = export_lyrics(lyrics, "elrc")
    assert text == "[00:01.000]<00:01.000>x <00:01.500>y\n[00:02.000]\n"
    srt, _ = export_lyrics(lyrics, "srt", offset_ms=500)
    assert srt == "1\n00:00:01,500 --> 00:00:02,500\nx y\n"


printable = st.characters(codec="utf-8", exclude_categories=("Cc", "Cs", "Zl", "Zp"), exclude_characters="[]<>\ufeff")
line = st.text(printable, min_size=1, max_size=30).map(lambda s: " ".join(s.split())).filter(bool)


@given(st.lists(st.tuples(st.integers(0, 5_999_999), line), min_size=1, max_size=20))
def test_round_trip_keeps_every_line_and_time(rows):
    lyrics = Lyrics(tuple(Cue(f"c{i}", t, ms, source_order=i) for i, (ms, t) in enumerate(rows)))
    text, lost = write_lrc(lyrics)
    back = parse_lrc(text)
    assert not lost
    assert not back.diagnostics
    assert [(c.start_ms, c.text) for c in back.lyrics.cues] == sorted(rows, key=lambda r: r[0])


@given(st.text(max_size=400))
def test_parser_accepts_any_text_without_crashing_and_never_goes_out_of_range(text):
    for suffix in (".lrc", ".srt", ".ass", ".txt"):
        for cue in parse_text(text, suffix).lyrics.cues:
            assert cue.start_ms is None or 0 <= cue.start_ms <= 24 * 3600 * 1000
