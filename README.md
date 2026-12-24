# LyriTTY

Lyrics that appear in time with the music: in the terminal, in a desktop editor, and in vertical videos ready to post. Everything runs on your computer.

![The Studio with the example lyrics and a test tone](docs/images/studio.png)

> **State on 2026-12-24:** version 0.5.0.dev0 works on Windows and passes its own checks on the development computer. There has been no public release, no test on a clean computer and no test with outside users. What is missing, and why, is in the [gap register](docs/engineering/gaps.md).

[Guia em português](docs/pt-BR/guia.md)

## What it does

- **Plays** MP3, WAV, FLAC and OGG with synchronized lyrics. Reads LRC, word-timed LRC, SRT, WebVTT, ASS and plain text.
- **Times lyrics by ear.** Play the song and press Enter as each line starts; press W for each word. Everything can be undone.
- **Edits on a tape.** Drag lines over the waveform, split and join them, mark excerpts, add translations.
- **Shows it your way.** Eight themes, from phosphor terminal to clean karaoke, all editable. The visualizer follows the real sound.
- **Films well.** Film Mode fills the screen with the lyrics only, after a countdown, so you can record it with a phone.
- **Exports** vertical, square, landscape or custom sizes as MP4, WebM, GIF, PNG frames or transparent video, with or without sound and with no watermark. A queue exports many clips at once.
- **Works for scripts too.** Every step has a command, stable exit codes and `--json`.

## Start

You need Windows 10 (Windows 11 has not been tried), Python 3.12 or newer, and FFmpeg for exporting video.

```powershell
winget install Gyan.FFmpeg
git clone https://github.com/Soturine/LyriTTY
cd LyriTTY
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[studio]"
.venv\Scripts\lyritty doctor
```

`doctor` says what works on your computer and how to fix what does not. Then:

```powershell
.venv\Scripts\lyritty studio                       # the desktop editor
.venv\Scripts\lyritty play song.mp3                # the terminal player; finds song.lrc by itself
.venv\Scripts\lyritty sync song.mp3 --lyrics words.txt
.venv\Scripts\lyritty render song.mp3 --start 0:42 --end 0:57 -o clip.mp4
```

A version that needs no Python can be built with `python scripts/verify.py release`. It lands in `dist/`.

The [user guide](docs/guide/user-guide.md) covers filming with a phone, short clips, OBS and what to do when something fails.

## Your rights and your privacy

Finding a song or its lyrics gives you no right to publish them. Make sure you have permission before posting.

LyriTTY has no account, no telemetry and no uploads. The one feature that uses the internet is the lyrics search, which sends the title and artist to [lrclib.net](https://lrclib.net/docs) when you ask it to. LyriTTY does not download music and does not work with streaming services.

## For developers

```powershell
.venv\Scripts\python -m pip install --upgrade pip   # the next line needs 25.1 or newer
.venv\Scripts\python -m pip install -e ".[studio]" --group dev --group package
.venv\Scripts\python scripts/verify.py quick       # style, types, unit tests
.venv\Scripts\python scripts/verify.py full        # plus terminal, Studio and real FFmpeg tests
```

| Topic | Document |
|---|---|
| What it must do | [Requirements](docs/product/requirements.md), [roadmap](docs/product/roadmap.md), [capabilities](docs/product/capability-catalog.md) |
| How it is built | [System design](docs/architecture/system-design.md), [time and rendering](docs/architecture/timeline-and-rendering.md), [decisions](docs/architecture/decisions.md) |
| Files and commands | [Contracts](docs/architecture/data-and-cli-contracts.md), [schemas](docs/schemas/) |
| How it was checked | [Requirement to test table](docs/engineering/traceability.md), [measurements](docs/engineering/measurements.md), [execution ledger](docs/engineering/execution-ledger.md) |
| Risks | [Rights, security, privacy](docs/engineering/risks-and-compliance.md) |
| Other tools | [Comparison](docs/research/competitive-landscape.md), [sources](docs/research/sources.md) |
| Working on it with an agent | [AGENTS.md](AGENTS.md) |

No licence has been chosen yet, so the code may not be reused without permission. Third-party notices are generated with each build.
