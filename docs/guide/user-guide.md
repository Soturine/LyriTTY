# User guide

**Nothing installed yet?** The [web page](https://soturine.github.io/LyriTTY/) makes a simple video in Chrome, Edge or Firefox on a computer: open a song, write the lyrics, tap along, choose a look and save an MP4. The song and the lyrics are not uploaded. This guide is about the program, which does more; the [README](../../README.md#start) says how to install it.

## Your first video

1. Open the Studio and drop a song on it. If a lyrics file with the same name is next to the song, it opens too.
2. No lyrics yet? Use File, Paste lyrics. One line per verse.
3. Turn on **Tap along**, press Space to play, and press Enter as each line starts.
4. Play it back. Drag a line on the tape if it is early or late.
5. Choose a theme under Look.
6. Mark the excerpt: press I at the start and O at the end.
7. Press Export. LyriTTY says where the file is when it is done.

**Tutorial**, on the start page and in the Help menu, follows these steps inside the Studio and moves on as you finish each one.

To see the look without your own files, choose Open the example. It has lyrics only, no sound.

## Recording the screen with a phone

1. Mark the excerpt, then set the countdown and the shape under Piece. 9:16 leaves the same shape as a vertical video.
2. Press F11. The screen shows only the lyrics and starts after the countdown.
3. R starts a new take. Esc leaves.

Without the Studio, `lyritty film song.mp3` does the same in a terminal.

For a clean recording, turn the screen brightness down a little, lock focus and exposure on the phone, and dim the room lights. If you see moving bands, change the phone's frame rate. Exporting the video gives better quality; filming gives the look of a real screen.

## Lyrics in the VS Code terminal

![The lyrics typing in large letters in the VS Code terminal, under a Python file](../media/vscode-terminal.gif)

Open the terminal in VS Code (View, Terminal) and run:

```powershell
lyritty film --demo --big                                      # the example, without sound
lyritty film song.mp3 --start 0:42 --end 0:57 --theme code-desk --big
lyritty film                                                   # asks for everything
```

If VS Code does not find `lyritty`, write its full path: `.venv\Scripts\lyritty.exe` in the source folder, or `lyritty.exe` in the portable one.

| Key | |
|---|---|
| R | new take, with countdown |
| Space | pause, play |
| G | large or normal letters |
| T | next theme |
| P, I | progress line, title |
| Esc, Q | leave; the terminal comes back as it was |

| Option | |
|---|---|
| `--pre-roll 3` | hear three seconds before the excerpt |
| `--once` | stop at the end instead of repeating |
| `--countdown 5` | more time to get to the phone |
| `--layout full` | the shape of the video in the middle; `beside` uses the whole panel |

**One click.** Copy [examples/vscode/tasks.json](../../examples/vscode/tasks.json) to the `.vscode` folder of your project and choose Terminal, Run Task. VS Code asks whether you trust the folder before it runs any task. To start again, press R; running the task a second time only shows the one that is open.

**Framing.** Large letters need a panel about 72 columns wide. Ctrl+= and Ctrl+- change the size of everything; `terminal.integrated.fontSize` in your settings changes only the terminal. Hide the side bar with Ctrl+B and turn on Do Not Disturb, so no message appears in the take. Check that no private file, name or key is on the screen.

**Three ways to get the video**

1. **Phone.** Real screen, real desk. Keep the phone still and record its sound, or put the song back later in the editor.
2. **Screen recorder**, such as OBS with a window capture. Sharper, with the sound of the computer. Terminals draw up to about 30 pictures per second.
3. **`lyritty render`.** Exact timing and full quality, but it is the video itself and not your screen.

If the words come before the sound, common with Bluetooth, raise the sound delay in the Studio's settings.

## Many short clips from one song

Mark an excerpt and choose **Save excerpt as clip** under Clips. Repeat for each one. Each clip can have its own theme, format and fades. **Export all clips** makes them one after the other; if one fails, the others continue, and running it again skips the files that already exist unless you allow replacing them.

From the terminal, one command makes every clip in two themes:

```powershell
lyritty batch song.lyritty.json -o clips --theme neon-typewriter --theme amber-crt
```

## Formats

| Profile | For |
|---|---|
| Vertical 1080 x 1920, 30 or 60 fps | Reels, Shorts, TikTok |
| Vertical 720 x 1280 | The same, smaller file |
| Square, landscape | Feeds, YouTube |
| Quick draft | Checking the timing |
| GIF | Silent, up to 30 s and 960 px |
| Transparent WebM | Putting the lyrics over your own footage in an editor |

G shows the safe area in the preview. The guides never appear in the exported file. Apps move their buttons without notice, so adjust the guides under Settings to match the one you use.

## Lyrics over a live stream (OBS)

```powershell
lyritty overlay song.mp3
```

Add a Browser source in OBS with the address it prints. It works on this computer only.

## Keys

| Studio | | Terminal player | |
|---|---|---|---|
| Space | play, pause | Space | play, pause |
| I, O, L | start, end, repeat | a, b, l | start, end, clear repeat |
| Y, Enter, W | tap along, line, word | y, Enter, w | the same |
| [ ] | everything 50 ms earlier, later | [ ] | the same |
| F11 | Film Mode | f | Film Mode |
| Ctrl+E | export | t | next theme |
| F1 | all keys | ? | all keys |

## Searching for lyrics

File, Search lyrics, or `lyritty search --title "title" --artist "name"`. The service, lrclib.net, asks programs to say how to reach whoever is searching. Write a page or an e-mail of yours under **Contact for searches** in Settings, or in the `LYRITTY_CONTACT` variable. It is sent with each search, together with the title and the artist. While it is empty, nothing is sent.

## When something is wrong

| What you see | What to do |
|---|---|
| Lyrics appear before you hear them, often with Bluetooth | Raise **Sound delay** under Settings. Exports are not affected |
| Every line is early or late by the same amount | Press [ or ] |
| Lines drift further and further | The lyrics were timed for another recording of the song. Tap them again |
| FFmpeg was not found | `winget install Gyan.FFmpeg`, then open LyriTTY again |
| The audio file was not found | The song was moved. Choose Find the audio |
| The search asks for a contact | See Searching for lyrics, above |
| Accents look wrong | The lyrics file is in an old encoding. Save it as UTF-8 |
| Playback paused and says the sound device stopped answering | Press play: it continues from there on the device that is connected now |
| No sound, and the player says so | It keeps time without sound. Connect a device and open the song again |
| Windows warns about an unknown publisher | The program is not signed yet |

`lyritty doctor` checks all of this at once. Its output contains no song names and can go in a bug report.

## Where things are kept

| What | Where |
|---|---|
| Projects | Where you save them. They refer to the audio and do not contain it |
| Previous version of a project | Next to it, ending in `.bak` |
| Unsaved work | Saved every 15 s, offered after a crash |
| Settings | `%LOCALAPPDATA%\LyriTTY` |
| Audio analysis | A cache that `lyritty cache clear` empties |
