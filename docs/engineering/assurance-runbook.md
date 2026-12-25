# Derivanta + Engine + Assertiva: operational assurance loop

**Owner:** LyriTTY engineering. **Status:** executed on 2026-12-24 (see the [audit](../audits/IMPLEMENTATION_2026-12-24.md)). Sentences below that say nothing has run describe the bootstrap. This is a playbook for an authorized agent on a real local checkout, not evidence that tools ran. Prefer current upstream CLI help over stale examples.

## 0. Preflight and capability check
- Record `git rev-parse HEAD`, `git status --porcelain`, `git remote -v`, Python version, OS, CPU, artifact source and tool versions.
- Read [AGENTS](../../AGENTS.md), checkpoint task/FR/NFR links, [Derivanta authority](../governance/derivanta-adoption.md), [data/CLI contract](../architecture/data-and-cli-contracts.md).
- Use separate local checkouts or compatible installed wheels of Derivanta-Engine and Assertiva. The Framework is documents; it does not require installation to be applicable.
- Inspect licenses and source safety before running downloaded third-party binaries/tests. Local virtualenv is isolation for dependencies, **not** a machine sandbox.
- If something is not installed or allowed, mark `BLOCKED`/`NOT_RUN` with reason. Never produce synthetic success reports.
- Versions used on 2026-12-24: Engine 0.1.0 at `b8d92d6f`, Assertiva 1.3.7 at `f4bd3a5d`. Check the current ones first.

## 1. Derivanta agent analysis (semantic)
The agent selects applicable workflows based on user intent, risk, and task scope, not a monolithic checklist: (a) problem/DoR, (b) requirements/architecture, (c) quality threats, (d) implementation slice, (e) test/retest, (f) release. The agent checks source/version freshness, contradictions, missing requirements, overengineering, dependency fitness and UX. Write findings that tools did **not** detect too; the agent is not a passive CLI operator.

## 2. Derivanta Engine (deterministic static instrument)
Reference: [Engine README](https://github.com/Soturine/Derivanta-Engine/blob/main/README.md), [CLI](https://github.com/Soturine/Derivanta-Engine/blob/main/src/derivanta_engine/cli.py) (private repository, [access needed](../governance/derivanta-adoption.md)). Example Windows PowerShell commands **assume executable is installed and PATH/venv configured**:

```powershell
$project = "C:\path\to\LyriTTY"
$framework = "C:\path\to\Derivanta"
$env:PYTHONIOENCODING = "utf-8"
derivanta-engine --version
derivanta-engine inspect $project --maintainability
derivanta-engine inspect $project --traceability "$project\examples\derivanta\traceability.json"
derivanta-engine evaluate --input "$project\examples\derivanta\evaluation-request.json" --repository $project --framework $framework
```

For machine-readable outputs, use a runner that preserves the process' stdout bytes and exit code (e.g., `tools/run-static-assurance.ps1`). **Windows PowerShell 5.1 shell redirection can produce UTF-16 and invalidate subsequent JSON imports**. Do not pipe commands to `tee`/`tail` then claim that pipe exit equals engine exit.

Additional Engine capabilities, after baseline: `--format json`, `--fail-on medium --on-unknown fail`, `--exclude` with scope disclosure, `compare baseline.json current.json --triage ledger.json`, optional `--sarif`. Compare findings only with comparable targets and scope; `ABSENT` under a changed/incomplete scope is not proof of fix. Engine **never runs LyriTTY tests**. A static requirement-to-test link is no stronger than `TEST_DEFINED`.

`examples/derivanta/traceability.json` links requirements to real tests, and a unit test keeps the links valid. An Engine report about it still says only that the tests exist.

## 3. Assertiva (test effectiveness; run only if authorized)
Reference: [Assertiva README](https://github.com/Soturine/Assertiva/blob/main/README.md), [Skill](https://github.com/Soturine/Assertiva/blob/main/SKILL.md). Use an installed release wheel in a separate venv, without global PATH changes. Skill needs to be installed/linked into the *agent's* skill location to be activated; repository links alone do not activate it.

```powershell
assertiva --version
assertiva audit "C:\path\to\LyriTTY"                 # static, no tests run
# After reviewing project source, obtaining authorization, and having tests:
assertiva audit "C:\path\to\LyriTTY" --execute
# After recording a safe baseline and confirming mutation tool availability:
assertiva audit "C:\path\to\LyriTTY" --execute --mutate src/lyritty/domain/timeline.py
# To qualify proposed test improvements (NOT apply to original):
assertiva improve "C:\path\to\LyriTTY"
```

Check that the paths in the mutation example exist before using them. Assertiva runs project tests in a disposable copy with `--execute`; that copy can still access local resources and must not be called a security sandbox. Runtime provisioning, container/unknown steps require separate consent. Never run project test commands directly inside working tree merely because a static audit suggested them. Do not invoke `improve --approve` without the user's explicit approval of **specific change IDs**. The project's development agent may fix product code separately under its own scoped authorization, but that is **not** an Assertiva-approved change.

When there is no source/test suite (as now), static audit might inventory docs but cannot grade the future tests. Record `NOT_APPLICABLE_YET` for runtime coverage/mutation until code arrives.

## 4. Correlation, not automatic acceptance
The agent reads Engine and Assertiva outputs **plus** code/tests/requirements, classifies each material result and discovers missing findings:
- **CONFIRMED:** reproduced with exact baseline, relevant behavior or documentation inspected.
- **PARTIAL/CONTEXTUAL:** signal real but impact/scope different.
- **FALSE_POSITIVE:** minimal counterexample demonstrates wrong claim.
- **NOT_REPRODUCED:** attempt and limits recorded; not automatically false.
- **UNKNOWN/BLOCKED:** missing authority, runtime, versions or evidence.
- **OUT_OF_SCOPE:** valid concern but not for present checkpoint.

Rank by user harm, affected invariants, regression risk and reversibility — no synthetic aggregate score. A low-severity report with a missed catastrophic edge is not good assurance.

## 5. Correct and retest loop
A. Establish last-known-qualified revision; reproduce finding in controlled conditions.  
B. Make smallest coherent fix in LyriTTY or add a failing regression/negative control.  
C. Execute affected unit/integration/UX checks where permitted.  
D. Re-run same Engine inspection scope and compare **comparable** reports; re-run Assertiva in disposable copy to check actual test protection.  
E. If mutation testing is relevant, compare exact mutant/operator/fixture across before/after, label survival and timeout accurately.  
F. Report both protections gained and lost, rejected findings, open risks and all execution exit codes.  
G. Run broader/release gate at milestone, check packaged Windows app separately; a green unit suite does not prove audio/video synchronization.  
H. Commit with exact trace to FR/NFR, finding IDs and evidence; repeat until high-impact blockers closed or explicitly accepted as risks.

**Important:** As of bootstrap nothing above has been executed. Documentation checks or future CI YAML cannot be represented as running builds.

## 6. Output retention
Raw tool reports, source logs, zipped copied workspaces and local media **stay outside Git by default**, under ignored `.local/assurance/<run-id>/`. Commit *curated* and redacted evidence summaries, sanitized fixtures/hashes and assessment only when they add reproducibility. Suggested:
```text
.local/assurance/<UTC-run-id>/
  context.json
  derivanta-inspect.stdout.json
  derivanta-inspect.stderr.txt
  assertiva-audit.stdout.txt
  assertiva-audit.stderr.txt
  (tool-generated report paths, if available)
docs/audits/<milestone>/
  RUN_MANIFEST.md
  FINDINGS.md
  FIXES_AND_RETESTS.md
  DOGFOOD_FEEDBACK.md
```
Never invent files, fill in fabricated SHA256, or commit copyrighted audio. Include report hashes and exact revision for comparisons, as in Derivanta Engine's own dogfood examples.

## 7. Capability boundaries / CI
An Engine inspect does not run pytest. Assertiva static audit does not run tests. A workflow config is DECLARED until provider run ID/head SHA confirmed. GitHub Actions billing/blocking = BLOCKED; substitute recorded local evidence but never relabel it as CI. Use gates proportional to checkpoint and release risk.
