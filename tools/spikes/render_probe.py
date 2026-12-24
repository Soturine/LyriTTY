"""CP0 spike: Pillow vs Qt offscreen for 1080x1920 text frames (throughput and script coverage).

Usage: python render_probe.py <output-dir> [frames]
Writes one sample PNG per renderer so shaping/fallback can be inspected by eye. Dev-only.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

W, H = 1080, 1920
LINES = ["A noite vira cor, coração", "漢字かな 한국어", "שלום עולם مرحبا", "👩‍👩‍👧‍👦 e\u0301 🇧🇷 ok"]


def pillow(out: Path, n: int) -> dict:
    from PIL import Image, ImageDraw, ImageFont, features

    font = ImageFont.truetype("consola.ttf", 72)
    t0 = time.perf_counter()
    for i in range(n):
        im = Image.new("RGB", (W, H), (6, 10, 8))
        d = ImageDraw.Draw(im)
        for j, line in enumerate(LINES):
            d.text((60, 600 + j * 120), line, font=font, fill=(120, 255, 160 + i % 40))
        buf = im.tobytes()
    dt = time.perf_counter() - t0
    im.save(out / "pillow.png")
    return {"renderer": "pillow", "fps": round(n / dt, 1), "raqm": features.check("raqm"), "bytes": len(buf)}


def qt(out: Path, n: int) -> dict:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter

    app = QGuiApplication([])
    font = QFont("Consolas")
    font.setPixelSize(72)
    t0 = time.perf_counter()
    for i in range(n):
        im = QImage(W, H, QImage.Format.Format_RGB32)
        im.fill(QColor(6, 10, 8))
        p = QPainter(im)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setFont(font)
        p.setPen(QColor(120, 255, 160 + i % 40))
        for j, line in enumerate(LINES):
            p.drawText(60, 600 + j * 120, 960, 110, Qt.AlignmentFlag.AlignLeft, line)
        p.end()
        buf = bytes(im.constBits())
    dt = time.perf_counter() - t0
    im.save(str(out / "qt.png"))
    app.quit()
    return {"renderer": "qt", "fps": round(n / dt, 1), "bytes": len(buf)}


if __name__ == "__main__":
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    for probe in (pillow, qt):
        print(json.dumps(probe(target, count)))
