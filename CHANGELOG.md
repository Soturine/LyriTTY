# Changelog

What changed for the people who use LyriTTY. Versions follow [Semantic Versioning](https://semver.org); before 1.0, a minor version may change files or commands, and says so here.

## Not released yet

### New
- **A web page that also works as a small editor.** Load a song, write or open the lyrics, mark the time, choose one of the ten looks and save an MP4, all inside the browser. Nothing is uploaded. It is at [soturine.github.io/LyriTTY](https://soturine.github.io/LyriTTY/).

## 0.6.0rc1 (2026-12-24)

The first version with a download. It is a release candidate: it has only been tried on the computer where it was made.

### New
- **`lyritty film`**, a clean terminal with only the lyrics, made to be recorded, also inside VS Code. Without a file it asks for the song, the look and the excerpt, and shows the command to repeat it.
- **Large letters** in the terminal (`--big`, or G while playing), readable from across the desk.
- **Countdown, lead-in, repeat or one pass** for each take. R starts another.
- **VS Code tasks** ready to copy, in `examples/vscode`.
- **A tutorial inside the Studio** that follows your first video step by step.
- **A theme gallery** where every look plays with the words of your own song, and two new looks: Code Desk and Late Edition.
- **Snapping on the tape** (S), a view with only the video (F), zoom from the keyboard, and a high-contrast mode.
- **A picture of the real video** in the export window, with the rarely used options out of the way.

### Changed
- The Studio has a new design around the video. It says whether your work is saved and remembers how you left the window.
- Filming without repeat now stops at the end of the excerpt.
- **The lyrics search sends nothing until you set a contact** (Settings, or `LYRITTY_CONTACT`), because lrclib.net asks programs to identify who is searching.
- LyriTTY is now under the Apache License 2.0.

### Fixed
- Saving a project in another folder no longer loses the song and the background, even after undo.
- Pausing no longer jumps ahead by the delay of the sound device, and resuming neither skips nor repeats sound.
- A project package that is damaged or unsafe leaves nothing behind when it is refused.
- A project received from someone can no longer make Windows contact another computer through a disguised network path.
- Text inside a project received from someone can no longer send commands to the terminal.
- Panels are no longer cut off in small windows, or in Portuguese.
- Terminals with 16 colours show the words clearly in every look.

### Known limits
- The program is not signed, so Windows may warn before it opens.
- Not tried on a computer without Python, on Windows 11, Linux or macOS.
- Word times come from the file, from tapping or from a labelled estimate. LyriTTY does not find them by listening.

## 0.5.0 (2026-12-24, internal, never published)

The first complete version: terminal player, Studio, verified video export, clip queue, themes as files, LRC, SRT, WebVTT, ASS and text, OBS page, projects with autosave and recovery, English and Brazilian Portuguese.
