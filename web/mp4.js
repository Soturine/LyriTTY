/* Writes an MP4 file from pictures and sound that are already encoded.
   Every half second of finished picture or sound is handed to the browser as a Blob, which it may keep on disk; only
   the lengths stay here. So memory does not grow with the length of the video. */
"use strict";
var Mp4 = (() => {
  const RATE = 48000, SECOND = 1e6;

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

  /** One kind of sample, kept in pieces of half a second. `step` is the length of a sample, `scale` how many units make
      a second. */
  class Track {
    constructor(kind, scale, step) { Object.assign(this, { kind, scale, step, sizes: [], keys: [], times: [], chunks: [], open: [] }); }

    push(chunk) {
      const data = new Uint8Array(chunk.byteLength);
      chunk.copyTo(data);
      this.sizes.push(data.length);
      if (chunk.type === "key") this.keys.push(this.sizes.length);
      this.times.push(chunk.timestamp);
      this.open.push(data);
      if (this.sizes.length >= Math.ceil(((this.chunks.length + 1) * this.scale) / this.step / 2)) this.close();
    }

    close() {
      if (!this.open.length) return;
      this.chunks.push({ n: this.open.length, blob: new Blob(this.open) });
      this.open = [];
    }

    /** When each sample is shown, compared with when it is decoded. Encoders may send pictures out of order, and
        Firefox counts from the second frame instead of the first. */
    order() {
      const at = this.times.map((t) => Math.round((t * this.scale) / this.step / SECOND)), first = at.reduce((a, b) => Math.min(a, b), Infinity);
      const shifts = at.map((x, i) => x - first - i), early = Math.max(0, -shifts.reduce((a, b) => Math.min(a, b), 0));
      if (new Set(at).size !== at.length || shifts.length !== this.sizes.length) throw new Error("two frames at one time");
      this.shifts = shifts.map((x) => (x + early) * this.step);
      this.skip = early * this.step;
    }
  }

  /** tracks: finished Tracks that also have `entry` (what they contain), `skip` and, for pictures, width and height. */
  function write(tracks, seconds) {
    const head = box("ftyp", "isom", u32(0x200), "isomiso2avc1mp41");
    const parts = [];
    let size = 0;
    // half a second of picture, then half a second of sound: players read them side by side
    for (let half = 0; tracks.some((t) => half < t.chunks.length); half++) for (const t of tracks) {
      const c = t.chunks[half];
      if (!c) continue;
      c.start = size;
      size += c.blob.size;
      parts.push(c.blob);
    }
    if (size > 0xf0000000) throw new RangeError("too large");
    const long = Math.round(seconds * 1000);
    const moov = (base) => box("moov",
      full("mvhd", 0, zero(8), u32(1000), u32(long), u32(0x10000), u16(0x100), zero(10), MATRIX, zero(24), u32(tracks.length + 1)),
      ...tracks.map((t, i) => {
        const video = t.kind === "video", length = t.sizes.length * t.step;
        const stsc = [];
        t.chunks.forEach((c, k) => { if (!k || c.n !== t.chunks[k - 1].n) stsc.push(k + 1, c.n, 1); });
        return box("trak",
          full("tkhd", 3, zero(8), u32(i + 1), zero(4), u32(long), zero(8), u16(0), u16(0), u16(video ? 0 : 0x100), u16(0), MATRIX, u32((t.width || 0) * 65536), u32((t.height || 0) * 65536)),
          box("edts", full("elst", 0, u32(1), u32(long), u32(t.skip), u32(0x10000))),
          box("mdia",
            full("mdhd", 0, zero(8), u32(t.scale), u32(length), u16(0x55c4), u16(0)),
            full("hdlr", 0, zero(4), video ? "vide" : "soun", zero(12), video ? "Video" : "Sound", 0),
            box("minf", video ? full("vmhd", 1, zero(8)) : full("smhd", 0, zero(4)),
              box("dinf", full("dref", 0, u32(1), full("url ", 1))),
              box("stbl", full("stsd", 0, u32(1), t.entry),
                table("stts", [t.sizes.length, t.step], 2),
                video && t.shifts.some(Boolean) ? table("ctts", runs(t.shifts), 2) : zero(0),
                video ? table("stss", t.keys) : zero(0),
                table("stsc", stsc, 3),
                full("stsz", 0, u32(0), table("size", t.sizes).subarray(12)),
                table("stco", t.chunks.map((c) => base + c.start))))));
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

  return { Track, write, videoEntry, soundEntry };
})();
