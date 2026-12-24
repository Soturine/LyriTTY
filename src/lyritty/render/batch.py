"""Clip Lab: many clips and themes from one project, each with its own status. One failure never stops the rest."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from lyritty.errors import Cancelled, InputError, LyrittyError
from lyritty.render.pipeline import Job, render
from lyritty.render.spec import SUFFIX, profile
from lyritty.workspace import Workspace

Status = Literal["queued", "running", "done", "failed", "cancelled"]
_RESERVED = re.compile(r"(?i)^(con|prn|aux|nul|com\d|lpt\d)$")


@dataclass(slots=True)
class Item:
    clip_id: str
    job: Job
    status: Status = "queued"
    error: str = ""
    progress: float = 0.0
    cancel: threading.Event = field(default_factory=threading.Event)


def safe_name(text: str) -> str:
    """A file name that works on every system."""
    name = re.sub(r"[^\w\- ]+", "", text, flags=re.UNICODE).strip().replace(" ", "-")[:60].strip("-")
    return f"{name}-" if _RESERVED.match(name) else name or "clip"


def plan(
    ws: Workspace,
    folder: Path,
    *,
    themes: Sequence[str] = (),
    profile_id: str = "",
    clips: Sequence[str] = (),
    mute: bool = False,
    overwrite: bool = False,
    background: Path | None = None,
) -> list[Item]:
    chosen = [c for c in ws.project.clips if not clips or c.id in clips]
    if not chosen:
        raise InputError(
            "no-clips", "This project has no clips yet.", "Add one: lyritty project clip FILE --start --end"
        )
    items: list[Item] = []
    used: set[str] = set()
    for clip in chosen:
        for theme_id in themes or [clip.theme_id]:
            theme = ws.project.theme(theme_id)
            spec = profile(profile_id or clip.profile or ws.project.render.profile).spec
            base = safe_name((clip.name or clip.id) + (f" {theme.id}" if themes else ""))
            name, n = base, 2
            while name.lower() in used:
                name, n = f"{base}-{n}", n + 1
            used.add(name.lower())
            items.append(
                Item(
                    clip.id,
                    Job(
                        ws.project,
                        theme,
                        spec,
                        folder / (name + SUFFIX[spec.format]),
                        clip.start_ms,
                        clip.end_ms,
                        audio=None if mute or not ws.project.render.audio else ws.audio,
                        analysis=ws.analysis(),
                        background=background,
                        fade_in_ms=clip.fade_in_ms,
                        fade_out_ms=clip.fade_out_ms,
                        overwrite=overwrite,
                    ),
                )
            )
    return items


def run(
    items: Sequence[Item],
    *,
    jobs: int = 1,
    changed: Callable[[Item], None] | None = None,
    cancel: threading.Event | None = None,
) -> None:
    """Run queued items. Running again after a cancel or failure continues with what is not done yet."""
    stop = cancel or threading.Event()
    lock = threading.Lock()

    def report(item: Item) -> None:
        if changed is not None:
            with lock:
                changed(item)

    def work(item: Item) -> None:
        if stop.is_set() or item.cancel.is_set():
            item.status = "cancelled"
            report(item)
            return
        item.status, item.error, item.progress = "running", "", 0.0
        report(item)

        def progress(done: int, total: int, elapsed: float) -> None:
            if stop.is_set():
                item.cancel.set()
            item.progress = done / total
            if done % 10 == 0 or done == total:
                report(item)

        try:
            render(item.job, progress, item.cancel)
            item.status = "done"
        except Cancelled:
            item.status = "cancelled"
        except LyrittyError as exc:
            item.status, item.error = "failed", exc.message
        report(item)

    todo = [i for i in items if i.status != "done"]
    for item in todo:
        item.status = "queued"
        if not stop.is_set():
            item.cancel.clear()
    with ThreadPoolExecutor(max_workers=max(1, min(4, jobs))) as pool:
        for future in [pool.submit(work, i) for i in todo]:
            future.result()
