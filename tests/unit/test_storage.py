"""FR-015, NFR-004, NFR-005: projects are data, saves are atomic, bundles cannot escape their folder."""

import errno
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import unicodedata
import warnings
import zipfile
from dataclasses import replace
from pathlib import Path

import jsonschema
import pytest

from lyritty.domain.codec import from_json, json_schema, to_json
from lyritty.domain.cues import Cue, Lyrics, Word
from lyritty.domain.project import Clip, Marker, Media, Project, RenderPrefs
from lyritty.domain.theme import BUILTIN, Palette, Theme
from lyritty.errors import InputError, LyrittyError
from lyritty.storage import files, projects, themes
from lyritty.workspace import Workspace, background_path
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
    assert projects.media_path(got.project, path) == tmp_path / "assets" / "demo.wav"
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
        f.writestr("project.lyritty.json", projects.dumps(Project(media=Media("media/a.wav"))))
        f.writestr("media/a.wav", b"\0" * 60_000_000)
    with refused("bundle-unsafe"):
        projects.unbundle(z, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("project.lyritty.json", projects.dumps(Project(media=Media("media/link"))))
        info = zipfile.ZipInfo("media/link")
        info.external_attr = 0o120777 << 16
        f.writestr(info, "/etc/passwd")
    with refused("bundle-unsafe"):
        projects.unbundle(z, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.fixture
def packed(tmp_path):
    """A real bundle: audio with its hash, a picture with an accent in its name."""
    home = tmp_path / "from"
    home.mkdir()
    (home / "a.wav").write_bytes(b"RIFF" + bytes(range(256)) * 40)
    (home / "capa ação.png").write_bytes(b"picture")
    file = home / "p.lyritty.json"
    render = RenderPrefs(background=str(home / "capa ação.png"))
    p = projects.save(Project(media=projects.make_media(home / "a.wav", 10, file), render=render), file)
    return projects.bundle(p, file, tmp_path / "b.lyritty.zip", include_media=True)


def rezip(source, target, change):
    """Copy a bundle member by member, letting `change` alter the list of (name, data)."""
    with zipfile.ZipFile(source) as z:
        items = change([(i.filename, z.read(i)) for i in z.infolist()])
    with warnings.catch_warnings(), zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        warnings.simplefilter("ignore")  # zipfile warns about the duplicates this makes on purpose
        for name, data in items:
            info = zipfile.ZipInfo("x")
            info.filename = name
            z.writestr(info, data)
    return target


def test_bundle_carries_the_picture_too(packed, tmp_path):
    out = projects.unbundle(packed, tmp_path / "deep" / "er" / "out")
    back = projects.load(out).project
    assert (out.parent / back.render.background).read_bytes() == b"picture"
    assert projects.media_path(back, out).stat().st_size == 4 + 256 * 40
    assert not list(tmp_path.rglob(".lyritty-unpack-*"))


def test_the_size_of_a_package_is_the_sum_of_its_files(packed, tmp_path, monkeypatch):
    with zipfile.ZipFile(packed) as z:
        sizes = [i.file_size for i in z.infolist()]
    assert max(sizes) < sum(sizes) - 1
    monkeypatch.setattr(projects, "MAX_BUNDLE_BYTES", sum(sizes) - 1)
    with refused("bundle-unsafe"):
        projects.unbundle(packed, tmp_path / "out")
    monkeypatch.setattr(projects, "MAX_BUNDLE_BYTES", sum(sizes))
    monkeypatch.setattr(projects, "MAX_BUNDLE_FILES", len(sizes) - 1)
    with refused("bundle-unsafe"):
        projects.unbundle(packed, tmp_path / "out")
    monkeypatch.setattr(projects, "MAX_BUNDLE_FILES", len(sizes))
    assert projects.unbundle(packed, tmp_path / "out").is_file()


def test_a_song_and_a_picture_with_one_name_both_arrive(tmp_path):
    (tmp_path / "x").mkdir()
    song, picture, file = tmp_path / "same.bin", tmp_path / "x" / "SAME.bin", tmp_path / "p.lyritty.json"
    song.write_bytes(b"song")
    picture.write_bytes(b"picture")
    render = RenderPrefs(background=str(picture))
    p = projects.save(Project(media=projects.make_media(song, 10, file), render=render), file)
    out = projects.unbundle(projects.bundle(p, file, tmp_path / "all.zip", include_media=True), tmp_path / "out")
    back = projects.load(out).project
    assert projects.media_path(back, out).read_bytes() == b"song"
    assert (out.parent / back.render.background).read_bytes() == b"picture"
    # without the files, only their names travel: no folder of this computer
    bare = projects.unbundle(projects.bundle(p, file, tmp_path / "no.zip", include_media=False), tmp_path / "bare")
    back = projects.load(bare).project
    assert (back.media.path, back.render.background) == ("same.bin", "background-SAME.bin")


def test_a_package_is_written_beside_its_final_place(packed, tmp_path, monkeypatch):
    """Only then is taking the final name one step."""
    file = projects.unbundle(packed, tmp_path / "work")
    target, real, seen = tmp_path / "a" / "b" / "new.zip", os.fsync, []
    monkeypatch.setattr(os, "fsync", lambda fd: (seen.append([x.name for x in target.parent.iterdir()]), real(fd)))
    projects.bundle(projects.load(file).project, file, target, include_media=True)
    assert [len(names) for names in seen] == [1]
    assert seen[0] != ["new.zip"]
    assert [x.name for x in target.parent.iterdir()] == ["new.zip"]


def test_a_package_is_unpacked_beside_its_folder_and_leaves_only_that(packed, tmp_path, monkeypatch):
    real, seen = projects._publish, []
    monkeypatch.setattr(projects, "_publish", lambda *a: (seen.append(a[2]), real(*a)))
    out = projects.unbundle(packed, tmp_path / "new" / "place")
    assert seen[0].parent == tmp_path / "new"  # not the system folder for temporary files: that may be another disk
    assert out == tmp_path / "new" / "place" / "project.lyritty.json"
    assert sorted(x.name for x in out.parent.iterdir()) == ["media", "project.lyritty.json"]
    assert [x.name for x in (tmp_path / "new").iterdir()] == ["place"]
    assert not seen[0].exists()


@pytest.mark.parametrize(("version", "advice"), [(2, "Update"), (0, "damaged"), ("x", "damaged"), (None, "damaged")])
def test_an_unknown_version_says_what_to_do(tmp_path, version, advice):
    with pytest.raises(InputError) as err:
        projects.loads(json.dumps({"kind": projects.KIND, "schema_version": version}).encode(), tmp_path)
    assert err.value.code == "project-version"
    assert advice in err.value.hint


def test_the_barest_draft_still_opens(tmp_path):
    got = projects.loads(b'{"schema_version": "0.1-draft", "media": "x", "preset": "y", "lyrics": "z"}', tmp_path)
    assert got.project == Project()


@pytest.mark.parametrize(
    ("title", "name"),
    [("Olá: mundo/1", "Olá- mundo-1"), ("...", "project"), ("", "project"), (" -x- ", "x"), ("y" * 90, "y" * 60)],
)
def test_the_suggested_file_name_is_only_a_name(title, name):
    assert projects.default_name(title) == name + ".lyritty.json"


BAD = {
    "duplicate": (lambda m: [*m, ("media/a.wav", b"again")], "bundle-unsafe"),
    "same name in other case": (lambda m: [*m, ("media/A.WAV", b"x")], "bundle-unsafe"),
    "same name, other accents": (
        lambda m: [*m, (unicodedata.normalize("NFD", "media/capa ação.png"), b"x")],
        "bundle-unsafe",
    ),
    "windows device": (lambda m: [*m, ("media/NUL.wav", b"x")], "bundle-unsafe"),
    "trailing dot": (lambda m: [*m, ("media/a.wav.", b"x")], "bundle-unsafe"),
    "folder": (lambda m: [*m, ("media/sub/", b"")], "bundle-unsafe"),
    "unmentioned file": (lambda m: [*m, ("media/setup.exe", b"x")], "bundle-unsafe"),
    "missing file": (lambda m: [x for x in m if x[0] != "media/a.wav"], "bundle-invalid"),
    "changed recording": (lambda m: [(n, d + b"!" if n == "media/a.wav" else d) for n, d in m], "bundle-invalid"),
    "outside reference": (
        lambda m: [(n, d.replace(b"media/a.wav", b"../../a.wav")) for n, d in m if n != "media/a.wav"],
        "bundle-unsafe",
    ),
    "no project": (lambda m: m[1:], "bundle-invalid"),
}


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("what", BAD)
def test_a_refused_bundle_leaves_nothing_and_the_good_one_then_works(packed, tmp_path, what, existing):
    change, code = BAD[what]
    bad = rezip(packed, tmp_path / "bad.zip", change)
    out = tmp_path / "new" / "out"
    if existing:
        out.mkdir(parents=True)
    before = sorted(tmp_path.rglob("*"))
    with refused(code):
        projects.unbundle(bad, out)
    assert sorted(tmp_path.rglob("*")) == before
    assert projects.load(projects.unbundle(packed, out)).project.media.path == "media/a.wav"


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("when", ["bad crc", "disk full", "ctrl+c", "publishing"])
def test_unpacking_that_fails_halfway_cleans_up_after_itself(packed, tmp_path, monkeypatch, when, existing):
    source, out = packed, tmp_path / "out"
    if existing:
        out.mkdir()
    expected = refused("write-failed")
    if when == "bad crc":
        raw = bytearray(packed.read_bytes())
        raw[raw.index(b"RIFF") + 9] ^= 1
        source = tmp_path / "crc.zip"
        source.write_bytes(raw)
        expected = refused("bundle-invalid")
    elif when == "publishing":
        monkeypatch.setattr(projects, "_rename", lambda a, b: (_ for _ in ()).throw(PermissionError(13, "busy")))
    else:
        real, error = shutil.copyfileobj, OSError(28, "No space left") if when == "disk full" else KeyboardInterrupt()

        def fail_on_media(src, dst, size):
            real(src, dst, size)
            if "media" in str(dst.name):
                raise error

        monkeypatch.setattr(projects.shutil, "copyfileobj", fail_on_media)
        if when == "ctrl+c":
            expected = pytest.raises(KeyboardInterrupt)
    before = sorted(tmp_path.rglob("*"))
    with expected:
        projects.unbundle(source, out)
    assert sorted(tmp_path.rglob("*")) == before
    monkeypatch.undo()
    assert projects.unbundle(packed, out).is_file()


class Disk:
    """Counts what is asked of the disk (folders, writes, flushes, renames) and makes the n-th request fail."""

    def __init__(self, monkeypatch, fail_at=0, act=None):
        self.n, self.fail_at, self.done = 0, fail_at, []
        self.act = act or self.full
        for name in ("mkdir", "rename", "link", "fsync"):
            monkeypatch.setattr(os, name, self.watched(name, getattr(os, name)))
        real = io.open
        monkeypatch.setattr(io, "open", lambda f, mode="r", *a, **k: self.opened(real(f, mode, *a, **k), mode))

    def full(self):
        raise OSError(errno.ENOSPC, "No space left on device")

    def step(self, name):
        self.n += 1
        self.done.append(name)
        return self.n == self.fail_at

    def watched(self, name, real):
        def call(*a, **k):
            if self.step(name):
                self.act()
            return real(*a, **k)

        return call

    def opened(self, file, mode):
        if "r" in mode:
            return file
        real = file.write

        def write(data):
            if self.step("write"):
                real(data[: len(data) // 2])
                file.flush()
                self.act()
            return real(data)

        class Watched:
            def __getattr__(self, name):
                return write if name == "write" else getattr(file, name)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                file.close()

        return Watched()


@pytest.mark.parametrize("existing", [False, True])
def test_whatever_the_disk_refuses_nothing_is_left_and_trying_again_works(packed, tmp_path, monkeypatch, existing):
    """One failure at a time, at every single request the extraction makes of the disk."""

    def attempt(n):
        out = tmp_path / f"try{n}" / "out"
        if existing:
            out.mkdir(parents=True)
        before = sorted(tmp_path.rglob("*"))
        with monkeypatch.context() as m:
            disk = Disk(m, n)
            try:
                file = projects.unbundle(packed, out)
            except LyrittyError as exc:
                file, code = None, exc.code
        if file is None:
            assert code == "write-failed"
            assert sorted(tmp_path.rglob("*")) == before, disk.done
            file = projects.unbundle(packed, out)
        elif n:  # a folder that was already there, or a disk without links, for which there is another way
            assert disk.done[n - 1] in ("mkdir", "link")
        back = projects.load(file).project
        assert files.sha256_file(projects.media_path(back, file)) == back.media.sha256
        return disk.done

    steps = attempt(0)
    assert {"mkdir", "write", "fsync", "rename"} <= set(steps)
    assert steps.count("write") >= 3
    for n in range(1, len(steps) + 1):
        attempt(n)


KILLED = """
import os, sys
from pathlib import Path
import pytest
from lyritty.storage import projects
from tests.unit.test_storage import Disk
with pytest.MonkeyPatch.context() as m:
    Disk(m, int(sys.argv[3]), lambda: os._exit(7))
    projects.unbundle(Path(sys.argv[1]), Path(sys.argv[2]))
"""


def test_being_killed_halfway_never_leaves_half_a_project(packed, tmp_path):
    root = Path(__file__).resolve().parents[2]
    codes = []
    runs = []
    for n in range(1, 16):
        out = tmp_path / f"kill{n}"
        out.mkdir()
        argv = [sys.executable, "-c", KILLED, str(packed), str(out), str(n)]
        runs.append((out, subprocess.Popen(argv, cwd=root)))
        if len(runs) % 5 == 0:
            codes += [p.wait(60) for _, p in runs[-5:]]
    assert codes.count(7) >= 8
    assert set(codes) <= {0, 7}
    for (out, _), code in zip(runs, codes, strict=True):
        file = out / "project.lyritty.json"
        assert file.exists() or code == 7
        if file.exists():  # then all of it is there
            back = projects.load(file).project
            assert files.sha256_file(projects.media_path(back, file)) == back.media.sha256


def test_what_cannot_be_undone_is_said(packed, tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    real, calls = os.rename, []

    def rename(a, b, **k):
        calls.append(a)
        if len(calls) > 1:
            raise OSError(errno.EIO, "gone")
        real(a, b, **k)

    monkeypatch.setattr(os, "rename", rename)
    monkeypatch.setattr(os, "link", rename)
    with refused("unpack-leftovers"):
        projects.unbundle(packed, out)
    assert not (out / "project.lyritty.json").exists()


def test_a_file_held_for_a_moment_is_waited_for(packed, tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    real, held = os.rename, [2]

    def rename(a, b, **k):
        if held[0]:
            held[0] -= 1
            raise PermissionError(errno.EACCES, "used by another program")
        real(a, b, **k)

    monkeypatch.setattr(os, "rename", rename)
    assert projects.unbundle(packed, out).is_file()


@pytest.mark.parametrize("existing", [False, True])
def test_of_two_extractions_into_one_folder_one_wins_whole(packed, tmp_path, existing):
    for n in range(8):
        out, results, start = tmp_path / f"race{n}", [], threading.Barrier(2)
        if existing:
            out.mkdir()

        def work(out=out, results=results, start=start):
            start.wait()
            try:
                results.append(projects.unbundle(packed, out))
            except LyrittyError as exc:
                results.append(exc.code)

        both = [threading.Thread(target=work) for _ in range(2)]
        for thread in both:
            thread.start()
        for thread in both:
            thread.join(30)
        file = out / "project.lyritty.json"
        assert results.count(file) == 1, results
        assert {r for r in results if r != file} <= {"write-failed", "folder-not-empty"}
        assert sorted(p.name for p in out.rglob("*")) == ["a.wav", "capa ação.png", "media", "project.lyritty.json"]
        assert not list(tmp_path.glob(".lyritty-unpack-*"))


@pytest.mark.parametrize("cut", [0.2, 0.6, 0.95])
def test_a_package_cut_short_is_refused_and_leaves_nothing(packed, tmp_path, cut):
    data = packed.read_bytes()
    short = tmp_path / "short.zip"
    short.write_bytes(data[: int(len(data) * cut)])
    with refused("bundle-invalid"):
        projects.unbundle(short, tmp_path / "out")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("fail", ["folder", "temporary file", "disk full"])
def test_a_package_that_cannot_be_written_says_so_and_keeps_the_old_one(packed, tmp_path, monkeypatch, fail):
    file = projects.unbundle(packed, tmp_path / "work")
    project, target = projects.load(file).project, tmp_path / "x" / "new.lyritty.zip"
    before = []
    if fail == "disk full":
        target.parent.mkdir()
        target.write_bytes(b"the old package")
        before = [(target, b"the old package")]
        monkeypatch.setattr(os, "fsync", lambda fd: Disk.full(None))
    elif fail == "folder":
        monkeypatch.setattr(os, "mkdir", lambda *a, **k: (_ for _ in ()).throw(PermissionError(13, "denied")))
    else:
        monkeypatch.setattr(projects.tempfile, "NamedTemporaryFile", lambda **k: Disk.full(None))
    with refused("write-failed"):
        projects.bundle(project, file, target, include_media=True, overwrite=True)
    assert [(x, x.read_bytes()) for x in target.parent.glob("*")] == before


def test_a_backup_that_fails_halfway_does_not_destroy_the_last_one(tmp_path, monkeypatch):
    path = tmp_path / "p.lyritty.json"
    for title in ("one", "two"):
        projects.save(Project(title=title), path)
    real, calls = projects.write_atomic, []

    def first_fails(target, data):
        calls.append(target.name)
        if len(calls) == 1:
            monkeypatch.setattr(os, "fsync", lambda fd: Disk.full(None))
        try:
            real(target, data)
        finally:
            monkeypatch.setattr(os, "fsync", lambda fd: None)

    monkeypatch.setattr(projects, "write_atomic", first_fails)
    projects.save(Project(title="three"), path)
    assert calls == ["p.lyritty.json.bak", "p.lyritty.json"]
    assert projects.loads(path.with_name(path.name + ".bak").read_bytes(), tmp_path).project.title == "one"
    assert projects.load(path).project.title == "three"


@pytest.mark.parametrize(
    "change",
    [
        {"title": "x" * 201},
        {"global_offset_ms": 600_001},
        {"lyrics": Lyrics((Cue("a", "x" * 2001),))},
        {"markers": tuple(Marker(f"m{i}") for i in range(501))},
        {"lyrics": Lyrics((Cue("a", "x", 1, None, 0, (Word("x", 1, 90_000_000),), "manual"),))},
    ],
)
def test_what_could_not_be_opened_again_is_never_saved_over_good_work(tmp_path, change):
    path = tmp_path / "p.lyritty.json"
    projects.save(Project(title="good"), path)
    before = path.read_bytes()
    with refused("project-limits"):
        projects.save(Project(**change), path)
    assert path.read_bytes() == before
    assert not path.with_name(path.name + ".bak").exists()


def test_a_huge_manifest_is_refused_before_it_is_read(tmp_path, monkeypatch):
    z = tmp_path / "b.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("project.lyritty.json", b" " * 5000)
    monkeypatch.setattr(projects, "MAX_PROJECT_BYTES", 4999)
    monkeypatch.setattr(zipfile.ZipFile, "read", lambda *a: pytest.fail("read"))
    with refused("bundle-unsafe"):
        projects.unbundle(z, tmp_path / "out")


def test_a_project_cannot_have_a_private_file_packed_by_naming_it(tmp_path):
    secret = tmp_path / "private.key"
    secret.write_bytes(b"secret")
    (tmp_path / "p").mkdir()
    file = tmp_path / "p" / "p.lyritty.json"
    p = Project(media=Media("../private.key", sha256="0" * 64))
    file.write_bytes(projects.dumps(p))
    with refused("media-different"):
        projects.bundle(p, file, tmp_path / "x.zip", include_media=True)
    assert not (tmp_path / "x.zip").exists()


PLACES = {
    "beside the song": ("music", "music"),
    "to another folder": ("music", "projects/sub"),
    "back beside the song": ("projects", "music"),
    "from below the song": ("music/projects", "other place ção"),
}


@pytest.mark.parametrize("place", PLACES)
def test_saving_elsewhere_keeps_pointing_at_the_same_files(tmp_path, place):
    first, second = (tmp_path / p for p in PLACES[place])
    music = tmp_path / "music"
    for folder in (first, second, music):
        folder.mkdir(parents=True, exist_ok=True)
    song, picture = music / "canção 1.wav", music / "capa.png"
    song.write_bytes(b"sound")
    picture.write_bytes(b"picture")
    one, two = first / "one.lyritty.json", second / "two.lyritty.json"
    p = projects.save(
        Project(media=projects.make_media(song, 7, one), render=RenderPrefs(background=str(picture))), one
    )
    q = projects.save(p, two, base=one)
    for file, project in ((one, projects.load(one).project), (two, projects.load(two).project), (two, q)):
        assert projects.media_path(project, file).resolve() == song.resolve()
        assert projects.media_path(project, file).read_bytes() == b"sound"
        assert (file.parent / project.render.background).read_bytes() == b"picture"
        assert (project.media.sha256, project.media.duration_ms) == (p.media.sha256, 7)
    beside = second == music  # then the folder can move as a whole
    assert (q.media.path == song.name, q.render.background == picture.name) == (beside, beside)


def test_rebasing_leaves_missing_empty_and_network_references_meaningful(tmp_path):
    one, two = tmp_path / "a" / "1.lyritty.json", tmp_path / "b" / "2.lyritty.json"
    assert projects.rebase(Project(), one, two) == Project()
    gone = projects.rebase(Project(media=Media("gone.wav")), one, two)
    assert Path(gone.media.path) == (tmp_path / "a" / "gone.wav").resolve()
    share = Project(media=Media("\\\\host\\share\\a.wav"))
    assert projects.rebase(share, one, two) == share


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


@pytest.mark.parametrize(
    "raw", [r"\\host\share\a.wav", "//host/share/a.wav", r"\/host/share/a.wav", r"/\host\share\a.wav"]
)
def test_a_project_never_makes_the_computer_contact_another(raw, tmp_path):
    """However the slashes are written, Windows would offer that computer the user's sign-in."""
    file = tmp_path / "p.lyritty.json"
    with refused("media-network-path"):
        projects.media_path(replace(Project(), media=Media(raw, "", 1)), file)
    project = Project()
    with refused("media-network-path"):
        background_path(Workspace(replace(project, render=replace(project.render, background=raw)), file))


def test_a_folder_of_one_letter_is_not_another_computer(tmp_path):
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "d.png").write_bytes(b"x")
    project = Project(media=Media("a/b.wav", "", 1), render=RenderPrefs(background="c/d.png"))
    assert projects.media_path(project, tmp_path / "p.lyritty.json") == tmp_path / "a" / "b.wav"
    assert background_path(Workspace(project, tmp_path / "p.lyritty.json")) == tmp_path / "c" / "d.png"


def test_text_from_others_cannot_drive_the_terminal(tmp_path):
    evil = "A\x1b]0;title\x07B\x1b[2J\x9b2JC\tD"
    file = tmp_path / "p.lyritty.json"
    projects.save(FULL, file)
    data = json.loads(file.read_text("utf-8"))
    data["title"] = data["artist"] = data["lyrics"]["cues"][1]["text"] = evil
    file.write_text(json.dumps(data), "utf-8")
    project = projects.load(file).project
    assert project.title == project.artist == project.lyrics.cues[1].text == "A]0;titleB[2J2JC\tD"
