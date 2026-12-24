"""Studio look. The chrome is neutral graphite; its accent is borrowed from the theme of the open piece."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette

CANVAS = "#171C1F"
PANEL = "#20272B"
RAISED = "#2C353A"
LINE = "#3A454B"
TEXT = "#E8EDEB"
MUTED = "#9DABAA"
ERROR = "#FF9B8A"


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
        p.setColor(QPalette.ColorGroup.Disabled, r, QColor("#6F7C7C"))
    return p


def sheet(accent: str) -> str:
    icons = (Path(__file__).parent.parent / "assets").as_posix()
    return f"""
    QWidget {{ font-size: 10pt; }}
    QMainWindow, QDialog {{ background: {PANEL}; }}
    QMenuBar {{ background: {PANEL}; padding: 2px 6px; }}
    QMenuBar::item {{ padding: 5px 10px; border-radius: 4px; }}
    QMenuBar::item:selected, QMenu::item:selected {{ background: {LINE}; }}
    QMenu {{ background: {RAISED}; border: 1px solid {LINE}; padding: 4px; }}
    QMenu::item {{ padding: 5px 26px 5px 14px; border-radius: 3px; }}
    QMenu::item:disabled {{ color: #6F7C7C; }}
    QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 8px; }}
    QPushButton, QToolButton {{ background: {RAISED}; border: 1px solid {LINE}; border-radius: 5px; padding: 5px 12px; }}
    QPushButton:hover, QToolButton:hover {{ background: {LINE}; }}
    QPushButton:pressed, QToolButton:pressed {{ background: {CANVAS}; }}
    QPushButton:checked, QToolButton:checked {{ border-color: {accent}; color: {accent}; }}
    QPushButton:disabled, QToolButton:disabled {{ color: #6F7C7C; background: {PANEL}; }}
    QPushButton[primary="true"] {{ background: {accent}; color: #101416; border: 1px solid {accent}; font-weight: 600; }}
    QPushButton[primary="true"]:disabled {{ background: {RAISED}; color: #6F7C7C; border-color: {LINE}; }}
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {{
        background: {CANVAS}; border: 1px solid {LINE}; border-radius: 4px; padding: 4px 6px;
        selection-background-color: {accent}; selection-color: #101416; }}
    QPushButton:focus, QToolButton:focus, QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus,
    QPlainTextEdit:focus, QTableView:focus, QListWidget:focus {{ border: 1px solid {accent}; }}
    QPushButton[primary="true"]:focus {{ border: 2px solid {TEXT}; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {MUTED}; border-radius: 3px; background: {CANVAS}; }}
    QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; image: url({icons}/check.png); }}
    QCheckBox::indicator:disabled {{ border-color: {LINE}; background: {PANEL}; }}
    QCheckBox:focus {{ color: {accent}; }}
    QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: 18px; border: none; background: transparent; }}
    QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: {LINE}; }}
    QAbstractSpinBox::up-arrow {{ image: url({icons}/up.png); width: 12px; height: 12px; }}
    QAbstractSpinBox::down-arrow {{ image: url({icons}/down.png); width: 12px; height: 12px; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox::down-arrow {{ image: url({icons}/down.png); width: 14px; height: 14px; }}
    QComboBox QAbstractItemView {{ background: {RAISED}; selection-background-color: {LINE}; selection-color: {TEXT}; }}
    QTableView, QListWidget {{ background: {CANVAS}; border: 1px solid {LINE}; border-radius: 4px; gridline-color: {PANEL};
        selection-background-color: {LINE}; selection-color: {TEXT}; }}
    QHeaderView::section {{ background: {PANEL}; color: {MUTED}; border: none; padding: 5px 6px; }}
    QTabWidget::pane {{ border: none; border-top: 1px solid {LINE}; }}
    QTabBar::tab {{ padding: 8px 14px; color: {MUTED}; border-bottom: 2px solid transparent; }}
    QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {accent}; }}
    QTabBar::tab:focus {{ color: {accent}; }}
    QScrollArea {{ border: none; }}
    QFrame#tutorial {{ background: {CANVAS}; border: none; border-bottom: 1px solid {LINE}; }}
    QSplitter::handle {{ background: {PANEL}; }}
    QSplitter::handle:hover {{ background: {accent}; }}
    QProgressBar {{ background: {CANVAS}; border: 1px solid {LINE}; border-radius: 4px; text-align: center; min-height: 16px; }}
    QProgressBar::chunk {{ background: {accent}; border-radius: 3px; }}
    QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ width: 14px; margin: -5px 0; border-radius: 7px; background: {TEXT}; }}
    QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; padding: 4px; }}
    QLabel[muted="true"] {{ color: {MUTED}; }}
    QLabel[error="true"] {{ color: {ERROR}; }}
    QStatusBar {{ color: {MUTED}; }}
    """
