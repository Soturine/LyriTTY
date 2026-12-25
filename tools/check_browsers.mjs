/* Uses the web page in real browsers as a visitor would, and checks the video each one makes with FFmpeg.

     python tools/build_site.py
     node tools/check_browsers.mjs [--site FOLDER | --url ADDRESS] [--browsers chrome,msedge,firefox,webkit] [--out FOLDER]

   Needs Node 22, FFmpeg and Playwright. Playwright is not a dependency of LyriTTY: install it in any other folder
   (`npm i playwright && npx playwright install firefox webkit`) and name that folder in PLAYWRIGHT_HOME.
   The song is made here: silence with a beep at 1 s and at 3 s, and a line of lyrics at the same moments. */
import { execFileSync } from "node:child_process";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const option = (name, other) => { const i = process.argv.indexOf(`--${name}`); return i < 0 ? other : process.argv[i + 1]; };
const site = path.resolve(option("site", ".local/site")), out = path.resolve(option("out", ".local/browsers"));
const { chromium, firefox, webkit } = createRequire(path.join(process.env.PLAYWRIGHT_HOME || ".", "x.js"))("playwright");
mkdirSync(out, { recursive: true });

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".gif": "image/gif" };
const server = createServer((q, a) => {
  const file = path.join(site, decodeURIComponent(new URL(q.url, "http://x").pathname).replace(/\/$/, "/index.html"));
  try {
    if (!file.startsWith(site)) throw new Error("outside");
    a.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" }).end(readFileSync(file));
  } catch { a.writeHead(404).end(); }
}).listen(0, "127.0.0.1");
await new Promise((r) => server.once("listening", r));
const home = option("url", `http://127.0.0.1:${server.address().port}/`);

const RATE = 48000, LENGTH = 6;
function wav() {
  const n = RATE * LENGTH, b = Buffer.alloc(44 + n * 4);
  b.write("RIFF", 0); b.writeUInt32LE(36 + n * 4, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20); b.writeUInt16LE(2, 22); b.writeUInt32LE(RATE, 24); b.writeUInt32LE(RATE * 4, 28);
  b.writeUInt16LE(4, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(n * 4, 40);
  for (const at of [1, 3]) for (let i = 0; i < RATE / 5; i++) {
    const v = Math.round(Math.sin((2 * Math.PI * 1000 * i) / RATE) * 24000), o = 44 + (at * RATE + i) * 4;
    b.writeInt16LE(v, o); b.writeInt16LE(v, o + 2);
  }
  return b;
}
const LYRICS = "[00:01.000]MARK\n[00:01.500]\n[00:03.000]MARK\n[00:03.500]\n";

const ff = (tool, ...args) => execFileSync(tool, ["-v", "error", ...args], { maxBuffer: 1 << 30 });
/** What the finished file really contains, as FFmpeg reads it. */
function examine(file) {
  const facts = JSON.parse(ff("ffprobe", "-count_frames", "-show_streams", "-show_format", "-of", "json", file));
  const v = facts.streams.find((s) => s.codec_type === "video"), a = facts.streams.find((s) => s.codec_type === "audio");
  const grey = ff("ffmpeg", "-i", file, "-vf", "scale=90:90:flags=area,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-");
  const pictures = Array.from({ length: grey.length / 8100 }, (_, i) => grey.subarray(i * 8100, (i + 1) * 8100));
  const changed = pictures.map((x, i) => i > 0 && x.reduce((m, v, k) => m + (Math.abs(v - pictures[i - 1][k]) > 40), 0) > 5);
  const raw = ff("ffmpeg", "-i", file, "-ac", "1", "-ar", String(RATE), "-f", "f32le", "-");
  const pcm = new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + (raw.length & ~3)));
  const starts = (list, on, gap) => { const r = []; let last = -1e9; list.forEach((x, i) => { if (on(x)) { if (i - last > gap) r.push(i); last = i; } }); return r; };
  return {
    video: v.codec_name, audio: a.codec_name, size: `${v.width}x${v.height}`, frames: +v.nb_read_frames, length: +facts.format.duration,
    bytes: +facts.format.size, lines: starts(changed, Boolean, 5).map((i) => i / 30), beeps: starts(pcm, (x) => Math.abs(x) > 0.2, RATE / 10).map((i) => i / RATE),
  };
}

const browsers = {
  chrome: () => chromium.launch({ channel: "chrome" }), msedge: () => chromium.launch({ channel: "msedge" }),
  chromium: () => chromium.launch(), firefox: () => firefox.launch(), webkit: () => webkit.launch(),
};

async function visit(name) {
  const browser = await browsers[name]();
  const said = [], errors = [], asked = new Set(), r = { browser: `${name} ${browser.version()}`, checks: {} };
  const shoot = async (at, file) => { // Playwright adds a style for this, which the page rightly refuses
    errors.muted = true;
    await at.screenshot({ path: path.join(out, file) });
    await at.waitForTimeout(200);
    errors.muted = false;
  };
  const ok = (what, good, detail = "") => { r.checks[what] = good ? "ok" : `FAIL ${detail}`; };
  try {
    const page = await (await browser.newContext({ viewport: { width: 1366, height: 768 }, acceptDownloads: true })).newPage();
    page.on("pageerror", (e) => errors.push(e.message));
    await page.addInitScript(() => { const Real = MessageChannel; window.channels = 0; window.MessageChannel = class extends Real { constructor() { super(); window.channels++; } }; });
    page.on("console", (m) => m.type() === "error" && !errors.muted && errors.push(m.text()));
    page.on("request", (q) => asked.add(q.url().split("/").slice(0, 3).join("/")));
    const toast = async () => { const x = await page.locator("#toast span").textContent(); said.push(x); return x; };
    await page.goto(home);
    r.can = await page.evaluate(async () => {
      const seen = { VideoEncoder: typeof VideoEncoder, AudioEncoder: typeof AudioEncoder, segmenter: !!(window.Intl && Intl.Segmenter) };
      const size = Film.fit ? await Film.fit(1080, 1920) : [1080, 1920], c = size && await Film.choose(...size);
      return { ...seen, encoders: c && [c.video.codec, c.audio.codec] };
    });
    ok("letters", await page.evaluate(() => ["e\u0301", "👩‍👩‍👧", "🇧🇷", "한"].every((x) => Engine.count(x) === 1)));
    await page.locator(".hello [data-do=make]").click();
    if (await page.evaluate(() => typeof OfflineAudioContext === "undefined")) { // Playwright's WebKit for Windows
      ok("no sound is explained", /cannot open sound/.test(await page.locator("#song-note").textContent()));
      await page.locator("#song-file").setInputFiles({ name: "beeps.wav", mimeType: "audio/wav", buffer: wav() });
      await page.waitForFunction(() => document.querySelector("#toast").classList.contains("show"));
      ok("and again when a song is chosen", /cannot open sound/.test(await toast()), said.at(-1));
      r.stopped = "this browser has no sound";
      return r;
    }
    await page.locator("#song-file").setInputFiles({ name: "notes.mp3", mimeType: "audio/mpeg", buffer: Buffer.from("not audio") });
    await page.waitForFunction(() => document.querySelector("#toast").classList.contains("show"));
    ok("a broken song is explained", /could not read/.test(await toast()));
    await page.locator("#song-file").setInputFiles({ name: "beeps.wav", mimeType: "audio/wav", buffer: wav() });
    await page.waitForFunction(() => !document.body.classList.contains("busy") && !document.body.classList.contains("no-song"));
    await page.locator(".steps [data-step=lyrics]").click();
    const file = (text) => ({ name: "words.lrc", mimeType: "text/plain", buffer: Buffer.from(text) });
    await page.locator("#lyrics-file").setInputFiles(file("x\n".repeat(3000)));
    await page.waitForTimeout(400);
    ok("too many lines are explained", /2,000/.test(await toast()), said.at(-1));
    await page.locator("#lyrics-file").setInputFiles(file(LYRICS));
    await page.waitForFunction(() => document.querySelector("#words").value === "MARK\nMARK");
    await page.locator(".transport .play").click();
    const plays = page.waitForFunction(() => document.querySelector("#clock").textContent >= "0:01.000", null, { timeout: 6000 });
    ok("it plays, even without a sound device", await plays.then(() => true, () => false), await page.locator("#clock").textContent());
    await page.locator(".transport .play").click();
    await page.locator(".steps [data-step=look]").click();
    await page.locator("label.look:has([value=high-contrast])").click();
    await page.locator(".steps [data-step=video]").click();
    await shoot(page, `${name}.png`);
    const make = async () => {
      const begun = Date.now();
      await page.locator(".record").click();
      await page.waitForFunction(() => !document.body.classList.contains("recording"), null, { timeout: 90000 });
      return (Date.now() - begun) / 1000;
    };
    if (!r.can.encoders) {
      await make();
      ok("no encoder is explained", /cannot make videos/.test(await toast()), said.at(-1));
    } else {
      // pressed inside the page: from outside, a fast browser has finished these few seconds before the click arrives
      await page.evaluate(() => {
        const text = document.querySelector("#record-text");
        new MutationObserver((_, seen) => {
          if (/[1-9]\d*%/.test(text.textContent)) { seen.disconnect(); document.querySelector(".record").click(); }
        }).observe(text, { childList: true, characterData: true, subtree: true });
      });
      await page.locator(".record").click();
      await page.waitForFunction(() => !document.body.classList.contains("recording"));
      ok("stopping leaves no video", /not made/.test(await toast()) && await page.locator("#result").isHidden(), said.at(-1));
      for (const [i, shape] of ["9:16", "16:9"].entries()) {
        await page.locator(`.shapes label:has([value="${shape}"])`).click();
        const seconds = await make();
        const target = path.join(out, `${name}-${i}.mp4`), waiting = page.waitForEvent("download", { timeout: 15000 });
        if (await page.locator("#result").isHidden()) { ok(`video ${shape}`, false, await toast()); break; }
        await page.locator("#film-link").click();
        await (await waiting).saveAs(target);
        const got = examine(target), near = (list, wanted, by) => list.length === wanted.length && list.every((x, k) => Math.abs(x - wanted[k]) <= by);
        r[`video ${shape}`] = { seconds, ...got };
        ok(`video ${shape}`, got.frames === LENGTH * 30 && Math.abs(got.length - LENGTH) < 0.05 && near(got.lines.filter((x) => x % 1 < 0.001), [1, 3], 0.001) && got.lines.length <= 4 && near(got.beeps, [1, 3], 0.003),
          JSON.stringify(got));
      }
      ok("frames leave nothing behind", await page.evaluate(() => window.channels < 5), "a channel for every frame: long videos fill the memory");
      ok("Opus sound is announced", (r["video 9:16"]?.audio === "opus") === /Opus/.test(await page.locator("#film-note").textContent().catch(() => "")));
      await page.evaluate(() => {
        const real = VideoEncoder.prototype.encode;
        let n = 0;
        window.shutDown = [];
        for (const K of [VideoEncoder, AudioEncoder]) { const c = K.prototype.close; K.prototype.close = function () { window.shutDown.push(K.name); return c.call(this); }; }
        VideoEncoder.prototype.encode = function (...a) { if (++n > 20) { VideoEncoder.prototype.encode = real; throw new DOMException("no memory", "QuotaExceededError"); } return real.apply(this, a); };
      });
      errors.muted = true;
      await make();
      errors.muted = false;
      ok("an encoder that fails is explained", /could not make/.test(await toast()), said.at(-1));
      ok("and is closed", await page.evaluate(() => ["VideoEncoder", "AudioEncoder"].every((k) => window.shutDown.includes(k))));
      await make();
      ok("and the next video works", /is ready/.test(await toast()), said.at(-1));
      await page.waitForFunction(() => { const v = document.querySelector("#film"); return v.error || v.videoWidth; }, null, { timeout: 10000 }).catch(() => {});
      const shown = await page.evaluate(() => { const v = document.querySelector("#film"); return [v.error && v.error.message, v.videoWidth, v.duration]; });
      ok("the browser plays its own file", !shown[0] && shown[1] > 0, JSON.stringify(shown));
    }
    await page.reload();
    ok("the lyrics are still here", await page.evaluate(() => document.querySelector("#words") && !!localStorage.getItem("lyritty.piece")));
    const phone = await (await browser.newContext({ viewport: { width: 390, height: 844 }, reducedMotion: "reduce" })).newPage();
    phone.on("pageerror", (e) => errors.push(`phone: ${e.message}`));
    await phone.goto(`${home}pt-BR/`);
    await phone.locator(".hello [data-do=make]").click();
    await phone.waitForTimeout(500);
    ok("less motion is respected and explained", /menos movimento/.test(await phone.locator("#calm-note").textContent()));
    ok("fits a phone", await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "scrolls sideways");
    await shoot(phone, `${name}-phone.png`);
  } catch (e) { ok("the visit", false, e.message.split("\n")[0]); } finally {
    await browser.close();
    ok("no errors", errors.length === 0, errors.join(" | ").slice(0, 400));
    const others = [...asked].filter((x) => x !== new URL(home).origin && !x.startsWith("blob:") && !x.startsWith("data:"));
    ok("nothing sent elsewhere", others.length === 0, others.join(" "));
  }
  return r;
}

const names = option("browsers", "chrome,msedge,firefox,webkit").split(",");
const results = await Promise.all(names.map((x) => visit(x).catch((e) => ({ browser: x, checks: { "it starts": `FAIL ${e.message.split("\n")[0]}` } }))));
server.close();
writeFileSync(path.join(out, "results.json"), JSON.stringify(results, null, 1));
for (const r of results) {
  const bad = Object.entries(r.checks).filter(([, x]) => x !== "ok");
  console.log(`${bad.length ? "FAIL" : "ok  "} ${r.browser}: ${Object.keys(r.checks).length - bad.length} of ${Object.keys(r.checks).length} checks; makes ${r.stopped || r.can?.encoders?.join(" + ") || "no video"}`);
  for (const [k, x] of bad) console.log(`       ${k}: ${x}`);
}
process.exit(results.some((r) => Object.values(r.checks).some((x) => x !== "ok")) ? 1 : 0);
