"""One place that starts Qt, so the CLI can render without a window and without a second QApplication."""

from __future__ import annotations

import os
import sys
from typing import Any

from lyritty.errors import DependencyError

_app: Any = None


def ensure_app() -> Any:
    """Return the running Qt application, or create a windowless one."""
    global _app
    try:
        from PySide6.QtGui import QGuiApplication
    except ImportError as exc:
        raise DependencyError(
            "qt-missing", "Video, images and the studio need the 'studio' extra.", 'pip install "lyritty[studio]"'
        ) from exc
    current = QGuiApplication.instance()
    if current is not None:
        return current
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    _app = QGuiApplication(["lyritty"])
    return _app
