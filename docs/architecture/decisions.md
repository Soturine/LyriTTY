# Decision register (ADRs)

This is a **proposed** rationale register, not a record of implemented production choices.

## ADR-001 Python-first core — proposed
**Why:** one cohesive stack with approachable packaging, available Textual/Rich/Qt libraries and testing; avoids premature multi-language maintenance. **Tradeoff:** slower frame rendering than optimized native approaches, Qt/Python packaging complexity. **Alternatives:** Go (good for binaries/TUI), Rust (performance/robustness), Node/TS (strong UI ecosystem). **Revisit:** after measured v0.3 bottlenecks, not perceived slowness.

## ADR-002 Absolute-time deterministic evaluator — proposed
**Why:** supports seek/pause/replay/video and explicit sync tests. **Alternative:** print/sleep loop; rejected for cumulative drift and difficult non-linear playback.

## ADR-003 Offline local files first — proposed
**Why:** works without accounts, reduces privacy and API dependencies; good personal music demos. **Tradeoff:** harder first-time lyrics discovery; optional LRCLIB in v0.2.

## ADR-004 TUI first, desktop later — proposed
**Why:** retains inspiration and proves core before GUI. **Risk:** CLI-only early adopters; counter by README GIF, one-command example and straightforward keyboard controls.

## ADR-005 FFmpeg encoding, not a full DAW — proposed
**Why:** mature ecosystem for standardized video. **Risks:** subprocess safety, codec patent/licenses, distribution, A/V sync; must be verified.

## ADR-006 Versioned data-only presets — proposed
**Why:** portability and security; no plugin-code execution. **Tradeoff:** effects less arbitrary; expose controlled motion primitives instead.

## ADR-007 Streaming services out of initial scope — proposed
**Why:** legal/API restrictions and fragility. Metadata-only connectors may later be separately assessed; never silently synchronize a Spotify recording to visuals.

## ADR-008 Documentation before huge implementation — accepted for project bootstrap
No functional code or success claims before tests and running demos. Benchmarks require hardware and methodology.

## Alternatives to benchmark
- Playback: Qt Multimedia vs python-vlc vs miniaudio wrapper (licensing/latency seek/Windows).
- Frame generation: Qt offscreen/Pillow/SVG + FFmpeg; typography/emoji quality vs throughput.
- TUI: Textual vs Rich live layout; input/resizing/accessible behavior on Windows.
- Installer: Nuitka/PyInstaller/Qt deployment; cold-start, size, antivirus flags and bundled codec licensing.
Record results in PRs with environment versions before committing irreversible architecture.
