"""Paste, search, settings and keys."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QThread
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from lyritty.errors import LyrittyError
from lyritty.i18n import explain, t
from lyritty.providers import lrclib
from lyritty.settings import Settings
from lyritty.studio.document import Task
from lyritty.studio.widgets import Button, muted, primary, timecode


def _buttons(dialog: QDialog, accept: str) -> QDialogButtonBox:
    box = QDialogButtonBox()
    box.addButton(primary(accept), QDialogButtonBox.ButtonRole.AcceptRole)
    box.addButton(Button(t("st.cancel")), QDialogButtonBox.ButtonRole.RejectRole)
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


class PasteDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("st.paste"))
        self.resize(480, 460)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText(t("st.paste_hint"))
        self.text.setAccessibleName(t("st.paste"))
        box = QVBoxLayout(self)
        box.addWidget(self.text, 1)
        box.addWidget(muted(t("st.rights")))
        box.addWidget(_buttons(self, t("st.paste_use")))


class SearchDialog(QDialog):
    """Nothing is sent until the button is pressed, and the dialog says what is sent."""

    def __init__(
        self,
        title: str,
        artist: str,
        duration_ms: int | None,
        parent: QWidget | None = None,
        get: lrclib.Get | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("st.search"))
        self.resize(620, 520)
        self._duration = duration_ms
        self._get = get or lrclib._http_get
        self._task: Task | None = None
        self.matches: list[lrclib.Match] = []
        self.chosen: lrclib.Match | None = None
        self.title, self.artist = QLineEdit(title), QLineEdit(artist)
        self.go = Button(t("st.search_go"))
        self.go.setDefault(True)
        self.list = QListWidget()
        self.list.setAccessibleName(t("st.search_results"))
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setAccessibleName(t("st.search_preview"))
        self.message = muted("")
        self.buttons = _buttons(self, t("st.paste_use"))
        self.use = self.buttons.buttons()[0]
        self.use.setEnabled(False)
        form = QFormLayout()
        form.addRow(t("st.title"), self.title)
        form.addRow(t("st.artist"), self.artist)
        box = QVBoxLayout(self)
        box.addWidget(muted(t("st.search_about")))
        box.addLayout(form)
        box.addWidget(self.go)
        box.addWidget(self.message)
        row = QHBoxLayout()
        row.addWidget(self.list, 1)
        row.addWidget(self.view, 1)
        box.addLayout(row, 1)
        box.addWidget(self.buttons)
        self.go.clicked.connect(self.search)
        self.list.currentRowChanged.connect(self._show)

    def search(self) -> None:
        query = lrclib.Query(self.title.text(), self.artist.text(), self._duration)
        self.go.setEnabled(False)
        self.message.setText(t("st.searching"))
        self._task = Task(lambda: lrclib.search(query, self._get), self)
        self._task.done.connect(self._found)
        self._task.failed.connect(self._failed)
        self._task.start()

    def _found(self, matches: list[lrclib.Match]) -> None:
        self.go.setEnabled(True)
        self.matches = matches
        self.list.clear()
        for m in matches:
            delta = "" if m.delta_ms is None else f", {m.delta_ms / 1000:+.0f} s"
            kind = t("st.search_synced") if m.synced else t("st.search_plain")
            self.list.addItem(f"{m.title}\n{m.artist}\n{timecode(m.duration_ms).split('.')[0]}{delta}, {kind}")
        self.message.setText(t("st.search_found", n=len(matches)) if matches else t("st.search_none"))
        if matches:
            self.list.setCurrentRow(0)

    def _failed(self, exc: LyrittyError) -> None:
        self.go.setEnabled(True)
        self.message.setText(explain(exc))

    def _show(self, row: int) -> None:
        self.chosen = self.matches[row] if 0 <= row < len(self.matches) else None
        self.view.setPlainText(self.chosen.text if self.chosen else "")
        self.use.setEnabled(self.chosen is not None)

    def done(self, result: int) -> None:
        if isinstance(self._task, QThread):
            self._task.wait(12_000)
        super().done(result)


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("st.settings"))
        self._settings = settings
        self.language = QComboBox()
        for value, name in (("auto", t("st.language_auto")), ("en", "English"), ("pt-BR", "Português (Brasil)")):
            self.language.addItem(name, value)
        self.language.setCurrentIndex(self.language.findData(settings.language))
        self.calm = QCheckBox(t("st.calm"))
        self.calm.setChecked(settings.reduced_motion)
        self.contrast = QComboBox()
        for value in ("auto", "on", "off"):
            self.contrast.addItem(t(f"st.contrast_{value}"), value)
        self.contrast.setCurrentIndex(self.contrast.findData(settings.contrast))
        self.contact = QLineEdit(settings.contact)
        self.contact.setMaxLength(120)
        self.contact.setPlaceholderText(t("st.contact_hint"))
        self.latency = QSpinBox()
        self.latency.setRange(-1000, 1000)
        self.latency.setSingleStep(5)
        self.latency.setSuffix(" ms")
        self.latency.setValue(settings.latency_ms)
        self.safe: list[QDoubleSpinBox] = []
        form = QFormLayout()
        form.addRow(t("st.language"), self.language)
        form.addRow("", muted(t("st.language_hint")))
        form.addRow("", self.calm)
        form.addRow(t("st.contrast"), self.contrast)
        form.addRow(t("st.latency"), self.latency)
        form.addRow("", muted(t("st.latency_hint")))
        for name, share in (
            ("safe_top", settings.safe_top),
            ("safe_bottom", settings.safe_bottom),
            ("safe_side", settings.safe_side),
        ):
            spin = QDoubleSpinBox()
            spin.setRange(0, 45)
            spin.setSuffix(" %")
            spin.setValue(share)
            form.addRow(t(f"st.{name}"), spin)
            self.safe.append(spin)
        form.addRow("", muted(t("st.safe_hint")))
        form.addRow(t("st.contact"), self.contact)
        form.addRow("", muted(t("st.contact_note")))
        box = QVBoxLayout(self)
        box.addLayout(form)
        box.addWidget(_buttons(self, t("st.apply")))

    def settings(self) -> Settings:
        top, bottom, side = (round(s.value(), 1) for s in self.safe)
        return replace(
            self._settings,
            language=self.language.currentData(),
            reduced_motion=self.calm.isChecked(),
            contrast=self.contrast.currentData(),
            contact=self.contact.text().strip(),
            latency_ms=self.latency.value(),
            safe_top=top,
            safe_bottom=bottom,
            safe_side=side,
        )
