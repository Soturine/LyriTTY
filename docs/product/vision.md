# Product vision and positioning

**Status:** approved direction, implemented in 0.5.0.dev0 on the development computer and never released. **Written:** 2026-11-03. What is still missing is in the [gap register](../engineering/gaps.md).

## Problem and audiences
Terminal lyrics TikTok demonstrations are visually attractive but often depend on hardcoded text/delays. Creative video tools can be difficult to install and may obscure timing control. LyriTTY targets (1) casual creators seeking a video quickly, (2) music listeners who enjoy terminal aesthetics, (3) developers seeking programmable visualizations, and (4) independent musicians showcasing their own authorized music.

## Product promise
**Import audio and time-coded lyrics once. Turn them into compelling live terminal typography and exportable, repeatable video.** Make the simple path approachable; keep CLI and configuration power available.

## Principles
- Terminal-first identity, not terminal-only distribution.
- Reusable synchronizations and presentation presets; avoid data trapped in proprietary-only files.
- Offline by default, private local media, optional web lookups with consent.
- One timeline shared by TUI, video rendering and eventual editor.
- Smooth, intentionally designed microinteractions rather than effect clutter.
- Transparent failures (missing lyrics, no FFmpeg, malformed timestamps, unsynchronized lyrics).
- Quality through reproducible test fixtures and real package smoke tests.
- No proprietary music copied into source, demo, automated tests or releases.

## Competitive hypothesis
sptlrx and terminal-lyrics are strong at live terminal synchronization; LRCGET is strong at editing; AutoKaraoke and KaraokAI focus on automatic synchronization and video. The unvalidated opportunity is combining an authentic, themeable terminal motion aesthetic, reproducible video output, an easy onboarding flow and transparent automation. These are not globally unique features and must be validated against actual users.

## What the user should experience
### First-run
Friendly welcome > import local media > choose an LRC file or type original lyrics > pick preset > press Play > optionally Render. Basic actions discoverable with keyboard and mouse. Explain when lyrics are untimed; offer a guided manual timing pass rather than pretend automatic alignment is working.

### Terminal
Responsive centered/current/previous/next lines, highlight with readable contrast, reactive (optional) cursor and typewriter sequences, safe resize handling, reduced-motion mode, no flashing as default. Offline and local.

### Studio
Native Windows app with file drop zone, waveform, editable cue timeline, millisecond offsets, preview, export options, templates and project save/load. Preserve keyboard accessibility and recovery.

### CLI
Clear help, structured errors, noninteractive mode, exit codes and dry-run/doctor to inspect dependencies. Never require editing source code for a song.

## Out-of-scope initially
Full music-library manager; streaming audio capture; ripping Spotify/YouTube; generated copyrighted lyrics; real-time artist metadata scraping; a cloud account; universal plugins; GPU-dependent transcription; full DAW; multiplayer collaboration. They can be reconsidered after validated demand.

## Success signals (not claims)
A novice can create a short original-content video without writing code; a developer can produce a deterministic render from one command; measured timing is within documented tolerance on tested hardware; install and rollback work on clean Windows; accessibility checks cover keyboard and reduced-motion.

## Portfolio narrative
Show working binaries, self-owned audio + demo LRC, terminal GIF, exported 9:16 MP4, architecture diagram, test report, measured accuracy and reproducible bench scripts. Do not use roadmap size as evidence of shipped value.
