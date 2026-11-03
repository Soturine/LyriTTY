# Bootstrap audit — product/design and assurance integration

**Date:** 2026-11-03. **Scope:** LyriTTY `main` at `a7ea70f4249b2c85ed83961a7e9006ec8277a6fc` (15 markdown files), plus targeted inspection of authoritative file documentation in Derivanta `218761db...`, Derivanta-Engine `17fa564f...`, Assertiva `2618d95c...`. **Mode:** manually compared documentation and verified repository Git tree through GitHub connector. **Not run:** Derivanta Engine executable, Assertiva executable, tests, packaging, CI or runtime benchmarks. **No source code exists in the inspected LyriTTY baseline.**

## Findings and dispositions

| Finding | Source and observation | Impact | Status | Action in this documentation change |
|---|---|---|---|---|
| LYR-B-001 | LyriTTY README/quality docs name tools but do not prescribe complete execution/review/dogfood loop | High — tooling may be ceremonial | CONFIRMED from document comparison | New AGENTS, assurance runbook, dogfood protocol, agent flow |
| LYR-B-002 | No explicit authority mapping of LyriTTY decisions to Derivanta Constitution and profiles | High — inconsistent future agent choices | CONFIRMED | Governance owner map with upstream SHA baseline |
| LYR-B-003 | No complete functional capability inventory for earlier TikTok/visualizer/studio discussions | Medium — visual features lost between plans | CONFIRMED | Capability catalog with statuses and FR mapping |
| LYR-B-004 | No machine-readable traceability input or current-state honesty on missing tests | Medium — static link interpreted as tested | CONFIRMED | Honest JSON seed: `verified_by: []` |
| LYR-B-005 | Cross-project upstream feedback loop lacked ownership, reproduction and no-auto-apply restrictions | High — false positives or unsafe cross-project edits | CONFIRMED | Four-lane feedback and evidence ledger |
| LYR-B-006 | Native Windows encodings, exact process exit, CI SHA and consent gates absent from commands | Medium — misleading reports | CONFIRMED | PowerShell runner and runbook notes |
| LYR-B-007 | Competitor review was limited to README/reference documentation, not full source/test/benchmark reproduction | Medium — superiority not established | OPEN RESEARCH GAP | Explicit benchmark/competitor review gates, no made-up results |
| LYR-B-008 | Python-first backend choice and 50ms sync goal lack real data | High to engineering choice | OPEN VALIDATION GAP | Performance spike and conditional ADRs |
| LYR-B-009 | Actual agent Skill/MCP activation on user's local environment is unconfirmed | Medium | UNKNOWN | Instructions to inspect installed skills and verify CLI versions |
| LYR-B-010 | No application source/test suite/assets and no code-level fitness evidence at baseline | Fundamental | CONFIRMED | Runtime tests deferred honestly; CP0 implementation needed |

## Important upstream observations
- Derivanta Constitution explicitly distinguishes legal/approved product contract authority, proportionality, scoped evidence, exact revision and agent non-self-validation. Its Framework Skill governs agent reasoning; it is not an executable app.
- Engine README/CLI support static `inspect`, `evaluate`, `compare`, traceability, maintainability candidates and MCP read-only tools. It never executes target tests. Exit 6 means indeterminate under a partial strict gate; an absent finding under changed scope is not evidence of remediation.
- Assertiva v0.10.1 SKILL describes agent-led source/test reasoning combined with CLI static and `--execute` disposable-copy runs. `improve` only proposes candidates; `--approve` requires explicit human approval. Engine/tool report does not substitute judgment.
- Engine's M3 dogfood records Assertiva false-positive candidates with reproducers and upstream intake. This demonstrates the *pattern*, not that LyriTTY has already performed any cross-repo dogfood.

## Remediation classification
Documentation changes in this commit are **DECLARED/RECORDED**. No source feature, test protection, automatic loop or real tool execution has been completed. The bootstrap is not a product quality certification. Do not mark LYR-B-007/008/009/010 closed until real evidence is captured.

## Next verifiable actions
1. CP0: original synthetic test fixture, audio adapter comparison, license decision, Windows environment, schema validation.
2. Install/activate tools per their current upstream docs in separate local envs; capture `--version` and static reports with exact exit and SHA.
3. For real code at CP1–CP4, execute isolated tests, run Assertiva audits, inspect Engine findings, assign disposition and retest.
4. Publish only sanitized run manifest, findings and improvements; consider upstream PRs **only if a real tool/Skill defect is reproduced and owner authorizes write**.
