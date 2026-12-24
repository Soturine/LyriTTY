"""Live lyrics as a browser source for OBS, on this computer only.

Bound to 127.0.0.1 with a random path, a Host check (DNS rebinding) and a strict CSP. It serves one fixed page and
the current text; it never reads a file or accepts input. It stops with the command that started it.
"""

from __future__ import annotations

import json
import secrets
import sys
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from lyritty.audio.player import Player
from lyritty.domain.theme import Theme, calm
from lyritty.domain.timeline import Timeline
from lyritty.errors import InputError
from lyritty.motion import graphemes
from lyritty.motion.evaluator import FrameState, evaluate
from lyritty.workspace import Workspace, make_player

PAGE = """<!doctype html><meta charset="utf-8"><title>LyriTTY overlay</title>
<style nonce="NONCE">
html,body{margin:0;height:100%;background:transparent;overflow:hidden}
body{display:flex;flex-direction:column;justify-content:center;padding:0 6vw;box-sizing:border-box;
 font-family:FONT,monospace;font-weight:WEIGHT;font-size:6vmin;line-height:1.3;text-align:ALIGN;color:TEXT;
 text-shadow:0 .06em .25em rgba(0,0,0,.7);white-space:pre-wrap;overflow-wrap:anywhere}
.d{color:DIM;font-size:62%}.s{color:ACCENT}.h{visibility:hidden}.c{color:CURSOR}
</style><div id="b" class="d"></div>
<div id="l" aria-live="polite"><span class="d" id="p"></span><span class="s" id="s"></span><span id="v"></span><span
 class="c" id="c"></span><span class="h" id="h"></span></div><div id="t" class="d"></div><div id="a" class="d"></div>
<script nonce="NONCE">
const $=i=>document.getElementById(i);let last="";
async function tick(){try{const r=await fetch("state",{cache:"no-store"});const x=await r.text();if(x!==last){last=x;
const s=JSON.parse(x);for(const k of ["b","p","s","v","c","h","t","a"])$(k).textContent=s[k];$("l").style.opacity=s.o}}
catch(e){$("l").style.opacity=0}setTimeout(tick,33)}tick()
</script>"""


def payload(state: FrameState, theme: Theme) -> dict[str, Any]:
    """The state as plain text pieces: the page only ever sets textContent."""
    gs = graphemes.split(state.line.text) if state.line else ()
    timed = state.word_timing != "none" and theme.motion.highlight != "none"
    sung = min(state.sung, state.visible) if timed else 0
    under = [state.line.translation] if state.line and state.line.translation else []
    under += [c.text for c in state.companions]
    return {
        "p": theme.layout.prefix if state.status != "after" else "",
        "s": "".join(gs[:sung]),
        "v": "".join(gs[sung : state.visible]),
        "h": "".join(gs[state.visible :]),
        "c": {"block": "█", "bar": "▏", "underscore": "▁", "none": ""}[theme.motion.cursor] if state.cursor else "",
        "t": "\n".join(under),
        "b": "\n".join(x.text for x in state.before),
        "a": "\n".join(x.text for x in state.after),
        "o": round(state.opacity, 2),
    }


class Overlay:
    def __init__(
        self,
        timeline: Timeline,
        theme: Theme,
        position: Callable[[], int],
        *,
        port: int = 0,
        reduced_motion: bool = False,
    ) -> None:
        if not 0 <= port <= 65535:
            raise InputError("bad-port", "The port must be from 0 to 65535.")
        self.token = secrets.token_urlsafe(16)
        look = calm(theme) if reduced_motion else theme
        page = PAGE
        family = ",".join(
            json.dumps("".join(ch for ch in f if ch.isalnum() or ch in " -")) for f in theme.type.families
        )
        for key, value in {
            "FONT": family,
            "WEIGHT": str(theme.type.weight),
            "ALIGN": theme.layout.align,
            "TEXT": theme.palette.text,
            "DIM": theme.palette.dim,
            "ACCENT": theme.palette.accent,
            "CURSOR": theme.palette.cursor,
        }.items():
            page = page.replace(key, value)

        def state() -> bytes:
            s = evaluate(timeline, look.motion, position(), reduced_motion=reduced_motion)
            return json.dumps(payload(s, look), ensure_ascii=False).encode()

        self._server = ThreadingHTTPServer(("127.0.0.1", port), _handler(self, page, state))
        self._server.daemon_threads = True
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/{self.token}/"

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        if self._thread.is_alive():
            self._server.shutdown()
        self._server.server_close()


def _handler(overlay: Overlay, page: str, state: Callable[[], bytes]) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "LyriTTY"
        sys_version = ""
        timeout = 30

        def do_GET(self) -> None:
            hosts = {f"127.0.0.1:{overlay.port}", f"localhost:{overlay.port}"}
            if self.headers.get("Host") not in hosts:
                self._send(403, b"", "text/plain", "")
                return
            nonce = secrets.token_urlsafe(12)
            if secrets.compare_digest(self.path.encode(), f"/{overlay.token}/".encode()):
                self._send(200, page.replace("NONCE", nonce).encode(), "text/html; charset=utf-8", nonce)
            elif secrets.compare_digest(self.path.encode(), f"/{overlay.token}/state".encode()):
                self._send(200, state(), "application/json; charset=utf-8", "")
            else:
                self._send(404, b"", "text/plain", "")

        def _send(self, status: int, body: bytes, kind: str, nonce: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            allow = f"script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; " if nonce else ""
            self.send_header(
                "Content-Security-Policy", f"default-src 'none'; {allow}base-uri 'none'; form-action 'none'"
            )
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            """Requests contain the private token, so nothing is logged."""

    return Handler


def serve_workspace(
    ws: Workspace,
    theme: Theme,
    *,
    port: int = 0,
    silent: bool = False,
    start_ms: int = 0,
    reduced_motion: bool = False,
    latency_ms: int = 0,
) -> int:
    """Foreground command: Enter plays/pauses, r restarts, q (or end of input) stops the server."""
    player: Player = make_player(ws, silent=silent, latency_ms=latency_ms)
    overlay = Overlay(ws.project.timeline(), theme, player.position_ms, port=port, reduced_motion=reduced_motion)
    overlay.start()
    try:
        print(f"OBS > Browser Source > URL:\n  {overlay.url}\nOnly this computer can open it.")
        if not player.output.audible:
            print("SILENT: no audio is being played.")
        print("Enter = play/pause   r = restart   q = stop", flush=True)
        player.seek(start_ms)
        for line in sys.stdin:
            command = line.strip().lower()
            if command == "q":
                break
            if command == "r":
                player.seek(start_ms)
            else:
                player.toggle()
    finally:
        overlay.close()
        player.close()
    return 0
