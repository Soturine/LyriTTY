# Competitive landscape and feature-gap audit

**Research type:** public README/project documentation and tool/service feature descriptions, checked in the project discussion around 2026-11-03. **Not** a full line-by-line source audit, functional installation test, performance benchmark, or assurance that absence from docs means absence in code. Features may change. Links in source register.

## Comparative matrix
Legend: ✓ documented focus; ~ partial/unclear from reviewed documentation; — not established, **not proof of missing functionality**.

| Project | Live terminal lyrics | Timed/word lyric support | Visual lyrics editing | MP4 creator | What it teaches |
|---|---|---|---|---|---|
| sptlrx | ✓ | ✓ / source-dependent | — | — | Playback integrations, lyrics sources, TUI configuration |
| mgtaco/terminal-lyrics | ✓ | ✓ / word display | — | — | Playback tracking, text layout, binary delivery |
| LRCGET | — (desktop) | ✓ | ✓ | — | Robust lyrics workflow and formats |
| AutoKaraoke | — | ✓ AI-aligned | ✓ | ✓ | Speech/vocal alignment and review |
| KaraokAI | — | ✓ AI-assisted | ~ | ✓ | Karaoke media pipeline |
| music-tui | ✓ | ✓ | — | — | TUI player, spectrum, album art |
| tiktok-terminal-lyrics | ✓ stylized script | ~ hand-authored timing | — | — | Viral typewriter effect |
| LyriTTY 0.5.0.dev0 | ✓ | ✓ / file, tapped or labelled estimate | ✓ | ✓ | Same timeline in all three; no automatic alignment and no following of other players |

A search on 2026-12-24 also found `lyrics-tool` (terminal display and word-timed files, follows the system player) and `lrxed` (terminal editor). Neither description mentions video export; neither was run.

## Critical observations
- **The trend is not a novel algorithm.** Colored typing and timed lines are trivial; engineering begins with seek, pause, clock correction, Unicode, accessibility, offline behavior and reproducible export.
- **Word-level sync already exists.** Do not claim invention. Source LRC quality is uneven; our parser must preserve precision and communicate unknown timing.
- **Auto-alignment is difficult and not distinctive by itself.** Evaluate latency, false alignments, syllabic timing, multilingual music, instrumental segments, privacy and local hardware before planning release.
- **Users judge usefulness, not architectural complexity.** A pleasant one-file workflow and reliable Windows package matter more than frameworks.
- **Video export is a product focus**, but AutoKaraoke/KaraokAI and commercial apps already compete. A terminal-authentic editor/renderer could still attract a niche if proven.
- **Rights/platform constraints are central**: user-created original assets for demos, Spotify developer limitations, avoid media ripping, LRCLIB rate limiting and attribution.

## Opportunities to test, not assert
1. A preset-first workflow can finish a short video faster than manually writing a TikTok typewriter script.
2. One project file eliminates duplicated timing edits between live terminal and exported MP4.
3. Developers value headless repeatable renders; musicians value visual consistency.
4. Focused animation themes produce a more recognizable identity than a kitchen-sink visual effects catalog.
5. Packaging and clear failure states make the tool accessible to non-programmers.

## Evidence needed before competitive claims
Run the same licensed fixture on comparable machines in each available tool; record installation, supported formats, user effort, render speed, export options and real sync metrics. Record source version/commit/time and avoid implying a competitor lacks features from a limited README. Publish reproducible steps and separate outcomes from opinions.

## Adjacent tools and references
Textual/Rich for terminal UI, PySide6 for a later editor, FFmpeg/ffprobe for export validation, charmbracelet/vhs for documentation capture, LRCLIB for optional retrieval. An external script/clip from TikTok is a visual design reference, not licensed sample audio.
