EN: dict[str, str] = {
    # terminal player
    "tui.line": "line",
    "tui.silent": "SILENT PREVIEW",
    "tui.silent_fallback": "Continuing without sound.",
    "tui.calm": "reduced motion",
    "tui.estimated": "estimated word times",
    "tui.unsaved": "unsaved",
    "tui.keys": "space play  ←/→ seek  t theme  f film  y sync  a/b loop  ? help  q quit",
    "tui.keys_sync": "SYNC  enter tap line  w tap word  backspace undo  space play  -/= speed  ctrl+s save  esc done",
    "tui.volume": "Volume {n}%",
    "tui.muted": "Muted",
    "tui.unmuted": "Sound on",
    "tui.mark_a": "Start at {at}. Press b at the end.",
    "tui.need_a": "Press a at the start first, then b at least 0.3 s later.",
    "tui.loop": "Loop {a} to {b}. Press l to clear.",
    "tui.film": "Film Mode. Esc to leave, r for a new take.",
    "tui.sync_done": "Every line has a time. Press ctrl+s to save.",
    "tui.saved": "Saved {name}",
    "tui.quit_unsaved": "Unsaved changes. Press ctrl+s to save, or q again to quit.",
    "tui.help": """LyriTTY keys

Playback
  space            play / pause
  ← →              seek 5 s      shift: 1 s
  , .              seek 0.1 s
  r                back to the start
  ↑ ↓  m           volume, mute
  - =              speed (pitch follows)

Look
  t / T            next / previous theme
  v                visualizer on / off
  n                reduced motion

Excerpt and Film Mode
  a  b             set start and end, loop between them
  l                clear the loop
  f                Film Mode: only the lyrics, after a countdown
  esc              leave Film Mode or sync

Sync
  y                sync mode
  enter            stamp the marked line at the current time
  w                stamp the next word of the current line
  [ ]              show all lines 50 ms earlier / later
  backspace        undo        ctrl+y  redo
  ctrl+s           save the project

  ?                close this help     q  quit""",
    # edit labels (undo menu)
    "edit.theme": "Change theme",
    "edit.tap": "Tap line",
    "edit.tap_word": "Tap word",
    "edit.offset": "Global offset",
    "edit.save": "Save",
}
