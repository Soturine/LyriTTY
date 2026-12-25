# Gap register

What is missing, why, and what would close it. A gap leaves this list only with evidence.

| ID | Gap | State | Why | What closes it |
|---|---|---|---|---|
| G-01 | Automatic word alignment (FR-020) | BLOCKED | No authorised recordings with hand-made word times exist here, so no accuracy could be stated | A licensed test set in EN and PT-BR; then the [evaluation method](ml-alignment.md) |
| G-02 | Following another player, such as MPD (FR-021) | DEFERRED | LyriTTY plays its own audio with a better clock; nobody has asked for it | A user need, then an opt-in adapter for local players only |
| G-03 | Test on a computer that never had Python or FFmpeg | BLOCKED | Only the development computer was available. The build does run from a separate folder with its own settings | Run the portable zip on a clean Windows 10 or 11 |
| G-04 | Study with five first-time users | BLOCKED | Needs people | The tasks in the [UX specification](../product/ux-spec.md) |
| G-05 | Real screen reader session | NOT_RUN | Names and roles are checked automatically, but nobody has listened to NVDA reading the Studio | One session with NVDA, start to exported video |
| G-06 | Delay between speaker and picture | NOT_MEASURED | Needs a microphone. The even advance of the clock is measured instead | A loopback or microphone recording; until then the user can set the delay by ear |
| G-09 | Code signing | NEEDS_OWNER | Costs money and needs an identity | A certificate; until then Windows may warn on first run |
| G-10 | Installer in the usual Windows format | DEFERRED | Compared on 2026-12-24. MSIX needs a signature to install at all. Inno Setup or NSIS would add a second unsigned program that asks to be trusted, and give little beyond the per-user script in the zip | Signing first (G-09), then Inno Setup |
| G-11 | Continuous integration | PARTIAL | [One workflow](../../.github/workflows/site.yml) runs `verify.py quick` before it publishes the web page. Pull requests are not checked by it, and the terminal, Studio and video tests run only on the developer's computer | The owner wants it; a workflow then calls `scripts/verify.py full` on each pull request |
| G-12 | Linux and macOS | PARTIAL | `verify.py full` passes on Debian in a container: no window, no sound device. macOS was never tried | A run on a real Linux desktop and on a Mac |
| G-13 | Audio longer than 90 minutes | LIMIT | The whole song stays in memory, about 11 MB per minute | Decoding in parts, if someone needs it |
| G-14 | Slower playback without changing pitch | LIMIT | Tapping does not need it, and a good time-stretcher is a new dependency | User demand |
| G-15 | Word times from LRCLIB's own `lyricsfile` | DEFERRED | The API now offers them; reading YAML from the network needs a safe parser | A small strict reader with tests |
| G-16 | Themes shared in a public gallery | OUT_OF_SCOPE | Needs a service and moderation | None planned |
| G-17 | Filmed with a real phone | NOT_RUN | Needs a phone in front of the screen. Bands, focus and exposure depend on both | One take of the Studio and one of the VS Code terminal |
| G-18 | Windows Terminal, WSL and other terminals | NOT_TESTED | The tests use the Windows console and a Linux terminal directly, and VS Code was driven by hand | `lyritty film --demo` in each |
| G-19 | Independent review | OPEN | The Engine asks for one at this risk level. The author cannot review their own work | A person who did not write it reads the [review packet](release-candidate-0.6.0.md#for-the-reviewer) |
| G-20 | The web page in Safari and on real phones | NOT_TESTED | Chrome, Edge, Firefox and WebKit on Linux make correct videos ([measurements](measurements.md#web-page)). Safari and phones need the real thing. `verify.py` opens no browser; `tools/check_browsers.mjs` does, by hand | One song made into a video in Safari, on an iPhone and on an Android phone |

## Closed

| ID | Gap | How it was closed |
|---|---|---|
| G-07 | Project licence | The owner chose Apache-2.0 on 2026-12-24 ([ADR-014](../architecture/decisions.md)). `verify.py release` compares the texts inside each package |
| G-08 | Contact in LRCLIB requests | The person who searches sets it. Without one, no request is made; tests cover both. The real service has not been called |
