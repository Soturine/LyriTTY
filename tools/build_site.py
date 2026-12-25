"""Put the web page together: python tools/build_site.py [folder]

The page is plain files: no framework, no server and nothing loaded from other sites. This copies `web/`, fills in the
texts of each language, and writes the looks and the example from the program itself, so the page cannot drift from it.
Open `index.html` in the folder to see the result.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path
from string import Template
from typing import Any

import lyritty
from lyritty import __version__
from lyritty.domain.codec import to_json
from lyritty.domain.theme import BUILTIN, Theme

ROOT = Path(__file__).parents[1]
WEB = ROOT / "web"
EXAMPLE = Path(lyritty.__file__).parent / "assets" / "signal.elrc"
REPOSITORY = "https://github.com/Soturine/LyriTTY"
ADDRESS = "https://soturine.github.io/LyriTTY/"
#: language -> (folder in the site, the other language)
LANGUAGES = {"en": ("", "pt-BR"), "pt-BR": ("pt-BR/", "en")}
FIRST_LOOK = "retro-dos"
SCRIPTS = ("engine.js", "painter.js", "sound.js", "mp4.js", "film.js", "page.js")
RECORDINGS = ("studio", "vscode-terminal")


def mix(a: str, b: str, share: float) -> str:
    """`share` of colour `a` over colour `b`."""
    pairs = zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]), strict=True)
    return "#" + "".join(f"{round(x * share + y * (1 - share)):02x}" for x, y in pairs)


def luminance(color: str) -> float:
    r, g, b = (
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (x / 255 for x in bytes.fromhex(color[1:]))
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def dress(theme: Theme) -> dict[str, str]:
    """The colours the page wears with a look. Its quieter text is mixed here, because `dim` is too faint to read."""
    p = theme.palette
    return {
        "bg": p.background,
        "bg-end": p.background_end,
        "text": p.text,
        "muted": mix(p.text, p.background, 0.76),
        "accent": p.accent,
        "on-accent": max(("#000000", "#ffffff"), key=lambda c: contrast(c, p.accent)),
        "cursor": p.cursor,
        "line": mix(p.text, p.background, 0.26),
        "raised": mix(p.text, p.background, 0.09),
        "face": css_families(theme),
    }


def css_families(theme: Theme) -> str:
    names = ", ".join(f'"{f}"' for f in theme.type.families)
    first = theme.type.families[0]
    generic = (
        "serif" if first == "Georgia" else "system-ui, sans-serif" if "Segoe" in first else "ui-monospace, monospace"
    )
    return f"{names}, {generic}"


def looks() -> list[dict[str, Any]]:
    return [{**to_json(t), "css": css_families(t), "dress": dress(t)} for t in BUILTIN]


def page(language: str) -> str:
    folder, other = LANGUAGES[language]
    words = {x: json.loads((WEB / f"text.{x}.json").read_text("utf-8")) for x in LANGUAGES}
    text = words[language]
    said = json.dumps(text["said"], ensure_ascii=False).replace("<", "\\u003c")
    up = "../" if folder else ""
    version = html.escape(__version__)
    return Template((WEB / "page.html").read_text("utf-8")).substitute(
        {k: Template(v).substitute(version=version) for k, v in text.items() if isinstance(v, str)},
        lang=language,
        said=said,
        up=up,
        here=ADDRESS + folder,
        address=ADDRESS,
        other=other,
        other_page=up + LANGUAGES[other][0] + "index.html",
        repo=REPOSITORY,
        version=version,
        guide=f"{REPOSITORY}/blob/main/docs/" + ("pt-BR/guia.md" if folder else "guide/user-guide.md"),
        readme=f"{REPOSITORY}/blob/main/" + ("README.pt-BR.md" if folder else "README.md"),
    )


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for language, (folder, _) in LANGUAGES.items():
        (out / folder).mkdir(exist_ok=True)
        write(out / folder / "index.html", page(language))
    found = looks()
    first = next(x for x in found if x["id"] == FIRST_LOOK)
    style = ":root {" + " ".join(f"--{k}: {v};" for k, v in first["dress"].items()) + "}\n"
    write(out / "style.css", style + (WEB / "style.css").read_text("utf-8"))
    for name in SCRIPTS:
        shutil.copyfile(WEB / name, out / name)
    example = re.sub(r"^\[[a-z]+:.*\]\n", "", EXAMPLE.read_text("utf-8"), flags=re.M)
    data = {"looks": found, "first": FIRST_LOOK, "example": example}
    write(out / "data.js", '"use strict";\nvar Data = ' + json.dumps(data, ensure_ascii=False) + ";\n")
    write(out / ".nojekyll", "")
    media = out / "media"
    media.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "docs/media/icon.png", media / "icon.png")
    for name in RECORDINGS:
        shutil.copyfile(ROOT / f"docs/media/{name}.gif", media / f"{name}.gif")


def write(path: Path, text: str) -> None:
    path.write_text(text, "utf-8", newline="\n")


def pictures(out: Path) -> None:
    """The first frame of each recording, shown until somebody plays it, and the picture for shared links."""
    from PySide6.QtGui import QGuiApplication, QImageReader

    from lyritty.domain.timeline import Timeline
    from lyritty.lyrics.lrc import parse_lrc
    from lyritty.motion.evaluator import evaluate
    from lyritty.render.painter import FramePainter

    app = QGuiApplication.instance() or QGuiApplication([])
    for name in RECORDINGS:
        reader = QImageReader(str(out / "media" / f"{name}.gif"))
        frame = reader.read()
        for _ in range(32):  # some way in, so that there are lyrics to see
            following = reader.read()
            if following.isNull():
                break
            frame = following.copy()
        frame.save(str(out / "media" / f"{name}.png"))
    theme = next(t for t in BUILTIN if t.id == FIRST_LOOK)
    lyrics = parse_lrc(EXAMPLE.read_text("utf-8")).lyrics
    state = evaluate(Timeline(lyrics.cues), theme.motion, 6100)
    FramePainter(theme, 1280, 640, title="LyriTTY").image(state).save(str(out / "media" / "share.png"))
    del app


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".local" / "site"
    build(folder)
    pictures(folder)
    print(folder / "index.html")
