# Sources, attribution and verification ledger

These are upstream reference links consulted in discussion, not vendored code, endorsement or permission to relicense source. **Review date: 2026-11-03**; external repositories are mutable. Verify exact versions, commits, feature sets, licenses, availability and API policy before implementation. Some summaries are based on project documentation rather than code execution.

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

## Citation hygiene
The project must never claim to have cloned, compiled, profiled or audited every file in these repositories unless independently completed. If a feature is only *advertised*, label it advertised. If a benchmark is proposed, do not provide fabricated results. For integration/reuse, check each upstream license and attribution obligations, especially GPL/AGPL libraries, models and fonts.

## Next deeper audit
For top three (sptlrx, LRCGET, AutoKaraoke), record release and commit SHA, inspect actual architecture, provider contracts and failure handling, reproduce one demo using original audio, and maintain a decision matrix that explains adopted ideas vs rejected tradeoffs.
