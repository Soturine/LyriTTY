"""The one local check. Independent parts run at the same time; nothing is skipped silently.

    python scripts/verify.py quick      style, types and unit tests
    python scripts/verify.py full       plus terminal, command line, Studio and real FFmpeg tests
    python scripts/verify.py release    plus lockfile, packages installed in an empty environment, portable build

    --only PART                         just that part (repeatable). Never counts as the whole check.

Exit code 0: every part asked for ran and passed. 1: something failed or did not run. 2: the request makes no sense
(for example an unknown part); nothing was run. A test part needs at least one test that really ran, and a skipped
test fails its part unless ALLOWED_SKIPS names the reason.

Every run keeps its own folder in .local/verify/ with the logs and summary.json. A summary whose state is
"running" belongs to a run that was interrupted.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import venv
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / ".local" / "verify"
LOGS = RUNS  # the folder of this run, set by main()
DIST = ROOT / "dist"
PY = sys.executable
Result = str | tuple[str, dict[str, Any]]
Part = tuple[str, Callable[[], Result]]
#: Reasons a test may be skipped without failing its part, because the computer cannot have what it needs.
ALLOWED_SKIPS = ("this machine has no LAN address",)
#: Parts that use what other parts build in the same run.
NEEDS = {"checksums": ("packages", "portable")}


class Failed(Exception):
    pass


def run(name: str, *argv: str | Path, timeout: int = 300, env: dict[str, str] | None = None, cwd: Path = ROOT) -> str:
    settings = {**os.environ, "PYTHONUTF8": "1", **(env or {})}
    settings.pop("PIP_NO_BUILD_ISOLATION", None)  # inherited from some shells, breaks isolated builds
    code: int | str
    try:
        done = subprocess.run(
            [str(a) for a in argv], cwd=cwd, env=settings, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=timeout
        )  # fmt: skip
        raw, code = done.stdout, done.returncode
    except subprocess.TimeoutExpired as exc:
        raw, code = exc.stdout or b"", f"none: stopped after {timeout} s"
    text = raw.decode("utf-8", "replace").replace("\r\n", "\n")
    with (LOGS / f"{name}.log").open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(str(a) for a in argv)}\n{text}\n[exit {code}]\n\n")
    if code:
        tail = "\n".join(text.strip().splitlines()[-15:])
        raise Failed(f"exit {code}\n{tail}")
    return text


def read_tests(report: Path) -> dict[str, Any]:
    """Counts from pytest's own report. No report, no tests or an unexplained skip is a failure, not a pass."""
    try:
        cases = list(ET.parse(report).getroot().iter("testcase"))
    except (OSError, ET.ParseError) as exc:
        raise Failed("pytest left no readable report, so nothing is known about the tests") from exc
    skips: list[str] = []
    bad = 0
    for case in cases:
        if (skip := case.find("skipped")) is not None:
            skips.append(f"{case.get('classname')}::{case.get('name')}: {skip.get('message') or 'no reason'}")
        bad += case.find("failure") is not None or case.find("error") is not None
    counts = {"tests": len(cases), "passed": len(cases) - len(skips) - bad, "failed": bad, "skipped": skips}
    if bad:
        raise Failed(f"{bad} tests failed although pytest ended well")
    if counts["passed"] < 1:
        raise Failed(f"no test ran ({len(skips)} skipped)")
    if unexplained := [s for s in skips if not any(reason in s for reason in ALLOWED_SKIPS)]:
        raise Failed("skipped without permission:\n" + "\n".join(unexplained[:10]))
    return counts


def tests(name: str, *paths: str, jobs: int) -> Part:
    def work() -> Result:
        report = LOGS / f"{name}.xml"
        run(name, PY, "-m", "pytest", *paths, "-q", "-n", str(jobs), "-p", "no:cacheprovider",
            f"--junitxml={report}", timeout=280)  # fmt: skip
        counts = read_tests(report)
        note = f"{counts['passed']} passed" + (f", {len(counts['skipped'])} skipped" if counts["skipped"] else "")
        return note, counts

    return name, work


def style() -> str:
    run("style", PY, "-m", "ruff", "check", ".")
    run("style", PY, "-m", "ruff", "format", "--check", ".")
    return "ruff clean"


def types() -> str:
    return run("types", PY, "-m", "mypy").strip().splitlines()[-1]


def lock() -> str:
    run("lock", PY, "-m", "uv", "lock", "--check")
    return "uv.lock matches pyproject.toml"


def packages() -> str:
    """Build both packages, install the wheel in an empty environment and use it from another folder."""
    shutil.rmtree(DIST, ignore_errors=True)
    run("packages", PY, "-m", "build", "--outdir", DIST, timeout=200)
    wheel = next(DIST.glob("*.whl"))
    names = zipfile.ZipFile(wheel).namelist()
    foreign = [n for n in names if not n.startswith("lyritty")]
    if foreign:
        raise Failed(f"unexpected files in the wheel: {foreign[:5]}")
    check_licence(wheel, next(DIST.glob("*.tar.gz")))
    home = ROOT / ".local" / "clean-venv"
    venv.EnvBuilder(with_pip=True, clear=True).create(home)
    bin_ = home / ("Scripts" if os.name == "nt" else "bin")
    python = bin_ / ("python.exe" if os.name == "nt" else "python")
    run("packages", python, "-m", "pip", "install", "--no-input", "-q", f"{wheel}[studio]", timeout=280)
    return f"{wheel.name}, {len(names)} files; {smoke('packages', python, '-m', 'lyritty')}"


def check_licence(wheel: Path, source: Path) -> None:
    """Both packages carry the exact licence texts, the metadata names it, and the source package is complete."""
    with zipfile.ZipFile(wheel) as z, tarfile.open(source) as t:
        info = next(n for n in z.namelist() if n.endswith(".dist-info/METADATA"))
        if "License-Expression: Apache-2.0" not in z.read(info).decode("utf-8").splitlines():
            raise Failed("the wheel does not say it is Apache-2.0")
        top = source.name.removesuffix(".tar.gz")
        for name in ("LICENSE", "NOTICE"):
            wanted = (ROOT / name).read_bytes()
            member = t.extractfile(f"{top}/{name}")
            packed = z.read(info.replace("METADATA", f"licenses/{name}")), member.read() if member else b""
            if any(p != wanted for p in packed):
                raise Failed(f"{name} is missing or different in a package")
        kept = {n.removeprefix(f"{top}/") for n in t.getnames()}
        lost = [n for n in git("ls-files").splitlines() if not n.startswith(".git") and n not in kept]
        if lost:
            raise Failed(f"missing from the source package: {lost[:5]}")


def smoke(log: str, *program: str | Path) -> str:
    """What a new user does first: check the computer, look at the example, export three seconds of it."""
    work = LOGS / f"smoke-{log}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    env = {"LYRITTY_CONFIG_DIR": str(work / "config"), "LYRITTY_CACHE_DIR": str(work / "cache"), "PYTHONPATH": ""}
    words = work / "words.lrc"
    words.write_text("[00:00.50]First line\n[00:02.00]Segunda linha é esta\n", "utf-8")
    version = run(log, *program, "--version", env=env, cwd=work).strip()
    run(log, *program, "doctor", env=env, cwd=work)
    run(log, *program, "validate", words, env=env, cwd=work)
    out = work / "out.mp4"
    run(
        log, *program, "render", words, "-o", out, "--profile", "draft", "--start", "0", "--end", "3", env=env, cwd=work
    )
    if out.stat().st_size < 1000:
        raise Failed("the exported video is empty")
    shutil.rmtree(work, ignore_errors=True)
    return f"{version}: doctor, validate and a 3 s video work"


def portable() -> str:
    """A folder that runs without Python, zipped with its notices."""
    if os.name != "nt":
        raise Failed("the portable build is only prepared for Windows")
    build = ROOT / "build"
    shutil.rmtree(build / "portable", ignore_errors=True)
    run("portable", PY, "-m", "PyInstaller", "packaging/lyritty.spec", "--noconfirm", "--distpath",
        build / "portable", "--workpath", build / "work", timeout=580)  # fmt: skip
    folder = build / "portable" / "LyriTTY"
    run("portable", PY, "scripts/notices.py", folder)
    shutil.copy2(ROOT / "packaging" / "install.ps1", folder)
    shutil.copy2(ROOT / "packaging" / "READ ME FIRST.txt", folder)
    for name in ("LICENSE", "NOTICE"):
        shutil.copy2(ROOT / name, folder / f"{name}.txt")
    note = smoke("portable", folder / "lyritty.exe")
    studio = subprocess.Popen(
        [str(folder / "LyriTTY Studio.exe")],
        env={
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            "LYRITTY_CONFIG_DIR": str(LOGS / "smoke-portable" / "config"),
        },
    )
    try:
        code = studio.wait(8)
        raise Failed(f"the Studio closed by itself with code {code}")
    except subprocess.TimeoutExpired:
        note += "; the Studio starts"
    finally:
        studio.kill()
        studio.wait()
    size = sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) / 1024 / 1024
    return f"{note}; {size:.0f} MB unpacked"


def checksums() -> str:
    folder = ROOT / "build" / "portable" / "LyriTTY"
    version = next(DIST.glob("*.whl")).name.split("-")[1]
    target = DIST / f"LyriTTY-{version}-windows-x64-portable.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, Path("LyriTTY") / f.relative_to(folder))
    for name in ("THIRD_PARTY_NOTICES.txt", "sbom.cdx.json"):
        shutil.copy2(folder / name, DIST / name)
    commit, changes = tree_state()
    built = {"version": version, "commit": commit, "uncommitted_changes": bool(changes), "signed": False}
    (DIST / "BUILD.json").write_text(json.dumps(built, indent=1) + "\n", "utf-8", newline="\n")
    files = sorted(f for f in DIST.iterdir() if f.name != "SHA256SUMS")
    lines = [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}" for f in files]
    (DIST / "SHA256SUMS").write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    return f"{len(files)} files in dist/, zip {target.stat().st_size / 1024 / 1024:.0f} MB"


def git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True)
    return done.stdout.decode("utf-8", "replace").strip()


def tree_state() -> tuple[str, str]:
    """The commit, and a fingerprint of everything that differs from it."""
    changed = git("status", "--porcelain")
    if not changed:
        return git("rev-parse", "HEAD") or "unknown", ""
    return git("rev-parse", "HEAD") or "unknown", hashlib.sha256((changed + git("diff", "HEAD")).encode()).hexdigest()


def plan(mode: str) -> list[list[Part]]:
    stages: list[list[Part]] = [[("style", style), ("types", types), tests("unit", "tests/unit", jobs=3)]]
    if mode != "quick":
        stages[0].append(
            tests("terminal", "tests/integration/test_tui.py", "tests/integration/test_cli.py",
                  "tests/integration/test_network.py", "tests/integration/test_verify.py",
                  "tests/integration/test_terminal.py", jobs=4)
        )  # fmt: skip
        stages.append(
            [tests("studio", "tests/integration/test_studio.py", jobs=4), tests("video", "tests/system", jobs=3)]
        )
    if mode == "release":
        stages += [[("lock", lock), ("packages", packages), ("portable", portable)], [("checksums", checksums)]]
    return stages


def choose(stages: list[list[Part]], only: Sequence[str], mode: str) -> list[list[Part]]:
    """The parts asked for. Raises ValueError when the request cannot mean what it says."""
    if not only:
        return stages
    names = [name for stage in stages for name, _ in stage]
    everything = [name for stage in plan("release") for name, _ in stage]
    for wanted in only:
        if wanted not in everything:
            raise ValueError(f"unknown part '{wanted}'. Parts of {mode}: {', '.join(names)}")
        if wanted not in names:
            raise ValueError(f"'{wanted}' does not belong to {mode}. Parts of {mode}: {', '.join(names)}")
        if missing := [n for n in NEEDS.get(wanted, ()) if n not in only]:
            raise ValueError(f"'{wanted}' describes files this run must build; add --only " + " --only ".join(missing))
    return [chosen for stage in stages if (chosen := [p for p in stage if p[0] in only])]


@contextlib.contextmanager
def building(needed: bool) -> Iterator[None]:
    """One build at a time: two runs would mix their files in dist/ and build/. The system frees a dead run's lock."""
    if not needed:
        yield
        return
    RUNS.mkdir(parents=True, exist_ok=True)
    with (RUNS / "build.lock").open("a+") as f:
        try:
            if os.name == "nt":
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("another run is building packages right now") from exc
        yield


def work_on(part: Part) -> dict[str, Any]:
    begun = time.perf_counter()
    details: dict[str, Any] = {}
    try:
        result = part[1]()
        note, details = (result, {}) if isinstance(result, str) else result
        ok = True
    except Exception as exc:  # whatever went wrong, this part did not pass
        ok, note = False, str(exc) if isinstance(exc, Failed) else f"{type(exc).__name__}: {exc}"
    took = round(time.perf_counter() - begun, 1)
    print(f"{'ok  ' if ok else 'FAIL'}  {part[0]:<10} {took:6.1f} s  {note}", flush=True)
    return {"part": part[0], "ok": ok, "seconds": took, "note": note, **details}


def verify(mode: str, stages: list[list[Part]]) -> bool:
    asked = [name for stage in stages for name, _ in stage]
    whole = [name for stage in plan(mode) for name, _ in stage]
    before, started = tree_state(), time.perf_counter()
    summary: dict[str, Any] = {
        "state": "running", "ok": False, "mode": mode, "complete": asked == whole, "asked": asked,
        "left_out": [n for n in whole if n not in asked], "commit": before[0], "uncommitted_changes": bool(before[1]),
        "started": datetime.now().astimezone().isoformat(timespec="seconds"),
        "python": platform.python_version(), "system": platform.platform(), "parts": [], "not_run": asked,
    }  # fmt: skip

    def write() -> None:
        (LOGS / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", "utf-8")

    write()
    results: list[dict[str, Any]] = []
    for stage in stages:
        with ThreadPoolExecutor() as pool:
            results += pool.map(work_on, stage)
        if not all(r["ok"] for r in results):
            break  # later stages would test something already known to be broken
    done = {r["part"] for r in results}
    missed = [name for name in asked if name not in done]
    after = tree_state()
    changed = after != before
    ok = bool(results) and all(r["ok"] for r in results) and not missed and not changed
    summary |= {
        "state": "finished", "ok": ok, "parts": results, "not_run": missed, "tree_changed_during_run": changed,
        "tests_passed": sum(r.get("passed", 0) for r in results),
        "seconds": round(time.perf_counter() - started, 1),
    }  # fmt: skip
    write()
    if missed:
        print("not run:", ", ".join(missed))
    if changed:
        print("FAIL  the project changed while it was being checked; the result describes no single version")
    what = mode if summary["complete"] else f"only {', '.join(asked)} (not the {mode} check)"
    dirty = ", with uncommitted changes" if before[1] else ""
    print(f"{'PASSED' if ok else 'FAILED'} {what} at {before[0][:9]}{dirty} in {summary['seconds']} s")
    print(f"details: {LOGS}")
    return ok


def main(argv: Sequence[str] | None = None) -> int:
    global LOGS, RUNS
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", nargs="?", choices=("quick", "full", "release"), default="quick")
    parser.add_argument("--only", metavar="PART", action="append", default=[], help="run just this part (repeatable)")
    parser.add_argument("--reports", metavar="FOLDER", type=Path, default=RUNS, help="where to keep the reports")
    args = parser.parse_args(argv)
    try:
        stages = choose(plan(args.mode), args.only, args.mode)
    except ValueError as exc:
        parser.error(str(exc))  # exit 2 before anything is run or written
    RUNS = args.reports.resolve()
    try:
        with building(any(name in ("packages", "portable", "checksums") for stage in stages for name, _ in stage)):
            stamp = time.strftime("%Y%m%d-%H%M%S")
            LOGS = RUNS / f"{stamp}-{args.mode}-{os.getpid()}"
            LOGS.mkdir(parents=True)
            return 0 if verify(args.mode, stages) else 1
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
