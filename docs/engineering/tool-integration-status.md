# Assurance tools: what has actually run

State on 2026-12-25. Results and decisions are in the [latest audit](../audits/CONSOLIDATION_2026-12-25.md) and in the [first one](../audits/IMPLEMENTATION_2026-12-24.md).

| Tool or check | State | Evidence |
|---|---|---|
| Derivanta Skill and Framework | Read and applied | Pin recorded by the Engine: `97a9f0a0f976` |
| Derivanta Engine 0.1.0 (`e0e9d819`, then `b8d92d6f`) | OBSERVED: ran before and after the implementation, and for rc2 | `inspect` with the traceability file, exit 0 both times |
| Assertiva 1.3.7 | OBSERVED: static audit before; static audit and isolated test run after, and for rc2 | See the audit for exits and scope |
| Mutation testing (`mutmut`, in a container) | OBSERVED on five modules, by hand; it is not part of `verify.py` | [Audit](../audits/CONSOLIDATION_2026-12-25.md#mutation-testing) |
| `tools/check_browsers.mjs` | OBSERVED: real browsers use the page and a program checks the video. Run by hand, needs Playwright | [web/README.md](../../web/README.md) |
| `pip-audit` | OBSERVED once, by hand | [Audit](../audits/CONSOLIDATION_2026-12-25.md) |
| Assertiva `improve` | Not used | Nothing was approved on the owner's behalf |
| `scripts/verify.py` | The project's own check | [Execution ledger](execution-ledger.md) |
| GitHub Actions | NOT_CONFIGURED | No workflow exists, so there is no CI result to cite |
| Installation on a clean computer | NOT_EXECUTED | [G-03](gaps.md) |

None of these tools approves its own suggestions. A finding becomes a change only after someone has checked it against the code.

Commands are in the [runbook](assurance-runbook.md).
