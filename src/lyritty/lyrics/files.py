"""Load and export lyric files: encoding, limits and format detection live here."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from lyritty.domain.codec import plain
from lyritty.domain.cues import Diagnostic, Lyrics, check_length
from lyritty.domain.timeline import Timeline
from lyritty.errors import InputError
from lyritty.lyrics.lrc import ParsedLyrics, lines_to_lyrics, parse_lrc, write_lrc
from lyritty.lyrics.subtitles import parse_ass, parse_srt_vtt, write_ass, write_srt, write_vtt

MAX_BYTES = 4 * 1024 * 1024
MAX_CUES = 20_000
IMPORT_SUFFIXES = (".lrc", ".elrc", ".txt", ".srt", ".vtt", ".ass", ".ssa")
EXPORT_FORMATS = ("lrc", "elrc", "srt", "vtt", "ass", "txt")
_ANY_TIME_TAG = re.compile(r"^\s*\[[0-9]{1,3}:[0-9]{1,2}", re.M)
_LINE_END = re.compile(r"\r\n|[\r\x0b\x0c\x85\u2028\u2029]")  # a break inside a paragraph, copied from Word, is \x0b


def clean(text: str) -> str:
    """Every kind of line end becomes a line end; other controls and invisible byte order marks go away."""
    return plain(_LINE_END.sub("\n", text).replace("\ufeff", ""))


def decode_text(data: bytes) -> tuple[str, list[Diagnostic]]:
    if len(data) > MAX_BYTES:
        raise InputError("lyrics-too-large", f"Lyric files are limited to {MAX_BYTES // 1024 // 1024} MB.")
    diags: list[Diagnostic] = []
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = data.decode("utf-16", errors="replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
            diags.append(Diagnostic("warning", "encoding-guess", "Not UTF-8; read as Windows-1252. Check accents."))
    text = _LINE_END.sub("\n", text.removeprefix("\ufeff"))
    kept = clean(text)
    if kept != text:
        diags.append(Diagnostic("warning", "control-characters", "Control characters were removed."))
    return kept, diags


def parse_text(text: str, suffix: str = ".lrc") -> ParsedLyrics:
    suffix, text = suffix.lower(), clean(text)
    if suffix in (".srt", ".vtt"):
        parsed = parse_srt_vtt(text)
    elif suffix in (".ass", ".ssa"):
        parsed = parse_ass(text)
    elif suffix in (".lrc", ".elrc") or _ANY_TIME_TAG.search(text):
        parsed = parse_lrc(text)
    else:
        parsed = ParsedLyrics(lines_to_lyrics(text.splitlines()))
    if len(parsed.lyrics.cues) > MAX_CUES:
        raise InputError("too-many-cues", f"Lyrics are limited to {MAX_CUES} lines.")
    for cue in parsed.lyrics.cues:
        check_length(cue)
    return parsed


def load_lyrics(path: Path) -> ParsedLyrics:
    if path.suffix.lower() not in IMPORT_SUFFIXES:
        raise InputError(
            "lyrics-format",
            f"Unsupported lyric file type '{path.suffix}'.",
            "Use: " + ", ".join(IMPORT_SUFFIXES),
        )
    try:
        if path.stat().st_size > MAX_BYTES:
            raise InputError("lyrics-too-large", f"Lyric files are limited to {MAX_BYTES // 1024 // 1024} MB.")
        data = path.read_bytes()
    except OSError as exc:
        raise InputError("lyrics-unreadable", f"Cannot read lyrics: {exc.strerror or exc}") from exc
    text, diags = decode_text(data)
    parsed = parse_text(text, path.suffix)
    if not parsed.lyrics.cues:
        diags.append(Diagnostic("error", "no-lyrics", "No lyric lines were found in this file."))
    return replace(parsed, diagnostics=(*diags, *parsed.diagnostics))


def export_lyrics(
    lyrics: Lyrics, fmt: str, *, duration_ms: int | None = None, offset_ms: int = 0
) -> tuple[str, list[Diagnostic]]:
    """Text in the requested format plus a list of anything that format could not keep."""
    if fmt in ("lrc", "elrc"):
        return write_lrc(lyrics, enhanced=fmt == "elrc", offset_ms=offset_ms)
    if fmt == "txt":
        return "\n".join(c.text for c in lyrics.cues if c.text) + "\n", [
            Diagnostic("info", "lost-timing", "Plain text has no timing.")
        ]
    if fmt not in EXPORT_FORMATS:
        raise InputError("lyrics-format", f"Unknown lyric format '{fmt}'.", "Use: " + ", ".join(EXPORT_FORMATS))
    timeline = Timeline(lyrics.cues, duration_ms, offset_ms)
    lost: list[Diagnostic] = []
    if timeline.untimed:
        lost.append(
            Diagnostic("warning", "lost-untimed", f"{len(timeline.untimed)} line(s) without time were not written.")
        )
    if fmt != "ass" and any(r.words for r in timeline.cues):
        lost.append(Diagnostic("warning", "lost-words", f"{fmt.upper()} export does not carry word times."))
    writer = {"srt": write_srt, "vtt": write_vtt, "ass": write_ass}[fmt]
    return writer(timeline), lost
