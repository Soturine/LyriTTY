/* Makes an MP4 in the page: each frame is drawn for its exact time and encoded by the browser, then written to a file
   by mp4.js. Nothing is recorded from the screen, so a slow computer takes longer but loses no frame. */
"use strict";
var Film = (() => {
  const FPS = 30, RATE = 48000, SECOND = 1e6;

  const view = (x) => (ArrayBuffer.isView(x) ? new Uint8Array(x.buffer, x.byteOffset, x.byteLength) : new Uint8Array(x)).slice();
  /** Lets the page answer. A timer would wait a second each time while the tab is hidden; a message does not. */
  const bell = new MessageChannel(), waiting = [];
  bell.port1.onmessage = () => waiting.shift()();
  const breath = () => new Promise((r) => { waiting.push(r); bell.port2.postMessage(0); });

  async function choose(w, h) {
    if (typeof VideoEncoder === "undefined" || typeof AudioEncoder === "undefined" || typeof AudioDecoder === "undefined") return null;
    const can = async (kind, config) => { try { return (await kind.isConfigSupported(config)).supported; } catch { return false; } };
    let video = null, audio = null;
    for (const codec of ["avc1.640028", "avc1.4d0028", "avc1.42e028"]) {
      const c = { codec, width: w, height: h, bitrate: 8e6, framerate: FPS, avc: { format: "avc" } };
      if (!video && await can(VideoEncoder, c)) video = c;
    }
    for (const codec of ["mp4a.40.2", "opus"]) {
      const c = { codec, sampleRate: RATE, numberOfChannels: 2, bitrate: 192000 };
      if (!audio && await can(AudioEncoder, c)) audio = c;
    }
    return video && audio ? { video, audio } : null;
  }

  /** The largest size this browser can encode: the one asked for, or two thirds of it (1080 lines become 720). */
  async function fit(w, h) {
    for (const [width, height] of [[w, h], [(w / 3) * 2, (h / 3) * 2]]) if (await choose(width, height)) return [width, height];
    return null;
  }

  const shut = (encoder) => { if (encoder.state !== "closed") encoder.close(); };

  /** Encodes `length` samples that `fill` writes. Returns the description players need. */
  async function encodeSound(config, length, fill, chunk, fail, stopped) {
    let entry = null;
    const encoder = new AudioEncoder({ error: fail, output: (c, meta) => {
      if (meta && meta.decoderConfig && meta.decoderConfig.description) entry = view(meta.decoderConfig.description);
      chunk(c);
    } });
    try {
      encoder.configure(config);
      for (let at = 0; at < length && !stopped(); at += 4800) {
        const n = Math.min(4800, length - at), data = new Float32Array(n * 2);
        fill(data.subarray(0, n), 0, at);
        fill(data.subarray(n), 1, at);
        const piece = new AudioData({ format: "f32-planar", sampleRate: RATE, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round((at * SECOND) / RATE), data });
        try { encoder.encode(piece); } finally { piece.close(); }
        do await breath(); while (encoder.encodeQueueSize > 20 && !stopped());
      }
      if (!stopped()) await encoder.flush();
      return entry;
    } finally { shut(encoder); }
  }

  /** Encoders start with a little silence of their own, and do not say how much. Send a click through and look. */
  async function delay(config) {
    const mark = 6000, got = [];
    let broken = null;
    const fail = (e) => { broken = e; };
    const click = (d, _, at) => { for (let i = 0; i < d.length; i++) if (at + i >= mark && at + i < mark + 240) d[i] = Math.sin((i * Math.PI) / 12) * 0.9; };
    const entry = await encodeSound(config, 14400, click, (c) => got.push(c), fail, () => broken);
    if (broken) throw broken;
    if (config.codec === "opus") return new DataView(entry.buffer).getUint16(10, true);
    let at = 0, found = null;
    const decoder = new AudioDecoder({ error: fail, output: (a) => {
      const d = new Float32Array(a.numberOfFrames);
      a.copyTo(d, { planeIndex: 0, format: "f32-planar" });
      if (found === null) { const i = d.findIndex((x) => Math.abs(x) > 0.3); if (i >= 0) found = at + i; }
      at += a.numberOfFrames;
      a.close();
    } });
    try {
      decoder.configure({ codec: config.codec, sampleRate: RATE, numberOfChannels: 2, description: entry });
      got.forEach((c) => decoder.decode(c));
      await decoder.flush();
    } finally { shut(decoder); }
    if (broken || found === null) return 1024;
    return Math.min(4096, Math.max(0, found - mark - 3)); // the click passes 0.3 at its third sample
  }

  /** `draw(t)` paints the canvas for millisecond t. Returns { blob, sound: codec }, or null when `stopped()` says so.
      Whatever goes wrong, both encoders are closed before this ends. */
  async function make({ buffer, canvas, from, to, draw, progress, stopped }) {
    const config = await choose(canvas.width, canvas.height);
    if (!config) throw new Error("unsupported");
    let broken = null;
    const fail = (e) => { broken = broken || e; }, stop = () => broken || stopped();
    const seconds = (to - from) / 1000, frames = Math.max(1, Math.round(seconds * FPS));
    const skip = await delay(config.audio);

    const sounds = new Mp4.Track("audio", RATE, config.audio.codec === "opus" ? 960 : 1024), first = Math.round((from * RATE) / 1000), count = Math.round(seconds * RATE);
    const channel = (c) => buffer.getChannelData(Math.min(c, buffer.numberOfChannels - 1));
    const songs = [channel(0), channel(1)];
    let soundShape = null;
    const soundDone = encodeSound(config.audio, count + skip, (d, c, at) => {
      const left = Math.min(d.length, count - at, songs[c].length - first - at); // after the song's end: silence
      if (left > 0) d.set(songs[c].subarray(first + at, first + at + left));
    }, (c) => sounds.push(c), fail, stop).then((x) => { soundShape = x; }, fail);

    const pictures = new Mp4.Track("video", FPS * 1000, 1000);
    let shape = null, colour = null;
    const encoder = new VideoEncoder({ error: fail, output: (c, meta) => {
      if (meta && meta.decoderConfig) { shape = view(meta.decoderConfig.description); colour = meta.decoderConfig.colorSpace || colour; }
      pictures.push(c);
    } });
    try {
      encoder.configure(config.video);
      for (let i = 0; i < frames && !stop(); i++) {
        draw(from + Math.floor((i * 1000) / FPS));
        const frame = new VideoFrame(canvas, { timestamp: Math.round((i * SECOND) / FPS), duration: Math.round(SECOND / FPS) });
        try { encoder.encode(frame, { keyFrame: i % (FPS * 2) === 0 }); } finally { frame.close(); }
        progress(i / frames);
        do await breath(); while (encoder.encodeQueueSize > 3 && !stop());
      }
      if (!stop()) await encoder.flush();
    } catch (e) { fail(e); } finally { shut(encoder); }
    await soundDone;
    if (stopped()) return null;
    if (broken) throw broken;
    if (pictures.sizes.length !== frames) throw new Error(`${pictures.sizes.length} of ${frames} frames`);
    pictures.close();
    sounds.close();
    pictures.order();
    Object.assign(pictures, { width: canvas.width, height: canvas.height, entry: Mp4.videoEntry(canvas.width, canvas.height, shape, colour) });
    Object.assign(sounds, { skip, entry: Mp4.soundEntry(config.audio.codec, soundShape) });
    return { blob: Mp4.write([pictures, sounds], seconds), sound: config.audio.codec };
  }

  return { make, choose, fit, FPS };
})();
