"""Theme choice and theme editing. Editing a built-in makes a copy inside the project first."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, get_args, get_type_hints

from PySide6.QtGui import QFont, QFontDatabase, QFontInfo
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from lyritty.domain.theme import Theme, builtin
from lyritty.errors import LyrittyError
from lyritty.i18n import explain, t
from lyritty.storage.themes import SUFFIX, dump_theme, load_theme
from lyritty.studio import style
from lyritty.studio.document import Document
from lyritty.studio.sample import ThemeGallery
from lyritty.studio.widgets import Button, ColorButton, Section, muted


def _options(section: str, name: str) -> tuple[str, str, tuple[str, ...]]:
    """What the theme format allows, so the editor can never offer less or more."""
    return section, name, get_args(get_type_hints(get_type_hints(Theme)[section])[name])


CHOICES = (
    _options("motion", "reveal"),
    _options("motion", "highlight"),
    _options("motion", "cursor"),
    _options("layout", "align"),
    _options("layout", "vertical"),
    _options("layout", "chrome"),
    _options("visualizer", "kind"),
)
NUMBERS: tuple[tuple[str, str, float, float, float], ...] = (
    ("type", "size", 2, 24, 0.2),
    ("type", "line_height", 0.9, 2.5, 0.05),
    ("type", "spacing", -10, 60, 1),
    ("layout", "margin", 0, 30, 0.5),
    ("motion", "max_fill", 0.05, 1, 0.05),
    ("effects", "glow", 0, 1, 0.05),
    ("effects", "scanlines", 0, 1, 0.05),
    ("effects", "vignette", 0, 1, 0.05),
    ("motion", "pulse", 0, 1, 0.05),
    ("motion", "glitch", 0, 1, 0.05),
    ("visualizer", "height", 1, 60, 1),
    ("visualizer", "opacity", 0.05, 1, 0.05),
)
INTEGERS: tuple[tuple[str, str, int, int, int], ...] = (
    ("type", "weight", 100, 900, 100),
    ("motion", "ms_per_char", 1, 1000, 5),
    ("motion", "enter_ms", 0, 3000, 20),
    ("motion", "exit_ms", 0, 3000, 20),
    ("motion", "lines_before", 0, 4, 1),
    ("motion", "lines_after", 0, 4, 1),
    ("visualizer", "bands", 4, 64, 2),
)
SECTIONS = ("palette", "type", "layout", "motion", "effects", "visualizer")
COLORS = ("background", "background_end", "text", "accent", "dim", "cursor", "frame")


class LookPanel(QScrollArea):
    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self._loading = False
        self._fonts = set(QFontDatabase.families())
        self._setters: list[Callable[[Theme], None]] = []
        self.setWidgetResizable(True)
        body = QWidget()
        box = QVBoxLayout(body)
        box.setContentsMargins(12, 12, 12, 12)
        self.gallery = ThemeGallery(doc)
        self.gallery.chosen.connect(self._chosen)
        box.addWidget(self.gallery)
        row = QHBoxLayout()
        for text, action in ((t("st.theme_import"), self._import), (t("st.theme_export"), self._export)):
            b = Button(text)
            b.clicked.connect(action)
            row.addWidget(b, 1)
        box.addSpacing(4)
        box.addLayout(row)
        self.remove = Button(t("st.theme_remove"))
        self.remove.clicked.connect(self._remove)
        box.addWidget(self.remove)
        box.addSpacing(8)
        self.note = muted("")
        box.addWidget(self.note)
        self.forms: dict[str, QFormLayout] = {}
        for name in SECTIONS:
            inner = QWidget()
            form = self.forms[name] = QFormLayout(inner)
            form.setContentsMargins(4, 2, 0, 10)
            box.addWidget(Section(t(f"st.look_{name}"), inner))

        self.name = QLineEdit()
        self.name.setMaxLength(60)
        self.name.editingFinished.connect(lambda: self._change(None, "name", self.name.text().strip() or "Custom"))
        self.forms["type"].addRow(t("st.theme_name"), self.name)
        self.font_box = QFontComboBox()
        self.font_box.activated.connect(self._font_chosen)
        self.forms["type"].addRow(t("look.type.families"), self.font_box)
        for c in COLORS:
            self._add_color(self.forms["palette"], c)
        for section, field, options in CHOICES:
            self._add_choice(self.forms[section], section, field, options)
        for section, field, lo, hi, step in NUMBERS:
            self._add_number(self.forms[section], section, field, lo, hi, step)
        for section, field, low, high, inc in INTEGERS:
            self._add_integer(self.forms[section], section, field, low, high, inc)
        self.prefix = QLineEdit()
        self.prefix.setMaxLength(8)
        self.prefix.editingFinished.connect(lambda: self._change("layout", "prefix", self.prefix.text()))
        self.forms["layout"].addRow(t("look.layout.prefix"), self.prefix)
        self.upper = QCheckBox()
        self.upper.toggled.connect(lambda on: self._change("type", "uppercase", on))
        self.forms["type"].addRow(t("look.type.uppercase"), self.upper)
        box.addStretch(1)
        self.setWidget(body)
        doc.changed.connect(self.refresh)
        doc.opened.connect(self.refresh)
        doc.selection_changed.connect(self.gallery.sync)
        self.refresh()

    def _add_color(self, form: QFormLayout, field: str) -> None:
        button = ColorButton(t(f"look.palette.{field}"))
        button.picked.connect(lambda c: self._change("palette", field, c))
        form.addRow(t(f"look.palette.{field}"), button)
        self._setters.append(lambda th: button.set_color(getattr(th.palette, field)))

    def _add_choice(self, form: QFormLayout, section: str, field: str, options: tuple[str, ...]) -> None:
        combo = QComboBox()
        for o in options:
            combo.addItem(t(f"opt.{o}"), o)
        combo.activated.connect(lambda _: self._change(section, field, combo.currentData()))
        form.addRow(t(f"look.{section}.{field}"), combo)
        self._setters.append(lambda th: combo.setCurrentIndex(combo.findData(getattr(getattr(th, section), field))))

    def _add_number(self, form: QFormLayout, section: str, field: str, lo: float, hi: float, step: float) -> None:
        spin = QDoubleSpinBox()
        spin.setRange(lo, hi)
        spin.setSingleStep(step)
        spin.setKeyboardTracking(False)
        spin.valueChanged.connect(lambda v: self._change(section, field, round(v, 3)))
        form.addRow(t(f"look.{section}.{field}"), spin)
        self._setters.append(lambda th: spin.setValue(getattr(getattr(th, section), field)))

    def _add_integer(self, form: QFormLayout, section: str, field: str, lo: int, hi: int, step: int) -> None:
        spin = QSpinBox()
        spin.setRange(lo, hi)
        spin.setSingleStep(step)
        spin.setKeyboardTracking(False)
        spin.valueChanged.connect(lambda v: self._change(section, field, v))
        form.addRow(t(f"look.{section}.{field}"), spin)
        self._setters.append(lambda th: spin.setValue(getattr(getattr(th, section), field)))

    def refresh(self) -> None:
        self._loading = True
        project, theme = self.doc.project, self.doc.project.theme()
        self.gallery.sync()
        own = any(x.id == theme.id for x in project.themes)
        self.remove.setEnabled(own)
        self.note.setText(t("st.theme_own" if own else "st.theme_builtin"))
        if self.name.text() != theme.name:
            self.name.setText(theme.name)
        self.font_box.setCurrentFont(QFont(self._family(theme)))
        if self.prefix.text() != theme.layout.prefix:
            self.prefix.setText(theme.layout.prefix)
        self.upper.setChecked(theme.type.uppercase)
        for setter in self._setters:
            setter(theme)
        self._loading = False

    def _family(self, theme: Theme) -> str:
        """The first of the theme's fonts that this computer has, which is the one the painter uses."""
        return next((f for f in theme.type.families if f in self._fonts), QFontInfo(style.mono(10)).family())

    def _chosen(self, theme_id: str) -> None:
        if theme_id != self.doc.project.theme().id:
            self.doc.apply(replace(self.doc.project, theme_id=theme_id), t("edit.theme"))
        self.gallery.sync()

    def _font_chosen(self) -> None:
        family = self.font_box.currentFont().family()
        others = tuple(f for f in self.doc.project.theme().type.families if f != family)
        self._change("type", "families", (family, *others)[:8])

    def _change(self, section: str | None, field: str, value: Any) -> None:
        if self._loading:
            return
        project, theme = self.doc.project, self.doc.project.theme()
        part = theme if section is None else getattr(theme, section)
        if getattr(part, field) == value:
            return
        changed = replace(theme, **({field: value} if section is None else {section: replace(part, **{field: value})}))
        themes = project.themes
        if not any(x.id == theme.id for x in themes):
            changed = replace(
                changed,
                id=self._free_id(theme.id),
                name=changed.name if section is None else t("st.theme_copy", name=theme.name)[:60],
                author="",
                license="",
            )
            themes = (*themes, changed)
        else:
            themes = tuple(changed if x.id == theme.id else x for x in themes)
        self.doc.apply(
            replace(project, themes=themes, theme_id=changed.id), t("edit.theme_edit"), f"look:{section}{field}"
        )

    def _free_id(self, base: str) -> str:
        base, n = base.removesuffix("-copy")[:36] + "-copy", 2
        candidate = base
        while self.doc.project.has_theme(candidate):
            candidate, n = f"{base}-{n}", n + 1
        return candidate

    def _import(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, t("st.theme_import"), "", f"LyriTTY (*{SUFFIX} *.json)")
        if name:
            self.import_file(Path(name))

    def import_file(self, path: Path) -> None:
        try:
            theme = load_theme(path)
        except LyrittyError as exc:
            QMessageBox.warning(self, "LyriTTY", explain(exc))
            return
        if self.doc.project.has_theme(theme.id) and self.doc.project.theme(theme.id) != theme:
            theme = replace(theme, id=self._free_id(theme.id))
        project = self.doc.project
        themes = project.themes if project.has_theme(theme.id) else (*project.themes, theme)
        self.doc.apply(replace(project, themes=themes, theme_id=theme.id), t("edit.theme"))

    def _export(self) -> None:
        theme = self.doc.project.theme()
        name, _ = QFileDialog.getSaveFileName(self, t("st.theme_export"), theme.id + SUFFIX, f"LyriTTY (*{SUFFIX})")
        if name:
            try:
                dump_theme(theme, Path(name))
            except LyrittyError as exc:
                QMessageBox.warning(self, "LyriTTY", explain(exc))

    def _remove(self) -> None:
        project, theme = self.doc.project, self.doc.project.theme()
        base = theme.id.split("-copy")[0]
        clips = tuple(replace(c, theme_id="") if c.theme_id == theme.id else c for c in project.clips)
        self.doc.apply(
            replace(
                project,
                themes=tuple(x for x in project.themes if x.id != theme.id),
                clips=clips,
                theme_id=base if builtin(base) else "classic-terminal",
            ),
            t("st.theme_remove"),
        )
