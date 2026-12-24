# System architecture

State on 2026-12-24: as built, unless a section says otherwise.

## Core boundary
Domain logic is presentation-agnostic: parse → normalize → evaluate absolute-time state. Terminal, desktop, and video adapters consume the same domain model. Audio playback clock is an input, not the place where lyric state is stored.

```mermaid
flowchart LR
  Import[Local file import] --> Parse[LRC parser + validation]
  Lookup[Optional LRCLIB] --> Parse
  Parse --> Model[Canonical timeline]
  Preset[Theme and keyframes] --> Eval[Pure evaluator at t]
  Model --> Eval
  Clock[Audio playback clock] --> Eval
  Eval --> TUI[TUI adapter]
  Eval --> Video[Frame adapter]
  Eval --> Studio[Desktop preview]
  Video --> Encode[FFmpeg mux/export]
```

## Packages
```text
src/lyritty/
  domain/     lines, timeline, themes, projects, editing operations and undo, strict decoding
  lyrics/     LRC, enhanced LRC, SRT, WebVTT, ASS, plain text
  motion/     grapheme handling and the pure evaluator
  audio/      decoding, analysis, output device, player and clock
  render/     the painter, export profiles, FFmpeg, clip queue
  storage/    projects, packages, theme files, atomic writes
  providers/  LRCLIB search
  overlay/    local page for OBS
  tui/        terminal player
  studio/     desktop editor
  i18n/       English and Portuguese
  workspace.py, settings.py, doctor.py, cli.py
```
`domain`, `lyrics` and `motion` import no interface, audio or network code. The Studio, the terminal and the command line contain no lyric logic of their own.

## Layers
1. **Import:** paths, filenames, safe length, tags/encodings, type sniffing, strict decoder response; no external network unless requested.
2. **Lyrics:** normalized order, precision preserved, source metadata and errors; optional external provider separated by interface.
3. **Domain:** immutable Cue(start_ms, end_ms?, text, word_segments?, source_order); Timeline; VersionedProject; ThemePreset. Define instrumental gaps, duplicate cues, simultaneous timestamps and punctuation explicitly.
4. **Clock:** audio backend authoritative playhead, monotonic extrapolation between poll updates, no accumulated drift, blocks from before a seek forgotten; never blindly assume audio playback started.
5. **Motion:** evaluate(project, time_ms, viewport, accessibility) returns deterministic logical render state (active cue, typed graphemes, styles). The viewport may affect layout but never which lyric is semantically current.
6. **Adapters:** Textual TUI maps logical state to styled spans; frame renderer maps state to pixel canvas; editor adjusts same project data.
7. **Encoder:** explicit argument-array FFmpeg subprocess with whitelisted formats/output paths, progress parsing, cancellation, temp-file atomic rename and ffprobe verification.

## Clocks
- All canonical times are integer milliseconds (or rational frame time for export); avoid cumulative float drift.
- Audio backend time is truth. Monotonic time only extrapolates between audio position samples.
- On seek/pause/resume, invalidate extrapolation and immediately recompute current cue.
- TUI redraw cadence is independent of audio, and missed frames do not accumulate delayed lyric events.
- Export frame n evaluates at rational t = n * fps_den / fps_num; round only at a defined boundary.
- Offset rules: effective cue start = original + global + per-line; clamp/signal negatives; no destructive timestamp modification without save.

## Clock in detail
Each block handed to the sound device is remembered with the moment it will be heard and the media position it holds. The position shown is looked up in that list, so it is what is being heard and not what was queued. Seeking empties the list, and blocks prepared before a seek can never answer for the time after it. If the device stalls, the position waits.

## Threads
Interface work stays on the main thread. Opening files, searching and exporting each run on their own thread and report back through Qt signals. An export works on a frozen copy of the project, so editing can continue. The sound callback only copies samples and takes one short lock.

## Failure design
Typed errors carry a stable code, a message and a hint. Each surface translates them. Exports go to a temporary folder and are checked before they take their final name; cancelling or failing leaves nothing behind.

## Performance
Finding the current line is a binary search. Shaped text is cached by the painter, and unchanged frames are reused during export. Numbers are in [measurements](../engineering/measurements.md).
