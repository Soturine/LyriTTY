/* The page: one player shown wide on the site and full screen in the editor. Songs and lyrics never leave it. */
"use strict";
(() => {
  const $ = (q, at = document) => at.querySelector(q);
  const $$ = (q, at = document) => Array.from(at.querySelectorAll(q));
  const root = document.documentElement, body = document.body, tool = $("#tool");
  const said = JSON.parse($("#said").textContent);
  const say = (key, values = {}) => said[key].replace(/\{(\w+)\}/g, (_, k) => values[k]);
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const put = (node, text) => { if (node.textContent !== text) node.textContent = text; };
  const make = (tag, props = {}, ...inside) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...inside);
    return node;
  };
  const time = (t) => `${Math.floor(t / 60000)}:${String(Math.floor(t / 1000) % 60).padStart(2, "0")}.${String(Math.floor(t) % 1000).padStart(3, "0")}`;
  const readTime = (s) => {
    const m = /^\s*(?:(\d{1,2}):)?(\d{1,3})(?:[.,](\d{1,3}))?\s*$/.exec(s);
    if (!m || (m[1] && +m[2] > 59)) return null;
    return (+(m[1] || 0) * 60 + +m[2]) * 1000 + +(m[3] || "0").padEnd(3, "0");
  };

  // -- the two pieces: the example, and the visitor's own --------------------------------------------------------
  const STORE = "lyritty.piece";
  const SHAPES = { "9:16": [1080, 1920], "1:1": [1080, 1080], "16:9": [1920, 1080] };
  const example = { cues: Engine.read(Data.example, ".elrc").cues, offset: 0, name: "LyriTTY", buffer: null, sound: null };
  const mine = { cues: [], offset: 0, name: "", buffer: null, sound: null, shape: "9:16", range: [0, 0] };
  const player = new Sound.Player();
  const looks = new Map(Data.looks.map((x) => [x.id, x]));
  let look = looks.get(Data.first), making = false, step = "song", next = 0, chosen = null, born = null, marked = null;
  let timeline = Engine.timeline([]), painter = null, dirty = true, visible = true, film = null, answerAt = 0;
  const piece = () => (making ? mine : example);
  const length = () => player.duration || 20000;

  function rebuild() {
    const p = piece();
    timeline = Engine.timeline(p.cues, p.sound ? p.sound.duration : null, p.offset);
    dirty = true;
  }

  // -- keeping: lyrics stay in this browser, the song does not ----------------------------------------------------
  function keep() {
    try {
      const { cues, offset, shape } = mine;
      if (cues.length) localStorage.setItem(STORE, JSON.stringify({ v: 1, cues, offset, shape, look: look.id }));
      else localStorage.removeItem(STORE);
    } catch { /* storage may be off or full: the page still works */ }
  }

  function recall() {
    try {
      const kept = JSON.parse(localStorage.getItem(STORE));
      if (!kept || kept.v !== 1 || !Array.isArray(kept.cues) || kept.cues.length > Engine.MAX_LINES) return false;
      const ms = (x) => x === null || (Number.isInteger(x) && x >= 0 && x <= Engine.MAX_TIME);
      const good = (w) => typeof w.text === "string" && w.start !== null && ms(w.start) && ms(w.end);
      if (!kept.cues.every((c) => typeof c.text === "string" && ms(c.start) && ms(c.end) && Array.isArray(c.words) && c.words.every(good))) return false;
      mine.cues = kept.cues.map((c, i) => ({ ...c, id: "c" + String(i + 1).padStart(4, "0"), order: i }));
      mine.offset = Number.isInteger(kept.offset) ? clamp(kept.offset, -600000, 600000) : 0;
      if (SHAPES[kept.shape]) mine.shape = kept.shape;
      if (looks.has(kept.look)) wear(looks.get(kept.look));
      return mine.cues.length > 0;
    } catch { return false; }
  }

  // -- undo -------------------------------------------------------------------------------------------------------
  const past = [], future = [];
  const snapshot = () => JSON.stringify([mine.cues, mine.offset, next]);
  function commit(change, join = "") {
    const before = snapshot();
    change();
    if (before === snapshot()) return;
    if (!join || past.join !== join) past.push(before);
    past.join = join;
    if (past.length > 200) past.shift();
    future.length = 0;
    changed();
  }
  function travel(from, to) {
    if (!from.length) return;
    to.push(snapshot());
    [mine.cues, mine.offset, next] = JSON.parse(from.pop());
    past.join = "";
    changed();
    words.value = plainWords();
  }
  function changed() {
    mine.cues.forEach((c, i) => { c.order = i; });
    rebuild();
    drawLines();
    drawBlocks();
    keep();
  }

  // -- messages ---------------------------------------------------------------------------------------------------
  let toastTimer = 0;
  function toast(text, undo = false) {
    put($("#toast span"), text);
    $("#toast button").hidden = !undo;
    $("#toast").classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => $("#toast").classList.remove("show"), undo ? 7000 : 5000);
  }
  $("#toast button").onclick = () => { travel(past, future); $("#toast").classList.remove("show"); };

  // -- the look: the whole page wears it --------------------------------------------------------------------------
  function turn(kind, update, x = innerWidth / 2, y = innerHeight / 2) {
    if (!document.startViewTransition || still.matches || document.hidden) { update(); return Promise.resolve(); }
    root.style.setProperty("--x", `${x}px`);
    root.style.setProperty("--y", `${y}px`);
    root.style.setProperty("--far", `${Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))}px`);
    root.dataset.turn = kind;
    const t = document.startViewTransition(update);
    t.ready.catch(() => {});
    t.finished.finally(() => { delete root.dataset.turn; });
    return t.updateCallbackDone;
  }

  function wear(chosenLook) {
    look = chosenLook;
    for (const [k, v] of Object.entries(look.dress)) root.style.setProperty(`--${k}`, v);
    const radio = $(`#looks [value="${look.id}"]`);
    if (radio) radio.checked = true;
    painter = null;
    dirty = true;
  }

  for (const x of Data.looks) {
    const input = make("input", { type: "radio", name: "look", value: x.id, checked: x === look });
    const card = make("label", { className: "look" }, input,
      make("span", { ariaHidden: "true" }, make("em", {}, x.type.uppercase ? "FOLLOW" : "Follow")), make("small", {}, x.name));
    for (const [k, v] of [["bg", x.dress.bg], ["end", x.dress["bg-end"]], ["text", x.motion.highlight === "none" ? x.dress.text : x.dress.accent],
      ["cursor", x.motion.cursor === "none" ? "transparent" : x.dress.cursor], ["face", x.css]]) card.style.setProperty(`--c-${k}`, v);
    input.onchange = () => {
      const r = card.getBoundingClientRect();
      turn("look", () => { wear(x); if (making) keep(); }, r.x + r.width / 2, r.y + 32);
    };
    $("#looks").append(card);
  }

  // -- drawing ----------------------------------------------------------------------------------------------------
  const canvas = $("#stage"), wave = $("#wave"), tape = $("#tape"), head = $("#head"), clock = $("#clock");
  const view = { from: 0, span: 20000 };

  function fit(node) {
    const r = node.getBoundingClientRect(), ratio = Math.min(2, devicePixelRatio || 1);
    const w = Math.round(node.clientWidth * ratio), h = Math.round(node.clientHeight * ratio);
    if (w && h && (node.width !== w || node.height !== h)) { node.width = w; node.height = h; return true; }
    return r.width === 0;
  }

  /** The look on screen. For somebody who asked for less motion, without the parts that never stand still. */
  const worn = () => (still.matches ? { ...look, visualizer: { ...look.visualizer, kind: "none" }, effects: { ...look.effects, scanlines: 0 } } : look);

  /** On the site the page itself is the frame: no margin or border of its own, and the largest letters that fit. */
  function wide(w, h) {
    const size = Math.max(Math.min(w / 18.6, h / 3.6), w / 11 < 60 * (w / canvas.clientWidth) ? w / 9.5 : 0);
    const base = worn(), bare = { ...base, layout: { ...base.layout, margin: 0, chrome: "none" }, effects: { ...base.effects, vignette: 0 } };
    return new Painter.FramePainter(bare, w, h, { unit: size / look.type.size, clear: true });
  }

  function drawStage(t) {
    if (fit(canvas) || !painter) {
      const { width: w, height: h } = canvas;
      if (!w || !h) return;
      painter = making ? new Painter.FramePainter(worn(), w, h, { title: mine.name }) : wide(w, h);
    }
    const p = canvas.getContext("2d");
    if (film) { p.drawImage(film, 0, 0, canvas.width, canvas.height); return; }
    let state = Engine.evaluate(timeline, look.motion, t, still.matches);
    if (making && !timeline.items.length) { // nothing to show in time yet: say what comes next, in the look itself
      const text = hint(), n = Engine.count(text);
      state = { ...state, status: "active", text, visible: n, total: n, sung: n, after: [], cursor: look.motion.cursor !== "none" };
    }
    const sound = piece().sound;
    painter.paint(p, state, sound ? sound.at(t) : new Uint8Array(Sound.BANDS));
    if (!making) answer(t, state);
  }

  function answer(t, s) {
    if (performance.now() - answerAt < 90) return;
    answerAt = performance.now();
    const rows = [["status", s.status], ["line", s.text ? JSON.stringify(s.text) : "none"], ["visible", `${s.visible} / ${s.total}`],
      ["sung", s.words ? `${s.sung} / ${s.total}` : "none"], ["cursor", String(s.cursor)], ["before", String(s.before.length)], ["after", String(s.after.length)]];
    const node = $("#answer");
    node.replaceChildren("evaluate(timeline, motion, ", make("b", {}, String(t)), ")\n\n",
      ...rows.flatMap(([k, v]) => [k.padEnd(10), make("b", {}, v), "\n"]));
  }

  const toX = (t) => ((t - view.from) / view.span) * tape.clientWidth;
  const toTime = (x) => view.from + (x / Math.max(1, tape.clientWidth)) * view.span;

  let grown = 1, growing = 0;
  function drawWave(t) {
    fit(wave);
    const p = wave.getContext("2d"), { width: w, height: h } = wave, sound = piece().sound;
    p.clearRect(0, 0, w, h);
    if (!sound || !w) return;
    const ratio = w / tape.clientWidth, floor = 40 * ratio, room = h - floor, mid = room / 2 + 2 * ratio;
    const slot = 3 * ratio, columns = Math.ceil(w / slot), cut = step === "video" && making;
    const colour = (name) => look.dress[name];
    if (growing) { grown = Math.min(1, (performance.now() - growing) / 800); if (grown === 1) growing = 0; dirty = true; }
    for (let i = 0; i < columns; i++) {
      const a = view.from + (i / columns) * view.span, b = view.from + ((i + 1) / columns) * view.span;
      let high = 0;
      for (let k = Math.max(0, Math.floor(a / 10)); k < Math.min(sound.peaks.length, Math.max(Math.floor(a / 10) + 1, b / 10)); k++) high = Math.max(high, sound.peaks[k]);
      const near = clamp(grown * 1.6 - (i / columns) * 0.6, 0, 1), size = Math.max(ratio, (high / sound.top) * room * 0.94 * (1 - (1 - near) ** 3));
      p.fillStyle = a <= t ? colour("accent") : colour("muted");
      p.globalAlpha = cut && (a < mine.range[0] || a > mine.range[1]) ? 0.25 : a <= t ? 1 : 0.6;
      p.fillRect(i * slot, mid - size / 2, 2 * ratio, size);
    }
    p.globalAlpha = 1;
    p.fillStyle = colour("cursor");
    p.fillRect(Math.round(toX(t) * ratio) - ratio, 0, 2 * ratio, h);
  }

  function placeBlocks() {
    for (const node of $("#blocks").children) {
      const r = node.item, x = toX(r.start), w = Math.max(4, toX(r.end) - x - 2);
      const off = x > tape.clientWidth || x + w < 0;
      node.style.visibility = off ? "hidden" : "";
      if (off) continue;
      node.style.setProperty("--at", `${x}px`);
      node.style.transform = `translateX(${x}px)`;
      node.style.width = `${w}px`;
      node.style.paddingLeft = `${clamp(-x, 0, w) + 6}px`; // the words stay readable when the start is out of view
    }
    if (making) $$(".edge").forEach((n) => { n.style.transform = `translateX(${toX(mine.range[+n.dataset.edge])}px)`; });
  }

  function drawBlocks() {
    $("#blocks").replaceChildren(...timeline.items.map((item) => {
      const c = item.cue;
      const node = make("button", { type: "button", tabIndex: -1, className: c.text ? "" : "blank", textContent: c.text, ariaHidden: "true" });
      node.item = item;
      if (c.id === chosen && making) node.classList.add("chosen");
      if (c.id === born) node.classList.add("born");
      if (making) node.addEventListener("pointerdown", (e) => dragBlock(e, node));
      else node.onclick = () => seek(item.start);
      return node;
    }));
    born = null;
    placeBlocks();
  }

  function show(span, from) {
    view.span = clamp(span, 3000, Math.max(3000, length()));
    view.from = clamp(from, 0, Math.max(0, length() - view.span));
    placeBlocks();
    dirty = true;
  }

  let nowShown;
  function mark(t) {
    const state = timeline.items.length ? Engine.evaluate(timeline, look.motion, t, true) : null, id = state ? state.id : null;
    if (id === nowShown) return;
    nowShown = id;
    for (const node of $("#blocks").children) node.classList.toggle("now", node.item.cue.id === id);
    for (const li of $("#lines").children) {
      const on = li.dataset.id === id;
      li.classList.toggle("now", on);
      if (on && player.playing && step === "timing") keepInView(li);
    }
  }
  function keepInView(li) {
    const list = $("#lines"), top = li.offsetTop - list.clientHeight / 2 + li.offsetHeight / 2;
    list.scrollTo({ top, behavior: still.matches ? "auto" : "smooth" });
  }

  let shownAt = -1;
  function frame() {
    requestAnimationFrame(frame);
    if (document.hidden) return;
    let t = player.now();
    if (player.playing) {
      const [a, b] = making && step === "video" && !film ? mine.range : [0, player.duration];
      if (t >= b || t >= player.duration) {
        if (!making || step === "video") seek(a);
        else { player.pause(); shownPlaying(); }
        t = player.now();
      }
      const x = toX(t);
      if (view.span < length() && (x > tape.clientWidth * 0.75 || x < 0)) show(view.span, t - view.span * (x < 0 ? 0.1 : 0.72));
    }
    if (t === shownAt && !dirty && !film) return;
    dirty = false;
    shownAt = t;
    if (visible) drawStage(t);
    drawWave(t);
    mark(t);
    put(clock, time(t));
    if (document.activeElement !== head || player.playing) { head.max = length(); head.value = t; }
    head.setAttribute("aria-valuetext", time(t));
  }

  // -- playing ----------------------------------------------------------------------------------------------------
  function shownPlaying() {
    body.classList.toggle("playing", player.playing);
    $(".play").setAttribute("aria-label", say(player.playing ? "pause" : "play"));
    tapText();
    dirty = true;
  }
  async function play(on = !player.playing) {
    if (!player.buffer || film) return;
    if (on) {
      if (making && step === "video" && (player.at < mine.range[0] || player.at >= mine.range[1])) player.at = mine.range[0];
      const loud = !player.muted;
      await player.play();
      if (loud && player.muted) { showSound(); toast(say("no_sound")); } // no device, or the browser will not open it
    } else player.pause();
    shownPlaying();
  }
  player.interrupted = shownPlaying; // a call, or a headset pulled out
  async function seek(t) {
    await player.seek(t);
    dirty = true;
    if (view.span < length() && (toX(player.at) < 0 || toX(player.at) > tape.clientWidth)) show(view.span, player.at - view.span / 3);
  }
  async function sound(on) {
    await player.mute(!on);
    showSound();
  }
  function showSound() {
    $(".sound").setAttribute("aria-pressed", String(!player.muted));
    put($("#sound-text"), say(player.muted ? "sound_on" : "sound_off"));
  }

  // -- 1. the song ------------------------------------------------------------------------------------------------
  let reading = 0;
  async function takeSong(file) {
    const ticket = ++reading, name = file.name.replace(/\.[^.]+$/, "");
    player.pause();
    shownPlaying();
    body.classList.add("busy");
    put($("#song-name"), file.name);
    put($("#song-note"), say("reading"));
    try {
      const buffer = await Sound.decode(file);
      const heard = await Sound.analyse(buffer, (x) => ticket === reading && put($("#song-note"), say("drawing", { n: Math.round(x * 100) })));
      if (ticket === reading) await useSong(name, buffer, heard);
    } catch (e) {
      if (ticket !== reading) return;
      put($("#song-name"), mine.name || $("#song-name").dataset.empty);
      put($("#song-note"), say(e instanceof Sound.Refused ? e.message : "unreadable"));
      toast(say(e instanceof Sound.Refused ? e.message : "unreadable"));
      if (!(e instanceof Sound.Refused)) console.error(e);
    } finally { if (ticket === reading) body.classList.remove("busy"); }
  }

  async function useSong(name, buffer, heard) {
    Object.assign(mine, { name, buffer, sound: heard, range: [0, Math.min(heard.duration, heard.duration <= 60000 ? heard.duration : 30000)] });
    put($("#song-name"), name);
    put($("#song-note"), say("song_ready", { t: time(heard.duration).split(".")[0] }));
    if (making) onStage(mine);
    growing = still.matches ? 0 : performance.now();
    await sound(true);
    showRange();
    steps();
  }

  function onStage(p) {
    body.classList.toggle("no-song", !p.buffer);
    if (p.buffer) player.load(p.buffer); else { player.pause(); player.buffer = null; player.duration = 0; player.at = 0; }
    painter = null;
    nowShown = undefined;
    rebuild();
    drawBlocks();
    show(making ? Math.min(length(), 30000) : length(), 0);
    shownPlaying();
  }

  const hint = () => {
    const first = mine.cues.find((c) => c.text);
    return first ? first.text : say(mine.buffer ? "stage_words" : "stage_song");
  };

  // -- 2. the lyrics ----------------------------------------------------------------------------------------------
  const words = $("#words");
  const plainWords = () => mine.cues.filter((c) => c.text).map((c) => c.text).join("\n");
  function countWords() {
    const n = mine.cues.filter((c) => c.text).length, t = mine.cues.filter((c) => c.text && c.start !== null).length;
    put($("#words-count"), n === 0 ? say("count_none") : say(n === 1 ? "count_one" : "count", { n, t }));
  }

  function takeWords(text, suffix = "") {
    let read;
    try { read = Engine.read(text, suffix); } catch { toast(say("lyrics_long")); return false; }
    const timed = read.cues.some((c) => c.start !== null);
    commit(() => {
      if (timed || suffix) { mine.cues = read.cues; mine.offset = read.offset; }
      else mine.cues = sameTimes(read.cues.map((c) => c.text));
      next = Math.max(0, mine.cues.findIndex((c) => c.text && c.start === null));
      if (!mine.cues.some((c) => c.text && c.start === null)) next = mine.cues.length;
    }, suffix || timed ? "" : "typing");
    if (timed) {
      words.value = plainWords();
      toast(read.problems.length ? say("times_partly", { n: read.problems.length }) : say("times_read"));
    }
    return true;
  }

  /** The new text with the times of the lines it still has. A changed line between two known ones keeps its place's time. */
  function sameTimes(texts) {
    const old = mine.cues.filter((c) => c.text), out = texts.map((text) => ({ id: "", text, start: null, end: null, order: 0, words: [] }));
    const take = (i, c) => {
      const same = c.text === texts[i];
      out[i] = { ...c, text: texts[i], words: same ? c.words : [] };
    };
    let a = 0, z = 0;
    while (a < old.length && a < texts.length && old[a].text === texts[a]) { take(a, old[a]); a++; }
    while (z < old.length - a && z < texts.length - a && old[old.length - 1 - z].text === texts[texts.length - 1 - z]) { take(texts.length - 1 - z, old[old.length - 1 - z]); z++; }
    if (old.length === texts.length) for (let i = a; i < texts.length - z; i++) take(i, old[i]);
    else for (let i = a, k = a; i < texts.length - z; i++) {
      const j = old.findIndex((c, n) => n >= k && n < old.length - z && c.text === texts[i]);
      if (j >= 0) { take(i, old[j]); k = j + 1; }
    }
    const used = new Set(out.map((c) => c.id));
    let n = Math.max(0, ...mine.cues.map((c) => +c.id.slice(1)));
    for (const c of out) if (!c.id) c.id = "c" + String(++n).padStart(4, "0");
    if (texts.length) for (const c of mine.cues) if (!c.text && c.start !== null && !used.has(c.id)) out.push(c); // places where the screen clears
    return out;
  }

  words.addEventListener("input", () => { takeWords(words.value); });
  async function takeLyrics(file) {
    const suffix = (/\.[^.]+$/.exec(file.name) || [""])[0].toLowerCase();
    if (file.size > 4 * 1024 * 1024 || /^\.(ass|ssa)$/.test(suffix)) return toast(say("lyrics_bad"));
    const bytes = new Uint8Array(await file.arrayBuffer());
    const utf16 = bytes[0] === 0xff && bytes[1] === 0xfe ? "utf-16le" : bytes[0] === 0xfe && bytes[1] === 0xff ? "utf-16be" : null;
    let text;
    try { text = new TextDecoder(utf16 || "utf-8", { fatal: true }).decode(bytes); } catch { text = new TextDecoder("windows-1252").decode(bytes); }
    let found;
    try { found = Engine.read(text, suffix).cues.some((c) => c.text); } catch { return toast(say("lyrics_long")); }
    if (text.includes("\0") || !found) return toast(say("lyrics_bad"));
    if (takeWords(text, suffix)) words.value = plainWords();
  }

  // -- 3. the timing ----------------------------------------------------------------------------------------------
  const nextLine = () => {
    let i = next;
    while (i < mine.cues.length && !mine.cues[i].text) i++;
    return i;
  };
  function tapText() {
    if (!making) return;
    const c = mine.cues[nextLine()], any = mine.cues.some((x) => x.text);
    put($("#tap-do"), !mine.buffer ? say("tap_song") : !any ? say("tap_none") : !c ? say("tap_done") : player.playing ? say("tap_mark") : say("tap_play"));
    put($("#tap-line"), !mine.buffer || !any ? "" : c ? c.text : player.playing ? "" : say("tap_listen"));
    $(".tap").disabled = !mine.buffer || !any;
  }

  function hit() {
    const b = $(".tap");
    b.classList.remove("hit");
    void b.offsetWidth; // starts the animation again
    b.classList.add("hit");
  }

  async function tap() {
    if (!mine.buffer || !mine.cues.some((c) => c.text)) return;
    const i = nextLine();
    if (!player.playing) { if (i >= mine.cues.length) await seek(0); await play(true); return; }
    if (i >= mine.cues.length) return;
    const t = Math.max(0, player.now() - mine.offset), id = mine.cues[i].id;
    commit(() => {
      Object.assign(mine.cues[i], { start: t, end: null, words: [] });
      next = i + 1;
      born = marked = id;
    });
    hit();
  }

  async function back() {
    let i = next - 1;
    while (i >= 0 && !(mine.cues[i].text && mine.cues[i].start !== null)) i--;
    if (i < 0) return;
    const t = mine.cues[i].start + mine.offset;
    commit(() => { Object.assign(mine.cues[i], { start: null, end: null, words: [] }); next = i; });
    await seek(t - 2500);
  }

  function blank() {
    if (!mine.buffer) return;
    const t = Math.max(0, player.now() - mine.offset);
    commit(() => {
      const n = Math.max(0, ...mine.cues.map((c) => +c.id.slice(1))) + 1, id = "c" + String(n).padStart(4, "0");
      mine.cues.splice(clamp(next, 0, mine.cues.length), 0, { id, text: "", start: t, end: null, order: 0, words: [] });
      next++;
      born = marked = id;
    });
  }

  function shift(by) {
    commit(() => { mine.offset = clamp(mine.offset + by, -600000, 600000); }, "shift");
    put($("#shift"), `${mine.offset > 0 ? "+" : ""}${mine.offset} ms`);
  }

  function setStart(id, t, join = "") {
    commit(() => {
      const c = mine.cues.find((x) => x.id === id);
      const start = Math.round(clamp(t - mine.offset, 0, Math.min(Engine.MAX_TIME, length()))), by = start - (c.start ?? start);
      c.words = c.words.map((w) => ({ ...w, start: Math.max(0, w.start + by), end: w.end === null ? null : Math.max(0, w.end + by) }));
      if (c.end !== null) c.end = Math.max(start + 1, c.end + by);
      c.start = start;
    }, join);
  }

  function choose(id, focus = false) {
    chosen = chosen === id && !focus ? null : id;
    drawLines();
    for (const node of $("#blocks").children) node.classList.toggle("chosen", node.item.cue.id === chosen);
  }

  function drawLines() {
    const list = $("#lines"), top = list.scrollTop;
    list.replaceChildren(...mine.cues.map((c) => {
      const at = c.start === null ? say("no_time") : time(c.start + mine.offset);
      const button = make("button", { type: "button" }, make("time", {}, at), make("span", {}, c.text || say("blank_line")));
      button.onclick = () => { choose(c.id); if (c.start !== null && player.buffer) seek(c.start + mine.offset); };
      const li = make("li", {}, button);
      li.dataset.id = c.id;
      if (c.id === marked) li.classList.add("marked");
      if (c.id === chosen) {
        li.classList.add("chosen");
        const field = make("input", { value: c.start === null ? "" : at, ariaLabel: at });
        field.onchange = () => { const t = readTime(field.value); if (t === null) toast(say("bad_time")); else setStart(c.id, t); };
        const act = (text, label, run) => Object.assign(make("button", { type: "button", textContent: text, ariaLabel: label, title: label }), { onclick: run });
        li.append(make("div", { className: "tools" }, field,
          act("−", say("sooner"), () => c.start !== null && setStart(c.id, c.start + mine.offset - 50, "nudge" + c.id)),
          act("+", say("later"), () => c.start !== null && setStart(c.id, c.start + mine.offset + 50, "nudge" + c.id)),
          act(say("now"), say("set_now"), () => player.buffer && setStart(c.id, player.now())),
          act(say("remove"), say("remove"), () => { commit(() => { const i = mine.cues.findIndex((x) => x.id === c.id); mine.cues.splice(i, 1); if (i < next) next--; }); words.value = plainWords(); toast(say("line_removed"), true); })));
      }
      return li;
    }));
    list.scrollTop = top;
    nowShown = undefined;
    if (marked) { const li = $(".marked", list); if (li) keepInView(li); marked = null; }
    put($("#shift"), `${mine.offset > 0 ? "+" : ""}${mine.offset} ms`);
    $("[data-do=undo]").disabled = !past.length;
    $("[data-do=redo]").disabled = !future.length;
    countWords();
    tapText();
    steps();
  }

  // -- the tape ---------------------------------------------------------------------------------------------------
  function drag(e, move, end = () => {}) {
    const target = e.currentTarget, first = e.clientX;
    let moved = false;
    e.preventDefault();
    target.setPointerCapture(e.pointerId);
    target.onpointermove = (m) => { if (moved || Math.abs(m.clientX - first) > 3) { moved = true; move(m.clientX - first, m); } };
    target.onpointerup = target.onpointercancel = () => { target.onpointermove = target.onpointerup = target.onpointercancel = null; end(moved); };
  }

  function dragBlock(e, node) {
    const { start, cue } = node.item;
    let to = start;
    drag(e, (dx) => {
      to = clamp(start + (dx / tape.clientWidth) * view.span, 0, length());
      node.style.transform = `translateX(${toX(to)}px)`;
    }, (moved) => {
      if (moved) setStart(cue.id, to); else seek(start);
      choose(cue.id, true);
      const li = $(`#lines [data-id="${cue.id}"]`);
      if (li) keepInView(li);
    });
  }

  head.addEventListener("pointerdown", (e) => {
    if (film) return;
    const x = (at) => toTime(at - tape.getBoundingClientRect().left);
    head.focus({ focusVisible: false });
    seek(x(e.clientX));
    drag(e, (_, m) => seek(x(m.clientX)));
  });
  head.addEventListener("input", () => seek(+head.value));
  head.addEventListener("keydown", (e) => {
    const by = { ArrowLeft: -1000, ArrowRight: 1000, ArrowDown: -1000, ArrowUp: 1000, PageDown: -10000, PageUp: 10000 }[e.key];
    if (by) { e.preventDefault(); seek(player.now() + by).then(() => { head.value = player.at; }); }
  });
  tape.addEventListener("wheel", (e) => {
    if (!making || !player.buffer) return;
    e.preventDefault();
    if (e.ctrlKey) {
      const x = (e.clientX - tape.getBoundingClientRect().left) / tape.clientWidth, t = view.from + x * view.span, span = clamp(view.span * 1.0025 ** e.deltaY, 3000, length());
      show(span, t - x * span);
    } else show(view.span, view.from + ((e.deltaY + e.deltaX) / tape.clientWidth) * view.span);
  }, { passive: false });
  const zoom = (by) => { const t = player.now(), share = clamp((t - view.from) / view.span, 0, 1); const span = clamp(view.span * by, 3000, length()); show(span, t - share * span); };

  // -- 5. the video -----------------------------------------------------------------------------------------------
  function showRange() {
    $("#from").value = time(mine.range[0]);
    $("#to").value = time(mine.range[1]);
    placeBlocks();
    dirty = true;
  }
  function setRange(which, t) {
    const r = mine.range.slice();
    r[which] = Math.round(which ? clamp(t, r[0] + 1000, player.duration) : clamp(t, 0, r[1] - 1000));
    mine.range = r;
    showRange();
  }
  $$(".edge").forEach((node) => {
    const which = +node.dataset.edge;
    node.addEventListener("pointerdown", (e) => { const from = mine.range[which]; drag(e, (dx) => setRange(which, from + (dx / tape.clientWidth) * view.span)); });
    node.addEventListener("keydown", (e) => { const by = { ArrowLeft: -100, ArrowRight: 100 }[e.key]; if (by) { e.preventDefault(); setRange(which, mine.range[which] + by); } });
  });
  ["from", "to"].forEach((id, which) => {
    $(`#${id}`).onchange = (e) => {
      const t = readTime(e.target.value);
      if (t === null) toast(say("bad_time")); else setRange(which, t);
      showRange();
    };
  });
  $$("[name=shape]").forEach((x) => { x.onchange = () => { mine.shape = x.value; shape(); keep(); }; });
  function shape() {
    const [w, h] = SHAPES[mine.shape];
    tool.style.setProperty("--shape", w / h);
    $(`[name=shape][value="${mine.shape}"]`).checked = true;
    painter = null;
    dirty = true;
  }

  let link = null, stopped = false;
  async function record() {
    if (film) { stopped = true; return; }
    if (!mine.buffer) return toast(say("no_song"));
    if (!timeline.items.length) return toast(say("no_timed"));
    player.pause();
    stopped = false;
    const [from, to] = mine.range, chosenLook = look, tl = timeline, heard = mine.sound;
    let [w, h] = SHAPES[mine.shape], awake = null;
    film = make("canvas", { width: w, height: h }); // from here on the page knows that a video is being made
    $("#result").hidden = true;
    body.classList.add("recording");
    tool.querySelectorAll(".steps button, .bar .quiet, .shapes input, .excerpt input, .excerpt button, .transport button, .looks input").forEach((x) => { x.inert = true; });
    shownPlaying();
    put($("#record-text"), say("recording", { n: 0 })); // at once: a browser may take a second to get its encoder ready
    $(".record").style.setProperty("--done", "0%");
    try {
      const fits = await Film.fit(w, h);
      if (!fits) throw new Error("unsupported");
      const smaller = fits[0] !== w;
      [w, h] = fits;
      Object.assign(film, { width: w, height: h });
      const p = film.getContext("2d", { alpha: false }), hand = new Painter.FramePainter(chosenLook, w, h, { title: mine.name });
      const draw = (t) => hand.paint(p, Engine.evaluate(tl, chosenLook.motion, t), heard.at(t));
      draw(from);
      if (navigator.wakeLock) awake = await navigator.wakeLock.request("screen").catch(() => null); // a phone would stop halfway
      const made = await Film.make({
        buffer: mine.buffer, canvas: film, from, to, stopped: () => stopped,
        draw: (t) => { draw(t); player.at = t; },
        progress: (x) => { const n = Math.floor(x * 100); put($("#record-text"), say("recording", { n })); $(".record").style.setProperty("--done", `${x * 100}%`); },
      });
      if (!made) { toast(say("stopped")); return; }
      if (link) URL.revokeObjectURL(link);
      link = URL.createObjectURL(made.blob);
      put($("#film-note"), [made.sound === "opus" && say("opus"), smaller && say("smaller")].filter(Boolean).join(" "));
      $("#film").src = link;
      Object.assign($("#film-link"), { href: link, download: `${fileName()}.mp4` });
      $("#result").hidden = false;
      $("#film-link").focus();
      $("#film-link").scrollIntoView({ block: "center", behavior: still.matches ? "auto" : "smooth" });
      toast(say("recorded"));
    } catch (e) {
      toast(say(e.message === "unsupported" ? "no_record" : "failed"));
      if (e.message !== "unsupported") console.error(e);
    } finally {
      if (awake) awake.release().catch(() => {});
      film = null;
      player.at = from;
      body.classList.remove("recording");
      $$("[inert]", tool).forEach((x) => { x.inert = false; });
      put($("#record-text"), say("record"));
      shownPlaying();
    }
  }
  addEventListener("beforeunload", (e) => { if (film) e.preventDefault(); });
  const fileName = () => (mine.name || "lyritty").replace(/[<>:"/\\|?*\x00-\x1f]+/g, " ").trim().slice(0, 80) || "lyritty";
  function saveLyrics() {
    if (!mine.cues.some((c) => c.start !== null)) return toast(say("no_timed"));
    const url = URL.createObjectURL(new Blob([Engine.write(mine.cues, mine.offset)], { type: "text/plain" }));
    make("a", { href: url, download: `${fileName()}.lrc` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }

  // -- moving around ----------------------------------------------------------------------------------------------
  const ORDER = ["song", "lyrics", "timing", "look", "video"];
  function steps() {
    const has = mine.cues.some((c) => c.text);
    const done = { song: !!mine.buffer, lyrics: has, timing: has && mine.cues.every((c) => !c.text || c.start !== null) };
    $$(".steps button").forEach((b) => {
      if (b.dataset.step === step) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
      b.classList.toggle("done", !!done[b.dataset.step]);
    });
  }
  function go(to) {
    const back = ORDER.indexOf(to) < ORDER.indexOf(step);
    step = to;
    body.classList.toggle("at-video", to === "video");
    body.dataset.at = to;
    $$("[data-panel]").forEach((x) => { x.classList.toggle("open", x.dataset.panel === to); x.classList.toggle("back", back); });
    $(".panel").scrollTop = 0;
    scrollTo(0, 0);
    if (to === "lyrics") words.value = plainWords();
    if (to === "timing") $(".tap").focus({ focusVisible: false, preventScroll: true });
    if (to === "video") { showRange(); if (player.buffer) show(length(), 0); }
    steps();
    tapText();
    dirty = true;
  }

  let looked = false, before = null;
  function open(then = "song", history_ = true) {
    if (making) return go(then);
    before = { sound: !player.muted };
    if (!looked) { looked = true; if (recall()) toast(say("restored")); }
    if (history_) history.pushState({ making: true }, "", "#make");
    turn("mode", () => {
      making = true;
      body.classList.add("making");
      $("[data-home=panel]").append($("#looks"));
      shape();
      onStage(mine);
      drawLines();
      go(then);
      scrollTo(0, 0);
    });
    if (mine.buffer) sound(true);
  }
  function close(history_ = true) {
    if (!making || film) return;
    if (history_ && history.state && history.state.making) return history.back();
    const changedBack = turn("mode", () => {
      making = false;
      body.classList.remove("making", "no-song", "at-video");
      $("[data-home=page]").append($("#looks"));
      onStage(example);
      scrollTo(0, 0);
    });
    if (location.hash === "#make") history.replaceState(null, "", location.pathname);
    changedBack.then(() => sound(before.sound)).then(() => play(!still.matches));
  }
  addEventListener("popstate", () => { if (location.hash === "#make") open(step, false); else close(false); });

  const actions = {
    make: () => open(mine.buffer ? step : "song"), close: () => close(), play: () => play(), sound: () => sound(player.muted), tap, back, blank, record, lrc: saveLyrics,
    undo: () => travel(past, future), redo: () => travel(future, past), closer: () => zoom(0.6), wider: () => zoom(1.67),
    earlier: () => shift(-50), later: () => shift(50), from: () => setRange(0, player.now()), to: () => setRange(1, player.now()),
    over: () => { commit(() => { mine.cues = mine.cues.filter((c) => c.text).map((c) => ({ ...c, start: null, end: null, words: [] })); mine.offset = 0; next = 0; }); seek(0); toast(say("cleared"), true); },
    example: async () => {
      if (!example.sound) return Sound.deaf && toast(say("deaf"));
      await useSong("Signal", example.buffer, example.sound);
      if (!mine.cues.length) { takeWords(example.cues.filter((c) => c.text).map((c) => c.text).join("\n")); words.value = plainWords(); }
      go("timing");
    },
    film: (b) => {
      const img = $("img", b.parentElement), on = b.classList.toggle("on");
      img.dataset.still = img.dataset.still || img.src;
      img.src = on ? img.dataset.gif : img.dataset.still;
      put(b, say(on ? "film_stop" : "film_play"));
    },
  };
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-do], [data-step]");
    if (!b) return;
    if (b.dataset.step) go(b.dataset.step); else actions[b.dataset.do](b);
  });

  const typing = (n) => n.matches("textarea, input:not([type=radio], [type=range], [type=file])");
  document.addEventListener("keydown", (e) => {
    const n = e.target, pressing = n.matches("button, a, summary, video, label") && n.matches(":focus-visible");
    if ((e.ctrlKey || e.metaKey) && !typing(n) && making && !film) {
      const k = e.key.toLowerCase();
      if (k === "z" || k === "y") { e.preventDefault(); if (k === "y" || e.shiftKey) travel(future, past); else travel(past, future); }
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey || typing(n)) return;
    if (e.key === "Enter" && making && step === "timing" && (!pressing || n.matches(".tap"))) { e.preventDefault(); if (!e.repeat) tap(); }
    else if (e.key === " " && !pressing && !n.matches("[type=radio], [type=file]") && (making || n.matches("#tool, #head"))) { e.preventDefault(); if (!e.repeat) play(); }
    else if (e.key === "Backspace" && making && step === "timing") { e.preventDefault(); back(); }
  });
  document.addEventListener("keyup", (e) => { if (e.key === " " && e.target.matches("button:not(:focus-visible)")) e.preventDefault(); });

  // Files can be dropped anywhere: a song or lyrics, whichever they are
  $("#song-name").dataset.empty = $("#song-name").textContent;
  tool.dataset.drop = say("drop_anywhere");
  const isWords = (f) => /\.(lrc|elrc|srt|vtt|txt|ass|ssa)$/i.test(f.name);
  const take = (files) => {
    const list = Array.from(files), song = list.find((f) => !isWords(f)), text = list.find(isWords);
    if (!song && !text) return;
    open(song || !mine.buffer ? "song" : "lyrics");
    if (making && text && !song) go("lyrics");
    if (song) takeSong(song);
    if (text) takeLyrics(text);
  };
  let over = 0;
  const holds = (e) => e.dataTransfer && Array.from(e.dataTransfer.types).includes("Files");
  addEventListener("dragenter", (e) => { if (holds(e)) { e.preventDefault(); over++; body.classList.add("dragging"); } });
  addEventListener("dragover", (e) => { if (holds(e)) { e.preventDefault(); e.dataTransfer.dropEffect = film ? "none" : "copy"; } });
  addEventListener("dragleave", (e) => { if (holds(e) && --over <= 0) { over = 0; body.classList.remove("dragging"); } });
  addEventListener("drop", (e) => { if (holds(e)) { e.preventDefault(); over = 0; body.classList.remove("dragging"); if (!film) take(e.dataTransfer.files); } });
  $("#song-file").onchange = (e) => { if (e.target.files[0]) takeSong(e.target.files[0]); e.target.value = ""; };
  $("#lyrics-file").onchange = (e) => { if (e.target.files[0]) takeLyrics(e.target.files[0]); e.target.value = ""; };

  // -- starting ---------------------------------------------------------------------------------------------------
  new ResizeObserver(() => { painter = null; placeBlocks(); dirty = true; }).observe(tool);
  const seen = new Map(); // nothing is drawn while neither the stage nor the answer is in view
  const watch = new IntersectionObserver((list) => { list.forEach((x) => seen.set(x.target, x.isIntersecting)); visible = [...seen.values()].some(Boolean); dirty = true; });
  [$(".stage"), $("#answer")].forEach((x) => watch.observe(x));
  const calmNote = () => put($("#calm-note"), still.matches ? say("calm") : "");
  calmNote();
  still.addEventListener("change", () => { painter = null; dirty = true; calmNote(); if (still.matches && !making) play(false); });
  rebuild();
  player.duration = 20000;
  show(20000, 0);
  drawBlocks();
  player.at = 6100; // a still page already shows a line
  requestAnimationFrame(frame);
  if (location.hash === "#make") open("song", false);

  if (Sound.deaf) put($("#song-note"), say("deaf"));
  else (async () => {
    const starts = example.cues.flatMap((c) => (c.words.length ? c.words.map((w) => w.start) : c.text ? [c.start] : []));
    example.buffer = await Sound.example(20, starts);
    example.sound = await Sound.analyse(example.buffer);
    if (making) return;
    const at = player.at;
    onStage(example);
    player.at = still.matches ? at : 0;
    growing = still.matches ? 0 : performance.now();
    play(!still.matches);
  })().catch((e) => console.error(e));
})();
