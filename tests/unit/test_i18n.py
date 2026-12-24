"""Both languages stay complete: every key, every placeholder, every coded error and note."""

from __future__ import annotations

import ast
import re
import string
from pathlib import Path

import pytest

import lyritty
from lyritty import i18n
from lyritty.errors import InputError
from lyritty.i18n import EN, PT_BR

SRC = Path(lyritty.__file__).parent


def fields(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def test_portuguese_has_every_english_key_with_the_same_placeholders():
    assert set(EN) - set(PT_BR) == set()
    assert {k for k in set(PT_BR) - set(EN) if not k.startswith(("err.", "diag.", "hint."))} == set()
    assert [k for k in EN if fields(EN[k]) != fields(PT_BR[k])] == []
    assert [k for k, v in {**EN, **PT_BR}.items() if not v.strip() and k != ""] == []


def test_every_coded_message_is_translated():
    wanted = set()
    for file in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text("utf-8"))):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
                continue
            at = {"Diagnostic": 1}.get(node.func.id, 0 if node.func.id.endswith("Error") else None)
            if at is not None and len(node.args) > at + 1 and isinstance(node.args[at], ast.Constant):
                wanted.add(("diag." if at else "err.") + str(node.args[at].value))
    assert len(wanted) > 80
    assert wanted - set(PT_BR) == set()


def test_every_fixed_hint_is_translated():
    """Hints made of data (a list of names, what FFmpeg said) or of a command are the same in every language."""
    missing = set()
    for file in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text("utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id.endswith("Error")
                and len(node.args) > 2
                and isinstance(node.args[0], ast.Constant)
                and not isinstance(node.args[2], ast.BinOp | ast.Subscript | ast.Call)
                and not str(getattr(node.args[2], "value", "")).startswith("pip install")
                and f"hint.{node.args[0].value}" not in PT_BR
            ):
                missing.add(node.args[0].value)
    assert missing == set()


def test_every_literal_key_used_in_the_code_exists():
    used = set()
    for file in SRC.rglob("*.py"):
        used |= set(re.findall(r"""\bt\(\s*"([a-z0-9_.-]+)\"""", file.read_text("utf-8")))
    assert len(used) > 150
    assert used - set(EN) == set()


@pytest.mark.parametrize(("lang", "text"), [("pt-BR", "As entradas"), ("en", "The fades")])
def test_errors_are_explained_in_the_chosen_language(lang, text):
    try:
        i18n.use(lang)
        message = i18n.explain(InputError("bad-fade", "The fades are longer than the excerpt."))
        assert message.startswith("A entrada" if lang == "pt-BR" else text)
        assert i18n.explain(InputError("not-translated", "Plain message.")) == "Plain message."
    finally:
        i18n.use("en")
