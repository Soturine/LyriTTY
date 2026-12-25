# Measurements

One computer, 2026-12-24: Windows 10 (19045), Ryzen 5 7535HS (12 threads), 32 GB, Python 3.12.6, FFmpeg 8.0.1, software encoder (libx264). Code at `400c345`. These numbers describe that computer, not a promise for others.

Repeat them with `python tools/bench.py --device -o result.json`. Without `--device` no sound is played.

## Software

| What | Result | How |
|---|---|---|
| Open lyrics with 5,000 lines | 133 ms | one run |
| Find what to show at a random time, 5,000 lines | p50 0.02 ms, p95 0.08 ms, max 4.9 ms | 2,000 random times |
| Analyse 4 minutes of audio for the waveform and visualizer | 2.0 s | one run |
| Memory for 4 minutes of decoded audio | 44 MB | size of the arrays |
| Paint one 1080×1920 frame | p50 12–14 ms, p95 19–24 ms, max 42 ms | 60 frames in each of three themes |
| Prepare one 120×40 terminal frame | p50 0.5 ms, p95 1.8 ms | 300 frames |
| Export 8 s at 1080×1920, 30 fps | 5.0–5.1 s, about 47 frames/s | two themes |
| Highest memory use of the whole run | 285 MB | process peak |

The same measurements on 0.6.0rc1, the same day, with less running beside them: export 66 to 75 frames/s, painting a frame p50 11–12 ms and p95 15–19 ms, a terminal frame p50 0.4 ms and p95 0.7 ms, analysis 1.8 s, memory peak 284 MB. The painter did not change, so the difference shows how much one run can vary. The Studio's preview takes p50 2 ms and p95 under 3 ms per frame, and its tape p50 under 3 ms and p95 3.5 ms.

## Sound device

Realtek speakers, through PortAudio.

| What | Result | How |
|---|---|---|
| From play to the first sound leaving the program's clock | 425 ms | one run, first play after start; 971 ms before the library was loaded ahead of time |
| Clock compared with a straight line | standard deviation 1.7 ms, p95 3.2 ms, max 5.6 ms | 2,000 readings; it never went backwards |
| Movement while paused | 0 ms | |
| Position after a seek | reports the new place in under 0.1 ms | 6 seeks; this is the reported position, not when the new sound is heard |

## Sound and picture in exported files

A test exports a line and a tone that start together, then reads both back from the file with FFmpeg. The line appears on the exact expected frame and the tone within 5 ms of its place (`tests/system/test_render.py`).

## Web page

`node tools/check_browsers.mjs` uses the page as a visitor would and decodes the finished videos with FFmpeg. The song has a beep at 1 s and at 3 s, and a line of lyrics at the same moments. Each video lasts 6 s.

| Browser | Video | Frames | Line | Beep |
|---|---|---|---|---|
| Chrome 159, Edge 159 (Windows) | H.264 + AAC | 180 of 180 | 1.000 and 3.000 s | within 0.1 ms |
| Firefox 162 (Windows, and Linux in a container) | H.264 + Opus | 180 of 180 | 1.000 and 3.000 s | within 0.1 ms |
| WebKit 27.2 (Linux in a container) | H.264 + AAC | 180 of 180 | 1.000 and 3.000 s | within 0.1 ms |

WebKit is the engine of Safari, but this is not Safari: codecs and sound come from the system. Playwright's WebKit for Windows has no sound at all, and the page says so.

Memory and time in Chrome for a 1080×1920 video, all processes of the browser added up. The first version of the page made a message channel for every frame, which the browser did not take back.

| Length | Time | Highest memory | Same, first version | File |
|---|---|---|---|---|
| 15 s | 9 s | 1.0 GB | 1.1 GB | 0.9 MB |
| 100 s | 51 s | 1.0 GB | 2.0 GB | 12.5 MB |
| 3 min | 85 s | 1.1 GB | 1.9 GB | 24.5 MB |
| 5 min | 146 s | 1.1 GB | 3.1 GB | 42.8 MB |

One run each. About half is what the browser already used before the export; most of the rest is its encoder.

## Not measured

- **NOT_MEASURED:** delay between the speaker and the screen as a person perceives it. It needs a microphone and a light sensor, or a high-speed camera. The clock uses the delay that the sound driver reports, and Bluetooth devices often report it wrongly. The `latency_ms` setting corrects it by ear.
- **NOT_MEASURED:** other computers, macOS, Linux on a real computer, hardware encoders, and sessions of many hours.
