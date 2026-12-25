"""LRC and enhanced (word-timed, "A2") LRC.

Reading is tolerant and reports every problem with its line number; nothing is dropped silently.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from lyritty.domain.cues import MAX_TIME_MS, Cue, Diagnostic, Lyrics, Word

_TIME = r"([0-9]{1,3}):([0-9]{1,2})(?:([.:])([0-9]{1,3}))?"
_LINE_TAG = re.compile(r"\s*\[" + _TIME + r"\]")
_WORD_TAG = re.compile(r"<" + _TIME + r">")
_WORD_LIKE = re.compile(r"<[-+]?[0-9]+:[^<>]{0,16}>")
_META = re.compile(r"\s*\[([A-Za-z#][A-Za-z0-9_#-]*)\s*:(.*)\]\s*$")
_TIME_LIKE = re.compile(r"\s*\[\s*[-+]?[0-9][^\]]*\]?")
#: After a good time only something with a colon is a broken time; "[2x] la la" is part of the song.
_NEXT_TIME_LIKE = re.compile(r"\s*\[\s*[-+]?[0-9][^\]:]*:[^\]]*\]?")
_OFFSET = re.compile(r"[-+]?[0-9]{1,9}")
MAX_OFFSET_MS = 600_000
MAX_METADATA = 200
MAX_METADATA_TEXT = 4000


@dataclass(frozen=True, slots=True)
class ParsedLyrics:
    lyrics: Lyrics
    diagnostics: tuple[Diagnostic, ...] = ()
    #: Delay in LyriTTY's convention: positive shows lines later. LRC's own [offset:] has the opposite sign.
    offset_ms: int = 0

    @property
    def errors(self) -> tuple[Diagnostic, ...]:
        return tuple(d for d in self.diagnostics if d.level == "error")


def _ms(minutes: str, seconds: str, fraction: str | None) -> int | None:
    """Milliseconds, or None when the value is not a valid clock time."""
    if int(seconds) >= 60:
        return None
    value = int(minutes) * 60_000 + int(seconds) * 1000
    if fraction:
        value += int(fraction.ljust(3, "0"))
    return value if value <= MAX_TIME_MS else None


def _words(body: str, line: int, diags: list[Diagnostic]) -> tuple[str, tuple[Word, ...]]:
    """Split `<mm:ss.xx>word` markup. Returns plain text and words; bad word markup degrades to line timing."""
    marks = list(_WORD_TAG.finditer(body))
    if not marks:
        if _WORD_LIKE.search(body):
            diags.append(Diagnostic("error", "bad-word-time", "Unreadable word timestamp; line timing kept.", line))
            return _WORD_LIKE.sub("", body).strip(), ()
        return body.strip(), ()
    plain = _WORD_LIKE.sub("", body)
    if _WORD_LIKE.search(_WORD_TAG.sub("", body)):  # good and broken times on one line
        diags.append(Diagnostic("error", "bad-word-time", "Unreadable word timestamp; line timing kept.", line))
        return " ".join(plain.split()), ()
    times: list[int] = []
    for m in marks:
        t = _ms(m[1], m[2], m[4])
        if t is None or (times and t < times[-1]):
            diags.append(
                Diagnostic(
                    "error",
                    "bad-word-time",
                    "Word timestamps must be valid and never go backwards; line timing kept.",
                    line,
                )
            )
            return " ".join(plain.split()), ()
        times.append(t)
    chunks = [body[: marks[0].start()]]
    chunks += [body[m.end() : marks[i + 1].start() if i + 1 < len(marks) else len(body)] for i, m in enumerate(marks)]
    if chunks[0].strip():
        diags.append(Diagnostic("error", "untimed-prefix", "Text before the first word timestamp has no time.", line))
        return " ".join(plain.split()), ()
    words: list[Word] = []
    for i, (t, chunk) in enumerate(zip(times, chunks[1:], strict=True)):
        if not chunk.strip():
            if words and words[-1].end_ms is None:  # a bare tag closes the previous word
                words[-1] = Word(words[-1].text, words[-1].start_ms, t)
            continue
        text = re.sub(r"\s+", " ", chunk)
        if not words:
            text = text.lstrip()
        elif not words[-1].text.endswith(" ") and body[marks[i].start() - 1 : marks[i].start()].isspace():
            words[-1] = Word(words[-1].text + " ", words[-1].start_ms, words[-1].end_ms)
        if words and words[-1].text.endswith(" "):
            text = text.lstrip()
        words.append(Word(text, t))
    if not words:
        return "", ()
    words[-1] = Word(words[-1].text.rstrip(), words[-1].start_ms, words[-1].end_ms)
    return "".join(w.text for w in words), tuple(words)


def parse_lrc(text: str) -> ParsedLyrics:
    cues: list[Cue] = []
    meta: list[tuple[str, str]] = []
    diags: list[Diagnostic] = []
    offset = 0

    def add(body: str, start: int | None, words: tuple[Word, ...] = ()) -> None:
        n = len(cues)
        cues.append(
            Cue(f"c{n + 1:04d}", body, start, source_order=n, words=words, word_timing="source" if words else "none")
        )

    for number, raw in enumerate(text.removeprefix("\ufeff").splitlines(), start=1):
        if not raw.strip():
            continue
        times: list[int] = []
        pos, bad = 0, False
        while m := _LINE_TAG.match(raw, pos):
            t = _ms(m[1], m[2], m[4])
            if t is None:
                bad = True
                diags.append(Diagnostic("error", "bad-time", f"Invalid timestamp {m[0].strip()}.", number))
            else:
                times.append(t)
                if m[3] == ":":
                    diags.append(Diagnostic("info", "colon-fraction", "Read [mm:ss:xx] as hundredths.", number))
            pos = m.end()
        rest = raw[pos:]
        if pos == 0:
            if m := _META.match(raw):
                key, value = m[1], m[2].strip()
                if key.lower() == "offset":
                    if _OFFSET.fullmatch(value) and abs(int(value)) <= MAX_OFFSET_MS:
                        offset = -int(value)
                    else:
                        diags.append(
                            Diagnostic(
                                "error",
                                "bad-offset",
                                "Offset must be whole milliseconds, at most ten minutes; it was ignored.",
                                number,
                            )
                        )
                elif len(meta) < MAX_METADATA and len(key) + len(value) <= MAX_METADATA_TEXT:
                    meta.append((key, value))
                else:
                    diags.append(
                        Diagnostic("warning", "lost-metadata", "Too much extra information; tag left out.", number)
                    )
                continue
            if m := _TIME_LIKE.match(raw):
                diags.append(Diagnostic("error", "bad-time", f"Invalid timestamp {m[0].strip()[:24]}.", number))
                add(raw[m.end() :].strip(), None)
                continue
            diags.append(Diagnostic("warning", "untimed-line", "This line has no timestamp.", number))
            add(rest.strip(), None)
            continue
        if m := _NEXT_TIME_LIKE.match(rest):
            bad = True
            diags.append(Diagnostic("error", "bad-time", f"Invalid timestamp {m[0].strip()[:24]}.", number))
            rest = rest[m.end() :]
        body, words = _words(rest, number, diags)
        if not times and bad:
            add(body, None)
        if words and len(times) > 1:
            diags.append(
                Diagnostic("info", "words-shifted", "Word times repeat relative to each line timestamp.", number)
            )
        for t in times:
            shift = t - times[0]
            last = max((w.end_ms or w.start_ms for w in words), default=0) + shift
            if words and last <= MAX_TIME_MS and words[0].start_ms + shift >= 0:
                add(
                    body,
                    t,
                    tuple(
                        Word(w.text, w.start_ms + shift, None if w.end_ms is None else w.end_ms + shift) for w in words
                    ),
                )
            else:
                add(body, t)
    return ParsedLyrics(Lyrics(tuple(cues), tuple(meta)), tuple(diags), offset)


def _stamp(ms: int, brackets: str) -> str:
    ms = max(0, ms)
    return f"{brackets[0]}{ms // 60_000:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}{brackets[1]}"


def write_lrc(lyrics: Lyrics, *, enhanced: bool = False, offset_ms: int = 0) -> tuple[str, list[Diagnostic]]:
    """Serialize timed lines. Offsets are baked into the times. Reports what the format cannot carry."""
    lost: list[Diagnostic] = []
    out = [f"[{k}:{v}]" for k, v in lyrics.metadata]
    timed = [(c.start_ms + offset_ms + c.offset_ms, c.source_order, c) for c in lyrics.cues if c.start_ms is not None]
    timed.sort(key=lambda x: x[:2])
    starts = {t for t, _, _ in timed}
    if len(timed) < len(lyrics.cues):
        lost.append(
            Diagnostic(
                "warning", "lost-untimed", f"{len(lyrics.cues) - len(timed)} line(s) without time were not written."
            )
        )
    clears: set[int] = set()
    lines: list[tuple[int, str]] = []
    for t, _, cue in timed:
        shift = offset_ms + cue.offset_ms
        if t < 0:
            lost.append(Diagnostic("warning", "clamped-start", "A negative start was written as zero.", cue_id=cue.id))
        body = cue.text.replace("\n", " ")
        if enhanced and cue.words:
            body = "".join(_stamp(w.start_ms + shift, "<>") + w.text for w in cue.words)
            if cue.words[-1].end_ms is not None:
                body += _stamp(cue.words[-1].end_ms + shift, "<>")
        lines.append((t, _stamp(t, "[]") + body))
        if cue.end_ms is not None and cue.end_ms + shift not in starts:
            clears.add(cue.end_ms + shift)
    if not enhanced and any(c.words for _, _, c in timed):
        lost.append(
            Diagnostic("warning", "lost-words", "Plain LRC has no word times; export enhanced LRC to keep them.")
        )
    if any(c.translation for c in lyrics.cues):
        lost.append(Diagnostic("warning", "lost-translation", "LRC cannot carry the second text line."))
    # an explicit end is written as an empty line, which is how LRC players clear the screen
    lines += [(t, _stamp(t, "[]")) for t in sorted(clears)]
    lines.sort(key=lambda x: max(0, x[0]))
    return "\n".join(out + [text for _, text in lines]) + "\n", lost


def lines_to_lyrics(lines: Iterable[str]) -> Lyrics:
    """Plain text: every non-empty line becomes a cue waiting for manual timing."""
    texts = [s.strip() for s in lines if s.strip()]
    return Lyrics(tuple(Cue(f"c{i + 1:04d}", t, source_order=i) for i, t in enumerate(texts)))
