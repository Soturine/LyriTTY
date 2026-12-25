# The web page

Shows LyriTTY and makes a simple lyric video from a visitor's own song, inside the browser. Why it is built this way: [ADR-023](../docs/architecture/decisions.md).

```powershell
python tools/build_site.py            # writes .local/site
```

Open `.local/site/index.html`, or give another folder as an argument. The Studio's packages must be installed, because Qt makes the still pictures.

| File | What it does |
|---|---|
| `page.html`, `text.en.json`, `text.pt-BR.json` | One page, filled in once for each language |
| `style.css` | The page wears the look in use: all its colours are variables |
| `engine.js` | Reads lyrics and says what is on screen at a given millisecond, as the Python code does |
| `painter.js` | Draws that on a canvas: the page, the preview and the video |
| `sound.js` | Decodes the song, works out the wave and the bars, and follows what is being heard |
| `film.js` | Draws and encodes the video frame by frame |
| `mp4.js` | Writes the MP4 file |
| `page.js` | The player, the editor and everything that can be pressed |

The looks and the example lyrics come from the program (`data.js`, written by the build). `tests/unit/test_web.py` compares the two engines and checks the languages, the contrast of every look, and that nothing is loaded from or sent to other sites.

## Rules
- Nothing the visitor opens may leave the browser. The page's policy forbids connections; keep it so.
- No code, font or picture from other sites.
- Everything works from the keyboard and without movement (`prefers-reduced-motion`).
- A change to how lyrics are read or shown is made in Python first, then here. The test fails until both agree.

## Checked by hand
On 2026-12-24, in Chrome on Windows 10, driven by a script: a WAV song, typed lyrics, tapping with Enter, undo, dragging a line, ten looks, three formats, cancelling, a video made in a hidden tab, a file that is not audio, a phone-sized window in Portuguese, reduced motion, and opening from the disk. Not tried: other browsers, real phones, a screen reader (G-20 in the [gap register](../docs/engineering/gaps.md)).

## Publishing
The page is at https://soturine.github.io/LyriTTY/, served by GitHub Pages from the root of the branch `gh-pages`. That branch holds only the built folder, so the project's internal documents are not part of the site.

A change on `main` does not publish itself. To publish again, build from a clean `main`, put the content of the folder on `gh-pages` as a new commit that names the commit it came from, push it, and compare the published files with the built ones. The addresses inside the page expect the one above.
