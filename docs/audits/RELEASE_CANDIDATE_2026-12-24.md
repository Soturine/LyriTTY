# Audit of release candidate 0.6.0rc1, 2026-12-24

Baseline: `a8cef11` on `main`. Audited: `dcaa647`, then the fixes up to `433d927`. Computer: Windows 10 (19045), Python 3.12.6, FFmpeg 8.0.1. The same agent wrote the code and did this triage, so **this is not an independent review** (G-19).

## Tools

| Run | Result |
|---|---|
| Derivanta Engine 0.1.0 (`e0e9d819`, Framework `97a9f0a0f976`), `inspect` with traceability, on a separate clone | exit 0; 5 requirements without a test, 45 maintainability hints, no defect |
| Engine `evaluate` | exit 0; `NEEDS_REVIEW`, risk HIGH, **independent review required** |
| Assertiva 1.3.7 with `--execute`, on a separate clone | First run on `dcaa647`: 503 of 504 passed from the source, 502 of 504 against the installed wheel. Second run on `433d927`: 508 of 508 from the source, 507 of 508 against the wheel. The one left was the document test below, wrongly corrected the first time. It is corrected now, and the run is repeated on the tagged commit: the result is in the release notes |
| Broken rules, `tools/negative_controls.py` | 33 of 33 noticed on `433d927` |
| README followed word for word in a new clone | Installs in 122 s; `doctor` passes; a 5 s vertical video has the right size, frames and sound |

Not run: Assertiva `--mutate` (Cosmic Ray is not installed), `--provision`, `--run-check`, containers and `improve`. No finding was applied through Assertiva.

## The four defects reported before this version

| Report | Decision | Correction | Protected by |
|---|---|---|---|
| Save As in another folder loses the song | CONFIRMED | Names are resolved from the old project file, in every undo state | `test_save_as_elsewhere_still_finds_the_song_after_undo_and_reopen` |
| Pausing jumps by the device delay | CONFIRMED | The position rests where the sound really stops | `test_pause_never_jumps_and_rests_where_the_sound_stops` |
| A refused package leaves files behind | CONFIRMED | Checked in full, unpacked aside, published at once | `test_a_refused_bundle_leaves_nothing_and_the_good_one_then_works` |
| `verify.py` could pass without running what was asked | CONFIRMED | Unknown parts are refused; a partial run never counts as the whole check; a part that ran no test fails | `test_every_part_must_pass_and_later_stages_wait` and others in `test_verify.py` |

## Findings of this version

| Source | Finding | Decision | Result |
|---|---|---|---|
| Reading | A project from someone else could name a network path as `\/server/...` and get past the rule against network paths. Windows would then offer that server the user's sign-in | CONFIRMED | Fixed for audio and background. The rule had no test at all; now it has, and a broken rule of its own |
| Reading | The text inside a project (title, lines) could carry terminal commands, such as clearing the screen. Only lyrics files were cleaned | CONFIRMED | Fixed where every outside text is decoded: projects, themes and search results |
| Reading | Film Mode without repeat played past the excerpt | CONFIRMED | Fixed |
| Reading | A new take after the end started the sound during the countdown | CONFIRMED | Fixed |
| Tests | The terminal was redrawn once after leaving it | CONFIRMED | Fixed |
| Reading | `verify.py` broke on file names with accents in the list of changes, a defect from this same work | CONFIRMED | Fixed |
| README in a new clone | Advice on the command line stayed in English; the guide showed `search` without `--title` | CONFIRMED | Fixed; a test demands a translation for every fixed advice |
| Assertiva | A test failed when the folder name made the shown command wrap | CONFIRMED, in the test | Reproduced with a folder of the same length, fixed |
| Assertiva | A document test failed without the sources | CONFIRMED, in the test | The new README links to the sources; the test now allows for their absence |
| `verify.py` | One test of Ctrl+C failed once | CONFIRMED, in the test | Python on Windows can miss the key in the instant before it reads the keyboard. Seen in 1 of 24 tries without a pause and 0 of 24 with one; a second press always worked |
| Assertiva | Tests that do not name the error code, or do not look at what is left after a refusal | PARTIAL | As in the [previous audit](IMPLEMENTATION_2026-12-24.md): they check the message, or refuse before anything is written |
| Assertiva | No CI | CONFIRMED | Owner decision (G-11) |
| Engine | FR-020, FR-021, NFR-009, NFR-011, NFR-019 without a test | CONFIRMED | Two are not built; three are checked by the release check or by looking |
| Engine | Ten command functions and one test fixture named nowhere else | FALSE_POSITIVE | Called by name, or by pytest |
| Engine | 24 functions with many decisions | PARTIAL | Lists of rules with direct tests. `cli.py` and `window.py` are long because they have many small parts; no part was found with two jobs |
| Engine | Ten repeated lists | PARTIAL | Tests, or lists that agree by accident. The one that matters, the lyrics extensions, is compared by a test |

## What was looked at beside the tools
- **Projects from others:** absolute local paths are allowed and only read ([ADR-022](../architecture/decisions.md)). Links inside a package are refused.
- **Stopping:** exports can be cancelled, leave no partial file, and stop FFmpeg.
- **Output:** no file is replaced without permission; writes are atomic.
- **Text from others:** control characters never reach the terminal, and the OBS page inserts lyrics as text.
- **OBS page:** this computer only, checks `Host`, two fixed addresses.
- **LRCLIB:** nothing without a contact; no redirects; at most 5 MB, 10 s and one retry; answers kept for seven days.
- **Source package:** it lacked the documents and scripts that its own tests read. Fixed; the release check now compares it with the repository.

## Upstream tools
No defect in Derivanta, Derivanta-Engine or Assertiva was confirmed. Nothing was changed there.

## Limits
- VS Code was driven automatically, off screen. In a folder that is not trusted it asks before listing tasks, and none ran.
- Nobody filmed with a phone, listened with a screen reader, or used another computer.
