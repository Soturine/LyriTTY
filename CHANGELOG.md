# Changelog

What changed for the people who use LyriTTY. Versions follow [Semantic Versioning](https://semver.org); before 1.0, a minor version may change files or commands, and says so here.

## 0.6.0rc2 (not released yet)

The second release candidate: it corrects what a complete check of the first one found. If you use rc1, this one is worth changing to, because some of the defects could lose work.

### New
- **A web page that also works as a small editor.** Load a song, write or open the lyrics, mark the time, choose one of the ten looks and save an MP4, all inside the browser. Nothing is uploaded. It is at [soturine.github.io/LyriTTY](https://soturine.github.io/LyriTTY/). It makes correct videos in Chrome, Edge and Firefox.
- Python 3.13 and 3.14 also work.
- On Linux, `lyritty doctor` says which sound library to install when it is missing.

### Changed
- **Reduced motion now stops everything that moves**, the bars of the visualizer too. Before, they kept moving in the preview, in the terminal and in the videos.
- The program refuses an edit that a project file cannot hold, such as a line of more than 2,000 characters or mark number 501, and says why.

### Fixed
Projects and files:
- Some projects could be saved but never opened again: with a very long line, more than 500 marks, too much information in the lyrics file, or an offset over ten minutes.
- Opening a project package on a full disk, or closing LyriTTY in the middle, could leave half a project and block the next try.
- A full disk could destroy the backup copy of a project.
- Exporting a sequence of pictures over an old one could lose the old one when the new one failed.
- On Windows, a finished video could be thrown away because an antivirus was still reading it. LyriTTY now waits a moment and tries again.
- A full or protected disk now gives a clear message when packing a project or saving a picture.

Lyrics:
- Lines after 100 minutes were in the wrong order when saved as LRC.
- In ASS karaoke, words slipped more with each one, 0.3 s after 60 words, and the second line, often a translation, was lost.
- Lines copied from Word stayed glued together.
- A line with one damaged word time showed the tags as text. It now keeps the time of the line and tells you.

Web page:
- In Firefox, the video lost its last frame.
- Long videos used more and more memory: 3.1 GB for 5 minutes, now 1.1 GB. They are also ready sooner.
- The page now explains what a browser cannot do, continues without sound when there is no sound device, and asks before you close it during a video.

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
