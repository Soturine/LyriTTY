/* Sound: reading a file, the picture of the wave, the bars, and a clock that follows what is heard.
   Nothing here leaves the page: files are decoded by the browser, in memory. */
"use strict";
var Sound = (() => {
  const RATE = 48000, STEP = 30, SIZE = 2048, BANDS = 64;
  const MAX_BYTES = 120 * 1024 * 1024, MAX_SECONDS = 15 * 60;
  const pause = () => new Promise((r) => setTimeout(r));

  /** The example's sound, made here from sums: a small tune written for this page. */
  async function example(seconds, wordTimes) {
    const c = new OfflineAudioContext(1, seconds * RATE, RATE), out = c.createGain();
    out.gain.value = 0.9;
    out.connect(c.destination);
    const hz = (n) => 440 * 2 ** ((n - 69) / 12);
    const note = (type, n, t, length, loud, cut = 4000) => {
      const o = c.createOscillator(), g = c.createGain(), f = c.createBiquadFilter();
      o.type = type; o.frequency.value = hz(n);
      f.frequency.value = cut;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(loud, t + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0008, t + length);
      o.connect(f).connect(g).connect(out);
      o.start(t); o.stop(t + length);
    };
    const chords = [[45, 60, 64, 69], [41, 60, 65, 69], [48, 60, 64, 67], [43, 59, 62, 67]];
    const noise = c.createBuffer(1, RATE / 10, RATE), grain = noise.getChannelData(0);
    for (let i = 0, x = 7; i < grain.length; i++) { x = (x * 16807) % 2147483647; grain[i] = x / 1073741823.5 - 1; }
    for (let beat = 0; beat < seconds * 2; beat++) {
      const t = beat / 2, [bass, ...chord] = chords[Math.floor(beat / 4) % 4];
      if (beat % 4 === 0) chord.forEach((n) => note("triangle", n, t, 1.95, 0.08, 3000));
      note("sawtooth", bass - 12 + (beat % 4 === 3 ? 12 : 0), t, 0.42, 0.24, 420);
      const kick = c.createOscillator(), k = c.createGain();
      kick.frequency.setValueAtTime(130, t);
      kick.frequency.exponentialRampToValueAtTime(42, t + 0.12);
      k.gain.setValueAtTime(beat % 2 ? 0.12 : 0.55, t);
      k.gain.exponentialRampToValueAtTime(0.001, t + 0.2);
      kick.connect(k).connect(out);
      kick.start(t); kick.stop(t + 0.21);
      for (const off of [0.25, ...(beat % 2 ? [0, 0.375] : [])]) {
        const s = c.createBufferSource(), g = c.createGain(), f = c.createBiquadFilter();
        s.buffer = noise; f.type = "highpass"; f.frequency.value = 6500;
        g.gain.setValueAtTime(0.2, t + off);
        g.gain.exponentialRampToValueAtTime(0.001, t + off + 0.06);
        s.connect(f).connect(g).connect(out);
        s.start(t + off);
      }
    }
    const tune = [76, 72, 74, 69, 72, 76, 79, 76, 74, 81, 77, 76, 72, 74];
    wordTimes.forEach((t, i) => note("square", tune[i % tune.length], t / 1000, 0.5, 0.09, 5200));
    return c.startRendering();
  }

  class Refused extends Error {}

  /** Some builds of WebKit have no sound at all: no song can be read there, and the page says so. */
  const deaf = typeof OfflineAudioContext === "undefined" || typeof AudioContext === "undefined";

  async function decode(file) {
    if (deaf) throw new Refused("deaf");
    if (file.size > MAX_BYTES) throw new Refused("big");
    let buffer;
    try {
      buffer = await new OfflineAudioContext(2, 1, RATE).decodeAudioData(await file.arrayBuffer());
    } catch { throw new Refused("unreadable"); }
    if (buffer.duration > MAX_SECONDS) throw new Refused("long");
    if (buffer.duration < 0.5) throw new Refused("unreadable");
    return buffer;
  }

  /** In-place FFT of SIZE points; `re` holds the samples and `im` zeros. */
  const cos = new Float32Array(SIZE / 2), sin = new Float32Array(SIZE / 2), swap = new Uint16Array(SIZE);
  for (let i = 0; i < SIZE / 2; i++) { cos[i] = Math.cos((2 * Math.PI * i) / SIZE); sin[i] = Math.sin((2 * Math.PI * i) / SIZE); }
  for (let i = 1, j = 0; i < SIZE; i++) {
    let bit = SIZE >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit; swap[i] = j;
  }
  function fft(re, im) {
    for (let i = 0; i < SIZE; i++) if (i < swap[i]) { const x = re[i]; re[i] = re[swap[i]]; re[swap[i]] = x; }
    for (let half = 1; half < SIZE; half *= 2) {
      const jump = SIZE / (2 * half);
      for (let i = 0; i < SIZE; i += 2 * half) for (let k = 0, w = 0; k < half; k++, w += jump) {
        const a = i + k, b = a + half;
        const x = re[b] * cos[w] + im[b] * sin[w], y = im[b] * cos[w] - re[b] * sin[w];
        re[b] = re[a] - x; im[b] = im[a] - y; re[a] += x; im[a] += y;
      }
    }
  }

  /** Bars and wave of a whole song, worked out once: the same instant always gives the same picture. */
  async function analyse(buffer, progress = () => {}) {
    const n = buffer.length, mono = new Float32Array(n);
    for (let c = 0; c < buffer.numberOfChannels; c++) {
      const d = buffer.getChannelData(c);
      for (let i = 0; i < n; i++) mono[i] += d[i] / buffer.numberOfChannels;
    }
    const wide = RATE / 100, peaks = new Float32Array(Math.ceil(n / wide));
    for (let i = 0; i < n; i++) { const x = Math.abs(mono[i]), k = (i / wide) | 0; if (x > peaks[k]) peaks[k] = x; }
    const top = Math.max(0.02, peaks.reduce((a, b) => Math.max(a, b), 0));
    const hop = RATE / STEP, steps = Math.ceil(n / hop), levels = new Uint8Array(steps * BANDS);
    const window = Float32Array.from({ length: SIZE }, (_, i) => 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (SIZE - 1)));
    const edge = Array.from({ length: BANDS + 1 }, (_, i) => Math.ceil((45 * (15000 / 45) ** (i / BANDS) * SIZE) / RATE));
    const re = new Float32Array(SIZE), im = new Float32Array(SIZE), held = new Float32Array(BANDS);
    let rest = performance.now();
    for (let s = 0; s < steps; s++) {
      const from = s * hop - SIZE / 2;
      for (let i = 0; i < SIZE; i++) re[i] = (mono[from + i] || 0) * window[i];
      im.fill(0);
      fft(re, im);
      for (let b = 0; b < BANDS; b++) {
        const lo = Math.max(1, edge[b]), hi = Math.max(lo + 1, edge[b + 1]);
        let high = 0;
        for (let k = lo; k < hi; k++) high = Math.max(high, re[k] * re[k] + im[k] * im[k]);
        const size = Math.sqrt(high) * (4 / SIZE);
        const db = 20 * Math.log10(Math.max(size, 1e-7)) - 4 + (12 * b) / (BANDS - 1);
        const level = size <= 1e-6 ? 0 : Math.min(1, Math.max(0, (db + 62) / 48));
        held[b] = Math.max(level, held[b] * 0.64); // quick to rise, slow to fall
        levels[s * BANDS + b] = Math.round(held[b] * 255);
      }
      if (performance.now() - rest > 24) { progress(s / steps); await pause(); rest = performance.now(); }
    }
    const at = (t) => {
      const i = Math.floor((t * STEP) / 1000);
      return i >= 0 && i < steps ? levels.subarray(i * BANDS, (i + 1) * BANDS) : new Uint8Array(BANDS);
    };
    return { at, peaks, top, duration: Math.round(buffer.duration * 1000) };
  }

  /** Plays a buffer and says which millisecond is being heard. Without sound it follows the page's clock. */
  class Player {
    constructor() { this.buffer = null; this.duration = 0; this.at = 0; this.playing = false; this.muted = true; this.interrupted = () => {}; }

    load(buffer) { this.pause(); this.buffer = buffer; this.duration = Math.round(buffer.duration * 1000); this.at = 0; }

    context() {
      if (!this.ctx) {
        try { this.ctx = new AudioContext({ latencyHint: "interactive" }); } catch { return null; }
        this.ctx.onstatechange = () => {
          if (this.ctx.state === "running" || !this.source) return;
          this.pause();
          this.interrupted();
        };
        this.out = this.ctx.createGain();
        this.out.connect(this.ctx.destination);
      }
      return this.ctx;
    }

    /** Milliseconds. What the ear hears now is what the device was given a moment ago. */
    now() {
      if (!this.playing) return this.at;
      const t = this.source ? (this.ctx.currentTime - this.origin - (this.ctx.outputLatency || 0)) * 1000
        : performance.now() - this.origin;
      return Math.min(this.duration, Math.max(this.at, Math.floor(this.at + t)));
    }

    async play() {
      if (this.playing || !this.buffer) return;
      if (this.at >= this.duration) this.at = 0;
      if (!this.muted) {
        const ctx = this.context();
        if (ctx && ctx.state !== "running") await Promise.race([ctx.resume().catch(() => {}), new Promise((r) => setTimeout(r, 1500))]);
        if (this.playing) return;
        if (!ctx || ctx.state !== "running") { this.muted = true; return this.play(); } // waiting longer would look broken
        this.source = ctx.createBufferSource();
        this.source.buffer = this.buffer;
        this.source.connect(this.out);
        this.origin = ctx.currentTime + 0.02;
        this.source.start(this.origin, this.at / 1000);
      } else this.origin = performance.now();
      this.playing = true;
    }

    pause() {
      if (!this.playing) return;
      this.at = this.now();
      this.playing = false;
      if (this.source) { this.source.stop(); this.source.disconnect(); this.source = null; }
    }

    async seek(t) {
      const again = this.playing;
      this.pause();
      this.at = Math.round(Math.min(this.duration, Math.max(0, t)));
      if (again) await this.play();
    }

    async mute(on) {
      const again = this.playing;
      this.pause();
      this.muted = on;
      if (again) await this.play();
    }
  }

  return { deaf, example, decode, analyse, Player, Refused, BANDS };
})();
