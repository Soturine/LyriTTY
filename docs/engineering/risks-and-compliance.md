# Risks, legal constraints and mitigations

**Not legal advice.** Verify current platform terms and legal obligations prior to distributing software, recordings or synced lyric videos.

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
| R-13 | The page and the program read lyrics differently | Medium | One reading rule, tested with random files on both; Python first, then the page |

## Spotify
The [Spotify Developer Policy](https://developer.spotify.com/policy), read on 2026-12-24 (version effective 2027-01-07), says: "Do not synchronize any sound recordings with any visual media". Do not design a Spotify-recording-to-video engine or automatic capture workaround. Metadata-only functions would need their own policy analysis and user authorization; unsupported integrations remain out of scope.

## LRCLIB
Rules read on 2026-12-24 in the [LRCLIB docs](https://lrclib.net/docs): name, version and a page or e-mail in `User-Agent` are **required**; about 90 requests per minute for identified clients; `Retry-After` must be honoured, with some random extra wait. LyriTTY makes one request per search, caches answers for 7 days and waits as asked. It sends its name and version; the contact is an open owner decision (G-08) and must be settled before others receive the program. Display source and quality/rights caveats. Avoid scraping arbitrary sites or reproducing fetched lyrics in git commits.

## Security model
Imported LRC/project/theme is untrusted; reject path traversals, absolute path leaks, HTTP URL surprises, oversized payloads, arbitrary executable extensions; never interpret YAML object constructors or run embedded Python. Handle media decode as potentially hostile input; consider isolation or process-level resource caps. Use subprocess with argument arrays and log redaction.

## Protections in the program
| Threat | Protection | Checked by |
|---|---|---|
| Lyrics with terminal control codes | Removed on import | `test_lrc.py` |
| Project or theme with code, unknown fields or huge numbers | Strict decoding, size limits | `test_storage.py` |
| Package with `../`, links or a compression bomb | Whole package checked before writing, new folder only | `test_storage.py` |
| File name read as an FFmpeg option | Argument list, own temporary names, no shell | `test_render.py` |
| `ffmpeg.exe` planted in the current folder | Only absolute folders are searched, never the current one | code review |
| Web page reading the overlay | `127.0.0.1` only, `Host` checked, fixed addresses | `test_network.py` |
| Broken export taken for a good one | Checked with ffprobe before it gets its final name | `test_render.py` |
| Half a project after a full disk, a crash or a second program | Written aside, flushed, renamed; the project file goes last | `test_storage.py`, with a refusal at every step and a killed process |
| Web page that sends a song or lyrics somewhere | Its policy forbids connections and other sites; no network call in the code | `test_web.py`, `tools/check_browsers.mjs` |
| Private paths in shared files | None in manifests or `doctor` | `test_render.py` |

Remaining risk: audio and picture decoders are native code reading files the user chose. They run inside the program, not in a sandbox.

## Licenses
LyriTTY is under Apache-2.0 (ADR-014). Each build carries `LICENSE`, `NOTICE`, the licences of its components and an SBOM. Before importing source, a model, a font or a codec from someone else, check that its terms allow it here, and document where graphics and audio come from.

## Privacy
Store local project metadata in user-chosen paths; default to no account or analytics. Network lyrics lookup is an explicit option with transparent query parameters. Logs may include song title or filesystem path; redact in shareable bug reports.

## Public use
Creator is responsible for rights to recordings, lyrics, images and fonts; a tool producing MP4 doesn't grant reuse rights. This must be visible in GUI export flow, CLI help and documentation, not hidden only in a license file.
