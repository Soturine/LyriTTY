# Roadmap

State on 2026-12-25. **Implemented** means the code exists and its tests pass on the development computer. Version 0.6.0rc2 is a release candidate.

| Checkpoint | Scope | State |
|---|---|---|
| CP0 | Baseline, audio and renderer experiments | Done |
| CP1 | Lines, LRC reading, errors | Implemented |
| CP2 | Player and clock | Implemented |
| CP3 | Terminal player, themes, no-colour mode | Implemented |
| CP4 | `play`, `doctor`, example | Implemented |
| CP5 | LRCLIB search | Implemented, tested against a simulated service; needs a contact from the user |
| CP6 | Word times, offsets, gaps and overlaps | Implemented |
| CP7 | Versioned projects, themes as files | Implemented |
| CP8 | Exact frame times, one painter | Implemented |
| CP9 | Vertical MP4 with sound, cancel, verification | Implemented |
| CP10 | Guides and automatic checks of exported files | Implemented |
| CP11 | Studio: open, drop, recover | Implemented |
| CP12 | Studio: tape, editing, preview, themes, export | Implemented |
| CP13 | Clean installation and user study | Portable build works here; clean computer and users BLOCKED (G-03, G-04) |
| CP14 | Clip queue, theme sharing, OBS overlay | Implemented |
| CP15 | Automatic alignment | BLOCKED (G-01) |
| CP16 | Measurements, security and privacy review | Implemented; Linux only in a container (G-12) |
| Web | The page and its small editor (FR-041, FR-042) | Implemented; Safari and phones not tried (G-20) |
| RC | New Studio design, terminal Film Mode, licence, README, release candidate | Implemented; independent review open (G-19) |

## Next, in order
1. Independent review (G-19).
2. Clean computer test and five users (G-03, G-04). What they stumble on comes before any new feature.
3. One take with a real phone (G-17) and a session with a screen reader (G-05).
4. Version 0.6.0 without "rc". Signing and an installer when the owner decides to pay for a certificate (G-09, G-10).
5. Only with evidence of need: packages for Linux and macOS, `lyricsfile` word times, a player adapter, a VS Code extension.

## Rules that stay
No rewrite in another language, no server, no automatic upload, no invented numbers. A new feature needs a user, an acceptance test and a stated risk.
