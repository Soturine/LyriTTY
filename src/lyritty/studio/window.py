"""Main window: the piece on top, the tape under it, and every action also on the keyboard."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QFontDatabase,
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
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QStackedWidget,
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
from lyritty.errors import LyrittyError
from lyritty.i18n import explain, explain_code, hint, t
from lyritty.lyrics.files import EXPORT_FORMATS, IMPORT_SUFFIXES, export_lyrics, parse_text
from lyritty.render.pipeline import Job, still
from lyritty.render.spec import profile
from lyritty.storage import projects
from lyritty.storage.files import write_atomic
from lyritty.studio import style
from lyritty.studio.clips import ClipsPanel
from lyritty.studio.dialogs import PasteDialog, SearchDialog, SettingsDialog
from lyritty.studio.document import Document, Task, untitled_path
from lyritty.studio.export import ExportDialog
from lyritty.studio.lines import LineInspector, LinesView
from lyritty.studio.look import LookPanel
from lyritty.studio.piece import PiecePanel
from lyritty.studio.preview import FilmWindow, Preview
from lyritty.studio.tape import Tape
from lyritty.studio.tutorial import Tutorial
from lyritty.studio.widgets import muted, primary, timecode
from lyritty.workspace import Workspace, background_path, open_path

DEMO = Path(__file__).parent.parent / "assets" / "signal.elrc"


class StartPage(QWidget):
    """Empty state. One sentence, the ways in, and what was open before."""

    def __init__(self, window: Window) -> None:
        super().__init__()
        self.window_ = window
        head = QLabel(t("st.start_title"))
        font = QFont()
        font.setFamilies(
            ["Cascadia Mono", "Consolas", QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()]
        )
        font.setPixelSize(34)
        head.setFont(font)
        head.setStyleSheet("font-size: 34px;")
        head.setWordWrap(True)
        self.b_open, b_paste, b_demo, b_tutorial = (
            primary(t("st.start_open")),
            QPushButton(t("st.paste")),
            QPushButton(t("st.demo")),
            QPushButton(t("st.tutorial")),
        )
        self.b_open.clicked.connect(window.choose_file)
        b_paste.clicked.connect(window.paste_lyrics)
        b_demo.clicked.connect(lambda: window.open_file(DEMO))
        b_tutorial.clicked.connect(lambda: window.tutorial.begin())
        self.b_recover = QPushButton(t("st.recover_untitled"))
        self.b_recover.clicked.connect(window.recover_untitled)
        self.recent = QListWidget()
        self.recent.setAccessibleName(t("st.recent"))
        self.recent.itemActivated.connect(lambda i: window.open_file(Path(i.data(Qt.ItemDataRole.UserRole))))
        self.recent.itemClicked.connect(lambda i: window.open_file(Path(i.data(Qt.ItemDataRole.UserRole))))
        self.recent_label = muted(t("st.recent"))
        row = QHBoxLayout()
        for b in (self.b_open, b_paste, b_demo, b_tutorial, self.b_recover):
            row.addWidget(b)
        row.addStretch(1)
        inner = QWidget()
        inner.setMaximumWidth(720)
        box = QVBoxLayout(inner)
        box.addStretch(2)
        box.addWidget(head)
        box.addWidget(muted(t("st.start_body")))
        box.addSpacing(16)
        box.addLayout(row)
        box.addSpacing(24)
        box.addWidget(self.recent_label)
        box.addWidget(self.recent)
        box.addStretch(3)
        outer = QHBoxLayout(self)
        outer.addStretch(1)
        outer.addWidget(inner, 6)
        outer.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        self.recent.clear()
        for path in self.window_.doc.settings.recent:
            item = QListWidgetItem(f"{Path(path).name}\n{Path(path).parent}")
            item.setData(Qt.ItemDataRole.UserRole, path)
            self.recent.addItem(item)
        self.recent.setFixedHeight(min(5, max(1, self.recent.count())) * 40 + 8)
        self.recent.setVisible(self.recent.count() > 0)
        self.recent_label.setVisible(self.recent.count() > 0)
        self.b_recover.setVisible(projects.recoverable(untitled_path()) is not None)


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

        self.lines, self.inspector = LinesView(self.doc), LineInspector(self.doc)
        self.preview, self.tape = Preview(self.doc), Tape(self.doc)
        self.look, self.clips, self.piece = LookPanel(self.doc), ClipsPanel(self.doc), PiecePanel(self.doc)
        self.tabs = QTabWidget()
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
        self.tabs.setMinimumWidth(330)
        self.lines.setMinimumWidth(240)

        self._build_actions()
        self.middle = QSplitter()
        for widget_, stretch in ((self._lines_side(), 5), (self.preview, 4), (self.tabs, 4)):
            self.middle.addWidget(widget_)
            self.middle.setStretchFactor(self.middle.count() - 1, stretch)
            self.middle.setCollapsible(self.middle.count() - 1, False)
        self.middle.setSizes([480, 420, 400])
        lower = QWidget()
        low = QVBoxLayout(lower)
        low.setContentsMargins(0, 0, 0, 0)
        low.setSpacing(6)
        low.addLayout(self._transport())
        low.addWidget(self.tape, 1)
        self.vertical = QSplitter(Qt.Orientation.Vertical)
        self.vertical.addWidget(self.middle)
        self.vertical.addWidget(lower)
        self.vertical.setStretchFactor(0, 3)
        self.vertical.setStretchFactor(1, 1)
        self.vertical.setChildrenCollapsible(False)
        self.vertical.setSizes([600, 220])
        editor = QWidget()
        box = QVBoxLayout(editor)
        box.setContentsMargins(8, 6, 8, 4)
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
        self.statusBar().setSizeGripEnabled(False)

        self.doc.changed.connect(self._refresh)
        self.doc.opened.connect(self._opened)
        self.doc.range_changed.connect(self._refresh_range)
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
        bar = self.menuBar()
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
        self._act(m, "to_start", self.to_start, "Home")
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
        self.a_film = self._act(m, "film", self.film_mode, "F11")
        m = bar.addMenu(t("st.m_export"))
        self._act(m, "export_video", self.export_video, "Ctrl+E")
        self._act(m, "export_still", self.export_still)
        self._act(m, "export_clips", lambda: self.tabs.setCurrentIndex(2))
        m = bar.addMenu(t("st.m_help"))
        self._act(m, "tutorial", self.tutorial_from_menu, piece=False)
        self._act(m, "keys", self.show_keys, "F1", piece=False)
        self._act(m, "about", self.about, piece=False)

    def _button(self, action: QAction, text: str = "") -> QPushButton:
        """A button that is its action: same state, same check mark, tooltip with the shortcut."""
        b = QPushButton(text or action.text())
        b.setCheckable(action.isCheckable())
        b.clicked.connect(action.trigger)

        def sync() -> None:
            b.setEnabled(action.isEnabled())
            b.setChecked(action.isChecked())
            keys = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            b.setToolTip(f"{action.text()} ({keys})" if keys else action.text())

        action.changed.connect(sync)
        sync()
        return b

    def _lines_side(self) -> QWidget:
        side = QWidget()
        box = QVBoxLayout(side)
        box.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(self._button(self.a_sync))
        self.b_tap, self.b_word = self._button(self.a_tap), self._button(self.a_tap_word)
        row.addWidget(self.b_tap)
        row.addWidget(self.b_word)
        row.addStretch(1)
        self.sync_hint = muted(t("st.sync_hint"))
        box.addLayout(row)
        box.addWidget(self.sync_hint)
        box.addWidget(self.lines, 1)
        return side

    def _transport(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.b_play = self._button(self.a_play)
        self.b_play.setMinimumWidth(88)
        self.time = QLabel("0:00.000")
        self.time.setStyleSheet("font-size: 20px;")
        self.time.setFont(style.mono(15))
        self.time.setMinimumWidth(120)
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
        self.volume.setFixedWidth(80)
        self.volume.setAccessibleName(t("st.volume"))
        self.volume.setToolTip(t("st.volume"))
        self.volume.valueChanged.connect(lambda v: self.doc.player.set_volume(v / 100))
        self.range_label = muted("")
        self.range_label.setWordWrap(False)
        self.b_export = primary(t("st.export"))
        self.b_export.clicked.connect(self.export_video)
        row.addWidget(self.b_play)
        row.addWidget(self.time)
        row.addWidget(self.total)
        row.addSpacing(12)
        for a in (self.a_in, self.a_out, self.a_loop):
            row.addWidget(self._button(a))
        row.addWidget(self.range_label)
        row.addStretch(1)
        row.addWidget(self.speed)
        row.addWidget(self.volume)
        row.addSpacing(12)
        row.addWidget(self._button(self.a_film, t("st.film_button")))
        row.addWidget(self.b_export)
        return row

    # -- state to view ---------------------------------------------------------------------------------------

    def show_editor(self, on: bool) -> None:
        self.pages.setCurrentIndex(1 if on else 0)
        for a in self._needs_piece:
            a.setEnabled(on)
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
        self.a_undo.setEnabled(self.editing and h.undo_label is not None)
        self.a_redo.setEnabled(self.editing and h.redo_label is not None)
        self.a_undo.setText(f"{t('st.undo')}: {h.undo_label}" if h.undo_label else t("st.undo"))
        self.a_redo.setText(f"{t('st.redo')}: {h.redo_label}" if h.redo_label else t("st.redo"))
        accent = style.readable_accent(p.theme().palette.accent)
        if accent != self._accent:
            self._accent = self.lines.lines.accent = self.tape.accent = accent
            self.setStyleSheet(style.sheet(accent))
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
        self.b_play.setText(t("st.pause") if playing else t("st.play"))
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

    def dropEvent(self, event: QDropEvent) -> None:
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
        self.doc.apply(editing.add_marker(self.doc.project, self.doc.player.position_ms()), t("st.marker"))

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
        for w in (self.b_tap, self.b_word, self.sync_hint):
            w.setVisible(on)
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
        language = self.doc.settings.language
        self.doc.settings = dialog.settings()
        self.doc.player.latency_ms = self.doc.settings.latency_ms
        prefs.save(self.doc.settings)
        self.preview.rebuild()
        if self.doc.settings.language != language:
            self.say(t("st.language_hint"), 8000)

    def tutorial_from_menu(self) -> None:
        self.tutorial.begin()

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
        prefs.save(self.doc.settings)
        with contextlib.suppress(LyrittyError):
            self.doc.close()
        event.accept()
