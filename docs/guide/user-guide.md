# User guide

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

For a clean recording, turn the screen brightness down a little, lock focus and exposure on the phone, and dim the room lights. If you see moving bands, change the phone's frame rate. Exporting the video gives better quality; filming gives the look of a real screen.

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

## When something is wrong

| What you see | What to do |
|---|---|
| Lyrics appear before you hear them, often with Bluetooth | Raise **Sound delay** under Settings. Exports are not affected |
| Every line is early or late by the same amount | Press [ or ] |
| Lines drift further and further | The lyrics were timed for another recording of the song. Tap them again |
| FFmpeg was not found | `winget install Gyan.FFmpeg`, then open LyriTTY again |
| The audio file was not found | The song was moved. Choose Find the audio |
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
