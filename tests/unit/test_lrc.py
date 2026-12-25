"""FR-002, FR-003, FR-004, FR-011. Expected times are written by hand from the LRC text."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from lyritty.domain.cues import Cue, Lyrics, Word
from lyritty.errors import InputError
from lyritty.lyrics.files import decode_text, export_lyrics, load_lyrics, parse_text
from lyritty.lyrics.lrc import parse_lrc, write_lrc
from tests.helpers.errors import refused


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


def test_one_broken_word_time_among_good_ones_never_shows_as_lyrics():
    parsed = parse_lrc("[00:01.00]<00:01.00>one <-0:02.00>two <00:03.00>three")
    assert (parsed.lyrics.cues[0].text, parsed.lyrics.cues[0].words) == ("one two three", ())
    assert codes(parsed, "error") == [("bad-word-time", 1)]


def test_a_number_in_brackets_after_the_time_is_part_of_the_song():
    parsed = parse_lrc("[00:01.00][2x] la la")
    assert parsed.lyrics.cues[0].text == "[2x] la la"
    assert not parsed.diagnostics


@pytest.mark.parametrize("value", ["1_000", "--5", "1e3", "\u0663", "600001", "9" * 5000])
def test_an_offset_that_is_not_plain_or_is_absurd_is_ignored_and_reported(value):
    parsed = parse_lrc(f"[offset:{value}]\n[00:01.00]a")
    assert parsed.offset_ms == 0
    assert codes(parsed, "error") == [("bad-offset", 1)]


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r", "\x0b", "\x0c", "\x85", "\u2028"])
def test_every_kind_of_line_break_separates_lines(tmp_path, end):
    file = tmp_path / "a.lrc"
    file.write_bytes(f"[00:01.00]one{end}[00:02.00]two\ufeff".encode())
    parsed = load_lyrics(file)
    assert [(c.start_ms, c.text) for c in parsed.lyrics.cues] == [(1000, "one"), (2000, "two")]
    if end == "\r\n":
        file.write_bytes(b"[00:01.00]one\r\n")
        assert not load_lyrics(file).diagnostics


def test_lines_stay_in_order_past_one_hundred_minutes():
    minute = 60_000
    lyrics = Lyrics((Cue("a", "early", 99 * minute), Cue("b", "late", 100 * minute, 100 * minute + 5, 1)))
    assert write_lrc(lyrics)[0] == "[99:00.000]early\n[100:00.000]late\n[100:00.005]\n"


def test_too_much_metadata_is_left_out_and_reported_but_the_song_loads():
    parsed = parse_lrc("\n".join(f"[k{i}:v]" for i in range(201)) + f"\n[by:{'x' * 5000}]\n[00:01.00]a")
    assert len(parsed.lyrics.metadata) == 200
    assert codes(parsed) == [("lost-metadata", 201), ("lost-metadata", 202)]


@pytest.mark.parametrize("text", ["x" * 2001, "<00:01.00>" + "x" * 401, "<00:01.00>a " * 1001])
def test_a_line_no_project_could_hold_is_refused_when_it_is_read(text):
    with refused("line-too-long"):
        parse_text("[00:01.00]" + text)


def test_a_space_between_two_word_times_belongs_to_the_line():
    """Some editors close every word: <start>word<end> <start>word<end>."""
    parsed = parse_lrc("[00:01.00]<00:01.00>one<00:01.40> <00:01.50>two<00:02.00>\n[00:03.00]<00:03.00>a<00:03.00>b")
    first, second = parsed.lyrics.cues
    assert (first.text, first.words) == ("one two", (Word("one ", 1000, 1400), Word("two", 1500, 2000)))
    assert (second.text, second.words) == ("ab", (Word("a", 3000), Word("b", 3000)))
    assert not parsed.diagnostics


def test_line_times_stop_at_a_day():
    parsed = parse_lrc("[999:59.99]long\n[00:60.00]no\n[00:59.99]yes")
    assert [(c.text, c.start_ms) for c in parsed.lyrics.cues] == [("long", 59_999_990), ("no", None), ("yes", 59_990)]


def test_repeated_enhanced_line_shifts_words():
    cues = parse_lrc("[00:01.00][00:11.00]<00:01.00>a <00:01.40>b<00:01.90>").lyrics.cues
    assert [(w.start_ms, w.end_ms) for w in cues[1].words] == [(11_000, None), (11_400, 11_900)]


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


@pytest.mark.parametrize(
    ("written", "ms"),
    [
        ("01:02:03,004", 3_723_004),
        ("00:00:59,5", 59_500),
        ("23:59:59.999", 86_399_999),
        ("24:00:00,000", 86_400_000),
        ("24:00:00,001", None),
        ("00:59:59,000", 3_599_000),
        ("00:60:00,000", None),
        ("00:00:60,000", None),
    ],
)
def test_subtitle_clock(written, ms):
    cue = parse_text(f"1\n00:00:00,000 --> {written}\nx\n", ".srt").lyrics.cues[0]
    assert (cue.text, cue.end_ms) == ("x", ms)
    assert cue.start_ms == (None if ms is None else 0)


def test_a_bad_subtitle_does_not_take_the_next_ones_with_it():
    one, same, two = "00:00:01.000 --> 00:00:02.000", "00:00:03.000 --> 00:00:03.000", "00:00:04.000 --> 00:00:05.000"
    wanted = [("one", 1000, 2000), ("same", None, None), ("two", 4000, 5000)]
    srt = parse_text(f"\ufeff1\n{one}\none\n\n2\n{same}\nsame\n\n3\n{two}\ntwo\n", ".srt")
    assert [(c.text, c.start_ms, c.end_ms) for c in srt.lyrics.cues] == wanted
    assert [(c.id, c.source_order) for c in srt.lyrics.cues] == [("c0001", 0), ("c0002", 1), ("c0003", 2)]
    assert codes(srt) == [("bad-time", 6)]
    rows = "".join(
        f"dialogue: {x.replace(' --> ', ',')},{text}, too\n" for x, text in ((one, "one"), (same, "same"), (two, "two"))
    )
    ass = parse_text(f"\ufeff[Script Info]\n{rows}[events]\nFORMAT: Start, End, Text\n{rows}[Fonts]\n{rows}", ".ass")
    assert [(c.text, c.start_ms, c.end_ms) for c in ass.lyrics.cues] == [
        ("one, too", 1000, 2000),
        ("two, too", 4000, 5000),
    ]
    assert [(c.id, c.source_order) for c in ass.lyrics.cues] == [("c0001", 0), ("c0002", 1)]
    assert codes(ass, "error") == [("bad-time", 8)]


def test_ass_karaoke_times_accumulate():
    ass = (
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        "Dialogue: 0,0:00:01.00,0:00:03.00,Default,,0,0,0,,{\\k50}One, {\\kf25}two{\\k10}\n"
    )
    cue = parse_text(ass, ".ass").lyrics.cues[0]
    assert cue.text == "One, two"
    assert cue.words == (Word("One, ", 1000, 1500), Word("two", 1500, 1750))


def test_absurd_karaoke_lengths_keep_the_line_and_drop_the_word_times():
    parsed = parse_text("[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,D,,0,0,0,,{\\k9999999999}a{\\k5}b\n", ".ass")
    assert (parsed.lyrics.cues[0].text, parsed.lyrics.cues[0].words) == ("ab", ())
    assert [d.code for d in parsed.errors] == ["bad-word-time"]


def test_karaoke_does_not_drift_and_keeps_the_second_line():
    """Each length is cut to hundredths of a second. The cuts must not add up: 60 words once came out 0.3 s early."""
    words = tuple(Word(f"w{i} ", 1005 + i * 155, 1005 + i * 155 + 155) for i in range(60))
    cue = Cue("a", "".join(w.text for w in words), 1005, 20_000, 0, words, "source", 0, "segunda {linha}")
    text, lost = export_lyrics(Lyrics((cue,)), "ass")
    assert not lost
    assert text.endswith("\\Nsegunda (linha)\n")
    back = parse_text(text, ".ass").lyrics.cues[0].words
    assert [abs(a.start_ms - b.start_ms) < 10 for a, b in zip(words, back, strict=True)] == [True] * 60


def test_karaoke_survives_overlapping_words_and_a_start_before_the_music():
    words = (Word("a ", 0, 900), Word("b ", 500, 600), Word("c", 1000))
    text, _ = export_lyrics(Lyrics((Cue("a", "a b c", 0, 2000, 0, words, "source"),)), "ass", offset_ms=-300)
    assert text.splitlines()[-1].endswith(",,{\\k20}a {\\k10}b {\\k40}{\\k100}c")


def test_exports_report_what_they_lose():
    lyrics = Lyrics((Cue("a", "x y", 1000, 2000, 0, (Word("x ", 1000), Word("y", 1500)), "manual"), Cue("b", "later")))
    _, lost = export_lyrics(lyrics, "lrc")
    assert {d.code for d in lost} == {"lost-untimed", "lost-words"}
    text, lost = export_lyrics(lyrics, "elrc")
    assert text == "[00:01.000]<00:01.000>x <00:01.500>y\n[00:02.000]\n"
    srt, _ = export_lyrics(lyrics, "srt", offset_ms=500)
    assert srt == "1\n00:00:01,500 --> 00:00:02,500\nx y\n"


def test_subtitle_exports_word_for_word():
    """The second line, the characters HTML reserves, hours, both offsets, and lines that end before the music."""
    lyrics = Lyrics(
        (
            Cue("a", "gone", 0, 500),
            Cue("b", "Q & A <3", 3_600_000, 3_601_500, 1, offset_ms=100, translation="P e R"),
            Cue("c", "", 3_602_000, 3_603_000, 2),
        )
    )
    vtt, lost = export_lyrics(lyrics, "vtt", offset_ms=-600)
    assert (vtt, lost) == ("WEBVTT\n\n00:59:59.500 --> 01:00:01.000\nQ &amp; A &lt;3\nP e R\n", [])
    more = Lyrics((*lyrics.cues, Cue("d", "last\nrow {x}", 3_604_000, 3_605_000, 3)))
    ass, _ = export_lyrics(more, "ass", offset_ms=-600)
    assert [
        row.split(",", 9)[1:3] + row.split(",,")[-1:] for row in ass.splitlines() if row.startswith("Dialogue")
    ] == [
        ["0:59:59.50", "1:00:01.00", "Q & A <3\\NP e R"],
        ["1:00:03.40", "1:00:04.40", "last\\Nrow (x)"],
    ]
    srt, _ = export_lyrics(lyrics, "srt", offset_ms=-600)
    assert srt == "1\n00:59:59,500 --> 01:00:01,000\nQ & A <3\nP e R\n"


def test_lrc_export_applies_both_offsets_to_lines_words_and_ends():
    words = (Word("one ", 10_000, 10_400), Word("two", 10_500, 10_900))
    song = Lyrics(
        (
            Cue("a", "one two", 10_000, 12_000, 0, words, "manual", 50),
            Cue("b", "next", 12_000, 13_000, 1, offset_ms=50),
        )
    )
    text, lost = export_lyrics(song, "elrc", offset_ms=1000)
    assert text == "[00:11.050]<00:11.050>one <00:11.550>two<00:11.950>\n[00:13.050]next\n[00:14.050]\n"
    assert lost == []
    assert export_lyrics(song, "lrc")[0] == "[00:10.050]one two\n[00:12.050]next\n[00:13.050]\n"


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
