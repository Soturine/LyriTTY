# Derivanta governance applied to LyriTTY

**Status**: applied during the implementation of 2026-12-24; runs and versions are in the [audit of 2026-12-24](../audits/IMPLEMENTATION_2026-12-24.md). **Pins below reviewed**: 2026-11-03. The upstream documents are normative in their own projects; this file records the LyriTTY-specific application and does **not** copy or override their rules.

## Owners and pinned discovery baseline

| Role | Canonical project | Inspected main SHA | Authority |
|---|---|---|---|
| Universal engineering guidance | [Derivanta](https://github.com/Soturine/Derivanta) | `218761dbd7ce78809ace0ae2c03ee23adf9b406b` | Constitution, Skill, workflows; not executable application |
| Mechanical evidence and conformance | [Derivanta-Engine](https://github.com/Soturine/Derivanta-Engine) | `17fa564fb944c4c7f09a4d1ae33b92673b363ff3` | Read-only inspection, declared-vs-observed evaluation, traceability, comparison |
| Test suite quality and candidate improvements | [Assertiva](https://github.com/Soturine/Assertiva) | `2618d95caa662e27de443b099d39dcd912a1b875` (v0.10.1 release context) | Agent-led auditor Skill + CLI evidence; no self-approved changes |
| Consumer product | LyriTTY | baseline `a7ea70f4249b2c85ed83961a7e9006ec8277a6fc` | LyriTTY's approved FR/NFR/ADRs under higher constraints |

Upstream references are **historical audit pins**, not forever-lock constraints. Every consequential run records actual installed versions/SHAs and assesses changed upstream semantics. Follow the Framework's own pinned-Framework drift logic in Engine; do not pretend the Engine SHA itself constitutes proof of matching the Framework.

**Access:** Derivanta and Derivanta-Engine are private repositories. Links to them, here and in other documents, answer "not found" to anyone without access. Assertiva is public. Nothing in them is needed to install, use or test LyriTTY.

## Normative authority applied
From [Engineering Constitution](https://github.com/Soturine/Derivanta/blob/main/constitution/ENGINEERING_CONSTITUTION.md) and [Authority and Exceptions](https://github.com/Soturine/Derivanta/blob/main/constitution/AUTHORITY_AND_EXCEPTIONS.md): law/authorization/safety + approved product contracts take precedence over generic guidance; material conflicts require an explicit decision; a tool result never becomes normative source automatically. Derivanta recommends proportionality and a simplest-adequate solution, not ceremony.

## Context-specific applicability and evidence map

| Constitution domain | LyriTTY risk/context | Canonical local owner / proof expected |
|---|---|---|
| §§4–8 user agency, problem, proportionality, freshness | Real creators need easy import/export; APIs/codec versions change | vision, UX spec, ADRs, source register; comparative experiments |
| §§9–12 domain, boundaries, data/state | Time-coded media, fonts, separate adapters | PRD, system design, manifest + cue contracts |
| §§13–17 correctness, verification, evidence, provenance | A/V drift, duplicate timestamps, seek, "green" gaps | timeline/rendering spec; assurance runbook and trace matrix |
| §§18–19 refactor/compatibility | Format and preset migrations | ADRs, explicit schema versions, golden fixtures |
| §§20–22 security/privacy/safety | External lyrics, untrusted media, filesystem/FFmpeg, copyright | risks and compliance + input threat tests |
| §§23–30 reliability, resource, performance, UX/accessibility | Windows terminal, encoding, memory/CPU, reduced motion | UX, quality strategy, benchmarks and release smoke |
| §§31–35 docs, project flow, CI/release, audits | Docs-to-code drift, conditional CI availability | AGENTS, backlog, checkpoints, evidence records |
| §§36–38 tech decisions | Python/Go/Rust, audio backend, renderer choice | ADR tradeoffs + measured spike, not stack preference |
| §§39–43 agents, exceptions, learning | Autonomous edits, misleading scanner findings, feedback loops | agent execution, dogfood protocol, ADR waivers |

## Derived specialist profiles (load selectively, not wholesale)
Relevant Framework owners:
- [Requirements Engineering](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/REQUIREMENTS_ENGINEERING.md), [Project Flow / DoR / DoD](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/PROJECT_FLOW_DOR_DOD.md)
- [Testing Strategy](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/TESTING_STRATEGY.md), [Adaptive Test Assurance](https://github.com/Soturine/Derivanta/blob/main/assurance/ADAPTIVE_TEST_ASSURANCE.md)
- [Frontend Product UX](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/FRONTEND_PRODUCT_UX.md), [Accessibility/i18n](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/ACCESSIBILITY_I18N.md), [Mobile/Desktop](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/MOBILE_DESKTOP.md)
- [Time/concurrency](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/CONCURRENCY_TIME_BUDGETS.md), [Performance](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/PERFORMANCE_EFFICIENCY_COST.md), [Run lineage/replay](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/RUN_LINEAGE_REPLAY_AND_REPRODUCIBILITY.md)
- [External data source governance](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/EXTERNAL_DATA_SOURCE_AND_PROVIDER_GOVERNANCE.md), [Supply chain](https://github.com/Soturine/Derivanta/blob/main/security/SUPPLY_CHAIN.md), [Delivery](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/DELIVERY_GIT_CI_RELEASES.md)
- [AI-assisted development](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/AI_ASSISTED_DEVELOPMENT.md), [AI-native lifecycle](https://github.com/Soturine/Derivanta/blob/main/docs/engineering/AI_NATIVE_LIFECYCLE.md), [Cross-project learning](https://github.com/Soturine/Derivanta/blob/main/docs/governance/CROSS_PROJECT_LEARNING.md)
- [Derivanta Skill](https://github.com/Soturine/Derivanta/blob/main/skill/SKILL.md), [Workflow Routing](https://github.com/Soturine/Derivanta/blob/main/skill/WORKFLOW_ROUTING.md); load build/debug/audit/release workflow only as needed.

## Decision and waiver process
Use a scoped ADR or exception record with rule owner, problem, alternatives, decision authority, justification, risk, compensating controls, reconsider trigger, exact revision and evidence. A waived requirement remains a risk; it does not turn UNKNOWN into PASS.

## Tool truth and authority boundary
The Framework **does not execute LyriTTY code**. The Engine **does not test LyriTTY behavior**; it can verify static references and classify detected files, not confirm full requirement protection. The Assertiva CLI **does not autonomously rewrite the project**; improve only qualifies candidates for human approval. Agents investigate and implement fixes under the user-authorized project scope, without confusing that authority with the instruments' capabilities.

## Context-change trigger
Reassess when introducing streaming metadata, ML alignment, plugin execution, cloud upload, platform distribution, high-frequency animation, native binary dependencies or unsafe test fixtures. Refresh external policy/versions (LRCLIB, Spotify, FFmpeg, PySide6, codecs) from primary documentation and record retrieval date.
