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
| G-07 | Project licence | NEEDS_OWNER | A legal decision. Options are in ADR-014 | The owner chooses |
| G-08 | Contact in LRCLIB requests | NEEDS_OWNER | LRCLIB now requires a page or e-mail next to the program name. The repository is private and nobody chose a contact to publish | The owner chooses one. `LYRITTY_CONTACT` works today for a single user |
| G-09 | Code signing | NEEDS_OWNER | Costs money and needs an identity | A certificate; until then Windows may warn on first run |
| G-10 | Installer in the usual Windows format | DEFERRED | Inno Setup and NSIS are not on this computer. The zip carries a per-user install script | Build it when a public release is authorised |
| G-11 | Continuous integration | NOT_CONFIGURED | The local command covers the same checks, and billing must not be touched | The owner allows Actions; the workflow then calls `scripts/verify.py` |
| G-12 | Linux and macOS | NOT_TESTED | Windows first. The code avoids Windows-only calls outside marked branches | A run of `verify.py full` on each |
| G-13 | Audio longer than 90 minutes | LIMIT | The whole song stays in memory, about 11 MB per minute | Decoding in parts, if someone needs it |
| G-14 | Slower playback without changing pitch | LIMIT | Tapping does not need it, and a good time-stretcher is a new dependency | User demand |
| G-15 | Word times from LRCLIB's own `lyricsfile` | DEFERRED | The API now offers them; reading YAML from the network needs a safe parser | A small strict reader with tests |
| G-16 | Themes shared in a public gallery | OUT_OF_SCOPE | Needs a service and moderation | None planned |
