# LyriTTY

**Where lyrics come alive.** A terminal-first lyric animation engine and creator studio for synchronized text, local audio, and reproducible vertical videos.

> **Status — Discovery / design (2026-11-03).** This repository documents the product vision, externally reviewed references, system architecture, requirements, UX, risks, and delivery plan. **There is no functional application, published binary, completed benchmark, or release yet.** The commands below are proposed interfaces, not working instructions.

LyriTTY combines the charm of the viral "lyrics in a terminal" typewriter aesthetic with a practical, offline-first creative workflow: import your own audio, load or find time-aligned lyrics, style the animation once, then play it in the terminal or render it as a TikTok/Reels/Shorts video.

**Name:** `Lyri` + `TTY` (teletype/terminal). The name refers to its roots, not a permanent limitation to text-only interfaces.

## Why this project?

A one-off script using `print()` and `sleep()` is easy to recreate, but it cannot reliably seek, pause, restart, edit, or export reproducibly. LyriTTY is meant to be a **real application**, not just an animated demo:

- **Terminal Mode:** responsive, accessible terminal interface; text styles, typewriter/cursor effects, Unicode and long lines; local playback.
- **Creator Mode:** later desktop visual editor with drag-and-drop, timeline, waveform, presets, previews, and export.
- **Developer Mode:** scriptable CLI, versioned project/preset contracts, local batch rendering, deterministic tests.
- **Shared timeline:** a single validated synchronization model feeds terminal state and exact-time video frames.
- **Offline-first:** local files work without registration, streaming integration, or an internet connection; online lyric lookup is optional.

## Product concept

```text
┌────────────────────────────────────────────────────────────────────┐
│  LyriTTY  /  live session                              ● LOCAL    │
│                                                                    │
│  DEMO TRACK — ORIGINAL / PLACEHOLDER TEXT                           │
│  00:42 ━━━━━━━━━━━━━━━╸━━━━━━━━━━━━━━━━━━━━━━━━━ 02:17           │
│                                                                    │
│             We are running through the night                       │
│          >  Chasing every light_  <                                  │
│             Till the morning comes alive                           │
│                                                                    │
│              ▁ ▃ ▅ ▂ ▇ ▅ ▃ ▆ ▁ ▄ ▆ ▂ ▅                              │
│                                                                    │
│   [space] pause   [←/→] seek   [t] theme   [q] quit               │
└────────────────────────────────────────────────────────────────────┘
```

The sample text and screen are illustrative, not an actual screenshot. Music, timestamps, and audio visualization are simulated.

## Intended user journey

1. Open an eventual packaged application **or** install its future CLI.
2. Drop a legally usable local audio file (MP3/WAV to start).
3. Import `.lrc`, add original text, or opt in to an LRCLIB lookup.
4. Choose `classic-terminal`, `neon-typewriter`, or `minimal-karaoke`.
5. Preview playback; optionally adjust global/per-line offsets.
6. Export 9:16 MP4 (later GIF/overlay/batch), or run the TUI live.

**Proposed CLI, not implemented:**

```powershell
lyritty play .\song.mp3 --lyrics .\song.lrc --theme neon-typewriter
lyritty render .\project.lyritty.json --preset vertical-1080p --output .\video.mp4
lyritty doctor
```

No global Python or FFmpeg installation should be required from ordinary end users once packaged, subject to packaging verification. Developer environments should be isolated using a virtual environment.

## Architectural direction

```mermaid
flowchart TD
    A[Local audio + lyrics + project preset] --> B[Import and validation]
    C[Optional LRCLIB lookup] --> B
    B --> D[Canonical timed lyric model]
    D --> E[Pure timeline + animation evaluator]
    F[Local audio position clock] --> E
    E --> G[Terminal presenter / Textual]
    E --> H[Frame renderer / FFmpeg]
    D --> I[Later desktop editor / PySide6]
    I --> D
    H --> J[MP4 / GIF / overlays]
```

The core should model elapsed playback time, **not** rely on cumulative `sleep()` calls. Rendering `frame(t)` must produce the same intended visual state for the same versioned project and timestamp. Pixel-for-pixel equality across terminals and fonts is **not** assumed.

**Provisional stack:** Python 3.12+ (subject to validation), Textual/Rich for TUI, PySide6 for a later desktop application, FFmpeg for media encoding, LRCLIB as an optional lyrics source, pytest + static checks + golden/snapshot tests. Go/Rust and ML pipelines are not chosen for the first milestone.

## Evidence and differentiation

The reviewed public documentation shows that individual competitors **already** support synchronized lyrics, player integration, word-level alignment, desktop editing, or video export. LyriTTY does **not** claim to invent any of those. Its product hypothesis is the combination of:

1. Authentic terminal **motion language** with creator-friendly styles.
2. A versioned, reproducible **one project → TUI + video** workflow.
3. Usability for non-developers **without sacrificing CLI automation**.
4. Explicit timing, quality, and regression evidence, rather than attractive screenshots alone.

| Reference | Documented strength | Learning / differentiation hypothesis |
|---|---|---|
| [sptlrx](https://github.com/raitonoberu/sptlrx) | Player integrations, synced lyrics, configurable terminal output | Respect player boundaries; focus on creative export |
| [terminal-lyrics](https://github.com/mgtaco/terminal-lyrics) | Cross-platform playback tracking and word-by-word display | Validate responsiveness and playback clock |
| [LRCGET](https://github.com/tranxuanthang/lrcget) | Desktop lyrics workflow and word-level editing | Avoid rebuilding a better editor before proving the core |
| [AutoKaraoke](https://github.com/GiacoBot/AutoKaraoke) | Local automatic syllable sync, human editor, video export | ML is optional and difficult; focus on visual identity |
| [KaraokAI](https://github.com/Fiston-pro/karaokAI) | Local karaoke pipeline using audio ML and FFmpeg | Keep the initial workflow light |
| [music-tui](https://github.com/WindustH/music-tui) | MPD terminal player with lyrics and spectrum visualizer | Do not become another full music-library player |
| [tiktok-terminal-lyrics](https://github.com/TonyKun7/tiktok-terminal-lyrics) | Typed-lyrics viral aesthetic | Move from hand-coded delays to editor + playback sync |
| [VHS](https://github.com/charmbracelet/vhs) | Reproducible terminal captures | Use as tooling to demonstrate/test, not as our core renderer |

This is a **source/documentation-level competitive review**, not a source-code audit or measured benchmark. See [competitive research](docs/research/competitive-landscape.md) and [source register](docs/research/sources.md).

## Roadmap (targets, not shipped releases)

| Target | Meaning | Exit evidence |
|---|---|---|
| **v0.1 Terminal Essentials** | Local player, LRC, 3 presets, keyboard controls | Repeatable live demo and passing parsing/playback tests |
| **v0.2 Sync Engine** | LRCLIB lookup, time correction, word timestamps, resilient seek | Clock/event replay and desync tests |
| **v0.3 Creator Export** | Deterministic frame states, MP4 vertical, GIF after evaluation | Independent TUI/video timing evidence |
| **v0.4 Desktop Studio** | Drag/drop, visual editing, timeline, native installer | New-user usability trials and packaged Windows build |
| **v0.5 Advanced Creator** | Shareable presets, batch, overlays; assess optional ML | Validated use cases, performance and dependency review |

Full dependencies and gates: [roadmap](docs/product/roadmap.md), [quality plan](docs/engineering/quality-strategy.md).

## Documentation map

- [Product vision and positioning](docs/product/vision.md)
- [PRD — requirements, use cases, nonfunctional constraints](docs/product/requirements.md)
- [UX specification, motions, accessibility](docs/product/ux-spec.md)
- [Roadmap and milestones](docs/product/roadmap.md)
- [Architecture and contracts](docs/architecture/system-design.md)
- [Sync model and deterministic rendering](docs/architecture/timeline-and-rendering.md)
- [Formats, presets, and CLI](docs/architecture/data-and-cli-contracts.md)
- [Architectural decisions and tradeoffs](docs/architecture/decisions.md)
- [Competitive comparison and gap map](docs/research/competitive-landscape.md)
- [Verified source register](docs/research/sources.md)
- [Test strategy, benchmarks, acceptance gates](docs/engineering/quality-strategy.md)
- [Security, copyright, platform/API risk](docs/engineering/risks-and-compliance.md)
- [Execution backlog and traceability](docs/engineering/backlog.md)
- [Português: resumo do projeto](docs/pt-BR/visao-geral.md)
- [Agent and continuous assurance integration](docs/engineering/agent-execution.md)
- [Adaptive engineering review (December 2026)](docs/engineering/adaptive-method-review-20261215.md)
- [Autonomous implementation master plan (December 2026)](docs/engineering/implementation-master-plan-20261224.md) — research refresh, Film Mode, Clip Lab, full roadmap execution and updated assurance/dogfood handoff; planned, not shipped.

## Derivanta / Assertiva engineering integration

LyriTTY is a consumer project in the [Derivanta](https://github.com/Soturine/Derivanta) engineering ecosystem. Its product engine is **not** the Derivanta Engine: the latter is an external, read-only assurance instrument.

- **[Engineering Constitution & authority](docs/governance/derivanta-adoption.md)** — which upstream owners apply, pinned discovery SHAs, scope-proportional governance and conflict precedence.
- **[AGENTS.md](AGENTS.md)** — starting map and rules for future coding agents working through actual implementation checkpoints.
- **[Full capability catalog](docs/product/capability-catalog.md)** — every discussed feature and its planned/evaluation/out-of-scope state, without losing deferred ambitions.
- **[Derivanta Engine + Assertiva runbook](docs/engineering/assurance-runbook.md)** — exact documented CLI boundaries, safe evidence capture, tool output review, correction/retest loop.
- **[Bidirectional dogfood protocol](docs/engineering/dogfood-protocol.md)** — LyriTTY defects stay local; reproducible instrument/Skill defects become separately authorized feedback to the appropriate upstream repo.
- **[Agent checkpoint instructions](docs/engineering/agent-execution.md)** — DoR/DoD, commits, handoff, reviewer disposition, risk and release gates.
- **[Requirements/test/evidence traceability](docs/engineering/traceability.md)** — requirement IDs to test/provenance and limitations, never confusing links with executed tests.
- **[Integration truth table](docs/engineering/tool-integration-status.md)** — installed, declared, not-run, unknown and blocked, with the next evidence required.
- **[Bootstrap audit](docs/audits/BOOTSTRAP_2026-11-03.md)** — ten gaps identified at the documentation baseline and remediations/unknowns, not an executable audit.
- [Derivanta request example](examples/derivanta/evaluation-request.json), [honest static traceability seed](examples/derivanta/traceability.json), [dogfood feedback JSON template](examples/assurance/dogfood-feedback-template.json), [optional PowerShell static-run helper](tools/run-static-assurance.ps1).

**Crucial evidence boundary:** the Derivanta Framework guides decisions, Derivanta Engine inspects/compares statically and **does not execute tests**, while the Assertiva Skill + CLI challenge test protection and can qualify proposed changes in isolated workspaces only with the required consent. The agent reviews results and implements authorized fixes, then retests and reports cross-project instrument gaps. There is **no completed LyriTTY test run, Derivanta Engine run, Assertiva run, mutation, CI verification or upstream dogfood submission** at bootstrap.

## Safety, permissions, and scope

- Local media only by default. No extraction, ripping, or downloading recordings from streaming services.
- Lyrics and recordings can be copyrighted; users need appropriate rights for redistribution and video publications. Do not distribute copyrighted demo audio/lyrics in this repository.
- A Spotify integration is **not committed**: [Spotify's Developer Policy](https://developer.spotify.com/policy) prohibits synchronizing Spotify recordings with visual media, among other restrictions. Any integration requires a separate legal/product review and compliant scope.
- LRCLIB: use an identifying `User-Agent`, sequential/throttled requests, and respect `429 Retry-After` per [official docs](https://lrclib.net/docs). No surprise cloud uploads.
- A project/preset is untrusted data. Never execute scripts found in presets, and restrict FFmpeg inputs/outputs.

## Open decisions

Project license; optimal rendering pipeline; which Python versions to support; actual Windows packaging requirements; use of external-vs-bundled FFmpeg; granularity of first-party word timing; whether waveform/editing is viable in v0.4; user testing and performance budgets.

The repo is intentionally **documentation-first**. Work starts only after an executable vertical slice has tests; planned components are not displayed as implemented.

---

**PT-BR:** O LyriTTY é uma proposta de aplicativo para letras de música sincronizadas e animadas no terminal, com futuro editor visual e exportação de vídeos verticais. A experiência deve ser simples para usuários comuns, offline com arquivos locais e automatizável por desenvolvedores. Atualmente o repositório contém especificações e pesquisa — não um aplicativo pronto. Veja a [visão geral em português](docs/pt-BR/visao-geral.md).
