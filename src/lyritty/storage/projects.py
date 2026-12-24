"""Project files: load, migrate, save with backup, autosave/recovery, relink and portable bundles."""

from __future__ import annotations

import contextlib
import json
import shutil
import tempfile
import time
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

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
KIND = "lyritty/project"


@dataclass(frozen=True, slots=True)
class Loaded:
    project: Project
    migrated_from: str | None = None


def dumps(project: Project) -> bytes:
    body = {"kind": KIND, **to_json(project)}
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


def media_path(project: Project, project_file: Path | None) -> Path | None:
    """Where the audio should be. The user chose this file, so absolute paths are allowed; it is only ever read."""
    if project.media is None or not project.media.path:
        return None
    raw = project.media.path
    if raw.startswith(("\\\\", "//")):
        raise InputError("media-network-path", "Audio on a network path must be relinked explicitly.")
    p = Path(raw)
    return p if p.is_absolute() or project_file is None else project_file.parent / p


def make_media(audio: Path, duration_ms: int, project_file: Path | None) -> Media:
    audio = audio.resolve()
    text = str(audio)
    if project_file is not None:
        with contextlib.suppress(ValueError):
            text = audio.relative_to(project_file.parent.resolve()).as_posix()
    return Media(text, sha256_file(audio), duration_ms)


def save(project: Project, path: Path, *, backup: bool = True) -> Project:
    """Atomic save. Returns the project as written, with the media path rebased on the new location."""
    if project.media and Path(project.media.path).is_absolute():
        with contextlib.suppress(ValueError):
            rel = Path(project.media.path).relative_to(path.parent.resolve()).as_posix()
            project = replace(project, media=replace(project.media, path=rel))
    if backup and path.exists():
        with contextlib.suppress(OSError):
            shutil.copy2(path, path.with_name(path.name + ".bak"))
    write_atomic(path, dumps(project))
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
    packed = project
    if project.media:
        name = Path(project.media.path.replace("\\", "/")).name
        packed = replace(project, media=replace(project.media, path=f"media/{name}" if include_media else name))
    if include_media and (audio is None or not audio.is_file()):
        raise InputError("media-missing", "The audio file is missing, so it cannot be bundled.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".bundle", suffix=".tmp", delete=False) as f:
        tmp = Path(f.name)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("project" + SUFFIX, dumps(packed))
            if include_media and audio is not None and packed.media is not None:
                z.write(audio, packed.media.path, zipfile.ZIP_STORED)
        tmp.replace(target)
    except OSError as exc:
        raise OutputError("write-failed", f"Cannot write the bundle: {exc.strerror or exc}") from exc
    finally:
        tmp.unlink(missing_ok=True)
    return target


def unbundle(source: Path, folder: Path) -> Path:
    """Extract a bundle into a new folder. Every member is checked before anything is written."""
    if folder.exists() and any(folder.iterdir()):
        raise OutputError("folder-not-empty", "Extract bundles into a new or empty folder.")
    try:
        with zipfile.ZipFile(source) as z:
            infos = z.infolist()
            if len(infos) > 16:
                raise InputError("bundle-unsafe", "This bundle has unexpected files.")
            total = 0
            for info in infos:
                name = PurePosixPath(info.filename)
                link = (info.external_attr >> 16) & 0o170000 == 0o120000
                expected = info.filename == "project" + SUFFIX or (len(name.parts) == 2 and name.parts[0] == "media")
                if link or not expected or ".." in name.parts or "\\" in info.filename or ":" in info.filename:
                    raise InputError("bundle-unsafe", "This bundle has unsafe file names.")
                total += info.file_size
                if total > MAX_BUNDLE_BYTES or info.file_size > MAX_BUNDLE_RATIO * max(1, info.compress_size) + 65536:
                    raise InputError("bundle-unsafe", "This bundle expands to an unreasonable size.")
            if "project" + SUFFIX not in z.namelist():
                raise InputError("bundle-invalid", "This ZIP is not a LyriTTY bundle.")
            loads(z.read("project" + SUFFIX), folder)
            folder.mkdir(parents=True, exist_ok=True)
            for info in infos:
                out = inside(folder, info.filename)
                out.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, out.open("xb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, RuntimeError) as exc:
        # RuntimeError covers password-protected members and compression methods Python does not know.
        raise InputError("bundle-invalid", "This file is not a readable ZIP.") from exc
    except OSError as exc:
        raise OutputError("write-failed", f"Cannot extract the bundle: {exc.strerror or exc}") from exc
    return folder / ("project" + SUFFIX)


def default_name(title: str) -> str:
    keep = "".join(ch if ch.isalnum() or ch in "-_ " else "-" for ch in title).strip(" -.") or "project"
    return keep[:60] + SUFFIX


def timestamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")
