"""What surrounds the work: the start page, the bar on top and the stage around the video."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenuBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from lyritty.domain.theme import BUILTIN
from lyritty.errors import LyrittyError
from lyritty.i18n import t
from lyritty.lyrics.files import load_lyrics
from lyritty.render.spec import profile
from lyritty.storage import projects
from lyritty.studio import anim, style
from lyritty.studio.document import Document, untitled_path
from lyritty.studio.preview import Preview
from lyritty.studio.sample import LivePoster
from lyritty.studio.widgets import Button, muted, primary

if TYPE_CHECKING:
    from lyritty.studio.window import Window

ASSETS = Path(__file__).parent.parent / "assets"
DEMO = ASSETS / "signal.elrc"
#: Shapes offered on the stage, and the export profile each one starts from.
SHAPES = (("9:16", "vertical-1080"), ("1:1", "square-1080"), ("16:9", "landscape-1080"))


class StartPage(QWidget):
    """Empty state. What LyriTTY does, happening; the ways in; and what was open before."""

    def __init__(self, window: Window) -> None:
        super().__init__()
        self.window_ = window
        self.setObjectName("stage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        head = QLabel(t("st.start_title"))
        font = QFont()
        font.setFamilies(
            ["Cascadia Mono", "Consolas", QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont).family()]
        )
        head.setFont(font)
        head.setStyleSheet("font-size: 27pt;")
        head.setWordWrap(True)
        self.b_open, b_paste, b_demo, b_tutorial = (
            primary(t("st.start_open")),
            Button(t("st.paste")),
            Button(t("st.demo")),
            Button(t("st.tutorial")),
        )
        self.b_open.clicked.connect(window.choose_file)
        b_paste.clicked.connect(window.paste_lyrics)
        b_demo.clicked.connect(lambda: window.open_file(DEMO))
        b_tutorial.clicked.connect(window.start_tutorial)
        self.b_recover = Button(t("st.recover_untitled"))
        self.b_recover.clicked.connect(window.recover_untitled)
        self.recent = QListWidget()
        self.recent.setAccessibleName(t("st.recent"))
        self.recent.setStyleSheet("background: transparent; border-color: transparent;")
        self.recent.itemActivated.connect(lambda i: window.open_file(Path(i.data(Qt.ItemDataRole.UserRole))))
        self.recent.itemClicked.connect(lambda i: window.open_file(Path(i.data(Qt.ItemDataRole.UserRole))))
        self.recent_label = muted(t("st.recent"))
        row = QHBoxLayout()
        for b in (self.b_open, b_paste, b_demo, b_tutorial):
            row.addWidget(b)
        row.addStretch(1)
        words = QWidget()
        words.setMaximumWidth(620)
        box = QVBoxLayout(words)
        box.addStretch(2)
        box.addWidget(head)
        box.addSpacing(4)
        box.addWidget(muted(t("st.start_body")))
        box.addSpacing(18)
        box.addLayout(row)
        box.addWidget(self.b_recover, 0, Qt.AlignmentFlag.AlignLeft)
        box.addSpacing(26)
        box.addWidget(self.recent_label)
        box.addWidget(self.recent)
        box.addStretch(3)
        by_id = {x.id: x for x in BUILTIN}
        looks = [by_id[i] for i in ("neon-typewriter", "classic-terminal", "cold-boot", "amber-crt")]
        lines = [c.text for c in load_lyrics(DEMO).lyrics.cues if c.text][:3]
        self.poster = LivePoster(lines, looks)
        self.poster.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(56, 36, 56, 36)
        outer.setSpacing(48)
        outer.addWidget(words, 6)
        outer.addWidget(self.poster, 4)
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


def _rgb(c: QColor) -> tuple[int, int, int]:
    return c.red(), c.green(), c.blue()


class PieceState(QWidget):
    """The name of the open piece and whether it is safe on disk. Saying "saved" glows for a moment."""

    def __init__(self) -> None:
        super().__init__()
        self._name = self._state = ""
        self._unsaved = False
        self._glow = 0.0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(90)

    def show_piece(self, name: str, *, unsaved: bool, on_disk: bool) -> None:
        state = t("st.state_unsaved") if unsaved else t("st.state_saved") if on_disk else ""
        if (name, state) == (self._name, self._state):
            return
        just_saved = self._unsaved and not unsaved and on_disk and name != ""
        self._name, self._state, self._unsaved = name, state, unsaved
        self.setAccessibleName(f"{name}, {state}" if state else name)
        self.setToolTip(name)
        if just_saved:
            anim.run(self, self._set_glow, start=1.0, end=0.0, ms=900)
        self.update()

    def _set_glow(self, value: float) -> None:
        self._glow = value
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self._name:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        strong = QFont(self.font())
        strong.setWeight(QFont.Weight.DemiBold)
        plain = p.fontMetrics()
        state_w = plain.horizontalAdvance(self._state) + 26 if self._state else 0
        p.setFont(strong)
        room = self.width() - 8
        if room < state_w + 60:
            state_w = 16 if self._unsaved else 0
        name = p.fontMetrics().elidedText(self._name, Qt.TextElideMode.ElideMiddle, max(20, room - state_w))
        name_w = p.fontMetrics().horizontalAdvance(name)
        x = max(4.0, (self.width() - name_w - state_w) / 2)
        middle = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        p.setPen(QColor(style.TEXT))
        p.drawText(QRectF(x, 0, name_w + 2, self.height()), middle, name)
        x += name_w + 12
        if not self._state or not state_w:
            return
        color = QColor(style.WARN if self._unsaved else style.MUTED)
        if self._glow > 0:
            color, mint = QColor(style.MUTED), QColor(style.ACCENT)
            mix = [round(a + (b - a) * self._glow) for a, b in zip(_rgb(color), _rgb(mint), strict=True)]
            color = QColor(*mix)
        if self._unsaved:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(color)
            p.drawEllipse(QRectF(x, self.height() / 2 - 3, 6, 6))
            x += 12
        if state_w > 16:
            p.setFont(self.font())
            p.setPen(color)
            p.drawText(QRectF(x, 0, state_w, self.height()), middle, self._state)


class TopBar(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("top")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        mark = QLabel()
        picture = QIcon(str(ASSETS / "icon.png")).pixmap(QSize(20, 20), self.devicePixelRatioF())
        mark.setPixmap(QPixmap(picture))
        self.menu = QMenuBar()
        self.menu.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Preferred)
        self.piece = PieceState()
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(12, 6, 10, 6)
        self.row.setSpacing(6)
        self.row.addWidget(mark)
        self.row.addWidget(self.menu)
        self.row.addWidget(self.piece, 1)


class Stage(QWidget):
    """The video, as large as the window allows, and the few choices that change its frame."""

    def __init__(self, doc: Document, extra: list[QWidget]) -> None:
        super().__init__()
        self.doc = doc
        self.setObjectName("stage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.preview = Preview(doc)
        self.shapes = QButtonGroup(self)
        row = QHBoxLayout()
        row.setContentsMargins(10, 0, 10, 8)
        row.setSpacing(4)
        row.addStretch(1)
        for name, profile_id in SHAPES:
            b = Button(name)
            b.setProperty("quiet", True)
            b.setCheckable(True)
            b.setToolTip(t(f"prof.{profile_id}"))
            b.setAccessibleName(f"{t('st.profile')} {name}")
            b.clicked.connect(self._chooser(name, profile_id))
            self.shapes.addButton(b)
            row.addWidget(b)
        row.addSpacing(10)
        for w in extra:
            row.addWidget(w)
        row.addStretch(1)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.preview, 1)
        box.addLayout(row)
        doc.changed.connect(self.refresh)
        self.refresh()

    def _shape(self) -> str:
        try:
            spec = profile(self.doc.project.render.profile).spec
        except LyrittyError:
            return ""
        ratio = spec.width / spec.height
        return min(SHAPES, key=lambda s: abs(ratio - int(s[0].split(":")[0]) / int(s[0].split(":")[1])))[0]

    def _chooser(self, name: str, profile_id: str) -> Callable[[], None]:
        def choose() -> None:
            if self._shape() != name:  # the same shape in another size or speed is the person's own choice: keep it
                p = self.doc.project
                change = replace(p, render=replace(p.render, profile=profile_id))
                anim.crossfade(self.preview, lambda: self.doc.apply(change, t("edit.piece")))
            self.refresh()

        return choose

    def refresh(self) -> None:
        now = self._shape()
        for b in self.shapes.buttons():
            b.setChecked(b.text() == now)
