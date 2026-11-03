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

## Engine static input contract
[examples/derivanta/traceability.json](../../examples/derivanta/traceability.json) matches `kind=derivanta-engine/traceability-input` and schema `0.1`. Initially all `verified_by` arrays are empty **on purpose** because LyriTTY has no tests. When adding a real test, link `tests/test_lrc.py::test_timestamps`; the Engine sees that file/symbol if within inspected scope and can report at most `TEST_DEFINED`. The Engine never executes the test. The Assertiva analysis and captured pytest/run evidence are separate.

## Status vocabulary
- PLANNED — story and acceptance defined.
- IMPLEMENTED_UNVERIFIED — code exists, no relevant execution evidence.
- TEST_DEFINED — corresponding test exists statically.
- EXECUTED_FAIL / EXECUTED_PASS — run outcome for exact SHA/env, not automatic requirement proof.
- PROTECTED_WITH_EVIDENCE — a human/agent has inspected oracles, edge cases and relevant boundary; qualified evidence attached, limitations stated.
- VALIDATED_WITH_USERS — appropriate independent usability/field verification (e.g., first-time Windows task).
- BLOCKED/UNKNOWN — missing capability, tool, rights, environment or evidence.
LyriTTY-local states do not claim to be the exact upstream Engine status enumeration. Conversion must preserve the lower-confidence meaning.

## Three anti-false-green questions
1. Which observable behavioral failure would make the test fail? (Assertiva may challenge this; inject negative controls/mutations.)
2. Does the test exercise the actual boundary (audio backend, FFmpeg, terminal, installed package) or a substituted fake?
3. Does the run correspond to the exact code/artifact/revision being claimed, including local dirty state and CI SHA?

## Traceability checkpoints
CP0: FR/NFR mapped to proposed architecture + known unknowns, no fictional tests.
CP1–CP4: add test paths after implementation and keep file paths stable or explicitly migrate.
CP5–CP10: timing, network failure, video export and codec evidence must include independent integration checks, not only unit mocks.
CP11+: GUI usability, keyboard/screen-reader/reduced-motion evidence and clean Windows packaging proof.
At every release, compute uncovered/untested requirement list and explain waivers; do not equate 100% links with 100% behavior coverage.

## Cross-tool correspondence
Engine finding fingerprint ↔ LyriTTY finding ID ↔ Assertiva candidate/report ID ↔ fix commit ↔ retest report. Do not rewrite source report IDs. Raw report attachments may be huge/private; use curated summaries and cryptographic hashes with restricted raw storage.
