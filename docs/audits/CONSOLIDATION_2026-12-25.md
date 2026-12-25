# Audit before 0.6.0rc2, 2026-12-24 and 25

Baseline: `b6f2a98` on `main`, which is rc1 plus the web page. Audited: the branch `fix/data-safety`. Computer: Windows 10 (19045), Python 3.12.6, FFmpeg 8.0.1. The same agent wrote the code, these tests and this page, so **this is not an independent review** (G-19).

The question was not whether the checks pass (they did on the baseline) but what they do not see: full disks, killed processes, long videos, other browsers, other systems, and files written by other programs.

## Findings

Severity is about the user: **high** loses work, **medium** gives a wrong or missing result, **low** is an annoyance.

| ID | Severity | Finding | Cause | Fixed in | Protected by |
|---|---|---|---|---|---|
| LYR-STORAGE-001 | High | A package opened on a full disk, or a program killed halfway, left part of a project in the folder, and the next try was refused | The project file was copied into its final place in pieces | `2d9e8b0` | `test_whatever_the_disk_refuses_nothing_is_left_and_trying_again_works`, `test_being_killed_halfway_never_leaves_half_a_project` |
| LYR-STORAGE-002 | High | Some projects were saved but never opened again: a line over 2,000 characters, over 500 marks, over 200 lines of information, an offset over ten minutes | Limits were checked only when reading | `2d9e8b0` | `test_what_could_not_be_opened_again_is_never_saved_over_good_work`, `test_edits_stop_at_the_limits_of_a_project_file` |
| LYR-STORAGE-003 | High | A full disk destroyed the last good backup | The backup was copied over the old one | `2d9e8b0` | `test_a_backup_that_fails_halfway_does_not_destroy_the_last_one` |
| LYR-RENDER-001 | High | A new sequence of pictures that could not take its place deleted the old one | The old folder was removed first | `2d9e8b0` | `test_replacing_an_image_sequence_gives_the_old_one_back_when_the_new_one_cannot_be_placed` |
| LYR-RENDER-002 | High | On Windows a finished export was sometimes thrown away with "Access denied". Seen in one run of the whole check, not on purpose | Another program still held the new files, and the export tried only once, unlike packages | `0454a90` | `test_a_finished_export_waits_for_an_antivirus_that_still_reads_it` |
| LYR-LRC-001 | Medium | Lines after 100 minutes were written out of order | Sorted as text | `2d9e8b0` | `test_lines_stay_in_order_past_one_hundred_minutes` |
| LYR-ASS-001 | Medium | Karaoke words drifted, 0.3 s after 60 words, and the second line was lost | Each length was rounded by itself | `2d9e8b0` | `test_karaoke_does_not_drift_and_keeps_the_second_line` |
| LYR-LRC-002 | Medium | One damaged word time showed the tags as lyrics; lines copied from Word stayed glued | Only some kinds of damage and line end were known | `2d9e8b0` | `test_one_broken_word_time_among_good_ones_never_shows_as_lyrics`, `test_every_kind_of_line_break_separates_lines` |
| LYR-WEB-001 | Medium | In Firefox the video lost its last frame, 179 of 180 | Firefox numbers pictures from one, and the file began a frame late | `8f48556` | `test_a_video_made_in_the_page_shows_every_frame_from_the_first_moment` |
| LYR-WEB-002 | Medium | A 5 minute video took 3.1 GB of memory | One message channel for every frame, never taken back by the browser | `8f48556` | `tools/check_browsers.mjs` counts them; [measured](../engineering/measurements.md#web-page) at 1.1 GB |
| LYR-WEB-003 | Medium | Too many lines, a missing sound device or a failing encoder left the page silent or half working | Errors with nobody to receive them | `8f48556` | `tools/check_browsers.mjs`, which breaks an encoder on purpose |
| LYR-MOTION-001 | Medium | With reduced motion the bars kept moving, in the program, the page and the videos | The setting stopped only the text | `8f48556` | `test_reduced_motion_removes_everything_that_moves`, `test_a_video_with_reduced_motion_holds_still_while_a_line_is_shown` |
| LYR-EDIT-001 | Low | A line at the very last moment allowed, 24 hours, gave an internal error instead of a refusal when its end was moved | The limit was applied after the comparison | The commit after `0454a90` | `test_a_line_at_the_last_possible_moment_cannot_end_later` |
| LYR-TEST-001 | Low | A test of Ctrl+C did not test Ctrl+C when an agent or an editor started it: Windows passes on "ignore Ctrl+C" to programs started by a program | The test terminal kept what it inherited | `7b836dd` | The same test, now also on Python 3.13 and 3.14, where it had hung |

Every finding was reproduced before it was fixed. The tests named above were run again on the baseline's code, where each one fails. Two of them could not be: the page's table of frames did not exist there, so the browser check was run on the published page instead, which gave 179 frames and one message channel for every frame; and the test of Ctrl+C passes there on Python 3.12 for the wrong reason.

One difference was found that harms nobody: rows saved for the same moment kept their order only because browsers sort equals in order. The JavaScript engine used by the tests does not. The page now says so itself.

## What was run

| Check | Result |
|---|---|
| `verify.py full` on Windows, Python 3.12 | Result for the exact commit in the pull request |
| The same in a Debian container without window, sound or network | As above |
| All tests on Python 3.13.18 and 3.14.11, Windows | Passed |
| `tools/negative_controls.py` | 43 of 43 broken rules noticed. It now also proves that the untouched copy passes, or a red result would mean nothing |
| Random tests (`hypothesis`) with 4,000 cases each instead of 100, and 72,000 editing sessions near the limits | Passed, after LYR-EDIT-001. That defect had passed every usual run and appeared once, by chance, on Linux |
| Same lyrics in the Python and the page's engine | 200,000 random files, no difference, after the correction above (before it, 6 in 80,000) |
| `tools/check_browsers.mjs` | Chrome 159, Edge 159, Firefox 162 on Windows; WebKit 27.2 and Firefox on Linux in a container |
| Known vulnerabilities (`pip-audit`) in the 50 packages of the development environment | 12, all in `pip` 24.2 itself, which is not shipped |
| Private paths, names and keys in the files | None found |

### Mutation testing
`mutmut` in a container, on the reading of lyrics, the timeline, motion and project files. It made 3,153 small changes to the code of `8f48556`; the survivors were tried again on `3bdd2d3`.

| Changes | Result |
|---|---|
| 2,371 | Noticed by a test, 269 of them only by tests written for this or left out of the first run |
| 570 | Not noticed, set aside by a filter: they only change the text or the details of an error or notice |
| 212 | Not noticed, listed and read. Most give the same result written in another way, move a limit by one, or change a rounding |

What it taught: WebVTT export had no test, nor had hours in subtitles, the sum of sizes in a package, the end of the last word of a repeated line, and the audio of a draft project. All have one now, and none had a defect. The last few were added after the final count, so the 212 includes them.

## Tools

| Tool | Result |
|---|---|
| Derivanta Engine 0.1.0 (`b8d92d6f`), `inspect` with traceability | Exit 0. Five requirements without a test, as before: two are not built, three are checked by the release check or by looking. Hints about long functions and repeated lists: PARTIAL, as in the [previous audit](RELEASE_CANDIDATE_2026-12-24.md) |
| Derivanta Engine, `evaluate` | NEEDS_REVIEW: it requires an independent review, which has not happened (G-19) |
| Assertiva 1.3.7 (`c2a742d0`, then `f4bd3a5d`), static, on a separate clone | No CI: CONFIRMED, owner decision (G-11). Tests that check the message instead of the code: PARTIAL. Tests that do not look at the state after a refusal: PARTIAL, most of them test code that writes nothing. One test that "can pass while broken": FALSE_POSITIVE |
| Assertiva with the tests, in its own copy | All 638 passed on the source of `898fd14`. On the installed package 636 passed and 2 failed: CONFIRMED, but in the tool that builds the web page, which looked for the example song in the source folder. The package had it. Fixed |

**Correction in a tool:** Assertiva called a test conditional although it expects an exception on every run. Reproduced on an invented example, fixed in its own repository with a test and two controls, and merged after its checks passed. The LyriTTY test was made stricter anyway.

## Limits
- WebKit on Linux is not Safari. No iPhone, Android phone, Mac or Windows 11 was used.
- The container has no window and no sound device: it says nothing about a Linux desktop.
- Power cuts were not tried, only refused writes and killed programs.
- Memory and times are one run each, on one computer that was also doing other work.
- Nobody independent has read this. See the [gap register](../engineering/gaps.md).
