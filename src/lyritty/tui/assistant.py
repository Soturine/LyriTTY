"""`lyritty film` without a file: a few questions, then the film. Only ever runs with a person at a real terminal."""

from __future__ import annotations

import argparse
import os
import re
import shlex
from collections.abc import Callable
from pathlib import Path

from lyritty.errors import LyrittyError
from lyritty.i18n import explain, t
from lyritty.workspace import Workspace, open_path

Ask = Callable[[str], str]
Say = Callable[[str], None]


def pasted_path(text: str) -> Path:
    """What terminals write when a file is dragged in or pasted: maybe quoted, maybe with PowerShell's `& `."""
    text = text.strip()
    if m := re.fullmatch(r"&\s*(['\"])(.+)\1", text):
        text = m[2]
    elif len(text) > 1 and text[0] == text[-1] and text[0] in "'\"":
        text = text[1:-1]
    return Path(text).expanduser()


def command_line(args: argparse.Namespace, ws: Workspace) -> str:
    """The same film as one command, to run again without questions."""

    def time(ms: int) -> str:
        return f"{ms // 60_000}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"

    words = ["lyritty", "film", str(args.file)]
    if args.lyrics:
        words += ["--lyrics", str(args.lyrics)]
    words += ["--theme", args.theme]
    if args.start is not None:
        words += ["--start", time(args.start)]
    if args.end is not None:
        words += ["--end", time(args.end)]
    if os.name == "nt":  # PowerShell and cmd both take double quotes; file names cannot contain them
        return " ".join(f'"{w}"' if re.search(r"[^\w.:\\/-]", w) else w for w in words)
    return shlex.join(words)


def fill_in(args: argparse.Namespace, *, ask: Ask = input, say: Say = print) -> None:
    """Complete `args` by asking. Enter always takes the suggestion."""
    say(t("ask.hello"))
    ws = _file(args, ask, say)
    _theme(args, ws, ask, say)
    _excerpt(args, ws, ask, say)
    say("")
    say(t("ask.again"))
    say(f"  {command_line(args, ws)}")
    ask(t("ask.ready"))


def _file(args: argparse.Namespace, ask: Ask, say: Say) -> Workspace:
    while True:
        text = ask(t("ask.file"))
        if not text.strip():
            continue
        args.file = pasted_path(text)
        try:
            ws = open_path(args.file, args.lyrics)
            if not ws.project.lyrics.cues and (more := ask(t("ask.lyrics")).strip()):
                args.lyrics = pasted_path(more)
                ws = open_path(args.file, args.lyrics)
            if ws.project.lyrics.cues:
                return ws
            say(t("ask.no_lyrics"))
        except LyrittyError as exc:
            say(explain(exc))
        args.lyrics = None


def _theme(args: argparse.Namespace, ws: Workspace, ask: Ask, say: Say) -> None:
    if args.theme:
        return
    themes = ws.project.all_themes()
    now = ws.project.theme().id
    say("")
    for i, x in enumerate(themes, 1):
        say(f"{'>' if x.id == now else ' '}{i:3}  {x.name}")
    while True:
        text = ask(t("ask.theme")).strip()
        if not text:
            args.theme = now
            return
        if text.isdecimal() and 1 <= int(text) <= len(themes):
            args.theme = themes[int(text) - 1].id
            return
        say(t("ask.number", n=len(themes)))


def _excerpt(args: argparse.Namespace, ws: Workspace, ask: Ask, say: Say) -> None:
    """Lines are easier to name than seconds, so an excerpt goes from one line to another."""
    lines = [r for r in ws.project.timeline().cues if r.cue.text]
    if args.start is not None or args.end is not None or args.clip or not lines:
        return
    say("")
    for i, r in enumerate(lines, 1):
        say(f"{i:4}  {r.start_ms // 60_000}:{r.start_ms // 1000 % 60:02d}  {r.cue.text}")
    while True:
        first, last = ask(t("ask.first")).strip(), ask(t("ask.last")).strip()
        if not first and not last:
            return
        a, b = first or "1", last or str(len(lines))
        if a.isdecimal() and b.isdecimal() and 1 <= int(a) <= int(b) <= len(lines):
            if first:
                args.start = lines[int(a) - 1].start_ms
            if last:
                args.end = lines[int(b) - 1].end_ms
            return
        say(t("ask.number", n=len(lines)))
