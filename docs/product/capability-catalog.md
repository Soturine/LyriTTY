# Capability catalog, scope and explicit decisions

**Updated 2026-12-25.** IMPLEMENTED means the code exists and its linked tests pass on the development computer. Only release candidates have been published. Priority/roadmap is a sequencing decision, **not a permanent reduction of ambition**.

| ID | Capability and user outcome | Target | Status | Notes/limitations |
|---|---|---|---|---|
| C-01 | Play owned local MP3/WAV with accurate playback position | 0.1 | IMPLEMENTED | Backend selection spike before asserting latency |
| C-02 | Import/export interoperable line-timed LRC | 0.1 | IMPLEMENTED | Multitag, encoding, metadata, corrupt file cases |
| C-03 | Typewriter effect by Unicode grapheme, cursor and pacing | 0.1 | IMPLEMENTED | User-defined pauses/typing speeds; no cumulative sleep clock |
| C-04 | Three polished terminal presets | 0.1 | IMPLEMENTED | Classic TTY, Neon Typewriter, Minimal Karaoke |
| C-05 | TUI player seek/pause/restart/theme/help/no-color | 0.1 | IMPLEMENTED | Responsive to resize; Windows Terminal first |
| C-06 | Shared versioned canonical timeline and absolute-time evaluator | 0.1 | IMPLEMENTED | Semantics verified by unit/property tests |
| C-07 | Optional LRCLIB search by track + artist + duration | 0.2 | IMPLEMENTED | Permission, User-Agent, rate limits, wrong-match choice |
| C-08 | Word-timed/enhanced LRC where source provides real word data | 0.2 | IMPLEMENTED | No fake word precision; manual correction |
| C-09 | Time-shift: global/line/word offset and save/load | 0.2/0.4 | IMPLEMENTED | Simple CLI then graphical timeline |
| C-10 | Consistent deterministic motion timeline for TUI/video | 0.3 | IMPLEMENTED | Semantically equivalent frames, not identical pixels |
| C-11 | Portrait 9:16 MP4, safe areas, quality/FPS controls | 0.3 | IMPLEMENTED | User's legally usable local audio |
| C-12 | Landscape/square, GIF and overlay rendering | 0.3–0.5 | IMPLEMENTED | Define encoder, transparent output semantics |
| C-13 | Audio spectrum/waveform, bars, ASCII-style visualizer | 0.3–0.5 | IMPLEMENTED | Actual signal-driven analysis; cached offline for exact render |
| C-14 | Retro CRT/ANSI, neon, glitch, karaoke and minimalist styling | 0.3–0.5 | IMPLEMENTED | Avoid motion sickness, strobe; reduced-motion alternative |
| C-15 | Desktop editor with drag/drop, timeline and multi-track preview | 0.4 | IMPLEMENTED | PySide6 candidate; ergonomics benchmark required |
| C-16 | Visual design controls: fonts, sizing, kerning, colors, easing, transitions | 0.4 | IMPLEMENTED | Accessibility and font licensing |
| C-17 | Batch render with parameterized presets and local CLI | 0.5 | IMPLEMENTED | Bounded parallel resource use |
| C-18 | Portable project files, reproducible renders and shareable presets | 0.2–0.5 | IMPLEMENTED | Canonical schemas, source hashes, path migration |
| C-19 | OBS/streamer overlays and nonintrusive local control API | Beyond 0.4 | IMPLEMENTED | User demand, security, runtime cost required |
| C-20 | Automatic phoneme/word alignment (WhisperX/other) | 0.5 research | BLOCKED (G-01) | Compare with manual baseline; multiple languages/vocals |
| C-21 | Third-party player state or metadata integration | Future | DEFERRED (G-02) | No Spotify recording/lyrics/video sync violating policy |
| C-22 | Localization: EN + PT-BR | 0.4+ | IMPLEMENTED | i18n-ready strings early; multilingual lyric rendering in 0.1 |
| C-23 | No-Python installable Windows release | 0.4 | BUILT, not tested on a clean computer (G-03) | Nuitka/PyInstaller/Qt deployment benchmark |
| C-24 | Linux/macOS support | Future | PARTIAL: the tests pass on Linux in a container (G-12) | Windows-first packaging and TTY differences |
| C-25 | CLI diagnostics, JSON errors and build trace reports | 0.1–0.3 | IMPLEMENTED | `doctor`, validate and deterministic exit codes |
| C-26 | Developer automation API/presets in JSON; optional YAML | 0.2–0.5 | IMPLEMENTED | No embedded code/plugin execution |
| C-27 | Repair sync with transparent manual correction and undo/redo | 0.2–0.4 | IMPLEMENTED | Human authority; accidental overwrite recovery |
| C-28 | UX quality: empty states, keyboard focus, tooltips, microinteractions | All | IMPLEMENTED, no user study (G-04) | Measure with novice task study |
| C-29 | Developer tutorial, original demo, GIF/video samples | Each release | IMPLEMENTED: guide, tutorial, example and recordings | No protected music reused |
| C-30 | Assurance via Derivanta Framework/Engine and Assertiva | Each checkpoint | RUNNING | Not an application runtime dependency |
| C-31 | Real-time web/Spotify lyrics source, ripping, downloader or DRM bypass | None | OUT_OF_SCOPE | Rights/platform boundaries |
| C-32 | Web Studio: the short version of the program inside a browser, without a server | 0.6 | IMPLEMENTED, not tried in Safari or on phones (G-20) | Same reading of lyrics as the program; nothing leaves the browser |
| C-33 | Cloud account, online user library, hosted AI API | None initially | OUT_OF_SCOPE | Preserve offline/local-first |

## Definition of full product vs viable sequence
C-01 to C-30 and C-32 are the full vision. Scope grows only with user value and evidence, not feature counts.

## Functional mapping
FR-001→C-01; FR-002/003/004→C-02/C-06; FR-005→C-01/C-05; FR-006/007→C-03/C-04; FR-008/009→C-05/C-28; FR-010→C-07; FR-011/012→C-08/C-09; FR-013/014/017→C-10/C-11/C-12; FR-015/016→C-18/C-25; FR-018→C-15/C-16/C-27; FR-019→C-17/C-19/C-26; FR-020→C-20; FR-021→C-21, with Spotify restriction; FR-041/042→C-32. NFR-001–012 constrain all milestones. When a deferred capability becomes committed, create approved FR/NFR and tests.

