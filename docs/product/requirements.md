# Product requirements document (PRD)

**Maturity:** requirements agreed for the first releases. Whether each one is implemented and how it was checked is in the [traceability table](../engineering/traceability.md), not here. Priorities: P0 required for first usable vertical slice, P1 near-term, P2 deferred.

## Actors and core use cases
- U1 Listener: choose audio and LRC; play/pause/seek; choose a theme; see correct cue.
- U2 Creator: customize a preset, inspect the timing, render a vertical video, save project.
- U3 Developer: run CLI, batch projects later, validate input and inspect errors.
- U4 Maintainer: reproduce reports using fixtures, environment diagnostics and logs.

## Functional requirements
| ID | Pri | Requirement | Initial acceptance criterion |
|---|---|---|---|
| FR-001 | P0 | Load local MP3/WAV | Clear success and unsupported-format errors |
| FR-002 | P0 | Parse standard timed LRC with multiple timestamps per line | Same line may generate multiple timed cues |
| FR-003 | P0 | Preserve Unicode/diacritics and detect malformed timestamps | PT-BR, accents, emoji and long lines fixtures |
| FR-004 | P0 | Build ordered immutable canonical cues | Out-of-order lines sorted stably; equal timestamps defined |
| FR-005 | P0 | Play, pause, seek, restart with actual playback clock | Current cue correct after non-linear operations |
| FR-006 | P0 | Render terminal lyrics and manual typewriter effect | Repeatable state at a requested timestamp |
| FR-007 | P0 | Offer at least three accessible presets | Classic, neon and minimal visually distinct |
| FR-008 | P0 | Expose discoverable terminal shortcuts and help | Keyboard-only navigation and help screen |
| FR-009 | P0 | Show explicit fallback when lyrics/audio missing | No misleading 'synced' state |
| FR-010 | P1 | Search LRCLIB voluntarily with attribution/client identification | Search timeout, ambiguous match and 429 handled |
| FR-011 | P1 | Import enhanced/word LRC where format is supported | Word timestamps never decrease inside cue |
| FR-012 | P1 | Global and per-cue timing offsets | Persisted/reloaded and applied consistently |
| FR-013 | P1 | Produce exact-time frame state independent of audio playback | Frames at 0, mid-cue, transition repeat |
| FR-014 | P1 | Render MP4 1080x1920 with user-provided audio | Measured A/V drift and duration reported |
| FR-015 | P1 | Save/load versioned project and preset | Old versions either migrate or fail clearly |
| FR-016 | P1 | Inspect/validate project using CLI doctor | Machine-readable diagnostics plus human summary |
| FR-017 | P1 | Handle FPS, output path, aspect ratio and render cancellation | No broken partial output presented as success |
| FR-018 | P2 | Desktop drag/drop and visual timeline/waveform | New-user task verified |
| FR-019 | P2 | Batch render / preset sharing / overlays / GIF | Reproducibility and input safety verified |
| FR-020 | P2 | Optional ML alignment of user-authorized content | Evaluated with held-out licensed samples first |
| FR-021 | P2 | Optional playback connector under platform rules | Separate legal/API review, no Spotify A/V sync |
| FR-022 | P1 | Tap lines and words while listening, in the terminal and the Studio | Stamp equals the position heard; one undo step each |
| FR-023 | P1 | Edit text and times: split, join, insert, delete, reorder, undo, redo | Joining a split line restores it; undo is exact |
| FR-024 | P1 | Mark excerpts, markers and saved clips; repeat an excerpt | Loop is sample exact |
| FR-025 | P1 | Import SRT, WebVTT, ASS and plain text; export LRC, enhanced LRC, SRT, WebVTT, ASS and text | Anything a format cannot keep is reported |
| FR-026 | P1 | Film Mode: only the lyrics on screen, with countdown, repeat and shape | One key starts a new take; a visible way out |
| FR-027 | P2 | Export many clips in one queue | One failure never stops the others; finished files are kept |
| FR-028 | P2 | Visualizer driven by the audio itself, identical in preview and export | Silence is zero; a tone lights only its band |
| FR-029 | P2 | Edit, save and load themes as data | Built-in themes are never changed |
| FR-030 | P1 | Autosave, recovery and relinking of moved audio | Newer work is offered after a crash; changed audio is reported |
| FR-031 | P2 | Pack a project into one file, with audio only on request | A hostile package writes nothing |
| FR-032 | P2 | Lyrics overlay for OBS on this computer only | Refuses other hosts; stops with the program |
| FR-033 | P2 | English and Brazilian Portuguese interface | Every message exists in both |
| FR-034 | P1 | Safe area guides in the preview; exports carry no watermark and come with a manifest | Guides never appear in the file |
| FR-035 | P1 | Slower playback for tapping and a manual sound delay setting | Exports are not affected |
| FR-036 | P1 | Film Mode in one command, inside any terminal including VS Code, with excerpt, lead-in, countdown, repeat or one pass | Every way out gives the terminal back; a missing file is never waited for |
| FR-037 | P2 | Large letters in the terminal for filming | English and Portuguese covered; text that does not fit stays whole in normal letters |
| FR-038 | P2 | A tutorial in the Studio that follows the first video | Moves on when the step was really done |
| FR-039 | P2 | Theme gallery that shows each look with the words of the piece | Choosing changes only the theme and can be undone |
| FR-040 | P2 | Optional snapping on the tape | Lands exactly on the time it shows; off by default |
| FR-041 | P2 | Web Studio: load a song, write or open the lyrics, mark the time and choose a look in the browser, without an account | Reads and shows lyrics exactly as the program does |
| FR-042 | P2 | Web Studio: save the video as MP4 without a server | Every frame is in the file, with picture and sound at the marked times; a browser that cannot do it says so |

## Nonfunctional requirements
| ID | Requirement |
|---|---|
| NFR-001 | Offline local use; optional lookups do not block normal workflow |
| NFR-002 | Deterministic timeline evaluator, independent from variable UI frame scheduling |
| NFR-003 | Robust clock resync after pause/seek/speed changes and audio device lag |
| NFR-004 | No arbitrary code execution from presets, lyrics or imported project metadata |
| NFR-005 | Defensive filename/path and FFmpeg argument handling; no shell interpolation |
| NFR-006 | Keyboard-only controls, readable contrast, reduced-motion option |
| NFR-007 | Graceful Unicode, narrow/wide terminal, resize, missing glyph and no-color modes |
| NFR-008 | No required telemetry/account/upload; redact private paths from reports where practical |
| NFR-009 | Documented, repeatable Windows packaging and smoke test before promising portable app |
| NFR-010 | Proper error codes, logs and reproducible incident data |
| NFR-011 | Licenses/dependency SBOM and third-party attribution before distribution |
| NFR-012 | Target <50ms cue-position error in controlled tests is aspirational, not achieved or guaranteed |
| NFR-013 | Single-key shortcuts never fire while typing or pressing a focused control |
| NFR-014 | Files are written atomically; an export is checked before it takes its final name |
| NFR-015 | Limits on the size of every imported file, and on what a package may contain |
| NFR-016 | One local command runs every check and says what it did not run |
| NFR-017 | Interface motion explains a change, never delays the action, and disappears with reduced motion or the Windows setting |
| NFR-018 | Nothing is cut off in the smallest window, in both languages; high contrast on request |
| NFR-019 | Pictures in the documents come from the real program, with material that may be published |
| NFR-020 | What a visitor opens on the web page never leaves the browser; the page loads nothing from other sites |
| NFR-021 | A project that LyriTTY writes can be opened again, and a failure while writing or unpacking leaves what was there before |

## Acceptance gates
G0: requirements linked to source fixtures and architecture. G1: parser, timeline, terminal test loop. G2: online lookup and word timing validated. G3: A/V output measured. G4: actual clean-device usability and packaging. See quality strategy and backlog.

## Open questions
Settled on 2026-12-24 by measurement or decision (see [ADRs](../architecture/decisions.md)): decode and output backend, overlap and gap rules, size limits, font fallback, sources of word times, FFmpeg distribution, project licence, contact in LRCLIB requests. Still open: code signing, and everything that needs outside users. The list with owners is in the [gap register](../engineering/gaps.md).
