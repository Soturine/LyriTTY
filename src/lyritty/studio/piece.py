"""Facts about the whole piece: names, offset, background and Film Mode."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from lyritty.i18n import t
from lyritty.render.spec import PROFILES
from lyritty.studio.document import Document
from lyritty.studio.widgets import muted


class PiecePanel(QScrollArea):
    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self._loading = False
        self.setWidgetResizable(True)
        self.title, self.artist, self.credit = QLineEdit(), QLineEdit(), QLineEdit()
        self.title.setMaxLength(200)
        self.artist.setMaxLength(200)
        self.credit.setMaxLength(80)
        self.credit.setPlaceholderText(t("st.credit_hint"))
        self.offset = QSpinBox()
        self.offset.setRange(-600_000, 600_000)
        self.offset.setSingleStep(10)
        self.offset.setSuffix(" ms")
        self.offset.setKeyboardTracking(False)
        self.offset.setToolTip(t("st.global_offset_hint"))
        self.profile = QComboBox()
        for p in PROFILES:
            self.profile.addItem(t(f"prof.{p.id}"), p.id)
        self.background = QLineEdit()
        self.background.setReadOnly(True)
        self.background.setPlaceholderText(t("st.no_background"))
        self.b_background, self.b_clear = QPushButton(t("st.browse")), QPushButton(t("st.clear"))
        self.dim, self.film_dim, self.film_margin = QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox()
        self.dim.setRange(0, 1)
        self.film_dim.setRange(0, 0.8)
        for d in (self.dim, self.film_dim):
            d.setSingleStep(0.05)
        self.film_margin.setRange(0, 30)
        self.film_margin.setSuffix(" %")
        self.countdown = QSpinBox()
        self.countdown.setRange(0, 30)
        self.countdown.setSuffix(" s")
        self.loop = QCheckBox(t("st.film_loop"))
        self.aspect = QComboBox()
        for a in ("9:16", "1:1", "16:9", "screen"):
            self.aspect.addItem(t("st.film_screen") if a == "screen" else a, a)
        self.film = QPushButton(t("st.film_start"))

        form = QFormLayout()
        form.addRow(t("st.title"), self.title)
        form.addRow(t("st.artist"), self.artist)
        form.addRow(t("st.global_offset"), self.offset)
        form.addRow(t("st.profile"), self.profile)
        form.addRow(t("st.credit"), self.credit)
        form.addRow(t("st.background"), self.background)
        row = QHBoxLayout()
        row.addWidget(self.b_background)
        row.addWidget(self.b_clear)
        form.addRow("", row)
        form.addRow(t("st.background_dim"), self.dim)
        body = QWidget()
        box = QVBoxLayout(body)
        box.addLayout(form)
        box.addSpacing(14)
        box.addWidget(muted(t("st.film_about")))
        film = QFormLayout()
        film.addRow(t("st.film_aspect"), self.aspect)
        film.addRow(t("st.film_countdown"), self.countdown)
        film.addRow(t("st.film_margin"), self.film_margin)
        film.addRow(t("st.film_dim"), self.film_dim)
        film.addRow("", self.loop)
        box.addLayout(film)
        box.addWidget(self.film)
        box.addStretch(1)
        self.setWidget(body)

        self.title.editingFinished.connect(lambda: self._set(title=self.title.text().strip()))
        self.artist.editingFinished.connect(lambda: self._set(artist=self.artist.text().strip()))
        self.offset.valueChanged.connect(lambda v: self._set("offset", global_offset_ms=v))
        self.credit.editingFinished.connect(lambda: self._render(credit=self.credit.text().strip()))
        self.profile.activated.connect(lambda _: self._render(profile=self.profile.currentData()))
        self.dim.valueChanged.connect(lambda v: self._render("dim", background_dim=round(v, 2)))
        self.b_background.clicked.connect(self._pick_background)
        self.b_clear.clicked.connect(lambda: self._render(background=""))
        self.aspect.activated.connect(lambda _: self._film(aspect=self.aspect.currentData()))
        self.countdown.valueChanged.connect(lambda v: self._film("countdown", countdown_s=v))
        self.film_margin.valueChanged.connect(lambda v: self._film("margin", margin=round(v, 1)))
        self.film_dim.valueChanged.connect(lambda v: self._film("film_dim", dim=round(v, 2)))
        self.loop.toggled.connect(lambda on: self._film(loop=on))
        doc.changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        self._loading = True
        p = self.doc.project
        for field, value in (
            (self.title, p.title),
            (self.artist, p.artist),
            (self.credit, p.render.credit),
            (self.background, Path(p.render.background).name if p.render.background else ""),
        ):
            if field.text() != value:
                field.setText(value)
        self.offset.setValue(p.global_offset_ms)
        self.profile.setCurrentIndex(max(0, self.profile.findData(p.render.profile)))
        self.dim.setValue(p.render.background_dim)
        self.dim.setEnabled(bool(p.render.background))
        self.b_clear.setEnabled(bool(p.render.background))
        self.aspect.setCurrentIndex(self.aspect.findData(p.film.aspect))
        self.countdown.setValue(p.film.countdown_s)
        self.film_margin.setValue(p.film.margin)
        self.film_dim.setValue(p.film.dim)
        self.loop.setChecked(p.film.loop)
        self._loading = False

    def _set(self, merge: str = "", **values: Any) -> None:
        if not self._loading:
            self.doc.apply(replace(self.doc.project, **values), t("edit.piece"), f"piece:{merge}" if merge else "")

    def _render(self, merge: str = "", **values: Any) -> None:
        self._set(merge, render=replace(self.doc.project.render, **values))

    def _film(self, merge: str = "", **values: Any) -> None:
        self._set(merge, film=replace(self.doc.project.film, **values))

    def _pick_background(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, t("st.background"), "", "PNG, JPEG, WebP (*.png *.jpg *.jpeg *.webp)"
        )
        if name:
            self._render(background=name)
