"""FR-001, FR-005, NFR-003. The device is driven by hand; expected positions are arithmetic on time and latency."""

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from lyritty.audio.output import silence
from lyritty.audio.player import Player
from tests.helpers.clock import RATE, ManualDevice

LAT = 20  # ms, ManualDevice default


def ramp(seconds: float) -> np.ndarray:
    """Every frame carries its own index, so what was played identifies itself."""
    n = np.arange(int(seconds * RATE), dtype=np.int64)
    return np.stack([n % 30_000, n // 30_000], axis=1).astype(np.int16)


def decode(block: np.ndarray) -> np.ndarray:
    return block[:, 1].astype(np.int64) * 30_000 + block[:, 0]


def make(seconds=10.0, **kw):
    d = ManualDevice(**kw)
    return Player(ramp(seconds), d, d.clock), d


def test_position_is_what_is_heard_not_what_was_queued():
    p, d = make()
    assert (p.state, p.position_ms()) == ("stopped", 0)
    p.play()
    d.run(10)
    assert p.position_ms() == 0  # queued, not audible yet
    d.run(990)
    assert p.position_ms() == pytest.approx(1000 - LAT, abs=1)


def test_position_moves_between_blocks_and_freezes_when_the_device_stalls():
    p, d = make(block=4800)
    p.play()
    d.run(200)
    a = p.position_ms()
    d.now += 0.030
    assert p.position_ms() == pytest.approx(a + 30, abs=1)
    d.stalled = True
    d.run(5000)
    assert p.position_ms() == 300  # three 100 ms blocks were handed out, not one more


@pytest.mark.parametrize("sign", ["says so", "goes quiet"])
def test_a_device_that_disappears_pauses_there_and_play_opens_the_next_one(sign):
    p, d = make()
    p.play()
    d.run(1000)
    assert not p.paused_by_lost_device()
    d.stalled = True
    d.run(300)
    assert not p.paused_by_lost_device()  # a hiccup is not a lost device
    if sign == "says so":
        d.alive = False
    else:
        d.run(1300)
    assert p.paused_by_lost_device()
    assert not p.paused_by_lost_device()  # told once
    assert p.state == "paused"
    at = p.position_ms()
    assert at == pytest.approx(1000, abs=11)  # all that was handed out, and nothing after
    d.alive, d.stalled = True, False
    p.play()
    assert (d.starts, p.state) == (2, "playing")
    d.run(500)
    assert p.position_ms() == pytest.approx(at + 500 - LAT, abs=11)


def test_a_long_pause_or_a_finished_song_is_not_a_lost_device():
    p, d = make(seconds=1)
    p.play()
    d.run(300)
    p.pause()
    d.run(10_000)
    assert not p.paused_by_lost_device()
    p.play()
    d.run(5000)
    assert p.state == "ended"
    assert not p.paused_by_lost_device()
    p.play()
    assert d.starts == 1


def test_pause_holds_and_resume_continues_without_losing_or_repeating_audio():
    p, d = make()
    p.play()
    d.run(1000)
    p.pause()
    d.run(500)
    held = p.position_ms()
    d.run(5000)
    assert p.position_ms() == held
    p.play()
    d.run(1000)
    assert p.position_ms() == pytest.approx(held + 1000 - LAT, abs=11)
    played = np.concatenate([decode(b) for b in d.heard])
    body = played[played > RATE // 100]  # skip the silent pause and the 5 ms ramp at the very start
    steps = np.diff(body)
    assert np.count_nonzero(steps != 1) <= RATE // 200 + 1  # only the resume ramp differs


def test_seek_is_immediate_and_stale_blocks_never_win():
    p, d = make()
    p.play()
    d.run(3000)
    p.seek(8000)
    assert p.position_ms() == 8000
    d.run(5)
    assert 8000 <= p.position_ms() < 8010
    for target in (500, 9000, 100, 4000):
        p.seek(target)
        assert p.position_ms() == target
    d.run(100)
    assert p.position_ms() == pytest.approx(4000 + 100 - LAT, abs=11)
    assert decode(d.heard[-1])[-1] >= 4 * RATE


def test_seek_clamps_and_works_while_paused_or_stopped():
    p, _ = make(2.0)
    p.seek(-500)
    assert p.position_ms() == 0
    p.seek(99_999)
    assert p.position_ms() == 2000
    p.stop()
    assert p.position_ms() == 0


def test_end_is_reported_when_the_last_sound_is_heard_and_play_restarts():
    p, d = make(1.0)
    p.play()
    d.run(1000)
    assert p.state == "playing"  # the last 20 ms are still in the device
    d.run(40)
    assert p.state == "ended"
    assert p.position_ms() == 1000
    p.play()
    d.run(200)
    assert p.state == "playing"
    assert p.position_ms() == pytest.approx(200 - LAT, abs=11)


def test_seek_back_after_the_end_plays_again():
    p, d = make(1.0)
    p.play()
    d.run(1200)
    p.seek(500)
    d.run(100)
    assert p.state == "playing"
    assert p.position_ms() == pytest.approx(580, abs=11)


def test_loop_wraps_sample_exactly():
    p, d = make()
    p.set_loop(1000, 1500)
    p.seek(1000)
    p.play()
    d.run(1300)
    played = np.concatenate([decode(b) for b in d.heard])[RATE // 100 :]
    assert played.min() >= RATE
    assert played.max() == RATE * 3 // 2 - 1
    jumps = np.flatnonzero(np.diff(played) != 1)
    assert len(jumps) == 2
    assert np.diff(jumps) == [RATE // 2]
    assert p.position_ms() == pytest.approx(1000 + (1300 - LAT) % 500, abs=1)


def test_a_loop_only_catches_playback_that_is_before_its_end():
    p, d = make()
    p.set_loop(1000, 1500)
    p.seek(3000)
    p.play()
    d.run(500)
    assert p.position_ms() > 3400


def test_half_speed_moves_media_time_at_half_rate():
    p, d = make()
    p.set_speed(0.5)
    p.play()
    d.run(2000)
    assert p.position_ms() == pytest.approx((2000 - LAT) / 2, abs=1)


def test_volume_and_mute_ramp_instead_of_jumping():
    d = ManualDevice()
    p = Player(np.full((RATE, 2), 20_000, np.int16), d, d.clock)
    p.play()
    d.run(50)
    p.set_muted(True)
    d.run(50)
    out = np.concatenate(d.heard)[:, 0].astype(int)
    assert out.max() == 20_000
    assert out[-1] == 0
    assert np.abs(np.diff(out)).max() < 200
    p.set_muted(False)
    p.set_volume(0.5)
    d.run(50)
    assert np.concatenate(d.heard)[-1, 0] == 10_000


def test_user_latency_calibration_delays_the_reported_position():
    p, d = make()
    p.play()
    p.latency_ms = 150
    d.run(1000)
    assert p.position_ms() == pytest.approx(1000 - LAT - 150, abs=1)


def test_silence_is_free_and_has_the_right_length():
    s = silence(3_600_000)
    assert s.shape == (3600 * RATE, 2)
    assert s.strides[0] == 0


@settings(max_examples=60, deadline=None)
@given(
    st.lists(
        st.one_of(
            st.tuples(st.just("seek"), st.integers(-100, 6000)),
            st.tuples(st.just("run"), st.integers(0, 900)),
            st.tuples(st.just("pause"), st.just(0)),
            st.tuples(st.just("play"), st.just(0)),
        ),
        max_size=14,
    )
)
def test_any_command_sequence_matches_a_simple_model(commands):
    """Model: media time advances only while playing. The player may lag it by the latency plus one block."""
    p, d = make(5.0)
    model, playing, lag = 0.0, False, LAT + 11
    for name, value in commands:
        if name == "seek":
            p.seek(value)
            model = min(5000, max(0, value))
        elif name == "run":
            d.run(value)
            if playing:
                model += value
                if model >= 5000 + lag:
                    model, playing = 5000, False
        elif name == "pause":
            p.pause()
            playing = False
        elif model < 5000:
            p.play()
            playing = True
        else:
            return  # play at the end restarts; covered above
        slack = lag * (1 + sum(c[0] in ("pause", "play") for c in commands))
        assert min(5000, model) - slack <= p.position_ms() <= min(5000, model) + 11


def test_a_device_plugged_in_later_is_found_on_the_second_look(monkeypatch):
    """The first open fails with the old device list; after PortAudio looks again, it works."""
    import sys
    import types

    from lyritty.audio.output import SoundDeviceOutput
    from lyritty.errors import DependencyError

    log = []

    class PortAudioError(Exception):
        pass

    class Stream:
        latency, active, device = 0.01, True, 0

        def __init__(self, **kwargs):
            log.append("open")
            if not fake.present:
                raise PortAudioError("no device")

        def start(self):
            log.append("start")

        def close(self):
            pass

    def initialize():
        log.append("look")
        fake.present = fake.plugged

    fake = types.SimpleNamespace(
        present=False, plugged=True, PortAudioError=PortAudioError, OutputStream=Stream, _terminate=lambda: None,
        _initialize=initialize, query_hostapis=lambda: [], query_devices=lambda d: {"name": "Headset"},
    )  # fmt: skip
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    out = SoundDeviceOutput()
    out.start(lambda n, at: None)
    assert log == ["open", "look", "open", "start"]
    assert out.name == "Headset"
    fake.present = fake.plugged = False
    with pytest.raises(DependencyError) as err:
        SoundDeviceOutput().start(lambda n, at: None)
    assert err.value.code == "audio-device"
