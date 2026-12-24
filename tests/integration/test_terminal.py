"""FR-023: the installed command in a real pseudo-terminal, the same kind VS Code and Windows Terminal use.

The other terminal tests drive the program from inside. These start it as a separate process, type into it and read
back what a terminal would show, so they also cover start-up, exit codes and how the terminal is left behind.
"""

from __future__ import annotations

import os
import queue
import shutil
import sys
import threading
import time

import pytest

from lyritty.cli import DEMO

winpty = pytest.importorskip("winpty", reason="needs the Windows pseudo-terminal")
pyte = pytest.importorskip("pyte")

ESC = "\x1b"
RESTORED = ("\x1b[?1049l", "\x1b[?25h", "\x1b[?1000l")  # normal screen, cursor visible, mouse left alone


class Terminal:
    def __init__(self, tmp_path, *argv, rows=20, columns=90, code=None, **env):
        run = ["-c", code] if code else ["-m", "lyritty", *map(str, argv)]
        keep = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "LYRITTY_DEBUG")}
        self.process = winpty.PtyProcess.spawn(
            [sys.executable, *run], dimensions=(rows, columns), cwd=str(tmp_path), env={**keep, **env}
        )
        self.view = pyte.Screen(columns, rows)
        self._stream = pyte.Stream(self.view)
        self.raw = ""
        self._queue: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            while True:
                self._queue.put(self.process.read(65536))
        except (EOFError, OSError):
            self._queue.put(None)

    def _pump(self, seconds):
        try:
            data = self._queue.get(timeout=seconds)
        except queue.Empty:
            return
        if data:
            self.raw += data
            self._stream.feed(data)

    @property
    def text(self):
        return "\n".join(line.rstrip() for line in self.view.display)

    def until(self, wanted, seconds=20):
        ends = time.monotonic() + seconds
        while not (wanted(self) if callable(wanted) else wanted in self.text):
            assert time.monotonic() < ends, f"never saw {wanted!r}:\n{self.text}"
            self._pump(0.05)

    def type(self, keys):
        self.process.write(keys)

    def resize(self, rows, columns):
        self.process.setwinsize(rows, columns)
        self.view.resize(rows, columns)

    def finish(self, seconds=15):
        ends = time.monotonic() + seconds
        while self.process.isalive():
            assert time.monotonic() < ends, f"still running:\n{self.text}"
            self._pump(0.05)
        for _ in range(4):
            self._pump(0.05)
        return self.process.exitstatus


@pytest.fixture
def terminal(tmp_path):
    opened = []

    def start(*argv, **kw):
        opened.append(Terminal(tmp_path, *argv, **kw))
        return opened[-1]

    yield start
    for x in opened:
        if x.process.isalive():
            x.process.terminate(force=True)


@pytest.mark.parametrize("key", [ESC, "q", "\x03"], ids=["esc", "q", "ctrl-c"])
def test_every_way_out_gives_the_terminal_back(terminal, key):
    term = terminal("film", "--demo", "--countdown", "0")
    term.until("Night turns")
    term.type(key)
    assert term.finish() == 0
    for sequence in RESTORED:
        assert sequence in term.raw
    assert term.raw.rfind("\x1b[?1049l") > term.raw.rfind("\x1b[?1049h")
    assert "Traceback" not in term.raw


def test_excerpt_from_a_path_with_spaces_and_accents(terminal, tmp_path):
    song = tmp_path / "minha canção (demo).elrc"
    shutil.copy(DEMO, song)
    term = terminal(
        "film", song, "--start", "0:12", "--end", "0:15", "--theme", "late", "--countdown", "0", "--show-title",
        "--silent",
    )  # fmt: skip
    term.until("Um coração de néon acorda")
    assert "LyriTTY demo - Signal" in term.text
    assert "Night turns" not in term.text
    term.type("q")
    assert term.finish() == 0


def test_resizing_while_it_plays_redraws_cleanly(terminal):
    term = terminal("film", "--demo", "--countdown", "0", "--progress")
    term.until("Night turns")
    for rows, columns in ((8, 40), (30, 120), (5, 24)):
        term.resize(rows, columns)
        term.until(lambda t: "━" in t.view.display[-1] or "─" in t.view.display[-1])
        bars = [line for line in term.view.display if "─" in line or "━" in line]
        assert len(bars) == 1, term.text  # nothing left over from the old size
    term.type(ESC)
    assert term.finish() == 0


@pytest.mark.parametrize(
    ("option", "present", "absent"),
    [("truecolor", "[38;2;", "[38;5;"), ("256", "[38;5;", "[38;2;"), ("16", "[92", "[38;"), ("none", "", "[38;")],
)
def test_colors_follow_the_terminal(terminal, option, present, absent):
    term = terminal("film", "--demo", "--countdown", "0", "--colors", option, "--theme", "classic")
    term.until("Night turns")
    term.type(ESC)
    assert term.finish() == 0
    lyrics = term.raw[term.raw.index("\x1b[?1049h") :]
    if present:
        assert present in lyrics or present.replace("[", ";") in lyrics
    assert absent not in lyrics
    if option in ("16", "none"):
        assert "[48;" not in lyrics  # the terminal keeps its own background


def test_no_file_asks_and_shows_the_command_for_next_time(terminal, tmp_path):
    song = tmp_path / "meu ensaio.elrc"
    shutil.copy(DEMO, song)
    term = terminal("film", "--countdown", "0", columns=140, rows=40)
    term.until("drag the file here")
    term.type("nothing.elrc\r")
    term.until(lambda t: t.text.count("drag the file here") == 2)
    term.type(f'& "{song}"\r')  # what PowerShell's terminal pastes when a file is dragged in
    term.until("Theme number")
    term.type("2\r")
    term.until("First line")
    term.type("4\r")
    term.until("Last line")
    term.type("4\r")
    # A long folder name makes the command wrap, so the rows are read as one.
    term.until(lambda t: "--theme neon-typewriter --start 0:12.000 --end 0:15.000" in "".join(t.view.display))
    term.type("\r")
    term.until(lambda t: "\x1b[?1049h" in t.raw and "Um coração" in t.text)
    term.type(ESC)
    assert term.finish() == 0


def test_giving_up_on_the_questions(terminal):
    term = terminal("film")
    term.until("drag the file here")
    # In the microseconds between showing the question and reading the keyboard, Python on Windows notes Ctrl+C but
    # acts on it only at the next key (seen once in 24 tries on a busy computer). Nobody types that fast.
    ends = time.monotonic() + 0.5
    while time.monotonic() < ends:
        term._pump(0.05)
    term.type("\x03")
    assert term.finish() == 130
    assert "Traceback" not in term.raw


def test_an_internal_error_leaves_no_trace_on_the_film(terminal):
    code = (
        "import sys; from lyritty import cli; from lyritty.tui import app\n"
        "def broken(*a, **k): raise RuntimeError('secret-value')\n"
        "app.evaluate = broken\n"
        "sys.exit(cli.main(['film', '--demo', '--countdown', '0']))"
    )
    term = terminal(code=code)
    assert term.finish() == 5
    assert "internal error (RuntimeError)" in term.raw
    assert "secret-value" not in term.raw
    assert term.raw.rfind("\x1b[?1049l") > term.raw.rfind("\x1b[?1049h")
