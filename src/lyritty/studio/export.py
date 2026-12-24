"""Export dialog: one excerpt to one file, with honest progress and the result one click away."""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from lyritty.errors import Cancelled, LyrittyError
from lyritty.i18n import explain, hint, t
from lyritty.render.batch import safe_name
from lyritty.render.pipeline import Job, Result, render
from lyritty.render.spec import PROFILES, RATES, SUFFIX, RenderSpec, customize, profile
from lyritty.studio.document import Document
from lyritty.studio.widgets import TimeSpin, human_size, muted, primary
from lyritty.workspace import background_path


class RenderThread(QThread):
    progress = Signal(int, int, float)
    done = Signal(object)
    failed = Signal(object)

    def __init__(self, job: Job, parent: QWidget) -> None:
        super().__init__(parent)
        self.job = job
        self.stop = threading.Event()

    def run(self) -> None:
        try:
            self.done.emit(render(self.job, self._report, self.stop))
        except LyrittyError as exc:
            self.failed.emit(exc)
        except Exception as exc:
            self.failed.emit(LyrittyError("internal", f"Internal error ({type(exc).__name__})."))

    def _report(self, done: int, total: int, elapsed: float) -> None:
        if done % 5 == 0 or done == total:
            self.progress.emit(done, total, elapsed)


class ExportDialog(QDialog):
    def __init__(self, doc: Document, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.doc = doc
        self.thread_: RenderThread | None = None
        self.result_: Result | None = None
        self.setWindowTitle(t("st.export"))
        self.setMinimumWidth(480)
        start, end = doc.range_ms or (0, doc.workspace.duration_ms)
        self.start, self.end = TimeSpin(t("st.start")), TimeSpin(t("st.end"))
        self.start.setValue(start)
        self.end.setValue(end)
        self.length = muted("")
        self.profile = QComboBox()
        for p in PROFILES:
            self.profile.addItem(t(f"prof.{p.id}"), p.id)
        self.profile.setCurrentIndex(max(0, self.profile.findData(doc.project.render.profile)))
        self.frame, self.fps, self.format, self.quality = QLineEdit(), QComboBox(), QComboBox(), QComboBox()
        for r in RATES:
            self.fps.addItem(r, r)
        for f in SUFFIX:
            self.format.addItem(t(f"fmt.{f}"), f)
        for q in ("draft", "standard", "high"):
            self.quality.addItem(t(f"q.{q}"), q)
        self.fade_in, self.fade_out = TimeSpin(t("st.fade_in")), TimeSpin(t("st.fade_out"))
        self.sound = QCheckBox(t("st.with_sound"))
        self.sound.setChecked(doc.project.render.audio and doc.workspace.audio is not None)
        self.sound.setEnabled(doc.workspace.audio is not None)
        self.name = QLineEdit()
        self.name.setAccessibleName(t("st.file"))
        self.b_browse = QPushButton(t("st.browse"))
        self.overwrite = QCheckBox(t("st.overwrite"))
        self.message = muted("")
        self.bar = QProgressBar()
        self.bar.setVisible(False)
        self.b_go, self.b_cancel = primary(t("st.export_go")), QPushButton(t("st.close"))
        self.b_open, self.b_folder = QPushButton(t("st.open_result")), QPushButton(t("st.open_folder"))
        for b in (self.b_open, self.b_folder):
            b.setVisible(False)

        form = QFormLayout()
        span = QHBoxLayout()
        span.addWidget(self.start)
        span.addWidget(self.end)
        span.addWidget(self.length, 1)
        form.addRow(t("st.excerpt"), span)
        form.addRow(t("st.profile"), self.profile)
        form.addRow(t("st.size"), self.frame)
        form.addRow(t("st.fps"), self.fps)
        form.addRow(t("st.format"), self.format)
        form.addRow(t("st.quality"), self.quality)
        fades = QHBoxLayout()
        fades.addWidget(self.fade_in)
        fades.addWidget(self.fade_out)
        form.addRow(t("st.fades"), fades)
        form.addRow("", self.sound)
        where = QHBoxLayout()
        where.addWidget(self.name, 1)
        where.addWidget(self.b_browse)
        form.addRow(t("st.file"), where)
        form.addRow("", self.overwrite)
        self.form = QWidget()
        self.form.setLayout(form)
        box = QVBoxLayout(self)
        box.addWidget(self.form)
        box.addWidget(muted(t("st.rights")))
        box.addWidget(self.bar)
        box.addWidget(self.message)
        row = QHBoxLayout()
        row.addWidget(self.b_folder)
        row.addWidget(self.b_open)
        row.addStretch(1)
        row.addWidget(self.b_cancel)
        row.addWidget(self.b_go)
        box.addLayout(row)

        self.profile.activated.connect(self._profile_chosen)
        self.format.activated.connect(self._fix_suffix)
        for s in (self.start, self.end):
            s.valueChanged.connect(self._show_length)
        self.b_browse.clicked.connect(self._browse)
        self.b_go.clicked.connect(self.begin)
        self.b_cancel.clicked.connect(self._cancel_or_close)
        self.b_open.clicked.connect(lambda: self._open(folder=False))
        self.b_folder.clicked.connect(lambda: self._open(folder=True))
        self._profile_chosen()
        self._show_length()
        folder = (
            Path(doc.settings.output_folder)
            if doc.settings.output_folder
            else (doc.workspace.project_file.parent if doc.workspace.project_file else Path.home() / "Videos")
        )
        base = safe_name(doc.project.title or "lyritty")
        self.name.setText(str(self._free(folder / (base + SUFFIX[self.format.currentData()]))))

    @staticmethod
    def _free(path: Path) -> Path:
        candidate, n = path, 2
        while candidate.exists():
            candidate, n = path.with_name(f"{path.stem}-{n}{path.suffix}"), n + 1
        return candidate

    def _profile_chosen(self) -> None:
        spec = profile(self.profile.currentData()).spec
        self.frame.setText(f"{spec.width}x{spec.height}")
        rate = next(k for k, v in RATES.items() if v == spec.fps)
        self.fps.setCurrentIndex(self.fps.findData(rate))
        self.format.setCurrentIndex(self.format.findData(spec.format))
        self.quality.setCurrentIndex(self.quality.findData(spec.quality))
        self._fix_suffix()

    def _fix_suffix(self) -> None:
        text = self.name.text()
        if text:
            path = Path(text)
            stem = path.with_suffix("") if path.suffix.lower() in SUFFIX.values() else path
            self.name.setText(str(stem) + SUFFIX[self.format.currentData()])

    def _show_length(self) -> None:
        self.length.setText(f"{max(0, self.end.value() - self.start.value()) / 1000:.2f} s")

    def _browse(self) -> None:
        name, _ = QFileDialog.getSaveFileName(
            self, t("st.export"), self.name.text(), "", options=QFileDialog.Option.DontConfirmOverwrite
        )
        if name:
            self.name.setText(name)
            self._fix_suffix()

    def spec(self) -> RenderSpec:
        return customize(
            profile(self.profile.currentData()).spec,
            size=self.frame.text().strip(),
            fps=self.fps.currentData(),
            fmt=self.format.currentData(),
            quality=self.quality.currentData(),
        )

    def begin(self) -> None:
        """Validate, freeze the project as it is now and render it in the background."""
        doc = self.doc
        try:
            job = Job(
                doc.project,
                doc.project.theme(),
                self.spec(),
                Path(self.name.text().strip()),
                self.start.value(),
                self.end.value(),
                audio=doc.workspace.audio if self.sound.isChecked() else None,
                analysis=doc.workspace.analysis(),
                background=background_path(doc.workspace),
                fade_in_ms=self.fade_in.value(),
                fade_out_ms=self.fade_out.value(),
                reduced_motion=doc.settings.reduced_motion,
                overwrite=self.overwrite.isChecked(),
            )
        except LyrittyError as exc:
            self._fail(exc)
            return
        self.result_ = None
        self.form.setEnabled(False)
        self.b_go.setEnabled(False)
        self.b_open.setVisible(False)
        self.b_folder.setVisible(False)
        self.b_cancel.setText(t("st.cancel"))
        self._say(t("st.preparing"))
        self.bar.setRange(0, 0)
        self.bar.setVisible(True)
        self.thread_ = RenderThread(job, self)
        self.thread_.progress.connect(self._progress)
        self.thread_.done.connect(self._done)
        self.thread_.failed.connect(self._fail)
        self.thread_.start()

    def _say(self, text: str, *, error: bool = False) -> None:
        self.message.setText(text)
        self.message.setProperty("error", error)
        self.message.style().polish(self.message)

    def _progress(self, done: int, total: int, elapsed: float) -> None:
        self.bar.setRange(0, total)
        self.bar.setValue(done)
        left = elapsed / done * (total - done)
        self._say(t("st.finishing") if done == total else t("st.rendering", done=done, total=total, left=f"{left:.0f}"))

    def _idle(self) -> None:
        self.form.setEnabled(True)
        self.b_go.setEnabled(True)
        self.b_cancel.setText(t("st.close"))
        self.bar.setVisible(False)

    def _done(self, result: Result) -> None:
        self._idle()
        self.result_ = result
        size = human_size(result.out.stat().st_size) if result.out.is_file() else ""
        kind = t("st.sound_yes") if result.has_audio else t("st.sound_no")
        self._say(t("st.exported", name=result.out.name, seconds=f"{result.seconds:.1f}", size=size, sound=kind))
        self.b_open.setVisible(True)
        self.b_folder.setVisible(True)
        self.doc.settings = replace(self.doc.settings, output_folder=str(result.out.parent))

    def _fail(self, exc: LyrittyError) -> None:
        self._idle()
        if isinstance(exc, Cancelled):
            self._say(t("st.cancelled"))
        else:
            self._say(explain(exc) + (f"\n{hint(exc)}" if exc.hint else ""), error=True)

    def _open(self, *, folder: bool) -> None:
        if self.result_ is not None:
            target = self.result_.out.parent if folder else self.result_.out
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    @property
    def busy(self) -> bool:
        return self.thread_ is not None and self.thread_.isRunning()

    def _cancel_or_close(self) -> None:
        if self.busy and self.thread_ is not None:
            self._say(t("st.cancelling"))
            self.thread_.stop.set()
        else:
            self.accept()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.busy and self.thread_ is not None:
            self.thread_.stop.set()
            self.thread_.wait(10_000)
        event.accept()

    def keyPressEvent(self, event: object) -> None:
        if getattr(event, "key", lambda: 0)() == Qt.Key.Key_Escape:
            self._cancel_or_close()
        else:
            super().keyPressEvent(event)  # type: ignore[arg-type]
