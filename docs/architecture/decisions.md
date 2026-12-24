# Decision register (ADRs)

Each entry says what was decided, why, and what would reopen it. Numbers 001 to 008 were proposed before any code existed; their state was updated on 2026-12-24.

## ADR-001 Python core: accepted
One language for terminal, editor and command line. Measured on the development computer, a 1080 x 1920 export runs faster than real time (see [measurements](../engineering/measurements.md)), so a rewrite has no case. **Reopen:** if common hardware cannot export in real time.

## ADR-002 State from absolute time: accepted
`evaluate(timeline, motion, t)` is a pure function. Seeking, repeating and exporting are the same call with another `t`, so no error can accumulate.

## ADR-003 Local files first: accepted
Everything works offline. The lyrics search is the only thing that uses the network, and only after a click or a command that says what is sent.

## ADR-004 Terminal first, then desktop: accepted, both shipped
Both use the same timeline, editing operations and player. A parity test compares the letters shown by the terminal and by the video at the same instants.

## ADR-005 FFmpeg for encoding: accepted
Run as a separate program with an argument list, never through a shell. See ADR-011 for distribution.

## ADR-006 Themes and projects are data: accepted
Strict decoding: unknown fields, out-of-range numbers and code of any kind are refused. The published [JSON schemas](../schemas/) come from the same definitions the program uses.

## ADR-007 No streaming services: accepted
Spotify's policy forbids synchronising its recordings with visual media (clause still present in the version effective 2027-01-07).

## ADR-008 Documentation before code: superseded
It applied to the bootstrap. Code, tests and documents now change together.

## ADR-009 Sound output: PortAudio through `sounddevice`
**Compared on 2026-12-24** by playing near-silent bursts and capturing what Windows actually output (`tools/spikes/audio_clock_probe.py`). All three played correctly. The difference is how well each one knows what is being heard.

| Candidate | Spread of the reported position (std) | Verdict |
|---|---|---|
| `sounddevice` with the DAC time of each block | about 1.3 ms | chosen |
| `miniaudio` device | about 1 ms, plus some 120 ms of buffering it does not report | rejected |
| Qt Multimedia | 20 to 28 ms | rejected |

**Limit:** the capture could not separate its own delay from the output's, so the delay between speaker and picture is unknown. The user can set it. **Reopen:** if exclusive or low-latency modes become necessary.

## ADR-010 Decoding: `miniaudio`, then FFmpeg
WAV, MP3, FLAC and OGG decode without FFmpeg; other formats use it when present. The song becomes one 48 kHz stereo buffer that the player, the visualizer and the export all read, which is why they agree. **Cost:** about 11 MB of memory per minute, with a limit of 90 minutes.

## ADR-011 FFmpeg is not bundled
The user installs it (`winget install Gyan.FFmpeg`). Common builds are GPL and contain patented codecs; distributing them would impose terms on LyriTTY before its own licence is chosen. `lyritty doctor` and the Studio explain what is missing. **Reopen:** with ADR-014.

## ADR-012 One painter: Qt
**Compared on 2026-12-24** (`tools/spikes/render_probe.py`). Pillow was about twice as fast in a naive test but drew empty boxes for Arabic, Japanese and emoji. Qt shapes every script and is needed for the editor anyway. The preview and the export call the same painter, and a test compares their pixels.

## ADR-013 Only Qt's essentials, unmodified
`PySide6-Essentials` under the LGPL-3.0, as separate library files. No QtMultimedia and no QtWebEngine. The Python package names the LGPL without including its text, so the build adds it to the notices.

## ADR-014 Project licence: open, needs the owner
No licence means nobody else may copy, change or redistribute LyriTTY. That is a valid state for a private repository. Options:

| Option | Effect |
|---|---|
| MIT or Apache-2.0 | Anyone may reuse it, also in closed products. Apache adds a patent grant |
| GPL-3.0 | Derived programs must stay open. Would allow bundling a GPL FFmpeg |
| Proprietary | Compatible with Qt's LGPL as built today |

The dependencies permit all three. Do not call the project open source until this is decided.

## ADR-015 Rounding time
Times are whole milliseconds, and a line is active from its start up to, but not including, its end. Frame `n` shows `start + floor(n * 1000 / fps)` computed with exact fractions. A line therefore appears on the first frame at or after its time, never earlier, and at most one frame late.

## ADR-016 Word times never pretend
Every line records where its word times came from: file, hand or estimate. Without word times the whole line is highlighted. Estimates are opt-in and labelled wherever they appear.

## ADR-017 Overlay on this computer only
The OBS overlay listens on `127.0.0.1`, checks the `Host` header and serves two fixed addresses. Nothing outside the computer can read it, and it has no control functions.

## ADR-018 Portable folder first
PyInstaller, one folder, no single-file mode (slow start and more antivirus alarms), no UPX. A small script installs it for one user without administrator rights. **Reopen:** signed installer when a public release is authorised (G-09, G-10).
