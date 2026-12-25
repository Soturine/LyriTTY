"""FR-010 and the overlay: no test here leaves this machine."""

import http.client
import json
import socket
import time
from dataclasses import replace
from email.message import Message

import pytest

from lyritty import settings
from lyritty.domain.cues import Cue
from lyritty.domain.theme import builtin
from lyritty.domain.timeline import Timeline
from lyritty.errors import DependencyError
from lyritty.overlay.server import Overlay
from lyritty.providers.lrclib import Query, search
from tests.helpers.errors import refused

ROWS = [
    {"trackName": "Song (live)", "artistName": "A", "albumName": "L", "duration": 200, "syncedLyrics": "[00:01.00]x"},
    {"trackName": "Song", "artistName": "A", "albumName": None, "duration": 180.5, "plainLyrics": "only text"},
    {
        "trackName": "Song",
        "artistName": "A",
        "albumName": "S",
        "duration": 180,
        "syncedLyrics": "[00:01.00]y",
        "plainLyrics": "y",
    },
    {"trackName": "Instrumental", "duration": 180, "syncedLyrics": None, "plainLyrics": None},
    "junk",
    {"duration": "x"},
]


class Server:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        status, headers, body = self.answers.pop(0)
        m = Message()
        for k, v in headers.items():
            m[k] = v
        return status, m, body


OK = (200, {}, json.dumps(ROWS).encode())


def test_same_length_and_synced_results_come_first():
    server = Server(OK)
    got = search(Query("Song", "A", 180_000), server)
    assert [(m.duration_ms, m.synced, m.delta_ms) for m in got] == [
        (180_000, True, 0),
        (180_500, False, 500),
        (200_000, True, 20_000),
    ]
    assert server.urls == ["https://lrclib.net/api/search?track_name=Song&artist_name=A"]


def test_nothing_is_sent_without_a_contact_and_only_that_contact_with_it(monkeypatch):
    import urllib.request

    from lyritty.providers import lrclib

    seen = []

    class Opener:
        def open(self, request, timeout):
            seen.append(dict(request.header_items()))
            raise OSError("no network in tests")

    monkeypatch.setattr(urllib.request, "build_opener", lambda *a: Opener())
    url = "https://lrclib.net/api/search?track_name=x"
    for contact in ("", "  ", "bad\r\nX-Evil: 1", "não-ascii"):
        monkeypatch.setenv("LYRITTY_CONTACT", contact)
        with refused("no-contact"):
            lrclib._http_get(url)
    assert seen == []
    monkeypatch.setenv("LYRITTY_CONTACT", "https://example.org/me")
    with pytest.raises(OSError, match="no network"):
        lrclib._http_get(url)
    monkeypatch.delenv("LYRITTY_CONTACT")
    settings.save(replace(settings.load(), contact="me@example.org"))
    with pytest.raises(OSError, match="no network"):
        lrclib._http_get(url)
    assert [h["User-agent"] for h in seen] == [
        f"{lrclib.AGENT} (https://example.org/me)",
        f"{lrclib.AGENT} (me@example.org)",
    ]
    assert all(set(h) == {"User-agent", "Accept"} for h in seen)


def test_the_real_client_against_a_real_server_on_this_computer(monkeypatch):
    """Redirects are not followed, headers arrive, and a cut answer is a clean error."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread

    from lyritty.providers import lrclib

    plan = [("429", b""), ("200", OK[2]), ("302", b""), ("cut", b"[")]
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append((self.path, self.headers["User-Agent"]))
            status, body = plan.pop(0)
            self.send_response(200 if status == "cut" else int(status))
            if status == "429":
                self.send_header("Retry-After", "1")
            if status == "302":
                self.send_header("Location", "/elsewhere")
            self.send_header("Content-Length", "500" if status == "cut" else str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
    monkeypatch.setenv("LYRITTY_CONTACT", "test@example.org")
    monkeypatch.setattr(lrclib, "URL", f"http://127.0.0.1:{server.server_port}/api/search")
    try:
        waits = []
        assert len(search(Query("Canção", "É"), sleep=waits.append)) == 3
        assert waits
        with refused("lookup-failed"):
            search(Query("moved"))
        with refused("lookup-invalid"):
            search(Query("cut"))
    finally:
        server.shutdown()
        server.server_close()
    assert asked[0] == (
        "/api/search?track_name=Can%C3%A7%C3%A3o&artist_name=%C3%89",
        f"{lrclib.AGENT} (test@example.org)",
    )
    assert [path for path, _ in asked[2:]] == ["/api/search?track_name=moved", "/api/search?track_name=cut"]


def test_answers_are_cached_so_repeating_works_offline():
    search(Query("Song"), Server(OK))
    assert len(search(Query("Song"), Server())) == 3


def test_429_waits_as_asked_once_then_gives_up():
    waits = []
    assert search(Query("Song"), Server((429, {"Retry-After": "2"}, b""), OK), waits.append)
    assert len(waits) == 1
    assert 2.0 <= waits[0] <= 2.6  # never earlier than asked, slightly later at random
    for answers in (
        [(429, {"Retry-After": "120"}, b"")],
        [(429, {"Retry-After": "1"}, b"")] * 2,
        [(429, {"Retry-After": "soon"}, b"")],
    ):
        with pytest.raises(DependencyError) as err:
            search(Query("Other"), Server(*answers), waits.append)
        assert err.value.code == "lookup-busy"


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        ((500, {}, b""), "lookup-failed"),
        ((302, {}, b""), "lookup-failed"),
        ((200, {}, b"<html>"), "lookup-invalid"),
        ((200, {}, b"{}"), "lookup-invalid"),
    ],
)
def test_bad_answers(answer, code):
    with pytest.raises(DependencyError) as err:
        search(Query("Song"), Server(answer))
    assert err.value.code == code
    assert search(Query("Song"), Server(OK))  # the broken answer was not kept


def test_offline_and_empty_title():
    failures = [TimeoutError(), http.client.IncompleteRead(b"half"), http.client.BadStatusLine("?")]

    def down(url):
        raise failures.pop()

    while failures:
        with pytest.raises(DependencyError) as err:
            search(Query("Song"), down)
        assert err.value.code == "lookup-offline"
    with refused("no-title"):
        search(Query("  "), down)


@pytest.fixture
def overlay():
    lines = [Cue("a", "<img src=x onerror=alert(1)>", 0, 1000), Cue("b", "Second", 1000, source_order=1)]
    now = [500]
    o = Overlay(Timeline(lines, 5000), builtin("high-contrast"), lambda: now[0])
    o.start()
    o.now = now
    yield o
    o.close()


def get(o, path, host=None):
    c = http.client.HTTPConnection("127.0.0.1", o.port, timeout=5)
    c.request("GET", path, headers={"Host": host or f"127.0.0.1:{o.port}"})
    r = c.getresponse()
    body = r.read().decode()
    c.close()
    return r, body


def test_overlay_serves_only_its_page_and_state(overlay):
    r, page = get(overlay, f"/{overlay.token}/")
    assert r.status == 200
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers.get("Access-Control-Allow-Origin") is None
    assert "innerHTML" not in page
    state = json.loads(get(overlay, f"/{overlay.token}/state")[1])
    assert state["v"] == "<img src=x onerror=alert(1)>"
    overlay.now[0] = 1000
    assert json.loads(get(overlay, f"/{overlay.token}/state")[1])["v"] == "Second"
    for path in ("/", "/state", f"/{overlay.token}/../x", f"/{overlay.token}/../../etc/passwd", "/wrong/state"):
        assert get(overlay, path)[0].status == 404


def test_overlay_rejects_foreign_hosts_and_is_not_on_the_network(overlay):
    assert get(overlay, f"/{overlay.token}/state", host="evil.example")[0].status == 403
    try:
        lan = socket.gethostbyname(socket.gethostname())
    except OSError:  # a computer without a network does not even know its own name
        lan = "127.0.0.1"
    if lan.startswith("127."):
        pytest.skip("this machine has no LAN address")
    with socket.socket() as s:
        s.settimeout(1)
        assert s.connect_ex((lan, overlay.port)) != 0


def test_overlay_stops_listening_when_closed():
    o = Overlay(Timeline([]), builtin("high-contrast"), lambda: 0)
    o.start()
    o.close()
    time.sleep(0.05)
    with socket.socket() as s:
        s.settimeout(1)
        assert s.connect_ex(("127.0.0.1", o.port)) != 0


def test_lyrics_from_the_service_cannot_drive_the_terminal():
    row = {"trackName": "a\x1b[2J", "syncedLyrics": "[00:01.00]x\x1b[2Jy", "duration": 5}
    found = search(Query("one"), lambda url: (200, Message(), json.dumps([row]).encode()))
    assert (found[0].title, found[0].text) == ("a[2J", "[00:01.00]x[2Jy")
