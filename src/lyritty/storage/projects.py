"""Project files: load, migrate, save with backup, autosave/recovery, relink and portable bundles."""

from __future__ import annotations

import contextlib
import errno
import json
import os
import shutil
import tempfile
import time
import unicodedata
import zipfile
import zlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path, PureWindowsPath
from typing import IO, Any

from lyritty.domain.codec import from_json, to_json
from lyritty.domain.project import SCHEMA_VERSION, Media, Project
from lyritty.errors import InputError, OutputError
from lyritty.lyrics.files import decode_text, parse_text
from lyritty.storage.files import sha256_file, write_atomic

SUFFIX = ".lyritty.json"
BUNDLE_SUFFIX = ".lyritty.zip"
MAX_PROJECT_BYTES = 32 * 1024 * 1024
MAX_BUNDLE_BYTES = 2 * 1024**3
MAX_BUNDLE_RATIO = 200
MAX_BUNDLE_FILES = 16
KIND = "lyritty/project"


@dataclass(frozen=True, slots=True)
class Loaded:
    project: Project
    migrated_from: str | None = None


def dumps(project: Project) -> bytes:
    """The file's content. Refuses what `loads` would refuse, so no project is saved that cannot be opened again."""
    body = to_json(project)
    try:
        from_json(Project, body)
    except InputError as exc:
        raise InputError("project-limits", "This project goes over a limit, so it was not written.", str(exc)) from exc
    body = {"kind": KIND, **body}
    return (json.dumps(body, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def loads(data: bytes, base: Path) -> Loaded:
    if len(data) > MAX_PROJECT_BYTES:
        raise InputError("project-too-large", "This project file is too large.")
    try:
        raw = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise InputError("project-not-json", "This is not a valid LyriTTY project (unreadable JSON).") from exc
    if not isinstance(raw, dict):
        raise InputError("project-not-json", "This is not a valid LyriTTY project.")
    raw.pop("$schema", None)
    version = raw.get("schema_version")
    migrated = None
    while version != SCHEMA_VERSION:
        step = _MIGRATIONS.get(str(version))
        if step is None:
            newer = isinstance(version, int) and version > SCHEMA_VERSION
            raise InputError(
                "project-version",
                f"Project format '{str(version)[:20]}' is not supported.",
                "Update LyriTTY to open it." if newer else "The file may be damaged or not a LyriTTY project.",
            )
        migrated = migrated or str(version)
        raw = step(raw, base)
        version = raw["schema_version"]
    if raw.pop("kind", KIND) != KIND:
        raise InputError("project-kind", "This JSON file is not a LyriTTY project.")
    return Loaded(from_json(Project, raw), migrated)


def _from_draft(raw: dict[str, Any], base: Path) -> dict[str, Any]:
    """0.1-draft kept lyrics in a separate file next to the project."""
    lyrics: dict[str, Any] = {}
    offset = 0
    source = raw.get("lyrics")
    if isinstance(source, dict) and isinstance(source.get("path"), str):
        path = inside(base, source["path"])
        try:
            text, _ = decode_text(path.read_bytes())
        except OSError as exc:
            raise InputError("project-lyrics-missing", "The lyrics file of this draft project is missing.") from exc
        parsed = parse_text(text, path.suffix)
        lyrics = to_json(parsed.lyrics)
        offset = parsed.offset_ms + int(source.get("global_offset_ms") or 0)
    media = raw.get("media")
    preset = raw.get("preset")
    return {
        "schema_version": 1,
        "title": str(raw.get("project_id") or "")[:200],
        "lyrics": lyrics,
        "global_offset_ms": offset,
        "media": {"path": str(media["path"])} if isinstance(media, dict) and "path" in media else None,
        "theme_id": preset["id"] if isinstance(preset, dict) and "id" in preset else "classic-terminal",
    }


_MIGRATIONS: dict[str, Callable[[dict[str, Any], Path], dict[str, Any]]] = {"0.1-draft": _from_draft}


def inside(base: Path, relative: str) -> Path:
    """Resolve a project-relative path that must stay under `base` even through links."""
    if PureWindowsPath(relative).is_absolute() or PureWindowsPath(relative).drive or relative.startswith(("/", "\\")):
        raise InputError("path-outside", "This path must be relative to the project folder.")
    root = base.resolve()
    target = (root / relative).resolve()
    if not target.is_relative_to(root):
        raise InputError("path-outside", "This path points outside the project folder.")
    return target


def load(path: Path) -> Loaded:
    try:
        if path.stat().st_size > MAX_PROJECT_BYTES:
            raise InputError("project-too-large", "This project file is too large.")
        data = path.read_bytes()
    except OSError as exc:
        raise InputError("project-unreadable", f"Cannot open project: {exc.strerror or exc}") from exc
    return loads(data, path.parent)


def on_network(raw: str) -> bool:
    """Two slashes of either kind name another computer. Even looking at such a path makes Windows contact it and
    offer it the user's sign-in, so a project received from somebody must not cause that."""
    return len(raw) > 1 and raw[0] in "\\/" and raw[1] in "\\/"


def media_path(project: Project, project_file: Path | None) -> Path | None:
    """Where the audio should be. The user chose this file, so absolute paths are allowed; it is only ever read."""
    if project.media is None or not project.media.path:
        return None
    raw = project.media.path
    if on_network(raw):
        raise InputError("media-network-path", "Audio on a network path must be relinked explicitly.")
    return _beside(raw, project_file)


def _beside(raw: str, project_file: Path | None) -> Path | None:
    if not raw:
        return None
    p = Path(raw)
    return p if p.is_absolute() or project_file is None else project_file.parent / p


def make_media(audio: Path, duration_ms: int, project_file: Path | None) -> Media:
    audio = audio.resolve()
    text = str(audio)
    if project_file is not None:
        with contextlib.suppress(ValueError):
            text = audio.relative_to(project_file.parent.resolve()).as_posix()
    return Media(text, sha256_file(audio), duration_ms)


def rebase(project: Project, old: Path | None, new: Path) -> Project:
    """The same audio and background, named from the project file `new` instead of `old`.

    Files under the new folder get relative names, so the folder can be moved as a whole. Anything else gets its
    full path. No file is moved or copied. With `old` None, relative names are taken to belong to `new` already.
    """

    def moved(raw: str) -> str:
        if not raw or on_network(raw):
            return raw
        p = Path(raw)
        if not p.is_absolute():
            if old is None:
                return raw
            p = old.parent / p
        try:
            p, folder = p.resolve(), new.parent.resolve()
            return p.relative_to(folder).as_posix() if p.is_relative_to(folder) else str(p)
        except (OSError, RuntimeError):  # a loop of links: keep the plain path
            return str(p.absolute())

    if project.media:
        project = replace(project, media=replace(project.media, path=moved(project.media.path)))
    if project.render.background:
        project = replace(project, render=replace(project.render, background=moved(project.render.background)))
    return project


def save(project: Project, path: Path, *, base: Path | None = None, backup: bool = True) -> Project:
    """Atomic save. Returns the project as written.

    `base` is the project file this work was opened from: its relative names are resolved there, not at `path`.
    """
    project = rebase(project, base, path)
    data = dumps(project)
    if backup and path.exists():
        with contextlib.suppress(OSError, OutputError):  # the last good backup stays until the new one is whole
            write_atomic(path.with_name(path.name + ".bak"), path.read_bytes())
    write_atomic(path, data)
    autosave_path(path).unlink(missing_ok=True)
    return project


def autosave_path(path: Path) -> Path:
    return path.with_name(f".{path.name}.autosave")


def autosave(project: Project, path: Path) -> None:
    write_atomic(autosave_path(path), dumps(project))


def recoverable(path: Path) -> Project | None:
    """An autosave that is newer than the project and still valid."""
    auto = autosave_path(path)
    try:
        if not auto.exists() or (path.exists() and auto.stat().st_mtime < path.stat().st_mtime):
            return None
        return loads(auto.read_bytes(), path.parent).project
    except (OSError, InputError):
        return None


def relink(project: Project, audio: Path, duration_ms: int, project_file: Path | None) -> tuple[Project, bool]:
    """Point the project at a file. The flag says whether its content is the one the lyrics were timed against."""
    media = make_media(audio, duration_ms, project_file)
    same = project.media is None or not project.media.sha256 or project.media.sha256 == media.sha256
    return replace(project, media=media), same


def bundle(project: Project, project_file: Path, target: Path, *, include_media: bool, overwrite: bool = False) -> Path:
    """Zip a project for another machine. Audio goes in only when the user says so."""
    if target.exists() and not overwrite:
        raise OutputError("output-exists", f"{target.name} already exists.", "Choose another name or allow overwrite.")
    audio = media_path(project, project_file)
    picture = _beside(project.render.background, project_file)
    if include_media:
        if audio is None or not audio.is_file():
            raise InputError("media-missing", "The audio file is missing, so it cannot be bundled.")
        if project.media and project.media.sha256 and sha256_file(audio) != project.media.sha256:
            # Also keeps a project from someone else from naming a private file and having it packed.
            raise InputError(
                "media-different", "This is not the recording the lyrics were timed to.", "Relink the audio first."
            )
        if picture is not None and not picture.is_file():
            raise InputError("background-missing", "The background picture was not found.")
    packed, files = project, {}
    if project.media and audio is not None:
        path = f"media/{audio.name}" if include_media else audio.name
        packed, files[path] = replace(packed, media=replace(project.media, path=path)), audio
    if picture is not None:
        name = picture.name
        if audio is not None and name.casefold() == audio.name.casefold():
            name = f"background-{name}"
        path = f"media/{name}" if include_media else name
        packed, files[path] = replace(packed, render=replace(packed.render, background=path)), picture
    manifest = dumps(packed)
    tmp: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".bundle", suffix=".tmp", delete=False) as f:
            tmp = Path(f.name)
            with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("project" + SUFFIX, manifest)
                for path, file in files.items() if include_media else ():
                    z.write(file, path, zipfile.ZIP_STORED)
            _to_disk(f)
        tmp.replace(target)
    except OSError as exc:
        raise OutputError("write-failed", f"Cannot write the bundle: {exc.strerror or exc}") from exc
    finally:
        if tmp is not None:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)
    return target


def _to_disk(file: IO[bytes]) -> None:
    """Contents first, name afterwards: a power cut must not leave a finished name on an empty file."""
    file.flush()
    os.fsync(file.fileno())


_RESERVED = {"con", "prn", "aux", "nul", "conin$", "conout$"} | {f"{d}{n}" for d in ("com", "lpt") for n in range(10)}


def _portable_name(name: str) -> bool:
    """Whether a file name means the same thing, and is only a name, on every system."""
    return (
        0 < len(name) <= 200
        and name not in (".", "..")
        and not name.endswith((".", " "))
        and not any(ch in '<>:"|?*\\/' or ord(ch) < 32 for ch in name)
        and name.split(".")[0].strip().casefold() not in _RESERVED
    )


def _check_members(z: zipfile.ZipFile) -> dict[str, zipfile.ZipInfo]:
    """Names, kinds and sizes, all from the ZIP's own list, before a single byte is unpacked."""
    infos = [i for i in z.infolist() if i.filename != "media/"]
    if len(infos) > MAX_BUNDLE_FILES:
        raise InputError("bundle-unsafe", "This bundle has unexpected files.")
    members: dict[str, zipfile.ZipInfo] = {}
    seen: set[str] = set()
    total = 0
    for info in infos:
        folder, _, name = info.filename.rpartition("/")
        manifest = info.filename == "project" + SUFFIX
        kind = (info.external_attr >> 16) & 0o170000
        if (
            not (manifest or (folder == "media" and _portable_name(name)))
            or info.orig_filename != info.filename  # Python already rewrote it: a backslash or a hidden NUL
            or kind not in (0, 0o100000)  # links, devices and folders
        ):
            raise InputError("bundle-unsafe", "This bundle has unsafe file names.")
        same = unicodedata.normalize("NFC", info.filename).casefold()
        if same in seen:
            raise InputError("bundle-unsafe", "This bundle has two files with the same name.")
        seen.add(same)
        total += info.file_size
        if (
            total > MAX_BUNDLE_BYTES
            or info.file_size > MAX_BUNDLE_RATIO * max(1, info.compress_size) + 65536
            or (manifest and info.file_size > MAX_PROJECT_BYTES)
        ):
            raise InputError("bundle-unsafe", "This bundle expands to an unreasonable size.")
        members[info.filename] = info
    if "project" + SUFFIX not in members:
        raise InputError("bundle-invalid", "This ZIP is not a LyriTTY bundle.")
    return members


def _check_references(project: Project, members: Iterable[str]) -> None:
    """A received project may point only at what came with it, and nothing comes along unmentioned."""
    media = {m for m in members if m.startswith("media/")}
    for raw in _references(project):
        if raw.startswith("media/"):
            if raw not in media:
                raise InputError("bundle-invalid", "This bundle lacks a file its project needs.")
        elif not _portable_name(raw):
            raise InputError("bundle-unsafe", "This bundle points at files outside it.")
    if media - set(_references(project)):
        raise InputError("bundle-unsafe", "This bundle has unexpected files.")


def _references(project: Project) -> list[str]:
    return [r for r in (project.media.path if project.media else "", project.render.background) if r]


def unbundle(source: Path, folder: Path) -> Path:
    """Extract a bundle into a new or empty folder: all of it, or nothing.

    Everything is unpacked, checked and flushed in a temporary folder on the same disk, then renamed into place. The
    project file goes last and arrives whole, so a folder that has one is complete. If LyriTTY is killed halfway, what
    can remain is the hidden temporary folder, and for an instant `media` without a project; never half a project.
    """
    try:
        there = folder.exists()
        if there and (not folder.is_dir() or any(folder.iterdir())):
            raise OutputError("folder-not-empty", "Extract bundles into a new or empty folder.")
        home = folder.absolute().parent
        if there and folder.stat().st_dev != home.stat().st_dev:  # another disk mounted on it: renames stay inside
            home = folder.absolute()
    except OSError as exc:
        raise OutputError("write-failed", f"Cannot use this folder: {exc.strerror or exc}") from exc
    made = [p for p in (home, *home.parents) if not p.exists()]
    stage: Path | None = None
    done = False
    try:
        with zipfile.ZipFile(source) as z:
            members = _check_members(z)
            manifest = z.read(members["project" + SUFFIX])
            project = loads(manifest, folder).project
            _check_references(project, members)
            home.mkdir(parents=True, exist_ok=True)
            stage = Path(tempfile.mkdtemp(dir=home, prefix=".lyritty-unpack-"))
            ready = stage / "new"
            ready.mkdir()
            for name, info in members.items():
                out = ready / name
                out.parent.mkdir(exist_ok=True)
                with z.open(info) as src, out.open("xb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)  # never more than the size checked above; ends with the CRC
                    _to_disk(dst)
        media = project.media
        if media and media.sha256 and media.path in members and sha256_file(ready / media.path) != media.sha256:
            raise InputError("bundle-invalid", "The recording in this bundle is damaged.")
        _publish(ready, folder, stage)
        done = True
    except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, RuntimeError) as exc:
        # RuntimeError covers password-protected members and compression methods Python does not know.
        raise InputError("bundle-invalid", "This file is not a readable ZIP.") from exc
    except OSError as exc:
        raise OutputError("write-failed", f"Cannot extract the bundle: {exc.strerror or exc}") from exc
    finally:
        if stage is not None:
            shutil.rmtree(stage, ignore_errors=True)
        if not done:
            for p in made:
                with contextlib.suppress(OSError):
                    p.rmdir()  # only the folders created here, and only while empty
    return folder / ("project" + SUFFIX)


def _publish(ready: Path, folder: Path, stage: Path) -> None:
    if not folder.exists():
        _rename(ready, folder)
        return
    # The user's own empty folder stays as it is; its contents arrive one by one, the project last.
    moved, taken = folder / "media", False
    try:
        if (ready / "media").exists():
            if moved.exists():
                raise FileExistsError(errno.EEXIST, "The folder is no longer empty")
            _rename(ready / "media", moved)
            taken = True
        _place(ready / ("project" + SUFFIX), folder / ("project" + SUFFIX))
    except BaseException as exc:
        if taken:
            try:
                _rename(moved, stage / "media")  # one step, so the folder is empty again or untouched
            except OSError:
                raise OutputError(
                    "unpack-leftovers",
                    "The bundle was not extracted, and its 'media' folder could not be taken away again.",
                    "Delete the 'media' folder there before trying again.",
                ) from exc
        raise


def _place(source: Path, target: Path) -> None:
    """Give a finished file its name, but never over a file that somebody else put there meanwhile."""
    if os.name != "nt":  # there, renaming replaces silently; a second name does not
        try:
            os.link(source, target)
            return
        except FileExistsError:
            raise
        except OSError:  # a disk without links, such as an SD card
            if target.exists():
                raise FileExistsError(errno.EEXIST, "The folder is no longer empty") from None
    _rename(source, target)


def _rename(source: Path, target: Path) -> None:
    """Antivirus programs hold freshly written files for a moment on Windows."""
    for wait in (0.05, 0.1, 0.2, 0.4, 0.0):
        try:
            source.rename(target)
            return
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def default_name(title: str) -> str:
    keep = "".join(ch if ch.isalnum() or ch in "-_ " else "-" for ch in title).strip(" -.") or "project"
    return keep[:60] + SUFFIX


def timestamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")
