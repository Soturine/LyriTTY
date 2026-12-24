"""Opens whatever the user points at (audio, lyrics or project) as one consistent working set."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from lyritty.audio import decode
from lyritty.audio.analysis import Analysis, analyze_cached
from lyritty.audio.decode import Audio
from lyritty.audio.output import Output, SilentOutput, SoundDeviceOutput, silence
from lyritty.audio.player import Player
from lyritty.domain.cues import Diagnostic
from lyritty.domain.project import Project
from lyritty.errors import DependencyError, InputError
from lyritty.lyrics.files import IMPORT_SUFFIXES, load_lyrics
from lyritty.lyrics.lrc import ParsedLyrics
from lyritty.storage import projects

SIDECARS = (".elrc", ".lrc", ".srt", ".vtt", ".ass", ".ssa", ".txt")  # best first
SILENT_TAIL_MS = 3000


@dataclass(slots=True)
class Workspace:
    project: Project
    project_file: Path | None = None
    audio: Audio | None = None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    _analysis: Analysis | None = None

    @property
    def title(self) -> str:
        return " - ".join(filter(None, (self.project.artist, self.project.title))) or "LyriTTY"

    @property
    def duration_ms(self) -> int:
        """Audio length, or for silent work the end of the last line plus a short tail."""
        if self.audio is not None:
            return self.audio.duration_ms
        if self.project.duration_ms:
            return self.project.duration_ms
        cues = self.project.timeline().cues
        return max((c.end_ms for c in cues), default=27_000) + SILENT_TAIL_MS

    def analysis(self) -> Analysis | None:
        if self._analysis is None and self.audio is not None:
            self._analysis = analyze_cached(self.audio, self.project.media.sha256 if self.project.media else "")
        return self._analysis

    def attach_audio(self, path: Path) -> bool:
        """Decode and reference an audio file. False when its content differs from what the lyrics were timed to."""
        audio = decode.decode(path)
        self.project, same = projects.relink(self.project, path, audio.duration_ms, self.project_file)
        self.audio, self._analysis = audio, None
        self.diagnostics = [d for d in self.diagnostics if d.code not in ("media-missing", "media-unreadable")]
        return same

    def attach_lyrics(self, path: Path) -> None:
        self.use_lyrics(load_lyrics(path))

    def use_lyrics(self, parsed: ParsedLyrics) -> None:
        meta = {k.lower(): v for k, v in parsed.lyrics.metadata}
        self.project = replace(
            self.project,
            lyrics=parsed.lyrics,
            global_offset_ms=parsed.offset_ms,
            title=(meta.get("ti") or self.project.title)[:200],
            artist=(meta.get("ar") or self.project.artist)[:200],
        )
        self.diagnostics += parsed.diagnostics
        length = meta.get("length", "")
        if self.audio is not None and (m := re.fullmatch(r"\s*(\d{1,3}):(\d{2})(?:\.\d+)?\s*", length)):
            stated = (int(m[1]) * 60 + int(m[2])) * 1000
            if abs(stated - self.audio.duration_ms) > 3000:
                self.diagnostics.append(
                    Diagnostic(
                        "warning",
                        "duration-mismatch",
                        "These lyrics were timed for a recording of a different length; check the version.",
                    )
                )


def open_path(target: Path, lyrics: Path | None = None) -> Workspace:
    name = target.name.lower()
    if name.endswith(projects.BUNDLE_SUFFIX):
        raise InputError("bundle-open", "Unpack this bundle first.", "lyritty project unbundle FILE FOLDER")
    if name.endswith(".json"):
        ws = open_project(target)
        if lyrics is not None:
            ws.attach_lyrics(lyrics)
        return ws
    if target.suffix.lower() in IMPORT_SUFFIXES:
        if lyrics is not None:
            raise InputError("two-lyrics", "Two lyric files were given; the first argument should be the audio.")
        ws = Workspace(Project(title=target.stem[:200]))
        ws.attach_lyrics(target)
        return ws
    ws = Workspace(Project(title=target.stem[:200]))
    ws.attach_audio(target)
    source = lyrics or next((p for s in SIDECARS if (p := target.with_suffix(s)).is_file()), None)
    if source is not None:
        ws.attach_lyrics(source)
    return ws


def open_project(path: Path) -> Workspace:
    loaded = projects.load(path)
    ws = Workspace(loaded.project, path)
    if loaded.migrated_from:
        ws.diagnostics.append(Diagnostic("info", "migrated", f"Converted from project format {loaded.migrated_from}."))
    audio = projects.media_path(loaded.project, path)
    if audio is None:
        return ws
    if not audio.is_file():
        ws.diagnostics.append(Diagnostic("warning", "media-missing", "The audio file was not found. Relink it."))
        return ws
    expected = loaded.project.media.sha256 if loaded.project.media else ""
    try:
        same = ws.attach_audio(audio)
    except (InputError, DependencyError) as exc:
        ws.diagnostics.append(Diagnostic("error", "media-unreadable", exc.message))
        return ws
    if expected and not same:
        ws.diagnostics.append(
            Diagnostic(
                "warning", "media-changed", "The audio file changed since these lyrics were timed; check the sync."
            )
        )
    return ws


def make_player(ws: Workspace, *, silent: bool = False, latency_ms: int = 0) -> Player:
    """A player for this workspace. Without audio it is an explicitly silent clock, never a fake playback."""
    if ws.audio is None or silent:
        pcm = silence(ws.duration_ms) if ws.audio is None else ws.audio.pcm
        return Player(pcm, SilentOutput())
    output: Output = SoundDeviceOutput()
    player = Player(ws.audio.pcm, output)
    player.latency_ms = latency_ms
    return player


def background_path(ws: Workspace) -> Path | None:
    """The project's background picture, resolved like the audio: only read, never from a network path."""
    raw = ws.project.render.background
    if not raw:
        return None
    if raw.startswith(("\\\\", "//")):
        raise InputError("media-network-path", "Pictures on a network path must be chosen again.")
    p = Path(raw)
    p = p if p.is_absolute() or ws.project_file is None else ws.project_file.parent / p
    if not p.is_file():
        raise InputError("background-missing", "The background picture was not found.")
    return p
