"""Third-party notices and a CycloneDX list of what LyriTTY ships with, read from the installed packages."""

from __future__ import annotations

import json
import re
import sys
from importlib import metadata
from pathlib import Path


def closure() -> dict[str, metadata.Distribution]:
    found: dict[str, metadata.Distribution] = {}
    queue: list[tuple[str, frozenset[str]]] = [("lyritty", frozenset({"studio"}))]
    seen = set()
    while queue:
        item = queue.pop()
        if item in seen:
            continue
        seen.add(item)
        raw, extras = item
        name = re.sub(r"[-_.]+", "-", raw).lower()
        try:
            found[name] = dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue  # excluded by a platform marker
        for line in dist.requires or []:
            requirement, _, marker = line.partition(";")
            extra = re.search(r"extra\s*==\s*['\"]([\w-]+)", marker)
            wanted = re.match(r"\s*([\w.-]+)\s*(?:\[([^\]]*)\])?", requirement)
            if wanted and (extra is None or extra[1] in extras):
                queue.append((wanted[1], frozenset(e.strip() for e in (wanted[2] or "").split(",") if e.strip())))
    del found["lyritty"]
    return dict(sorted(found.items()))


def licence(dist: metadata.Distribution) -> str:
    meta = dist.metadata
    text = meta.get("License-Expression") or ""
    if not text:
        kinds = [c.split(" :: ")[-1] for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
        text = ", ".join(kinds) or (meta.get("License") or "").strip().splitlines()[0:1][0:1] or "not stated"
    return text if isinstance(text, str) else text[0]


def write(folder: Path) -> list[Path]:
    dists = closure()
    parts = [
        "LyriTTY itself is under the Apache License 2.0 (LICENSE.txt). It uses the packages below. "
        "Each keeps its own licence, reproduced here as the package ships it.",
        "Qt and PySide6 are used unmodified under the LGPL-3.0; their libraries are separate files that you may "
        "replace. Qt source: https://download.qt.io/official_releases/qt/",
        "FFmpeg is not included. LyriTTY runs the copy installed on the computer.",
        "",
    ]
    components = []
    for name, dist in dists.items():
        components.append(
            {
                "type": "library",
                "name": name,
                "version": dist.version,
                "purl": f"pkg:pypi/{name}@{dist.version}",
                "licenses": [{"license": {"name": licence(dist)}}],
            }
        )
        parts += ["=" * 78, f"{name} {dist.version}  ({licence(dist)})", "=" * 78]
        texts = [f for f in dist.files or [] if re.search(r"(licen[cs]e|copying|notice)", f.name, re.I)]
        for file in texts:
            path = Path(str(dist.locate_file(file)))
            if "Commercial" in path.name:
                continue  # Qt's commercial terms do not apply here
            if path.is_file() and path.suffix not in (".py", ".pyc"):
                parts += [path.read_text("utf-8", "replace").strip(), ""]
        if not texts:
            parts += ["No licence file in the package.", ""]
    for file in ("LGPL-3.0.txt", "GPL-3.0.txt"):  # the Qt packages name these licences without including them
        text = (Path(__file__).parents[1] / "packaging" / "licenses" / file).read_text("utf-8")
        parts += ["=" * 78, f"{file.removesuffix('.txt')} (Qt, PySide6, Shiboken)", "=" * 78, text]
    notices, sbom = folder / "THIRD_PARTY_NOTICES.txt", folder / "sbom.cdx.json"
    notices.write_text("\n".join(parts) + "\n", "utf-8")
    app = {"type": "application", "name": "lyritty", "version": metadata.version("lyritty")}
    document = {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1, "metadata": {"component": app}}
    sbom.write_text(json.dumps({**document, "components": components}, indent=1) + "\n", "utf-8")
    return [notices, sbom]


if __name__ == "__main__":
    for made in write(Path(sys.argv[1] if len(sys.argv) > 1 else ".")):
        print(made)
