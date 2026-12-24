# Assurance tools: what has actually run

State on 2026-12-24. Results and decisions are in the [audit](../audits/IMPLEMENTATION_2026-12-24.md).

| Tool or check | State | Evidence |
|---|---|---|
| Derivanta Skill and Framework | Read and applied | Pin recorded by the Engine: `97a9f0a0f976` |
| Derivanta Engine 0.1.0 (`e0e9d819`) | OBSERVED: ran before and after the implementation | `inspect` with the traceability file, exit 0 both times |
| Assertiva 1.3.7 | OBSERVED: static audit before; static audit and isolated test run after | See the audit for exits and scope |
| Assertiva `improve` | Not used | Nothing was approved on the owner's behalf |
| `scripts/verify.py` | The project's own check | [Execution ledger](execution-ledger.md) |
| GitHub Actions | NOT_CONFIGURED | No workflow exists, so there is no CI result to cite |
| Installation on a clean computer | NOT_EXECUTED | [G-03](gaps.md) |

None of these tools approves its own suggestions. A finding becomes a change only after someone has checked it against the code.

Commands are in the [runbook](assurance-runbook.md).
