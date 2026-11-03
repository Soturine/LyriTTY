# Risks, legal constraints and mitigations

**Planning notes, not legal advice.** Verify current platform terms and legal obligations prior to distributing software, recordings or synced lyric videos.

## Risk register
| ID | Risk | Impact | Mitigation / decision gate |
|---|---|---|---|
| R-01 | Third-party music/lyrics copyright | High | Original or licensed demos only; explicit publishing rights notice; don't vendor lyrics |
| R-02 | Spotify restrictions on synced visual content | High | No Spotify audio/lyrics sync in MVP; independent compliance review |
| R-03 | LRCLIB rate limiting or mismatched songs | Medium | Optional lookup, identifying user agent, backoff/429, offline cache, user confirmation |
| R-04 | Time drift across UI/audio/video | High | Audio-driven clock, absolute-time snapshots, measured A/V exports |
| R-05 | Subtitle/Unicode/font rendering mismatches | Medium | Grapheme segmentation, fallback fonts, portable presets, multi-platform tests |
| R-06 | Dangerous preset/project paths or FFmpeg flags | High | Data-only formats, strict path/output allowlists, no shell interpolation, sandbox assessment |
| R-07 | Third-party codec/package license constraints | High | FFmpeg build selection/attribution, verify LGPL/GPL/license compliance |
| R-08 | Large ML dependencies and unreliable word alignment | Medium | Defer to optional benchmarked module; manual correction always available |
| R-09 | Overengineering before usable MVP | High | Strict milestones, usable v0.1, user evidence before expansion |
| R-10 | Misleading portfolio benchmarks and screenshots | High | Real captured runs, frozen fixtures and explicit measured vs hypothetical claims |
| R-11 | Accessibility/motion sensitivity | Medium | No flashy default, reduced motion, high contrast, keyboard and no-color |
| R-12 | Offline privacy regression | Medium | Consent on lookup, no telemetry by default, never upload local tracks silently |

## Spotify
The [Spotify Developer Policy](https://developer.spotify.com/policy) contains restrictions around synchronizing recordings with visual media and music-related experiences. Do not design a Spotify-recording-to-video engine or automatic capture workaround. Metadata-only functions would need their own policy analysis and user authorization; unsupported integrations remain out of scope.

## LRCLIB
Check [LRCLIB docs](https://lrclib.net/docs) for current API requirements, identifying User-Agent, limits and policy. Display source and quality/rights caveats. Avoid scraping arbitrary sites or reproducing fetched lyrics in git commits.

## Security model
Imported LRC/project/theme is untrusted; reject path traversals, absolute path leaks, HTTP URL surprises, oversized payloads, arbitrary executable extensions; never interpret YAML object constructors or run embedded Python. Handle media decode as potentially hostile input; consider isolation or process-level resource caps. Use subprocess with argument arrays and log redaction.

## Licenses
No license was selected at project bootstrap. A public GitHub repository without LICENSE does **not** automatically permit reuse. Before third-party source import or a release, decide license, inspect dependency/model/font/codec terms, create NOTICE/SBOM where appropriate, and document provenance of graphics/audio.

## Privacy
Store local project metadata in user-chosen paths; default to no account or analytics. Network lyrics lookup is an explicit option with transparent query parameters. Logs may include song title or filesystem path; redact in shareable bug reports.

## Public use
Creator is responsible for rights to recordings, lyrics, images and fonts; a tool producing MP4 doesn't grant reuse rights. This must be visible in GUI export flow, CLI help and documentation, not hidden only in a license file.
