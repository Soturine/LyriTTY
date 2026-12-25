/* What is on screen at a given millisecond. The same rules as src/lyritty/motion/evaluator.py, domain/timeline.py and
   lyrics/*.py; tests/unit/test_web.py runs both and compares the answers. No clock, no page, no drawing in here. */
"use strict";
var Engine = (() => {
  const MAX_TIME = 24 * 3600 * 1000;
  const FINAL_HOLD = 5000;
  const MAX_LINES = 2000;

  // -- letters ------------------------------------------------------------------------------------------------
  const segmenter = typeof Intl !== "undefined" && Intl.Segmenter ? new Intl.Segmenter() : null;
  const known = new Map();
  /** The letters a person sees: an accent or an emoji is never cut in half. */
  function split(text) {
    let out = known.get(text);
    if (!out) {
      out = segmenter ? Array.from(segmenter.segment(text), (s) => s.segment) : Array.from(text);
      if (known.size > 4000) known.clear();
      known.set(text, out);
    }
    return out;
  }
  const count = (text) => split(text).length;

  // -- reading ------------------------------------------------------------------------------------------------
  const MAX_OFFSET = 600000;
  const TIME = "(\\d{1,3}):(\\d{1,2})(?:([.:])(\\d{1,3}))?";
  const LINE_TAG = new RegExp("\\s*\\[" + TIME + "\\]", "y");
  const WORD_TAG = new RegExp("<" + TIME + ">", "g");
  const WORD_LIKE = /<[-+]?\d+:[^<>]{0,16}>/g;
  const META = /^\s*\[([A-Za-z#][A-Za-z0-9_#-]*)\s*:(.*)\]\s*$/;
  const TIME_LIKE = /^\s*\[\s*[-+]?\d[^\]]*\]?/;
  const NEXT_TIME_LIKE = /^\s*\[\s*[-+]?\d[^\]:]*:[^\]]*\]?/; // "[2x] la la" after a time is part of the song
  const ANY_TIME = /^\s*\[\d{1,3}:\d{1,2}/m;
  const CLOCK = /^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})[.,](\d{1,3})$/;
  const ARROW = /^\s*(\S+)\s*-->\s*(\S+)/;
  const lines = (text) => text.split("\n");
  /** Every kind of line end becomes one; other controls and invisible byte order marks go away. */
  const clean = (text) => text.replace(/\r\n|[\r\v\f\x85\u2028\u2029]/g, "\n").replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f\ufeff]/g, "");
  const squeeze = (text) => text.split(/\s+/).filter(Boolean).join(" ");

  function ms(minutes, seconds, fraction) {
    if (+seconds >= 60) return null;
    const value = +minutes * 60000 + +seconds * 1000 + (fraction ? +fraction.padEnd(3, "0") : 0);
    return value <= MAX_TIME ? value : null;
  }

  function cue(text, order, start = null, end = null, words = []) {
    return { id: "c" + String(order + 1).padStart(4, "0"), text, start, end, order, words };
  }

  function readWords(body, problems, number) {
    const marks = [];
    WORD_TAG.lastIndex = 0;
    for (let m; (m = WORD_TAG.exec(body));) marks.push(m);
    if (!marks.length) {
      const plain = body.replace(WORD_LIKE, "");
      if (plain !== body) problems.push(number);
      return [plain.trim(), []];
    }
    const plain = squeeze(body.replace(WORD_LIKE, "")), rest = body.replace(WORD_TAG, "");
    if (rest.replace(WORD_LIKE, "") !== rest) { // good and broken times on one line
      problems.push(number);
      return [plain, []];
    }
    const times = [];
    for (const m of marks) {
      const t = ms(m[1], m[2], m[4]);
      if (t === null || (times.length && t < times[times.length - 1])) {
        problems.push(number);
        return [plain, []];
      }
      times.push(t);
    }
    if (body.slice(0, marks[0].index).trim()) {
      problems.push(number);
      return [plain, []];
    }
    const words = [];
    marks.forEach((m, i) => {
      const chunk = body.slice(m.index + m[0].length, i + 1 < marks.length ? marks[i + 1].index : body.length);
      const last = words[words.length - 1];
      if (!chunk.trim()) {
        if (last && last.end === null) last.end = times[i]; // a bare tag closes the previous word
        return;
      }
      let text = chunk.replace(/\s+/g, " ");
      if (!last) text = text.replace(/^\s+/, "");
      else if (!last.text.endsWith(" ") && /\s/.test(body.charAt(m.index - 1))) last.text += " ";
      if (last && last.text.endsWith(" ")) text = text.replace(/^\s+/, "");
      words.push({ text, start: times[i], end: null });
    });
    if (!words.length) return ["", []];
    words[words.length - 1].text = words[words.length - 1].text.replace(/\s+$/, "");
    return [words.map((w) => w.text).join(""), words];
  }

  function readLrc(text) {
    const cues = [], problems = [], meta = {};
    let offset = 0;
    const add = (body, start, words = []) => cues.push(cue(body, cues.length, start, null, words));
    lines(text).forEach((raw, n) => {
      const number = n + 1;
      if (!raw.trim()) return;
      const times = [];
      let at = 0, bad = false, m;
      for (;;) {
        LINE_TAG.lastIndex = at;
        if (!(m = LINE_TAG.exec(raw))) break;
        const t = ms(m[1], m[2], m[4]);
        if (t === null) { bad = true; problems.push(number); } else times.push(t);
        at = LINE_TAG.lastIndex;
      }
      let rest = raw.slice(at);
      if (at === 0) {
        if ((m = META.exec(raw))) {
          const value = m[2].trim();
          if (m[1].toLowerCase() !== "offset") meta[m[1].toLowerCase()] = value;
          else if (/^[-+]?\d{1,9}$/.test(value) && Math.abs(+value) <= MAX_OFFSET) offset = -value || 0;
          else problems.push(number);
          return;
        }
        if ((m = TIME_LIKE.exec(raw))) { problems.push(number); add(raw.slice(m[0].length).trim(), null); return; }
        add(rest.trim(), null);
        return;
      }
      if ((m = NEXT_TIME_LIKE.exec(rest))) { bad = true; problems.push(number); rest = rest.slice(m[0].length); }
      const [body, words] = readWords(rest, problems, number);
      if (!times.length && bad) add(body, null);
      const last = words.reduce((a, w) => Math.max(a, w.end === null ? w.start : w.end), 0);
      for (const t of times) {
        const by = t - times[0];
        const fits = words.length && last + by <= MAX_TIME && words[0].start + by >= 0;
        add(body, t, !fits ? [] : words.map((w) => (
          { text: w.text, start: w.start + by, end: w.end === null ? null : w.end + by })));
      }
    });
    return { cues, offset, problems, meta };
  }

  function clock(text) {
    const m = CLOCK.exec(text);
    if (!m || +m[2] > 59 || +m[3] > 59) return null;
    const value = (+(m[1] || 0) * 3600 + +m[2] * 60 + +m[3]) * 1000 + +m[4].padEnd(3, "0");
    return value <= MAX_TIME ? value : null;
  }

  function readSubtitles(text) {
    const all = lines(text), cues = [], problems = [];
    const names = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: "\u00a0", lrm: "\u200e", rlm: "\u200f" };
    const entity = (all, name) => {
      if (name[0] !== "#") return names[name];
      const n = /x/i.test(name[1]) ? parseInt(name.slice(2), 16) : +name.slice(1);
      return n >= 32 && n <= 0x10ffff && !(n >= 0x7f && n < 0xa0) && !(n >= 0xd800 && n < 0xe000) ? String.fromCodePoint(n) : all;
    };
    const vtt = all[0].startsWith("WEBVTT");
    for (let i = 0; i < all.length;) {
      const m = ARROW.exec(all[i]);
      if (!m) { i++; continue; }
      const number = i + 1, start = clock(m[1]), end = clock(m[2]), body = [];
      for (i++; i < all.length && all[i].trim(); i++) body.push(all[i].replace(/<[^>]*>/g, "").trim());
      let content = body.filter(Boolean).join(" ");
      if (vtt) content = content.replace(/&(amp|lt|gt|quot|apos|nbsp|lrm|rlm|#\d{1,7}|#[xX][\da-fA-F]{1,6});/g, entity);
      const ok = start !== null && end !== null && end > start;
      if (!ok) problems.push(number);
      cues.push(ok ? cue(content, cues.length, start, end) : cue(content, cues.length));
    }
    return { cues, offset: 0, problems, meta: {} };
  }

  /** Reads LRC (with or without word times), SRT, WebVTT or plain text. */
  function read(text, suffix = "") {
    text = clean(text);
    let out;
    if (suffix === ".srt" || suffix === ".vtt" || (!suffix && /-->/.test(text))) out = readSubtitles(text);
    else if (suffix === ".lrc" || suffix === ".elrc" || ANY_TIME.test(text)) out = readLrc(text);
    else {
      const kept = lines(text).map((x) => x.trim()).filter(Boolean);
      out = { cues: kept.map((x, i) => cue(x, i)), offset: 0, problems: [], meta: {} };
    }
    if (out.cues.length > MAX_LINES) throw new RangeError("too many lines");
    return out;
  }

  // -- writing ------------------------------------------------------------------------------------------------
  function stamp(t, [open, close] = "[]") {
    t = Math.max(0, t);
    const two = (x) => String(x).padStart(2, "0");
    return open + two(Math.floor(t / 60000)) + ":" + two(Math.floor(t / 1000) % 60) + "." +
      String(t % 1000).padStart(3, "0") + close;
  }

  function write(cues, offset = 0) {
    const timed = cues.filter((c) => c.start !== null)
      .map((c) => [c.start + offset, c.order, c]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const starts = new Set(timed.map((x) => x[0]));
    const rows = [], ends = new Set();
    for (const [t, , c] of timed) {
      let body = c.text;
      if (c.words.length) {
        body = c.words.map((w) => stamp(w.start + offset, "<>") + w.text).join("");
        const last = c.words[c.words.length - 1].end;
        if (last !== null) body += stamp(last + offset, "<>");
      }
      rows.push([Math.max(0, t), stamp(t) + body]);
      if (c.end !== null && !starts.has(c.end + offset)) ends.add(c.end + offset);
    }
    // an explicit end is an empty line, which is how LRC players clear the screen
    for (const t of Array.from(ends).sort((a, b) => a - b)) rows.push([Math.max(0, t), stamp(t)]);
    // rows of the same moment keep their order, whatever the browser's sort does with equals
    return rows.map((x, i) => [x[0], i, x[1]]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map((x) => x[2]).join("\n") + "\n";
  }

  // -- timeline -----------------------------------------------------------------------------------------------
  /** How many of the sorted `starts` are at or before t. */
  function upTo(starts, t) {
    let lo = 0, hi = starts.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (starts[mid] <= t) lo = mid + 1; else hi = mid;
    }
    return lo;
  }

  function timeline(cues, duration = null, offset = 0) {
    const sorted = cues.filter((c) => c.start !== null).sort((a, b) => a.start - b.start || a.order - b.order);
    const starts = sorted.map((c) => c.start + offset);
    let high = -Infinity;
    const items = sorted.map((c, i) => {
      const start = starts[i], next = upTo(starts, start);
      const end = c.end !== null ? c.end + offset
        : next < starts.length ? starts[next]
        : duration !== null && duration > start ? duration : start + FINAL_HOLD;
      const words = c.words.map((w, k) => ({
        text: w.text,
        start: w.start + offset,
        end: w.end !== null ? w.end + offset
          : k + 1 < c.words.length ? c.words[k + 1].start + offset : Math.max(end, w.start + offset),
      }));
      high = Math.max(high, end);
      return { cue: c, start, end, words, high };
    });
    return { items, starts, untimed: cues.filter((c) => c.start === null) };
  }

  function activeAt(tl, t) {
    const found = [];
    for (let i = upTo(tl.starts, t) - 1; i >= 0 && tl.items[i].high > t; i--) {
      if (tl.items[i].end > t) found.push(tl.items[i]);
    }
    return found.sort((a, b) => b.start - a.start || a.cue.order - b.cue.order);
  }

  // -- state --------------------------------------------------------------------------------------------------
  const easeOut = (x) => 1 - (1 - Math.min(1, Math.max(0, x))) ** 3;

  function around(tl, index, step, n, skip) {
    const out = [];
    for (let i = index + step; out.length < n && i >= 0 && i < tl.items.length; i += step) {
      const c = tl.items[i].cue;
      if (c.text && !skip.has(c.id)) out.push(c.text);
    }
    return step > 0 ? out : out.reverse();
  }

  function cursorOn(motion, since, typing, calm) {
    if (motion.cursor === "none") return false;
    if (calm || typing || motion.blink_ms <= 0) return true;
    return Math.floor(since / motion.blink_ms) % 2 === 0;
  }

  function revealed(r, motion, t, total, calm) {
    if (calm || (motion.reveal !== "typewriter" && motion.reveal !== "word")) return [total, false];
    if (r.words.length) {
      let shown = 0;
      for (const w of r.words) {
        const n = count(w.text);
        if (t < w.start) break;
        if (motion.reveal === "word") { shown += n; continue; }
        const span = Math.min(n * motion.ms_per_char, Math.max(1, w.end - w.start));
        const typed = Math.min(n, Math.floor(((t - w.start) * n) / Math.max(1, span)) + 1);
        shown += typed;
        if (typed < n) break;
      }
      return [Math.min(shown, total), shown < total];
    }
    if (motion.reveal === "word") return [total, false]; // no word times: show the line rather than invent them
    const span = Math.min(total * motion.ms_per_char, Math.trunc((r.end - r.start) * motion.max_fill));
    if (span <= 0 || t - r.start >= span) return [total, false];
    return [Math.floor(((t - r.start) * total) / span), true];
  }

  function sungAt(r, motion, t, total) {
    if (motion.highlight === "none" || !r.words.length) return total;
    let at = 0;
    for (const w of r.words) {
      const n = count(w.text);
      if (t < w.start) return at;
      if (t < w.end) {
        return motion.highlight === "word" ? at + n
          : at + Math.floor(((t - w.start) * n) / Math.max(1, w.end - w.start));
      }
      at += n;
    }
    return total;
  }

  function evaluate(tl, motion, t, calm = false) {
    const none = { status: "empty", id: null, text: "", visible: 0, total: 0, sung: 0, words: false, opacity: 1,
      slide: 0, pulse: 0, glitch: 0, cursor: false, also: [], before: [], after: [] };
    if (!tl.items.length) {
      if (!tl.untimed.length) return none;
      return Object.assign(none, { status: "unsynced",
        after: tl.untimed.slice(0, motion.lines_after + 1).map((c) => c.text) });
    }
    const active = activeAt(tl, t);
    const last = upTo(tl.starts, t) - 1;
    if (!active.length || !active[0].cue.text) {
      const first = tl.items.findIndex((r) => r.cue.text);
      const more = tl.items.some((r, i) => i > last && r.cue.text);
      const status = !more ? "after" : first > last ? "before" : "gap";
      const since = t - (active.length ? active[0].start : last >= 0 ? tl.items[last].end : 0);
      return Object.assign(none, { status, cursor: status !== "after" && cursorOn(motion, Math.max(0, since), false, calm),
        before: around(tl, last + 1, -1, motion.lines_before, new Set()),
        after: around(tl, last, 1, motion.lines_after, new Set()) });
    }
    const r = active[0], text = r.cue.text, total = count(text);
    const elapsed = t - r.start, length = r.end - r.start;
    const [visible, typing] = revealed(r, motion, t, total, calm);
    let opacity = 1, slide = 0, glitch = 0, pulse = 0;
    if (!calm) {
      const enter = Math.min(motion.enter_ms, Math.floor(length / 2));
      const leave = Math.min(motion.exit_ms, Math.floor(length / 2));
      if ((motion.reveal === "fade" || motion.reveal === "slide") && enter > 0) {
        opacity = easeOut(elapsed / enter);
        if (motion.reveal === "slide") slide = 1 - opacity;
      }
      if (leave > 0 && r.end - t < leave) opacity = Math.min(opacity, (r.end - t) / leave);
      if (motion.glitch > 0 && elapsed < 160) glitch = motion.glitch * (1 - elapsed / 160);
      if (motion.pulse > 0) {
        const origin = r.words.reduce((a, w) => (w.start <= t && (a === null || w.start > a) ? w.start : a), null) ?? r.start;
        pulse = motion.pulse * Math.max(0, 1 - (t - origin) / 260);
      }
    }
    const index = tl.items.indexOf(r), skip = new Set(active.map((a) => a.cue.id));
    return { status: "active", id: r.cue.id, text, visible, total, sung: sungAt(r, motion, t, total),
      words: r.words.length > 0, opacity, slide, pulse, glitch, cursor: cursorOn(motion, elapsed, typing, calm),
      also: active.slice(1).filter((a) => a.cue.text).map((a) => a.cue.text),
      before: around(tl, index, -1, motion.lines_before, skip),
      after: around(tl, index, 1, motion.lines_after, skip) };
  }

  return { split, count, read, write, stamp, timeline, evaluate, MAX_TIME, MAX_LINES };
})();
