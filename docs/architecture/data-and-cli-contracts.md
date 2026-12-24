# Files and commands

## Project: `name.lyritty.json`
UTF-8 JSON, times in whole milliseconds, `schema_version` 1. The exact shape is the [JSON schema](../schemas/project.schema.json), generated from the program's own definitions and checked by a test.

- `media` holds a path (relative to the project when possible), the SHA-256 and the length. The audio is never stored in the project.
- `lyrics.cues` holds each line with its start, optional end, offset, second text and words, and says where the word times came from: `none`, `source`, `manual` or `estimated`.
- `global_offset_ms` positive means later.
- Unknown fields are refused, so a project from a newer version fails with a clear message instead of losing data.
- Projects from the `0.1-draft` proposal are converted when opened.

Saving writes a temporary file and then swaps it in. The previous version stays as `.bak`. Unsaved work goes to a hidden `.autosave` file beside the project.

## Theme: `name.lyritheme.json`
Data only: colours, fonts, layout, motion, effects, visualizer ([schema](../schemas/theme.schema.json)). No code, no links. Every number has limits. Fonts are named, not embedded; when one is missing, the next in the list is used.

## Package: `name.lyritty.zip`
A ZIP with the project, a manifest and, only on request, the audio. Opening one checks names, sizes, links and compression ratio before anything is written, and writes only to a new or empty folder.

## Lyrics
| Format | Read | Write | Cannot keep |
|---|---|---|---|
| LRC | yes | yes | word times, second text |
| Enhanced LRC | yes | yes | second text |
| SRT, WebVTT | yes | yes | word times |
| ASS | text, times and karaoke tags | yes | styles and positions are ignored |
| Plain text | yes, without times | yes | times |

A line's end is written to LRC as an empty timed line. Whatever is lost is reported. LRC's `[offset:]` counts the other way round (positive is earlier), so its sign is turned on reading. On writing, offsets are already added to the times and the tag is not used.

## Export manifest: `video.mp4.render.json`
Written beside each export: settings, theme, excerpt, encoder, versions and hashes. No folder names or user names. `--no-manifest` leaves it out.

## Commands
`lyritty --help` lists them and is the reference. Every command accepts `--json`.

| Exit code | Meaning |
|---|---|
| 0 | done |
| 2 | the file, option or project is not usable as given |
| 3 | something is missing on this computer, such as FFmpeg or a sound device |
| 4 | the result could not be written |
| 5 | a defect in LyriTTY |
| 130 | cancelled |

With `--json`, errors carry a stable `code`. Messages may be reworded or translated; codes do not change.

| Variable | Effect |
|---|---|
| `LYRITTY_FFMPEG` | folder with `ffmpeg` and `ffprobe` |
| `LYRITTY_LANG` | `en` or `pt-BR` |
| `LYRITTY_CONFIG_DIR`, `LYRITTY_CACHE_DIR` | where settings and cache go |
| `LYRITTY_CONTACT` | page or e-mail sent with lyrics searches, which LRCLIB asks for; replaces the one in the settings. Without either, a search fails with `no-contact` and nothing is sent |
| `NO_COLOR` | terminal without colours |
