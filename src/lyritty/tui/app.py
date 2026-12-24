"""Terminal player: live lyrics, tap-sync and Film Mode."""

from __future__ import annotations

import contextlib
import os
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import ClassVar, Literal

from rich.console import Group
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.timer import Timer
from textual.widgets import Static

from lyritty import settings as prefs
from lyritty.audio.output import SilentOutput
from lyritty.audio.player import SPEEDS, Player
from lyritty.domain import editing
from lyritty.domain.editing import History
from lyritty.domain.theme import Theme, calm
from lyritty.domain.timeline import Timeline
from lyritty.errors import DependencyError, LyrittyError
from lyritty.i18n import explain, explain_code, t
from lyritty.motion.evaluator import FrameState, evaluate
from lyritty.storage import projects
from lyritty.tui.stage import Stage, portrait
from lyritty.workspace import Workspace, make_player

FRAME = 1 / 30
#: Fewer columns than this and lyrics break into single words.
READABLE = 28
READABLE_BIG = 72
NOTHING = Timeline([], 0)
Layout = Literal["auto", "full", "beside"]


@dataclass(frozen=True, slots=True)
class Capture:
    """What `lyritty film` shows besides the lyrics, and how a take runs."""

    #: full: a column with the shape of the video. beside: the whole panel, for a small terminal next to code.
    layout: Layout = "auto"
    title: bool = False
    progress: bool = False
    #: None: what the project says.
    countdown_s: int | None = None
    pre_roll_ms: int = 0
    once: bool = False
    big: bool = False


def clock(ms: int) -> str:
    ms = max(0, ms)
    return f"{ms // 60_000}:{ms // 1000 % 60:02d}"


def clock_ms(ms: int) -> str:
    return f"{clock(ms)}.{max(0, ms) % 1000:03d}"


class StageView(Static):
    """Holds the last composed frame; the app decides when it changes."""

    DEFAULT_CSS = "StageView { width: 1fr; height: 1fr; }"


class Help(ModalScreen[None]):
    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape,question_mark,h,q", "dismiss", "")]
    DEFAULT_CSS = """
    Help { align: center middle; }
    Help > VerticalScroll { width: 64; max-width: 96%; height: auto; max-height: 92%; border: round $primary;
                            padding: 1 2; background: $surface; }
    """

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static(t("tui.help"), markup=False)


class LyrittyTui(App[None]):
    CSS = """
    Screen { layers: base; }
    #top, #bar, #keys { height: 1; padding: 0 1; }
    #keys { color: $text-muted; }
    .film #top, .film #bar, .film #keys { display: none; }
    .sync #keys { color: $warning; }
    """
    ENABLE_COMMAND_PALETTE = False
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("space", "play_pause", "", priority=True),
        Binding("left", "seek(-5000)", ""),
        Binding("right", "seek(5000)", ""),
        Binding("shift+left", "seek(-1000)", ""),
        Binding("shift+right", "seek(1000)", ""),
        Binding("comma", "seek(-100)", ""),
        Binding("full_stop", "seek(100)", ""),
        Binding("r,home", "restart", ""),
        Binding("up", "volume(0.05)", ""),
        Binding("down", "volume(-0.05)", ""),
        Binding("m", "mute", ""),
        Binding("t", "theme(1)", ""),
        Binding("T", "theme(-1)", ""),
        Binding("n", "calm", ""),
        Binding("v", "visualizer", ""),
        Binding("a", "mark_a", ""),
        Binding("b", "mark_b", ""),
        Binding("l", "loop", ""),
        Binding("left_square_bracket", "offset(-50)", ""),
        Binding("right_square_bracket", "offset(50)", ""),
        Binding("minus", "speed(-1)", ""),
        Binding("equals_sign,plus", "speed(1)", ""),
        Binding("y", "sync", ""),
        Binding("enter", "tap", "", priority=True),
        Binding("w", "tap_word", ""),
        Binding("backspace,ctrl+z,u", "undo", ""),
        Binding("ctrl+y", "redo", ""),
        Binding("ctrl+s", "save", ""),
        Binding("f", "film", ""),
        Binding("g", "big", ""),
        Binding("i", "title", ""),
        Binding("p", "progress", ""),
        Binding("c", "layout", ""),
        Binding("pageup", "line(-1)", ""),
        Binding("pagedown", "line(1)", ""),
        Binding("escape", "leave", ""),
        Binding("question_mark,h", "help", ""),
        Binding("q,ctrl+c", "quit_safely", "", priority=True),
    ]

    def __init__(
        self,
        workspace: Workspace,
        player: Player | None = None,
        *,
        theme_id: str = "",
        film: bool = False,
        loop: tuple[int, int] | None = None,
        start_ms: int | None = None,
        reduced_motion: bool = False,
        no_color: bool = False,
        silent: bool = False,
        autoplay: bool = True,
        sync: bool = False,
        latency_ms: int = 0,
        capture: Capture | None = None,
    ) -> None:
        super().__init__(ansi_color=True if no_color else None)
        #: Set when the program was opened only to film: Esc then closes it instead of showing the player.
        self.capture = capture
        self.error: Exception | None = None
        self.workspace = workspace
        self.history = History(workspace.project)
        self.player = player or make_player(workspace, silent=silent, latency_ms=latency_ms)
        self.reduced = reduced_motion
        self.colorful = not no_color
        self.show_levels = True
        self._theme_id = theme_id or workspace.project.theme_id
        self._film = film or capture is not None
        self.shown = capture or Capture()
        self._basic = self.console.color_system in ("standard", "windows")
        if self._basic:
            self.ansi_color = True  # the terminal's own 16 colors, not the nearest guess at ours
        self._excerpt = loop
        self._lyrics_from = start_ms if start_ms is not None else (loop[0] if loop else 0)
        self._from = max(0, self._lyrics_from - self.shown.pre_roll_ms)
        if loop:
            self._excerpt = (self._from, loop[1])
        self._autoplay = autoplay
        self._sync = sync
        self._mark_a: int | None = None
        self._countdown_ends: float | None = None
        self._tap_line: str | None = None
        self._confirm_quit = False
        self._last_key: object = None
        self._timer: Timer | None = None
        self.state: FrameState | None = None
        self._refresh_project()

    # -- lifecycle -------------------------------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Static(id="top", markup=False)
            yield StageView(id="stage", markup=False)
            yield Static(id="bar", markup=False)
            yield Static(id="keys", markup=False)

    def on_mount(self) -> None:
        self.title = "LyriTTY"
        self.player.seek(self._from)
        if self._excerpt is not None:
            self._keep_to(*self._excerpt)
        elif self.capture is not None:
            self._keep_to(self._from, self.player.duration_ms)
        for d in self.workspace.diagnostics:
            if d.level != "info":
                where = f" ({t('tui.line')} {d.line})" if d.line else ""
                self.notify(
                    explain_code(d.code, d.message) + where,
                    severity="error" if d.level == "error" else "warning",
                    markup=False,
                    timeout=8,
                )
        self._apply_classes()
        if self._film:
            self._enter_film(self._autoplay)
        elif self._autoplay and not self._sync:
            self._play()
        self._timer = self.set_interval(FRAME, self._tick)

    def _keep_to(self, start: int, end: int) -> None:
        self.player.set_loop(start, end, once=self._film and self._once)

    @property
    def _once(self) -> bool:
        return self.shown.once or not self.history.project.film.loop

    def _handle_exception(self, error: Exception) -> None:
        """Leave the terminal clean. Textual's own report prints the source and the variables, paths included."""
        if os.environ.get("LYRITTY_DEBUG"):
            super()._handle_exception(error)
        else:
            self.error = error
            if self._exception is None:  # Textual's own test driver raises it again from here
                self._exception = error
                self._exception_event.set()
            self.exit(return_code=5)

    def on_unmount(self) -> None:
        self.player.close()

    def _refresh_project(self) -> None:
        self.workspace.project = self.history.project
        self.timeline = self.history.project.timeline()
        self.look: Theme = self.history.project.theme(self._theme_id)
        if self.reduced:
            self.look = calm(self.look)
        self.stage = Stage(self.look, color=self.colorful, basic=self._basic, big=self._film and self.shown.big)
        self._last_key = None

    def _apply_classes(self) -> None:
        self.stage.big = self._film and self.shown.big
        self.screen.set_class(self._film, "film")
        self.screen.set_class(self._sync, "sync")
        if self.colorful and not self._basic:
            self.screen.styles.background = self.look.palette.background
        self._last_key = None

    @property
    def silent(self) -> bool:
        return not self.player.output.audible

    def _play(self) -> None:
        try:
            self.player.play()
        except DependencyError as exc:
            self.notify(f"{explain(exc)} {t('tui.silent_fallback')}", severity="error", markup=False, timeout=10)
            position = self.player.position_ms()
            self.player.close()
            self.player = (
                Player(self.workspace.audio.pcm, SilentOutput())
                if self.workspace.audio
                else make_player(self.workspace)
            )
            self.player.seek(position)
            self.player.play()

    # -- drawing ---------------------------------------------------------------------------------------------

    def _tick(self) -> None:
        if not self.query("#stage"):  # closing: the timer may fire once more after the screen is gone
            return
        if self.player.paused_by_lost_device():
            self.notify(t("player.device_lost"), severity="warning", timeout=10)
        now = self.player.position_ms()
        if self._countdown_ends is not None:
            left = self._countdown_ends - time.monotonic()
            if left <= 0:
                self._countdown_ends = None
                self._play()
            else:
                self._draw_countdown(int(left) + 1)
                return
        waiting = self._film and now < self._lyrics_from and self._from < self._lyrics_from
        timeline = NOTHING if waiting else self.timeline  # the lead-in is heard, not seen
        state = evaluate(timeline, self.look.motion, now, reduced_motion=self.reduced)
        self.state = state
        analysis = self.workspace.analysis() if self.workspace.audio and self.show_levels else None
        levels: list[float] | None = None
        if analysis is not None and self.look.visualizer.kind != "none":
            levels = analysis.bands_at(now, self.look.visualizer.bands).tolist()
        view = self.query_one("#stage", StageView)
        size = view.content_size
        key = (
            state.semantic(),
            round(state.opacity, 2),
            tuple(levels or ()),
            size,
            self.player.state,
            now // 250,
            self._sync,
            self._tap_line,
            self.shown,
        )
        if key == self._last_key or size.width < 1 or size.height < 1:
            return
        self._last_key = key
        if self._sync:
            view.update(self._sync_view(size.width, size.height, now))
        else:
            if self._film:
                rows = self._film_rows(state, size.width, size.height, levels, now)
            else:
                rows = self.stage.lines(state, size.width, size.height, levels)
            view.update(Group(*rows))
        if not self._film:
            self._draw_status(now, state)

    def _film_rows(
        self, state: FrameState, width: int, height: int, levels: list[float] | None, now: int
    ) -> list[Text]:
        columns = None
        if self.shown.layout != "beside":
            columns = portrait(width, height, self.history.project.film.aspect)
            if self.shown.layout == "auto" and columns < (READABLE_BIG if self.shown.big else READABLE):
                columns = None  # a low panel under the code: a portrait column there would hold one word per line
        end = self.player.loop_ms[1] if self.player.loop_ms else self.player.duration_ms
        done = (now - self._from) / max(1, end - self._from)
        return self.stage.film(
            state,
            width,
            height,
            levels,
            columns,
            title=self.workspace.title if self.shown.title else "",
            progress=done if self.shown.progress else None,
        )

    def _draw_countdown(self, n: int) -> None:
        view = self.query_one("#stage", StageView)
        size = view.content_size
        key = ("count", n, size)
        if key == self._last_key:
            return
        self._last_key = key
        style = self.stage._style(self.look.palette.accent, bold=True)
        view.update(Group(*[Text() for _ in range(size.height // 2)], Text(str(n), style=style, justify="center")))

    def _draw_status(self, now: int, state: FrameState) -> None:
        icon = {"playing": "▶", "paused": "Ⅱ", "stopped": "■", "ended": "■"}[self.player.state]
        parts = [f"{icon} {self.workspace.title}"]
        if self.silent:
            parts.append(t("tui.silent"))
        parts.append(self.look.name)
        if self.reduced:
            parts.append(t("tui.calm"))
        if state.word_timing == "estimated":
            parts.append(t("tui.estimated"))
        if self.history.project.global_offset_ms:
            parts.append(f"{self.history.project.global_offset_ms:+d} ms")
        if self.player.speed != 1:
            parts.append(f"{self.player.speed:g}x")
        if self.history.dirty:
            parts.append(t("tui.unsaved"))
        self.query_one("#top", Static).update(Text("  ·  ".join(parts), no_wrap=True, overflow="ellipsis"))
        total = self.player.duration_ms
        width = max(10, self.size.width - 18)
        done = 0 if not total else min(width, now * width // total)
        bar = Text(f"{clock(now)} ", no_wrap=True)
        accent = self.look.palette.accent if self.colorful else ""
        bar.append("━" * done, accent)
        bar.append("─" * (width - done), "dim")
        bar.append(f" {clock(total)}")
        if loop := self.player.loop_ms:
            for edge, mark in zip(loop, "[]", strict=True):
                at = len(clock(now)) + 1 + min(width - 1, edge * width // max(1, total))
                bar.plain = bar.plain[:at] + mark + bar.plain[at + 1 :]
        self.query_one("#bar", Static).update(bar)
        self.query_one("#keys", Static).update(t("tui.keys_sync" if self._sync else "tui.keys"))

    # -- transport -------------------------------------------------------------------------------------------

    def action_play_pause(self) -> None:
        if self._countdown_ends is not None:
            self._countdown_ends = None
        elif self.player.state == "playing":
            self.player.pause()
        elif self._film and (self.player.state == "ended" or self.player.position_ms() == self._from):
            self._begin_take()
        else:
            self._play()
        self._last_key = None

    def action_seek(self, delta: int) -> None:
        self.player.seek_by(delta)
        self._tap_line = None

    def action_restart(self) -> None:
        self.player.seek(self._from)
        self._tap_line = None
        if self._film:
            self._begin_take()

    def action_volume(self, delta: float) -> None:
        self.player.set_volume(round(self.player.volume + delta, 2))
        if not self._film:
            self.notify(t("tui.volume", n=round(self.player.volume * 100)), timeout=1.5)

    def action_mute(self) -> None:
        self.player.set_muted(not self.player.muted)
        if not self._film:
            self.notify(t("tui.muted" if self.player.muted else "tui.unmuted"), timeout=1.5)

    def action_speed(self, step: int) -> None:
        i = min(range(len(SPEEDS)), key=lambda k: abs(SPEEDS[k] - self.player.speed))
        self.player.set_speed(SPEEDS[max(0, min(len(SPEEDS) - 1, i + step))])
        self._last_key = None

    def action_mark_a(self) -> None:
        self._mark_a = self.player.position_ms()
        self.notify(t("tui.mark_a", at=clock_ms(self._mark_a)), timeout=2)

    def action_mark_b(self) -> None:
        end = self.player.position_ms()
        if self._mark_a is None or end - self._mark_a < 300:
            self.notify(t("tui.need_a"), severity="warning", timeout=3)
            return
        self._from = self._lyrics_from = self._mark_a
        self._keep_to(self._mark_a, end)
        self.player.seek(self._mark_a)
        self.notify(t("tui.loop", a=clock_ms(self._mark_a), b=clock_ms(end)), timeout=3)

    def action_loop(self) -> None:
        self.player.set_loop(None)
        self._from = self._lyrics_from = 0
        self._last_key = None

    def action_line(self, step: int) -> None:
        """To the next line or marker, or back to the one being heard and then the one before."""
        now = self.player.position_ms()
        stops = sorted({r.start_ms for r in self.timeline.cues} | {m.t_ms for m in self.history.project.markers})
        found = [x for x in stops if x > now + 50] if step > 0 else [x for x in stops if x < now - 700][-1:]
        if found:
            self.action_seek(found[0] - now)

    # -- look ------------------------------------------------------------------------------------------------

    def action_theme(self, step: int) -> None:
        ids = [x.id for x in self.history.project.all_themes()]
        i = ids.index(self.look.id) if self.look.id in ids else 0
        self._theme_id = ids[(i + step) % len(ids)]
        self.history.apply(replace(self.history.project, theme_id=self._theme_id), t("edit.theme"), "theme")
        self._refresh_project()
        self._apply_classes()

    def action_calm(self) -> None:
        self.reduced = not self.reduced
        self._refresh_project()

    def action_visualizer(self) -> None:
        self.show_levels = not self.show_levels
        self._last_key = None

    # -- film mode -------------------------------------------------------------------------------------------

    def _enter_film(self, start: bool) -> None:
        self._film, self._sync = True, False
        self.player.pause()
        self.player.seek(self._from)
        self._apply_classes()
        if self.player.loop_ms:
            self._keep_to(*self.player.loop_ms)
        self.notify(t("tui.film_only" if self.capture else "tui.film"), timeout=2.5)
        if start:
            self._begin_take()

    def _begin_take(self) -> None:
        self.player.pause()
        self.player.stop()  # also after the end of a single take, when seeking alone would start playing
        self.player.seek(self._from)
        wanted = self.shown.countdown_s
        self._countdown_ends = time.monotonic() + (self.history.project.film.countdown_s if wanted is None else wanted)
        self._last_key = None

    def action_big(self) -> None:
        self.shown = replace(self.shown, big=not self.shown.big)
        self._refresh_project()

    def action_title(self) -> None:
        self.shown = replace(self.shown, title=not self.shown.title)

    def action_progress(self) -> None:
        self.shown = replace(self.shown, progress=not self.shown.progress)

    def action_layout(self) -> None:
        order: tuple[Layout, ...] = ("auto", "full", "beside")
        self.shown = replace(self.shown, layout=order[(order.index(self.shown.layout) + 1) % 3])

    def action_film(self) -> None:
        self.capture = None
        if self._film:
            self.action_leave()
        else:
            self._enter_film(True)

    def action_leave(self) -> None:
        if self.capture is not None:
            self.action_quit_safely()
            return
        self._countdown_ends = None
        if self._film and self.player.loop_ms:
            self.player.set_loop(*self.player.loop_ms)
        if self._film or self._sync:
            self._film = self._sync = False
            self._apply_classes()
            self._last_key = None

    # -- tap sync --------------------------------------------------------------------------------------------

    def action_sync(self) -> None:
        self._sync, self._film = not self._sync, False
        self._tap_line = None
        self._apply_classes()

    def _next_line(self) -> str | None:
        """The line the next tap belongs to: the first one without time, or the first after the playhead."""
        if self._tap_line is not None:
            return self._tap_line
        cues = self.history.project.lyrics.cues
        for cue in cues:
            if cue.start_ms is None:
                return cue.id
        now = self.player.position_ms()
        upcoming = [r for r in self.timeline.cues if r.start_ms >= now - 300]
        return upcoming[0].cue.id if upcoming else None

    def action_tap(self) -> None:
        if not self._sync:
            return
        target = self._next_line()
        if target is None:
            self.notify(t("tui.sync_done"), timeout=3)
            return
        project = editing.tap_line(self.history.project, target, self.player.position_ms())
        self.history.apply(project, t("edit.tap"))
        self._refresh_project()
        i = project.lyrics.index(target)
        self._tap_line = project.lyrics.cues[i + 1].id if i + 1 < len(project.lyrics.cues) else None
        if self._tap_line is None:
            self.notify(t("tui.sync_done"), timeout=3)

    def action_tap_word(self) -> None:
        now = self.player.position_ms()
        active = self.timeline.active_at(now)
        if not self._sync or not active:
            return
        self.history.apply(editing.tap_word(self.history.project, active[0].cue.id, now), t("edit.tap_word"))
        self._refresh_project()

    def _sync_view(self, width: int, height: int, now: int) -> Group:
        """A plain list: times, the line being heard, and the one waiting for the next tap."""
        cues = self.history.project.lyrics.cues
        target = self._next_line()
        heard = {r.cue.id for r in self.timeline.active_at(now)}
        focus = next((i for i, c in enumerate(cues) if c.id == target), len(cues) - 1)
        first = max(0, min(focus - height // 2, len(cues) - height))
        rows = []
        for cue in cues[first : first + height]:
            stamp = clock_ms(cue.start_ms) if cue.start_ms is not None else "  --:--  "
            mark = "▸" if cue.id == target else ("♪" if cue.id in heard else " ")
            row = Text(f" {mark} {stamp:>10}  {cue.text or '···'}", no_wrap=True, overflow="ellipsis")
            if cue.id == target:
                row.stylize(f"bold {self.look.palette.accent}" if self.colorful else "bold reverse")
            elif cue.id not in heard:
                row.stylize("dim")
            rows.append(row)
        return Group(*rows)

    def action_offset(self, delta: int) -> None:
        project = editing.set_global_offset(self.history.project, self.history.project.global_offset_ms + delta)
        self.history.apply(project, t("edit.offset"), "offset")
        self._refresh_project()

    def action_undo(self) -> None:
        if self.history.undo():
            self._after_history()

    def action_redo(self) -> None:
        if self.history.redo():
            self._after_history()

    def _after_history(self) -> None:
        self._theme_id = self.history.project.theme_id
        self._tap_line = None
        self._refresh_project()
        self._apply_classes()

    # -- files -----------------------------------------------------------------------------------------------

    def _save_target(self) -> Path:
        if self.workspace.project_file is not None:
            return self.workspace.project_file
        media = self.history.project.media
        folder = Path(media.path).parent if media and Path(media.path).is_absolute() else Path.cwd()
        name = projects.default_name(self.history.project.title)
        target, n = folder / name, 2
        while target.exists():  # never overwrite a project that was not the one opened
            target = folder / name.replace(projects.SUFFIX, f"-{n}{projects.SUFFIX}")
            n += 1
        return target

    def action_save(self) -> None:
        target = self._save_target()
        try:
            projects.save(self.history.project, target, base=self.workspace.project_file)
        except LyrittyError as exc:
            self.notify(explain(exc), severity="error", markup=False)
            return
        old, self.workspace.project_file = self.workspace.project_file, target
        self.history.rewrite(lambda p: projects.rebase(p, old, target))
        self.history.mark_saved()
        self._refresh_project()
        prefs.save(prefs.remember(prefs.load(), target))
        self.notify(t("tui.saved", name=target.name), markup=False)

    def action_help(self) -> None:
        self.push_screen(Help())

    def action_quit_safely(self) -> None:
        if self.history.dirty and not self._confirm_quit:
            self._confirm_quit = True
            self.set_timer(4, self._forget_quit)
            self.notify(t("tui.quit_unsaved"), severity="warning", timeout=4)
            return
        with contextlib.suppress(Exception):
            self.player.close()
        self.exit()

    def _forget_quit(self) -> None:
        self._confirm_quit = False
