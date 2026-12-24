"""FR-001, C-13, NFR-007: real decoding and analysis of generated, non-musical signals."""

import subprocess

import numpy as np
import pytest

from lyritty.audio import analysis
from lyritty.audio.analysis import BANDS, analyze, analyze_cached, clear_cache
from lyritty.audio.decode import RATE, Audio, decode
from lyritty.errors import DependencyError, InputError
from lyritty.render import ffmpeg
from tests.helpers.media import tones, write_wav


def test_wav_decodes_sample_exactly_even_with_a_non_ascii_path(tmp_path):
    folder = tmp_path / "Músicas ação 漢字"
    folder.mkdir()
    path = write_wav(folder / "tom.wav", tones(1.0, [(0.25, 0.1, 1000)]))
    audio = decode(path)
    assert audio.duration_ms == 1000
    assert np.flatnonzero(np.abs(audio.pcm[:, 0]) > 50)[0] == pytest.approx(0.25 * RATE, abs=2)


def test_other_sample_rates_are_converted(tmp_path):
    audio = decode(write_wav(tmp_path / "a.wav", tones(2.0, [(1.0, 0.5, 440)], rate=22_050), rate=22_050))
    assert audio.duration_ms == pytest.approx(2000, abs=2)
    assert np.flatnonzero(np.abs(audio.pcm[:, 0]) > 2000)[0] / RATE == pytest.approx(1.0, abs=0.003)


@pytest.mark.ffmpeg
@pytest.mark.parametrize(
    ("suffix", "codec"),
    [(".mp3", "libmp3lame"), (".flac", "flac"), (".ogg", "libvorbis"), (".m4a", "aac"), (".opus", "libopus")],
)
def test_compressed_formats_keep_events_in_place(tmp_path, suffix, codec):
    wav = write_wav(tmp_path / "a.wav", tones(2.0, [(1.0, 0.3, 1000)]))
    out = tmp_path / f"a{suffix}"
    subprocess.run([ffmpeg.find("ffmpeg"), "-v", "error", "-i", str(wav), "-c:a", codec, str(out)], check=True)
    audio = decode(out)
    loud = np.flatnonzero(np.abs(audio.pcm[:, 0]) > 4000)
    assert loud[0] / RATE == pytest.approx(1.0, abs=0.03)  # one codec frame of encoder delay
    assert loud[-1] / RATE == pytest.approx(1.3, abs=0.03)


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("a.mp3", b"", "audio-empty"),
        ("a.mp3", b"not audio at all" * 50, "audio-corrupt"),
        ("a.wav", b"RIFF\x24\0\0\0WAVEfmt garbage", "audio-corrupt"),
        ("a.exe", b"MZ", "audio-format"),
    ],
)
def test_bad_files_give_a_specific_error(tmp_path, name, data, code):
    path = tmp_path / name
    path.write_bytes(data)
    with pytest.raises(InputError) as err:
        decode(path)
    assert err.value.code == code


def test_missing_file_and_missing_ffmpeg(tmp_path, monkeypatch):
    with pytest.raises(InputError) as err:
        decode(tmp_path / "nope.wav")
    assert err.value.code == "audio-missing"
    path = tmp_path / "a.m4a"
    path.write_bytes(b"x")

    def missing(tool):
        raise DependencyError("ffmpeg-missing", "no")

    monkeypatch.setattr(ffmpeg, "find", missing)
    with pytest.raises(DependencyError):
        decode(path)


def test_slice_is_exact_and_pads_outside_the_media():
    pcm = np.repeat(np.arange(4800, dtype=np.int16)[:, None], 2, axis=1)
    audio = Audio(pcm, "wav")
    part = audio.slice_ms(50, 150)
    assert len(part) == 4800
    assert part[0, 0] == 2400
    assert part[2399, 0] == 4799
    assert not part[2400:].any()


def test_silence_is_zero_and_a_tone_lights_only_its_own_band():
    audio = Audio((np.repeat(tones(2.0, [(1.0, 1.0, 1000)])[:, None], 2, 1) * 32767).astype(np.int16), "wav")
    a = analyze(audio)
    assert not a.levels[:55].any()
    row = a.levels[90]
    centres = np.geomspace(analysis.LOW_HZ, analysis.HIGH_HZ, BANDS + 1)
    peak = int(row.argmax())
    assert centres[peak - 1] <= 1000 <= centres[peak + 2]
    assert row[peak] > 180
    assert (row > 128).sum() <= 8
    assert not a.bands_at(500, 12).any()
    assert a.bands_at(1500, 12).max() > 0.7
    assert not a.bands_at(-10, 12).any()
    assert not a.bands_at(99_999, 12).any()


def test_peaks_follow_the_signal_and_clips_share_the_grid():
    audio = Audio((np.repeat(tones(1.0, [(0.5, 0.1, 500)])[:, None], 2, 1) * 32767).astype(np.int16), "wav")
    a = analyze(audio)
    loud = np.flatnonzero(a.peaks[:, 1] > 8000)
    assert (loud[0], loud[-1]) == (50, 59)
    assert np.array_equal(analyze(audio).levels, a.levels)


def test_cache_is_keyed_by_content_and_survives_corruption(monkeypatch):
    audio = Audio((np.repeat(tones(0.5, [(0.1, 0.2, 700)])[:, None], 2, 1) * 32767).astype(np.int16), "wav")
    first = analyze_cached(audio, "a" * 64)
    calls = []
    real = analysis.analyze
    monkeypatch.setattr(analysis, "analyze", lambda x: calls.append(1) or real(x))
    assert np.array_equal(analyze_cached(audio, "a" * 64).levels, first.levels)
    assert calls == []
    analyze_cached(audio, "b" * 64)
    assert calls == [1]
    monkeypatch.setattr(analysis, "VERSION", 999)
    analyze_cached(audio, "a" * 64)
    assert calls == [1, 1]
    for p in (analysis.cache_dir() / "analysis").glob("*.npz"):
        p.write_bytes(b"PK\x03\x04 broken")
    assert np.array_equal(analyze_cached(audio, "a" * 64).levels, first.levels)
    assert clear_cache()[0] == 3
    assert clear_cache() == (0, 0)
