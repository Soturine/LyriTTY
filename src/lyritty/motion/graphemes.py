"""Text is counted, cut and measured by grapheme cluster, never by code point."""

from __future__ import annotations

from functools import lru_cache

from wcwidth import iter_graphemes, wcswidth


@lru_cache(maxsize=8192)
def split(text: str) -> tuple[str, ...]:
    return tuple(iter_graphemes(text))


def count(text: str) -> int:
    return len(split(text))


def prefix(text: str, n: int) -> str:
    return "".join(split(text)[: max(0, n)])


def cells(text: str) -> int:
    """Terminal columns used by `text`; unprintable content counts as zero."""
    return max(0, wcswidth(text))


def utf16_offsets(text: str) -> list[int]:
    """UTF-16 offset of each grapheme boundary (Qt indexes text in UTF-16 units). Has count+1 entries."""
    out, at = [0], 0
    for g in split(text):
        at += len(g.encode("utf-16-le")) // 2
        out.append(at)
    return out


def wrap(text: str, width: int) -> list[tuple[int, int]]:
    """Word-wrap into (start, end) grapheme ranges that each fit `width` cells."""
    gs = split(text)
    width = max(1, width)
    lines: list[tuple[int, int]] = []
    start = 0
    while start < len(gs):
        used, end, last_space = 0, start, -1
        while end < len(gs):
            w = cells(gs[end])
            if used + w > width and end > start:
                break
            if gs[end].isspace():
                last_space = end
            used += w
            end += 1
        if end < len(gs) and not gs[end].isspace() and last_space > start:
            end = last_space
        lines.append((start, end))
        start = end
        while start < len(gs) and gs[start].isspace():
            start += 1
    return lines or [(0, 0)]
