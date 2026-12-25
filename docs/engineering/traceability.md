# Requirements → architecture → code → tests → assurance → release

## Principle
Traceability is a lifecycle **graph**, not a sheet with unchecked "tested" boxes. Maintain the smallest useful links that answer: *why does this exist, where is the behavior, how was it checked, on which exact revision, and what does green actually prove?*

## Canonical sources and graph
- FR/NFR **requirements:** [PRD](../product/requirements.md). FR-021 is intentionally blocked from Spotify A/V sync. New capabilities go through [capability catalog](../product/capability-catalog.md) before a requirement ID is approved.
- **Architecture/ADRs:** [system](../architecture/system-design.md), [timeline](../architecture/timeline-and-rendering.md), [decisions](../architecture/decisions.md).
- **Implementation:** exact paths and versions when real code exists; never document proposed module as implemented.
- **Test:** linked `pytest` node IDs, integration/system scripts and manual usability scenarios; link strength is only TEST_DEFINED until executed and evaluated.
- **Evidence:** run ID, tool/version, source SHA, scope, selected tests, execution outcome, oracle strength, report hash, environment, limitations, linked issues.
- **Release:** tag/commit, packaged artifact checksum, Windows clean-machine proof, known limitations and actual CI/run URLs.

```mermaid
flowchart LR
  U[User / business intent] --> R[FR / NFR]
  R --> D[Decision ADR / domain model]
  D --> I[Implementation revision]
  I --> T[Test + independent oracle]
  T --> E[Executed evidence at exact SHA]
  E --> A[Finding / disposition / retest]
  A --> G[Gate / release decision]
  A --> D
  A --> F[Tool/Skill dogfood feedback]
```

## Requirement to test
Each requirement and its individual tests are in [traceability.json](../../examples/derivanta/traceability.json), which Derivanta Engine reads. A test fails if a link points to a test that does not exist or if a requirement is missing. EXECUTED_PASS means the linked tests passed on the development computer at the revision named in the [execution ledger](execution-ledger.md). It does not mean every case is covered.

| ID | Requirement | State | Tests in | Limits |
|---|---|---|---|---|
| FR-001 | Load local MP3/WAV | EXECUTED_PASS | `unit/test_audio.py` |  |
| FR-002 | Parse standard timed LRC with multiple timestamps per line | EXECUTED_PASS | `unit/test_lrc.py` |  |
| FR-003 | Preserve Unicode/diacritics and detect malformed timestamps | EXECUTED_PASS | `unit/test_lrc.py`, `unit/test_motion.py` |  |
| FR-004 | Build ordered immutable canonical cues | EXECUTED_PASS | `unit/test_timeline.py` |  |
| FR-005 | Play, pause, seek, restart with actual playback clock | EXECUTED_PASS | `integration/test_tui.py`, `unit/test_player.py` | Simulated device for exact checks; real device in [measurements](measurements.md) |
| FR-006 | Render terminal lyrics and manual typewriter effect | EXECUTED_PASS | `integration/test_tui.py`, `unit/test_motion.py` |  |
| FR-007 | Offer at least three accessible presets | EXECUTED_PASS | `integration/test_tui.py`, `unit/test_motion.py` |  |
| FR-008 | Expose discoverable terminal shortcuts and help | EXECUTED_PASS | `integration/test_tui.py` |  |
| FR-009 | Show explicit fallback when lyrics/audio missing | EXECUTED_PASS | `integration/test_studio.py`, `integration/test_tui.py`, `unit/test_lrc.py` |  |
| FR-010 | Search LRCLIB voluntarily with attribution/client identification | EXECUTED_PASS | `integration/test_network.py`, `integration/test_studio.py` | Against a simulated service; the real one was never called. Without a contact nothing is sent |
| FR-011 | Import enhanced/word LRC where format is supported | EXECUTED_PASS | `unit/test_lrc.py` |  |
| FR-012 | Global and per-cue timing offsets | EXECUTED_PASS | `unit/test_storage.py`, `unit/test_timeline.py` |  |
| FR-013 | Produce exact-time frame state independent of audio playback | EXECUTED_PASS | `unit/test_motion.py`, `unit/test_timeline.py` |  |
| FR-014 | Render MP4 1080x1920 with user-provided audio | EXECUTED_PASS | `system/test_render.py` | Real FFmpeg; picture and sound found again in the exported file |
| FR-015 | Save/load versioned project and preset | EXECUTED_PASS | `unit/test_storage.py` |  |
| FR-016 | Inspect/validate project using CLI doctor | EXECUTED_PASS | `integration/test_cli.py` |  |
| FR-017 | Handle FPS, output path, aspect ratio and render cancellation | EXECUTED_PASS | `system/test_render.py` |  |
| FR-018 | Desktop drag/drop and visual timeline/waveform | EXECUTED_PASS | `integration/test_studio.py` | Driven by simulated mouse and keys. The new-user task is BLOCKED (G-04) |
| FR-019 | Batch render / preset sharing / overlays / GIF | EXECUTED_PASS | `integration/test_network.py`, `system/test_render.py` |  |
| FR-020 | Optional ML alignment of user-authorized content | BLOCKED | - | No authorised test recordings (G-01) |
| FR-021 | Optional playback connector under platform rules | DEFERRED | - | No user need yet (G-02) |
| FR-022 | Tap lines and words while listening, in the terminal and the Studio | EXECUTED_PASS | `integration/test_studio.py`, `integration/test_tui.py`, `unit/test_editing.py` |  |
| FR-023 | Edit text and times: split, join, insert, delete, reorder, undo, redo | EXECUTED_PASS | `integration/test_studio.py`, `unit/test_editing.py` |  |
| FR-024 | Mark excerpts, markers and saved clips; repeat an excerpt | EXECUTED_PASS | `integration/test_studio.py`, `unit/test_editing.py`, `unit/test_player.py` |  |
| FR-025 | Import SRT, WebVTT, ASS and plain text; export LRC, enhanced LRC, SRT, WebVTT, ASS and text | EXECUTED_PASS | `unit/test_lrc.py` |  |
| FR-026 | Film Mode: only the lyrics on screen, with countdown, repeat and shape | EXECUTED_PASS | `integration/test_studio.py`, `integration/test_terminal.py`, `integration/test_tui.py` | Not filmed with a real phone |
| FR-027 | Export many clips in one queue | EXECUTED_PASS | `integration/test_cli.py`, `integration/test_studio.py` |  |
| FR-028 | Visualizer driven by the audio itself, identical in preview and export | EXECUTED_PASS | `unit/test_audio.py` |  |
| FR-029 | Edit, save and load themes as data | EXECUTED_PASS | `integration/test_studio.py`, `unit/test_storage.py` |  |
| FR-030 | Autosave, recovery and relinking of moved audio | EXECUTED_PASS | `integration/test_studio.py`, `unit/test_storage.py` |  |
| FR-031 | Pack a project into one file, with audio only on request | EXECUTED_PASS | `unit/test_storage.py` |  |
| FR-032 | Lyrics overlay for OBS on this computer only | EXECUTED_PASS | `integration/test_network.py` | Over HTTP on this computer. Not opened in OBS itself |
| FR-033 | English and Brazilian Portuguese interface | EXECUTED_PASS | `unit/test_i18n.py` |  |
| FR-034 | Safe area guides in the preview; exports carry no watermark and come with a manifest | EXECUTED_PASS | `system/test_render.py` |  |
| FR-035 | Slower playback for tapping and a manual sound delay setting | EXECUTED_PASS | `unit/test_player.py` |  |
| FR-036 | Film Mode in one command, inside any terminal including VS Code, with excerpt, lead-in, countdown, repeat or one pass | EXECUTED_PASS | `integration/test_terminal.py` | Real Windows console, and VS Code by hand. A Linux terminal in a container. Not in Windows Terminal or WSL |
| FR-037 | Large letters in the terminal for filming | EXECUTED_PASS | `integration/test_tui.py` | Other scripts use normal letters |
| FR-038 | A tutorial in the Studio that follows the first video | EXECUTED_PASS | `integration/test_studio.py` | Not tried by new users (G-04) |
| FR-039 | Theme gallery that shows each look with the words of the piece | EXECUTED_PASS | `integration/test_studio.py` |  |
| FR-040 | Optional snapping on the tape | EXECUTED_PASS | `integration/test_studio.py` |  |
| FR-041 | Web Studio: load a song, write or open the lyrics, mark the time and choose a look in the browser, without an account | EXECUTED_PASS | `unit/test_web.py` | Used in real browsers by `tools/check_browsers.mjs`, not by `verify.py` (G-20) |
| FR-042 | Web Studio: save the video as MP4 without a server | EXECUTED_PASS | `unit/test_web.py` | The test reads the file's tables. Files from Chrome, Edge and Firefox were decoded with FFmpeg ([measurements](measurements.md)). Safari and phones not tried (G-20) |
| NFR-001 | Offline local use; optional lookups do not block normal workflow | EXECUTED_PASS | `integration/test_network.py` |  |
| NFR-002 | Deterministic timeline evaluator, independent from variable UI frame scheduling | EXECUTED_PASS | `unit/test_motion.py` |  |
| NFR-003 | Robust clock resync after pause/seek/speed changes and audio device lag | EXECUTED_PASS | `unit/test_player.py` |  |
| NFR-004 | No arbitrary code execution from presets, lyrics or imported project metadata | EXECUTED_PASS | `unit/test_storage.py` |  |
| NFR-005 | Defensive filename/path and FFmpeg argument handling; no shell interpolation | EXECUTED_PASS | `system/test_render.py` |  |
| NFR-006 | Keyboard-only controls, readable contrast, reduced-motion option | EXECUTED_PASS | `integration/test_studio.py`, `unit/test_motion.py` | Names, keyboard and contrast. No session with a screen reader (G-05) |
| NFR-007 | Graceful Unicode, narrow/wide terminal, resize, missing glyph and no-color modes | EXECUTED_PASS | `integration/test_tui.py`, `system/test_render.py` | Latin, Arabic, Japanese and emoji stay inside the frame |
| NFR-008 | No required telemetry/account/upload; redact private paths from reports where practical | EXECUTED_PASS | `integration/test_network.py`, `system/test_render.py` |  |
| NFR-009 | Documented, repeatable Windows packaging and smoke test before promising portable app | EXECUTED_PASS | - | `verify.py release`: wheel in an empty environment, portable build with a real export. Not a clean computer (G-03) |
| NFR-010 | Proper error codes, logs and reproducible incident data | EXECUTED_PASS | `integration/test_cli.py` |  |
| NFR-011 | Licenses/dependency SBOM and third-party attribution before distribution | EXECUTED_PASS | - | `scripts/notices.py`, run by the release check, which also compares `LICENSE` and `NOTICE` in every package |
| NFR-012 | Target <50ms cue-position error in controlled tests is aspirational, not achieved or guaranteed | EXECUTED_PASS | `system/test_render.py` | In the exported file: within one frame, sound within 5 ms. In live playback the delay to the speaker is NOT_MEASURED (G-06) |
| NFR-013 | Single-key shortcuts never fire while typing or pressing a focused control | EXECUTED_PASS | `integration/test_studio.py` |  |
| NFR-014 | Files are written atomically; an export is checked before it takes its final name | EXECUTED_PASS | `system/test_render.py`, `unit/test_storage.py` |  |
| NFR-015 | Limits on the size of every imported file, and on what a package may contain | EXECUTED_PASS | `unit/test_lrc.py`, `unit/test_storage.py` |  |
| NFR-016 | One local command runs every check and says what it did not run | EXECUTED_PASS | `integration/test_verify.py` | `scripts/verify.py` |
| NFR-017 | Interface motion explains a change, never delays the action, and disappears with reduced motion or the Windows setting | EXECUTED_PASS | `integration/test_studio.py` |  |
| NFR-018 | Nothing is cut off in the smallest window, in both languages; high contrast on request | EXECUTED_PASS | `integration/test_studio.py` | Windows scaling above 150 % not checked |
| NFR-019 | Pictures in the documents come from the real program, with material that may be published | INSPECTED | - | `tools/capture_media.py` and [how the recordings are made](../media/README.md) |
| NFR-020 | What a visitor opens on the web page never leaves the browser; the page loads nothing from other sites | EXECUTED_PASS | `unit/test_web.py` | The browser check also lists every address the page asks for |
| NFR-021 | A project that LyriTTY writes can be opened again, and a failure while writing or unpacking leaves what was there before | EXECUTED_PASS | `unit/test_editing.py`, `unit/test_storage.py` | Killed programs and refused writes. A real power cut was not tried |

## Status vocabulary
- PLANNED — story and acceptance defined.
- IMPLEMENTED_UNVERIFIED — code exists, no relevant execution evidence.
- TEST_DEFINED — corresponding test exists statically.
- INSPECTED — a person or agent looked at it; no automatic test.
- EXECUTED_FAIL / EXECUTED_PASS — run outcome for exact SHA/env, not automatic requirement proof.
- PROTECTED_WITH_EVIDENCE — a human/agent has inspected oracles, edge cases and relevant boundary; qualified evidence attached, limitations stated.
- VALIDATED_WITH_USERS — appropriate independent usability/field verification (e.g., first-time Windows task).
- BLOCKED/UNKNOWN — missing capability, tool, rights, environment or evidence.
LyriTTY-local states do not claim to be the exact upstream Engine status enumeration. Conversion must preserve the lower-confidence meaning.

## Three anti-false-green questions
1. Which observable behavioral failure would make the test fail? (Assertiva may challenge this; inject negative controls/mutations.)
2. Does the test exercise the actual boundary (audio backend, FFmpeg, terminal, installed package) or a substituted fake?
3. Does the run correspond to the exact code/artifact/revision being claimed, including local dirty state and CI SHA?

## Cross-tool correspondence
Engine finding fingerprint ↔ LyriTTY finding ID ↔ Assertiva candidate/report ID ↔ fix commit ↔ retest report. Do not rewrite source report IDs. Raw report attachments may be huge/private; use curated summaries and cryptographic hashes with restricted raw storage.
