/* Makes an MP4 in the page: each frame is drawn for its exact time and encoded by the browser, then written to a file
   here. Nothing is recorded from the screen, so a slow computer takes longer but loses no frame. */
"use strict";
var Film = (() => {
  const FPS = 30, RATE = 48000, SECOND = 1e6;

  // -- the file ---------------------------------------------------------------------------------------------------
  const bytes = (...parts) => {
    const flat = parts.flat(Infinity).map((x) => (typeof x === "string" ? new TextEncoder().encode(x) : typeof x === "number" ? Uint8Array.of(x) : x));
    const out = new Uint8Array(flat.reduce((n, x) => n + x.length, 0));
    let at = 0;
    for (const x of flat) { out.set(x, at); at += x.length; }
    return out;
  };
  const u16 = (x) => [(x >> 8) & 255, x & 255];
  const u32 = (x) => [(x >>> 24) & 255, (x >>> 16) & 255, (x >>> 8) & 255, x & 255];
  const zero = (n) => new Uint8Array(n);
  const box = (name, ...inside) => { const b = bytes(...inside); return bytes(u32(b.length + 8), name, b); };
  const full = (name, flags, ...inside) => box(name, u32(flags), ...inside);
  const table = (name, rows, width = 1) => {
    const b = new Uint8Array(rows.length * 4), v = new DataView(b.buffer);
    rows.forEach((x, i) => v.setUint32(i * 4, x));
    return full(name, 0, u32(rows.length / width), b);
  };
  const MATRIX = [0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000].flatMap(u32);

  /** Equal neighbours become (how many, value) pairs. */
  function runs(values) {
    const out = [];
    for (const v of values) if (out.length && out[out.length - 1] === v) out[out.length - 2]++; else out.push(1, v);
    return out;
  }

  /** tracks: [{ kind, scale, step, samples: [{ data, key, shift }], entry, skip, width, height }] */
  function write(tracks, seconds) {
    const head = box("ftyp", "isom", u32(0x200), "isomiso2avc1mp41");
    const parts = [];
    tracks.forEach((t) => { t.chunks = []; });
    // half a second of picture, then half a second of sound: players read them side by side
    for (let half = 0; tracks.some((t) => (t.at || 0) < t.samples.length); half++) for (const t of tracks) {
      const from = t.at || 0, to = Math.min(t.samples.length, Math.ceil(((half + 1) * t.scale) / t.step / 2));
      if (to <= from) continue;
      t.chunks.push({ n: to - from, part: parts.length });
      for (let i = from; i < to; i++) parts.push(t.samples[i].data);
      t.at = to;
    }
    const starts = [0];
    for (const p of parts) starts.push(starts[starts.length - 1] + p.length);
    const size = starts[starts.length - 1];
    if (size > 0xf0000000) throw new RangeError("too large");
    const long = Math.round(seconds * 1000);
    const moov = (base) => box("moov",
      full("mvhd", 0, zero(8), u32(1000), u32(long), u32(0x10000), u16(0x100), zero(10), MATRIX, zero(24), u32(tracks.length + 1)),
      ...tracks.map((t, i) => {
        const video = t.kind === "video", length = t.samples.length * t.step;
        const stsc = [];
        t.chunks.forEach((c, k) => { if (!k || c.n !== t.chunks[k - 1].n) stsc.push(k + 1, c.n, 1); });
        const keys = t.samples.flatMap((s, k) => (s.key ? [k + 1] : []));
        return box("trak",
          full("tkhd", 3, zero(8), u32(i + 1), zero(4), u32(long), zero(8), u16(0), u16(0), u16(video ? 0 : 0x100), u16(0), MATRIX, u32((t.width || 0) * 65536), u32((t.height || 0) * 65536)),
          box("edts", full("elst", 0, u32(1), u32(long), u32(t.skip), u32(0x10000))),
          box("mdia",
            full("mdhd", 0, zero(8), u32(t.scale), u32(length), u16(0x55c4), u16(0)),
            full("hdlr", 0, zero(4), video ? "vide" : "soun", zero(12), video ? "Video" : "Sound", 0),
            box("minf", video ? full("vmhd", 1, zero(8)) : full("smhd", 0, zero(4)),
              box("dinf", full("dref", 0, u32(1), full("url ", 1))),
              box("stbl", full("stsd", 0, u32(1), t.entry),
                table("stts", [t.samples.length, t.step], 2),
                t.samples.some((s) => s.shift) ? table("ctts", runs(t.samples.map((s) => s.shift)), 2) : zero(0),
                video ? table("stss", keys) : zero(0),
                table("stsc", stsc, 3),
                full("stsz", 0, u32(0), table("size", t.samples.map((s) => s.data.length)).subarray(12)),
                table("stco", t.chunks.map((c) => base + starts[c.part]))))));
      }));
    const base = head.length + moov(0).length + 8;
    return new Blob([head, moov(base), bytes(u32(size + 8), "mdat"), ...parts], { type: "video/mp4" });
  }

  function videoEntry(w, h, config, colour) {
    const c = colour && colour.matrix ? { bt709: 1, bt470bg: 5, smpte170m: 6 } : null;
    const nclx = c && c[colour.matrix] && c[colour.primaries]
      ? box("colr", "nclx", u16(c[colour.primaries]), u16(colour.transfer === "iec61966-2-1" ? 13 : c[colour.transfer] || 1), u16(c[colour.matrix]), colour.fullRange ? 128 : 0) : zero(0);
    return box("avc1", zero(6), u16(1), zero(16), u16(w), u16(h), u32(0x480000), u32(0x480000), zero(4), u16(1), zero(32), u16(24), u16(0xffff), box("avcC", config), nclx);
  }

  function soundEntry(codec, config) {
    const common = [zero(6), u16(1), zero(8), u16(2), u16(16), zero(4), u32(RATE * 65536)];
    if (codec === "opus") { // the header's numbers turn around: Ogg is little-endian, MP4 is not
      const v = new DataView(config.buffer, config.byteOffset);
      return box("Opus", ...common, box("dOps", 0, 2, u16(v.getUint16(10, true)), u32(v.getUint32(12, true)), u16(v.getUint16(16, true)), 0));
    }
    const tag = (n, ...x) => { const b = bytes(...x); return bytes(n, 0x80, 0x80, 0x80, b.length, b); };
    return box("mp4a", ...common, full("esds", 0, tag(3, u16(2), 0,
      tag(4, 0x40, 0x15, zero(3), u32(192000), u32(192000), tag(5, config)), tag(6, 2))));
  }

  // -- the browser's encoders ---------------------------------------------------------------------------------------
  const view = (x) => (ArrayBuffer.isView(x) ? new Uint8Array(x.buffer, x.byteOffset, x.byteLength) : new Uint8Array(x)).slice();
  const breath = () => new Promise((r) => { const c = new MessageChannel(); c.port1.onmessage = r; c.port2.postMessage(0); });

  async function choose(w, h) {
    if (typeof VideoEncoder === "undefined" || typeof AudioEncoder === "undefined") return null;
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

  function encodeSound(config, length, fill, chunk, fail) {
    let entry = null;
    const encoder = new AudioEncoder({ error: fail, output: (c, meta) => {
      if (meta && meta.decoderConfig && meta.decoderConfig.description) entry = view(meta.decoderConfig.description);
      const data = new Uint8Array(c.byteLength);
      c.copyTo(data);
      chunk({ data, key: true, shift: 0 });
    } });
    encoder.configure(config);
    const run = async (stopped) => {
      for (let at = 0; at < length && !stopped(); at += 4800) {
        const n = Math.min(4800, length - at), data = new Float32Array(n * 2);
        fill(data.subarray(0, n), 0, at);
        fill(data.subarray(n), 1, at);
        const piece = new AudioData({ format: "f32-planar", sampleRate: RATE, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round((at * SECOND) / RATE), data });
        encoder.encode(piece);
        piece.close();
        while (encoder.encodeQueueSize > 40) await breath();
      }
      if (!stopped()) await encoder.flush();
      encoder.close();
      return entry;
    };
    return run;
  }

  /** Encoders start with a little silence of their own, and do not say how much. Send a click through and look. */
  async function delay(config) {
    const mark = 6000, got = [];
    let broken = null;
    const fail = (e) => { broken = e; };
    const entry = await encodeSound(config, 14400, (d, _, at) => { for (let i = 0; i < d.length; i++) if (at + i >= mark && at + i < mark + 240) d[i] = Math.sin((i * Math.PI) / 12) * 0.9; }, (x) => got.push(x), fail)(() => false);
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
    decoder.configure({ codec: config.codec, sampleRate: RATE, numberOfChannels: 2, description: entry });
    got.forEach((x, i) => decoder.decode(new EncodedAudioChunk({ type: "key", timestamp: Math.round((i * 1024 * SECOND) / RATE), data: x.data })));
    await decoder.flush();
    decoder.close();
    if (broken || found === null) return 1024;
    return Math.min(4096, Math.max(0, found - mark - 3)); // the click passes 0.3 at its third sample
  }

  /** `draw(t)` paints the canvas for millisecond t. Returns the finished file, or null when `stopped()` says so. */
  async function make({ buffer, canvas, from, to, draw, progress, stopped }) {
    const config = await choose(canvas.width, canvas.height);
    if (!config) throw new Error("unsupported");
    let broken = null;
    const fail = (e) => { broken = broken || e; }, stop = () => broken || stopped();
    const seconds = (to - from) / 1000, frames = Math.max(1, Math.round(seconds * FPS));
    const skip = await delay(config.audio);

    const sounds = [], first = Math.round((from * RATE) / 1000), count = Math.round(seconds * RATE);
    const channel = (c) => buffer.getChannelData(Math.min(c, buffer.numberOfChannels - 1));
    const songs = [channel(0), channel(1)];
    const soundDone = encodeSound(config.audio, count + skip, (d, c, at) => {
      const left = Math.min(d.length, count - at, songs[c].length - first - at); // after the song's end: silence
      if (left > 0) d.set(songs[c].subarray(first + at, first + at + left));
    }, (x) => sounds.push(x), fail)(stop);

    const pictures = [];
    let shape = null, colour = null;
    const encoder = new VideoEncoder({ error: fail, output: (c, meta) => {
      if (meta && meta.decoderConfig) { shape = view(meta.decoderConfig.description); colour = meta.decoderConfig.colorSpace || colour; }
      const data = new Uint8Array(c.byteLength);
      c.copyTo(data);
      pictures.push({ data, key: c.type === "key", shift: Math.round((c.timestamp * FPS) / SECOND) - pictures.length });
    } });
    encoder.configure(config.video);
    for (let i = 0; i < frames && !stop(); i++) {
      draw(from + Math.floor((i * 1000) / FPS));
      const frame = new VideoFrame(canvas, { timestamp: Math.round((i * SECOND) / FPS), duration: Math.round(SECOND / FPS) });
      encoder.encode(frame, { keyFrame: i % (FPS * 2) === 0 });
      frame.close();
      progress(i / frames);
      do await breath(); while (encoder.encodeQueueSize > 3 && !stop());
    }
    if (!stop()) await encoder.flush().catch(fail);
    if (encoder.state !== "closed") encoder.close();
    const soundShape = await soundDone;
    if (stopped()) return null;
    if (broken) throw broken;
    if (pictures.length !== frames) throw new Error(`${pictures.length} of ${frames} frames`);
    const early = Math.max(0, ...pictures.map((x) => -x.shift)); // only when an encoder sends frames out of order
    pictures.forEach((x) => { x.shift = (x.shift + early) * 1000; });
    return write([
      { kind: "video", scale: FPS * 1000, step: 1000, samples: pictures, skip: early * 1000, width: canvas.width, height: canvas.height, entry: videoEntry(canvas.width, canvas.height, shape, colour) },
      { kind: "audio", scale: RATE, step: config.audio.codec === "opus" ? 960 : 1024, samples: sounds, skip, entry: soundEntry(config.audio.codec, soundShape) },
    ], seconds);
  }

  return { make, choose, FPS };
})();
