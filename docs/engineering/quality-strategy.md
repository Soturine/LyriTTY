# Quality, testing and benchmarking strategy

This is the strategy. What actually ran is in the [execution ledger](execution-ledger.md), and numbers are in [measurements](measurements.md). Run it with `python scripts/verify.py quick|full|release`.

## Risk-driven test pyramid
- Unit: timestamp parsing/precision, multi-tag lines, metadata, BOM/CRLF, malformed files, Unicode graphemes, cue overlap and gap semantics, offsets, preset validation.
- Property/fuzz: time ordering, stable parse, seek idempotence, replay invariants, random invalid input/large files.
- Integration: fake audio clock vs real audio adapter; LRCLIB status/429/timeouts/cache; renderer adapter receives identical logical snapshots.
- System/e2e: run CLI with original generated audio fixture; keyboard flows in Windows Terminal; produce 9:16 MP4; ffprobe duration/fps/audio track and expected cues.
- Exploratory: accessibility, resizing, narrowed terminal, fallback fonts, no-color, disabled network, low resources and interrupted export.
- Distribution: Windows clean machine no Python, installer, uninstall, code signing plan, security warnings, dependencies and codecs.

## Fixture set
100ms test tone patterns; synthetic monotonic time traces; short original lyric verses with known timestamps; UTF-8 composed/decomposed accents; CJK, RTL and emoji variation; empty file; huge file; simultaneous cues; end-of-song silence; corrupted audio; metadata mismatch; invalid manifest; malicious paths. License all fixtures openly and keep copyrighted recordings out of Git.

## Timing methodology
Report parse-to-state logic separately from audio-device and video mux latency. Capture an independent reference position from playback backend, expected cue boundaries, TUI logical state event times, rendered MP4 frame timestamps, and FFprobe metadata. Compute mean/p50/p95/max absolute error; list device, OS, backend, codec, FPS and exact fixture. Use at least multiple repeat runs and include failed ones. First controlled aspiration: <=50ms positioning (depending on 30fps quantization), **not a claimed property**. Avoid pixel-byte determinism across OS/fonts/codecs.

## Quality gates
Q0: each requirement FR/NFR has test IDs and planned acceptance.
Q1: parser + clock tests pass locally; no baseline regressions; no external network for unit tests.
Q2: end-to-end local playback tests, seek/restart, word timing, keyboard.
Q3: MP4 correct output dimensions/duration/audio + independent timing analysis; cleanup failure tested.
Q4: clean Windows install and usability test; public demo is produced from original music only.
Q5: dependency/license audit, no known high-risk path injection, SBOM where supported.
All gates need preserved logs and evidence; passing pytest alone cannot prove A/V sync or usability.

## Mutation and dogfood
Consider mutation testing for timestamp boundaries, offset signs, cue selection and validation branches. A future Assertiva audit may detect weak tests, redundant cases, false greens and dependency drift; retain its raw output separately, never treat an external test tool as proof of product correctness on its own. Add regression fixtures for every reported bug.

## Performance
Measure cold start, RAM, peak CPU, frame render fps, ffmpeg encode wall time, terminal redraw p95, seek-to-state latency, disk space, binary size, optional lookup failure recovery. Do not invent target throughput without hardware baseline. Record results as JSON/Markdown in later benchmark reports.

## Security reliability
No shell construction from untrusted files, no external scripts from themes, timeout/rate limits, atomic output, cancel token, safe temporary paths, CI using minimal permissions, dependencies pinned. Fuzz inputs and inspect FFmpeg logs for sensitive information.

## CI philosophy
GitHub Actions only when available and tested; if billing blocks it, mark as blocked and preserve local runs. Matrix Windows then Linux only after compatibility proof. Never claim a workflow succeeded without actual run/status verification.

## Traceability examples
FR-002 -> UT-LRC-001...; FR-005 -> INT-CLOCK-001 and E2E-PLAY-001; FR-013 -> UT-FRAME-001 and SNAP-TIME-001; FR-014 -> E2E-VIDEO-001 + BENCH-AV-001; NFR-004 -> SEC-PRESET-001.
