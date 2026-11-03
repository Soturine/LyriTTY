# File contracts, presets, and CLI design

**Proposal:** subject to prototypes and schema tests. Example is illustrative and not loadable by an existing application.

## Project manifest
Use JSON as portable baseline, UTF-8, milliseconds, explicit schema version and relative file paths where possible. Do not embed binary audio or protected lyrics by default.

```json
{
  "schema_version": "0.1-draft",
  "project_id": "example-original-track",
  "media": {"path": "./assets/original-demo.wav", "sha256": "<fill-after-import>"},
  "lyrics": {"path": "./assets/original-demo.lrc", "format": "lrc", "global_offset_ms": 0},
  "preset": {"id": "neon-typewriter", "version": "0.1"},
  "render": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1}
}
```

Hashing imported content may serve provenance/reproducibility; it does not grant permission to publish.

## LRC baseline
Support `[mm:ss.xx]`, `[mm:ss.xxx]`, optional metadata tags, UTF-8 BOM, blank lines, multiple timestamps on a single lyric, timing offsets (with explicit precedence), out-of-order source entries, CRLF, accents. Do not assume every LRC supports word timestamps. Enhanced tags must be parsed only if versioned/validated; Lyricsfile interoperability needs format/implementation verification.

## Preset schema
Name, version, palette tokens, font fallback list, line alignment, active cue style, animation timeline (typewriter, cursor, highlight), accessibility defaults, output layout overrides. No JS/Python/plugin commands in imported preset data. Validate numeric bounds and reject unknown dangerous constructs.

## CLI contract
```text
lyritty --help
lyritty play <audio> --lyrics <lrc> [--theme NAME] [--offset-ms N]
lyritty render <project> --preset <PROFILE> --output <path> [--start-ms N --end-ms N]
lyritty doctor [--json]
lyritty project validate <project> [--json]
```

Return exit 0 for success; 2 for user validation/usage errors; 3 for local dependency failures; 4 for permission/output failures; 5 for unexpected internal errors. Error messages include remedial instructions, and JSON mode returns stable error codes (not stack traces by default). No auto-lookup without opt-in.

## Playback and export
Seek keyboard units should be configurable; render profiles include 1080x1920 30fps and smaller fast-preview mode. Portrait video with black/colored safe-zone backgrounds. Explicit audio loop/crop policy and final-frame duration. Honor output overwrite flag; write to temp then atomically move when possible. No shell interpolation, paths validated.

## Interoperability
An LRC file must remain usable outside LyriTTY. Project manifest export/import compatible across supported minor versions or fails with migration guidance. Presets include license and attribution fields where community sharing is permitted. Unicode grapheme-safe display.
