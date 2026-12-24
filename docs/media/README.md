# Pictures and recordings

Everything here shows the real program. The lyrics are the example that comes with LyriTTY, written for this project; the sound is generated noise. No song, private file or account appears.

| File | How it is made |
|---|---|
| `studio.png`, `studio.pt-BR.png`, `studio.gif` | `python tools/capture_media.py`: the real window, drawn off screen; the GIF is nine seconds in real time |
| `themes.png` | The same command: every built-in theme, drawn by the painter that makes the videos |
| `vertical.gif` | The same command: a video exported by `lyritty render`, then turned into a GIF |
| `vscode-terminal.gif` | By hand, below |
| `icon.png` | `packaging/lyritty.ico` at 96 pixels |

## The VS Code recording

Made on 2026-12-24 with VS Code Insiders 1.152, a new empty profile and a folder that contained only `examples/vscode/night_drive.py`, `src/lyritty/assets/signal.elrc` and `examples/vscode/tasks.json` in `.vscode`.

1. Start VS Code with `--user-data-dir` and `--extensions-dir` pointing to empty folders, so that nothing personal can appear, and with `--remote-debugging-port`.
2. Set the page to 1100 × 740, open `night_drive.py`, hide the side bar and run the task **LyriTTY: example**.
3. Press R for a new take and, after the countdown, capture 112 pictures, ten per second.
4. Start the loop 26 pictures later, so that the first one already shows a line. Crop to the editor and the terminal (1044 × 702 at 52, 36) and make the GIF with FFmpeg's `palettegen` and `paletteuse`.

Look at every recording before adding it here: open files, paths, notifications and names are easy to miss.
