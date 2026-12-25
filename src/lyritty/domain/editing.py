"""Pure edits on a project, and the undo history shared by the CLI, the terminal and the studio."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

from lyritty.domain.cues import MAX_TIME_MS, Cue, Word, check_length
from lyritty.domain.project import MAX_CLIPS, MAX_MARKERS, Clip, Marker, Project, fresh_id
from lyritty.errors import InputError
from lyritty.motion import graphemes


def _clamp(ms: int) -> int:
    return min(MAX_TIME_MS, max(0, ms))


def _put(project: Project, cue: Cue) -> Project:
    i = project.lyrics.index(cue.id)
    cues = project.lyrics.cues
    check_length(cue)
    return project.with_cues((*cues[:i], cue, *cues[i + 1 :]))


def _renumber(cues: Iterable[Cue]) -> tuple[Cue, ...]:
    return tuple(replace(c, source_order=i) for i, c in enumerate(cues))


def _shifted(cue: Cue, delta: int) -> Cue:
    """Move a cue and its words together. The whole cue stops at zero, keeping its inner timing."""
    if cue.start_ms is None:
        return cue
    delta = max(delta, -cue.start_ms)
    last = max([cue.start_ms, cue.end_ms or 0, *(w.end_ms or w.start_ms for w in cue.words)])
    delta = min(delta, MAX_TIME_MS - last)
    return replace(
        cue,
        start_ms=cue.start_ms + delta,
        end_ms=None if cue.end_ms is None else cue.end_ms + delta,
        words=tuple(
            Word(w.text, w.start_ms + delta, None if w.end_ms is None else w.end_ms + delta) for w in cue.words
        ),
    )


def set_text(project: Project, cue_id: str, text: str) -> Project:
    """Change the words of a line. Word times survive only if every word still has a partner."""
    cue = project.lyrics.get(cue_id)
    text = " ".join(text.split())
    if text == cue.text:
        return project
    words: tuple[Word, ...] = ()
    parts = text.split(" ")
    if cue.words and len(parts) == len(cue.words):
        words = tuple(
            replace(w, text=p + (" " if i + 1 < len(parts) else ""))
            for i, (w, p) in enumerate(zip(cue.words, parts, strict=True))
        )
    return _put(project, replace(cue, text=text, words=words, word_timing=cue.word_timing if words else "none"))


def set_translation(project: Project, cue_id: str, text: str) -> Project:
    return _put(project, replace(project.lyrics.get(cue_id), translation=" ".join(text.split())))


def set_start(project: Project, cue_id: str, start_ms: int | None) -> Project:
    """Move the start of a line. Words move with it; an end that would come first is opened."""
    cue = project.lyrics.get(cue_id)
    if start_ms is None:
        return _put(project, replace(cue, start_ms=None, end_ms=None, words=(), word_timing="none", offset_ms=0))
    start_ms = _clamp(start_ms)
    if cue.start_ms is None:
        return _put(project, replace(cue, start_ms=start_ms))
    delta = start_ms - cue.start_ms
    words = tuple(
        Word(w.text, _clamp(w.start_ms + delta), None if w.end_ms is None else _clamp(w.end_ms + delta))
        for w in cue.words
    )
    end = cue.end_ms if cue.end_ms is not None and cue.end_ms > start_ms else None
    return _put(project, replace(cue, start_ms=start_ms, end_ms=end, words=words))


def set_end(project: Project, cue_id: str, end_ms: int | None) -> Project:
    cue = project.lyrics.get(cue_id)
    if cue.start_ms is None:
        raise InputError("cue-untimed", "Give this line a start time first.")
    end = None if end_ms is None else _clamp(end_ms)
    if end is not None and end <= cue.start_ms:
        raise InputError("end-before-start", "A line must end after it starts.")
    return _put(project, replace(cue, end_ms=end))


def set_offset(project: Project, cue_id: str, offset_ms: int) -> Project:
    return _put(project, replace(project.lyrics.get(cue_id), offset_ms=max(-600_000, min(600_000, offset_ms))))


def set_global_offset(project: Project, offset_ms: int) -> Project:
    return replace(project, global_offset_ms=max(-600_000, min(600_000, offset_ms)))


def nudge(project: Project, cue_ids: Iterable[str], delta_ms: int) -> Project:
    chosen = set(cue_ids)
    return project.with_cues(tuple(_shifted(c, delta_ms) if c.id in chosen else c for c in project.lyrics.cues))


def nudge_word(project: Project, cue_id: str, index: int, delta_ms: int) -> Project:
    """Move one word's start between its neighbours, so words never run backwards."""
    cue = project.lyrics.get(cue_id)
    if not 0 <= index < len(cue.words):
        raise InputError("no-word", "This line has no such timed word.")
    words = list(cue.words)
    w = words[index]
    low = words[index - 1].start_ms if index else (cue.start_ms or 0)
    high = words[index + 1].start_ms if index + 1 < len(words) else MAX_TIME_MS
    start = min(high, max(low, w.start_ms + delta_ms))
    words[index] = Word(w.text, start, None if w.end_ms is None else max(start, w.end_ms))
    if index and (before := words[index - 1]).end_ms is not None:
        words[index - 1] = replace(before, end_ms=max(before.start_ms, min(before.end_ms or start, start)))
    return _put(project, replace(cue, words=tuple(words), word_timing="manual"))


def tap_line(project: Project, cue_id: str, media_ms: int) -> Project:
    """Stamp a line with the media position heard now, removing offsets already applied to it."""
    cue = project.lyrics.get(cue_id)
    start = _clamp(media_ms - project.global_offset_ms - cue.offset_ms)
    return _put(project, replace(cue, start_ms=start, end_ms=None, words=(), word_timing="none"))


def tap_word(project: Project, cue_id: str, media_ms: int) -> Project:
    """Stamp the next untimed word of a line. The first tap also sets the line start."""
    cue = project.lyrics.get(cue_id)
    at = _clamp(media_ms - project.global_offset_ms - cue.offset_ms)
    parts = [p + " " for p in cue.text.split(" ")]
    parts[-1] = parts[-1][:-1]
    done = [w for w in cue.words if w.text.strip()] if cue.word_timing == "manual" else []
    if len(done) >= len(parts):  # start again
        done = []
    stamped = [Word(parts[i], w.start_ms) for i, w in enumerate(done)]
    if stamped:
        at = max(at, stamped[-1].start_ms)
    stamped.append(Word(parts[len(stamped)], at))
    rest = "".join(parts[len(stamped) :])
    if rest:  # words not tapped yet stay attached to the last one, so nothing pretends to be timed
        stamped[-1] = Word(stamped[-1].text + rest, at)
    start = stamped[0].start_ms
    end = cue.end_ms if cue.end_ms is not None and cue.end_ms > at else None
    return _put(project, replace(cue, start_ms=start, end_ms=end, words=tuple(stamped), word_timing="manual"))


def estimate_words(project: Project, cue_id: str) -> Project:
    """Spread word times by length. Opt-in, and labelled "estimated" everywhere it is used."""
    cue = project.lyrics.get(cue_id)
    if cue.start_ms is None or not cue.text:
        raise InputError("cue-untimed", "Give this line a start time first.")
    resolved = project.timeline().cues[project.timeline().index_of(cue_id)]
    length = resolved.end_ms - resolved.start_ms
    parts = [p + " " for p in cue.text.split(" ")]
    parts[-1] = parts[-1][:-1]
    sizes = [max(1, graphemes.count(p)) for p in parts]
    total, at, words = sum(sizes), 0, []
    for p, n in zip(parts, sizes, strict=True):
        begin, end = cue.start_ms + length * at // total, cue.start_ms + length * (at + n) // total
        words.append(Word(p, _clamp(begin), _clamp(end)))
        at += n
    return _put(project, replace(cue, words=tuple(words), word_timing="estimated"))


def clear_words(project: Project, cue_id: str) -> Project:
    return _put(project, replace(project.lyrics.get(cue_id), words=(), word_timing="none"))


def insert_cue(project: Project, index: int, text: str = "", start_ms: int | None = None) -> tuple[Project, str]:
    cues = list(project.lyrics.cues)
    new = fresh_id("c", {c.id for c in cues})
    index = min(len(cues), max(0, index))
    cues.insert(index, Cue(new, " ".join(text.split()), None if start_ms is None else _clamp(start_ms)))
    return project.with_cues(_renumber(cues)), new


def delete_cues(project: Project, cue_ids: Iterable[str]) -> Project:
    gone = set(cue_ids)
    return project.with_cues(_renumber(c for c in project.lyrics.cues if c.id not in gone))


def move_cue(project: Project, cue_id: str, index: int) -> Project:
    cues = list(project.lyrics.cues)
    cue = cues.pop(project.lyrics.index(cue_id))
    cues.insert(min(len(cues), max(0, index)), cue)
    return project.with_cues(_renumber(cues))


def split_cue(project: Project, cue_id: str, at_grapheme: int, at_ms: int | None = None) -> tuple[Project, str]:
    """Cut a line in two. Word times decide the second start when they exist; otherwise `at_ms` or a
    length-proportional guess that the user is expected to adjust."""
    cue = project.lyrics.get(cue_id)
    gs = graphemes.split(cue.text)
    if not 0 < at_grapheme < len(gs):
        raise InputError("bad-split", "Split inside the text of the line.")
    left, right = "".join(gs[:at_grapheme]).rstrip(), "".join(gs[at_grapheme:]).lstrip()
    if not left or not right:
        raise InputError("bad-split", "Both halves need text.")
    i = project.lyrics.index(cue_id)
    new = fresh_id("c", {c.id for c in project.lyrics.cues})
    first, second = replace(cue, text=left, words=(), word_timing="none", translation=""), Cue(new, right)
    if cue.start_ms is not None:
        words_left: list[Word] = []
        n = 0
        for w in cue.words:
            if n >= at_grapheme:
                break
            n += graphemes.count(w.text)
            words_left.append(w)
        cut_on_word = cue.words and n == at_grapheme and len(words_left) < len(cue.words)
        r = project.timeline().cues[project.timeline().index_of(cue_id)]
        if cut_on_word:
            at_ms = cue.words[len(words_left)].start_ms
        elif at_ms is None:
            at_ms = cue.start_ms + (r.end_ms - r.start_ms) * at_grapheme // len(gs)
        at_ms = _clamp(max(cue.start_ms + 1, at_ms))
        end = cue.end_ms if cue.end_ms is not None and cue.end_ms > at_ms else None
        first = replace(first, end_ms=None)
        second = replace(second, start_ms=at_ms, end_ms=end, offset_ms=cue.offset_ms)
        if cut_on_word:
            tail = cue.words[len(words_left) :]
            words_left[-1] = replace(words_left[-1], text=words_left[-1].text.rstrip())
            first = replace(first, words=tuple(words_left), word_timing=cue.word_timing)
            second = replace(second, words=tail, word_timing=cue.word_timing)
    cues = list(project.lyrics.cues)
    cues[i : i + 1] = [first, second]
    return project.with_cues(_renumber(cues)), new


def merge_cues(project: Project, cue_ids: Iterable[str]) -> Project:
    """Join lines in list order into the first one."""
    chosen = set(cue_ids)
    parts = [c for c in project.lyrics.cues if c.id in chosen]
    if len(parts) < 2:
        raise InputError("bad-merge", "Select at least two lines to merge.")
    timed = [c for c in parts if c.start_ms is not None]
    words: list[Word] = []
    if all(c.words for c in parts) and len({c.offset_ms for c in parts}) == 1:
        for i, c in enumerate(parts):
            tail = " " if i + 1 < len(parts) else ""
            words += [*c.words[:-1], replace(c.words[-1], text=c.words[-1].text + tail)]
        if any(b.start_ms < a.start_ms for a, b in itertools.pairwise(words)):
            words = []
    kinds = {c.word_timing for c in parts}
    merged = replace(
        parts[0],
        text=" ".join(c.text for c in parts if c.text),
        start_ms=min((c.start_ms for c in timed if c.start_ms is not None), default=None),
        end_ms=parts[-1].end_ms if timed else None,
        words=tuple(words),
        word_timing=("manual" if len(kinds) > 1 else kinds.pop()) if words else "none",
        translation=" ".join(c.translation for c in parts if c.translation),
    )
    check_length(merged)
    out = [
        merged if c.id == parts[0].id else c for c in project.lyrics.cues if c.id == parts[0].id or c.id not in chosen
    ]
    return project.with_cues(_renumber(out))


def _room(items: tuple[object, ...], limit: int) -> None:
    if len(items) >= limit:
        raise InputError("too-many-marks", f"A project can have up to {limit} of these.", "Remove one first.")


def add_marker(project: Project, t_ms: int, name: str = "") -> Project:
    _room(project.markers, MAX_MARKERS)
    new = fresh_id("m", {m.id for m in project.markers})
    marks = sorted((*project.markers, Marker(new, name[:80], _clamp(t_ms))), key=lambda m: m.t_ms)
    return replace(project, markers=tuple(marks))


def remove_marker(project: Project, marker_id: str) -> Project:
    return replace(project, markers=tuple(m for m in project.markers if m.id != marker_id))


def put_clip(project: Project, clip: Clip) -> Project:
    """Add a clip or replace the one with the same id."""
    if any(c.id == clip.id for c in project.clips):
        return replace(project, clips=tuple(clip if c.id == clip.id else c for c in project.clips))
    _room(project.clips, MAX_CLIPS)
    return replace(project, clips=(*project.clips, clip))


def new_clip(project: Project, start_ms: int, end_ms: int, name: str = "") -> tuple[Project, Clip]:
    ids = {c.id for c in project.clips}
    clip = Clip(fresh_id("clip-", ids), name or f"Clip {len(ids) + 1}", _clamp(start_ms), _clamp(end_ms))
    return put_clip(project, clip), clip


def remove_clip(project: Project, clip_id: str) -> Project:
    return replace(project, clips=tuple(c for c in project.clips if c.id != clip_id))


@dataclass(frozen=True, slots=True)
class _Entry:
    project: Project
    label: str
    merge_key: str


class History:
    """Linear undo/redo over immutable snapshots. A new edit after undo discards the redo branch.

    Consecutive edits with the same non-empty `merge_key` (dragging, typing) become one undo step.
    """

    def __init__(self, project: Project, limit: int = 500) -> None:
        self._past: list[_Entry] = []
        self._now = _Entry(project, "", "")
        self._future: list[_Entry] = []
        self._limit = limit
        self._saved = project
        self.listeners: list[Callable[[], None]] = []

    @property
    def project(self) -> Project:
        return self._now.project

    @property
    def dirty(self) -> bool:
        return self._now.project is not self._saved and self._now.project != self._saved

    @property
    def undo_label(self) -> str | None:
        return self._now.label if self._past else None

    @property
    def redo_label(self) -> str | None:
        return self._future[-1].label if self._future else None

    def apply(self, project: Project, label: str, merge_key: str = "") -> None:
        if project == self._now.project:
            return
        if not (merge_key and merge_key == self._now.merge_key and self._past):
            self._past.append(self._now)
            del self._past[: -self._limit]
        self._now = _Entry(project, label, merge_key)
        self._future.clear()
        self._notify()

    def seal(self) -> None:
        """End the current merge group (mouse released, field left)."""
        self._now = replace(self._now, merge_key="")

    def undo(self) -> bool:
        if not self._past:
            return False
        self._future.append(self._now)
        self._now = replace(self._past.pop(), merge_key="")
        self._notify()
        return True

    def redo(self) -> bool:
        if not self._future:
            return False
        self._past.append(self._now)
        self._now = self._future.pop()
        self._notify()
        return True

    def rewrite(self, change: Callable[[Project], Project]) -> None:
        """Apply a fact about the file system (where the audio is) to every state, so undo never brings back a lie."""
        saved = change(self._saved)
        self._past = [replace(e, project=change(e.project)) for e in self._past]
        self._future = [replace(e, project=change(e.project)) for e in self._future]
        self._now = replace(self._now, project=change(self._now.project))
        self._saved = saved
        self._notify()

    def mark_saved(self) -> None:
        self._saved = self._now.project
        self._notify()

    def reset(self, project: Project) -> None:
        self._past.clear()
        self._future.clear()
        self._now = _Entry(project, "", "")
        self._saved = project
        self._notify()

    def _notify(self) -> None:
        for listener in self.listeners:
            listener()
