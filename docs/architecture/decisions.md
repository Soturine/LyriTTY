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
The user installs it (`winget install Gyan.FFmpeg`). Common builds are GPL and contain patented codecs; distributing them would put GPL terms on the download, next to an Apache-2.0 program. `lyritty doctor` and the Studio explain what is missing.

## ADR-012 One painter: Qt
**Compared on 2026-12-24** (`tools/spikes/render_probe.py`). Pillow was about twice as fast in a naive test but drew empty boxes for Arabic, Japanese and emoji. Qt shapes every script and is needed for the editor anyway. The preview and the export call the same painter, and a test compares their pixels.

## ADR-013 Only Qt's essentials, unmodified
`PySide6-Essentials` under the LGPL-3.0, as separate library files. No QtMultimedia and no QtWebEngine. The Python package names the LGPL without including its text, so the build adds it to the notices.

## ADR-014 Licence: Apache-2.0
**Decided by the owner on 2026-12-24.** Anyone may use, change and redistribute LyriTTY, also in closed products, and contributors grant a patent licence. MIT has no patent grant; GPL-3.0 would have made derived programs stay open. The text in `LICENSE` is the unmodified official one, `NOTICE` names the copyright holder, and both go into every package. Dependencies keep their own licences: Qt under the LGPL-3.0 as separate files (ADR-013), FFmpeg outside the package (ADR-011).

## ADR-015 Rounding time
Times are whole milliseconds, and a line is active from its start up to, but not including, its end. Frame `n` shows `start + floor(n * 1000 / fps)` computed with exact fractions. A line therefore appears on the first frame at or after its time, never earlier, and at most one frame late.

## ADR-016 Word times never pretend
Every line records where its word times came from: file, hand or estimate. Without word times the whole line is highlighted. Estimates are opt-in and labelled wherever they appear.

## ADR-017 Overlay on this computer only
The OBS overlay listens on `127.0.0.1`, checks the `Host` header and serves two fixed addresses. Nothing outside the computer can read it, and it has no control functions.

## ADR-018 Portable folder first
PyInstaller, one folder, no single-file mode (slow start and more antivirus alarms), no UPX. A small script installs it for one user without administrator rights. **Reopen:** signed installer when a public release is authorised (G-09, G-10).

## ADR-019 The Studio's own colours stay out of the piece
**Decided on 2026-12-24.** The frame of the Studio is graphite with one mint accent for actions and state. The colours of the open theme appear only on the piece itself: the preview, the current line and the lines on the tape. Before, the accent of the theme coloured the whole window, so buttons changed meaning with every song. The look is one stylesheet over Qt's Fusion style with icons drawn in code, which adds no dependency and no font. **Rejected:** a web interface (a browser engine of 100 MB or more, and a second painter), a ready-made theme package.

## ADR-020 Interface motion
Motion only shows what changed: a dissolve between two states, a card that plays while you point at it. The new state is active at once, and the picture catches up in at most 160 ms. It is off with reduced motion, and when Windows has animations off. Nothing moves in the Studio while nothing plays.

## ADR-021 Filming in a terminal
`lyritty film` is a separate command, not only a mode inside the player, because it is started from a VS Code task or a shell with a phone already in the hand. It draws in the alternate screen and restores the terminal on every way out. LyriTTY installs no VS Code extension and changes no settings: tasks are a file the user copies, start the program without a shell, and wait for VS Code's own trust question. Large letters are half blocks drawn for this project, since a terminal program cannot change the size of the font. **Reopen:** an extension, if people ask for more than starting it.

## ADR-022 A project may name a song anywhere; a package may not
A project file (`.lyritty.json`) may point to audio and pictures by absolute path, because the user's own songs are rarely next to it. A project received from someone can therefore name a file on this computer. LyriTTY only reads it as audio or picture, shows an error if it is not one, never follows a path to another computer (Windows would offer it the user's sign-in), and refuses to pack anything that is not. A package (`.lyritty`) is treated as untrusted: it may only refer to what it carries, and it is checked in full and unpacked aside before anything appears.

## ADR-023 The web page is plain files, with a second engine under test
**Decided on 2026-12-24.** The page shows the program and also makes a simple lyric video from the visitor's own song. It is HTML, CSS and JavaScript without a framework, a build chain or a server, so it can be published anywhere. Songs and lyrics stay in the browser: the page's own policy forbids every connection, and a test looks for network calls in the code.

The Python engine cannot run in a page without a download of many megabytes, so the rules for reading lyrics and for what is on screen exist a second time in `web/engine.js`. That is a cost. It is contained by a test that runs both on the same random lyrics, in every theme, and compares the answers. The themes and the example are written from the program when the page is built.

**Video:** recording the canvas while it plays was tried first and dropped. On this computer the line came out 1.5 s after the sound, with frames missing. The page now draws each frame for its exact time, encodes it with the browser's own encoders (WebCodecs) and writes the MP4 itself. With a click and a line both at 1.000 s, both were at 1.000 s in the file, with 120 of 120 frames; a second film, made while the tab was hidden, had both at 2.000 s and 180 of 180. Finished pieces are handed to the browser every half second, so memory does not grow with the length of the video ([measurements](../engineering/measurements.md#web-page)). **Limit:** browsers without those encoders can do everything except the video, and say so. Firefox has no AAC encoder, so its sound is Opus, and the page warns about it. **Reopen:** if the two engines start to differ often, generate one from the other.

## ADR-024 Nothing is written that could not be read again
**Decided on 2026-12-24**, after the check of rc1 found projects that saved but did not open, and packages that left half a project behind.
- A project is read back in memory before it replaces the old one. The limits live next to the data they limit, and the editor refuses an edit that would go over one.
- Files are written beside their place, flushed to the disk, then renamed. The backup follows the same rule.
- A package is unpacked in a hidden folder on the same disk. The project file is placed last, so a folder that has one is complete.

**Limit:** if the program is killed halfway, the hidden folder can remain, and for an instant `media` without a project. A power cut was not tried. **Cost:** preparing a project of 5,000 lines takes 0.35 s, once per save.

## ADR-025 The web page follows `main` by itself
**Proposed on 2026-12-25; it takes effect when the owner merges it.** Until then, somebody had to remember to publish the page, and it kept defects that `main` had already corrected. A workflow now publishes it when something it is made of changes.

GitHub does not charge for standard machines in public repositories ([billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). If the repository becomes private, the runs use the monthly allowance. The part that installs packages can only read; the part that writes to `gh-pages` runs no code of the project. The actions are pinned to exact commits. The page is built on Windows because its pictures use Windows fonts.

**Limit:** the workflow opens no browser, so a mistake that only a browser shows can still be published. **Not included:** tags, releases and checks on pull requests. **Reopen:** if a broken page is ever published, run the browser check in the workflow too.
