"""The web page: its engine must answer exactly as the program does, and it must keep what it promises."""

from __future__ import annotations

import json
import random
import re
import struct
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from tools import build_site

from lyritty.domain.cues import Cue, Lyrics, Word
from lyritty.domain.theme import BUILTIN
from lyritty.domain.timeline import Timeline
from lyritty.lyrics.files import parse_text
from lyritty.lyrics.lrc import write_lrc
from lyritty.motion.evaluator import evaluate

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"

LYRICS = {
    "words": ("[00:01.000]<00:01.000>Night <00:01.500>turns <00:02.000>into <00:02.400>color<00:03.200>\n"
              "[00:04.00]Chasing every little light\n[00:07.5]\n[00:09.000]Um coração de néon acorda\n", ".lrc"),
    "messy": ("\ufeff[ti:Name]\n[offset:-250]\r\n[00:01.50][00:09.50]<00:01.50>twice <00:02.00>sung\n[00:61.00]late\n"
              "[1:2:30]colon\n[00:04.00]<00:05.00>back<00:04.00>wards\n[0x:1]odd\nno time\n[00:06.00]a <00:06.50>b\n"
              "[00:07.00]<00:07.10>one<00:07.20> two  <00:07.30>  three <00:07.90>\n\n[00:08.00]<00:99>x\n", ".lrc"),
    "srt": ("1\n00:00:01,000 --> 00:00:03,500\n<i>First</i> line\nsecond row\n\n2\n00:00:03,000 --> 00:00:05,000\n"
            "Overlaps\n\n3\n00:00:09,000 --> 00:00:08,000\nWrong\n", ".srt"),
    "vtt": ("WEBVTT\n\n00:01.000 --> 00:02.000\nYou &amp; me\n", ".vtt"),
    "plain": ("First line\n\n  Second line \nThird", ".txt"),
}  # fmt: skip


@pytest.fixture(scope="module")
def js():
    qml = pytest.importorskip("PySide6.QtQml")
    from PySide6.QtCore import QCoreApplication

    app = QCoreApplication.instance() or QCoreApplication([])
    engine = qml.QJSEngine()

    def run(code: str) -> object:
        value = engine.evaluate(code)
        assert not value.isError(), f"{value.toString()} at line {value.property('lineNumber').toInt()}"
        text = value.toString()
        return None if text == "undefined" else json.loads(text)

    run((WEB / "engine.js").read_text("utf-8") + "\nundefined")
    yield run
    del app


def as_js(cues: tuple[Cue, ...]) -> list[dict[str, object]]:
    return [
        {"id": c.id, "text": c.text, "start": c.start_ms, "end": c.end_ms, "order": c.source_order,
         "words": [{"text": w.text, "start": w.start_ms, "end": w.end_ms} for w in c.words]}
        for c in cues
    ]  # fmt: skip


@pytest.mark.parametrize("name", LYRICS)
def test_the_page_reads_lyrics_as_the_program_does(js, name):
    text, suffix = LYRICS[name]
    here = parse_text(text, suffix)
    there = js(f"JSON.stringify(Engine.read({json.dumps(text)}, {json.dumps(suffix)}))")
    assert there["cues"] == as_js(here.lyrics.cues)
    assert there["offset"] == here.offset_ms
    errors = {d.line for d in here.diagnostics if d.level == "error"}
    assert set(there["problems"]) == errors


PIECES = [
    "[00:01.00]", "[00:02.5]", "[0:3]", "[99:59.999]", "[100:00.00]", "[00:61.00]", "[1:2:30]", "[-1:00]", "[00:04.00",
    "[2x]", "<00:01.00>", "<00:02.00>", "<00:02.50>", "<00:61>", "<1:2:3>", "<-0:02>", "<0x:1>", "[offset:-250]",
    "[offset:1_0]", "[offset:+7 ]", "[offset:9999999]", "[ti:x]", "[ar : y]", "[#:z]", "Night", "turns", "ação", " ",
    "  ",
    "\t", "\u00a0", "\u200b", "\ufeff", "\x1c", "\x85", "\u2028", "\r", "\r\n", "\n", "\n", "\n", "\x0b", "\x00",
    "\x1b[2J",
    "\u0663", "[\u0660\u0660:\u0660\u0661]", "<", "]", ":", "1", "-->", "00:00:01,000 --> 00:00:02,000",
    "WEBVTT", "&amp;",
    "00:01.000 --> 00:03.5", "1:00:00.000 --> 1:00:01.000", "&lt;b&gt;", "&#233;", "&#x41;", "<i>", "</i>", "\u3000",
]  # fmt: skip


@pytest.mark.parametrize("suffix", [".lrc", ".srt", ".vtt", ".txt"])
def test_any_mixture_of_lyrics_markup_is_read_the_same_way(js, suffix):
    rng = random.Random(suffix)
    texts = ["".join(rng.choices(PIECES, k=rng.randint(1, 20))) for _ in range(500)]
    got = js(f"""JSON.stringify({json.dumps(texts)}.map((text) => {{
      const r = Engine.read(text, {json.dumps(suffix)});
      return [r.cues, r.offset, Array.from(new Set(r.problems)).sort((a, b) => a - b), Engine.write(r.cues, 40)];
    }}))""")
    for text, there in zip(texts, got, strict=True):
        here = parse_text(text, suffix)
        errors = sorted({d.line for d in here.diagnostics if d.level == "error"})
        saved = write_lrc(Lyrics(here.lyrics.cues), enhanced=True, offset_ms=40)[0]
        assert there == [as_js(here.lyrics.cues), here.offset_ms, errors, saved], ascii(text)


def test_lines_of_the_same_moment_are_saved_in_their_order(js):
    text = "[00:01.00][00:01.00]\n[00:01.00][1:2:30]1"
    saved = js(f"JSON.stringify(Engine.write(Engine.read({json.dumps(text)}, '.lrc').cues))")
    assert saved == "[00:01.000]\n[00:01.000]\n[00:01.000]1\n[01:02.300]1\n"


def random_cues(rng: random.Random) -> tuple[Cue, ...]:
    cues, at = [], 0
    for i in range(rng.randint(1, 12)):
        at += rng.choice((0, 300, 1700, 4000))
        text = rng.choice(("", "One", "We follow the signal home", "Um coração de néon acorda", "a b c d e f g"))
        words, moment = [], at + rng.choice((0, 0, 200))
        if text and rng.random() < 0.5:
            for piece in re.findall(r"\S+\s*", text):
                words.append(Word(piece, moment, moment + 150 if rng.random() < 0.3 else None))
                moment += rng.randint(150, 700)
        start = None if rng.random() < 0.1 and not words else at
        end = at + rng.randint(1, 5000) if start is not None and rng.random() < 0.3 else None
        cues.append(Cue(f"c{i + 1:04d}", text, start, end, i, tuple(words), "source" if words else "none"))
    return tuple(cues)


def test_at_every_moment_the_page_shows_what_the_program_shows(js):
    rng = random.Random(20261224)
    for case in range(60):
        cues, theme = random_cues(rng), BUILTIN[case % len(BUILTIN)]
        duration, offset, calm = rng.choice((None, 30_000)), rng.choice((0, -900, 450)), case % 7 == 0
        if case % 5 == 0:  # word times that begin before their own line
            cues = tuple(replace(c, start_ms=c.start_ms + 400, end_ms=None) if c.words else c for c in cues)
        moments = [rng.randint(-500, 34_000) for _ in range(60)]
        moments += [m for c in cues if c.start_ms is not None for m in (c.start_ms + offset, c.start_ms + offset - 1)]
        timeline = Timeline(cues, duration, offset)
        wanted = []
        for t in moments:
            s = evaluate(timeline, theme.motion, t, reduced_motion=calm)
            wanted.append([
                s.status, s.line.cue_id if s.line else None, s.line.text if s.line else "", s.visible, s.total, s.sung,
                s.word_timing != "none", s.cursor, [x.text for x in s.companions], [x.text for x in s.before],
                [x.text for x in s.after], *(round(v * 1e6) for v in (s.opacity, s.slide, s.pulse, s.glitch)),
            ])  # fmt: skip
        got = js(f"""(() => {{
          const tl = Engine.timeline({json.dumps(as_js(cues))}, {json.dumps(duration)}, {offset});
          return JSON.stringify({json.dumps(moments)}.map((t) => {{
            const s = Engine.evaluate(tl, {json.dumps(asdict(theme.motion))}, t, {json.dumps(calm)});
            return [s.status, s.id, s.text, s.visible, s.total, s.sung, s.words, s.cursor, s.also, s.before, s.after,
              ...[s.opacity, s.slide, s.pulse, s.glitch].map((v) => Math.round(v * 1e6))];
          }}));
        }})()""")
        for t, a, b in zip(moments, wanted, got, strict=True):
            a[11:], b[11:] = [], [x - y for x, y in zip(a[11:], b[11:], strict=True)]
            assert (a, max(map(abs, b[11:]), default=0) <= 1) == (b[:11], True), f"case {case}, {theme.id}, {t} ms"


def test_the_page_saves_a_file_the_program_reads_back(js):
    for name in ("words", "srt"):
        cues = parse_text(*LYRICS[name]).lyrics
        saved = js(f"JSON.stringify(Engine.write({json.dumps(as_js(cues.cues))}, 40))")
        assert saved == write_lrc(cues, enhanced=True, offset_ms=40)[0]


# -- the finished page -----------------------------------------------------------------------------------------------


#: What a browser has and Qt's script engine has not.
BROWSER = """
Array.prototype.flat = function (deep) {
  return this.reduce((out, x) => out.concat(Array.isArray(x) && deep > 0 ? x.flat(deep - 1) : [x]), []);
};
Array.prototype.flatMap = function (f) { return this.map(f).flat(1); };
var Blob = function (parts) {
  this.data = parts.flatMap((p) => (p instanceof Blob ? p.data : Array.from(p)));
  this.size = this.data.length;
};
var TextEncoder = function () { this.encode = (s) => Uint8Array.from(s, (c) => c.charCodeAt(0)); };
undefined"""

MOVIE = """
function movie(pictures, sounds, seconds) {
  const track = (kind, scale, step, times, first) => {
    const t = new Mp4.Track(kind, scale, step);
    times.forEach((at, i) => t.push({
      byteLength: 3, type: i % 60 ? "delta" : "key", timestamp: at,
      copyTo: (b) => b.set([first, i >> 8, i & 255]),
    }));
    t.close();
    return Object.assign(t, { entry: new Uint8Array(8), skip: 1024 });
  };
  const v = track("video", 30000, 1000, pictures, 7), a = track("audio", 48000, 1024, sounds, 9);
  v.order();
  return JSON.stringify(Mp4.write([v, a], seconds).data);
}
undefined"""


def boxes(data: bytes, at: int = 0, path: str = "") -> dict[str, bytes]:
    """Every box of an MP4 by its path; the second track's boxes start with trak2."""
    found: dict[str, bytes] = {}
    while at < len(data):
        size, name = struct.unpack_from(">I", data, at)[0], data[at + 4 : at + 8].decode()
        assert 8 <= size <= len(data) - at, f"{path}/{name} does not fit"
        if name == "trak" and "trak/tkhd" in found:
            name = "trak2"
        inside = data[at + 8 : at + size]
        found[name] = inside
        if name in ("moov", "trak", "trak2", "edts", "mdia", "minf", "stbl"):
            found |= {(k if name == "moov" else f"{name}/{k}"): v for k, v in boxes(inside, 0, name).items()}
        at += size
    return found


def shown_order(file: bytes, track: str, first: int) -> list[int]:
    """The time of every sample as a player reads the tables, in steps from the first moment that is shown."""
    b = {k.rsplit("/", 1)[-1]: v for k, v in boxes(file).items() if k.startswith(f"{track}/")}
    numbers = {
        k: struct.unpack(f">{len(v) // 4}I", v[: len(v) // 4 * 4]) for k, v in b.items() if k not in ("hdlr", "tkhd")
    }
    count, step = numbers["stts"][2:4]
    shifts = (
        [x for n, by in zip(numbers["ctts"][2::2], numbers["ctts"][3::2], strict=True) for x in [by] * n]
        if "ctts" in numbers
        else [0] * count
    )
    assert len(shifts) == count == numbers["stsz"][2]
    # the samples are where the tables say
    offsets, runs, k = numbers["stco"][2:], numbers["stsc"][2:], 0
    for chunk, offset in enumerate(offsets, 1):
        held = next(runs[i + 1] for i in range(len(runs) - 3, -1, -3) if runs[i] <= chunk)
        for j in range(held):
            assert file[offset + 3 * j : offset + 3 * j + 3] == bytes([first, k >> 8, k & 255])
            k += 1
    assert k == count
    times = [i * step + shift - numbers["elst"][3] for i, shift in enumerate(shifts)]
    assert all(t % step == 0 for t in times) or track == "trak2"
    return [t // step for t in times]


ORDERS = {
    "in order": lambda n: list(range(n)),
    "one late, as Firefox sends them": lambda n: [1, 3, 2, *range(4, n + 1)] if n > 3 else list(range(1, n + 1)),
    "groups of four": lambda n: sorted(range(n), key=lambda i: (i + 3) // 4 * 8 + (i % 4 != 0) * (1 + i % 4)),
}


@pytest.mark.parametrize("order", ORDERS)
@pytest.mark.parametrize("n", [1, 14, 15, 16, 200])
def test_a_video_made_in_the_page_shows_every_frame_from_the_first_moment(js, order, n):
    """Firefox numbers pictures from one: the file once began a frame late there, and players dropped the last one."""
    for code in (BROWSER, (WEB / "mp4.js").read_text("utf-8") + "\nundefined", MOVIE):
        js(code)
    numbers = ORDERS[order](n)
    assert len(set(numbers)) == n
    pictures = [round(i * 1e6 / 30) for i in numbers]
    sounds = [round(i * 1024 * 1e6 / 48000) for i in range(max(2, n * 2))]
    file = bytes(js(f"movie({pictures}, {sounds}, {n / 30})"))
    low = min(numbers)
    assert shown_order(file, "trak", 7) == [i - low for i in numbers]
    assert shown_order(file, "trak2", 9)[:2] == [-1, 0]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    build_site.build(out)
    return out


@pytest.mark.parametrize("name", ["index.html", "pt-BR/index.html"])
def test_the_page_loads_only_its_own_files(site, name):
    page = (site / name).read_text("utf-8")
    assert "$" not in page
    loaded = re.findall(r'<(?:script|img|link rel="(?:icon|stylesheet)")[^>]*?(?:src|href)="([^"]+)"', page)
    loaded += re.findall(r'data-gif="([^"]+)"', page)
    assert len(loaded) >= 10
    made_by_qt = {"studio.png", "vscode-terminal.png"}
    for target in loaded:
        assert not re.match(r"\w+:|//", target), target
        assert ((site / name).parent / target).is_file() or Path(target).name in made_by_qt, target
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', page)[1]
    assert policy.startswith("default-src 'none'")  # so the page has no way to send a song or lyrics anywhere
    assert "connect-src" not in policy
    assert "http" not in policy
    assert " style=" not in page, "the policy blocks styles written inside the page"


def test_no_script_of_the_page_talks_to_the_network():
    for script in WEB.glob("*.js"):
        code = script.read_text("utf-8")
        found = re.findall(
            r"\bfetch\(|XMLHttpRequest|WebSocket|sendBeacon|EventSource|importScripts|innerHTML|\beval\(", code
        )
        assert found == [], script.name


def test_both_languages_say_the_same_things():
    en, pt = (json.loads((WEB / f"text.{x}.json").read_text("utf-8")) for x in ("en", "pt-BR"))
    assert list(en) == list(pt)
    assert set(en["said"]) == set(pt["said"])
    for key, text in en["said"].items():
        assert set(re.findall(r"\{\w+\}", text)) == set(re.findall(r"\{\w+\}", pt["said"][key])), key
    code = (WEB / "page.js").read_text("utf-8") + (WEB / "sound.js").read_text("utf-8")
    unused = [k for k in en["said"] if f'"{k}"' not in code]
    assert unused == []
    page = (WEB / "page.html").read_text("utf-8")
    assert [k for k in en if k != "said" and f"${k}" not in page and f"${{{k}}}" not in page] == []


@pytest.mark.parametrize("theme", BUILTIN, ids=lambda t: t.id)
def test_the_page_can_be_read_in_every_look(theme):
    c = build_site.dress(theme)
    for back in (c["bg"], c["bg-end"]):
        assert build_site.contrast(c["text"], back) >= 7
        assert build_site.contrast(c["muted"], back) >= 4.5
        assert build_site.contrast(c["accent"], back) >= 3  # edges and marks, never small text
    assert build_site.contrast(c["on-accent"], c["accent"]) >= 4.5
