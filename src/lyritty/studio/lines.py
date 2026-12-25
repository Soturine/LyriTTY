"""Line list and line inspector."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QItemSelection,
    QItemSelectionModel,
    QModelIndex,
    QPersistentModelIndex,
    QRect,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFormLayout,
    QGridLayout,
    QHeaderView,
    QLineEdit,
    QSpinBox,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from lyritty.domain import editing
from lyritty.domain.cues import Cue
from lyritty.errors import InputError
from lyritty.i18n import explain, t
from lyritty.motion import graphemes
from lyritty.studio import style
from lyritty.studio.document import Document
from lyritty.studio.widgets import Button, TimeSpin, muted, parse_timecode, timecode

Index = QModelIndex | QPersistentModelIndex
ROOT = QModelIndex()


class LinesModel(QAbstractTableModel):
    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self._cues: tuple[Cue, ...] = ()
        self._heard: set[str] = set()
        self.accent = style.TEXT
        doc.changed.connect(self.sync)
        self.sync()

    def sync(self) -> None:
        cues = self.doc.project.lyrics.cues
        if [c.id for c in cues] != [c.id for c in self._cues]:
            self.beginResetModel()
            self._cues = cues
            self.endResetModel()
        elif cues != self._cues:
            old, self._cues = self._cues, cues
            rows = [i for i, (a, b) in enumerate(zip(old, cues, strict=True)) if a != b]
            self.dataChanged.emit(self.index(rows[0], 0), self.index(rows[-1], 1))

    def is_heard(self, row: int) -> bool:
        return self._cues[row].id in self._heard

    def set_heard(self, ids: set[str]) -> None:
        if ids != self._heard:
            changed, self._heard = ids ^ self._heard, ids
            for i, c in enumerate(self._cues):
                if c.id in changed:
                    self.dataChanged.emit(self.index(i, 0), self.index(i, 1))

    def cue_at(self, row: int) -> Cue:
        return self._cues[row]

    def rowCount(self, parent: Index = ROOT) -> int:
        return 0 if parent.isValid() else len(self._cues)

    def columnCount(self, parent: Index = ROOT) -> int:
        return 0 if parent.isValid() else 2

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return (t("st.time"), t("st.line"))[section]
        return None

    def flags(self, index: Index) -> Qt.ItemFlag:
        return super().flags(index) | Qt.ItemFlag.ItemIsEditable

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        cue = self._cues[index.row()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            if index.column() == 1:
                return cue.text or (t("st.blank") if role == Qt.ItemDataRole.DisplayRole else "")
            if cue.start_ms is None:
                return "" if role == Qt.ItemDataRole.EditRole else "--:--.---"
            return timecode(cue.start_ms)
        if role == Qt.ItemDataRole.FontRole and index.column() == 0:
            return style.mono(9)
        if role == Qt.ItemDataRole.ForegroundRole:
            if cue.id in self._heard:
                return QColor(self.accent)
            if index.column() == 0 or not cue.text:
                return QColor(style.MUTED)
        if role == Qt.ItemDataRole.AccessibleTextRole:
            when = t("st.no_time") if cue.start_ms is None else timecode(cue.start_ms)
            return f"{when}, {cue.text or t('st.blank')}"
        return None

    def setData(self, index: Index, value: Any, role: int = Qt.ItemDataRole.EditRole) -> bool:
        if role != Qt.ItemDataRole.EditRole:
            return False
        cue, text = self._cues[index.row()], str(value)
        if index.column() == 1:
            try:
                self.doc.apply(editing.set_text(self.doc.project, cue.id, text), t("edit.text"))
            except InputError as exc:
                self.doc.refused.emit(exc)
                return False
            return True
        ms = parse_timecode(text) if text.strip() else None
        if text.strip() and ms is None:
            return False
        self.doc.apply(editing.set_start(self.doc.project, cue.id, ms), t("edit.move"))
        return True


class HeardBar(QStyledItemDelegate):
    """Marks the line being heard with a bar in the color of the piece."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Index) -> None:
        super().paint(painter, option, index)
        model = index.model()
        if index.column() == 0 and isinstance(model, LinesModel) and model.is_heard(index.row()):
            rect: QRect = option.rect
            painter.fillRect(QRect(rect.left(), rect.top() + 3, 3, rect.height() - 6), QColor(model.accent))


class LinesView(QTableView):
    #: One line was chosen here by the user (not by undo, tapping or the tape).
    picked = Signal(str)

    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self.lines = LinesModel(doc)
        self.setModel(self.lines)
        self.setAccessibleName(t("st.lines"))
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.setShowGrid(False)
        self.setTabKeyNavigation(False)
        self.setWordWrap(False)
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(32)
        self.setItemDelegate(HeardBar(self))
        header = self.horizontalHeader()
        header.hide()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._quiet = False
        self.selectionModel().selectionChanged.connect(self._to_document)
        self.lines.modelReset.connect(self._from_document)
        doc.selection_changed.connect(self._from_document)

    def _to_document(self) -> None:
        if not self._quiet:
            rows = sorted(i.row() for i in self.selectionModel().selectedRows())
            self.doc.select(self.lines.cue_at(r).id for r in rows)
            if len(rows) == 1:
                self.picked.emit(self.lines.cue_at(rows[0]).id)

    def _from_document(self) -> None:
        chosen = set(self.doc.selection)
        rows = [r for r in range(self.lines.rowCount()) if self.lines.cue_at(r).id in chosen]
        if rows == sorted(i.row() for i in self.selectionModel().selectedRows()):
            return
        self._quiet = True
        picked = QItemSelection()
        for r in rows:
            picked.select(self.lines.index(r, 0), self.lines.index(r, 1))
        self.selectionModel().select(picked, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        if rows:
            self.selectionModel().setCurrentIndex(
                self.lines.index(rows[0], 1), QItemSelectionModel.SelectionFlag.NoUpdate
            )
            self.scrollTo(self.lines.index(rows[0], 1))
        self._quiet = False


class LineInspector(QWidget):
    """Everything about the selected line. With several selected, only the actions that make sense stay on."""

    def __init__(self, doc: Document) -> None:
        super().__init__()
        self.doc = doc
        self._loading = False
        self.empty = muted(t("st.pick_line"))
        self.text, self.second = QLineEdit(), QLineEdit()
        self.second.setPlaceholderText(t("st.second_hint"))
        self.start, self.end = TimeSpin(t("st.start")), TimeSpin(t("st.end"))
        self.has_end = QCheckBox(t("st.end"))
        self.has_end.setToolTip(t("st.end_hint"))
        self.offset = QSpinBox()
        self.offset.setRange(-600_000, 600_000)
        self.offset.setSingleStep(10)
        self.offset.setSuffix(" ms")
        self.offset.setKeyboardTracking(False)
        self.words = QTableWidget(0, 2)
        self.words.setHorizontalHeaderLabels([t("st.word"), t("st.time")])
        self.words.verticalHeader().hide()
        self.words.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.words.setAccessibleName(t("st.words"))
        self.words.setMinimumHeight(110)
        self.words_note = muted("")
        self.b_split, self.b_merge = Button(t("st.split")), Button(t("st.merge"))
        self.b_split.setToolTip(t("st.split_hint"))
        self.b_estimate, self.b_clear = Button(t("st.estimate")), Button(t("st.clear_words"))
        self.b_estimate.setToolTip(t("st.estimate_hint"))

        form = QFormLayout()
        form.addRow(t("st.text"), self.text)
        form.addRow(t("st.second"), self.second)
        form.addRow(t("st.start"), self.start)
        form.addRow(self.has_end, self.end)
        form.addRow(t("st.offset"), self.offset)
        self.form = QWidget()
        self.form.setLayout(form)
        grid = QGridLayout()
        for i, b in enumerate((self.b_split, self.b_merge, self.b_estimate, self.b_clear)):
            grid.addWidget(b, i // 2, i % 2)
        box = QVBoxLayout(self)
        box.addWidget(self.empty)
        box.addWidget(self.form)
        box.addLayout(grid)
        box.addWidget(self.words, 1)
        box.addWidget(self.words_note)
        box.addStretch(0)

        self.text.editingFinished.connect(
            lambda: self._edit(lambda p, i: editing.set_text(p, i, self.text.text()), t("edit.text"))
        )
        self.second.editingFinished.connect(
            lambda: self._edit(lambda p, i: editing.set_translation(p, i, self.second.text()), t("edit.text"))
        )
        self.start.valueChanged.connect(
            lambda v: self._edit(lambda p, i: editing.set_start(p, i, v), t("edit.move"), "start")
        )
        self.end.valueChanged.connect(lambda v: self._edit(lambda p, i: editing.set_end(p, i, v), t("edit.end"), "end"))
        self.has_end.toggled.connect(self._toggle_end)
        self.offset.valueChanged.connect(
            lambda v: self._edit(lambda p, i: editing.set_offset(p, i, v), t("edit.line_offset"), "offset")
        )
        self.words.itemChanged.connect(self._word_edited)
        self.b_split.clicked.connect(self._split)
        self.b_merge.clicked.connect(self._merge)
        self.b_estimate.clicked.connect(lambda: self._edit(editing.estimate_words, t("edit.estimate")))
        self.b_clear.clicked.connect(lambda: self._edit(editing.clear_words, t("edit.clear_words")))
        doc.changed.connect(self.refresh)
        doc.selection_changed.connect(self.refresh)
        self.refresh()

    def _cue(self) -> Cue | None:
        return self.doc.project.lyrics.get(self.doc.selection[0]) if len(self.doc.selection) == 1 else None

    def refresh(self) -> None:
        self._loading = True
        cue, many = self._cue(), len(self.doc.selection) > 1
        self.empty.setVisible(cue is None)
        self.empty.setText(t("st.many_lines", n=len(self.doc.selection)) if many else t("st.pick_line"))
        self.form.setVisible(cue is not None)
        self.b_merge.setEnabled(many)
        self.b_split.setEnabled(cue is not None and len(cue.text.split()) > 1)
        self.b_estimate.setEnabled(cue is not None and cue.is_timed and bool(cue.text))
        self.b_clear.setEnabled(cue is not None and bool(cue.words))
        self.words.setVisible(cue is not None and bool(cue.words))
        self.words_note.setVisible(cue is not None)
        if cue is not None:
            for field, value in ((self.text, cue.text), (self.second, cue.translation)):
                if field.text() != value:
                    field.setText(value)
            self.start.setValue(cue.start_ms or 0)
            self.has_end.setEnabled(cue.is_timed)
            self.has_end.setChecked(cue.end_ms is not None)
            self.end.setEnabled(cue.end_ms is not None)
            self.end.setValue(cue.end_ms or self._natural_end(cue))
            self.offset.setValue(cue.offset_ms)
            self.words.setRowCount(len(cue.words))
            for i, w in enumerate(cue.words):
                name = QTableWidgetItem(w.text.strip())
                name.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.words.setItem(i, 0, name)
                when = QTableWidgetItem(timecode(w.start_ms))
                when.setFont(style.mono(9))
                self.words.setItem(i, 1, when)
            self.words_note.setText(t(f"st.words_{cue.word_timing}"))
        self._loading = False

    def _natural_end(self, cue: Cue) -> int:
        if cue.start_ms is None:
            return 0
        return self.doc.timeline.cues[self.doc.timeline.index_of(cue.id)].end_ms - (
            self.doc.project.global_offset_ms + cue.offset_ms
        )

    def _edit(self, change: Any, label: str, merge: str = "") -> None:
        cue = self._cue()
        if self._loading or cue is None:
            return
        try:
            self.doc.apply(change(self.doc.project, cue.id), label, f"{merge}:{cue.id}" if merge else "")
        except InputError as exc:
            self.words_note.setText(explain(exc))
            return

    def _toggle_end(self, on: bool) -> None:
        cue = self._cue()
        if not self._loading and cue is not None:
            end = max((cue.start_ms or 0) + 50, self._natural_end(cue)) if on else None
            self._edit(lambda p, i: editing.set_end(p, i, end), t("edit.end"))

    def _word_edited(self, item: QTableWidgetItem) -> None:
        cue = self._cue()
        if self._loading or cue is None or item.column() != 1:
            return
        ms = parse_timecode(item.text())
        if ms is None:
            self.refresh()
            return
        delta = ms - cue.words[item.row()].start_ms
        self._edit(lambda p, i: editing.nudge_word(p, i, item.row(), delta), t("edit.word"))
        self.refresh()

    def _split(self) -> None:
        """At the text cursor, or at the space nearest the middle."""
        cue = self._cue()
        if cue is None:
            return
        at = self.text.cursorPosition()
        if self.text.text() != cue.text or not cue.text[:at].strip() or not cue.text[at:].strip():
            spaces = [i for i, ch in enumerate(cue.text) if ch == " "]
            at = min(spaces, key=lambda i: abs(i - len(cue.text) / 2)) + 1
        position = graphemes.count(cue.text[:at])
        try:
            project, new = editing.split_cue(self.doc.project, cue.id, position)
        except InputError as exc:
            self.words_note.setText(explain(exc))
            return
        self.doc.apply(project, t("edit.split"))
        self.doc.select([cue.id, new])

    def _merge(self) -> None:
        if len(self.doc.selection) > 1:
            keep = min(self.doc.selection, key=self.doc.project.lyrics.index)
            try:
                self.doc.apply(editing.merge_cues(self.doc.project, self.doc.selection), t("edit.merge"))
            except InputError as exc:
                self.words_note.setText(explain(exc))
                return
            self.doc.select([keep])
