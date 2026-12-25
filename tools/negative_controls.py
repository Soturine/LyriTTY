"""Do the tests notice when a critical rule is broken? Breaks one rule at a time in a copy and expects a red result.

    python tools/negative_controls.py

Each rule is a line of code and a wrong version of it. The project itself is never touched.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = "src/lyritty/"
UNIT = "tests/unit/"
TIMELINE, PLAYER, EDIT = UNIT + "test_timeline.py", UNIT + "test_player.py", UNIT + "test_editing.py"
STORAGE, LRC, NET = UNIT + "test_storage.py", UNIT + "test_lrc.py", "tests/integration/test_network.py"
VIDEO, VERIFY = "tests/system/test_render.py", "tests/integration/test_verify.py"
WEB, MOTION = UNIT + "test_web.py", UNIT + "test_motion.py"
TUI, STUDIO = "tests/integration/test_tui.py", "tests/integration/test_studio.py"

#: what breaks, file, right line, wrong line, tests that must notice
# ruff: noqa: E501 - one rule per line reads better than wrapped code fragments
RULES = (
    ("a line is still shown at its end", "domain/timeline.py", "self.cues[i].end_ms > t_ms", "self.cues[i].end_ms >= t_ms", TIMELINE),
    ("overlap puts the older line in front", "domain/timeline.py", "(-r.start_ms, r.cue", "(r.start_ms, r.cue", TIMELINE),
    ("the global offset is ignored", "domain/timeline.py", "(c.start_ms + global_offset_ms + c.offset_ms,", "(c.start_ms + c.offset_ms,", TIMELINE),
    ("the LRC offset keeps the wrong sign", "lyrics/lrc.py", "offset = -int(value)", "offset = int(value)", LRC),
    ("a new edit keeps the old redo", "domain/editing.py", "        self._future.clear()\n        self._notify()", "        self._notify()", EDIT),
    ("tapping ignores the global offset", "domain/editing.py", "start = _clamp(media_ms - project.global_offset_ms -", "start = _clamp(media_ms -", EDIT),
    ("the clock runs ahead of a stalled device", "audio/player.py", "min(float(best.frames), max(", "max(0.0, max(", PLAYER),
    ("a seek keeps blocks queued before it", "audio/player.py", "min(len(self._pcm), max(0, frame)))\n        self._segments.clear()", "min(len(self._pcm), max(0, frame)))", PLAYER),
    ("a lost device goes unnoticed", "audio/player.py", "return not self._output.alive or self._clock()", "return False and self._clock()", PLAYER),
    ("pausing jumps to the end of what was queued", "audio/player.py", '(self._state != "playing" and self._drained(now))', 'self._state != "playing"', PLAYER),
    ("resuming forgets what is still sounding", "audio/player.py", "            elif not draining:\n", "            else:\n", PLAYER),
    ("saving elsewhere keeps the old relative name", "storage/projects.py", "p = old.parent / p", "return raw", STORAGE),
    ("a package may hold two files with one name", "storage/projects.py", "if same in seen:", "if False:", STORAGE),
    ("a failed unpacking leaves its files", "storage/projects.py", "shutil.rmtree(stage, ignore_errors=True)", "pass", STORAGE),
    ("a check with only skipped tests passes", "../../scripts/verify.py", 'if counts["passed"] < 1:', "if False:", VERIFY),
    ("a check of a changing project passes", "../../scripts/verify.py", "changed = after != before", "changed = False", VERIFY),
    ("a check that did not run a part passes", "../../scripts/verify.py", "missed = [name for name in asked if name not in done]", "missed: list[str] = []", VERIFY),
    ("a package may write outside its folder", "storage/projects.py", "not (manifest or (folder == \"media\" and _portable_name(name)))", "False", STORAGE),
    ("a package may expand without limit", "storage/projects.py", "or info.file_size > MAX_BUNDLE_RATIO", "or 0 > MAX_BUNDLE_RATIO", STORAGE),
    ("a newer project version is opened anyway", "storage/projects.py", "while version != SCHEMA_VERSION:", "while version == '0.1-draft':", STORAGE),
    ("a broken answer is cached", "providers/lrclib.py", "        fresh = True\n", "        fresh = False\n        _store(url, body)\n", NET),
    ("redirects are followed", "providers/lrclib.py", "build_opener(_NoRedirect)", "build_opener()", NET),
    ("export frames are one frame late", "render/spec.py", "Fraction(frame * 1000)", "Fraction((frame + 1) * 1000)", VIDEO),
    ("a video with missing frames is accepted", "render/pipeline.py", "or counted != frames:", "or counted < 0:", VIDEO),
    ("an existing file is replaced without asking", "render/pipeline.py", "if job.out.exists() and not job.overwrite:", "if False:", VIDEO),
    ("a project keeps terminal commands in its text", "domain/codec.py", "return plain(value)", "return value", STORAGE),
    ("a mixed-slash network path is followed", "storage/projects.py", r'raw[0] in "\\/" and raw[1] in "\\/"', r'raw[:2] in ("\\\\", "//")', STORAGE),
    ("a search is sent without a contact", "providers/lrclib.py", "    if not who:\n", "    if False:\n", NET),
    ("a single pass plays past the excerpt", "audio/player.py", "if loop and limit == loop[1] and not self._once:", "if loop and limit == loop[1]:", PLAYER),
    ("snapping works when it is off", "studio/tape.py", "if not self.snap:", "if False:", STUDIO),
    ("motion ignores the setting", "studio/anim.py", "return _wanted and _system_allows()", "return True", STUDIO),
    ("the lead-in is forgotten", "tui/app.py", "self._from = max(0, self._lyrics_from - self.shown.pre_roll_ms)", "self._from = self._lyrics_from", TUI),
    ("large letters are used for any script", "tui/letters.py", "all(_dots(g) is not None for g", "all(True for g", TUI),
    ("a project that cannot be opened again is saved", "storage/projects.py", "        from_json(Project, body)\n", "        pass\n", STORAGE),
    ("a package's project arrives in pieces", "storage/projects.py", '_place(ready / ("project" + SUFFIX), folder / ("project" + SUFFIX))', '(folder / ("project" + SUFFIX)).write_bytes((ready / ("project" + SUFFIX)).read_bytes())', STORAGE),
    ("the last good backup is written over", "storage/projects.py", 'write_atomic(path.with_name(path.name + ".bak"), path.read_bytes())', 'path.with_name(path.name + ".bak").write_bytes(path.read_bytes())', STORAGE),
    ("a failed image sequence loses the old one", "render/pipeline.py", "                move(old, out)\n", "                pass\n", VIDEO),
    ("a busy antivirus throws away a finished video", "storage/files.py", "            if not wait:\n                raise\n", "            raise\n", VIDEO),
    ("an offset may be of any size", "lyrics/lrc.py", "MAX_OFFSET_MS = 600_000", "MAX_OFFSET_MS = 10**15", LRC),
    ("marks have no limit", "domain/editing.py", "    _room(project.markers, MAX_MARKERS)\n", "", EDIT),
    ("reduced motion keeps the moving bars", "domain/theme.py", '        visualizer=replace(theme.visualizer, kind="none"),\n', "", MOTION),
    ("the page's video begins one frame late", "../../web/mp4.js", "x - first - i", "x - i", WEB),
    ("the page puts picture pieces in the wrong place", "../../web/mp4.js", "base + c.start", "base + c.start + 1", WEB),
)  # fmt: skip


#: Nothing broken: these must pass in the copy, or a red result below would prove nothing.
WHOLE = tuple(("the untouched copy", "__init__.py", "", "", tests) for tests in dict.fromkeys(r[4] for r in RULES))


def check(rule: tuple[str, str, str, str, str]) -> tuple[bool, str]:
    name, file, right, wrong, tests = rule
    with tempfile.TemporaryDirectory(prefix="lyritty-control-") as folder:
        copy = Path(folder)
        for part in ("src", "tests", "scripts", "tools", "web", "docs"):
            shutil.copytree(ROOT / part, copy / part, ignore=shutil.ignore_patterns("__pycache__"))
        for part in ("pyproject.toml", "README.md", "README.pt-BR.md"):
            shutil.copy2(ROOT / part, copy / part)
        code = copy / SRC / file
        text = code.read_text("utf-8")
        if right and text.count(right) != 1:
            return False, f"{name}: the line to break was not found once; update this script"
        env = {**os.environ, "PYTHONPATH": str(copy / "src"), "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        command = [sys.executable, "-m", "pytest", tests, "-x", "-q", "-p", "no:cacheprovider", "--tb=line"]
        if right:
            code.write_text(text.replace(right, wrong), "utf-8")
        done = subprocess.run(
            command, cwd=copy, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240
        )
        if not right:
            return done.returncode == 0, f"{name} passes {tests}"
        # 1 means tests failed. Anything else means they did not run, which proves nothing.
        failed = [line for line in done.stdout.splitlines() if line.startswith("FAILED tests/")]
        return done.returncode == 1 and bool(failed), f"{name}: " + (
            failed[0].split(" - ")[0].removeprefix("FAILED ")
            if failed
            else f"NOT NOTICED (pytest exit {done.returncode})"
        )


def main() -> int:
    wanted = " ".join(sys.argv[1:])  # part of a name runs only the matching rules
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as pool:
        rules = [r for r in RULES if wanted in r[0]]
        whole = list(pool.map(check, [r for r in WHOLE if r[4] in {x[4] for x in rules}]))
        results = list(pool.map(check, rules))
    for ok, note in whole:
        if not ok:
            print("FAIL", note)
    for ok, note in results:
        print("ok  " if ok else "FAIL", note)
    print(f"{sum(ok for ok, _ in results)} of {len(results)} broken rules were noticed")
    return 0 if all(ok for ok, _ in whole + results) else 1


if __name__ == "__main__":
    sys.exit(main())
