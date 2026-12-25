"""Clip Lab: saved excerpts, one theme and format each, exported as a queue."""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from lyritty.domain import editing
from lyritty.domain.project import Clip
from lyritty.errors import InputError, LyrittyError
from lyritty.i18n import explain, t
from lyritty.render import batch
from lyritty.render.spec import PROFILES
from lyritty.studio.document import Document
from lyritty.studio.widgets import Button, TimeSpin, muted, primary, timecode
from lyritty.workspace import background_path


class QueueThread(QThread):
    changed = Signal(object)

    def __init__(self, items: list[batch.Item], parent: QWidget) -> None:
        super().__init__(parent)
        self.items = items
        self.stop = threading.Event()

    def run(self) -> None:
        batch.run(self.items, changed=self.changed.emit, cancel=self.stop)


class ClipsPanel(QWidget):
    play_clip = Signal(object)

    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self._loading = False
        self._queue: QueueThread | None = None
        self.items: list[batch.Item] = []
        self.hint = muted(t("st.clips_empty"))
        self.b_add = Button(t("st.clip_add"))
        self.list = QListWidget()
        self.list.setAccessibleName(t("st.clips"))
        self.name = QLineEdit()
        self.name.setMaxLength(80)
        self.start, self.end = TimeSpin(t("st.start")), TimeSpin(t("st.end"))
        self.fade_in, self.fade_out = TimeSpin(t("st.fade_in")), TimeSpin(t("st.fade_out"))
        for f in (self.fade_in, self.fade_out):
            f.setMaximum(10_000)
            f.setSingleStep(100)
        self.theme, self.profile = QComboBox(), QComboBox()
        self.profile.addItem(t("st.project_default"), "")
        for p in PROFILES:
            self.profile.addItem(t(f"prof.{p.id}"), p.id)
        self.b_remove = Button(t("st.clip_remove"))
        self.overwrite = QCheckBox(t("st.overwrite"))
        self.b_export = primary(t("st.clips_export"))
        self.b_cancel = Button(t("st.cancel"))
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.result = muted("")

        form = QFormLayout()
        for label, w in (
            (t("st.name"), self.name),
            (t("st.start"), self.start),
            (t("st.end"), self.end),
            (t("st.fade_in"), self.fade_in),
            (t("st.fade_out"), self.fade_out),
            (t("st.theme"), self.theme),
            (t("st.profile"), self.profile),
        ):
            form.addRow(label, w)
        self.form = QWidget()
        self.form.setLayout(form)
        box = QVBoxLayout(self)
        box.addWidget(self.hint)
        top = QHBoxLayout()
        top.addWidget(self.b_add, 1)
        top.addWidget(self.b_remove)
        box.addLayout(top)
        box.addWidget(self.list, 1)
        box.addWidget(self.form)
        box.addWidget(self.overwrite)
        row = QHBoxLayout()
        row.addWidget(self.b_export, 1)
        row.addWidget(self.b_cancel)
        box.addLayout(row)
        box.addWidget(self.progress)
        box.addWidget(self.result)

        self.b_add.clicked.connect(self._add)
        self.b_remove.clicked.connect(self._remove)
        self.b_export.clicked.connect(self._choose_and_export)
        self.b_cancel.clicked.connect(self.cancel)
        self.list.currentRowChanged.connect(lambda _: self._show())
        self.list.itemActivated.connect(lambda _: self._activate())
        self.list.itemClicked.connect(lambda _: self._activate())
        self.name.editingFinished.connect(self._store)
        for s in (self.start, self.end, self.fade_in, self.fade_out):
            s.valueChanged.connect(self._store)
        self.theme.activated.connect(self._store)
        self.profile.activated.connect(self._store)
        doc.changed.connect(self.refresh)
        doc.range_changed.connect(self._update_buttons)
        self.refresh()

    @property
    def busy(self) -> bool:
        return self._queue is not None and self._queue.isRunning()

    def current(self) -> Clip | None:
        clips = self.doc.project.clips
        row = self.list.currentRow()
        return clips[row] if 0 <= row < len(clips) else None

    def refresh(self) -> None:
        self._loading = True
        row = self.list.currentRow()
        clips = self.doc.project.clips
        status = {i.clip_id: i for i in self.items}
        while self.list.count() > len(clips):
            self.list.takeItem(self.list.count() - 1)
        while self.list.count() < len(clips):
            self.list.addItem(QListWidgetItem())
        for i, c in enumerate(clips):
            state = f"   {t('job.' + status[c.id].status)}" if c.id in status else ""
            item = self.list.item(i)
            item.setText(f"{c.name or c.id}   {timecode(c.start_ms)}, {(c.end_ms - c.start_ms) / 1000:.1f} s{state}")
            item.setToolTip(status[c.id].error if c.id in status else "")
        self.list.setCurrentRow(min(max(0, row), len(clips) - 1) if clips else -1)
        themes = [("", t("st.project_default")), *((x.id, x.name) for x in self.doc.project.all_themes())]
        if themes != [(self.theme.itemData(i), self.theme.itemText(i)) for i in range(self.theme.count())]:
            self.theme.clear()
            for id_, name in themes:
                self.theme.addItem(name, id_)
        self.hint.setVisible(not clips)
        self._loading = False
        self._show()
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.b_add.setEnabled(self.doc.range_ms is not None)
        self.b_add.setToolTip("" if self.doc.range_ms else t("st.clip_needs_range"))
        self.b_remove.setEnabled(self.current() is not None and not self.busy)
        self.b_export.setEnabled(bool(self.doc.project.clips) and not self.busy)
        self.b_cancel.setVisible(self.busy)
        self.progress.setVisible(self.busy)

    def _show(self) -> None:
        clip = self.current()
        self.form.setVisible(clip is not None)
        if clip is None:
            return
        self._loading = True
        if self.name.text() != clip.name:
            self.name.setText(clip.name)
        for spin, value in (
            (self.start, clip.start_ms),
            (self.end, clip.end_ms),
            (self.fade_in, clip.fade_in_ms),
            (self.fade_out, clip.fade_out_ms),
        ):
            spin.setValue(value)
        self.theme.setCurrentIndex(max(0, self.theme.findData(clip.theme_id)))
        self.profile.setCurrentIndex(max(0, self.profile.findData(clip.profile)))
        self._loading = False

    def _activate(self) -> None:
        clip = self.current()
        if clip is not None:
            self.doc.set_range(clip.start_ms, clip.end_ms)
            self.play_clip.emit(clip)

    def _add(self) -> None:
        if self.doc.range_ms is None:
            return
        count = len(self.doc.project.clips) + 1
        try:
            project, _ = editing.new_clip(self.doc.project, *self.doc.range_ms, t("st.clip_name", n=count))
        except InputError as exc:
            self.doc.refused.emit(exc)
            return
        self.doc.apply(project, t("edit.clip"))
        self.list.setCurrentRow(count - 1)

    def _remove(self) -> None:
        clip = self.current()
        if clip is not None:
            self.doc.apply(editing.remove_clip(self.doc.project, clip.id), t("st.clip_remove"))

    def _store(self) -> None:
        clip = self.current()
        if self._loading or clip is None:
            return
        start = self.start.value()
        changed = replace(
            clip,
            name=self.name.text().strip(),
            start_ms=start,
            end_ms=max(start + 100, self.end.value()),
            fade_in_ms=self.fade_in.value(),
            fade_out_ms=self.fade_out.value(),
            theme_id=self.theme.currentData() or "",
            profile=self.profile.currentData() or "",
        )
        self.doc.apply(editing.put_clip(self.doc.project, changed), t("edit.clip"), f"clip:{clip.id}")

    def _choose_and_export(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, t("st.choose_folder"), self.doc.settings.output_folder)
        if folder:
            self.export_to(Path(folder))

    def export_to(self, folder: Path) -> None:
        try:
            self.items = batch.plan(
                self.doc.workspace,
                folder,
                overwrite=self.overwrite.isChecked(),
                background=background_path(self.doc.workspace),
            )
        except LyrittyError as exc:
            QMessageBox.warning(self, "LyriTTY", explain(exc))
            return
        self.result.setText("")
        self._queue = QueueThread(self.items, self)
        self._queue.changed.connect(self._item_changed, Qt.ConnectionType.QueuedConnection)
        self._queue.finished.connect(self._finished)
        self._queue.start()
        self._update_buttons()

    def _item_changed(self, item: batch.Item) -> None:
        total = sum(1.0 if i.status in ("done", "failed", "cancelled") else i.progress for i in self.items)
        self.progress.setValue(round(1000 * total / len(self.items)))
        if item.status != "running" or item.progress == 0:
            self.refresh()

    def _finished(self) -> None:
        done = sum(i.status == "done" for i in self.items)
        failed = [i for i in self.items if i.status == "failed"]
        text = t("st.clips_done", done=done, total=len(self.items))
        self.result.setText(text + ("\n" + "\n".join(f"{i.job.out.name}: {i.error}" for i in failed) if failed else ""))
        self.refresh()

    def cancel(self) -> None:
        if self._queue is not None:
            self._queue.stop.set()
            for i in self.items:
                i.cancel.set()

    def shutdown(self) -> None:
        self.cancel()
        if self._queue is not None:
            self._queue.wait(10_000)
