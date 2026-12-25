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

## In real browsers
`node tools/check_browsers.mjs` opens the built page in the browsers it is told to, uses it from the song to the finished video, and decodes that video with FFmpeg. It also breaks an encoder on purpose, stops halfway, and lists every address the page asks for. Run it after any change here; `verify.py` does not. How to prepare it is at the top of the file.

| Browser | Works | Video |
|---|---|---|
| Chrome 159, Edge 159 | Yes | H.264 + AAC, plays everywhere |
| Firefox 162 | Yes | H.264 + Opus; the page says that some phones and editors cannot read the sound |
| WebKit 27.2 on Linux | Yes | H.264 + AAC |
| Safari, iPhone, Android | Not tried (G-20 in the [gap register](../docs/engineering/gaps.md)) | Safari older than 26 has no sound encoder: everything works except the video, and the page says so |

By hand on 2026-12-24, in Chrome: tapping with Enter, undo, dragging a line, ten looks, a video made in a hidden tab, and opening from the disk. No screen reader was used.

**Limits:** a song up to 15 minutes and 120 MB, a file up to 3.7 GB, 30 frames per second. The tab must stay open while the video is made. If the browser cannot encode 1080 lines, the page makes 720 and says so.

## Publishing
The page is at https://soturine.github.io/LyriTTY/, served by GitHub Pages from the root of the branch `gh-pages`. That branch holds only the built folder, so the project's internal documents are not part of the site.

**It publishes itself.** When something the page is made of changes on `main`, [the workflow](../.github/workflows/site.yml) runs the tests the page depends on, builds it, commits it to `gh-pages` with the name of the commit it came from, and compares every published file with the built one. If the checks or the build fail, nothing is published and the old page stays. It opens no browser: run `check_browsers.mjs` before merging.

- **To publish without a change:** `gh workflow run site.yml`
- **To see what happened:** `gh run list --workflow site.yml`
- **To go back:** revert the change on `main`. The page follows.
- **By hand, if the workflow cannot run:** build from a clean `main`, put the content of the folder on `gh-pages` as a new commit that names the commit it came from, push it, and compare the published files with the built ones.

The addresses inside the page expect the one above.
