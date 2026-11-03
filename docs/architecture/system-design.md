# System architecture (proposed)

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

## Proposed package tree, not existing code
```text
src/lyritty/
  domain/{cues,projects,validation,presets}.py
  lyrics/{lrc,enhanced_lrc,lrclib}.py
  playback/{clock,audio_backend}.py
  motion/{evaluator,graphemes,easing}.py
  presentation/{tui,frame,desktop}.py
  export/{pipeline,probe}.py
  cli.py
tests/{unit,property,integration,system,fixtures,golden}/
```

## Layers
1. **Import:** paths, filenames, safe length, tags/encodings, type sniffing, strict decoder response; no external network unless requested.
2. **Lyrics:** normalized order, precision preserved, source metadata and errors; optional external provider separated by interface.
3. **Domain:** immutable Cue(start_ms, end_ms?, text, word_segments?, source_order); Timeline; VersionedProject; ThemePreset. Define instrumental gaps, duplicate cues, simultaneous timestamps and punctuation explicitly.
4. **Clock:** audio backend authoritative playhead, monotonic extrapolation between poll updates, drift correction, seek generation token; never blindly assume audio playback started.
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

## Interfaces and dependencies
AudioAdapter: open/play/pause/seek/position/duration/state. LyricsSource: query(track) / local_read(path). TimelineEvaluator: evaluate(t, viewport, preferences). Renderer: render(state). Encoder: encode(frames, audio, profile).

Dependencies are optional for different features: CLI import can work without FFmpeg; offline playback must work without network; FFmpeg is required for MP4 rendering; desktop is a separate extra after v0.3.

## Failure design
Typed errors (bad LRC, missing audio, seek failure, unsupported encoder, network 429, timeout, ambiguous lyrics match); safe diagnostic logs; no leaking private file contents or bearer tokens.

## Performance hypotheses
Large lyrics should not cause O(n) scanning each redraw; binary search current cues, cache parsed graphemes, memoize preset state where appropriate. Profile real FFmpeg rendering before optimizing.

## Design review questions
Qt vs alternate audio backend; Textual redraw cost on Windows; exact layout parity between terminals and MP4; text shaping, glyph fallback and emoji width; codec licensing; OSC terminal capabilities. All require prototypes, not presupposed conclusions.
