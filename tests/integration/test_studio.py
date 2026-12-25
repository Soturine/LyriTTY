"""The Studio driven like a person would: keys, mouse and dialogs, on Qt's offscreen platform."""

from __future__ import annotations

import json
import time
import urllib.parse
from dataclasses import replace
from email.message import Message

import numpy as np
import pytest

pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QAccessible, QColor, QDragEnterEvent, QDragLeaveEvent, QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QFileDialog, QMessageBox, QPushButton, QWidget

from lyritty import i18n, settings
from lyritty.audio.output import SilentOutput
from lyritty.domain import editing
from lyritty.domain.theme import BUILTIN
from lyritty.errors import OutputError
from lyritty.motion.evaluator import evaluate
from lyritty.render.painter import FramePainter
from lyritty.storage import projects
from lyritty.storage.themes import dump_theme
from lyritty.studio import anim, style
from lyritty.studio.dialogs import SearchDialog
from lyritty.studio.document import untitled_path
from lyritty.studio.export import ExportDialog
from lyritty.studio.preview import FilmWindow
from lyritty.studio.widgets import TimeSpin, parse_timecode, timecode
from lyritty.studio.window import DEMO, Window
from lyritty.workspace import open_path
from tests.helpers.media import tones, write_wav

pytestmark = pytest.mark.qt
Key = Qt.Key


def until(condition, ms=8000):
    ends = time.monotonic() + ms / 1000
    while not condition():
        assert time.monotonic() < ends, "timed out"
        QTest.qWait(10)


@pytest.fixture(scope="module", autouse=True)
def real_look(_qt_application):
    """The sizes that matter are those of the real stylesheet."""
    style.apply(_qt_application, "off")


@pytest.fixture
def window(monkeypatch):
    i18n.use("en")
    shown = []
    monkeypatch.setattr(QMessageBox, "exec", lambda self: shown.append(self.text()) or 0)
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: shown.append(text))
    monkeypatch.setattr(QMessageBox, "information", lambda parent, title, text: shown.append(text))
    monkeypatch.setattr("lyritty.workspace.SoundDeviceOutput", SilentOutput)
    monkeypatch.setattr(QMessageBox, "question", lambda *a: shown.append(a[2]) or QMessageBox.StandardButton.Yes)
    w = Window(settings.Settings())
    w.shown = shown
    w.show()
    w.activateWindow()
    QTest.qWait(10)
    yield w
    w.confirm_leave = lambda: True
    w.close()
    w.deleteLater()


@pytest.fixture
def song(tmp_path):
    return write_wav(tmp_path / "tone.wav", tones(12, [(1, 0.5, 440), (4, 0.5, 660)]))


@pytest.fixture
def piece(window, song):
    """Audio plus three timed lines, saved state clean."""
    words = song.with_suffix(".lrc")
    words.write_text("[ti:Tone]\n[00:01.00]First light here\n[00:04.00]Second line\n[00:07.00]Third\n", "utf-8")
    window.doc.open(open_path(song))
    return window


def texts(w):
    return [c.text for c in w.doc.project.lyrics.cues]


def starts(w):
    return [c.start_ms for c in w.doc.project.lyrics.cues]


def press(w, key, mod=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(QApplication.focusWidget() or w, key, mod)


# -- tutorial --------------------------------------------------------------------------------------------------


def step(w):
    return w.tutorial.steps[w.tutorial.at].key


def test_tutorial_follows_a_first_video_from_song_to_excerpt(window, song, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(song), ""))
    tut = window.tutorial
    assert not tut.isVisible()  # never in the way unless asked for
    tut.begin()
    assert step(window) == "song"
    tut.b_do.click()
    until(lambda: step(window) == "words")
    window.use_text("One\nTwo\n")
    until(lambda: step(window) == "time")
    assert "0 of 2" in tut.body.text()
    QTest.mouseClick(tut.b_do, Qt.MouseButton.LeftButton)
    assert window.a_sync.isChecked()
    press(window, Key.Key_Space)  # the click left the keyboard to playing and tapping
    assert window.doc.player.state == "playing"
    press(window, Key.Key_Return)
    until(lambda: "1 of 2" in tut.body.text())
    QTest.qWait(150)
    press(window, Key.Key_Return)
    until(lambda: step(window) == "check")
    window.doc.player.pause()
    tut.b_do.click()
    assert window.doc.player.state == "playing"
    assert not window.a_sync.isChecked()
    window.doc.player.pause()
    tut.b_next.click()
    tut.b_do.click()
    assert (step(window), window.tabs.currentIndex()) == ("look", 1)
    tut.b_next.click()
    window.doc.player.seek(2000)
    window.a_in.trigger()
    QTest.qWait(150)
    assert step(window) == "cut"  # only the start is marked
    window.doc.player.seek(6000)
    window.a_out.trigger()
    until(lambda: step(window) == "export")
    assert window.doc.range_ms == (2000, 6000)


def test_tutorial_skips_what_the_opened_files_already_have(window, song):
    song.with_suffix(".lrc").write_text("[00:01.00]One\n[00:04.00]Two\n", "utf-8")
    window.tutorial.begin()
    window.open_file(song)
    until(lambda: step(window) == "check")
    window.tutorial.b_back.click()
    QTest.qWait(150)
    assert step(window) == "time"  # going back to a finished step stays there
    assert "done" in window.tutorial.count.text()


def test_tutorial_can_be_read_without_a_piece_and_closed(window):
    tut = window.tutorial
    next(a for a in window.actions() if a.text() == "Tutorial").trigger()
    seen = []
    for _ in tut.steps:
        QTest.qWait(60)
        seen.append(step(window))
        assert tut.b_do.isEnabled() == (step(window) in ("song", "words", "cut"))
        tut.b_next.click()
    assert seen == ["song", "words", "time", "check", "look", "cut", "export"]
    assert not tut.isVisible()
    tut.begin()
    assert step(window) == "song"
    tut.b_close.click()
    assert not tut.isVisible()


def test_tutorial_ends_with_the_exported_file(piece, monkeypatch):
    results = [None, object()]

    class Dialog:
        def __init__(self, doc, parent):
            self.result_ = results.pop(0)

        def exec(self):
            return 0

    monkeypatch.setattr("lyritty.studio.window.ExportDialog", Dialog)
    tut = piece.tutorial
    tut.begin()
    tut.go(6)
    tut.b_do.click()
    until(lambda: not tut.refresh())
    assert "done" not in tut.count.text()  # closed without exporting
    tut.b_do.click()
    until(lambda: "done" in tut.count.text())
    tut.b_next.click()
    assert not tut.isVisible()


# -- opening ---------------------------------------------------------------------------------------------------


def test_starts_empty_and_opens_the_example(window):
    assert not window.editing
    assert not window.a_play.isEnabled()
    window.open_file(DEMO)
    until(lambda: window.editing)
    assert len(texts(window)) == 7
    assert window.a_play.isEnabled()
    assert not window.doc.dirty
    assert window.doc.settings.recent == ()  # the example is not the user's file


def test_open_problems_are_explained_and_change_nothing(window, tmp_path):
    bad = tmp_path / "x.wav"
    bad.write_bytes(b"not audio")
    window.open_file(bad)
    until(lambda: window.shown)
    assert not window.editing
    assert window.pages.isEnabled()


def test_dropping_the_missing_half_completes_the_piece(window, song, tmp_path):
    words = tmp_path / "other.txt"
    words.write_text("One\nTwo\n", "utf-8")
    window.drop([words])
    until(lambda: window.editing)
    assert window.doc.workspace.audio is None
    window.doc.apply(replace(window.doc.project, title="Kept"), "x")
    window.drop([song])
    until(lambda: window.doc.workspace.audio is not None)
    assert texts(window) == ["One", "Two"]
    assert window.doc.project.title == "Kept"
    assert window.doc.player.duration_ms == 12_000
    window.doc.history.undo()  # undo steps over the edit, never over where the audio is
    assert window.doc.project.title != "Kept"
    assert window.doc.project.media is not None


def test_pasted_lyrics_replace_words_as_one_undoable_step(piece):
    piece.use_text("[00:02.00]New\n[00:03.00]Words")
    assert texts(piece) == ["New", "Words"]
    press(piece, Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert texts(piece)[0] == "First light here"


# -- tapping -----------------------------------------------------------------------------------------------------


def test_tap_along_with_the_keyboard(window):
    window.use_text("One\nTwo words\nThree")
    press(window, Key.Key_Y)
    assert window.a_sync.isChecked()
    for at in (1000, 2500, 4000):
        window.doc.player.seek(at)
        press(window, Key.Key_Return)
    assert starts(window) == [1000, 2500, 4000]
    window.doc.player.seek(2600)
    press(window, Key.Key_W)
    window.doc.player.seek(3100)
    press(window, Key.Key_W)
    cue = window.doc.project.lyrics.cues[1]
    assert [(x.text.strip(), x.start_ms) for x in cue.words] == [("Two", 2600), ("words", 3100)]
    assert cue.word_timing == "manual"
    for _ in range(5):
        press(window, Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert starts(window) == [None, None, None]


def test_enter_does_nothing_outside_tap_along(piece):
    piece.lines.setFocus()
    piece.doc.select([piece.doc.project.lyrics.cues[0].id])
    before = piece.doc.project
    press(piece, Key.Key_Return)
    press(piece, Key.Key_W)
    assert piece.doc.project is before


def test_typing_never_triggers_single_key_shortcuts(piece):
    piece.a_sync.setChecked(True)
    piece.doc.select([piece.doc.project.lyrics.cues[1].id])
    field = piece.inspector.text
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, "why i mow [low], good.")
    press(piece, Key.Key_Return)
    assert texts(piece)[1] == "why i mow [low], good."
    assert starts(piece) == [1000, 4000, 7000]
    assert piece.doc.range_ms is None
    assert piece.doc.project.markers == ()
    assert piece.doc.player.state != "playing"


def test_space_presses_the_focused_button_and_plays_elsewhere(piece):
    clicked = []
    button = next(b for b in piece.findChildren(QPushButton) if b.text() == "Tap along")
    button.clicked.connect(lambda: clicked.append(1))
    button.setFocus()
    press(piece, Key.Key_Space)
    assert clicked == [1]
    assert piece.doc.player.state != "playing"
    piece.tape.setFocus()
    press(piece, Key.Key_Space)
    assert piece.doc.player.state == "playing"
    press(piece, Key.Key_Space)
    assert piece.doc.player.state == "paused"


# -- tape --------------------------------------------------------------------------------------------------------


def drag(tape, start: QPointF, end: QPointF):
    """Real mouse events with intermediate moves."""

    def send(kind, pos, buttons):
        event = QMouseEvent(
            kind, pos, tape.mapToGlobal(pos), Qt.MouseButton.LeftButton, buttons, Qt.KeyboardModifier.NoModifier
        )
        QApplication.sendEvent(tape, event)

    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    send(QMouseEvent.Type.MouseButtonPress, start, left)
    for i in range(1, 6):
        send(QMouseEvent.Type.MouseMove, start + (end - start) * i / 5, left)
    send(QMouseEvent.Type.MouseButtonRelease, end, none)


def box_of(w, i):
    cue = w.doc.project.lyrics.cues[i]
    return next(rect for cue_id, rect, _, _ in w.tape._boxes() if cue_id == cue.id)


def test_dragging_a_line_moves_it_in_one_undo_step(piece):
    tape, at = piece.tape, box_of(piece, 1).center()
    drag(tape, at, at + QPointF(tape._scale * 500, 0))
    assert abs(starts(piece)[1] - 4500) <= 10
    assert starts(piece)[0::2] == [1000, 7000]
    piece.doc.history.undo()
    assert starts(piece) == [1000, 4000, 7000]
    assert piece.doc.history.undo_label is None


def test_click_does_not_move_a_line(piece):
    at = box_of(piece, 1).center()
    drag(piece.tape, at, at + QPointF(2, 0))
    assert starts(piece) == [1000, 4000, 7000]
    assert piece.doc.selection == (piece.doc.project.lyrics.cues[1].id,)


def test_ruler_marks_the_excerpt_and_handles_resize_it(piece):
    tape = piece.tape
    drag(tape, QPointF(tape._x(2000), 8), QPointF(tape._x(6000), 8))
    a, b = piece.doc.range_ms
    assert abs(a - 2000) < 25
    assert abs(b - 6000) < 25
    drag(tape, QPointF(tape._x(b), 60), QPointF(tape._x(8000), 60))
    assert abs(piece.doc.range_ms[1] - 8000) < 25
    piece.a_loop.setChecked(True)
    assert abs(piece.doc.player.loop_ms[1] - 8000) < 25
    piece.doc.set_range(None, None)
    assert piece.doc.player.loop_ms is None
    assert not piece.a_loop.isEnabled()


def test_tape_keyboard_nudges_seeks_and_zooms(piece):
    tape = piece.tape
    tape.setFocus()
    piece.doc.select([piece.doc.project.lyrics.cues[0].id])
    press(piece, Key.Key_Right, Qt.KeyboardModifier.AltModifier)
    press(piece, Key.Key_Right, Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ShiftModifier)
    assert starts(piece)[0] == 1110
    piece.doc.player.seek(3000)
    press(piece, Key.Key_Left)
    assert piece.doc.player.position_ms() == 2000
    before = tape._scale
    press(piece, Key.Key_Plus)
    assert tape._scale > before
    press(piece, Key.Key_0)
    assert tape._scale == pytest.approx(before)


def test_waveform_shows_where_the_sound_is(piece):
    piece.tape.repaint()
    image = piece.tape.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    y = 60

    def ink(ms):
        return sum(image.pixelColor(int(piece.tape._x(ms)), yy) != QColor(style.CANVAS) for yy in range(40, y + 30))

    assert ink(1250) > 5 * max(1, ink(2500))


# -- line inspector ------------------------------------------------------------------------------------------------


def test_split_join_and_word_times(piece):
    ins, first = piece.inspector, piece.doc.project.lyrics.cues[0].id
    piece.doc.select([first])
    ins.b_estimate.click()
    assert piece.doc.project.lyrics.cues[0].word_timing == "estimated"
    assert "estimated" in ins.words_note.text()
    ins.words.item(1, 1).setText("0:02.000")
    assert piece.doc.project.lyrics.cues[0].words[1].start_ms == 2000
    ins.text.setCursorPosition(6)
    ins.b_split.click()
    assert texts(piece)[:2] == ["First", "light here"]
    assert len(piece.doc.selection) == 2
    ins.b_merge.click()
    assert texts(piece)[0] == "First light here"
    assert len(piece.doc.selection) == 1


def test_an_edit_over_the_limits_is_refused_with_the_reason(piece):
    lines = piece.doc.project.lyrics.cues
    for cue in lines[:2]:
        piece.doc.apply(editing.set_text(piece.doc.project, cue.id, "x" * 1500), "test")
    before = piece.doc.project
    piece.doc.select([c.id for c in lines[:2]])
    piece.inspector.b_merge.click()
    assert "too long" in piece.inspector.words_note.text()
    model = piece.lines.model()
    assert not model.setData(model.index(0, 1), "x" * 2001)
    assert "too long" in piece.statusBar().currentMessage()
    assert piece.doc.project is before


def test_inspector_times(piece):
    piece.doc.select([piece.doc.project.lyrics.cues[0].id])
    ins = piece.inspector
    ins.start.setValue(1500)
    ins.has_end.setChecked(True)
    assert piece.doc.project.lyrics.cues[0].end_ms == 4000
    ins.end.setValue(2500)
    ins.offset.setValue(120)
    cue = piece.doc.project.lyrics.cues[0]
    assert (cue.start_ms, cue.end_ms, cue.offset_ms) == (1500, 2500, 120)
    ins.has_end.setChecked(False)
    assert piece.doc.project.lyrics.cues[0].end_ms is None


def test_table_editing_refuses_bad_times(piece):
    model = piece.lines.lines
    assert model.setData(model.index(1, 0), "0:03.250")
    assert starts(piece)[1] == 3250
    assert not model.setData(model.index(1, 0), "soon")
    assert starts(piece)[1] == 3250


@pytest.mark.parametrize(
    ("text", "ms"), [("1:02.5", 62_500), ("0:00.001", 1), ("75", 75_000), ("2,25", 2250), ("1:75", None), ("x", None)]
)
def test_timecodes(text, ms):
    assert parse_timecode(text) == ms
    if ms is not None:
        assert parse_timecode(timecode(ms)) == ms


def test_insert_delete_and_reorder(piece):
    piece.doc.select([piece.doc.project.lyrics.cues[0].id])
    piece.doc.player.seek(2000)
    piece.insert_line()
    assert texts(piece)[1] == ""
    assert starts(piece)[1] == 2000
    piece.lines.setFocus()
    press(piece, Key.Key_Delete)
    assert starts(piece) == [1000, 4000, 7000]
    piece.move_line(-1)
    assert texts(piece)[0] == "Second line"


# -- look ----------------------------------------------------------------------------------------------------------


def test_changing_a_builtin_theme_edits_a_copy(piece):
    look = piece.look
    look._change("palette", "accent", "#ff0000")
    look._change("palette", "accent", "#ff8800")
    p = piece.doc.project
    assert p.theme_id == "classic-terminal-copy"
    assert p.theme().palette.accent == "#ff8800"
    assert len(p.themes) == 1
    assert next(t for t in BUILTIN if t.id == "classic-terminal").palette.accent != "#ff8800"
    look._remove()
    assert piece.doc.project.theme_id == "classic-terminal"
    assert piece.doc.project.themes == ()


def test_imported_theme_never_replaces_another(piece, tmp_path):
    odd = replace(BUILTIN[0], name="Odd", palette=replace(BUILTIN[0].palette, text="#123456"))
    dump_theme(odd, tmp_path / "odd.lyritheme.json")
    piece.look.import_file(tmp_path / "odd.lyritheme.json")
    assert piece.doc.project.theme().palette.text == "#123456"
    assert piece.doc.project.theme(BUILTIN[0].id).palette.text == BUILTIN[0].palette.text


def test_every_theme_accent_is_readable_on_the_chrome():
    raised = style.luminance(QColor(style.RAISED)) + 0.05
    for theme in BUILTIN:
        accent = style.luminance(QColor(style.readable_accent(theme.palette.accent))) + 0.05
        assert accent / raised >= 4.5, theme.id
        assert accent / (style.luminance(QColor("#101416")) + 0.05) >= 4.5, theme.id  # text on filled buttons


def test_preview_is_drawn_by_the_export_painter(piece):
    piece.doc.player.seek(4600)
    piece.preview.repaint()
    seen = piece.preview.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    rect = piece.preview.frame_rect()
    w, h = round(rect.width()), round(rect.height())
    theme = piece.doc.project.theme()
    painter = FramePainter(theme, w, h, title="Tone")
    levels = piece.doc.workspace.analysis().bands_at(4600, theme.visualizer.bands)
    want = painter.image(evaluate(piece.doc.timeline, theme.motion, 4600), levels).convertToFormat(
        QImage.Format.Format_RGB32
    )
    got = seen.copy(round(rect.left()), round(rect.top()), w, h)

    def pixels(img):
        return np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, : w * 4].astype(int)

    assert np.abs(pixels(got) - pixels(want)).mean() < 1.0
    assert pixels(want).max() > 200


# -- saving --------------------------------------------------------------------------------------------------------


def test_save_reopen_and_dirty_mark(piece, tmp_path, monkeypatch):
    target = tmp_path / "mine"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    piece.shift_all(50)
    assert piece.isWindowModified()
    press(piece, Key.Key_S, Qt.KeyboardModifier.ControlModifier)
    file = tmp_path / "mine.lyritty.json"
    assert file.is_file()
    assert not piece.isWindowModified()
    assert json.loads(file.read_text("utf-8"))["media"]["path"] == "tone.wav"
    assert piece.doc.settings.recent == (str(file.resolve()),)
    piece.doc.history.undo()
    assert piece.doc.dirty
    assert open_path(file).project.global_offset_ms == 50


def test_save_as_elsewhere_still_finds_the_song_after_undo_and_reopen(window, song, tmp_path, monkeypatch):
    """LY-AUD-001: relative names belong to the old project file, not to the new one."""
    first, second = song.with_name("one.lyritty.json"), tmp_path / "outra pasta ção" / "two.lyritty.json"
    second.parent.mkdir()
    window.doc.open(open_path(song))
    window.use_text("One\nTwo\n")
    assert window._save_to(first)
    assert window.doc.project.media.path == song.name
    sha = window.doc.project.media.sha256
    window.shift_all(50)
    before = first.read_bytes()
    monkeypatch.setattr("lyritty.storage.projects.write_atomic", _no_space)
    assert not window._save_to(second)
    assert window.doc.workspace.project_file == first  # a failed save moves nothing
    assert window.doc.dirty
    monkeypatch.undo()
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: None)
    assert window._save_to(second)
    assert not window.doc.dirty
    assert first.read_bytes() == before
    window.doc.history.undo()
    window.doc.history.undo()
    assert window._save_to(second)  # an old state must not bring the old name back
    for file in (first, second):
        ws = open_path(file)
        assert ws.diagnostics == []
        assert (ws.audio.duration_ms, ws.project.media.sha256) == (12_000, sha)


def _no_space(path, data):
    raise OutputError("write-failed", "Cannot write.")


def test_failed_save_is_reported_and_stays_dirty(piece, tmp_path):
    piece.shift_all(50)
    blocked = tmp_path / "folder.lyritty.json"
    blocked.mkdir()
    assert not piece._save_to(blocked)
    assert piece.shown
    assert piece.doc.dirty


def test_autosave_is_offered_after_a_crash(piece, tmp_path, monkeypatch):
    file = tmp_path / "p.lyritty.json"
    piece._save_to(file)
    piece.shift_all(70)
    piece.doc.autosave()
    assert projects.recoverable(file).global_offset_ms == 70
    saved = piece.doc.workspace.project_file
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    ws = open_path(saved)
    piece.doc.workspace.project_file = None  # as in a new session: nothing of the old one is cleaned up
    piece._take(ws, saved)
    assert piece.doc.project.global_offset_ms == 70
    assert piece.doc.dirty
    piece.doc.history.undo()
    assert piece.doc.project.global_offset_ms == 0


def test_never_saved_work_can_be_recovered(window):
    window.use_text("Only here")
    window.doc.autosave()
    assert projects.recoverable(untitled_path()) is not None
    again = Window(settings.Settings())
    try:
        assert not again.start.b_recover.isHidden()
        again.recover_untitled()
        until(lambda: again.editing)
        assert texts(again) == ["Only here"]
        assert again.doc.dirty
    finally:
        again.confirm_leave = lambda: True
        again.close()
    assert projects.recoverable(untitled_path()) is None  # closing on purpose discards it


def test_closing_with_unsaved_changes_can_be_cancelled(piece):
    piece.shift_all(50)
    piece.close()  # the patched dialog answers with no button, like Esc
    assert piece.isVisible()
    assert piece.shown


# -- output --------------------------------------------------------------------------------------------------------


def test_a_lost_sound_device_is_announced_and_play_continues_from_there(piece):
    piece.doc.player.seek(2000)
    piece.doc.play_pause()
    until(lambda: piece.doc.player.position_ms() > 2100)
    piece.doc.player.output.close()  # what unplugging does: nothing asks for sound any more
    until(lambda: piece.doc.player.state == "paused")
    assert "sound device" in piece.statusBar().currentMessage()
    at = piece.doc.player.position_ms()
    assert 2100 < at < 4000
    piece.doc.play_pause()
    until(lambda: piece.doc.player.position_ms() > at + 100)
    assert piece.doc.player.state == "playing"


@pytest.fixture
def export(piece, tmp_path):
    piece.doc.set_range(1000, 2000)
    d = ExportDialog(piece.doc, piece)
    d.profile.setCurrentIndex(d.profile.findData("draft"))
    d._profile_chosen()
    d.name.setText(str(tmp_path / "out.mp4"))
    d.show()
    yield d
    d.close()


@pytest.mark.ffmpeg
def test_export_from_the_dialog(export, tmp_path):
    assert (export.start.value(), export.end.value()) == (1000, 2000)
    export.begin()
    assert not export.b_go.isEnabled()
    until(lambda: not export.busy and export.result_ is not None, 30_000)
    assert (tmp_path / "out.mp4").stat().st_size > 1000
    assert export.result_.has_audio
    assert "out.mp4" in export.message.text()
    assert not export.b_folder.isHidden()
    export.result_ = None
    export.begin()  # same name again: refused before any work
    until(lambda: not export.busy and "already exists" in export.message.text())
    assert export.b_go.isEnabled()


@pytest.mark.ffmpeg
def test_export_can_be_cancelled(export, tmp_path):
    export.frame.setText("1080x1920")
    export.fps.setCurrentIndex(export.fps.findData("60"))
    export.end.setValue(12_000)
    seen = []
    export.begin()
    export.thread_.progress.connect(lambda *a: seen.append(a))
    until(lambda: bool(seen), 20_000)
    export._cancel_or_close()
    until(lambda: not export.busy, 15_000)
    QTest.qWait(20)
    assert "cancelled" in export.message.text()
    assert not list(tmp_path.glob("*.mp4"))
    assert export.isVisible()


def test_export_explains_bad_sizes(export):
    export.frame.setText("tall")
    export.begin()
    assert "1080x1920" in export.message.text()
    assert export.message.property("error")


def test_export_type_sets_the_extension(export):
    export.format.setCurrentIndex(export.format.findData("gif"))
    export._fix_suffix()
    assert export.name.text().endswith("out.gif")


@pytest.mark.ffmpeg
def test_clip_queue(piece, tmp_path):
    panel = piece.clips
    for a, b in ((1000, 1500), (4000, 4500)):
        piece.doc.set_range(a, b)
        panel.b_add.click()
    panel.profile.setCurrentIndex(panel.profile.findData("draft"))
    panel._store()
    piece.doc.apply(replace(piece.doc.project, render=replace(piece.doc.project.render, profile="draft")), "x")
    out = tmp_path / "clips"
    panel.export_to(out)
    assert panel.busy
    until(lambda: not panel.busy and panel.result.text() != "", 40_000)
    assert sorted(p.name for p in out.glob("*.mp4")) == ["Clip-1.mp4", "Clip-2.mp4"]
    assert panel.result.text().startswith("2 of 2")
    assert "done" in panel.list.item(0).text()


def test_film_mode_counts_down_and_loops_the_excerpt(piece):
    piece.doc.apply(replace(piece.doc.project, film=replace(piece.doc.project.film, countdown_s=2)), "x")
    piece.doc.set_range(4000, 6000)
    film = FilmWindow(piece.doc)
    film.show()
    film.take()
    assert piece.doc.player.position_ms() == 4000
    film._second()
    assert piece.doc.player.state != "playing"
    film._second()
    assert piece.doc.player.state == "playing"
    assert piece.doc.player.loop_ms == (4000, 6000)
    corner = film.grab().toImage().pixelColor(2, 2)
    assert corner == QColor("#000000")
    QTest.keyClick(film, Key.Key_Escape)
    assert piece.doc.player.state != "playing"
    assert piece.doc.player.loop_ms is None


def test_still_frame(piece, tmp_path, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(tmp_path / "cover"), ""))
    piece.doc.player.seek(4800)
    piece.export_still()
    assert QImage(str(tmp_path / "cover.png")).width() == 1080


# -- online search ---------------------------------------------------------------------------------------------------


def test_search_sends_only_title_and_artist_and_only_when_asked(piece):
    asked = []

    def get(url):
        asked.append(url)
        row = {
            "trackName": "Tone",
            "artistName": "A",
            "albumName": "",
            "duration": 12,
            "instrumental": False,
            "plainLyrics": "x",
            "syncedLyrics": "[00:01.00]Found line",
        }
        return 200, Message(), json.dumps([row]).encode()

    d = SearchDialog("Tone", "Someone", 12_000, piece, get=get)
    d.show()
    QTest.qWait(50)
    assert asked == []
    assert "lrclib.net" in "".join(x.text() for x in d.findChildren(type(d.message)))
    d.search()
    until(lambda: d.chosen is not None)
    query = urllib.parse.parse_qs(urllib.parse.urlparse(asked[0]).query)
    assert query == {"track_name": ["Tone"], "artist_name": ["Someone"]}
    assert "Found line" in d.view.toPlainText()
    d.close()


# -- accessibility ---------------------------------------------------------------------------------------------------


def test_every_control_has_a_name_for_screen_readers(piece, tmp_path):
    piece.a_sync.setChecked(True)
    piece.doc.select([piece.doc.project.lyrics.cues[0].id])
    piece.doc.set_range(1000, 2000)
    piece.clips._add()
    dialog = ExportDialog(piece.doc, piece)
    nameless = []
    for root in (piece, dialog):
        for w in root.findChildren(QWidget):
            if not w.focusPolicy() & Qt.FocusPolicy.TabFocus or w.objectName().startswith("qt_"):
                continue
            if type(w.parentWidget()).__name__ in (
                "QComboBox",
                "QFontComboBox",
                "QSpinBox",
                "QDoubleSpinBox",
                "TimeSpin",
            ):
                continue
            if type(w).__name__ in ("QScrollArea", "LookPanel", "PiecePanel", "QTabWidget", "QTabBar", "QMenu"):
                continue
            if type(w.parentWidget()).__name__ == "QFrame" and isinstance(w.parentWidget().parentWidget(), QComboBox):
                continue  # the pop-up list of a combo box, announced through it
            face = QAccessible.queryAccessibleInterface(w)
            if face is None or not (face.text(QAccessible.Text.Name) or face.text(QAccessible.Text.Description)):
                nameless.append(f"{type(w).__name__} {w.placeholderText() if hasattr(w, 'placeholderText') else ''}")
    dialog.close()
    assert nameless == []


def test_smallest_window_cuts_nothing_off(piece):
    for lang in ("en", "pt-BR"):
        i18n.use(lang)
        w = Window(settings.Settings(), open_path(DEMO))
        try:
            w.show()
            w.resize(w.minimumSize())
            w.a_sync.setChecked(True)
            w.tutorial.begin()
            for i in range(4):
                w.tutorial.go(i + 2)
                w.tabs.setCurrentIndex(i)
                QTest.qWait(20)
                cut = [
                    b.text()
                    for b in w.findChildren(QPushButton)
                    if b.isVisible() and (b.width(), b.height()) < (b.minimumSizeHint().width(), 0)
                ]
                assert cut == [], (lang, i)
                assert (w.width(), w.height()) == (1000, 600), (lang, i)
                page = w.tabs.widget(i)
                assert page.widget().width() <= page.viewport().width() + 1, (lang, i)
        finally:
            w.confirm_leave = lambda: True
            w.close()
            i18n.use("en")


def test_time_field_accepts_typing(window):
    spin = TimeSpin("x")
    spin.lineEdit().selectAll()
    QTest.keyClicks(spin, "1:02.5")
    QTest.keyClick(spin, Key.Key_Return)
    assert spin.value() == 62_500
    spin.lineEdit().selectAll()
    QTest.keyClicks(spin, "1:")
    QTest.keyClick(spin, Key.Key_Return)
    assert spin.value() == 62_500  # an unfinished time never becomes zero


def test_app_starts_from_the_command_line(tmp_path):
    """The real entry point in its own process, closed by a timer."""
    import subprocess
    import sys

    code = (
        "import sys; from pathlib import Path; from PySide6.QtCore import QTimer;"
        "from PySide6.QtWidgets import QApplication; from lyritty.studio import app;"
        "a = QApplication([]);"
        "QTimer.singleShot(2500, lambda: ([w.close() for w in a.topLevelWidgets()], a.quit()));"
        "sys.exit(app.run(Path(sys.argv[1])))"
    )
    done = subprocess.run([sys.executable, "-c", code, str(DEMO)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert "Traceback" not in done.stderr


# -- the look of the tool itself -------------------------------------------------------------------------------


def ratio(a, b):
    hi, lo = sorted((style.luminance(QColor(a)), style.luminance(QColor(b))), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("tokens", [style.GRAPHITE, style.CONTRAST], ids=["normal", "high"])
def test_colors_of_the_tool_are_readable(tokens):
    strong = 7 if tokens is style.CONTRAST else 4.5
    for surface in ("STAGE", "CANVAS", "PANEL", "RAISED"):
        for ink in ("TEXT", "MUTED", "ACCENT", "WARN", "ERROR"):
            assert ratio(tokens[ink], tokens[surface]) >= strong, (ink, surface)
    assert ratio(tokens["ON_ACCENT"], tokens["ACCENT"]) >= strong
    if tokens is style.CONTRAST:
        assert ratio(tokens["LINE"], tokens["PANEL"]) >= 3


def test_contrast_follows_the_setting(monkeypatch):
    app = QApplication.instance()
    monkeypatch.setattr(style, "system_contrast", lambda: True)
    try:
        for asked, expected in (
            ("off", style.GRAPHITE),
            ("on", style.CONTRAST),
            ("auto", style.CONTRAST),
        ):
            style.apply(app, asked)
            assert expected["ACCENT"] == style.ACCENT, asked
            assert expected["ACCENT"] in app.styleSheet()
    finally:
        style.apply(app, "off")


@pytest.fixture
def motion(monkeypatch):
    """Animations on, whatever this computer is set to."""
    monkeypatch.setattr(anim, "_system_allows", lambda: True)
    anim.set_enabled(True)
    yield
    anim.set_enabled(True)


def veils(widget):
    return [v for v in widget.findChildren(anim._Veil) if v.isVisible()]


def test_state_changes_at_once_and_the_dissolve_cleans_up(piece, motion):
    for _ in range(4):  # faster than the animation lasts
        piece.a_focus.trigger()
        assert piece.left.isVisible() is not piece.a_focus.isChecked()
        assert piece.tabs.isVisible() is not piece.a_focus.isChecked()
        assert len(veils(piece.pages)) == 1  # never a pile of old pictures
    until(lambda: not piece.pages.findChildren(anim._Veil), 2000)


def test_reduced_motion_removes_only_the_motion(piece, motion):
    anim.set_enabled(False)
    piece.a_focus.trigger()
    assert not piece.left.isVisible()
    assert not veils(piece.pages)
    seen = []
    anim.run(piece, seen.append, done=lambda: seen.append("done"))
    assert seen == [1.0, "done"]


def test_a_new_run_replaces_the_one_in_progress(piece, motion):
    first, second, ended = [], [], []
    anim.run(piece, first.append, ms=2000, done=lambda: ended.append("first"))
    QTest.qWait(40)
    anim.run(piece, second.append, ms=40, done=lambda: ended.append("second"))
    count = len(first)
    until(lambda: ended == ["second"], 2000)
    assert len(first) == count
    assert second[-1] == 1.0


def test_gallery_shows_every_theme_and_chooses(piece):
    piece.tabs.setCurrentIndex(1)
    gallery = piece.look.gallery
    assert [c.sample.theme for c in gallery.cards] == list(piece.doc.project.all_themes())
    card = next(c for c in gallery.cards if c.sample.theme.id == "late-edition")
    QTest.mouseClick(card, Qt.MouseButton.LeftButton)
    assert piece.doc.project.theme_id == "late-edition"
    assert [c.sample.theme.id for c in gallery.cards if c.isChecked()] == ["late-edition"]
    piece.a_undo.trigger()
    assert [c.sample.theme.id for c in gallery.cards if c.isChecked()] == ["classic-terminal"]
    other = gallery.cards[2]
    until(other.isVisible)
    other.setFocus()
    QTest.keyClick(other, Key.Key_Space)
    assert piece.doc.project.theme_id == other.sample.theme.id


def test_gallery_uses_the_words_of_the_piece(piece):
    piece.tabs.setCurrentIndex(1)
    piece.doc.select([piece.doc.project.lyrics.cues[1].id])
    words = {tuple(r.cue.text for r in c.sample.timeline.cues) for c in piece.look.gallery.cards}
    assert words == {("Second line", "Third")}


def test_stage_changes_the_shape_of_the_video(piece):
    wide = next(b for b in piece.stage.shapes.buttons() if b.text() == "16:9")
    QTest.mouseClick(wide, Qt.MouseButton.LeftButton)
    assert piece.doc.project.render.profile == "landscape-1080"
    rect = piece.preview.frame_rect()
    assert rect.width() / rect.height() == pytest.approx(16 / 9, rel=0.01)
    piece.a_undo.trigger()
    assert not wide.isChecked()


def test_snapping_is_a_choice_and_lands_exactly(piece):
    tape = piece.tape
    cue = piece.doc.project.lyrics.cues[2]
    target = piece.doc.timeline.cues[0].end_ms  # where line 1 ends (line 2 starts here too)

    def move_near():
        at = box_of(piece, 2).center()
        drag(tape, at, at + QPointF((target + 60 - cue.start_ms) * tape._scale, 0))
        got = piece.doc.project.lyrics.get(cue.id).start_ms
        piece.a_undo.trigger()
        return got

    assert not piece.a_snap.isChecked()
    free = move_near()
    assert free != target
    assert abs(free - target) * tape._scale < 8
    piece.a_snap.trigger()
    assert piece.doc.settings.snap
    assert move_near() == target
    assert tape._snapped is None  # the guide goes away with the drag


def test_top_bar_says_whether_the_work_is_safe(piece, tmp_path):
    state = piece.top.piece
    assert "Unsaved" not in state.accessibleName()
    piece.doc.apply(replace(piece.doc.project, title="Other"), "x")
    assert "Unsaved changes" in state.accessibleName()
    piece.doc.save(tmp_path / "safe.lyritty.json")
    assert state.accessibleName().endswith("Saved")


def test_layout_is_remembered_and_damage_is_ignored(piece):
    piece.resize(1000, 700)  # what fits the screen of the offscreen platform
    piece.middle.setSizes([260, 340, 400])
    piece.a_focus.setChecked(True)  # closing in the quick view must not lose the side panels
    piece._keep_layout()
    kept = piece.doc.settings
    again = Window(kept)
    again.show_editor(True)
    again.show()
    try:
        QTest.qWait(20)
        assert (again.width(), again.height()) == (1000, 700)
        assert again.left.isVisible()
        assert again.middle.sizes() == piece.middle.sizes()
    finally:
        again.close()
    broken = Window(replace(kept, window="!!", dividers=("AAAA", "%")))
    broken.close()


def test_export_dialog_keeps_rare_options_out_of_the_way(piece, tmp_path):
    piece.doc.set_range(4000, 6000)
    d = ExportDialog(piece.doc, piece)
    d.show()
    try:
        assert not d.quality.isVisible()
        QTest.mouseClick(d.b_more, Qt.MouseButton.LeftButton)
        assert d.quality.isVisible()
        d.b_more.setChecked(False)
        d.frame.setText("12x12")
        d.name.setText(str(tmp_path / "x.mp4"))
        d.begin()
        assert d.message.text()
        assert d.frame.isVisible()  # the field to correct came into sight
        d.frame.setText("1920x1080")
        d.picture.grab()
        assert d.picture._painter.width > d.picture._painter.height
    finally:
        d.close()


def test_dropping_hint_comes_and_goes(piece, song):
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(song))])
    args = (QPoint(5, 5), Qt.DropAction.CopyAction, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    piece.dragEnterEvent(QDragEnterEvent(*args))
    assert piece.drop_hint.isVisible()
    piece.dragLeaveEvent(QDragLeaveEvent())
    assert not piece.drop_hint.isVisible()


def test_filming_without_repeat_stops_at_the_end_of_the_excerpt(piece):
    piece.doc.apply(replace(piece.doc.project, film=replace(piece.doc.project.film, loop=False, countdown_s=0)), "x")
    piece.doc.set_range(4000, 4600)
    film = FilmWindow(piece.doc)
    try:
        film.show()
        film.take()
        until(lambda: piece.doc.player.state == "ended")
        assert piece.doc.player.position_ms() == 4600
        piece.doc.apply(replace(piece.doc.project, film=replace(piece.doc.project.film, countdown_s=3)), "x")
        QTest.keyClick(film, Key.Key_R)
        assert (piece.doc.player.state, piece.doc.player.position_ms()) == ("stopped", 4000)  # counting, in silence
    finally:
        film.close()
