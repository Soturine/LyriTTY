# Sources, attribution and verification ledger

These are upstream reference links consulted in discussion, not vendored code, endorsement or permission to relicense source. **First review: 2026-11-03. Refreshed: 2026-12-24** (table below); external repositories are mutable. Verify exact versions, commits, feature sets, licenses, availability and API policy before implementation. Some summaries are based on project documentation rather than code execution.

| Reference | URL | Why it matters | Evidence limitation |
|---|---|---|---|
| sptlrx | https://github.com/raitonoberu/sptlrx | Terminal synced lyrics, player integrations, LRCLIB | README-level review |
| terminal-lyrics | https://github.com/mgtaco/terminal-lyrics | Rust terminal lyrics, playback tracking | README-level review |
| LRCGET | https://github.com/tranxuanthang/lrcget | Desktop lyric fetching/editing, word sync | README-level review |
| AutoKaraoke | https://github.com/GiacoBot/AutoKaraoke | Local alignment/editor/video | README-level review |
| KaraokAI | https://github.com/Fiston-pro/karaokAI | Karaoke, Whisper/audio separation/FFmpeg | README-level review |
| music-tui | https://github.com/WindustH/music-tui | TUI visualizer/player | README-level review |
| tiktok-terminal-lyrics | https://github.com/TonyKun7/tiktok-terminal-lyrics | Viral manual lyrics/typewriter aesthetic | README-level review |
| LRCGET project's related format | https://github.com/tranxuanthang/lrcget | Word-level timing and format handling reference | Need implementation interoperability tests |
| LRCLIB API docs | https://lrclib.net/docs | Lyrics source endpoints and request etiquette | Rate limits and policy may change |
| Textual | https://textual.textualize.io/ | TUI widgets and styling | Compatibility must be tested |
| Rich | https://rich.readthedocs.io/ | Terminal styling | Rendering behavior varies |
| Qt for Python / PySide6 | https://doc.qt.io/qtforpython-6/ | Desktop and potential frame/graphics adapter | Packaging cost to prototype |
| FFmpeg | https://ffmpeg.org/documentation.html | A/V encoding and ffprobe | Codec licenses/distribution require review |
| VHS | https://github.com/charmbracelet/vhs | Reproducible terminal demo recording | Tooling only; doesn't replace frame engine |
| Spotify Developer Policy | https://developer.spotify.com/policy | Restrictions on synchronization of recordings | Re-review current policy before integrations |
| DanAI Karaoke | https://github.com/danvufs/danai-karaoke | Advertised creator capabilities | Public implementation evidence insufficient at review time |

## Refresh of 2026-12-24
Read through the GitHub API (licence, latest release, last push) and the official pages. No source was cloned, built or run.

| Source | Release | Last push | Licence | Consequence for LyriTTY |
|---|---|---|---|---|
| sptlrx | v1.3.1 (2026-04-05) | 2026-04-05 | MIT | None |
| LRCGET | 2.2.2 (2026-11-04) | 2026-11-20 | MIT | None |
| terminal-lyrics | v0.8.0 (2026-12-04) | 2026-12-05 | MIT | None |
| AutoKaraoke | v1.0.0 (2026-10-11) | 2026-10-11 | GPL-3.0 | Ideas only; its code cannot be reused before ADR-014 |
| KaraokAI | none | 2026-03-07 | MIT | None |
| music-tui | v0.1.13 (2026-10-28) | 2026-12-02 | MIT | None |
| tiktok-terminal-lyrics | none | 2025-08-17 | none stated | May not be reused |
| [LRCLIB documentation](https://lrclib.net/docs) | | read 2026-12-24 | | Contact now required in `User-Agent` (G-08), stricter limits for unregistered clients, random extra wait added after 429, word times available in `lyricsfile` (G-15) |
| [Spotify Developer Policy](https://developer.spotify.com/policy) | effective 2027-01-07 | read 2026-12-24 | | Synchronising recordings with visual media is still forbidden (ADR-007) |
| [LGPL-3.0](https://www.gnu.org/licenses/lgpl-3.0.txt), [GPL-3.0](https://www.gnu.org/licenses/gpl-3.0.txt) | | fetched 2026-12-24 | | Texts added to the notices, because the PySide6 package only names them |

## Citation hygiene
The project must never claim to have cloned, compiled, profiled or audited every file in these repositories unless independently completed. If a feature is only *advertised*, label it advertised. If a benchmark is proposed, do not provide fabricated results. For integration/reuse, check each upstream license and attribution obligations, especially GPL/AGPL libraries, models and fonts.

