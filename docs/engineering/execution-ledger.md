# Execution ledger

The state of the work, for whoever continues it. Update it when a checkpoint closes. Last update: 2026-12-25.

## Where things are
- Version 0.6.0rc2 went to `main` through PR #8 on 2026-12-25. The owner decided to merge it, publish it as a pre-release (tag `v0.6.0-rc.2`) and publish the web page again, without an independent review, which is still open (G-19).
- Version 0.6.0rc1 went to `main` through PR #3 (`feat/premium-rc`), also without that review and by decision of the owner.
- The owner asked for a tag and a release. The tag `v0.6.0-rc.1` marks `ecdf3d8`, a commit of that pull request, and the GitHub release is marked as a pre-release.
- The web page (`web/`, [ADR-023](../architecture/decisions.md)) is published at https://soturine.github.io/LyriTTY/ since 2026-12-24, by decision of the owner. The commit it was built from is in the last message of the branch `gh-pages`. Since [ADR-025](../architecture/decisions.md), a change on `main` publishes it again by itself: [web/README.md](../../web/README.md).
- PR #2 was merged on 2026-12-24 as `1bb1136` without an independent review, by decision of the owner.
- What is missing or blocked: [gap register](gaps.md). What comes next: [roadmap](../product/roadmap.md).

## Checks on 0.6.0rc2
The [audit](../audits/CONSOLIDATION_2026-12-25.md) says what was run and found. Results for the exact last commit are in the pull request, because writing them here would change that commit.

## Checks on 0.6.0rc1
The files of the release carry their own evidence: `BUILD.json` names the exact commit, and `SHA256SUMS` the content. They are not repeated here, because writing them down would change the commit.

| Command | Result |
|---|---|
| `python scripts/verify.py release` | Must pass on the tagged commit before the files are uploaded; the result is in the release notes |
| `python tools/negative_controls.py` | 33 of 33 broken rules noticed on `433d927`, exit 0 |
| Engine, Assertiva, README in a new clone | [Audit](../audits/RELEASE_CANDIDATE_2026-12-24.md) |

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
| `a8cef11` | CP12 | Tutorial in the Studio |
| `d75bd7a` | RC1 | The four defects reported before this version |
| `ed413db` | RC2 | New Studio design, theme gallery, snapping, motion, high contrast |
| `7ddc9bc` | RC3 | `lyritty film`, VS Code tasks, tests in a real Windows console |
| `dcaa647` | RC3 to RC5 | Large letters, Apache-2.0, contact for searches, README, guides, pictures |
| `897ccf1`, `433d927` | RC6 | Fixes from the [audit](../audits/RELEASE_CANDIDATE_2026-12-24.md) |

| `4ea9b45`, `b6f2a98` | After rc1 | The web page, its publication and its links |
| `76356e0` | rc2 | The whole check runs on Linux, with a real terminal |
| `2d9e8b0` | rc2 | No half written project; lyrics formats keep times, order and second lines |
| `8f48556` | rc2 | The web page in Firefox and Safari's engine, memory, reduced motion, clear explanations |
| `7b836dd`, `3bdd2d3` | rc2 | Tests that mutation testing showed to be missing |

## Things worth knowing
- `PIP_NO_BUILD_ISOLATION=0` in the environment breaks source builds. `verify.py` removes it for its own commands.
- `uv sync` removes PyInstaller unless the `package` group is included: `uv sync --all-extras --group package`.
- Run Assertiva on a separate clone. It refuses to report when anything else changes the folder.
- Tests need no network and no sound card. `tools/bench.py --device` does play sound.
- Reports stay in `.assurance/` and `.local/`, which Git ignores.

## Waiting for the owner
1. A person who did not write the code reviews 0.6.0rc2, with the [review packet](release-candidate-0.6.0.md#for-the-reviewer). It was merged and published before that review.
2. Try the zip on another computer, and film one take with a phone (G-03, G-17).
3. Code signing (G-09) and checks on each pull request (G-11).
