"""The open piece: workspace, undo history, player and selection behind one set of signals."""

from __future__ import annotations

import contextlib
import traceback
from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from lyritty import settings as prefs
from lyritty.audio.output import SilentOutput
from lyritty.audio.player import Player
from lyritty.domain.editing import History
from lyritty.domain.project import Project
from lyritty.domain.timeline import Timeline
from lyritty.errors import DependencyError, LyrittyError
from lyritty.storage import projects
from lyritty.storage.files import config_dir
from lyritty.workspace import Workspace, make_player

AUTOSAVE_MS = 15_000


def untitled_path() -> Path:
    """Where work that was never saved is autosaved."""
    return config_dir() / f"untitled{projects.SUFFIX}"


class Task(QThread):
    """Runs one function off the interface thread and reports back on it."""

    done = Signal(object)
    failed = Signal(object)

    def __init__(self, work: Callable[[], Any], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._work = work

    def run(self) -> None:
        try:
            result = self._work()
        except LyrittyError as exc:
            self.failed.emit(exc)
        except Exception as exc:
            traceback.print_exc()
            self.failed.emit(LyrittyError("internal", f"Internal error ({type(exc).__name__})."))
        else:
            self.done.emit(result)


class Document(QObject):
    #: The project changed (edit, undo, save or a newly opened file).
    changed = Signal()
    #: Another file is open: views should reset zoom and scroll.
    opened = Signal()
    selection_changed = Signal()
    #: The excerpt (in/out) changed.
    range_changed = Signal()
    #: No sound device could be opened; playback continues as a silent clock.
    went_silent = Signal(object)
    #: An edit was not made; carries the reason.
    refused = Signal(object)

    def __init__(self, workspace: Workspace, settings: prefs.Settings) -> None:
        super().__init__()
        self.settings = settings
        self.workspace = workspace
        self.history = History(workspace.project)
        self.history.listeners.append(self._on_history)
        self.selection: tuple[str, ...] = ()
        self.range_ms: tuple[int, int] | None = None
        self.timeline: Timeline = workspace.project.timeline()
        self.player: Player = make_player(workspace, latency_ms=settings.latency_ms)
        self._unsaved_media = False
        self._autosave = QTimer(self)
        self._autosave.setInterval(AUTOSAVE_MS)
        self._autosave.timeout.connect(self.autosave)
        self._autosave.start()

    @property
    def project(self) -> Project:
        return self.history.project

    @property
    def dirty(self) -> bool:
        return self.history.dirty or self._unsaved_media

    def open(self, workspace: Workspace) -> None:
        self.player.close()
        self.workspace = workspace
        self.selection, self.range_ms, self._unsaved_media = (), None, False
        self.player = make_player(workspace, latency_ms=self.settings.latency_ms)
        self.history.reset(workspace.project)
        self.opened.emit()
        self.selection_changed.emit()
        self.range_changed.emit()

    def attach_audio(self, loaded: Workspace) -> None:
        """Take the audio decoded in `loaded`, keeping the lyrics, the edits and the undo history of this piece."""
        media = loaded.project.media
        self.workspace.audio, self.workspace._analysis = loaded.audio, loaded.analysis()
        at = self.player.position_ms()
        self.player.close()
        self._unsaved_media = True
        self.history.rewrite(lambda p: replace(p, media=media))
        self.player = make_player(self.workspace, latency_ms=self.settings.latency_ms)
        self.player.seek(at)
        self.set_range(None, None)
        self.changed.emit()

    def reload_player(self) -> None:
        """Start again on the same spot, for example when a piece without audio became longer."""
        at = self.player.position_ms()
        self.player.close()
        self.player = make_player(self.workspace, latency_ms=self.settings.latency_ms)
        self.player.seek(at)

    def apply(self, project: Project, label: str, merge_key: str = "") -> None:
        self.history.apply(project, label, merge_key)

    def _on_history(self) -> None:
        self.workspace.project = self.history.project
        self.timeline = self.history.project.timeline()
        silent, playing = self.workspace.audio is None, self.player.state == "playing"
        if silent and not playing and self.workspace.duration_ms != self.player.duration_ms:
            self.reload_player()
        known = {c.id for c in self.project.lyrics.cues}
        kept = tuple(i for i in self.selection if i in known)
        if kept != self.selection:
            self.selection = kept
            self.selection_changed.emit()
        self.changed.emit()

    def select(self, cue_ids: Iterable[str]) -> None:
        chosen = tuple(cue_ids)
        if chosen != self.selection:
            self.selection = chosen
            self.selection_changed.emit()

    def set_range(self, start: int | None, end: int | None) -> None:
        if start is None or end is None or end - start < 100:
            self.range_ms = None
            self.player.set_loop(None)
        else:
            self.range_ms = (max(0, start), min(max(end, 100), self.player.duration_ms))
            if self.player.loop_ms is not None:
                self.player.set_loop(*self.range_ms)
        self.range_changed.emit()

    def play_pause(self) -> None:
        if self.player.state == "playing":
            self.player.pause()
            return
        try:
            self.player.play()
        except DependencyError as exc:
            at = self.player.position_ms()
            pcm = self.workspace.audio.pcm if self.workspace.audio else None
            self.player.close()
            self.player = Player(pcm, SilentOutput()) if pcm is not None else make_player(self.workspace)
            self.player.seek(at)
            self.player.play()
            self.went_silent.emit(exc)

    def save(self, path: Path) -> None:
        stale = self._autosave_target()
        old = self.workspace.project_file
        projects.save(self.project, path, base=old)
        self.workspace.project_file = path
        self._unsaved_media = False
        self.history.rewrite(lambda p: projects.rebase(p, old, path))
        self.history.mark_saved()
        projects.autosave_path(stale).unlink(missing_ok=True)

    def _autosave_target(self) -> Path:
        return self.workspace.project_file or untitled_path()

    def autosave(self) -> None:
        if self.dirty:
            with contextlib.suppress(LyrittyError):
                projects.autosave(self.project, self._autosave_target())

    def discard_autosave(self) -> None:
        with contextlib.suppress(OSError):
            projects.autosave_path(self._autosave_target()).unlink(missing_ok=True)

    def close(self) -> None:
        self._autosave.stop()
        self.player.close()
