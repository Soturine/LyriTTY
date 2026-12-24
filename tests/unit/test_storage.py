"""FR-015, NFR-004, NFR-005: projects are data, saves are atomic, bundles cannot escape their folder."""

import json
import zipfile
from pathlib import Path

import jsonschema
import pytest

from lyritty.domain.codec import from_json, json_schema, to_json
from lyritty.domain.cues import Cue, Lyrics, Word
from lyritty.domain.project import Clip, Marker, Media, Project
from lyritty.domain.theme import BUILTIN, Palette, Theme
from lyritty.errors import InputError
from lyritty.storage import files, projects, themes
from tests.helpers.errors import refused

FULL = Project(
    title="Canção",
    artist="Eu",
    media=Media("a.wav", "0" * 64, 9000),
    global_offset_ms=-20,
    lyrics=Lyrics(
        (Cue("a", "x y", 10, 900, 0, (Word("x ", 10), Word("y", 400, 900)), "manual", 5, "tr"), Cue("b", "z")),
        (("ar", "Eu"),),
    ),
    themes=(Theme(id="mine", palette=Palette("#000000")),),
    theme_id="mine",
    markers=(Marker("m0001", "Refrão", 5),),
    clips=(Clip("clip-1", "A", 0, 500, "mine"),),
)


def test_save_load_round_trip_and_schema(tmp_path):
    path = tmp_path / "p.lyritty.json"
    projects.save(FULL, path)
    loaded = projects.load(path)
    assert loaded.project == FULL
    assert loaded.migrated_from is None
    schema = json_schema(Project, "t", "https://example.invalid/x")
    body = json.loads(path.read_text("utf-8"))
    body.pop("kind")
    jsonschema.Draft202012Validator(schema).validate(body)


def test_published_schema_is_current():
    root = Path(__file__).resolve().parents[2]
    for name, cls in (("project", Project), ("theme", Theme)):
        stored = json.loads((root / f"docs/schemas/{name}.schema.json").read_text("utf-8"))
        props = json_schema(cls, stored["title"], stored["$id"])
        assert {**stored["properties"], "kind": None} == {**props["properties"], "kind": None}
        assert stored["$defs"] == props["$defs"]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"surprise": 1}, "unknown field"),
        ({"schema_version": 2}, "not supported"),
        ({"schema_version": True}, "must be one of"),
        ({"title": 5}, "title must be text"),
        ({"global_offset_ms": 1.5}, "whole number"),
        ({"global_offset_ms": 10**9}, "between"),
        ({"themes": [{"palette": {"text": "red"}}]}, "invalid format"),
        ({"themes": [{"motion": {"ms_per_char": 0}}]}, "between"),
        ({"theme_id": "../../x"}, "invalid format"),
        ({"lyrics": {"cues": [{"id": "a", "text": "x", "start_ms": 5, "end_ms": 1}]}}, "end must be after"),
        ({"lyrics": {"cues": [{"id": "a", "text": "x"}, {"id": "a", "text": "y"}]}}, "unique"),
        ({"clips": [{"id": "c", "start_ms": 9, "end_ms": 3}]}, "end after"),
        ({"kind": "other"}, "not a LyriTTY"),
    ],
)
def test_bad_projects_fail_clearly(tmp_path, change, message):
    path = tmp_path / "p.lyritty.json"
    path.write_text(json.dumps({"kind": projects.KIND, "schema_version": 1, **change}), "utf-8")
    with pytest.raises(InputError, match=message):
        projects.load(path)


@pytest.mark.parametrize("raw", [b"", b"[]", b"{", b"\xff\xff", b"[" * 100_000])
def test_garbage_is_an_input_error_not_a_crash(tmp_path, raw):
    path = tmp_path / "p.lyritty.json"
    path.write_bytes(raw)
    with refused("project-not-json"):
        projects.load(path)
    path.write_bytes(b'{"schema_version": 1, "title": NaN}')
    with refused("invalid-data"):
        projects.load(path)


def test_infinite_numbers_are_refused():
    with pytest.raises(InputError, match="finite"):
        from_json(Theme, {"type": {"size": float("inf")}})


def test_draft_project_migrates(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/demo.lrc").write_text("[offset:-100]\n[00:01.00]hi", "utf-8")
    draft = {
        "schema_version": "0.1-draft",
        "project_id": "demo",
        "media": {"path": "./assets/demo.wav", "sha256": "?"},
        "lyrics": {"path": "./assets/demo.lrc", "format": "lrc", "global_offset_ms": 40},
        "preset": {"id": "neon-typewriter", "version": "0.1"},
        "render": {"width": 1080},
    }
    path = tmp_path / "d.lyritty.json"
    path.write_text(json.dumps(draft), "utf-8")
    got = projects.load(path)
    assert got.migrated_from == "0.1-draft"
    assert (got.project.title, got.project.theme_id, got.project.global_offset_ms) == ("demo", "neon-typewriter", 140)
    assert got.project.lyrics.cues[0].start_ms == 1000
    draft["lyrics"]["path"] = "../secret.lrc"
    path.write_text(json.dumps(draft), "utf-8")
    with refused("path-outside"):
        projects.load(path)


def test_failed_save_keeps_the_old_file_and_leaves_no_litter(tmp_path, monkeypatch):
    path = tmp_path / "p.lyritty.json"
    projects.save(FULL, path)
    before = path.read_bytes()

    def boom(self, target):
        raise PermissionError(13, "locked")

    monkeypatch.setattr(Path, "replace", boom)
    with refused("write-failed"):
        projects.save(Project(title="new"), path, backup=False)
    assert path.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["p.lyritty.json"]


def test_backup_and_autosave_recovery(tmp_path):
    path = tmp_path / "p.lyritty.json"
    projects.save(Project(title="one"), path)
    projects.save(Project(title="two"), path)
    assert projects.loads((tmp_path / "p.lyritty.json.bak").read_bytes(), tmp_path).project.title == "one"
    assert projects.recoverable(path) is None
    projects.autosave(Project(title="unsaved"), path)
    assert projects.recoverable(path).title == "unsaved"
    projects.autosave_path(path).write_bytes(b"{broken")
    assert projects.recoverable(path) is None
    projects.save(Project(title="three"), path)
    assert not projects.autosave_path(path).exists()


def test_media_paths_are_relative_when_possible_and_relink_checks_content(tmp_path):
    audio = tmp_path / "som ação.wav"
    audio.write_bytes(b"abc")
    file = tmp_path / "p.lyritty.json"
    p = Project(media=projects.make_media(audio, 100, file))
    assert p.media.path == "som ação.wav"
    assert projects.media_path(p, file) == audio
    other = tmp_path / "other.wav"
    other.write_bytes(b"different")
    assert projects.relink(p, other, 100, file)[1] is False
    assert projects.relink(p, audio, 100, file)[1] is True
    with pytest.raises(InputError, match="network"):
        projects.media_path(Project(media=Media("\\\\host\\share\\a.wav")), file)


def test_bundle_round_trip_and_media_only_on_request(tmp_path):
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFFdata")
    file = tmp_path / "p.lyritty.json"
    p = projects.save(Project(title="t", media=projects.make_media(audio, 10, file)), file)
    z = projects.bundle(p, file, tmp_path / "no.zip", include_media=False)
    assert zipfile.ZipFile(z).namelist() == ["project.lyritty.json"]
    z = projects.bundle(p, file, tmp_path / "yes.zip", include_media=True)
    out = projects.unbundle(z, tmp_path / "out")
    back = projects.load(out).project
    assert projects.media_path(back, out).read_bytes() == b"RIFFdata"
    with refused("output-exists"):
        projects.bundle(p, file, z, include_media=False)
    with refused("folder-not-empty"):
        projects.unbundle(z, tmp_path / "out")


@pytest.mark.parametrize(
    "name", ["../evil.txt", "media/../../evil", "/abs", "C:/x", "media\\..\\x", "other/x", "media/a:b"]
)
def test_hostile_bundles_write_nothing(tmp_path, name):
    z = tmp_path / "b.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("project.lyritty.json", projects.dumps(Project()))
        info = zipfile.ZipInfo("placeholder")
        info.filename = name
        f.writestr(info, "x")
    with refused("bundle-unsafe"):
        projects.unbundle(z, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("damage", ["password", "method", "data"])
def test_packages_that_cannot_be_read_give_a_clear_error(tmp_path, damage):
    z = tmp_path / "b.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.writestr("project.lyritty.json", projects.dumps(Project()))
    raw = bytearray(z.read_bytes())
    listing = raw.index(b"PK\x01\x02")
    if damage == "password":
        raw[6] |= 1
        raw[listing + 8] |= 1
    elif damage == "method":
        raw[8] = raw[listing + 10] = 99
    else:
        start = 30 + len("project.lyritty.json")
        raw[start : start + 12] = b"\xff" * 12
    z.write_bytes(raw)
    with refused("bundle-invalid"):
        projects.unbundle(z, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_zip_bomb_and_symlink_are_refused(tmp_path):
    z = tmp_path / "b.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        f.writestr("project.lyritty.json", projects.dumps(Project()))
        f.writestr("media/a.wav", b"\0" * 60_000_000)
    with refused("bundle-unsafe"):
        projects.unbundle(z, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("project.lyritty.json", projects.dumps(Project()))
        info = zipfile.ZipInfo("media/link")
        info.external_attr = 0o120777 << 16
        f.writestr(info, "/etc/passwd")
    with refused("bundle-unsafe"):
        projects.unbundle(z, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_theme_files(tmp_path):
    path = tmp_path / "x.lyritheme.json"
    themes.dump_theme(BUILTIN[1], path)
    assert themes.load_theme(path) == BUILTIN[1]
    data = json.loads(path.read_text("utf-8"))
    data["on_load"] = "import os"
    path.write_text(json.dumps(data), "utf-8")
    with pytest.raises(InputError, match="unknown field"):
        themes.load_theme(path)


def test_every_builtin_theme_passes_its_own_validation():
    for t in BUILTIN:
        assert from_json(Theme, json.loads(json.dumps(to_json(t)))) == t


def test_sha256_known_value(tmp_path):
    p = tmp_path / "x"
    p.write_bytes(b"abc")
    assert files.sha256_file(p) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
