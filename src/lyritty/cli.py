"""Command line. Exit codes: 0 ok, 2 bad input, 3 missing dependency, 4 output failure, 5 internal, 130 cancelled."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import signal
import sys
import threading
from collections.abc import Sequence
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from lyritty import __version__, i18n
from lyritty import settings as prefs
from lyritty.domain.cues import Diagnostic
from lyritty.errors import InputError, LyrittyError, OutputError
from lyritty.workspace import Workspace, background_path, open_path

if TYPE_CHECKING:
    from lyritty.tui.app import LyrittyTui

DEMO = Path(__file__).parent / "assets" / "signal.elrc"


def parse_time(text: str) -> int:
    """`90`, `90.5`, `1:30`, `1:30.250` -> milliseconds."""
    m = re.fullmatch(r"(?:(\d{1,4}):)?(\d{1,6})(?:[.,](\d{1,3}))?", text.strip())
    if not m or (m[1] and int(m[2]) >= 60):
        raise argparse.ArgumentTypeError(f"'{text}' is not a time; use 1:30, 1:30.250 or 90")
    return (int(m[1] or 0) * 60 + int(m[2])) * 1000 + int((m[3] or "0").ljust(3, "0"))


def _countdown(text: str) -> int:
    if not text.isdecimal() or int(text) > 30:
        raise argparse.ArgumentTypeError("use whole seconds from 0 to 30")
    return int(text)


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lyritty",
        description="Synchronized lyrics for the terminal, the desktop and vertical video.",
        epilog="Only use recordings and lyrics you have the rights to publish.",
    )
    p.add_argument("--version", action="version", version=f"lyritty {__version__}")
    p.add_argument("--lang", choices=("auto", "en", "pt-BR"), default="", help="interface language")
    sub = p.add_subparsers(dest="command", metavar="COMMAND")

    def command(name: str, text: str, **kw: Any) -> argparse.ArgumentParser:
        c = sub.add_parser(name, help=text, description=text, **kw)
        c.add_argument("--json", action="store_true", help="machine-readable output")
        return c

    def source(c: argparse.ArgumentParser, *, optional: bool = False) -> None:
        text = "audio, lyrics or .lyritty.json project"
        if optional:
            c.add_argument("file", type=Path, nargs="?", help=text)
        else:
            c.add_argument("file", type=Path, help=text)
        c.add_argument("--lyrics", type=Path, help="lyrics file (default: same name next to the audio)")
        c.add_argument("--offset-ms", type=int, help="show every line this much later (negative: earlier)")

    def excerpt(c: argparse.ArgumentParser) -> None:
        c.add_argument("--start", type=parse_time, metavar="TIME", help="excerpt start, e.g. 0:42.5")
        c.add_argument("--end", type=parse_time, metavar="TIME", help="excerpt end")
        c.add_argument("--clip", metavar="ID", help="use a clip saved in the project")

    def look(c: argparse.ArgumentParser) -> None:
        c.add_argument("--theme", default="", metavar="ID", help="theme id or how it starts (see: lyritty themes)")
        c.add_argument("--reduced-motion", action="store_true", help="no typing, blinking, fades or flicker")

    c = command("play", "Play in the terminal.")
    source(c)
    excerpt(c)
    look(c)
    c.add_argument("--film", action="store_true", help="Film Mode: clean screen, countdown, loop")
    c.add_argument("--no-color", action="store_true", help="also enabled by the NO_COLOR variable")
    c.add_argument("--silent", action="store_true", help="do not open an audio device")
    c.add_argument("--paused", action="store_true", help="open without starting playback")

    c = command("film", "Film Mode at once: a clean terminal with the lyrics, to record. Without a file, it asks.")
    source(c, optional=True)
    excerpt(c)
    look(c)
    c.add_argument("--demo", action="store_true", help="film the example that comes with LyriTTY, without sound")
    c.add_argument(
        "--layout",
        default="auto",
        choices=("auto", "full", "beside"),
        help="full: a column shaped like the video; beside: the whole panel, for a small terminal next to code",
    )
    c.add_argument("--big", action="store_true", help="large letters made of blocks (key: g)")
    c.add_argument("--show-title", action="store_true", help="title and artist on the first row (key: i)")
    c.add_argument("--progress", action="store_true", help="a thin progress line on the last row (key: p)")
    c.add_argument("--countdown", type=_countdown, metavar="SECONDS", help="0 to 30 (default: 3, or the project's)")
    c.add_argument("--pre-roll", type=parse_time, default=0, metavar="TIME", help="sound to hear before the excerpt")
    c.add_argument("--once", action="store_true", help="stop at the end of the excerpt instead of repeating it")
    c.add_argument("--colors", default="auto", choices=("auto", "truecolor", "256", "16", "none"))
    c.add_argument("--silent", action="store_true", help="do not open an audio device")
    c.add_argument("--paused", action="store_true", help="wait for the space key before the first take")
    c.add_argument("--non-interactive", action="store_true", help="never ask; a missing file is an error")

    c = command("sync", "Time lyrics by tapping along with the audio.")
    source(c)
    look(c)

    c = command("render", "Export a video, GIF or image sequence.")
    source(c)
    excerpt(c)
    look(c)
    c.add_argument("-o", "--output", type=Path, help="output file (default: next to the source)")
    c.add_argument("--profile", default="", metavar="ID", help="export profile (see: lyritty profiles)")
    c.add_argument("--size", default="", metavar="WxH")
    c.add_argument("--fps", default="")
    c.add_argument("--format", default="", choices=("", "mp4", "webm", "webm-alpha", "gif", "png"))
    c.add_argument("--quality", default="", choices=("", "draft", "standard", "high"))
    c.add_argument("--mute", action="store_true", help="export without sound")
    c.add_argument("--fade-in", type=parse_time, default=0, metavar="TIME")
    c.add_argument("--fade-out", type=parse_time, default=0, metavar="TIME")
    c.add_argument("--overwrite", action="store_true")
    c.add_argument("--no-manifest", action="store_true", help="do not write the .render.json file")

    c = command("batch", "Export every clip of a project.")
    c.add_argument("file", type=Path)
    c.add_argument("-o", "--output", type=Path, required=True, help="output folder")
    c.add_argument("--theme", action="append", default=[], metavar="ID", help="repeat for one version per theme")
    c.add_argument("--profile", default="", metavar="ID")
    c.add_argument("--clip", action="append", default=[], metavar="ID", help="only these clips")
    c.add_argument("--jobs", type=int, default=1, choices=(1, 2, 3, 4), help="exports at the same time")
    c.add_argument("--mute", action="store_true")
    c.add_argument("--overwrite", action="store_true")

    c = command("cover", "Save one frame as an image, or a contact sheet.")
    source(c)
    excerpt(c)
    look(c)
    c.add_argument("--at", type=parse_time, metavar="TIME", help="moment to capture")
    c.add_argument("--sheet", action="store_true", help="a grid of frames across the excerpt")
    c.add_argument("--profile", default="", metavar="ID")
    c.add_argument("-o", "--output", type=Path, required=True)
    c.add_argument("--overwrite", action="store_true")

    c = command("validate", "Check a project or lyrics file and report every problem.")
    source(c)

    c = command("lyrics", "Convert lyrics between formats.")
    source(c)
    c.add_argument("-o", "--output", type=Path, required=True, help=".lrc .elrc .srt .vtt .ass or .txt")
    c.add_argument("--overwrite", action="store_true")

    c = command("search", "Look lyrics up on LRCLIB (sends the title and artist you give).")
    c.add_argument("--title", required=True)
    c.add_argument("--artist", default="")
    c.add_argument("--duration", type=parse_time, metavar="TIME", help="length of your recording")
    c.add_argument("--pick", type=int, metavar="N", help="save result N")
    c.add_argument("-o", "--output", type=Path, help="where to save the picked result (.lrc)")

    c = command("project", "Create, bundle or relink projects.")
    ps = c.add_subparsers(dest="action", required=True, metavar="ACTION")
    q = ps.add_parser("new", help="create a project from audio and/or lyrics")
    source(q)
    q.add_argument("--theme", default="", metavar="ID")
    q.add_argument("-o", "--output", type=Path, required=True)
    q.add_argument("--overwrite", action="store_true")
    q = ps.add_parser("clip", help="add a clip")
    q.add_argument("file", type=Path)
    q.add_argument("--name", default="")
    q.add_argument("--start", type=parse_time, required=True, metavar="TIME")
    q.add_argument("--end", type=parse_time, required=True, metavar="TIME")
    q.add_argument("--theme", default="", metavar="ID")
    q = ps.add_parser("relink", help="point the project at an audio file")
    q.add_argument("file", type=Path)
    q.add_argument("audio", type=Path)
    q.add_argument("--accept-different", action="store_true", help="accept a file with other content")
    q = ps.add_parser("bundle", help="pack a project into a ZIP")
    q.add_argument("file", type=Path)
    q.add_argument("output", type=Path)
    q.add_argument("--include-audio", action="store_true", help="also copy the recording into the ZIP")
    q.add_argument("--overwrite", action="store_true")
    q = ps.add_parser("unbundle", help="unpack a bundle into a new folder")
    q.add_argument("file", type=Path)
    q.add_argument("folder", type=Path)
    for q in ps.choices.values():
        q.add_argument("--json", action="store_true")

    c = command("themes", "List, export or check themes.")
    c.add_argument("action", nargs="?", default="list", choices=("list", "export", "check"))
    c.add_argument("name", nargs="?", default="", help="theme id to export, or theme file to check")
    c.add_argument("-o", "--output", type=Path)

    command("profiles", "List export profiles.")
    c = command("overlay", "Serve live lyrics to OBS on this computer only.")
    source(c)
    look(c)
    c.add_argument("--port", type=int, default=0)
    c.add_argument("--silent", action="store_true")
    c.add_argument("--start", type=parse_time, metavar="TIME", default=0)

    c = command("doctor", "Report what works on this machine.")
    c.add_argument("--open-device", action="store_true", help="also open the audio output (silently)")
    c = command("cache", "Show or clear cached audio analysis.")
    c.add_argument("action", nargs="?", default="show", choices=("show", "clear"))
    c = command("studio", "Open the desktop studio.")
    c.add_argument("file", type=Path, nargs="?")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):  # legacy Windows code pages cannot print lyrics
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    args = _parser().parse_args(argv)
    i18n.use(args.lang or prefs.load().language)
    if not args.command:
        _parser().print_help()
        return 0
    try:
        return int(globals()[f"_{args.command}"](args) or 0)
    except LyrittyError as exc:
        if getattr(args, "json", False):
            _emit({"ok": False, "error": {"code": exc.code, "message": exc.message, "hint": exc.hint}})
        else:
            print(f"lyritty: {i18n.explain(exc)}", file=sys.stderr)
            if advice := i18n.hint(exc):
                print(f"  {advice}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        if os.environ.get("LYRITTY_DEBUG"):
            raise
        if getattr(args, "json", False):
            _emit({"ok": False, "error": {"code": "internal", "message": type(exc).__name__, "hint": ""}})
        else:
            print(f"lyritty: internal error ({type(exc).__name__}). Set LYRITTY_DEBUG=1 for details.", file=sys.stderr)
        return 5


def _emit(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=1))


def _open(args: argparse.Namespace) -> Workspace:
    ws = open_path(args.file, args.lyrics)
    if args.offset_ms is not None:
        ws.project = replace(ws.project, global_offset_ms=max(-600_000, min(600_000, args.offset_ms)))
    return ws


def _theme_id(ws: Workspace, wanted: str) -> str:
    if wanted and not ws.project.has_theme(wanted):
        near = [x.id for x in ws.project.all_themes() if x.id.startswith(wanted.lower())]
        if len(near) == 1:
            return near[0]
        raise InputError(
            "unknown-theme",
            f"Unknown theme '{wanted}'.",
            "Use: " + ", ".join(x.id for x in ws.project.all_themes()),
        )
    return wanted


def _range(ws: Workspace, args: argparse.Namespace) -> tuple[int, int]:
    start, end = 0, ws.duration_ms
    if args.clip:
        clip = next((c for c in ws.project.clips if c.id == args.clip or c.name == args.clip), None)
        if clip is None:
            raise InputError(
                "unknown-clip",
                f"This project has no clip '{args.clip}'.",
                "Use: " + (", ".join(c.id for c in ws.project.clips) or "none"),
            )
        start, end = clip.start_ms, clip.end_ms
    start = args.start if args.start is not None else start
    end = args.end if args.end is not None else end
    if end <= start:
        raise InputError("bad-range", "The end must be after the start.")
    if ws.audio is not None and start >= ws.audio.duration_ms:
        raise InputError("bad-range", "The excerpt starts after the audio ends.")
    return start, min(end, ws.duration_ms) if ws.audio is not None else end


def _show(diagnostics: Sequence[Diagnostic]) -> None:
    for d in diagnostics:
        where = f" line {d.line}:" if d.line else (f" {d.cue_id}:" if d.cue_id else "")
        print(f"{d.level}:{where} {i18n.explain_code(d.code, d.message)} [{d.code}]", file=sys.stderr)


# -- commands ------------------------------------------------------------------------------------------------


def _need_terminal() -> None:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise InputError(
            "no-terminal",
            "This command draws on a terminal, and there is none here.",
            "Run it directly in a terminal window. To make a video file instead, use: lyritty render",
        )


def _run(app: LyrittyTui) -> int:
    app.run()
    if app.error is not None:
        raise app.error
    return app.return_code or 0


def _film(args: argparse.Namespace) -> int:
    asks = args.file is None and not args.demo
    if asks and (args.non_interactive or args.json):
        raise InputError("missing-file", "Say which file to film.", "For example: lyritty film song.mp3")
    _need_terminal()
    if args.demo:
        args.file, args.silent = DEMO, True
    elif asks:
        from lyritty.tui.assistant import fill_in

        try:
            fill_in(args)
        except EOFError:
            return 130
    if args.colors == "none":
        os.environ["NO_COLOR"] = "1"
    elif args.colors != "auto":
        # Textual reads this once, while it is imported.
        os.environ["TEXTUAL_COLOR_SYSTEM"] = "standard" if args.colors == "16" else args.colors
    from lyritty.tui.app import Capture, LyrittyTui

    ws = _open(args)
    chosen = prefs.load()
    theme = _theme_id(ws, args.theme)
    excerpt = args.start is not None or args.end is not None or args.clip
    return _run(
        LyrittyTui(
            ws,
            theme_id=theme,
            loop=_range(ws, args) if excerpt or args.once else None,
            reduced_motion=args.reduced_motion or chosen.reduced_motion,
            no_color=bool(os.environ.get("NO_COLOR")) or args.colors == "none",
            silent=args.silent,
            autoplay=not args.paused,
            latency_ms=chosen.latency_ms,
            capture=Capture(
                layout=args.layout,
                title=args.show_title,
                progress=args.progress,
                countdown_s=args.countdown,
                pre_roll_ms=args.pre_roll,
                once=args.once,
                big=args.big,
            ),
        )
    )


def _play(args: argparse.Namespace, *, sync: bool = False) -> int:
    ws = _open(args)
    _need_terminal()
    from lyritty.tui.app import LyrittyTui

    chosen = prefs.load()
    theme = _theme_id(ws, args.theme)
    loop = None
    if not sync and (args.start is not None or args.end is not None or args.clip):
        loop = _range(ws, args)
    return _run(
        LyrittyTui(
            ws,
            theme_id=theme,
            film=not sync and args.film,
            loop=loop,
            sync=sync,
            reduced_motion=args.reduced_motion or chosen.reduced_motion,
            no_color=bool(os.environ.get("NO_COLOR")) or (not sync and args.no_color),
            silent=not sync and args.silent,
            autoplay=sync or not args.paused,
            latency_ms=chosen.latency_ms,
        )
    )


def _sync(args: argparse.Namespace) -> int:
    return _play(args, sync=True)


def _render(args: argparse.Namespace) -> int:
    from lyritty.render import pipeline
    from lyritty.render.spec import SUFFIX, customize, profile

    ws = _open(args)
    start, end = _range(ws, args)
    spec = customize(
        profile(args.profile or ws.project.render.profile).spec,
        size=args.size,
        fps=args.fps,
        fmt=args.format,
        quality=args.quality,
    )
    out = args.output or args.file.with_name(args.file.name.split(".")[0] + "-lyritty" + SUFFIX[spec.format])
    job = pipeline.Job(
        ws.project,
        ws.project.theme(_theme_id(ws, args.theme)),
        spec,
        out,
        start,
        end,
        audio=None if args.mute or not ws.project.render.audio else ws.audio,
        analysis=ws.analysis(),
        background=background_path(ws),
        fade_in_ms=args.fade_in,
        fade_out_ms=args.fade_out,
        reduced_motion=args.reduced_motion,
        overwrite=args.overwrite,
        manifest=not args.no_manifest,
    )
    if not args.json:
        _show([d for d in ws.diagnostics if d.level != "info"])
    result = pipeline.render(job, None if args.json else _progress_line, _cancel_on_ctrl_c())
    data = {
        "ok": True,
        "output": str(result.out),
        "frames": result.frames,
        "seconds": round(result.seconds, 3),
        "elapsed_s": round(result.elapsed_s, 2),
        "sound": result.has_audio,
        "encoder": result.encoder,
        "sha256": result.sha256,
    }
    if args.json:
        _emit(data)
    else:
        sound = "with sound" if result.has_audio else "SILENT"
        print(
            f"\r{result.out}  {result.seconds:.1f} s, {result.frames} frames, {sound}, "
            f"rendered in {result.elapsed_s:.1f} s"
        )
    return 0


def _cancel_on_ctrl_c() -> threading.Event:
    cancel = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: cancel.set())
    return cancel


def _progress_line(done: int, total: int, elapsed: float) -> None:
    if not sys.stderr.isatty() or (done % 15 and done != total):
        return
    left = elapsed / done * (total - done)
    print(f"\r{done * 100 // total:3d}%  {done}/{total}  ~{left:.0f} s left   ", end="", file=sys.stderr, flush=True)


def _batch(args: argparse.Namespace) -> int:
    from lyritty.render import batch

    ws = open_path(args.file)
    for theme in args.theme:
        _theme_id(ws, theme)
    unknown = set(args.clip) - {c.id for c in ws.project.clips}
    if unknown:
        raise InputError("unknown-clip", f"This project has no clip '{sorted(unknown)[0]}'.")
    items = batch.plan(
        ws,
        args.output,
        themes=args.theme,
        profile_id=args.profile,
        clips=args.clip,
        mute=args.mute,
        overwrite=args.overwrite,
        background=background_path(ws),
    )

    def changed(item: batch.Item) -> None:
        if not args.json and item.status != "running":
            print(f"{item.status:9} {item.job.out.name}" + (f"  {item.error}" if item.error else ""))

    batch.run(items, jobs=args.jobs, changed=changed, cancel=_cancel_on_ctrl_c())
    if args.json:
        _emit(
            {
                "ok": all(i.status == "done" for i in items),
                "items": [
                    {
                        "clip": i.clip_id,
                        "theme": i.job.theme.id,
                        "output": i.job.out.name,
                        "status": i.status,
                        "error": i.error,
                    }
                    for i in items
                ],
            }
        )
    if any(i.status == "cancelled" for i in items):
        return 130
    return 4 if any(i.status == "failed" for i in items) else 0


def _cover(args: argparse.Namespace) -> int:
    from lyritty.render import pipeline
    from lyritty.render.spec import profile

    ws = _open(args)
    start, end = _range(ws, args)
    spec = profile(args.profile or ws.project.render.profile).spec
    job = pipeline.Job(
        ws.project,
        ws.project.theme(_theme_id(ws, args.theme)),
        spec,
        args.output,
        start,
        end,
        analysis=ws.analysis(),
        background=background_path(ws),
        reduced_motion=args.reduced_motion,
        overwrite=args.overwrite,
    )
    if args.sheet:
        out = pipeline.contact_sheet(job)
    else:
        out = pipeline.still(job, args.at if args.at is not None else (start + end) // 2)
    if args.json:
        _emit({"ok": True, "output": str(out)})
    else:
        print(out)
    return 0


def _validate(args: argparse.Namespace) -> int:
    from lyritty.domain.timeline import check_timeline

    ws = _open(args)
    timeline = ws.project.timeline()
    found = [*ws.diagnostics, *check_timeline(timeline)]
    if not ws.project.has_theme(ws.project.theme_id):
        found.append(Diagnostic("warning", "unknown-theme", "The project's theme is not available; a default is used."))
    ok = not any(d.level == "error" for d in found)
    words = sum(bool(c.words) for c in ws.project.lyrics.cues)
    if args.json:
        _emit(
            {
                "ok": ok,
                "lines": len(ws.project.lyrics.cues),
                "timed": len(timeline),
                "word_timed": words,
                "duration_ms": ws.duration_ms,
                "has_audio": ws.audio is not None,
                "diagnostics": [asdict(d) for d in found],
            }
        )
    else:
        _show(found)
        print(
            f"{'OK' if ok else 'PROBLEMS'}: {len(ws.project.lyrics.cues)} lines, {len(timeline)} timed, "
            f"{words} with word times, {ws.duration_ms / 1000:.1f} s, {'audio' if ws.audio else 'no audio'}"
        )
    return 0 if ok else 2


def _lyrics(args: argparse.Namespace) -> int:
    from lyritty.lyrics.files import EXPORT_FORMATS, export_lyrics
    from lyritty.storage.files import write_atomic

    ws = _open(args)
    fmt = args.output.suffix.lower().lstrip(".")
    if fmt not in EXPORT_FORMATS:
        raise InputError("lyrics-format", f"Unknown lyric format '{fmt}'.", "Use: " + ", ".join(EXPORT_FORMATS))
    _new_file(args.output, args.overwrite)
    text, lost = export_lyrics(
        ws.project.lyrics,
        fmt,
        duration_ms=ws.audio.duration_ms if ws.audio else None,
        offset_ms=ws.project.global_offset_ms,
    )
    write_atomic(args.output, text.encode("utf-8"))
    if args.json:
        _emit({"ok": True, "output": str(args.output), "lost": [asdict(d) for d in lost]})
    else:
        _show(lost)
        print(args.output)
    return 0


def _new_file(path: Path, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        raise OutputError("output-exists", f"{path.name} already exists.", "Add --overwrite or choose another name.")


def _search(args: argparse.Namespace) -> int:
    from lyritty.providers.lrclib import Query, search
    from lyritty.storage.files import write_atomic

    if args.pick is not None and args.output is None:
        raise InputError("missing-output", "Use -o FILE.lrc together with --pick.")
    results = search(Query(args.title, args.artist, args.duration))
    if args.pick is not None and args.output is not None:
        if not 1 <= args.pick <= len(results):
            raise InputError("bad-pick", f"Pick a number from 1 to {len(results)}.")
        _new_file(args.output, False)
        write_atomic(args.output, results[args.pick - 1].text.encode("utf-8"))
        print(args.output)
        return 0
    if args.json:
        _emit({"ok": True, "source": "LRCLIB", "results": [r.summary() for r in results]})
        return 0
    if not results:
        print("No results.")
    for i, r in enumerate(results, 1):
        kind = "synced" if r.synced else "text only"
        delta = "" if r.delta_ms is None else f", {r.delta_ms / 1000:+.1f} s vs yours"
        print(f"{i:2}. {r.artist} - {r.title} ({r.album or 'no album'}; {kind}{delta})")
    print("Source: LRCLIB. A match is not a licence: check that you may publish these lyrics.")
    return 0


def _project(args: argparse.Namespace) -> int:
    from lyritty.audio.decode import decode
    from lyritty.domain.editing import new_clip, put_clip
    from lyritty.storage import projects

    out: Path
    if args.action == "new":
        _new_file(args.output, args.overwrite)
        if not args.output.name.endswith(".json"):
            raise InputError("bad-extension", f"Name the project like song{projects.SUFFIX}.")
        ws = _open(args)
        project = replace(ws.project, theme_id=_theme_id(ws, args.theme) or ws.project.theme_id)
        projects.save(project, args.output, base=ws.project_file)
        out = args.output
    elif args.action == "clip":
        ws = open_path(args.file)
        try:
            project, clip = new_clip(ws.project, args.start, args.end, args.name)
        except ValueError as exc:
            raise InputError("bad-range", "The end must be after the start.") from exc
        project = put_clip(project, replace(clip, theme_id=_theme_id(ws, args.theme)))
        projects.save(project, args.file)
        out = args.file
        if not args.json:
            print(clip.id)
            return 0
    elif args.action == "relink":
        loaded = projects.load(args.file).project
        project, same = projects.relink(loaded, args.audio, decode(args.audio).duration_ms, args.file)
        if not same and not args.accept_different:
            raise InputError(
                "media-different",
                "This is not the recording the lyrics were timed to.",
                "Add --accept-different to use it anyway, then check the sync.",
            )
        projects.save(project, args.file)
        out = args.file
    elif args.action == "bundle":
        project = projects.load(args.file).project
        out = projects.bundle(
            project, args.file, args.output, include_media=args.include_audio, overwrite=args.overwrite
        )
    else:
        out = projects.unbundle(args.file, args.folder)
    if args.json:
        _emit({"ok": True, "output": str(out)})
    else:
        print(out)
    return 0


def _themes(args: argparse.Namespace) -> int:
    from lyritty.domain.theme import BUILTIN, builtin
    from lyritty.storage.themes import SUFFIX, dump_theme, load_theme

    if args.action == "export":
        theme = builtin(args.name)
        if theme is None:
            raise InputError("unknown-theme", f"Unknown theme '{args.name}'.")
        out = args.output or Path(args.name + SUFFIX)
        _new_file(out, False)
        dump_theme(theme, out)
        print(out)
    elif args.action == "check":
        theme = load_theme(Path(args.name))
        print(f"OK: {theme.name} ({theme.id})")
    elif args.json:
        _emit({"ok": True, "themes": [{"id": x.id, "name": x.name} for x in BUILTIN]})
    else:
        for x in BUILTIN:
            print(f"{x.id:18} {x.name}")
    return 0


def _profiles(args: argparse.Namespace) -> int:
    from lyritty.render.spec import PROFILES

    if args.json:
        _emit(
            {
                "ok": True,
                "profiles": [
                    {
                        "id": p.id,
                        "name": p.name,
                        "width": p.spec.width,
                        "height": p.spec.height,
                        "fps": str(p.spec.fps),
                        "format": p.spec.format,
                    }
                    for p in PROFILES
                ],
            }
        )
    else:
        for p in PROFILES:
            print(f"{p.id:18} {p.name}")
    return 0


def _overlay(args: argparse.Namespace) -> int:
    from lyritty.overlay.server import serve_workspace

    ws = _open(args)
    chosen = prefs.load()
    return serve_workspace(
        ws,
        ws.project.theme(_theme_id(ws, args.theme)),
        port=args.port,
        silent=args.silent,
        start_ms=args.start,
        reduced_motion=args.reduced_motion or chosen.reduced_motion,
        latency_ms=chosen.latency_ms,
    )


def _doctor(args: argparse.Namespace) -> int:
    from lyritty import doctor

    report = doctor.run(open_device=args.open_device)
    if args.json:
        _emit({"ok": doctor.usable(report), **report})
    else:
        print(f"LyriTTY {report['lyritty']}  ·  Python {report['python']}  ·  {report['system']} {report['machine']}")
        for c in report["checks"]:
            mark = {"ok": "ok     ", "missing": "MISSING", "warning": "warning"}[c["status"]]
            print(f"  {mark} {c['id']:14} {c['detail']}  [{c['needed_for']}]")
            if c["hint"]:
                print(f"          {c['hint']}")
    return 0 if doctor.usable(report) else 3


def _cache(args: argparse.Namespace) -> int:
    from lyritty.audio.analysis import clear_cache
    from lyritty.storage.files import cache_dir

    if args.action == "clear":
        n, size = clear_cache()
    else:
        files = list((cache_dir() / "analysis").glob("*.npz"))
        n, size = len(files), sum(f.stat().st_size for f in files)
    if args.json:
        _emit({"ok": True, "action": args.action, "files": n, "bytes": size})
    else:
        print(f"{'Removed' if args.action == 'clear' else 'Cached'}: {n} files, {size / 1024 / 1024:.1f} MB")
    return 0


def _studio(args: argparse.Namespace) -> int:
    from lyritty.studio.app import run

    return run(args.file)
