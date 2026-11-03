# Incremental delivery roadmap

This is a planned sequence, **not** a release history. No dates or promises.

## CP0 — Baseline decisions and evidence
- Confirm target Windows 10/11 terminal support and Python version.
- Evaluate audio backend with seek/pause timing probes; select design.
- Decide licensing and source-code structure before importing dependencies.
- Acquire/generate **original** fixture audio/lyrics and Unicode/edge-case LRC samples.
- Lock schema v0 experimental, architecture/PRD traceability, minimal CI design.
- **Gate:** prototypes and reproducible notes, no production claim.

## v0.1 — Terminal Essentials
CP1: typed cue model, standard LRC parser, strict error handling, test matrix.
CP2: monotonic audio-position clock adapter, play/pause/seek, timeline evaluator.
CP3: minimal Textual/Rich UI, responsive resize, no-color fallback, three focused presets.
CP4: CLI play/doctor, end-to-end sample, docs, local package smoke test.
**Exit:** functional terminal playback, defined cue accuracy tests, no hardcoded song text. Avoid shipping renderer before clock correctness.

## v0.2 — Sync Engine
CP5: optional LRCLIB lookup with query match, cache, User-Agent, rate limiting and rights notices.
CP6: supported word-level timing, offset editor from CLI and robust seeking in gaps/overlaps.
CP7: replay/golden timeline fixtures, negative cases, versioned preset/project persistence.
**Exit:** repeated deterministic cue states after seek/pause and offline recovery.

## v0.3 — Creator Export
CP8: frame-time evaluation with independent rendering tests; SVG/Pillow/Qt image backend proof of concept (choose by benchmark).
CP9: safe FFmpeg subprocess invocation, vertical 9:16 output, audio mux, time alignment and cleanup.
CP10: documentation/demo video using original material; automated frame/audio probe and metadata tests.
**Exit:** export matches canonical timeline within measured acceptance window and installs reproducibly.

## v0.4 — Desktop Studio
CP11: PySide6 shell and import/drop flow; no duplicate domain logic.
CP12: timeline/offset editing, undo/redo, accessible live preview, export status.
CP13: independent clean Windows install/uninstall, five-user task study, UX correction.
**Exit:** real GUI can execute an import-to-video workflow without code.

## v0.5 — Advanced Creator
CP14: preset portability/versioning, batch jobs, optional OBS-friendly overlay.
CP15: evaluation spike for ML alignment with licensed samples and explicit compute/quality caveats.
CP16: profiling, cross-platform support if justified, security/privacy check.
**Exit:** no feature enters release solely based on hype.

## Later, conditional
Mac/Linux distribution; streaming metadata-only integrations if legally reviewed; multilanguage localization; public preset gallery with sandboxed data; automated regression video gallery. Re-evaluate after user evidence.

## Anti-scope-creep rules
No premature Go/Rust rewrite. No separate backend/server for local MVP. No automatic cloud uploads. No fabricated benchmark numbers. No requirement to finish all milestones to show value — v0.1 must already work. Every new feature requires a user story, risk note, test plan and measurable gate.

## Workflow proposal
For implementation use checkpoint commits on a feature branch, review and test locally, then PR/merge; CI should be configured only when it can run and billing/permissions are confirmed. Never present a blocked GitHub Action as a passed gate. Keep changelog and releases honest.
