# Execution ledger

The state of the work, for whoever continues it. Update it when a checkpoint closes. Last update: 2026-12-24.

## Where things are
- Everything is on `main`. PR #2 (`feat/lyritty-app`) was merged on 2026-12-24 as `1bb1136`. It contained all of PR #1, which GitHub marked as merged too.
- The owner decided to merge without an independent review. That review is still open, see the last section.
- Version 0.5.0.dev0. No tag, no release, no public download.
- What is missing or blocked: [gap register](gaps.md). What comes next: [roadmap](../product/roadmap.md).

## Checks on the last revision
Commit `cdf65e3`, Windows 10 (19045), Python 3.12.6, FFmpeg 8.0.1, no uncommitted changes. Commits up to `76498b6` only change documents. After the merge, `python scripts/verify.py full` passed on `1bb1136` in 28 s, exit 0, with the same 333 tests.

| Command | Result |
|---|---|
| `python scripts/verify.py release` | PASSED in 300 s, all parts, exit 0 |
| `python tools/negative_controls.py` | 17 of 17 broken rules noticed, exit 0 |
| `install.ps1` into temporary folders, install and remove | Passed on the build of `f9b88b2`: installs, reinstalls, refuses a folder that is not its own, removes only what it added |

| Part of the release check | Result |
|---|---|
| Style and types | Clean, 61 source files |
| Unit tests | 179 passed |
| Terminal, command line and network tests | 73 passed |
| Studio tests | 45 passed |
| Real FFmpeg tests | 36 passed |
| Lockfile | Matches |
| Packages, installed in an empty environment | `doctor`, `validate` and a 3 s video work |
| Portable folder, 140 MB unpacked, 62 MB zipped | Same three steps work, and the Studio starts |

That is 333 tests: 333 passed, none failed, none skipped. The Studio tests run without a visible window.

Checksums of that build (`dist/`, not published):

```text
70716a13f19c3dc36c16d962cb6672995c7bdd2cd9f91b2997b994daab68ebc0  lyritty-0.5.0.dev0-py3-none-any.whl
9764468ec9b1d55d0feae95dafacecb787662810b64a2f235693b5e87a593e96  LyriTTY-0.5.0.dev0-windows-x64-portable.zip
9a7a0889afb612935b42fc389671c1d0d87bbc3c7d95f8cbc8c654c28075b1d8  lyritty-0.5.0.dev0.tar.gz
06af96b87b9c3a0bdb755b06a54f5684adf2a84590f6c6fa5ada25821589f331  sbom.cdx.json
c1cf918b911ba30866dc487b5e58765e72782126b4a510878ce1a442d3486ad4  THIRD_PARTY_NOTICES.txt
```

## History

| Commit | Checkpoints | What it added |
|---|---|---|
| `bfca83b` | CP0 | Package, lockfile, audio clock and renderer experiments |
| `1b61421` | CP1, CP6, CP7 | Lines, timeline, formats, themes, motion |
| `352eedc` | CP2, CP7 | Player with the device clock, audio analysis, project files |
| `9a3199e` | CP8 to CP10, CP14 | Painter, verified exports, clip queue |
| `b622172` | CP3 to CP5, CP14 | Terminal player, command line, LRCLIB, OBS page |
| `c5ea9a3` | CP11, CP12 | Studio |
| `eb9e1ac` | CP13 | One check command, portable build, install script, notices |
| `400c345` | CP16 | Faster first play, device retry, benchmark |
| `74c74b1`, `f9b88b2`, `b76c99d` | CP16 | Fixes and stronger tests from the [audit](../audits/IMPLEMENTATION_2026-12-24.md) |
| `1bb1136` | All | Merge of PR #2 into `main` |
| After `76498b6` | CP12 | Tutorial in the Studio. `verify.py full` passed with 337 tests. The packages and checksums above are from before it |

## Things worth knowing
- `PIP_NO_BUILD_ISOLATION=0` in the environment breaks source builds. `verify.py` removes it for its own commands.
- `uv sync` removes PyInstaller unless the `package` group is included: `uv sync --all-extras --group package`.
- Run Assertiva on a separate clone. It refuses to report when anything else changes the folder.
- Tests need no network and no sound card. `tools/bench.py --device` does play sound.
- Reports stay in `.assurance/` and `.local/`, which Git ignores.

## Waiting for the owner
1. An independent review of the code merged in PR #2, best done before a release. The Engine asks for one at this risk level, and the author cannot provide it.
2. Licence (G-07), LRCLIB contact (G-08), code signing (G-09), CI (G-11).
3. Whether and when to release.
