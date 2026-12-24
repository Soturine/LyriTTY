from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

# Keep test output inside the checkout: the shared system temp folder is not always writable.
if "PYTEST_DEBUG_TEMPROOT" not in os.environ:
    _root = Path(__file__).resolve().parents[1] / ".local" / "pytest"
    _root.mkdir(parents=True, exist_ok=True)
    os.environ["PYTEST_DEBUG_TEMPROOT"] = str(_root)

# No windows on the developer's screen. On Windows the offscreen platform needs to be told where the fonts are.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))


@pytest.fixture(scope="session", autouse=True)
def _qt_application():
    """Rendering alone would create a windowless application, and a process can only have one."""
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        yield None
        return
    app = QApplication.instance() or QApplication(["lyritty-tests"])
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    yield app


@pytest.fixture(autouse=True)
def _private_dirs(tmp_path_factory, monkeypatch):
    """No test may touch the real user cache or settings."""
    root = tmp_path_factory.mktemp("user")
    monkeypatch.setenv("LYRITTY_CACHE_DIR", str(root / "cache"))
    monkeypatch.setenv("LYRITTY_CONFIG_DIR", str(root / "config"))
    monkeypatch.delenv("LYRITTY_CONTACT", raising=False)  # with it, a search would really be sent
    monkeypatch.setenv("LYRITTY_LANG", "en")


def pytest_collection_modifyitems(config, items):
    has_ffmpeg = shutil.which("ffmpeg") and shutil.which("ffprobe")
    for item in items:
        if "ffmpeg" in item.keywords and not has_ffmpeg:
            item.add_marker(pytest.mark.skip(reason="ffmpeg/ffprobe not installed"))
        if "device" in item.keywords and os.environ.get("LYRITTY_TEST_DEVICE") != "1":
            item.add_marker(pytest.mark.skip(reason="set LYRITTY_TEST_DEVICE=1 to open the audio device"))
