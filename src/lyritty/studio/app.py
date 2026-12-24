"""Starts the Studio."""

from __future__ import annotations

import sys
from pathlib import Path

from lyritty import i18n, settings
from lyritty.errors import DependencyError, LyrittyError


def run(path: Path | None = None) -> int:
    try:
        from PySide6.QtCore import QLocale
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        raise DependencyError(
            "qt-missing", "Video, images and the studio need the 'studio' extra.", 'pip install "lyritty[studio]"'
        ) from exc
    from lyritty.studio import style
    from lyritty.studio.window import Window

    prefs = settings.load()
    i18n.use(prefs.language)
    app = QApplication.instance() or QApplication(["LyriTTY"])
    assert isinstance(app, QApplication)  # noqa: S101 - nothing else creates one before the Studio
    QLocale.setDefault(QLocale("pt_BR" if i18n.language() == "pt-BR" else "en_US"))
    app.setApplicationName("LyriTTY")
    app.setWindowIcon(QIcon(str(Path(__file__).parent.parent / "assets" / "icon.png")))
    app.setStyle("Fusion")
    app.setPalette(style.palette())
    window = Window(prefs)
    window.show()
    if path is not None:
        window.open_file(path)
    return app.exec()


def gui_main() -> int:
    """Entry point without a console: problems are shown, not printed."""
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    try:
        return run(path)
    except LyrittyError as exc:
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, f"{i18n.explain(exc)}\n{i18n.hint(exc)}", "LyriTTY", 0x10)
        return exc.exit_code
