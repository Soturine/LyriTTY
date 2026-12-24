"""The Studio's own icons, drawn as lines on a 24-unit grid so they are sharp at any screen scale."""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from lyritty.studio import style

Draw = Callable[[QPainter], None]


def _line(p: QPainter, *points: tuple[float, float]) -> None:
    p.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))


def _solid(p: QPainter, *points: tuple[float, float]) -> None:
    p.save()
    p.setBrush(p.pen().color())
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))
    p.restore()


def _play(p: QPainter) -> None:
    _solid(p, (8, 5.5), (18.5, 12), (8, 18.5))


def _pause(p: QPainter) -> None:
    for x in (6.5, 13.7):
        p.fillRect(QRectF(x, 5, 3.8, 14), p.pen().color())


def _to_start(p: QPainter) -> None:
    _line(p, (6, 6), (6, 18))
    _solid(p, (18, 6), (9.5, 12), (18, 18))


def _loop(p: QPainter) -> None:
    _line(p, (4, 11), (4, 8.5), (19, 8.5))
    _line(p, (16, 5.5), (19, 8.5), (16, 11.5))
    _line(p, (20, 13), (20, 15.5), (5, 15.5))
    _line(p, (8, 12.5), (5, 15.5), (8, 18.5))


def _snap(p: QPainter) -> None:
    path = QPainterPath(QPointF(6, 5))
    path.lineTo(6, 12)
    path.arcTo(QRectF(6, 6, 12, 12), 180, 180)
    path.lineTo(18, 5)
    path.moveTo(10.2, 5)
    path.lineTo(10.2, 12)
    path.arcTo(QRectF(10.2, 10.2, 3.6, 3.6), 180, 180)
    path.lineTo(13.8, 5)
    p.drawPath(path)
    _line(p, (6, 5), (10.2, 5))
    _line(p, (13.8, 5), (18, 5))


def _lens(p: QPainter) -> None:
    p.drawEllipse(QRectF(4, 4, 12.5, 12.5))
    _line(p, (15, 15), (20, 20))


def _zoom_in(p: QPainter) -> None:
    _lens(p)
    _line(p, (10.25, 7.5), (10.25, 13))
    _line(p, (7.5, 10.25), (13, 10.25))


def _zoom_out(p: QPainter) -> None:
    _lens(p)
    _line(p, (7.5, 10.25), (13, 10.25))


def _fit(p: QPainter) -> None:
    _line(p, (4, 5), (4, 19))
    _line(p, (20, 5), (20, 19))
    _line(p, (7.5, 12), (16.5, 12))
    _line(p, (10, 9.3), (7.3, 12), (10, 14.7))
    _line(p, (14, 9.3), (16.7, 12), (14, 14.7))


def _undo(p: QPainter) -> None:
    path = QPainterPath(QPointF(5, 9))
    path.lineTo(14, 9)
    path.arcTo(QRectF(9.5, 9, 9.5, 9.5), 90, -180)
    path.lineTo(9, 18.5)
    p.drawPath(path)
    _line(p, (8.5, 5.2), (4.8, 9), (8.5, 12.8))


def _redo(p: QPainter) -> None:
    p.save()
    p.translate(24, 0)
    p.scale(-1, 1)
    _undo(p)
    p.restore()


def _volume(p: QPainter) -> None:
    _solid(p, (4, 9.5), (7.5, 9.5), (12, 5.5), (12, 18.5), (7.5, 14.5), (4, 14.5))
    p.drawArc(QRectF(11, 8.5, 6, 7), -55 * 16, 110 * 16)
    p.drawArc(QRectF(10.5, 5.5, 10, 13), -52 * 16, 104 * 16)


def _film(p: QPainter) -> None:
    for x, y, sx, sy in ((4, 6, 1, 1), (20, 6, -1, 1), (4, 18, 1, -1), (20, 18, -1, -1)):
        _line(p, (x, y + 3.5 * sy), (x, y), (x + 3.5 * sx, y))
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 12), 2.6, 2.6)


def _export(p: QPainter) -> None:
    _line(p, (12, 14.5), (12, 4.5))
    _line(p, (8, 8.3), (12, 4.3), (16, 8.3))
    _line(p, (5, 14), (5, 19), (19, 19), (19, 14))


def _chevron(p: QPainter) -> None:
    _line(p, (9.5, 7), (14.5, 12), (9.5, 17))


def _chevron_down(p: QPainter) -> None:
    _line(p, (7, 9.5), (12, 14.5), (17, 9.5))


def _guides(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(6.5, 3.5, 11, 17), 1.5, 1.5)
    pen = QPen(p.pen())
    pen.setDashPattern([1.2, 1.8])
    p.setPen(pen)
    _line(p, (6.5, 7.5), (17.5, 7.5))
    _line(p, (6.5, 15.5), (17.5, 15.5))


def _focus(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(3.5, 5, 17, 14), 1.5, 1.5)
    p.setBrush(p.pen().color())
    p.drawRect(QRectF(9.5, 7.8, 5, 8.4))


DRAW: dict[str, Draw] = {
    "play": _play, "pause": _pause, "to_start": _to_start, "loop": _loop, "snap": _snap, "zoom_in": _zoom_in,
    "zoom_out": _zoom_out, "fit": _fit, "undo": _undo, "redo": _redo, "volume": _volume, "film": _film,
    "export": _export, "chevron": _chevron, "chevron_down": _chevron_down, "guides": _guides, "focus": _focus,
}  # fmt: skip


def pixmap(name: str, color: str, size: int) -> QPixmap:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 24, size / 24)
    p.setPen(QPen(QColor(color), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    DRAW[name](p)
    p.end()
    return pix


@lru_cache(maxsize=128)
def icon(name: str, color: str = "", on: str = "") -> QIcon:
    """`color` for the normal state, `on` when its button is checked. Sizes cover 100 to 200 % screens."""
    made = QIcon()
    for size in (18, 22, 27, 36, 48):
        for mode, tint in (
            (QIcon.Mode.Normal, color or style.TEXT),
            (QIcon.Mode.Active, color or style.TEXT),
            (QIcon.Mode.Disabled, style.FAINT),
        ):
            made.addPixmap(pixmap(name, tint, size), mode, QIcon.State.Off)
            if mode is not QIcon.Mode.Disabled:
                made.addPixmap(pixmap(name, on or color or style.TEXT, size), mode, QIcon.State.On)
    return made
