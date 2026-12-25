<div align="center">

<img src="docs/media/icon.png" width="72" alt="">

# LyriTTY

**Lyrics that type themselves in time with the music.**<br>
In your terminal, in a desktop editor, and in vertical videos ready to post.

**[Try it in your browser](https://soturine.github.io/LyriTTY/)** &nbsp;|&nbsp; [Download](https://github.com/Soturine/LyriTTY/releases) &nbsp;|&nbsp; [User guide](docs/guide/user-guide.md) &nbsp;|&nbsp; [How it is built](#how-it-is-built) &nbsp;|&nbsp; [Changelog](CHANGELOG.md) &nbsp;|&nbsp; [Português](README.pt-BR.md)

<img src="docs/media/studio.gif" width="900" alt="The Studio playing: the current line types itself in the vertical preview while the playhead crosses the waveform, and the look changes from neon to a printed page, an amber screen and a paper tape">

</div>

## What it is

LyriTTY takes a song you have and its lyrics, and shows each line at the moment it is sung, letter by letter, like someone typing in a terminal. You choose the look, mark the part you want, and either film the screen or export a finished video.

It is a Windows program written in Python. It runs on your computer, without an account, a watermark or uploads.

## What it is for

- **Posting a chorus.** Make a 9:16 clip for Reels, Shorts or TikTok from a song you may use.
- **Releasing your own music.** Turn one song into a set of lyric clips in different looks, in one go.
- **Filming your desk.** Play the lyrics in the VS Code terminal, next to your code, and record it with a phone.
- **Streaming.** Show synchronized lyrics in OBS.
- **Singing along.** Play a song in the terminal, karaoke style.

<img src="docs/media/vscode-terminal.gif" width="800" alt="VS Code with a Python file open; in the terminal panel below, the lyrics type themselves in large letters">

*`lyritty film --demo --theme code-desk --big` in the VS Code terminal.*

## What it does

<table>
<tr>
<td width="270" valign="top"><img src="docs/media/vertical.gif" width="250" alt="An exported vertical video in the Classic Terminal look, with the lyrics typing after a green prompt and bars that follow the sound"></td>
<td valign="top">

**Times lyrics by ear.** Press Enter as each line starts and W for each word. Then drag lines over the waveform to adjust them. Everything can be undone.

**Reads what you have.** MP3, WAV, FLAC and OGG; other audio through FFmpeg. LRC, word-timed LRC, SRT, WebVTT, ASS and plain text.

**Exports finished videos.** Vertical, square, wide or your own size, in MP4, WebM, GIF, PNG frames or with a transparent background. With or without sound.

**Makes many clips at once.** Save several excerpts of a song and export them all, each with its own look.

**Films well.** Film Mode shows only the lyrics, counts down, and repeats the excerpt until you have a good take.

**Teaches you.** A tutorial inside the Studio follows your first video step by step.

**Works from scripts.** Every step has a command, stable exit codes and `--json`.

**Speaks** English and Brazilian Portuguese. Works from the keyboard, with a high-contrast mode and reduced motion.

</td>
</tr>
</table>

Ten looks come with it, and all of them can be edited, saved and shared as a file:

<img src="docs/media/themes.png" alt="The ten themes: Classic Terminal, Neon Typewriter, Minimal Karaoke, Amber CRT, High Contrast, Retro DOS, Paper Tape, Cold Boot, Code Desk and Late Edition">

## Start

**In the browser.** The [web page](https://soturine.github.io/LyriTTY/) makes a simple lyric video from your own song: load it, tap along, choose a look and save an MP4. The song and the lyrics stay on your computer. It makes videos in Chrome, Edge and Firefox on a computer; Safari and phones have not been tried. The Windows program does more.

**Without Python.** Download the portable zip from [Releases](https://github.com/Soturine/LyriTTY/releases), unpack it and open `LyriTTY Studio.exe`. Windows may warn that the program is not signed. Exporting video also needs FFmpeg:

```powershell
winget install Gyan.FFmpeg
```

**From the source**, with Python 3.12 or newer:

```powershell
git clone https://github.com/Soturine/LyriTTY
cd LyriTTY
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[studio]"
lyritty doctor
```

`doctor` says what works on your computer and how to fix what does not.

| To do this | Run |
|---|---|
| Open the editor | `lyritty studio` |
| See it now, without a song | `lyritty film --demo` |
| Play a song (finds `song.lrc` next to it) | `lyritty play song.mp3` |
| Repeat a chorus in large letters, to film it | `lyritty film song.mp3 --start 0:42 --end 0:57 --big` |
| Export that chorus as a vertical video | `lyritty render song.mp3 --start 0:42 --end 0:57 -o clip.mp4` |
| Time plain text by tapping | `lyritty sync song.mp3 --lyrics words.txt` |

The [user guide](docs/guide/user-guide.md) covers filming with a phone, VS Code, clips, OBS and what to do when something fails.

## How it is built

The terminal, the Studio and the exported video never decide by themselves what to show. They ask one function: *at this millisecond, what is on screen?* It depends only on the lyrics, the theme and the time, so all three agree, and an exported frame can be tested.

```mermaid
flowchart LR
  A[Song] --> D[Decoder] --> P[Player clock]
  L[Lyrics file or tapping] --> T[Timeline in ms]
  T --> E{{"evaluate(timeline, motion, t)"}}
  P -- t while playing --> E
  F[Frame number / fps] -- t while exporting --> E
  E --> TUI[Terminal]
  E --> Q[One Qt painter]
  Q --> S[Studio preview]
  Q --> V[FFmpeg] --> M[Video]
```

Some of the problems behind it:

| Problem | What LyriTTY does | Code |
|---|---|---|
| Sound cards play late, so a plain timer drifts from what you hear | Reads the position from what the device was told to play and when. If the device stalls, the lyrics wait | [player.py](src/lyritty/audio/player.py) |
| The video must match the preview | The same painter draws both, and a test compares the pixels | [painter.py](src/lyritty/render/painter.py) |
| "Typing" accents, emoji or Arabic by code point breaks letters | Works on whole graphemes and on shaped text | [evaluator.py](src/lyritty/motion/evaluator.py) |
| A crash or a full disk while saving | Writes aside and swaps at once. Unsaved work is offered again | [files.py](src/lyritty/storage/files.py) |
| Projects and lyrics received from others are not trusted | Strict decoding with size limits. No code, no shell, and no path may leave a bundle | [codec.py](src/lyritty/domain/codec.py) |
| A failed export must not look finished | Checks the finished file with ffprobe before it gets its final name | [pipeline.py](src/lyritty/render/pipeline.py) |

**Measured** on one laptop (Ryzen 5 7535HS, no video card encoder): 1080×1920 exports at 47 to 75 frames per second, and the player clock stays within 6 ms of a straight line. In the exported file, the sound is within 5 ms of its place and the line is on the exact frame. [Methods and limits](docs/engineering/measurements.md).

**Tested** by more than 600 automated tests: unit, terminal, Studio, and real FFmpeg exports read back frame by frame. Another tool breaks the rules on purpose, one at a time, to check that some test notices.

Python 3.12, Qt (PySide6), Textual, NumPy, miniaudio, PortAudio and FFmpeg. The reasons for each are in the [decisions](docs/architecture/decisions.md).

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[studio]" --group dev --group package
python scripts/verify.py quick      # style, types, unit tests
python scripts/verify.py full       # plus terminal, Studio and FFmpeg tests: about a minute
```

| To read about | Go to |
|---|---|
| Structure and time | [System design](docs/architecture/system-design.md), [timeline and rendering](docs/architecture/timeline-and-rendering.md) |
| Files, commands, exit codes | [Contracts](docs/architecture/data-and-cli-contracts.md) |
| Requirements and the test for each | [Traceability](docs/engineering/traceability.md) |
| Rights, security, privacy | [Risks](docs/engineering/risks-and-compliance.md) |
| Similar programs | [Comparison](docs/research/competitive-landscape.md) |

## State

Version 0.6.0rc2 is a release candidate, used and tested on Windows 10. Its tests also pass on Linux, in a container without a window or sound. It has not been tried on a computer that never had Python, on Windows 11, on a Linux desktop or on macOS, nor with outside users. It does not find word times by listening: they come from the file, from tapping, or from an estimate that is labelled as one. The full list is in the [gap register](docs/engineering/gaps.md).

## Your rights and your privacy

Having a song or finding its lyrics gives you no right to publish them. Make sure you have permission before posting. LyriTTY does not download music and does not work with streaming services. Everything shown on this page uses lyrics written for this project and a generated test noise.

There is no telemetry. Only the lyrics search uses the internet, when you ask for it: it sends the title, the artist and the contact you set to [lrclib.net](https://lrclib.net/docs). Without a contact it sends nothing.

## Licence

[Apache License 2.0](LICENSE). Copyright 2026 Soturine. Qt, Textual and the other components keep their own licences, listed in the `THIRD_PARTY_NOTICES.txt` of each build.
