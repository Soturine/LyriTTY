"""SRT, WebVTT and a documented ASS subset (Dialogue text and \\k karaoke; styling and attachments are ignored)."""

from __future__ import annotations

import html
import re

from lyritty.domain.cues import MAX_TIME_MS, Cue, Diagnostic, Lyrics, Word
from lyritty.domain.timeline import Timeline
from lyritty.lyrics.lrc import ParsedLyrics

_CLOCK = re.compile(r"(?:([0-9]{1,2}):)?([0-9]{1,2}):([0-9]{2})[.,]([0-9]{1,3})")
_ARROW = re.compile(r"^\s*(\S+)\s*-->\s*(\S+)")
_TAG = re.compile(r"<[^>]*>")
_ASS_BLOCK = re.compile(r"\{([^}]*)\}")
_ASS_K = re.compile(r"\\(?:k|K|kf|ko)([0-9]+)")


def _clock(text: str) -> int | None:
    m = _CLOCK.fullmatch(text)
    if not m or int(m[2]) > 59 or int(m[3]) > 59:
        return None
    ms = (int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])) * 1000 + int(m[4].ljust(3, "0"))
    return ms if ms <= MAX_TIME_MS else None


def parse_srt_vtt(text: str) -> ParsedLyrics:
    lines = text.removeprefix("\ufeff").splitlines()
    vtt = bool(lines) and lines[0].startswith("WEBVTT")
    cues: list[Cue] = []
    diags: list[Diagnostic] = []
    i = 0
    while i < len(lines):
        m = _ARROW.match(lines[i])
        if not m:
            i += 1
            continue
        number, start, end = i + 1, _clock(m[1]), _clock(m[2])
        i += 1
        body: list[str] = []
        while i < len(lines) and lines[i].strip():
            body.append(_TAG.sub("", lines[i]).strip())
            i += 1
        content = " ".join(filter(None, body))
        if vtt:
            content = html.unescape(content)
        n = len(cues)
        if start is None or end is None or end <= start:
            diags.append(Diagnostic("error", "bad-time", "Invalid cue times.", number))
            cues.append(Cue(f"c{n + 1:04d}", content, source_order=n))
        else:
            cues.append(Cue(f"c{n + 1:04d}", content, start, end, n))
    return ParsedLyrics(Lyrics(tuple(cues)), tuple(diags))


def parse_ass(text: str) -> ParsedLyrics:
    cues: list[Cue] = []
    diags: list[Diagnostic] = []
    fields = ["layer", "start", "end", "style", "name", "marginl", "marginr", "marginv", "effect", "text"]
    in_events = False
    for number, line in enumerate(text.removeprefix("\ufeff").splitlines(), start=1):
        if line.startswith("["):
            in_events = line.strip().lower() == "[events]"
        elif in_events and line.lower().startswith("format:"):
            fields = [f.strip().lower() for f in line[7:].split(",")]
        elif in_events and line.lower().startswith("dialogue:"):
            values = dict(zip(fields, line[9:].lstrip().split(",", len(fields) - 1), strict=False))
            start, end = _clock(values.get("start", "").strip()), _clock(values.get("end", "").strip())
            if start is None or end is None or end <= start or "text" not in values:
                diags.append(Diagnostic("error", "bad-time", "Unreadable Dialogue line.", number))
                continue
            plain, words = _ass_text(values["text"], start)
            if words and (words[-1].end_ms or 0) > MAX_TIME_MS:
                words = ()
                diags.append(
                    Diagnostic("error", "bad-word-time", "Unreadable word timestamp; line timing kept.", number)
                )
            n = len(cues)
            cues.append(Cue(f"c{n + 1:04d}", plain, start, end, n, words, "source" if words else "none"))
    if cues:
        diags.append(Diagnostic("info", "ass-subset", "ASS styles, positions and attachments are ignored."))
    return ParsedLyrics(Lyrics(tuple(cues)), tuple(diags))


def _ass_text(raw: str, start: int) -> tuple[str, tuple[Word, ...]]:
    raw = raw.replace("\\N", " ").replace("\\n", " ").replace("\\h", " ")
    words: list[Word] = []
    at, last, pending = start, 0, None
    for m in _ASS_BLOCK.finditer(raw):
        if pending is not None and raw[last : m.start()]:
            words.append(Word(raw[last : m.start()], at, at + pending))
        if k := _ASS_K.search(m[1]):
            if pending is not None:
                at += pending
            pending = int(k[1]) * 10
        last = m.end()
    if pending is not None and raw[last:]:
        words.append(Word(raw[last:], at, at + pending))
    plain = _ASS_BLOCK.sub("", raw)
    if not words or "".join(w.text for w in words) != plain:
        return " ".join(plain.split()), ()
    return plain, tuple(words)


def _fmt(ms: int, sep: str) -> str:
    ms = max(0, ms)
    return f"{ms // 3_600_000:02d}:{ms // 60_000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def write_srt(timeline: Timeline) -> str:
    shown = [r for r in timeline.cues if r.cue.text and r.end_ms > 0]
    return "\n".join(
        f"{i}\n{_fmt(r.start_ms, ',')} --> {_fmt(r.end_ms, ',')}\n{_both(r.cue)}\n" for i, r in enumerate(shown, 1)
    )


def write_vtt(timeline: Timeline) -> str:
    shown = [r for r in timeline.cues if r.cue.text and r.end_ms > 0]
    return "WEBVTT\n\n" + "\n".join(
        f"{_fmt(r.start_ms, '.')} --> {_fmt(r.end_ms, '.')}\n{html.escape(_both(r.cue), quote=False)}\n" for r in shown
    )


def write_ass(timeline: Timeline) -> str:
    def clock(ms: int) -> str:
        cs = max(0, ms) // 10
        return f"{cs // 360_000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"

    head = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding\n"
        "Style: Default,Consolas,72,&H00FFFFFF,&H00808080,&H00000000,&H00000000,"
        "0,0,0,0,100,100,0,0,1,2,0,5,60,60,60,1\n"
        "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    rows = []
    for r in timeline.cues:
        if not r.cue.text or r.end_ms <= 0:
            continue
        safe = _both(r.cue).replace("{", "(").replace("}", ")").replace("\n", "\\N")
        if r.words:
            # Lengths come from rounded moments, not from rounded lengths: those errors would add up along the line.
            parts, at = [], max(0, r.start_ms) // 10
            for i, w in enumerate(r.words):
                begin, end = max(at, w.start_ms // 10), w.end_ms // 10
                if i + 1 < len(r.words):
                    end = min(end, r.words[i + 1].start_ms // 10)
                end = max(begin, end)
                if begin > at:
                    parts.append(f"{{\\k{begin - at}}}")
                parts.append(f"{{\\k{end - begin}}}" + w.text.replace("{", "(").replace("}", ")"))
                at = end
            second = f"\n{r.cue.translation}" if r.cue.translation else ""
            safe = "".join(parts) + second.replace("{", "(").replace("}", ")").replace("\n", "\\N")
        rows.append(f"Dialogue: 0,{clock(r.start_ms)},{clock(r.end_ms)},Default,,0,0,0,,{safe}")
    return head + "\n".join(rows) + "\n"


def _both(cue: Cue) -> str:
    return f"{cue.text}\n{cue.translation}" if cue.translation else cue.text
