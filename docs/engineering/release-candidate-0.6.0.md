# Release candidate 0.6.0rc2

Published as a pre-release on 2026-12-25, with the tag `v0.6.0-rc.2`. What changed for users is in the [changelog](../../CHANGELOG.md). This page is for whoever checks or publishes the version.

## Files
`python scripts/verify.py release` writes them to `dist/`:

| File | For |
|---|---|
| `LyriTTY-<version>-windows-x64-portable.zip` | Windows, no Python needed. FFmpeg is separate and needed for videos |
| `lyritty-<version>-py3-none-any.whl`, `.tar.gz` | People who use Python 3.12 or newer |
| `THIRD_PARTY_NOTICES.txt`, `sbom.cdx.json` | Licences and components |
| `BUILD.json` | The commit, whether anything was uncommitted, and that nothing is signed |
| `SHA256SUMS` | Checksums of all of the above |

`LICENSE` and `NOTICE` are inside the zip, the wheel and the source package.

## For the reviewer
The author of the code cannot do this review. It takes the commit named in `BUILD.json`.

1. **Run** `python scripts/verify.py full` and `python tools/negative_controls.py`. The second one breaks rules on purpose and expects red tests.
2. **Read first**, because a mistake there is expensive: `storage/projects.py` (packages from strangers), `render/ffmpeg.py` and `render/pipeline.py` (running another program, replacing files), `providers/lrclib.py` (the only network request), `overlay/server.py` (the only open port), `audio/player.py` (the clock), `web/film.js` and `web/mp4.js` (the video made in the browser).
3. **Question** the decisions made in this version: a project may name files by absolute path ([ADR-022](../architecture/decisions.md)); the search is off until there is a contact; Film Mode restores the terminal on every way out.
4. **Try** the portable zip on another computer, and film one take.
5. Write what you found in the pull request, including what you did not look at.

Known and accepted: [gap register](gaps.md). Findings of the tools and what was done about them: audits of [rc1](../audits/RELEASE_CANDIDATE_2026-12-24.md) and [rc2](../audits/CONSOLIDATION_2026-12-25.md).

## From candidate to 0.6.0
1. The review above, with its findings settled.
2. The portable zip on a computer that never had Python.
3. `verify.py release` on the exact commit that is tagged, with its checksums published next to the files.

## Going back
The portable folder can be deleted, or removed with `install.ps1 -Uninstall`. Projects and settings stay where they are. The project format did not change; projects that use the two new looks need this version.
