"""Studio look: one set of named colors, used by every screen.

The tool stays graphite with one mint accent of its own. The colors of the open theme appear only on the piece itself:
in the preview, on the tape and on the line being heard. So it is always clear what is tool and what is video.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

GRAPHITE = {
    "STAGE": "#0B0E10",  # behind the video
    "CANVAS": "#11161A",  # where work lies: lists, the tape, fields
    "PANEL": "#1A2024",  # the tool itself
    "RAISED": "#252D32",  # things to press
    "LINE": "#333E44",
    "TEXT": "#E9EEEC",
    "MUTED": "#9EACAB",
    "FAINT": "#6F7C7C",  # switched off
    "ACCENT": "#8FE8BE",
    "ON_ACCENT": "#0D1512",
    "WARN": "#F0B965",
    "ERROR": "#FF9B8A",
}
#: For people who ask Windows (or LyriTTY) for more contrast: black, white and yellow, with visible edges.
CONTRAST = GRAPHITE | {
    "STAGE": "#000000",
    "CANVAS": "#000000",
    "PANEL": "#000000",
    "RAISED": "#1C1C1C",
    "LINE": "#B8B8B8",
    "TEXT": "#FFFFFF",
    "MUTED": "#E2E2E2",
    "FAINT": "#A8A8A8",
    "ACCENT": "#FFE34D",
    "ON_ACCENT": "#000000",
    "WARN": "#FFC46B",
    "ERROR": "#FFB3A7",
}
STAGE = CANVAS = PANEL = RAISED = LINE = TEXT = MUTED = FAINT = ACCENT = ON_ACCENT = WARN = ERROR = ""


def use(contrast: bool) -> None:
    globals().update(CONTRAST if contrast else GRAPHITE)


use(False)


def system_contrast() -> bool:
    if sys.platform != "win32":
        return False
    import ctypes

    class HighContrast(ctypes.Structure):
        _fields_ = (("size", ctypes.c_uint), ("flags", ctypes.c_uint), ("scheme", ctypes.c_wchar_p))

    info = HighContrast(ctypes.sizeof(HighContrast), 0, None)
    ctypes.windll.user32.SystemParametersInfoW(0x0042, info.size, ctypes.byref(info), 0)  # SPI_GETHIGHCONTRAST
    return bool(info.flags & 1)


def apply(app: QApplication, contrast: str = "auto") -> None:
    use(contrast == "on" or (contrast == "auto" and system_contrast()))
    app.setStyle("Fusion")
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)  # also asks Windows for dark title bars
    app.setPalette(palette())
    app.setStyleSheet(sheet())


def luminance(color: QColor) -> float:
    parts = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in (color.redF(), color.greenF(), color.blueF())
    ]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def readable_accent(theme_accent: str) -> str:
    """The theme's accent, lightened until it reaches 4.5:1 on the panels."""
    color, base = QColor(theme_accent), luminance(QColor(RAISED)) + 0.05
    for _ in range(40):
        if (luminance(color) + 0.05) / base >= 4.5:
            break
        light = min(1.0, color.lightnessF() + 0.03)
        color = QColor.fromHslF(max(0.0, color.hslHueF()), color.hslSaturationF() * 0.97, light)
    return color.name()


def mono(size: float) -> QFont:
    """Time codes only: tabular digits keep columns still while they count."""
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setFamilies(["Cascadia Mono", "Consolas", font.family()])
    font.setPointSizeF(size)
    return font


def palette() -> QPalette:
    p = QPalette()
    role = QPalette.ColorRole
    for r, c in (
        (role.Window, PANEL),
        (role.Base, CANVAS),
        (role.AlternateBase, PANEL),
        (role.Button, RAISED),
        (role.WindowText, TEXT),
        (role.Text, TEXT),
        (role.ButtonText, TEXT),
        (role.ToolTipBase, RAISED),
        (role.ToolTipText, TEXT),
        (role.PlaceholderText, MUTED),
    ):
        p.setColor(r, QColor(c))
    for r in (role.WindowText, role.Text, role.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, r, QColor(FAINT))
    return p


def sheet() -> str:
    icons = (Path(__file__).parent.parent / "assets").as_posix()
    field = f"background: {CANVAS}; border: 1px solid {LINE}; border-radius: 5px; padding: 4px 7px;"
    return f"""
    QWidget {{ font-size: 10pt; }}
    QMainWindow, QDialog, QMessageBox {{ background: {PANEL}; }}
    QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; padding: 5px 7px; }}

    QWidget#top {{ background: {PANEL}; border-bottom: 1px solid {LINE}; }}
    QMenuBar {{ background: transparent; padding: 0; }}
    QMenuBar::item {{ padding: 6px 9px; border-radius: 5px; color: {MUTED}; }}
    QMenuBar::item:selected {{ background: {RAISED}; color: {TEXT}; }}
    QMenu {{ background: {RAISED}; border: 1px solid {LINE}; padding: 5px; }}
    QMenu::item {{ padding: 6px 28px 6px 14px; border-radius: 4px; }}
    QMenu::item:selected {{ background: {LINE}; }}
    QMenu::item:disabled {{ color: {FAINT}; }}
    QMenu::separator {{ height: 1px; background: {LINE}; margin: 5px 8px; }}

    QPushButton {{ background: {RAISED}; border: 1px solid transparent; border-radius: 6px; padding: 5px 12px; }}
    QPushButton:pressed {{ background: {CANVAS}; }}
    QPushButton:checked {{ background: {CANVAS}; border-color: {ACCENT}; color: {ACCENT}; }}
    QPushButton:disabled {{ color: {FAINT}; background: transparent; border-color: {RAISED}; }}
    QPushButton[primary="true"] {{ background: {ACCENT}; color: {ON_ACCENT}; font-weight: 600; }}
    QPushButton[primary="true"]:disabled {{ background: {RAISED}; color: {FAINT}; }}
    QPushButton[quiet="true"] {{ background: transparent; padding: 5px 7px; }}
    QPushButton[quiet="true"]:disabled {{ border-color: transparent; }}
    QPushButton[quiet="true"]:checked {{ background: {RAISED}; border-color: transparent; }}
    QPushButton[section="true"] {{ background: transparent; text-align: left; padding: 7px 4px; font-weight: 600;
        min-height: 18px; }}
    QPushButton:focus, QPushButton[quiet="true"]:focus, QPushButton[section="true"]:focus {{ border-color: {ACCENT}; }}
    QPushButton[primary="true"]:focus {{ border: 2px solid {TEXT}; padding: 4px 11px; }}

    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {{ {field}
        selection-background-color: {ACCENT}; selection-color: {ON_ACCENT}; }}
    QLineEdit:hover, QAbstractSpinBox:hover, QComboBox:hover, QPlainTextEdit:hover {{ border-color: {FAINT}; }}
    QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {{ color: {FAINT}; background: {PANEL}; }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus,
    #lines QTableView::item {{ padding: 0 6px 0 10px; }}
    QTableView:focus, QListWidget:focus {{ border: 1px solid {ACCENT}; }}
    QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 18px; border: none; background: transparent; }}
    QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {RAISED}; }}
    QAbstractSpinBox::up-arrow {{ image: url({icons}/up.png); width: 12px; height: 12px; }}
    QAbstractSpinBox::down-arrow {{ image: url({icons}/down.png); width: 12px; height: 12px; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox::down-arrow {{ image: url({icons}/down.png); width: 14px; height: 14px; }}
    QComboBox QAbstractItemView {{ background: {RAISED}; selection-background-color: {LINE}; selection-color: {TEXT}; }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {FAINT}; border-radius: 4px; background: {CANVAS}; }}
    QCheckBox::indicator:hover {{ border-color: {TEXT}; }}
    QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url({icons}/check.png); }}
    QCheckBox::indicator:disabled {{ border-color: {LINE}; background: {PANEL}; }}
    QCheckBox:focus {{ color: {ACCENT}; }}

    QTableView, QListWidget {{ background: {CANVAS}; border: 1px solid {CANVAS}; gridline-color: {PANEL};
        selection-background-color: {RAISED}; selection-color: {TEXT}; }}
    QListWidget::item {{ padding: 7px 6px; }}
    QHeaderView::section {{ background: {CANVAS}; color: {MUTED}; border: none; padding: 5px 6px; }}
    QTabWidget::pane {{ border: none; border-top: 1px solid {LINE}; }}
    QTabBar::tab {{ padding: 10px 15px 9px; color: {MUTED}; border-bottom: 2px solid transparent; }}
    QTabBar::tab:hover {{ color: {TEXT}; }}
    QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
    QTabBar::tab:focus {{ color: {ACCENT}; }}
    QScrollArea {{ border: none; background: {PANEL}; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
    QScrollBar::handle {{ background: {LINE}; border-radius: 3px; margin: 2px; min-height: 28px; min-width: 28px; }}
    QScrollBar::handle:hover {{ background: {FAINT}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QSplitter::handle {{ background: {LINE}; }}
    QSplitter::handle:hover {{ background: {ACCENT}; }}

    QProgressBar {{ background: {CANVAS}; border: none; border-radius: 3px; text-align: center; max-height: 6px;
        min-height: 6px; }}
    QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
    QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {MUTED}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 12px; margin: -4px 0; border-radius: 6px; background: {TEXT}; }}
    QSlider::handle:horizontal:focus {{ background: {ACCENT}; }}

    QFrame#tutorial {{ background: {CANVAS}; border: none; border-bottom: 1px solid {LINE}; }}
    QWidget#stage {{ background: {STAGE}; }}
    QWidget#lines, QWidget#lines QTableView {{ background: {CANVAS}; border: 0; }}
    QLabel#drop {{ background: {STAGE}; border: 2px dashed {ACCENT}; border-radius: 10px; color: {TEXT}; font-size: 18pt; }}
    QLabel[muted="true"] {{ color: {MUTED}; }}
    QLabel[error="true"] {{ color: {ERROR}; }}
    QLabel[heading="true"] {{ font-size: 11pt; font-weight: 600; }}
    QStatusBar {{ color: {MUTED}; background: {PANEL}; border-top: 1px solid {LINE}; }}
    """
