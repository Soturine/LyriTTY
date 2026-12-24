# Execution ledger

The state of the work, for whoever continues it. Update it when a checkpoint closes. Last update: 2026-12-24.

## Where things are
- Branch `feat/lyritty-app`. It contains everything from PR #1 (`docs/adaptive-engineering-review-20261215`) and starts from the same `main` (`eab70a4`).
- Version 0.5.0.dev0. No tag, no release, no public download.
- What is missing or blocked: [gap register](gaps.md). What comes next: [roadmap](../product/roadmap.md).

## Checks on the last revision
Commit `pending`, Windows 10 (19045), Python 3.12.6, FFmpeg 8.0.1, no uncommitted changes. Later commits only change this page and the audit.

| Command | Result |
|---|---|
| `python scripts/verify.py release` | Pending |
| `python tools/negative_controls.py` | Pending |
| `install.ps1` into temporary folders, install and remove | Passed on the build of `cb38cd6`: installs, reinstalls, refuses a folder that is not its own, removes only what it added |


## History

| Commit | Checkpoints | What it added |
|---|---|---|
| `86ba246` | CP0 | Package, lockfile, audio clock and renderer experiments |
| `685e17b` | CP1, CP6, CP7 | Lines, timeline, formats, themes, motion |
| `5f659ce` | CP2, CP7 | Player with the device clock, audio analysis, project files |
| `30ae25e` | CP8 to CP10, CP14 | Painter, verified exports, clip queue |
| `7b6beb7` | CP3 to CP5, CP14 | Terminal player, command line, LRCLIB, OBS page |
| `5c5e0ba` | CP11, CP12 | Studio |
| `4b74336` | CP13 | One check command, portable build, install script, notices |
| `04bf6cc` | CP16 | Faster first play, device retry, benchmark |
| `a560cd7`, `cb38cd6`, `9d50cb9` | CP16 | Fixes and stronger tests from the [audit](../audits/IMPLEMENTATION_2026-12-24.md) |

## Things worth knowing
- `PIP_NO_BUILD_ISOLATION=0` in the environment breaks source builds. `verify.py` removes it for its own commands.
- `uv sync` removes PyInstaller unless the `package` group is included: `uv sync --all-extras --group package`.
- Run Assertiva on a separate clone. It refuses to report when anything else changes the folder.
- Tests need no network and no sound card. `tools/bench.py --device` does play sound.
- Reports stay in `.assurance/` and `.local/`, which Git ignores.

## Waiting for the owner
1. An independent review of the pull request. The Engine asks for one at this risk level, and the author cannot provide it.
2. Licence (G-07), LRCLIB contact (G-08), code signing (G-09), CI (G-11).
3. Whether and when to release.
