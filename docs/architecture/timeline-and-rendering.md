# Timeline semantics and deterministic motion

The rules below are implemented in `domain/timeline.py` and `motion/evaluator.py`; `test_timeline.py` and `test_motion.py` hold their exact boundaries. Settled since the proposal: among overlapping lines the latest start is in front and the others stay visible as companions; a line without an end lasts until the next later start, or until the end of the audio, or 5 s when neither exists; frame rounding is in ADR-015. The code in this page is a sketch.

## Data model sketch
- Audio has duration_ms and verified decoder metadata.
- Cue has `id`, `start_ms`, optional `end_ms`, `text`, `source_order`, optional WordSpan[start_ms,end_ms,text].
- Canonical cues sorted by `(start_ms, source_order)`; retain source raw timestamp and parse warnings.
- For unbounded cue end, infer next strictly later cue start; allow configurable final duration and explicit instrumental segments.
- Overlap policy must be explicit: one foreground cue by latest start, optionally simultaneously visible backing cue; preserve all data.
- Duplicate timestamps are supported as separate lines, not silently collapsed.
- End boundaries are half-open: active when start <= t < end, except a defined final-frame policy.
- Negative timestamps after offset become inactive and produce a warning; avoid accidental wraparound.

## Pure evaluator
```python
def evaluate(project, t_ms, viewport, accessibility):
    # illustrative pseudocode, not existing application code
    cue = project.timeline.active_at(t_ms)
    progress = clamp((t_ms - cue.start_ms) / max(1, cue.end_ms - cue.start_ms), 0, 1)
    typed_count = (
        grapheme_count(cue.text)
        if accessibility.reduced_motion
        else floor(grapheme_count(cue.text) * typewriter_curve(progress))
    )
    return LogicalFrame(
        active_cue=cue.id, visible_graphemes=typed_count, progress=progress, style=project.preset.at(t_ms)
    )
```

Typewriter velocity must be a preset-defined timeline, not inferred by guessing from line duration in every case; for word-aligned source, use word timestamps as boundaries. Never use codepoint slicing on combining accents or emoji; use grapheme clusters.

## TUI and video parity
Compare semantic snapshots at fixed timestamps (active cue ID, typed_count, word highlight, style IDs). Font rasterization, emoji glyphs and ANSI palette are platform-dependent, so exact pixel equality between TUI and MP4 is not a valid universal target.

## Worked example (original fictional text)
```lrc
[00:00.000]Night turns into color
[00:02.500]We follow the light
[00:05.000]The city starts to glow
```
Expected: t=0 first cue; t=2499 first cue; t=2500 second cue; t=4999 second cue; t=5000 third cue; seek from 5100 back to 1000 first cue; paused at 2600 remains second cue independent of wall clock. Tests must include duplicate timestamps and empty lyric lines.

## Sync test plan
- Synthetic audio tick grid and fake AudioAdapter with injected latency/jitter.
- Boundary table, randomized timestamp monotonicity, seek/pause/resume/restart fuzz.
- Replay a recorded position trace through the evaluator and compare outputs at checkpoint timestamps.
- With encoded video, derive frame timing using ffprobe; optionally correlate burned-in cue/word markers with expected source times.
- Record median/p95/max observed error and environment; **50ms is an aspirational controlled-test target only**, not achieved or guaranteed.
- For render sample rate 30fps or 60fps note quantization floor (1 frame ~33.3ms or ~16.7ms); add mux/decoder error budgets.
- Video encoding can vary bytes across versions/hardware: prove semantic repeatability, not unconditional bitwise file identity.
