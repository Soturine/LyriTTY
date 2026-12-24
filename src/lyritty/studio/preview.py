"""Live preview. Draws with the export painter, so what is seen here is what is rendered."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPaintEvent, QPen, QResizeEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from lyritty.errors import LyrittyError
from lyritty.i18n import explain, t
from lyritty.motion.evaluator import evaluate
from lyritty.render.painter import FramePainter, draw_safe_area
from lyritty.render.spec import profile
from lyritty.studio import style
from lyritty.studio.document import Document
from lyritty.workspace import background_path


class FrameView(QWidget):
    """Paints the current frame at a given aspect, as large as fits."""

    def __init__(self, doc: Document, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.doc = doc
        self.theme_id = ""
        self.size_hint = (1080, 1920)
        self.margin = 18
        self.surround = QColor(style.STAGE)
        self.guides = False
        self.problem = ""
        self._painter: FramePainter | None = None
        self._levels = True
        self._timer = QTimer(self)
        self._timer.setInterval(16 if self.screen().refreshRate() > 50 else 33)
        self._timer.timeout.connect(self._tick)
        self._last: object = None
        doc.changed.connect(self.rebuild)
        doc.opened.connect(self.rebuild)

    def showEvent(self, event: object) -> None:
        self._timer.start()

    def hideEvent(self, event: object) -> None:
        self._timer.stop()

    def rebuild(self) -> None:
        self._painter = None
        self._last = None
        self.update()

    def resizeEvent(self, event: QResizeEvent) -> None:
        self.rebuild()

    def _tick(self) -> None:
        key = (self.doc.player.position_ms(), self.doc.player.state)
        if key != self._last:
            self._last = key
            self.update()

    def frame_rect(self) -> QRectF:
        w, h = self.size_hint
        room = QRectF(self.rect()).adjusted(self.margin, self.margin, -self.margin, -self.margin)
        scale = min(room.width() / w, room.height() / h)
        if scale <= 0:
            return QRectF()
        rect = QRectF(0, 0, w * scale, h * scale)
        rect.moveCenter(room.center())
        return rect

    def paintEvent(self, event: QPaintEvent) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), self.surround)
        rect = self.frame_rect()
        ratio = self.devicePixelRatioF()
        w, h = round(rect.width() * ratio), round(rect.height() * ratio)
        if w < 40 or h < 40:
            return
        doc = self.doc
        theme = doc.project.theme(self.theme_id)
        if self._painter is None:
            prefs = doc.project.render
            self.problem = ""
            try:
                picture = background_path(doc.workspace)
            except LyrittyError as exc:
                picture, self.problem = None, explain(exc)
            title = " - ".join(filter(None, (doc.project.artist, doc.project.title)))
            try:
                self._painter = FramePainter(
                    theme,
                    w,
                    h,
                    reduced_motion=doc.settings.reduced_motion,
                    background=picture,
                    background_dim=prefs.background_dim,
                    title=title,
                    credit=prefs.credit,
                )
            except LyrittyError as exc:
                self.problem = explain(exc)
                self._painter = FramePainter(theme, w, h, title=title, credit=prefs.credit)
        now = doc.player.position_ms()
        look = self._painter.theme
        state = evaluate(doc.timeline, look.motion, now, reduced_motion=doc.settings.reduced_motion)
        analysis = doc.workspace.analysis()
        levels = analysis.bands_at(now, look.visualizer.bands) if analysis is not None else None
        p.save()
        p.translate(rect.topLeft())
        p.scale(1 / ratio, 1 / ratio)
        self._painter.paint(p, state, levels)
        if self.guides:
            s = doc.settings
            draw_safe_area(p, w, h, s.safe_top, s.safe_bottom, s.safe_side)
        p.restore()
        self.paint_over(p, rect)

    def paint_over(self, p: QPainter, rect: QRectF) -> None:
        """Subclasses add their own layer."""


class Preview(FrameView):
    def __init__(self, doc: Document) -> None:
        super().__init__(doc)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(QSize(180, 220))
        self.setAccessibleName(t("st.preview"))
        self.follow_profile()
        doc.changed.connect(self.follow_profile)

    def follow_profile(self) -> None:
        try:
            spec = profile(self.doc.project.render.profile).spec
        except LyrittyError:
            return
        if self.size_hint != (spec.width, spec.height):
            self.size_hint = (spec.width, spec.height)
            self.rebuild()

    def paint_over(self, p: QPainter, rect: QRectF) -> None:
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(style.LINE), 1))
        p.drawRect(rect.adjusted(-0.5, -0.5, 0.5, 0.5))
        note = self.problem
        if not note and not self.doc.project.lyrics.cues:
            note = t("st.no_lyrics")
        elif not note and self.doc.project.lyrics.timed_count == 0:
            note = t("st.not_synced")
        if note:
            box = QRectF(rect.left() + 10, rect.bottom() - 64, rect.width() - 20, 54)
            p.fillRect(box, QColor(0, 0, 0, 190))
            p.setPen(QColor(style.TEXT))
            p.drawText(box.adjusted(8, 4, -8, -4), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, note)


class FilmWindow(FrameView):
    """Full screen, nothing but the piece. Countdown, loop and a hint that fades after the start."""

    def __init__(self, doc: Document) -> None:
        super().__init__(doc)
        self.setWindowTitle("LyriTTY")
        self.setWindowFlag(Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.BlankCursor)
        film = doc.project.film
        self.margin = 0
        self.surround = QColor("#000000")
        self._count = 0
        self._hint = 3
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._second)
        shape = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}.get(film.aspect)
        area = self.screen().geometry()
        self.size_hint = shape or (area.width(), area.height())
        self._inset = film.margin
        self._dim = film.dim
        start, end = doc.range_ms or (0, doc.player.duration_ms)
        self._start = start
        doc.player.pause()
        doc.player.set_loop(start, end, once=not film.loop)

    def begin(self) -> None:
        self.showFullScreen()
        self.take()

    def frame_rect(self) -> QRectF:
        if self._inset and self.size_hint != (self.width(), self.height()):
            self.margin = round(min(self.width(), self.height()) * self._inset / 100)
        return super().frame_rect()

    def take(self) -> None:
        self.doc.player.stop()  # pausing does nothing after the end, and seeking there would start the sound
        self.doc.player.seek(self._start)
        self._count = self.doc.project.film.countdown_s
        if self._count == 0:
            self.doc.play_pause()
        self._clock.start()
        self.update()

    def _second(self) -> None:
        self._hint = max(0, self._hint - 1)
        if self._count > 0:
            self._count -= 1
            if self._count == 0:
                self.doc.play_pause()
        elif self._hint == 0:
            self._clock.stop()
        self.update()

    def paint_over(self, p: QPainter, rect: QRectF) -> None:
        if self._dim:
            p.fillRect(self.rect(), QColor(0, 0, 0, round(255 * self._dim)))
        if self._count > 0:
            p.fillRect(rect, QColor(0, 0, 0, 170))
            font = p.font()
            font.setPixelSize(max(40, round(rect.height() / 5)))
            p.setFont(font)
            p.setPen(QColor(self.doc.project.theme().palette.accent))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(self._count))
        if self._hint > 0:
            font = p.font()
            font.setPixelSize(16)
            p.setFont(font)
            p.setPen(QColor(255, 255, 255, 170))
            p.drawText(
                QRectF(self.rect()).adjusted(0, 0, 0, -18),
                Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter,
                t("st.film_hint"),
            )

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Q, Qt.Key.Key_F11):
            self.close()
        elif key == Qt.Key.Key_R:
            self.take()
        elif key == Qt.Key.Key_Space:
            if self._count:
                self._count = 0
            self.doc.play_pause()

    def closeEvent(self, event: object) -> None:
        self._clock.stop()
        self.doc.player.pause()
        self.doc.player.set_loop(None)
