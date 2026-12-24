"""Documents that point somewhere must point at something that exists."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_every_requirement_is_listed_and_every_linked_test_exists():
    listed = json.loads((ROOT / "examples/derivanta/traceability.json").read_text("utf-8"))["requirements"]
    prd = (ROOT / "docs/product/requirements.md").read_text("utf-8")
    ids = re.findall(r"^\| (N?FR-\d{3}) \|", prd, re.M)
    assert len(ids) == len(set(ids))
    assert [r["id"] for r in listed] == ids
    broken = []
    for link in (link for r in listed for link in r["verified_by"]):
        file, name = link.split("::")
        if not (ROOT / file).is_file() or f"def {name}(" not in (ROOT / file).read_text("utf-8"):
            broken.append(link)
    assert broken == []
    without = {r["id"] for r in listed if not r["verified_by"]}
    assert without == {"FR-020", "FR-021", "NFR-009", "NFR-011", "NFR-019"}


def test_relative_links_in_documents_lead_somewhere():
    broken = []
    for page in (*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")):
        text = re.sub(r"```.*?```", "", page.read_text("utf-8"), flags=re.S)
        for target in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'src="([^"]+)"', text):
            if re.match(r"[a-z]+:|#", target):
                continue
            if target.startswith("src/") and not (ROOT / "src" / "lyritty").exists():
                continue  # these tests are also run against an installed package, with the sources taken away
            if not (page.parent / target.split("#")[0]).exists():
                broken.append(f"{page.relative_to(ROOT).as_posix()}: {target}")
    assert broken == []
