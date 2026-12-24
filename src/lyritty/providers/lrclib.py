"""Optional LRCLIB lookup. Runs only when the user asks, and sends only the title, artist and nothing else.

Results are candidates: the user picks one. Finding lyrics here grants no right to publish them.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from email.message import Message
from typing import Any

from lyritty import __version__
from lyritty.domain.codec import plain
from lyritty.errors import DependencyError, InputError
from lyritty.settings import load
from lyritty.storage.files import cache_dir, write_atomic

URL = "https://lrclib.net/api/search"
#: LRCLIB asks clients for a name, a version and a page or e-mail. LyriTTY has no public page to give, and will not
#: make one up, so the person who searches says how to be reached. Without that, nothing is sent.
AGENT = f"LyriTTY/{__version__}"
TIMEOUT_S = 10
MAX_BYTES = 5 * 1024 * 1024
CACHE_S = 7 * 24 * 3600
MAX_WAIT_S = 5

#: get(url) -> (status, headers, body). Replaced in tests; never used without an explicit user action.
Get = Callable[[str], tuple[int, Message, bytes]]


@dataclass(frozen=True, slots=True)
class Query:
    title: str
    artist: str = ""
    duration_ms: int | None = None


@dataclass(frozen=True, slots=True)
class Match:
    title: str
    artist: str
    album: str
    duration_ms: int
    synced: bool
    text: str
    delta_ms: int | None

    def summary(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "duration_ms": self.duration_ms,
            "synced": self.synced,
            "delta_ms": self.delta_ms,
        }


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def contact() -> str:
    """From LYRITTY_CONTACT or the settings. Only characters that are safe in a header."""
    text = (os.environ.get("LYRITTY_CONTACT") or load().contact).strip()
    return text if text.isascii() and text.isprintable() else ""


def _http_get(url: str) -> tuple[int, Message, bytes]:
    who = contact()
    if not who:
        raise InputError(
            "no-contact",
            "LRCLIB asks for a page or e-mail to reach whoever searches, and none is set.",
            "Set one in the Studio's settings or in LYRITTY_CONTACT. It is sent to lrclib.net with each search.",
        )
    agent = f"{AGENT} ({who})"
    request = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "application/json"})  # noqa: S310
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=TIMEOUT_S) as r:
            return r.status, r.headers, r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, b""


def search(query: Query, get: Get = _http_get, sleep: Callable[[float], None] = time.sleep) -> list[Match]:
    title, artist = query.title.strip()[:200], query.artist.strip()[:200]
    if not title:
        raise InputError("no-title", "Type a song title to search.")
    params = {"track_name": title, **({"artist_name": artist} if artist else {})}
    url = f"{URL}?{urllib.parse.urlencode(params)}"
    body, fresh = _cached(url), False
    if body is None:
        body = _fetch(url, get, sleep)
        fresh = True
    try:
        rows = json.loads(body)
    except (ValueError, RecursionError) as exc:
        raise DependencyError("lookup-invalid", "The lyrics service sent an unreadable answer.") from exc
    if not isinstance(rows, list):
        raise DependencyError("lookup-invalid", "The lyrics service sent an unreadable answer.")
    if fresh:
        _store(url, body)  # only a usable answer, or a broken one would be repeated until it expires
    found = [m for r in rows[:100] if (m := _match(r, query.duration_ms)) is not None]
    # Same length first: another edit of the same song is the usual cause of drifting lyrics.
    found.sort(
        key=lambda m: (abs(m.delta_ms) > 2000 if m.delta_ms is not None else False, not m.synced, abs(m.delta_ms or 0))
    )
    return found[:20]


def _fetch(url: str, get: Get, sleep: Callable[[float], None]) -> bytes:
    for attempt in (1, 2):
        try:
            status, headers, body = get(url)
        except (OSError, http.client.HTTPException) as exc:
            raise DependencyError(
                "lookup-offline",
                "The lyrics service could not be reached.",
                "Everything else works offline; you can import a lyrics file instead.",
            ) from exc
        if status == 200:
            if len(body) > MAX_BYTES:
                raise DependencyError("lookup-invalid", "The lyrics service sent too much data.")
            return body
        if status == 429:
            wait = _retry_after(headers)
            if attempt == 1 and wait <= MAX_WAIT_S:
                sleep(wait * random.uniform(1.0, 1.3))  # noqa: S311 - spreads retries, as the service asks
                continue
            raise DependencyError("lookup-busy", f"The lyrics service asked to wait {wait:.0f} s before trying again.")
        break
    raise DependencyError("lookup-failed", f"The lyrics service answered with an error ({status}).")


def _retry_after(headers: Message) -> float:
    try:
        return max(1.0, float(headers.get("Retry-After", "60")))
    except ValueError:
        return 60.0


def _match(row: Any, wanted_ms: int | None) -> Match | None:
    if not isinstance(row, dict):
        return None
    synced, untimed = row.get("syncedLyrics"), row.get("plainLyrics")
    text = synced if isinstance(synced, str) and synced.strip() else untimed
    if not isinstance(text, str) or not text.strip():
        return None
    seconds = row.get("duration")
    ms = int(seconds * 1000) if isinstance(seconds, int | float) and 0 <= seconds < 86_400 else 0

    def name(key: str) -> str:
        value = row.get(key)
        return "".join(ch for ch in value if ch.isprintable())[:200] if isinstance(value, str) else ""

    return Match(
        name("trackName"),
        name("artistName"),
        name("albumName"),
        ms,
        text is synced,
        plain(text),
        ms - wanted_ms if wanted_ms is not None and ms else None,
    )


def _cache_file(url: str) -> Any:
    return cache_dir() / "lookup" / f"{hashlib.sha256(url.encode()).hexdigest()[:32]}.json"


def _cached(url: str) -> bytes | None:
    path = _cache_file(url)
    try:
        if time.time() - path.stat().st_mtime < CACHE_S:
            data: bytes = path.read_bytes()
            return data
    except OSError:
        pass
    return None


def _store(url: str, body: bytes) -> None:
    import contextlib

    with contextlib.suppress(Exception):
        write_atomic(_cache_file(url), body)
