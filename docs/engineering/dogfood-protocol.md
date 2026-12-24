# Bidirectional dogfood and feedback protocol

**Goal:** strengthen LyriTTY **and**, when warranted, Derivanta, Derivanta-Engine and Assertiva by testing the tools on a real evolving consumer. This is not automatic cross-repository write permission.

## Four independent feedback lanes
| Lane | Question | Owning repo | Typical response |
|---|---|---|---|
| P: LyriTTY product | Is the app broken, weakly specified, unusable or under-tested? | LyriTTY | Fix product code/docs/tests, local regression |
| F: Framework / Constitution / Skill | Did relevant Derivanta guidance miss, contradict or overprescribe this real scenario? | Derivanta | Propose profile/workflow improvement with reproducible cross-project consequence |
| E: Engine | Did deterministic inspection miss a reproducible supported structure, misstate evidence or generate wrong identity/gate? | Derivanta-Engine | Minimal reproducible repo, source/output/expected report, candidate correction |
| A: Assertiva | Did the engine/Skill miss a false green, produce false positive, mishandle mutation/CI, or fail to recognize a meaningful oracle? | Assertiva | Fixture test, baseline vs candidate, exact CLI/version/report, independent evaluation |

## Agent disposition loop
1. Capture *instrument and version*, exact target SHA, scope/exclusions, inputs, command, process exit, stdout/stderr, report path/hash and selected subset.
2. Read actual source + tests + requirements for each material finding. Confirm, contextualize, reject or leave unknown; do not let the tool triage itself.
3. Separate **target defect** from **instrument defect**: e.g. missing line-boundary test is LyriTTY's gap; Assertiva failing to recognize an existing direct boundary assertion is potential Assertiva false positive; Engine calling an unknown test `EXECUTED` is an Engine contract failure.
4. For a tool defect, build a small synthetic fixture with no private content, ground *expected* against the tool's documented contract and show *observed* at exact version.
5. Record behavior before and after fix. Compare to prior equivalent runs, preserve scope, account for old findings that disappeared due to changed exclusions/versions.
6. Write impact/priority (P0–P3), confidence and limitations separately from provenance (OBSERVED/DECLARED/INFERRED/UNKNOWN).
7. Agent proposes patch/PR to the **owning upstream repo only when authorized**. Never silently copy policy into LyriTTY or mutate Derivanta's Constitution based on one example.
8. Attach link to original LyriTTY finding, upstream issue/PR if created, resolution, cross-project lesson, and follow-up test.
9. On a later LyriTTY checkpoint, retest updated tool version. If tool result changes without code changes, classify instrument drift. Retain historical run for comparison.

## Dogfood quality standards
- At least one positive and one negative control per material new heuristic when feasible.
- Deliberately broken code must be in disposable fixtures/workspaces, not pushed to main.
- Test quality measured by whether it detects relevant defects; do not optimize for finding count or coverage percentage alone.
- Reports cannot be self-authenticating; original source code, oracle, test output and independent review are distinct.
- Do not label a change `FIXED` solely because finding vanished after an ignore rule. Distinguish CONFIRMED, FALSE_POSITIVE, UNCERTAIN, and tool-side FIX_PENDING.
- No speculative upstream issue spam; one credible issue with exact reproduction beats ten low-value guesses.

## Expected feedback package (machine-readable template at ../../examples/assurance/dogfood-feedback-template.json)
```text
finding ID + owner + source tool/version
  -> observed behavior + source lines/test IDs + environment
  -> expected behavior + spec/contract
  -> reproducible fixture + commands + exits + report hashes
  -> severity/impact + confidence + alternative explanations
  -> target fix / instrument fix / both / none
  -> patch or issue/PR if authorized
  -> retest on identical scope, evidence diff, retained limitations
```

## Cross-project improvement without conflating owners
- LyriTTY must not import Derivanta Engine's architecture wholesale into a music app; keep runtime dependency optional (development assurance only).
- A bug in Assertiva does not imply LyriTTY's tests are safe; check manually until fixed.
- If both tools report the same symptom, deduplicate by causal mechanism while keeping both original source report IDs.
- The Framework's stable universal rules must not be rewritten for a single product-specific corner; prefer profile/tool updates, with rationale and minimal cross-project reproducer.

## Provenance and privacy
Never publish real proprietary songs/lyrics, local user paths, tokens or private project data. Synthetic fixture metadata and sanitized code are preferred. Mark where redaction prevents direct reproduction. A GitHub issue/PR from the agent is an external write requiring user authorization; documented intention is not a created issue/PR.

## Cadence
Run relevant assurance after a coherent checkpoint, before a release candidate, and after a meaningful tool upgrade. Do not force full re-audit on every trivial typo. For each milestone publish a short curated dogfood ledger plus raw report references; record BLOCKED and NOT_RUN honestly.

## Upstream exemplars reviewed
- [Engine M3 Assertiva dogfood](https://github.com/Soturine/Derivanta-Engine/blob/main/docs/audits/m3/ASSERTIVA_DOGFOOD.md)
- [Engine M3 feedback](https://github.com/Soturine/Derivanta-Engine/blob/main/docs/audits/m3/ASSERTIVA_FEEDBACK.md)
- [Assertiva intake](https://github.com/Soturine/Assertiva/blob/main/docs/assurance/DERIVANTA_ENGINE_M3_DOGFOOD_INTAKE.md)
- [Framework cross-project learning](https://github.com/Soturine/Derivanta/blob/main/docs/governance/CROSS_PROJECT_LEARNING.md)

The Derivanta and Engine links lead to private repositories and [need access](../governance/derivanta-adoption.md).

These are examples of past runs in **other** projects, never evidence that LyriTTY's future workflow has already happened.
