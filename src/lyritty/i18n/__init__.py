"""User-facing strings in English and Brazilian Portuguese."""

from __future__ import annotations

import locale
import os
import sys

from lyritty.errors import LyrittyError
from lyritty.i18n.en import EN
from lyritty.i18n.pt_br import PT_BR

CATALOGS = {"en": EN, "pt-BR": PT_BR}
_current = EN


def detect() -> str:
    """LYRITTY_LANG, then the system's interface language, then English."""
    wanted = os.environ.get("LYRITTY_LANG", "")
    if not wanted and sys.platform == "win32":
        import ctypes

        wanted = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "")
    if not wanted:
        wanted = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    return "pt-BR" if wanted.lower().replace("_", "-").startswith("pt") else "en"


def use(language: str = "auto") -> str:
    global _current
    chosen = language if language in CATALOGS else detect()
    _current = CATALOGS[chosen]
    return chosen


def language() -> str:
    return "pt-BR" if _current is PT_BR else "en"


def t(key: str, **values: object) -> str:
    text = _current.get(key) or EN[key]
    return text.format(**values) if values else text


def explain(error: LyrittyError) -> str:
    """The error in the current language when a translation exists, else its English message."""
    return _current.get(f"err.{error.code}") or error.message


def explain_code(code: str, message: str) -> str:
    return _current.get(f"diag.{code}") or message


def hint(error: LyrittyError) -> str:
    return _current.get(f"hint.{error.code}") or error.hint
