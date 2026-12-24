# Implementation audit, 2026-12-24

Baseline: `47ebb7e`, documents only. Audited: `f9b88b2`, then the fixes listed here. Computer: Windows 10 (19045), Python 3.12.6, FFmpeg 8.0.1. The same agent wrote the code and did this triage, so **this is not an independent review**.

## Tools

| Run | Before | After |
|---|---|---|
| Derivanta Engine 0.1.0 (`e0e9d819`, Framework `97a9f0a0f976`), `inspect` with traceability | exit 0; 33 requirements without a test | exit 0; 5 without a test; 34 maintainability hints on the final tree |
| Engine `evaluate` | exit 0 | exit 0; `NEEDS_REVIEW`, risk HIGH, **independent review required** |
| Assertiva 1.3.7, static | exit 0; no tests existed | exit 0; six findings, below |
| Assertiva 1.3.7, `--execute` in an isolated copy | Not possible | First run on `f9b88b2`: 332 of 333 passed. Second run on `cdf65e3`: exit 0, 333 of 333 passed in the source copy and against the installed wheel; no high findings left |
| Broken rules, `tools/negative_controls.py` | Not possible | 16 of 17 noticed, then 17 of 17 after the fix below |

Not run: Assertiva `--mutate` (its tool, Cosmic Ray, is not installed), `--provision`, `--run-check`, containers and `improve`. The broken rules above are chosen by hand. They show that specific tests can fail, and they are not a mutation score.

## Findings

| Source | Finding | Decision | Result |
|---|---|---|---|
| Engine | 5 requirements without a test: FR-020, FR-021, NFR-009, NFR-011, NFR-016 | CONFIRMED | Open, with reasons in the [gap register](../engineering/gaps.md) |
| Engine | `.ssa` missing from the list of lyrics files looked for beside the audio | CONFIRMED | Fixed; a test compares the two lists |
| Engine | Theme editor repeated the theme format's options | CONFIRMED | Fixed; the editor now reads them from the format |
| Engine | Ten command functions named nowhere else | FALSE_POSITIVE | They are registered by a decorator, as the Engine itself warns |
| Engine | Long functions in readers and validators | PARTIAL | Kept: each is one flat list of format rules with direct tests |
| Assertiva | A test that could compare nothing and pass | CONFIRMED | Fixed; it now demands at least one comparison |
| Assertiva | Tests that accept any input error | CONFIRMED for 8 checks, PARTIAL for those that matched the message | The 8 now name the error code, and so do most of the others |
| Assertiva | State after a rejection is not checked | PARTIAL | Added for damaged packages; the other tests reject before anything is written |
| Assertiva | The network client was tested only with doubles | CONFIRMED | A test now uses a real server on the same computer |
| Assertiva | A copy of the project tested the code of the original folder, because that one was installed | CONFIRMED | Fixed; tests now always use the tree they are in |
| Assertiva | One failing test, in the source and against the installed wheel | CONFIRMED | Commit order: the document check arrived before the documents. The other 332 passed in both |
| Assertiva | No CI | CONFIRMED | Owner decision (G-11) |
| Broken rules | A counter meant to protect seeking protected nothing | CONFIRMED | Removed; the real protection now has its own check |
| Reading | Unplugging the sound device froze playback, and play did not reopen it | CONFIRMED | Fixed: it pauses there, says so, and opens the current device on play |
| Reading | Password-protected or corrupt packages ended in an internal error | CONFIRMED | Fixed |
| Reading | A broken lyrics answer was cached for seven days | CONFIRMED | Fixed |
| Reading | Cancelling a GIF waited for FFmpeg's last step, 7.5 s in the test | CONFIRMED | Fixed; it stops in under 1.5 s |
| Portable build | `doctor` read package records instead of loading the libraries, so it was wrong in both directions | CONFIRMED | Fixed |

## Upstream tools
No defect in Derivanta, Derivanta-Engine or Assertiva was confirmed, so nothing was changed or proposed there. One behaviour looked like a problem and was not: Assertiva refused to report while a build was changing the project folder, which is what it documents.

## Limits
- The sound device fix was tested with simulated devices and by stopping the stream of a real one: it paused, and play continued from there. In 18 s of real playback on a busy computer it raised no false alarm. Nobody pulled a real cable.
- Static findings say where to look. Only the runs show behaviour.
