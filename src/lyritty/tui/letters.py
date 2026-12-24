"""Large letters made of half blocks, for lyrics that a phone can read from across the desk.

Drawn for this project. Each letter is a small picture: rows from top to bottom, `#` for ink. Capitals fill rows 0 to 6,
small letters start at row 2, tails use rows 7 and 8. One more row on top holds the accents of capitals. Letters that
are not here (other scripts, emoji) keep the terminal's own text: the caller asks `fits` first.
"""

from __future__ import annotations

import unicodedata
from functools import lru_cache

from lyritty.motion import graphemes

#: Terminal rows of one line of large text: ten rows of dots, two in each cell.
ROWS = 5
_DOTS = 10

_GLYPHS = {
    "A": ".###./#...#/#...#/#####/#...#/#...#/#...#",
    "B": "####./#...#/#...#/####./#...#/#...#/####.",
    "C": ".####/#..../#..../#..../#..../#..../.####",
    "D": "####./#...#/#...#/#...#/#...#/#...#/####.",
    "E": "#####/#..../#..../####./#..../#..../#####",
    "F": "#####/#..../#..../####./#..../#..../#....",
    "G": ".####/#..../#..../#..##/#...#/#...#/.####",
    "H": "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    "I": "###/.#./.#./.#./.#./.#./###",
    "J": "...#/...#/...#/...#/...#/#..#/.##.",
    "K": "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    "L": "#.../#.../#.../#.../#.../#.../####",
    "M": "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    "N": "#...#/##..#/##..#/#.#.#/#..##/#..##/#...#",
    "O": ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    "P": "####./#...#/#...#/####./#..../#..../#....",
    "Q": ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    "R": "####./#...#/#...#/####./#.#../#..#./#...#",
    "S": ".####/#..../#..../.###./....#/....#/####.",
    "T": "#####/..#../..#../..#../..#../..#../..#..",
    "U": "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    "V": "#...#/#...#/#...#/#...#/.#.#./.#.#./..#..",
    "W": "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    "X": "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",
    "Y": "#...#/#...#/.#.#./..#../..#../..#../..#..",
    "Z": "#####/....#/...#./..#../.#.../#..../#####",
    "a": "//.##./...#/.###/#..#/.###",
    "b": "#.../#.../###./#..#/#..#/#..#/###.",
    "c": "//.###/#.../#.../#.../.###",
    "d": "...#/...#/.###/#..#/#..#/#..#/.###",
    "e": "//.##./#..#/####/#.../.###",
    "f": ".##/#../###/#../#../#../#..",
    "g": "//.###/#..#/#..#/#..#/.###/...#/###.",
    "h": "#.../#.../###./#..#/#..#/#..#/#..#",
    "i": "#/./#/#/#/#/#",
    "j": ".#/../.#/.#/.#/.#/.#/.#/#.",
    "k": "#.../#.../#..#/#.#./##../#.#./#..#",
    "l": "#./#./#./#./#./#./##",
    "m": "//####./#.#.#/#.#.#/#.#.#/#.#.#",
    "n": "//###./#..#/#..#/#..#/#..#",
    "o": "//.##./#..#/#..#/#..#/.##.",
    "p": "//###./#..#/#..#/#..#/###./#.../#...",
    "q": "//.###/#..#/#..#/#..#/.###/...#/...#",
    "r": "//#.#/##./#../#../#..",
    "s": "//.###/#.../.##./...#/###.",
    "t": "#../#../###/#../#../#../.##",
    "u": "//#..#/#..#/#..#/#..#/.###",
    "v": "//#...#/#...#/.#.#./.#.#./..#..",
    "w": "//#...#/#.#.#/#.#.#/#.#.#/.#.#.",
    "x": "//#..#/#..#/.##./#..#/#..#",
    "y": "//#..#/#..#/#..#/#..#/.###/...#/###.",
    "z": "//####/...#/.##./#.../####",
    "0": ".##./#..#/#..#/#..#/#..#/#..#/.##.",
    "1": ".#./##./.#./.#./.#./.#./###",
    "2": "###./...#/...#/.##./#.../#.../####",
    "3": "###./...#/...#/.##./...#/...#/###.",
    "4": "#..#/#..#/#..#/####/...#/...#/...#",
    "5": "####/#.../#.../###./...#/...#/###.",
    "6": ".##./#.../#.../###./#..#/#..#/.##.",
    "7": "####/...#/...#/..#./.#../.#../.#..",
    "8": ".##./#..#/#..#/.##./#..#/#..#/.##.",
    "9": ".##./#..#/#..#/.###/...#/...#/.##.",
    " ": "...",
    ".": "//////#",
    ",": "//////.#/.#/#.",
    ":": "///#/././#",
    ";": "///.#/../../.#/.#/#.",
    "!": "#/#/#/#/#/./#",
    "?": "###./...#/...#/.##./.#../..../.#..",
    "'": "#/#",
    '"': "#.#/#.#",
    "-": "////###",
    "+": "//.#./.#./###/.#./.#.",
    "=": "///###/.../###",
    "_": "//////####",
    "/": "..#/..#/.#./.#./.#./#../#..",
    "(": ".#/#./#./#./#./#./.#",
    ")": "#./.#/.#/.#/.#/.#/#.",
    "*": "//#.#/.#./#.#",
    "&": ".#../#.#./#.#./.#../#.##/#.#./.#.#",
    "%": "#..#/#..#/..#./.##./.#../#..#/#..#",
    "#": "//.#.#./#####/.#.#./#####/.#.#.",
    "$": "..#../.####/#.#../.###./..#.#/####./..#..",
    ">": "//#../.#./..#/.#./#..",
    "<": "//..#/.#./#../.#./..#",
    "ı": "//#/#/#/#/#",
    "ß": ".##./#..#/#..#/#.#./#..#/#..#/#.#.",
    "¿": "..#./..../..#./.##./#.../#.../.###",
    "¡": "//#/./#/#/#/#/#",
    "…": "//////#.#.#",
}
_SAME = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\u00a0": " "}
#: Accents in two rows for small letters.
_ABOVE = {
    "\u0300": ("#.", ".#"),
    "\u0301": (".#", "#."),
    "\u0302": (".#.", "#.#"),
    "\u0303": (".#.#", "#.#."),
    "\u0304": ("...", "###"),
    "\u0308": ("...", "#.#"),
    "\u030a": (".#.", ".#."),
    "\u030c": ("#.#", ".#."),
}
_CEDILLA = "\u0327"


def _on_capital(mark: str, width: int) -> str:
    """There is one row above a capital, so the accent becomes a dash on the side it leans to."""
    if mark == "\u0301":
        return "##".rjust(width, ".") if width > 3 else "..#"
    if mark == "\u0300":
        return "##".ljust(width, ".") if width > 3 else "#.."
    if mark in ("\u0303", "\u0308", "\u030c"):
        ink = "##" if mark == "\u0303" and width > 4 else "#"
        return ink + "." * (width - 2 * len(ink)) + ink
    return _center("###" if mark == "\u0304" else "#", width)


def _center(row: str, width: int) -> str:
    left = (width - len(row)) // 2
    return ("." * max(0, left) + row)[:width].ljust(width, ".")


@lru_cache(maxsize=1024)
def _dots(grapheme: str) -> tuple[str, ...] | None:
    """The picture of one letter with its accents, as `_DOTS` rows of the same width."""
    base, *marks = list(unicodedata.normalize("NFD", _SAME.get(grapheme, grapheme)) or " ")
    art = _GLYPHS.get("ı" if base == "i" and marks else base)
    if art is None or any(m not in _ABOVE and m != _CEDILLA for m in marks):
        return None
    rows = art.split("/")
    width = max(3 if marks else 1, *map(len, rows))
    grid = ["." * width] + [_center(r, width) if marks and len(r) < width else r.ljust(width, ".") for r in rows]
    grid += ["." * width] * (_DOTS - len(grid))
    for m in marks:
        if m == _CEDILLA:
            grid[8], grid[9] = _center(".#", width), _center("#.", width)
        elif base.isupper():
            grid[0] = _on_capital(m, width)
        else:
            grid[0], grid[1] = (_center(r, width) for r in _ABOVE[m])
    return tuple(grid)


@lru_cache(maxsize=1024)
def cells(grapheme: str) -> tuple[str, ...]:
    """The letter as `ROWS` strings of block characters, with the space that follows it."""
    grid = _dots(grapheme) or ("",) * _DOTS
    blocks = {("#", "#"): "█", ("#", "."): "▀", (".", "#"): "▄", (".", "."): " "}
    return tuple(
        "".join(blocks[pair] for pair in zip(grid[i], grid[i + 1], strict=True)) + " " for i in range(0, _DOTS, 2)
    )


def width(grapheme: str) -> int:
    return len(cells(grapheme)[0])


def fits(text: str) -> bool:
    return all(_dots(g) is not None for g in graphemes.split(text))


def wrap(text: str, columns: int) -> list[tuple[int, int]] | None:
    """Ranges of graphemes, one per line, broken between words. None when a single word is too wide."""
    gs = graphemes.split(text)
    out: list[tuple[int, int]] = []
    start = used = 0
    space: int | None = None
    for i, g in enumerate(gs):
        if g == " ":
            space = i
        used += width(g)
        if used > columns and g != " ":
            if space is None:
                return None
            out.append((start, space + 1))
            start, space = space + 1, None
            used = sum(width(x) for x in gs[start : i + 1])
            if used > columns:
                return None
    out.append((start, len(gs)))
    return out
