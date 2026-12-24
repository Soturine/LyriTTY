"""The one local check. Independent parts run at the same time; nothing is skipped silently.

    python scripts/verify.py quick      style, types and unit tests
    python scripts/verify.py full       plus terminal, command line, Studio and real FFmpeg tests
    python scripts/verify.py release    plus lockfile, packages installed in an empty environment, portable build

Exit code 0 only when every part passed. Logs and a machine-readable summary go to .local/verify/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import venv
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / ".local" / "verify"
DIST = ROOT / "dist"
PY = sys.executable
Part = tuple[str, Callable[[], str]]


class Failed(Exception):
    pass


def run(name: str, *argv: str | Path, timeout: int = 300, env: dict[str, str] | None = None, cwd: Path = ROOT) -> str:
    settings = {**os.environ, "PYTHONUTF8": "1", **(env or {})}
    settings.pop("PIP_NO_BUILD_ISOLATION", None)  # inherited from some shells, breaks isolated builds
    try:
        done = subprocess.run(
            [str(a) for a in argv], cwd=cwd, env=settings, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout
        )  # fmt: skip
    except subprocess.TimeoutExpired as exc:
        raise Failed(f"no answer after {timeout} s") from exc
    text = done.stdout + done.stderr
    with (LOGS / f"{name}.log").open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(str(a) for a in argv)}\n{text}\n[exit {done.returncode}]\n\n")
    if done.returncode:
        tail = "\n".join(text.strip().splitlines()[-15:])
        raise Failed(f"exit {done.returncode}\n{tail}")
    return text


def tests(name: str, *paths: str, jobs: int) -> Part:
    def work() -> str:
        text = run(name, PY, "-m", "pytest", *paths, "-q", "-n", str(jobs), "-p", "no:cacheprovider", timeout=280)
        found = re.findall(r"^\d+ passed.*$", text, re.M)
        return found[-1] if found else "no summary"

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
    home = ROOT / ".local" / "clean-venv"
    venv.EnvBuilder(with_pip=True, clear=True).create(home)
    bin_ = home / ("Scripts" if os.name == "nt" else "bin")
    python = bin_ / ("python.exe" if os.name == "nt" else "python")
    run("packages", python, "-m", "pip", "install", "--no-input", "-q", f"{wheel}[studio]", timeout=280)
    return f"{wheel.name}, {len(names)} files; {smoke('packages', python, '-m', 'lyritty')}"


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
    files = sorted(f for f in DIST.iterdir() if f.name != "SHA256SUMS")
    lines = [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}" for f in files]
    (DIST / "SHA256SUMS").write_text("\n".join(lines) + "\n", "utf-8", newline="\n")
    return f"{len(files)} files in dist/, zip {target.stat().st_size / 1024 / 1024:.0f} MB"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", nargs="?", choices=("quick", "full", "release"), default="quick")
    parser.add_argument("--only", metavar="PART", action="append", default=[], help="run just this part (repeatable)")
    args = parser.parse_args()
    mode = args.mode
    shutil.rmtree(LOGS, ignore_errors=True)
    LOGS.mkdir(parents=True)

    stages: list[list[Part]] = [[("style", style), ("types", types), tests("unit", "tests/unit", jobs=3)]]
    if mode != "quick":
        stages[0].append(
            tests("terminal", "tests/integration/test_tui.py", "tests/integration/test_cli.py",
                  "tests/integration/test_network.py", jobs=3)
        )  # fmt: skip
        stages.append(
            [tests("studio", "tests/integration/test_studio.py", jobs=4), tests("video", "tests/system", jobs=3)]
        )
    if mode == "release":
        stages += [[("lock", lock), ("packages", packages), ("portable", portable)], [("checksums", checksums)]]

    if args.only:
        mode += " (only " + ", ".join(args.only) + ")"
        stages = [[p for p in stage if p[0] in args.only] for stage in stages]
        stages = [stage for stage in stages if stage]
    results, started = [], time.perf_counter()
    before = (git("rev-parse", "HEAD"), git("status", "--porcelain"))
    for stage in stages:
        with ThreadPoolExecutor() as pool:

            def timed(part: Part) -> dict[str, object]:
                begun = time.perf_counter()
                try:
                    ok, note = True, part[1]()
                except (Failed, OSError, StopIteration) as exc:
                    ok, note = False, str(exc) or type(exc).__name__
                took = round(time.perf_counter() - begun, 1)
                print(f"{'ok  ' if ok else 'FAIL'}  {part[0]:<10} {took:6.1f} s  {note}", flush=True)
                return {"part": part[0], "ok": ok, "seconds": took, "note": note}

            results += pool.map(timed, stage)
        if not all(r["ok"] for r in results):
            break  # later stages would test something already known to be broken
    done = {r["part"] for r in results}
    missed = [name for stage in stages for name, _ in stage if name not in done]
    ok = all(r["ok"] for r in results) and not missed
    if missed:
        print("not run:", ", ".join(missed))
    summary = {
        "mode": mode, "ok": ok, "commit": before[0], "uncommitted_changes": bool(before[1]),
        "python": platform.python_version(), "system": platform.platform(),
        "seconds": round(time.perf_counter() - started, 1), "parts": results, "not_run": missed,
    }  # fmt: skip
    (LOGS / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", "utf-8")
    dirty = ", with uncommitted changes" if before[1] else ""
    print(f"{'PASSED' if ok else 'FAILED'} {mode} at {before[0][:9]}{dirty} in {summary['seconds']} s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
