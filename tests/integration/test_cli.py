"""CLI contract: exit codes, JSON shape and messages. Runs main() in process; packaging is checked separately."""

import json
import re
import zipfile
from pathlib import Path

import pytest

from lyritty.cli import DEMO, main, parse_time
from lyritty.providers import lrclib
from lyritty.storage import projects
from tests.helpers.media import tones, write_wav


@pytest.fixture
def song(tmp_path):
    write_wav(tmp_path / "song.wav", tones(4.0, [(1, 0.2, 500)]))
    (tmp_path / "song.lrc").write_text("[00:01.00]Olá mundo\n[00:02.00]Segunda", "utf-8")
    return tmp_path / "song.wav"


def run(capsys, *args):
    code = main([str(a) for a in args])
    out = capsys.readouterr()
    return code, out.out, out.err


def run_json(capsys, *args):
    code, out, _ = run(capsys, *args, "--json")
    return code, json.loads(out)


@pytest.mark.parametrize(("text", "ms"), [("90", 90_000), ("1:30", 90_000), ("0:01.5", 1500), ("1:02,250", 62_250)])
def test_times(text, ms):
    assert parse_time(text) == ms


@pytest.mark.parametrize("text", ["", "1:75", "abc", "-1", "1:2:3"])
def test_bad_times_are_usage_errors(text, capsys, song):
    with pytest.raises(SystemExit) as err:
        main(["render", str(song), f"--start={text}"])
    assert err.value.code == 2


def test_validate_finds_the_sidecar_and_reports_lines(capsys, song):
    code, data = run_json(capsys, "validate", song)
    assert code == 0
    assert (data["lines"], data["timed"], data["has_audio"], data["duration_ms"]) == (2, 2, True, 4000)
    song.with_suffix(".lrc").write_text("[00:01.00]a\n[00:99.00]b", "utf-8")
    code, data = run_json(capsys, "validate", song)
    assert (code, data["ok"]) == (2, False)
    assert ("bad-time", 2) in [(d["code"], d["line"]) for d in data["diagnostics"]]


def test_every_importable_format_is_found_beside_the_audio():
    from lyritty.lyrics.files import IMPORT_SUFFIXES
    from lyritty.workspace import SIDECARS

    assert set(SIDECARS) == set(IMPORT_SUFFIXES)


def test_errors_have_stable_codes_and_exit_codes(capsys, tmp_path, song):
    assert run_json(capsys, "validate", tmp_path / "no.wav")[1]["error"]["code"] == "audio-missing"
    code, data = run_json(capsys, "render", song, "--theme", "nope")
    assert (code, data["error"]["code"]) == (2, "unknown-theme")
    code, _, err = run(capsys, "validate", tmp_path / "x.docx")
    assert code == 2
    assert "Traceback" not in err


def test_convert_lyrics_and_refuse_overwrite(capsys, song):
    out = song.with_name("out.srt")
    assert run(capsys, "lyrics", song, "-o", out, "--offset-ms", 500)[0] == 0
    assert "00:00:01,500 --> 00:00:02,500\nOlá mundo" in out.read_text("utf-8")
    code, data = run_json(capsys, "lyrics", song, "-o", out)
    assert (code, data["error"]["code"]) == (4, "output-exists")


def test_project_life_cycle(capsys, song, tmp_path):
    file = tmp_path / "p.lyritty.json"
    assert run(capsys, "project", "new", song, "-o", file, "--theme", "amber-crt")[0] == 0
    code, out, _ = run(capsys, "project", "clip", file, "--start", "0:01", "--end", "0:03", "--name", "Refrão")
    assert (code, out.strip()) == (0, "clip-0001")
    loaded = projects.load(file).project
    assert (loaded.theme_id, loaded.clips[0].name, loaded.media.path) == ("amber-crt", "Refrão", "song.wav")
    other = write_wav(tmp_path / "other.wav", tones(3.0))
    code, data = run_json(capsys, "project", "relink", file, other)
    assert (code, data["error"]["code"]) == (2, "media-different")
    assert run(capsys, "project", "relink", file, other, "--accept-different")[0] == 0
    assert run(capsys, "project", "bundle", file, tmp_path / "b.zip")[0] == 0
    assert zipfile.ZipFile(tmp_path / "b.zip").namelist() == ["project.lyritty.json"]
    assert run(capsys, "project", "unbundle", tmp_path / "b.zip", tmp_path / "new")[0] == 0
    song.with_name("other.wav").unlink()
    _, data = run_json(capsys, "validate", file)
    assert "media-missing" in [d["code"] for d in data["diagnostics"]]


@pytest.mark.ffmpeg
@pytest.mark.qt
def test_render_batch_and_cover_from_the_command_line(capsys, song, tmp_path):
    out = tmp_path / "v.mp4"
    code, data = run_json(capsys, "render", song, "-o", out, "--profile", "draft", "--start", "1", "--end", "2")
    assert (code, data["frames"], data["sound"]) == (0, 15, True)
    assert out.stat().st_size > 1000
    assert run_json(capsys, "render", song, "-o", out, "--profile", "draft")[1]["error"]["code"] == "output-exists"
    file = tmp_path / "p.lyritty.json"
    run(capsys, "project", "new", song, "-o", file)
    run(capsys, "project", "clip", file, "--start", "1", "--end", "2", "--name", "A")
    code, data = run_json(capsys, "batch", file, "-o", tmp_path / "clips", "--profile", "draft", "--mute")
    assert (code, [i["status"] for i in data["items"]]) == (0, ["done"])
    assert run(capsys, "cover", song, "--at", "1.5", "--profile", "draft", "-o", tmp_path / "c.png")[0] == 0
    assert run(capsys, "cover", song, "--sheet", "--profile", "draft", "-o", tmp_path / "s.jpg")[0] == 0


def test_doctor_notices_a_library_that_is_installed_but_does_not_load(monkeypatch):
    import importlib

    from lyritty import doctor

    real = importlib.import_module

    def broken(name, *args):
        if name == "sounddevice":
            raise OSError("PortAudio library not found")
        return real(name, *args)

    monkeypatch.setattr(importlib, "import_module", broken)
    found = {c["id"]: c for c in doctor.run()["checks"]}
    assert (found["sounddevice"]["status"], found["miniaudio"]["status"]) == ("missing", "ok")
    assert "libportaudio2" in found["sounddevice"]["hint"]
    assert found["miniaudio"]["hint"] == ""


def test_listings_doctor_and_cache(capsys):
    assert len(run_json(capsys, "themes")[1]["themes"]) == 10
    assert run_json(capsys, "profiles")[1]["profiles"][0]["id"] == "vertical-1080"
    code, report = run_json(capsys, "doctor")
    assert code == 0
    assert "Users" not in json.dumps(report)
    assert run_json(capsys, "cache", "clear")[1]["files"] == 0


def test_internal_errors_are_contained(capsys, monkeypatch, song):
    monkeypatch.setattr("lyritty.cli.open_path", lambda *a: 1 / 0)
    code, data = run_json(capsys, "validate", song)
    assert (code, data["error"]) == (5, {"code": "internal", "message": "ZeroDivisionError", "hint": ""})


def test_search_requires_a_choice_before_saving(capsys, monkeypatch, tmp_path):
    match = lrclib.Match("T", "A", "", 1000, True, "[00:01.00]x", 0)
    monkeypatch.setattr(lrclib, "search", lambda q: [match])
    code, out, _ = run(capsys, "search", "--title", "T")
    assert code == 0
    assert "not a licence" in out
    assert run(capsys, "search", "--title", "T", "--pick", 1, "-o", tmp_path / "l.lrc")[0] == 0
    assert (tmp_path / "l.lrc").read_text("utf-8") == "[00:01.00]x"


def test_film_never_waits_for_somebody_who_is_not_there(capsys, monkeypatch):
    monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("asked a question"))
    assert run_json(capsys, "film")[1]["error"]["code"] == "missing-file"
    assert main(["film", "--non-interactive"]) == 2
    for command in ("play", "film", "sync"):  # the tests have no terminal either
        code, data = run_json(capsys, command, str(DEMO))
        assert (code, data["error"]["code"]) == (2, "no-terminal")


def test_a_theme_can_be_named_by_its_beginning(capsys, tmp_path):
    out = tmp_path / "x.lyritty.json"
    assert run(capsys, "project", "new", DEMO, "--theme", "late", "-o", out)[0] == 0
    assert '"late-edition"' in out.read_text("utf-8")
    code, data = run_json(capsys, "project", "new", str(DEMO), "--theme", "c", "-o", str(tmp_path / "y.lyritty.json"))
    assert (code, data["error"]["code"]) == (2, "unknown-theme")  # more than one starts with c


@pytest.mark.parametrize(
    ("pasted", "path"),
    [
        ("song.mp3", "song.mp3"),
        ('"C:\\My Music\\a b.mp3"  ', "C:\\My Music\\a b.mp3"),
        ("& 'C:\\My Music\\a b.mp3'", "C:\\My Music\\a b.mp3"),
        ("'it is.mp3'", "it is.mp3"),
    ],
)
def test_pasted_paths(pasted, path):
    from lyritty.tui.assistant import pasted_path

    assert pasted_path(pasted) == Path(path)


def test_vscode_tasks_are_safe_and_use_real_options():
    """No shell, nothing at folder open, and every command line is one the program accepts."""
    from lyritty.cli import _parser
    from lyritty.domain.theme import BUILTIN

    text = (Path(__file__).parents[2] / "examples/vscode/tasks.json").read_text("utf-8")
    data = json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.M))
    inputs = {i["id"]: i for i in data["inputs"]}
    assert inputs["theme"]["options"] == [t.id for t in BUILTIN]
    for task in data["tasks"]:
        assert (task["type"], task["command"]) == ("process", "lyritty")
        assert "runOptions" not in task
        args = [a.replace("${input:file}", "a & b.mp3").replace("${input:theme}", "code-desk") for a in task["args"]]
        assert _parser().parse_args(args).command == "film"


def test_the_advice_comes_in_the_same_language_as_the_error(capsys):
    code, _, err = run(capsys, "--lang", "pt-BR", "search", "--title", "x")
    assert code != 0
    assert "nenhum foi definido" in err
    assert "Defina nas configurações" in err
