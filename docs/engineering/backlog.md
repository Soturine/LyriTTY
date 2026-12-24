# Executable backlog and traceability seed

**Original plan, kept as history.** LY-002 to LY-012 are done. LY-001 waits for the licence decision. LY-013 lacks the clean computer and the demo video, LY-014 lacks the user study, and in LY-015 only the alignment evaluation is blocked. Current work is in the [roadmap](../product/roadmap.md) and the [gap register](gaps.md).

| ID | CP | Deliverable | Links | Evidence to attach |
|---|---|---|---|---|
| LY-001 | 0 | Versioned architecture contract, license choice | NFR-011, ADR-001 | Reviewed decision and scope |
| LY-002 | 0 | Select Windows audio adapter prototype | FR-001,005 | Measured seek/pause position trace |
| LY-003 | 0 | Original generated WAV+LRC test fixture | NFR-008, R-01 | Fixture provenance and license |
| LY-004 | 1 | Strict LRC parser with duplicate tag/Unicode cases | FR-002,003,004 | Unit/property tests |
| LY-005 | 2 | Audio clock and absolute-time timeline | FR-005, NFR-002,003 | Injected jitter/seek replay |
| LY-006 | 3 | Responsive TUI with controls and reduced motion | FR-006,007,008 | Terminal capture, keyboard QA |
| LY-007 | 4 | CLI help/doctor and local run path | FR-009,016 | Fresh environment commands |
| LY-008 | 5 | Optional LRCLIB lookup, retry/caching/choice | FR-010 | 429, timeout and ambiguity tests |
| LY-009 | 6 | Enhanced word cues and offset persistence | FR-011,012,015 | Boundary/format tests |
| LY-010 | 7 | Golden logical snapshots | FR-013 | Frozen deterministic fixtures |
| LY-011 | 8 | Pixel renderer from logical frame | FR-013 | Baseline render/typography results |
| LY-012 | 9 | Safe FFmpeg muxer + 9:16 export | FR-014,017 | MP4 probe and A/V timing |
| LY-013 | 10 | Original demo, Windows build smoke test | NFR-009 | Published capture, logs and checksums |
| LY-014 | 11–13 | Desktop editor, timeline, installer and user study | FR-018 | Unscripted first-user results |
| LY-015 | 14–16 | Preset sharing, batch, overlay/ML evaluation | FR-019,020 | Benchmark and use-case evidence |

## Task template
Problem and persona; FR/NFR link; exact scope; acceptance tests; risk/legal implications; dependencies; alternatives; known out-of-scope; evidence artefacts and rollback.

## Definition of done
Functional behavior demonstrated with authorized files, tests pass, docs and examples updated, applicable security/accessibility check done, reproducible smoke test and attached logs; no unmeasured 'fast'/'accurate' claims. Docs-only planning commits are not shipped functionality.

## Proposed implementation PR flow
Branch `feat/<checkpoint>`, granular local commits, tests and captured evidence, PR into main, final merge only after review; no co-author trailers required. If CI unavailable due to billing, document `blocked` rather than `green`.
