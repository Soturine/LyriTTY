# Product requirements document (PRD)

**Maturity:** draft requirements, not implemented. Priorities: P0 required for first usable vertical slice, P1 near-term, P2 deferred.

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

## Acceptance gates
G0: requirements linked to source fixtures and architecture. G1: parser, timeline, terminal test loop. G2: online lookup and word timing validated. G3: A/V output measured. G4: actual clean-device usability and packaging. See quality strategy and backlog.

## Open questions
MP3 decode backend; animated typography vs TUI redraw cost; exact handling of lyric overlaps and instrumental gaps; limits for long songs and massive projects; ffmpeg distribution license; platform font dependencies; source of word timings.
