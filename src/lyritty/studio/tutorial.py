"""A band above the editor that walks through a first video while the person makes it.

It never blocks the window. A step that can be observed (song open, words in, lines timed, excerpt marked,
video exported) moves on by itself the moment it is finished; the others wait for Next.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout

from lyritty.i18n import t
from lyritty.studio import anim, style
from lyritty.studio.widgets import Button, muted

if TYPE_CHECKING:
    from lyritty.studio.window import Window


@dataclass(frozen=True)
class Step:
    key: str
    #: None when only the person can tell.
    done: Callable[[], bool] | None = None
    label: str = ""
    run: Callable[[], None] | None = None
    ready: Callable[[], bool] = lambda: True


class Tutorial(QFrame):
    def __init__(self, window: Window) -> None:
        super().__init__()
        self.window_ = w = window
        self.exported = False
        self.at = 0
        self._was_done = False
        self._line = 0.0
        has_lines = lambda: w.editing and bool(w.doc.project.lyrics.cues)  # noqa: E731
        self.steps = (
            Step("song", lambda: w.editing and w.doc.workspace.audio is not None, "tut.song_do", self._song),
            Step("words", has_lines, "st.paste", w.paste_lyrics),
            Step("time", self._all_timed, "st.sync", self._tap_along, has_lines),
            Step("check", None, "tut.check_do", self._play_from_start, has_lines),
            Step("look", None, "tut.look_do", lambda: w.tabs.setCurrentIndex(1), lambda: w.editing),
            Step("cut", self._cut),
            Step("export", lambda: self.exported, "st.export", w.export_video, has_lines),
        )
        self.setObjectName("tutorial")
        self.setAccessibleName(t("st.tutorial"))
        self.count = muted("")
        self.count.setWordWrap(False)
        self.title = QLabel()
        self.title.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.b_do, self.b_back = Button(), Button(t("tut.back"))
        self.b_next, self.b_close = Button(), Button(t("tut.close"))
        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(self.title)
        head.addWidget(self.count)
        head.addStretch(1)
        words = QVBoxLayout()
        words.setSpacing(2)
        words.addLayout(head)
        words.addWidget(self.body)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 8, 14, 10)
        row.setSpacing(8)
        row.addLayout(words, 1)
        row.addSpacing(12)
        for b, slot in (
            (self.b_do, self._do),
            (self.b_back, lambda: self.go(self.at - 1)),
            (self.b_next, self._next),
            (self.b_close, self._leave),
        ):
            # Reachable with Tab, but a click leaves Space and Enter to playing and tapping.
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.clicked.connect(slot)
            row.addWidget(b)
        self.go(0)
        self.hide()

    def begin(self) -> None:
        self.exported = False
        self.go(0)
        self.show()
        if not self.window_.editing:
            self.b_do.setFocus()

    def go(self, at: int) -> None:
        self.at = max(0, min(at, len(self.steps) - 1))
        anim.run(self, self._advance, start=self._line, end=(self.at + 1) / len(self.steps))
        self._was_done = self._done(self.at)
        self._show()

    def refresh(self) -> None:
        """Called on every tick of the window: move on when the step on screen has just been finished."""
        if not self.isVisible():
            return
        done = self._done(self.at)
        if done and not self._was_done:
            if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
                return  # still dragging: the step is over when the mouse is released
            following = range(self.at + 1, len(self.steps))
            self.go(next((i for i in following if not self._done(i)), self.at))
            return
        self._was_done = done
        self._show()

    def _advance(self, value: float) -> None:
        self._line = value
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        QPainter(self).fillRect(QRectF(0, self.height() - 2, self.width() * self._line, 2), QColor(style.ACCENT))

    def _show(self) -> None:
        step, done, last = self.steps[self.at], self._done(self.at), self.at == len(self.steps) - 1
        self.count.setText(t("tut.count_done" if done else "tut.count", n=self.at + 1, total=len(self.steps)))
        self.title.setText(t(f"tut.{step.key}"))
        body = t(f"tut.{step.key}_body")
        if step.key == "time" and step.ready():
            cues = self.window_.doc.project.lyrics.cues
            body += " " + t("tut.timed", n=sum(c.is_timed for c in cues), total=len(cues))
        self.body.setText(body)
        self.b_do.setVisible(step.run is not None)
        if step.label:
            self.b_do.setText(t(step.label))
        self.b_do.setEnabled(step.ready())
        self.b_back.setEnabled(self.at > 0)
        self.b_next.setText(t("tut.finish" if last else "tut.next"))

    def _done(self, at: int) -> bool:
        done = self.steps[at].done
        return done is not None and done()

    def _do(self) -> None:
        run = self.steps[self.at].run
        if run is not None:
            run()

    def _next(self) -> None:
        if self.at == len(self.steps) - 1:
            self._leave()
        else:
            self.go(self.at + 1)

    def _leave(self) -> None:
        anim.crossfade(self.window_.pages, self.hide)

    # -- what the steps do and watch -------------------------------------------------------------------------

    def _song(self) -> None:
        """An open piece keeps its words and gets the song; otherwise the song starts a piece."""
        (self.window_.choose_audio if self.window_.editing else self.window_.choose_file)()

    def _all_timed(self) -> bool:
        cues = self.window_.doc.project.lyrics.cues
        return self.window_.editing and bool(cues) and all(c.is_timed for c in cues)

    def _tap_along(self) -> None:
        self.window_.a_sync.setChecked(True)
        self.window_.lines.setFocus()

    def _play_from_start(self) -> None:
        w = self.window_
        w.a_sync.setChecked(False)
        w.doc.player.seek(0)
        if w.doc.player.state != "playing":
            w.doc.play_pause()
        w.lines.setFocus()

    def _cut(self) -> bool:
        """Marking only the start leaves the end at the end of the song: the excerpt is not finished yet."""
        span = self.window_.doc.range_ms
        return self.window_.editing and span is not None and span[1] < self.window_.doc.player.duration_ms
