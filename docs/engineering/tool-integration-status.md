# Tool integration state and honest capability table

| Integration element | At bootstrap | Evidence type | Exact next proof |
|---|---|---|---|
| Documentation references to Derivanta Constitution/Skill | Authored | DECLARED | Agent loads correct upstream files and records revisions |
| Derivanta Engine executable in LyriTTY environment | Unverified | UNKNOWN | `derivanta-engine --version` + captured stdout and exit |
| Engine inspect/evaluate executed on LyriTTY | Not run | NOT_EXECUTED | Persist source SHA, inspected scope, CLI report and exit |
| Static Engine traceability input | Authored, unexecuted | DECLARED | Validate against versioned engine and inspect resulting state |
| Assertiva Skill installed in Claude/Codex | Unverified | UNKNOWN | Show skill resolution and version without inventing |
| Assertiva CLI installed and executed on LyriTTY | Not run | NOT_EXECUTED | Captured `--version`, report, exit, source SHA |
| Assertiva live tests/mutation on LyriTTY | Not applicable yet; no code or suite | BLOCKED_BY_MISSING_PRODUCT | Implement tests, consent to isolated execution, capture results |
| Agent synthesis/dispositions of reports | Protocol authored only | DECLARED | Per-CP ledger with confirmed/false-positive/unknown |
| Dogfood feedback in upstream repos | None from LyriTTY | NOT_SUBMITTED | Reproduce credible upstream defect and obtain authorization |
| GitHub Actions CI for product | Not configured / not run | NOT_EXECUTED | Workflow and actual matching SHA run status |
| Native installer, audio/video benchmark | No program | NOT_EXECUTED | Clean Windows install + ffprobe/dynamic trace |

## Source pin comparison
Document review pins live in [governance](../governance/derivanta-adoption.md). If upstream main or release changes, record fresh SHA and reevaluate before executing. This table is the authoritative state of tool integration, replacing overconfident statements in presentations.

## Safe invocation
The [runbook](assurance-runbook.md) documents current CLI. The provided PowerShell script is static Engine-only, optional and not executed here. Never equate its produced report with test success. Execution/provisioning remains under original tool consent and authority.
