"""Main window: the piece on top, the tape under it, and every action also on the keyboard."""

from __future__ import annotations

import base64
import contextlib
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import QByteArray, QEvent, QObject, QSize, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QKeyEvent,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
    QStyle,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from lyritty import __version__
from lyritty import settings as prefs
from lyritty.audio.decode import SUFFIXES as AUDIO
from lyritty.audio.player import SPEEDS
from lyritty.domain import editing
from lyritty.domain.project import Project
from lyritty.errors import InputError, LyrittyError
from lyritty.i18n import explain, explain_code, hint, t
from lyritty.lyrics.files import EXPORT_FORMATS, IMPORT_SUFFIXES, export_lyrics, parse_text
from lyritty.render.pipeline import Job, still
from lyritty.render.spec import profile
from lyritty.storage import projects
from lyritty.storage.files import write_atomic
from lyritty.studio import anim, style
from lyritty.studio.chrome import DEMO, Stage, StartPage, TopBar
from lyritty.studio.clips import ClipsPanel
from lyritty.studio.dialogs import PasteDialog, SearchDialog, SettingsDialog
from lyritty.studio.document import Document, Task, untitled_path
from lyritty.studio.export import ExportDialog
from lyritty.studio.icons import icon
from lyritty.studio.lines import LineInspector, LinesView
from lyritty.studio.look import LookPanel
from lyritty.studio.piece import PiecePanel
from lyritty.studio.preview import FilmWindow
from lyritty.studio.tape import Tape
from lyritty.studio.tutorial import Tutorial
from lyritty.studio.widgets import Button, heading, muted, primary, quiet, timecode
from lyritty.workspace import Workspace, background_path, open_path


class Window(QMainWindow):
    def __init__(self, settings: prefs.Settings, workspace: Workspace | None = None) -> None:
        super().__init__()
        self.doc = Document(workspace or Workspace(Project()), settings)
        self._task: Task | None = None
        self.film: FilmWindow | None = None
        self.setAcceptDrops(True)
        self.resize(1320, 860)
        self.setMinimumSize(1000, 600)
        self._accent = ""
        anim.set_enabled(not settings.reduced_motion)

        self.lines, self.inspector = LinesView(self.doc), LineInspector(self.doc)
        self.tape = Tape(self.doc)
        self.look, self.clips, self.piece = LookPanel(self.doc), ClipsPanel(self.doc), PiecePanel(self.doc)
        self.tabs = QTabWidget()
        pages: list[QScrollArea] = []
        for widget, name in (
            (self.inspector, "tab_line"),
            (self.look, "tab_look"),
            (self.clips, "tab_clips"),
            (self.piece, "tab_piece"),
        ):
            if isinstance(widget, QScrollArea):
                page: QScrollArea = widget
            else:
                page = QScrollArea()
                page.setWidgetResizable(True)
                page.setWidget(widget)
            page.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            for form in page.findChildren(QFormLayout):
                form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            for combo in page.findChildren(QComboBox):
                combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
                combo.setMinimumContentsLength(8)
            self.tabs.addTab(page, t(f"st.{name}"))
            pages.append(page)
        bar = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
        self.tabs.setMinimumWidth(
            max(340, *(w.minimumSizeHint().width() + bar + 2 for p in pages if (w := p.widget())))
        )
        self._tab = 0
        self.tabs.currentChanged.connect(self._tab_changed)
        self.lines.setMinimumWidth(240)

        self.top = TopBar()
        self.setMenuWidget(self.top)
        self._build_actions()
        self._fill_top()
        self.stage = Stage(self.doc, [self._icon(self.a_guides, "guides"), self._icon(self.a_focus, "focus")])
        self.preview = self.stage.preview
        self.left = self._lines_side()
        self.middle = QSplitter()
        self.middle.setHandleWidth(1)
        for widget_, stretch in ((self.left, 3), (self.stage, 5), (self.tabs, 3)):
            self.middle.addWidget(widget_)
            self.middle.setStretchFactor(self.middle.count() - 1, stretch)
            self.middle.setCollapsible(self.middle.count() - 1, False)
        self.middle.setSizes([330, 600, 360])
        lower = QWidget()
        low = QVBoxLayout(lower)
        low.setContentsMargins(0, 0, 0, 0)
        low.setSpacing(0)
        low.addLayout(self._transport())
        low.addWidget(self.tape, 1)
        self.vertical = QSplitter(Qt.Orientation.Vertical)
        self.vertical.setHandleWidth(1)
        self.vertical.addWidget(self.middle)
        self.vertical.addWidget(lower)
        self.vertical.setStretchFactor(0, 3)
        self.vertical.setStretchFactor(1, 1)
        self.vertical.setChildrenCollapsible(False)
        self.vertical.setSizes([560, 230])
        editor = QWidget()
        box = QVBoxLayout(editor)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.vertical)
        self.start = StartPage(self)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.start)
        self.pages.addWidget(editor)
        self.tutorial = Tutorial(self)
        central = QWidget()
        stack = QVBoxLayout(central)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(0)
        stack.addWidget(self.tutorial)
        stack.addWidget(self.pages, 1)
        self.setCentralWidget(central)
        self.drop_hint = QLabel(t("st.drop"), self)
        self.drop_hint.setObjectName("drop")
        self.drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_hint.hide()
        self._restore_layout()
        self.statusBar().setSizeGripEnabled(False)

        self.doc.changed.connect(self._refresh)
        self.doc.opened.connect(self._opened)
        self.doc.range_changed.connect(self._refresh_range)
        self.doc.refused.connect(lambda exc: self.say(explain(exc), 12_000))
        self.doc.went_silent.connect(lambda exc: self.say(f"{explain(exc)} {t('tui.silent_fallback')}", 12_000))
        self.tape.status.connect(lambda m: self.say(m, 2500))
        self.lines.picked.connect(self._line_picked)
        self.clips.play_clip.connect(self._play_clip)
        self.piece.film.clicked.connect(self.film_mode)
        self._heard = QTimer(self)
        self._heard.setInterval(50)
        self._heard.timeout.connect(self._tick)
        self._heard.start()
        if (app := QApplication.instance()) is not None:
            app.installEventFilter(self)
        self.show_editor(workspace is not None)
        self._refresh()
        self._refresh_range()
        if workspace is not None:
            self._report(workspace)

    # -- construction ----------------------------------------------------------------------------------------

    def _act(
        self,
        menu: QMenu,
        key: str,
        run: Callable[..., Any],
        keys: str | list[str] = "",
        *,
        check: bool = False,
        piece: bool = True,
    ) -> QAction:
        action = QAction(t(f"st.{key}"), self)
        action.setCheckable(check)
        action.setShortcuts([QKeySequence(k) for k in ([keys] if isinstance(keys, str) else keys) if k])
        (action.toggled if check else action.triggered).connect((lambda on: run(on)) if check else (lambda: run()))
        menu.addAction(action)
        self.addAction(action)
        if piece:
            self._needs_piece.append(action)
        return action

    def _build_actions(self) -> None:
        self._needs_piece: list[QAction] = []
        bar = self.top.menu
        m = bar.addMenu(t("st.m_file"))
        self._act(m, "open", self.choose_file, "Ctrl+O", piece=False)
        self.m_recent = m.addMenu(t("st.recent"))
        self.m_recent.aboutToShow.connect(self._fill_recent)
        self._act(m, "paste", self.paste_lyrics, "Ctrl+Shift+V", piece=False)
        self._act(m, "search", self.search_lyrics, piece=False)
        m.addSeparator()
        self.a_save = self._act(m, "save", self.save, "Ctrl+S")
        self._act(m, "save_as", self.save_as, "Ctrl+Shift+S")
        m.addSeparator()
        self._act(m, "import_lyrics", self.import_lyrics)
        self._act(m, "set_audio", self.choose_audio)
        self._act(m, "export_lyrics", self.export_lyrics)
        self._act(m, "bundle", self.save_bundle)
        m.addSeparator()
        self._act(m, "settings", self.open_settings, "Ctrl+,", piece=False)
        self._act(m, "quit", self.close, "Ctrl+Q", piece=False)

        m = bar.addMenu(t("st.m_edit"))
        self.a_undo = self._act(m, "undo", self.doc.history.undo, "Ctrl+Z")
        self.a_redo = self._act(m, "redo", self.doc.history.redo, ["Ctrl+Y", "Ctrl+Shift+Z"])
        m.addSeparator()
        self._act(m, "insert_line", self.insert_line, "Ctrl+I")
        self.a_delete = self._act(m, "delete_lines", self.delete_lines, "Delete")
        self._act(m, "line_up", lambda: self.move_line(-1), "Ctrl+Up")
        self._act(m, "line_down", lambda: self.move_line(1), "Ctrl+Down")
        m.addSeparator()
        self._act(m, "all_earlier", lambda: self.shift_all(-50), "[")
        self._act(m, "all_later", lambda: self.shift_all(50), "]")
        m.addSeparator()
        self._act(m, "marker", self.add_marker, "M")
        self.m_markers = m.addMenu(t("st.markers"))
        self.m_markers.aboutToShow.connect(self._fill_markers)

        m = bar.addMenu(t("st.m_play"))
        self.a_play = self._act(m, "play", self.doc.play_pause, "Space")
        self.a_start = self._act(m, "to_start", self.to_start, "Home")
        self._act(m, "back", lambda: self.doc.player.seek_by(-100), ",")
        self._act(m, "forward", lambda: self.doc.player.seek_by(100), ".")
        m.addSeparator()
        self.a_in = self._act(m, "set_in", self.set_in, "I")
        self.a_out = self._act(m, "set_out", self.set_out, "O")
        self.a_loop = self._act(m, "loop", self.set_loop, "L", check=True)
        self._act(m, "clear_range", lambda: self.doc.set_range(None, None), "Ctrl+Shift+A")
        m.addSeparator()
        self.a_sync = self._act(m, "sync", self._sync_changed, "Y", check=True)
        self.a_tap = self._act(m, "tap", self.tap, ["Return", "Enter"])
        self.a_tap_word = self._act(m, "tap_word", self.tap_word, "W")

        m = bar.addMenu(t("st.m_view"))
        self.a_guides = self._act(m, "guides", self._set_guides, "G", check=True)
        self.a_focus = self._act(m, "focus", self._set_focus, "F", check=True)
        self.a_film = self._act(m, "film", self.film_mode, "F11")
        m.addSeparator()
        self.a_snap = self._act(m, "snap", self._set_snap, "S", check=True)
        self._zoom = [
            self._act(m, "zoom_out", lambda: self.tape.zoom(1 / 1.4), "Ctrl+-"),
            self._act(m, "zoom_fit", self.tape.fit, "Ctrl+0"),
            self._act(m, "zoom_in", lambda: self.tape.zoom(1.4), ["Ctrl+=", "Ctrl++"]),
        ]
        m = bar.addMenu(t("st.m_export"))
        self._act(m, "export_video", self.export_video, "Ctrl+E")
        self._act(m, "export_still", self.export_still)
        self._act(m, "export_clips", lambda: self.tabs.setCurrentIndex(2))
        m = bar.addMenu(t("st.m_help"))
        self._act(m, "tutorial", self.start_tutorial, piece=False)
        self._act(m, "keys", self.show_keys, "F1", piece=False)
        self._act(m, "about", self.about, piece=False)

    def _button(self, action: QAction, text: str = "") -> Button:
        """A button that is its action: same state, same check mark, tooltip with the shortcut."""
        b = Button(text or action.text())
        self._follow(b, action)
        return b

    def _icon(self, action: QAction, name: str) -> Button:
        b = quiet(name, action.text())
        self._follow(b, action)
        return b

    def _follow(self, b: Button, action: QAction) -> None:
        b.setCheckable(action.isCheckable())
        b.clicked.connect(action.trigger)

        def sync() -> None:
            b.setEnabled(action.isEnabled())
            b.setChecked(action.isChecked())
            keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            b.setToolTip(f"{action.text()} ({keys})" if keys else action.text())

        action.changed.connect(sync)
        sync()

    def _fill_top(self) -> None:
        film = self._button(self.a_film, t("st.film_button"))
        film.setIcon(icon("film"))
        self.b_export = primary(t("st.export"))
        self.b_export.setIcon(icon("export", style.ON_ACCENT))
        self.b_export.setToolTip(f"{t('st.export_video')} (Ctrl+E)")
        self.b_export.clicked.connect(self.export_video)
        self._top_buttons = (self._icon(self.a_undo, "undo"), self._icon(self.a_redo, "redo"), film, self.b_export)
        for b in self._top_buttons:
            b.setIconSize(QSize(18, 18))
            self.top.row.addWidget(b)

    def _lines_side(self) -> QWidget:
        side = QWidget()
        side.setObjectName("lines")
        side.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        box = QVBoxLayout(side)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(12, 8, 8, 6)
        head.setSpacing(10)
        head.addWidget(heading(t("st.lyrics")))
        self.count = muted("")
        self.count.setWordWrap(False)
        self.count.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        head.addWidget(self.count, 1)
        head.addWidget(self._button(self.a_sync))
        self.sync_bar = QWidget()
        tap = QVBoxLayout(self.sync_bar)
        tap.setContentsMargins(12, 0, 8, 8)
        self.sync_hint = muted(t("st.sync_hint"))
        row = QHBoxLayout()
        self.b_tap, self.b_word = self._button(self.a_tap), self._button(self.a_tap_word)
        row.addWidget(self.b_tap, 1)
        row.addWidget(self.b_word, 1)
        tap.addWidget(self.sync_hint)
        tap.addLayout(row)
        box.addLayout(head)
        box.addWidget(self.sync_bar)
        box.addWidget(self.lines, 1)
        return side

    def _transport(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(6)
        self.b_play = self._button(self.a_play)
        self.b_play.setMinimumWidth(96)
        self.b_play.setIconSize(QSize(18, 18))
        self._playing: bool | None = None
        self.time = QLabel("0:00.000")
        self.time.setStyleSheet("font-size: 15pt;")
        self.time.setFont(style.mono(15))
        self.time.setMinimumWidth(118)
        self.total = muted("")
        self.total.setWordWrap(False)
        self.speed = QComboBox()
        self.speed.setAccessibleName(t("st.speed"))
        self.speed.setToolTip(t("st.speed_hint"))
        for s in SPEEDS:
            self.speed.addItem(f"{s:g}x", s)
        self.speed.setCurrentIndex(self.speed.findData(1.0))
        self.speed.activated.connect(lambda _: self.doc.player.set_speed(self.speed.currentData()))
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(100)
        self.volume.setFixedWidth(72)
        self.volume.setAccessibleName(t("st.volume"))
        self.volume.setToolTip(t("st.volume"))
        self.volume.valueChanged.connect(lambda v: self.doc.player.set_volume(v / 100))
        loud = QLabel()
        loud.setPixmap(icon("volume", style.MUTED).pixmap(QSize(18, 18)))
        self.range_label = muted("")
        self.range_label.setWordWrap(False)
        row.addWidget(self._icon(self.a_start, "to_start"))
        row.addWidget(self.b_play)
        row.addSpacing(4)
        row.addWidget(self.time)
        row.addWidget(self.total)
        row.addSpacing(10)
        for a in (self.a_in, self.a_out):
            row.addWidget(self._button(a))
        row.addWidget(self._icon(self.a_loop, "loop"))
        row.addWidget(self.range_label)
        row.addStretch(1)
        row.addWidget(self.speed)
        row.addWidget(loud)
        row.addWidget(self.volume)
        row.addSpacing(8)
        row.addWidget(self._icon(self.a_snap, "snap"))
        for a, name in zip(self._zoom, ("zoom_out", "fit", "zoom_in"), strict=True):
            row.addWidget(self._icon(a, name))
        return row

    def _restore_layout(self) -> None:
        """Window place and dividers from last time. Qt ignores values that no longer fit the screen."""
        s = self.doc.settings
        for target, saved in zip((self.middle, self.vertical), s.dividers, strict=False):
            with contextlib.suppress(ValueError):
                target.restoreState(QByteArray(base64.b64decode(saved, validate=True)))
                target.setHandleWidth(1)
        with contextlib.suppress(ValueError):
            if s.window:
                self.restoreGeometry(QByteArray(base64.b64decode(s.window, validate=True)))
        self.a_snap.setChecked(s.snap)

    def _keep_layout(self) -> None:
        def text(data: QByteArray) -> str:
            return base64.b64encode(bytes(data.data())).decode()

        self.a_focus.setChecked(False)  # hidden panels are a view of the moment, not a layout
        self.doc.settings = replace(
            self.doc.settings,
            window=text(self.saveGeometry()),
            dividers=(text(self.middle.saveState()), text(self.vertical.saveState())),
        )

    # -- state to view ---------------------------------------------------------------------------------------

    def show_editor(self, on: bool) -> None:
        if self.pages.currentIndex() != int(on):
            anim.crossfade(self.pages, lambda: self.pages.setCurrentIndex(int(on)))
        for a in self._needs_piece:
            a.setEnabled(on)
        for b in self._top_buttons:
            b.setVisible(on)
        if on:
            self._refresh()
            self._sync_changed(self.a_sync.isChecked())
        else:
            self.start.refresh()
            self.start.b_open.setFocus()

    @property
    def editing(self) -> bool:
        return self.pages.currentIndex() == 1

    def _refresh(self) -> None:
        p, h = self.doc.project, self.doc.history
        name = self.doc.workspace.project_file.name if self.doc.workspace.project_file else self.doc.workspace.title
        self.setWindowTitle(f"{name}[*] - LyriTTY" if self.editing else "LyriTTY Studio")
        self.setWindowModified(self.editing and self.doc.dirty)
        on_disk = self.doc.workspace.project_file is not None
        self.top.piece.show_piece(name if self.editing else "", unsaved=self.doc.dirty, on_disk=on_disk)
        cues = p.lyrics.cues
        untimed = sum(not c.is_timed for c in cues)
        self.count.setText(t("st.count_untimed", n=len(cues), left=untimed) if untimed else t("st.count", n=len(cues)))
        self.count.setToolTip(self.count.text())
        self.a_undo.setEnabled(self.editing and h.undo_label is not None)
        self.a_redo.setEnabled(self.editing and h.redo_label is not None)
        self.a_undo.setText(f"{t('st.undo')}: {h.undo_label}" if h.undo_label else t("st.undo"))
        self.a_redo.setText(f"{t('st.redo')}: {h.redo_label}" if h.redo_label else t("st.redo"))
        accent = style.readable_accent(p.theme().palette.accent)
        if accent != self._accent:
            self._accent = self.lines.lines.accent = self.tape.accent = accent
            self.lines.viewport().update()
            self.tape.update()
        self.total.setText(f"/ {timecode(self.doc.player.duration_ms).split('.')[0]}")

    def _refresh_range(self) -> None:
        span = self.doc.range_ms
        self.a_loop.setEnabled(self.editing and span is not None)
        if span is None:
            self.a_loop.setChecked(False)
        self.range_label.setText(f"{(span[1] - span[0]) / 1000:.2f} s" if span else "")

    def _opened(self) -> None:
        self.lines.lines.sync()
        self.a_loop.setChecked(False)
        self.speed.setCurrentIndex(self.speed.findData(1.0))
        self.doc.player.set_volume(self.volume.value() / 100)
        self.show_editor(True)

    def _tick(self) -> None:
        self.tutorial.refresh()
        if not self.editing:
            return
        if self.doc.player.paused_by_lost_device():
            self.say(t("player.device_lost"), 12_000)
        now = self.doc.player.position_ms()
        self.time.setText(timecode(now))
        playing = self.doc.player.state == "playing"
        if playing != self._playing:
            self._playing = playing
            self.b_play.setText(t("st.pause") if playing else t("st.play"))
            self.b_play.setIcon(icon("pause" if playing else "play"))
        heard = {r.cue.id for r in self.doc.timeline.active_at(now)}
        self.lines.lines.set_heard(heard)

    def say(self, message: str, ms: int = 5000) -> None:
        self.statusBar().showMessage(message, ms)

    def fail(self, exc: LyrittyError) -> None:
        QMessageBox.warning(self, "LyriTTY", explain(exc) + (f"\n\n{hint(exc)}" if exc.hint else ""))

    def _report(self, ws: Workspace) -> None:
        """Import problems, once, in words. Notes that need no action stay out of the way."""
        notes = [d for d in ws.diagnostics if d.level != "info"]
        if not notes:
            return
        lines = [explain_code(d.code, d.message) + (f" ({t('tui.line')} {d.line})" if d.line else "") for d in notes]
        text = "\n".join(lines[:12]) + (f"\n{t('st.more', n=len(lines) - 12)}" if len(lines) > 12 else "")
        missing = any(d.code in ("media-missing", "media-unreadable") for d in notes)
        box = QMessageBox(QMessageBox.Icon.Warning, "LyriTTY", text, parent=self)
        box.addButton(QMessageBox.StandardButton.Ok)
        relink = box.addButton(t("st.relink"), QMessageBox.ButtonRole.ActionRole) if missing else None
        box.exec()
        if relink is not None and box.clickedButton() is relink:
            self.choose_audio()

    # -- files -----------------------------------------------------------------------------------------------

    def _run(self, work: Callable[[], Any], done: Callable[[Any], None], message: str) -> None:
        if self._task is not None and self._task.isRunning():
            self.say(t("st.busy"))
            return
        self.say(message, 0)
        self.pages.setEnabled(False)
        self._task = Task(work, self)

        def finish(then: Callable[[Any], None]) -> Callable[[Any], None]:
            def slot(value: Any) -> None:
                self.pages.setEnabled(True)
                self.statusBar().clearMessage()
                then(value)

            return slot

        self._task.done.connect(finish(done), Qt.ConnectionType.QueuedConnection)
        self._task.failed.connect(finish(self.fail), Qt.ConnectionType.QueuedConnection)
        self._task.start()

    def choose_file(self) -> None:
        kinds = " ".join(f"*{s}" for s in (*AUDIO, *IMPORT_SUFFIXES, projects.SUFFIX, ".json"))
        name, _ = QFileDialog.getOpenFileName(self, t("st.open"), "", f"{t('st.any_file')} ({kinds})")
        if name:
            self.open_file(Path(name))

    def open_file(self, path: Path) -> None:
        if not self.confirm_leave():
            return

        def work() -> Workspace:
            ws = open_path(path)
            ws.analysis()
            return ws

        self._run(work, lambda ws: self._take(ws, path), t("st.opening", name=path.name))

    def _take(self, ws: Workspace, path: Path | None) -> None:
        self.doc.discard_autosave()
        rescued = projects.recoverable(ws.project_file) if ws.project_file else None
        self.doc.open(ws)
        if rescued is not None and rescued != ws.project:
            answer = QMessageBox.question(self, "LyriTTY", t("st.recover_question"))
            if answer == QMessageBox.StandardButton.Yes:
                self.doc.apply(replace(rescued, media=ws.project.media), t("edit.recover"))
            else:
                self.doc.discard_autosave()
        if path is not None and path != DEMO:
            self.doc.settings = prefs.remember(self.doc.settings, path)
            prefs.save(self.doc.settings)
        self._report(ws)
        self.lines.setFocus()

    def recover_untitled(self) -> None:
        project = projects.recoverable(untitled_path())
        if project is None:
            return

        def work() -> Workspace:
            ws = Workspace(project)
            audio = projects.media_path(project, None)
            if audio is not None and audio.is_file():
                ws.attach_audio(audio)
                ws.analysis()
            return ws

        def take(ws: Workspace) -> None:
            blank = Workspace(Project(), audio=ws.audio)
            blank._analysis = ws._analysis
            self.doc.open(blank)
            self.doc.apply(ws.project, t("edit.recover"))
            self.show_editor(True)

        self._run(work, take, t("st.opening", name=project.title))

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls() and any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()
            self.drop_hint.setGeometry(self.rect().adjusted(24, 24, -24, -24))
            self.drop_hint.show()
            self.drop_hint.raise_()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self.drop_hint.hide()

    def dropEvent(self, event: QDropEvent) -> None:
        self.drop_hint.hide()
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        event.acceptProposedAction()
        self.drop(paths)

    def drop(self, paths: list[Path]) -> None:
        """Song and lyrics together open as a pair; the missing half completes the open piece."""
        audio = next((p for p in paths if p.suffix.lower() in AUDIO), None)
        words = next((p for p in paths if p.suffix.lower() in IMPORT_SUFFIXES), None)
        if audio and words:
            if self.confirm_leave():
                self._run(
                    lambda: open_path(audio, words), lambda ws: self._take(ws, audio), t("st.opening", name=audio.name)
                )
        elif audio and self.editing and self.doc.workspace.audio is None:
            self.set_audio(audio)
        elif words and self.editing and not self.doc.project.lyrics.cues:
            self.load_lyrics(words)
        elif paths:
            self.open_file(paths[0])

    def _fill_recent(self) -> None:
        self.m_recent.clear()
        for path in self.doc.settings.recent:
            self.m_recent.addAction(Path(path).name, partial(self.open_file, Path(path))).setToolTip(path)
        if not self.doc.settings.recent:
            self.m_recent.addAction(t("st.recent_none")).setEnabled(False)

    def _new_lyrics(self, change: Callable[[Workspace], None]) -> None:
        """Replace the words of the open piece as one undoable step, or start a new piece with them."""
        try:
            if self.editing:
                ws = Workspace(self.doc.project, audio=self.doc.workspace.audio)
                change(ws)
                self.doc.apply(ws.project, t("edit.import"))
                self._report(ws)
            else:
                ws = Workspace(Project())
                change(ws)
                project, ws.project = ws.project, Project()
                self.doc.open(ws)
                self.doc.apply(project, t("edit.import"))
                self._refresh()
                self._report(ws)
        except LyrittyError as exc:
            self.fail(exc)

    def paste_lyrics(self) -> None:
        dialog = PasteDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.text.toPlainText().strip():
            self.use_text(dialog.text.toPlainText())

    def use_text(self, text: str) -> None:
        self._new_lyrics(lambda ws: ws.use_lyrics(parse_text(text, ".txt")))

    def import_lyrics(self) -> None:
        kinds = " ".join(f"*{s}" for s in IMPORT_SUFFIXES)
        name, _ = QFileDialog.getOpenFileName(self, t("st.import_lyrics"), "", f"{t('st.lyrics_files')} ({kinds})")
        if name:
            self.load_lyrics(Path(name))

    def load_lyrics(self, path: Path) -> None:
        self._new_lyrics(lambda ws: ws.attach_lyrics(path))

    def search_lyrics(self) -> None:
        p = self.doc.project
        length = self.doc.workspace.audio.duration_ms if self.doc.workspace.audio else None
        dialog = SearchDialog(p.title, p.artist, length, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.chosen is not None:
            self.use_text(dialog.chosen.text)

    def choose_audio(self) -> None:
        kinds = " ".join(f"*{s}" for s in AUDIO)
        name, _ = QFileDialog.getOpenFileName(self, t("st.set_audio"), "", f"{t('st.audio_files')} ({kinds})")
        if name:
            self.set_audio(Path(name))

    def set_audio(self, path: Path) -> None:
        project, file = self.doc.project, self.doc.workspace.project_file

        def work() -> tuple[Workspace, bool]:
            ws = Workspace(project, file)
            same = ws.attach_audio(path)
            ws.analysis()
            return ws, same

        def take(result: tuple[Workspace, bool]) -> None:
            ws, same = result
            self.doc.attach_audio(ws)
            if not same:
                QMessageBox.information(self, "LyriTTY", explain_code("media-changed", ""))

        self._run(work, take, t("st.opening", name=path.name))

    def save(self) -> bool:
        path = self.doc.workspace.project_file
        return self._save_to(path) if path is not None else self.save_as()

    def save_as(self) -> bool:
        p = self.doc.project
        folder = (
            Path(p.media.path).parent if p.media and Path(p.media.path).is_absolute() else Path.home() / "Documents"
        )
        if self.doc.workspace.project_file:
            folder = self.doc.workspace.project_file.parent
        name, _ = QFileDialog.getSaveFileName(
            self, t("st.save_as"), str(folder / projects.default_name(p.title)), f"LyriTTY (*{projects.SUFFIX})"
        )
        if not name:
            return False
        path = Path(name)
        if not path.name.endswith(projects.SUFFIX):
            path = path.with_name(path.name.removesuffix(".json").removesuffix(".lyritty") + projects.SUFFIX)
            if path.exists() and QMessageBox.question(self, "LyriTTY", t("st.replace_question", name=path.name)) != (
                QMessageBox.StandardButton.Yes
            ):
                return False
        return self._save_to(path)

    def _save_to(self, path: Path) -> bool:
        try:
            self.doc.save(path)
        except LyrittyError as exc:
            self.fail(exc)
            return False
        self.doc.settings = prefs.remember(self.doc.settings, path)
        prefs.save(self.doc.settings)
        self.say(t("tui.saved", name=path.name))
        return True

    def save_bundle(self) -> None:
        if (self.doc.dirty or self.doc.workspace.project_file is None) and not self.save():
            return
        file = self.doc.workspace.project_file
        if file is None:
            return
        media = QMessageBox.question(self, t("st.bundle"), t("st.bundle_question")) == QMessageBox.StandardButton.Yes
        target = file.with_name(file.name.removesuffix(projects.SUFFIX) + projects.BUNDLE_SUFFIX)
        name, _ = QFileDialog.getSaveFileName(self, t("st.bundle"), str(target), f"LyriTTY (*{projects.BUNDLE_SUFFIX})")
        if name:
            try:
                projects.bundle(self.doc.project, file, Path(name), include_media=media, overwrite=True)
                self.say(t("tui.saved", name=Path(name).name))
            except LyrittyError as exc:
                self.fail(exc)

    def export_lyrics(self) -> None:
        kinds = ";;".join(f"{f.upper()} (*.{f})" for f in EXPORT_FORMATS)
        name, picked = QFileDialog.getSaveFileName(self, t("st.export_lyrics"), "", kinds)
        if not name:
            return
        path = Path(name)
        fmt = path.suffix.lower().lstrip(".") or picked.split(" ")[0].lower()
        try:
            text, lost = export_lyrics(
                self.doc.project.lyrics,
                fmt,
                duration_ms=self.doc.project.duration_ms,
                offset_ms=self.doc.project.global_offset_ms,
            )
            write_atomic(path if path.suffix else path.with_suffix(f".{fmt}"), text.encode())
        except LyrittyError as exc:
            self.fail(exc)
            return
        self.say(" ".join([t("tui.saved", name=path.name), *(explain_code(d.code, d.message) for d in lost)]), 10_000)

    def confirm_leave(self) -> bool:
        if not self.editing or not self.doc.dirty:
            return True
        box = QMessageBox(QMessageBox.Icon.Question, "LyriTTY", t("st.unsaved_question"), parent=self)
        keep = box.addButton(t("st.save"), QMessageBox.ButtonRole.AcceptRole)
        drop = box.addButton(t("st.dont_save"), QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(t("st.cancel"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is keep:
            return self.save()
        return box.clickedButton() is drop

    # -- editing ---------------------------------------------------------------------------------------------

    def _first_selected(self) -> int | None:
        return self.doc.project.lyrics.index(self.doc.selection[0]) if self.doc.selection else None

    def insert_line(self) -> None:
        """After the selected line, at the current time when that keeps the order."""
        cues, row, now = self.doc.project.lyrics.cues, self._first_selected(), self.doc.player.position_ms()
        at = len(cues) if row is None else row + 1
        before = next((c.start_ms for c in reversed(cues[:at]) if c.start_ms is not None), 0)
        after = next((c.start_ms for c in cues[at:] if c.start_ms is not None), None)
        now -= self.doc.project.global_offset_ms
        start = now if before <= now and (after is None or now <= after) else None
        project, new = editing.insert_cue(self.doc.project, at, "", start)
        self.doc.apply(project, t("edit.insert"))
        self.doc.select([new])
        self.tabs.setCurrentIndex(0)
        self.inspector.text.setFocus()

    def delete_lines(self) -> None:
        if self.doc.selection:
            row = self._first_selected() or 0
            self.doc.apply(editing.delete_cues(self.doc.project, self.doc.selection), t("edit.delete"))
            cues = self.doc.project.lyrics.cues
            self.doc.select([cues[min(row, len(cues) - 1)].id] if cues else [])

    def move_line(self, step: int) -> None:
        row = self._first_selected()
        if row is not None and len(self.doc.selection) == 1 and 0 <= row + step < len(self.doc.project.lyrics.cues):
            chosen = self.doc.selection
            self.doc.apply(editing.move_cue(self.doc.project, chosen[0], row + step), t("edit.reorder"))
            self.doc.select(chosen)

    def shift_all(self, delta: int) -> None:
        offset = max(-600_000, min(600_000, self.doc.project.global_offset_ms + delta))
        self.doc.apply(editing.set_global_offset(self.doc.project, offset), t("edit.offset"), "global")
        self.say(f"{t('st.global_offset')}: {offset:+d} ms")

    def add_marker(self) -> None:
        try:
            self.doc.apply(editing.add_marker(self.doc.project, self.doc.player.position_ms()), t("st.marker"))
        except InputError as exc:
            self.doc.refused.emit(exc)

    def _fill_markers(self) -> None:
        self.m_markers.clear()
        for m in self.doc.project.markers:
            sub = self.m_markers.addMenu(m.name or timecode(m.t_ms))
            sub.addAction(t("st.marker_go"), partial(self.doc.player.seek, m.t_ms))
            sub.addAction(t("st.marker_remove"), partial(self.remove_marker, m.id))
        if not self.doc.project.markers:
            self.m_markers.addAction(t("st.markers_none")).setEnabled(False)

    def remove_marker(self, marker_id: str) -> None:
        self.doc.apply(editing.remove_marker(self.doc.project, marker_id), t("st.marker_remove"))

    # -- playing and tapping ---------------------------------------------------------------------------------

    def to_start(self) -> None:
        self.doc.player.seek(self.doc.range_ms[0] if self.doc.range_ms else 0)

    def _line_picked(self, cue_id: str) -> None:
        """Choosing a line while stopped shows it."""
        if self.doc.player.state != "playing" and not self.a_sync.isChecked():
            for r in self.doc.timeline.cues:
                if r.cue.id == cue_id:
                    self.doc.player.seek(max(0, r.start_ms))

    def _play_clip(self, clip: Any) -> None:
        self.doc.player.seek(clip.start_ms)

    def set_in(self) -> None:
        now = self.doc.player.position_ms()
        end = self.doc.range_ms[1] if self.doc.range_ms else self.doc.player.duration_ms
        self.doc.set_range(now, end if end - now >= 100 else self.doc.player.duration_ms)

    def set_out(self) -> None:
        now = self.doc.player.position_ms()
        start = self.doc.range_ms[0] if self.doc.range_ms else 0
        self.doc.set_range(start if now - start >= 100 else 0, now)

    def set_loop(self, on: bool) -> None:
        if on and self.doc.range_ms:
            self.doc.player.set_loop(*self.doc.range_ms)
        else:
            self.doc.player.set_loop(None)

    def _sync_changed(self, on: bool) -> None:
        for a in (self.a_tap, self.a_tap_word):
            a.setEnabled(on and self.editing)
        self.sync_bar.setVisible(on)
        if on and self.editing and not self.doc.selection:
            cues = self.doc.project.lyrics.cues
            first = next((c for c in cues if not c.is_timed), cues[0] if cues else None)
            if first is not None:
                self.doc.select([first.id])
        if on:
            self.lines.setFocus()

    def tap(self) -> None:
        """Stamp the chosen line and move on to the next."""
        row = self._first_selected()
        if row is None:
            return
        cue_id = self.doc.selection[0]
        self.doc.apply(editing.tap_line(self.doc.project, cue_id, self.doc.player.position_ms()), t("edit.tap"))
        cues = self.doc.project.lyrics.cues
        if row + 1 < len(cues):
            self.doc.select([cues[row + 1].id])
        else:
            self.say(t("st.sync_done"))

    def tap_word(self) -> None:
        """Stamp the next word of the line being heard; before any line is heard, of the chosen one."""
        now = self.doc.player.position_ms()
        heard = self.doc.timeline.active_at(now)
        cue_id = heard[0].cue.id if heard else (self.doc.selection[0] if self.doc.selection else "")
        if cue_id:
            self.doc.apply(editing.tap_word(self.doc.project, cue_id, now), t("edit.tap_word"))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Typing and pressing buttons win over the single-key shortcuts."""
        if event.type() == QEvent.Type.ShortcutOverride and isinstance(event, QKeyEvent):
            focus, key = QApplication.focusWidget(), event.key()
            typing = isinstance(focus, QLineEdit | QAbstractSpinBox | QPlainTextEdit)
            pressing = isinstance(focus, QAbstractButton | QComboBox) and key == Qt.Key.Key_Space
            plain = event.modifiers() in (
                Qt.KeyboardModifier.NoModifier,
                Qt.KeyboardModifier.ShiftModifier,
                Qt.KeyboardModifier.KeypadModifier,
            )
            if pressing or (typing and plain and key < Qt.Key.Key_F1):
                event.accept()
                return True
        return super().eventFilter(watched, event)

    # -- output ----------------------------------------------------------------------------------------------

    def _set_guides(self, on: bool) -> None:
        self.preview.guides = on
        self.preview.update()

    def _set_focus(self, on: bool) -> None:
        """Only the video and the tape."""

        def change() -> None:
            self.left.setVisible(not on)
            self.tabs.setVisible(not on)

        anim.crossfade(self.pages, change)

    def _set_snap(self, on: bool) -> None:
        self.tape.snap = on
        self.doc.settings = replace(self.doc.settings, snap=on)

    def _tab_changed(self, index: int) -> None:
        before, self._tab = self.tabs.widget(self._tab), index
        page = self.tabs.widget(index)
        if before is not None and page is not None and before is not page:
            anim.dissolve_from(page, before)

    def film_mode(self) -> None:
        self.film = FilmWindow(self.doc)
        self.film.destroyed.connect(self._film_closed)
        self.film.begin()

    def _film_closed(self) -> None:
        self.film = None
        self.a_loop.setChecked(False)

    def export_video(self) -> None:
        self.doc.player.pause()
        dialog = ExportDialog(self.doc, self)
        dialog.exec()
        self.tutorial.exported |= dialog.result_ is not None
        prefs.save(self.doc.settings)

    def export_still(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, t("st.export_still"), "", "PNG (*.png);;JPEG (*.jpg)")
        if not name:
            return
        path = Path(name) if Path(name).suffix else Path(name).with_suffix(".png")
        doc, now = self.doc, self.doc.player.position_ms()
        try:
            job = Job(
                doc.project,
                doc.project.theme(),
                profile(doc.project.render.profile).spec,
                path,
                0,
                doc.player.duration_ms,
                analysis=doc.workspace.analysis(),
                background=background_path(doc.workspace),
                reduced_motion=doc.settings.reduced_motion,
                overwrite=True,
            )
            still(job, now)
        except LyrittyError as exc:
            self.fail(exc)
            return
        self.say(t("tui.saved", name=path.name))

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.doc.settings, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        language, contrast = self.doc.settings.language, self.doc.settings.contrast
        self.doc.settings = dialog.settings()
        self.doc.player.latency_ms = self.doc.settings.latency_ms
        prefs.save(self.doc.settings)
        anim.set_enabled(not self.doc.settings.reduced_motion)
        self.preview.rebuild()
        if (self.doc.settings.language, self.doc.settings.contrast) != (language, contrast):
            self.say(t("st.next_time"), 8000)

    def start_tutorial(self) -> None:
        anim.crossfade(self.pages, self.tutorial.begin)

    def show_keys(self) -> None:
        rows = [
            f"{a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)}\t{a.text().split(':')[0]}"
            for a in self.actions()
            if not a.shortcut().isEmpty()
        ]
        box = QMessageBox(QMessageBox.Icon.NoIcon, t("st.keys"), t("st.keys_tape"), parent=self)
        box.setInformativeText("\n".join(rows))
        box.exec()

    def about(self) -> None:
        box = QMessageBox(QMessageBox.Icon.NoIcon, t("st.about"), f"LyriTTY {__version__}", parent=self)
        box.setInformativeText(t("st.about_text"))
        box.addButton(QMessageBox.StandardButton.Ok)
        box.exec()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.clips.busy and QMessageBox.question(self, "LyriTTY", t("st.stop_export")) != (
            QMessageBox.StandardButton.Yes
        ):
            event.ignore()
            return
        if not self.confirm_leave():
            event.ignore()
            return
        self._heard.stop()
        if self.film is not None:
            self.film.close()
        self.clips.shutdown()
        if self._task is not None:
            self._task.wait(10_000)
        if self.editing:
            self.doc.discard_autosave()
        self._keep_layout()
        prefs.save(self.doc.settings)
        with contextlib.suppress(LyrittyError):
            self.doc.close()
        event.accept()
