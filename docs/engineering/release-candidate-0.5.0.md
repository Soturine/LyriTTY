# Release candidate notes: 0.5.0

**Not released.** There is no tag and no public download. Publishing needs the owner's decision on the licence ([G-07](gaps.md)) and on the release itself.

## What it does
- Plays a song with its lyrics in the terminal, in time, with typing and word highlights.
- Edits lyrics in a desktop Studio: tap along to set times, adjust lines and words on a tape, change the look, undo everything.
- Exports short vertical, square or wide videos as MP4, WebM, GIF or PNG, with or without sound and without a watermark.
- Queues several clips from the same song.
- Reads and writes LRC, enhanced LRC, SRT, WebVTT, ASS and plain text.
- Shows lyrics in OBS through a page on the same computer.
- Works in English and Brazilian Portuguese, without an account and without network use unless a lyrics search is requested.

## Files
`python scripts/verify.py release` writes them to `dist/`:

| File | For |
|---|---|
| `LyriTTY-<version>-windows-x64-portable.zip` | Windows, no Python needed. FFmpeg is separate and needed for videos |
| `lyritty-<version>-py3-none-any.whl`, `.tar.gz` | People who use Python 3.12 or newer |
| `THIRD_PARTY_NOTICES.txt`, `sbom.cdx.json` | Licences and components |
| `SHA256SUMS` | Checksums of all of the above |

## Known limits
- Tested on one Windows 10 computer. A clean computer, Windows 11, macOS and Linux have not been tried.
- The program is not signed, so Windows may show a warning.
- Word times must come from the file, be tapped or be estimated from the text. There is no automatic listening.
- Bluetooth sound may need the delay setting.
- LRCLIB asks programs to identify a contact. None is set by default.

## Before publishing
1. Licence chosen and added to the repository and packages.
2. LRCLIB contact chosen.
3. Portable zip tested on a clean computer.
4. `verify.py release` passes on the exact commit that will be tagged, and its checksums are published with the files.

## Going back
The portable folder can be deleted, or removed with `install.ps1 -Uninstall`. Projects and settings stay where they are.
