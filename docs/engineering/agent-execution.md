# Agent execution, review and checkpoint handoff

This is the exact **workflow expectation** for Claude/Codex/other coding agents working on LyriTTY when the owner grants repository execution permission. It coordinates but does not replace the installed Derivanta/Assertiva Skills, user authorization or their source policies.

## Autonomous work, bounded by approvals
The agent may read, plan, implement, commit and locally test within the authorized LyriTTY scope; should not stop at every trivial question. It **must** stop where the user or tool requires separate approval: installing/running untrusted binaries, provisioning systems, container/unknown commands, applying Assertiva improve change IDs, cross-repo writes, external publication and destructive actions. No automation/skill can create authority from a README.

### Before a checkpoint
1. Establish Git HEAD, branch, tracked/untracked status and preexisting changes. Preserve user changes.
2. Load relevant AGENTS+requirements+ADRs and task-specific Derivanta workflow. Record source SHA/profile versions, not a huge pasted constitution.
3. Identify product invariant(s), failure scenarios, specific FR/NFR, acceptance oracle, scope limits and rollback.
4. Baseline existing tests/results only with valid execution permission; if unavailable, mark pending.
5. Split oversized work into coherent vertical changes. Do not ask for confirmation merely to continue low-risk implementation.

### During
6. Implement minimal logical feature across layers, avoid duplicate sync models and speculative ML/Go rewrites.
7. Write positive, negative, property/integration tests proportional to criticality. Prefer tests that would fail on realistic defects.
8. Run checkpoint verification and audit loop in [runbook](assurance-runbook.md) using available installed tools and proper authorizations; use static checks if runtime not permitted.
9. Inspect outputs; confirm tool findings against code/requirements. For real gaps, fix and rerun. For tool defects, prepare independent fixture and dogfood [protocol](dogfood-protocol.md). Explicitly separate product and instrument work.
10. Preserve evidence with exact revision/hash, scope, commands and exits; note environmental blocks without relabeling.

### Completion & handoff
11. Ensure DoD: acceptance demonstrated, no silent ignored blocker, changed contracts/docs, meaningful tests, security/accessibility where relevant, preserved non-goals.
12. Commit by checkpoint, reconcile branch with integration target; push only when authorized. If user's workflow says final push to main after checkpoints, do not push every intermediate commit as a substitute. Never add AI co-author trailers.
13. At milestone, perform broader tests/audits, verify remote commit and CI runs by SHA. Blocked CI stays blocked. Release only qualified artifacts.
14. Provide a concise handoff: **revision, completed/attempted, tests and exit codes, Engine/Assertiva versions and outputs, confirmed/rejected/unknown findings, open gaps, next checkpoint, remote status**. An agent running out of context resumes from this, not inferred chat history.

## Risks and ownership
- Product logic false green: LyriTTY ownership even if Assertiva missed it.
- Inspect false positive or false negative: Engine ownership, after independent confirmation.
- Skill instructions too broad/inapplicable: Derivanta or Assertiva Skill owner depending on source.
- Upstream patch requires original repo's tests, review and approval. Do not merge upstream output blindly into LyriTTY, or report feedback as applied.

## Practical report template
```markdown
### CP<n> – <scope>
- Baseline / HEAD / clean status:
- Requirements / ADRs:
- Changed files and commit(s):
- Local tests executed (command, exit, environment):
- Derivanta Engine (version, report, scope, exit):
- Assertiva (version, mode, report, exit):
- Agent's own findings (including things tools missed):
- Dispositions: confirmed / false-positive / partial / unknown:
- Regression/mutation control and retest:
- Dogfood candidates by owner (LyriTTY / Derivanta / Engine / Assertiva):
- Risks, waivers, blockers:
- Next action and gate:
- Push / PR / CI SHA verification:
```

## Anti-patterns
Do not claim all tests are good because coverage is high; do not trust agent-generated assertions without independent fault injection. Do not run Engine `inspect` then call the app validated. Do not create empty multi-stack scaffolding for later waves. Do not commit artifact dumps with private audio. Do not push direct to unrelated repos because a scanner suggests a patch. Do not confuse "documented" and "implemented".
