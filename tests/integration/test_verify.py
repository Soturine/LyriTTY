"""The check that checks: it must never say PASSED about something that did not run."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "verify.py"


@pytest.fixture
def verify(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("verify_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(module, "tree_state", lambda: ("c" * 40, ""))
    return module


def use(module, monkeypatch, *stages):
    """Replace the real parts by functions, keeping the selection, reporting and exit code real."""
    monkeypatch.setattr(module, "plan", lambda mode: [list(stage) for stage in stages])


def summary(module):
    runs = sorted((module.RUNS).glob("*/summary.json"), key=lambda p: p.stat().st_mtime_ns)
    return json.loads(runs[-1].read_text("utf-8"))


def suite_file(folder, code):
    """A test file for a real pytest. Its own pytest.ini makes that pytest start in this folder; otherwise it would
    also read the folders beside it, which belong to other tests and may be deleted at that moment."""
    (folder / "pytest.ini").write_text("[pytest]\n", "utf-8")
    file = folder / "test_sample.py"
    file.write_text(code, "utf-8")
    return file


def fail():
    raise RuntimeError("broken")


# -- what may be asked ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "args",
    [
        ["full", "--only", "typo"],
        ["full", "--only", ""],
        ["full", "--only", "style", "--only", "typo"],
        ["quick", "--only", "portable"],
        ["quick", "--only", "video"],
        ["release", "--only", "checksums"],
        ["everything"],
    ],
)
def test_a_request_that_makes_no_sense_runs_nothing_and_fails(verify, args, capsys):
    with pytest.raises(SystemExit) as err:
        verify.main(args)
    assert err.value.code == 2
    out = capsys.readouterr()
    assert "PASSED" not in out.out + out.err
    assert not verify.RUNS.exists()  # earlier evidence is not touched either


def test_a_typo_fails_in_the_real_program(tmp_path):
    command = [sys.executable, SCRIPT, "full", "--only", "typo", "--reports", tmp_path / "r"]
    done = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert done.returncode == 2
    assert "unknown part 'typo'" in done.stderr
    assert not (tmp_path / "r").exists()


def test_a_real_partial_run_says_it_is_partial(tmp_path):
    command = [sys.executable, SCRIPT, "full", "--only", "style", "--only", "style", "--reports", tmp_path / "r"]
    done = subprocess.run(command, capture_output=True, text=True, timeout=120)
    data = json.loads(next((tmp_path / "r").glob("*/summary.json")).read_text("utf-8"))
    assert (done.returncode, data["ok"]) in ((0, True), (1, False))  # the tree may be edited by someone right now
    assert [p["part"] for p in data["parts"]] == ["style"]  # asked twice, run once
    assert data["complete"] is False
    assert {"unit", "studio", "video"} <= set(data["left_out"])
    assert "not the full check" in done.stdout


# -- what counts as passed -----------------------------------------------------------------------------------


def test_every_part_must_pass_and_later_stages_wait(verify, monkeypatch, capsys):
    ran = []
    use(verify, monkeypatch, [("a", lambda: ran.append("a") or "fine"), ("b", fail)], [("c", lambda: ran.append("c"))])
    assert verify.main(["full"]) == 1
    data = summary(verify)
    assert (ran, data["ok"], data["not_run"]) == (["a"], False, ["c"])
    assert "RuntimeError: broken" in data["parts"][1]["note"]
    assert "FAILED" in capsys.readouterr().out


def test_passing_runs_are_complete_and_never_overwrite_each_other(verify, monkeypatch):
    use(verify, monkeypatch, [("a", lambda: ("3 passed", {"passed": 3}))])
    assert verify.main(["full"]) == 0
    first = summary(verify)
    assert (first["ok"], first["complete"], first["left_out"], first["tests_passed"]) == (True, True, [], 3)
    monkeypatch.setattr(os, "getpid", lambda: 1)
    assert verify.main(["full"]) == 0
    assert len(list(verify.RUNS.glob("*/summary.json"))) == 2


def test_a_project_edited_during_the_run_is_not_a_pass(verify, monkeypatch):
    states = iter([("c" * 40, ""), ("c" * 40, "edited")])
    monkeypatch.setattr(verify, "tree_state", lambda: next(states))
    use(verify, monkeypatch, [("a", lambda: "fine")])
    assert verify.main(["quick"]) == 1
    assert summary(verify)["tree_changed_during_run"] is True


def test_an_interrupted_run_is_left_as_running(verify, monkeypatch):
    def stop():
        raise KeyboardInterrupt

    use(verify, monkeypatch, [("a", stop)])
    with pytest.raises(KeyboardInterrupt):
        verify.main(["quick"])
    assert (summary(verify)["state"], summary(verify)["ok"]) == ("running", False)


def test_two_builds_never_run_at_the_same_time(verify, monkeypatch, capsys):
    use(verify, monkeypatch, [("packages", lambda: "built")])
    with verify.building(True), pytest.raises(SystemExit) as err:
        verify.main(["release"])
    assert err.value.code == 2
    assert "another run is building" in capsys.readouterr().err
    assert verify.main(["release"]) == 0  # free again


# -- real pytest underneath ----------------------------------------------------------------------------------

SUITES = {
    "nothing collected": ("x = 1\n", "exit 5"),
    "cannot be imported": ("import does_not_exist\n", "No module named"),
    "all skipped": ("import pytest\n@pytest.mark.skip(reason='later')\ndef test_a(): pass\n", "no test ran"),
    "one skipped": (
        "import pytest\ndef test_a(): pass\n@pytest.mark.skip(reason='later')\ndef test_b(): pass\n",
        "skipped without permission",
    ),
    "expected failure": (
        "import pytest\ndef test_a(): pass\n@pytest.mark.xfail\ndef test_b(): assert 0\n",
        "skipped without permission",
    ),
    "worker dies": ("import os\ndef test_a(): os._exit(3)\n", "exit 1"),
    "fails": ("def test_a(): assert 0\n", "exit 1"),
}


@pytest.mark.parametrize("suite", SUITES)
def test_test_parts_that_prove_nothing_fail(verify, monkeypatch, tmp_path, suite):
    code, reason = SUITES[suite]
    file = suite_file(tmp_path, code)
    use(verify, monkeypatch, [verify.tests("unit", str(file), jobs=1)])
    assert verify.main(["quick"]) == 1
    assert reason in summary(verify)["parts"][0]["note"]


def test_a_test_part_counts_what_ran_and_accepts_an_explained_skip(verify, monkeypatch, tmp_path):
    reason = verify.ALLOWED_SKIPS[0]
    file = suite_file(tmp_path, f"import pytest\ndef test_a(): pass\ndef test_b(): pytest.skip({reason!r})\n")
    use(verify, monkeypatch, [verify.tests("unit", str(file), jobs=1)])
    assert verify.main(["quick"]) == 0
    part = summary(verify)["parts"][0]
    assert (part["tests"], part["passed"], len(part["skipped"])) == (2, 1, 1)


def test_a_missing_or_broken_report_is_not_a_pass(verify, tmp_path):
    for content in (None, "", "<testsuites>"):
        report = tmp_path / "r.xml"
        if content is not None:
            report.write_text(content, "utf-8")
        with pytest.raises(verify.Failed, match="no readable report"):
            verify.read_tests(report)


def test_a_command_that_hangs_is_stopped_and_what_it_said_is_kept(verify, tmp_path, monkeypatch):
    monkeypatch.setattr(verify, "LOGS", tmp_path)
    code = "import time; print('started', flush=True); time.sleep(60)"
    with pytest.raises(verify.Failed, match="stopped after 2 s"):
        verify.run("slow", sys.executable, "-c", code, timeout=2)
    assert "started" in (tmp_path / "slow.log").read_text("utf-8")


def test_changes_in_any_alphabet_can_be_read(verify, tmp_path, monkeypatch):
    """Git writes UTF-8; Windows' own code page has no letter for some of those bytes."""
    monkeypatch.setattr(verify, "ROOT", tmp_path)
    file = tmp_path / "a.txt"
    file.write_text("x", "utf-8")
    for args in (["init", "-q"], ["add", "a.txt"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    file.write_text("\u0141 \u00c1 \u6c34", "utf-8")
    assert verify.git("diff", "HEAD").endswith("+\u0141 \u00c1 \u6c34\n\\ No newline at end of file")
