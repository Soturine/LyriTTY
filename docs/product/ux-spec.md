# UX, interaction and motion specification

## As built (2026-12-24)
- **Studio:** the piece on top (lines, preview, panels) and the tape across the full width below, because timing is the work. The frame around it is graphite with one mint accent; the colours of the theme stay on the piece ([ADR-019](../architecture/decisions.md)).
- **The gallery shows, it does not describe:** each theme plays with the words of the open piece.
- **Motion** shows what changed and never delays it (ADR-020).
- **Filming** has its own command and its own window: only the lyrics, one key for a new take, one to leave.
- **One word per thing:** a *line* of lyrics, a *piece*, the *tape*, an *excerpt*, a *clip* (a saved excerpt).
- **Typing always wins:** single-key shortcuts pause while a text field has the focus, and Space presses the focused button.
- **Empty and failed states say what to do next.** Nothing is lost by closing: unsaved work is offered again.
- The keys below that differ from the program were proposals. `?` in the terminal and F1 in the Studio show the real ones.

## Intent
Premium, restrained terminal typography rather than artificial "cyber" decoration. First impression: one obvious action, import a song. Progressive disclosure of advanced settings. Consistent spacing, transitions, monospace typography and sensible empty/error/loading states. English primary product strings at first; plan Portuguese localization (pt-BR) without squeezing UI.

## Navigation
**Home**: Import audio / Resume project / Try bundled *original* fixture (no copyrighted tracks). **Playback**: cover/title if legally user-supplied, current/prev/next cue, progress, clock, control hints, theme switch. **Creator** (later): assets / lyrics & timings / style / preview / export. **Settings**: output folders, keyboard controls, high contrast, reduced motion, file caching, optional online permission.

## Terminal control proposal
Space = play/pause; left/right = seek -/+5s; Shift+left/right = fine seek -/+1s; T = cycle theme; ? = shortcuts; Q = quit; Tab and arrow-based focus for controls. Actual key combinations require terminal capability testing, especially on Windows.

## Visual states
Loading audio; waiting for lyrics; unsynced text; current cue; instrumental gap; paused; seeking; error; offline lookup failure; export queued/running/succeeded/failed/cancelled. Each state needs an explicit semantic message — no fake progress.

## Motion profiles
1. Classic TTY: typewriter per-grapheme, subtle cursor, caret blink.
2. Neon Typewriter: layered line highlight and restrained color transitions (not constant flashing).
3. Minimal Karaoke: line/word emphasis with minimal motion.
Visual state evaluated at absolute time; discrete grapheme count = floor(progress * count), with optional easing, clamped. Text segmentation must be Unicode grapheme aware to avoid splitting combined emoji/accent sequences. For typography, avoid relying on ANSI terminal colors matching rendered video colors exactly.

## Accessibility
Reduced motion disables cursor blink, glitch/shake, excessive transitions. No strobing or seizure-risk flashing effects. Provide no-color mode, high-contrast palette, logical focus order, screen-reader friendly status, captions as text rather than images, adjustable typography and max line width. Avoid using color alone to convey current cue. Ask users to validate presets with multiple fonts and language scripts.

## Creator workflow
Import → provide/lookup lyrics → check sync → choose style → preview → export. Auto-detect duration where possible; warn of untimed lyrics; show source and privacy implications for online lookup. For ambiguity in fetched lyrics show selectable candidate title/artist/duration, never silently select wrong song.

## Microinteractions worth testing
Crossfade active line 120–200ms, simple caret 400–600ms (disabled by reduced motion), progress seek preview with accurate timestamp, export completion with file destination, undo/redo for editing. All timings are design hypotheses, not benchmarks.

## Error UX
Cannot decode audio → actionable format info. Bad LRC → line number. No network → import manually. FFmpeg unavailable → diagnostic and guided installation/bundled codec strategy. Restricted rights → local import allowed with clear publishing notice, not DRM bypass.

## Usability study
Five first-time users on Windows: can import authorized music, import LRC, change style, locate timing-offset control, produce 15s vertical test video? Record steps, errors, task completion and survey; do not claim success until tested.
