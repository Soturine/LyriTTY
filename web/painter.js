/* Draws a state on a canvas: the page, the preview and the exported video all use this, at any size.
   Follows src/lyritty/render/painter.py. Lines are placed whole and then uncovered, so letters never move while typing. */
"use strict";
var Painter = (() => {
  const RTL = /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]/;

  class FramePainter {
    /** `unit` is one percent of the frame's shorter side; a wide stage may ask for larger letters. */
    constructor(look, width, height, { title = "", unit = Math.min(width, height) / 100, clear = false } = {}) {
      Object.assign(this, { look, width, height, title, unit, clear });
      this.size = look.type.size * unit;
      this.blocks = new Map();
      this.measure = document.createElement("canvas").getContext("2d");
      this.place();
      this.front = this.overlay();
    }

    font(pixels) {
      return `${this.look.type.weight} ${Math.max(4, Math.round(pixels))}px ${this.look.css}`;
    }

    place() {
      const { layout, visualizer: vis } = this.look, u = this.unit;
      const m = layout.margin * u;
      const r = { x: m, y: m, w: this.width - 2 * m, h: this.height - 2 * m };
      if (layout.chrome !== "none") {
        const head = layout.chrome === "window" ? 9 * u : 3 * u;
        r.x += 3 * u; r.w -= 6 * u; r.y += head; r.h -= head + 3 * u;
      }
      if (vis.kind !== "none") {
        const band = Math.min(r.h / 2, vis.height * u);
        this.vis = { x: r.x, y: r.y + r.h - band, w: r.w, h: band };
        r.h -= band + 3 * u;
      }
      this.area = r;
    }

    overlay() {
      const fx = this.look.effects;
      if (!fx.scanlines && (!fx.vignette || this.clear)) return null;
      const c = document.createElement("canvas");
      c.width = this.width; c.height = this.height;
      const p = c.getContext("2d");
      if (fx.vignette && !this.clear) {
        const x = this.width / 2, y = this.height / 2, far = Math.hypot(x, y);
        const g = p.createRadialGradient(x, y, 0, x, y, far);
        g.addColorStop(0.45, "rgba(0,0,0,0)");
        g.addColorStop(1, `rgba(0,0,0,${0.78 * fx.vignette})`);
        p.fillStyle = g;
        p.fillRect(0, 0, this.width, this.height);
      }
      if (fx.scanlines) {
        const step = Math.max(2, Math.round(this.unit * 0.37)), line = Math.max(1, step >> 1);
        p.fillStyle = `rgba(0,0,0,${0.59 * fx.scanlines})`;
        for (let y = 0; y < this.height; y += step) p.fillRect(0, y, this.width, line);
      }
      return c;
    }

    // -- text ----------------------------------------------------------------------------------------------------
    display(text) {
      if (!this.look.type.uppercase) return text;
      const upper = text.toUpperCase();
      return Engine.count(upper) === Engine.count(text) ? upper : text;
    }

    shape(text, pixels, room, hang = "") {
      const key = [hang, text, pixels, room].join("\0");
      let b = this.blocks.get(key);
      if (b) return b;
      for (let size = pixels; ; size *= 0.9) {
        b = this.build(text, size, hang, size < pixels * 0.6);
        if ((b.height <= room && b.widest <= this.area.w + 1) || size <= pixels * 0.3) break;
      }
      if (this.blocks.size > 96) this.blocks.delete(this.blocks.keys().next().value);
      this.blocks.set(key, b);
      return b;
    }

    build(text, pixels, hang, anywhere) {
      const p = this.measure, letters = Engine.split(text), font = this.font(pixels);
      p.font = font;
      const box = p.measureText("Mg0");
      const up = box.fontBoundingBoxAscent, down = box.fontBoundingBoxDescent, tall = up + down;
      const width = (a, b) => p.measureText(letters.slice(a, b).join("")).width;
      const left = this.look.layout.align === "left";
      let hanging = hang && left ? p.measureText(hang).width : 0;
      if (hanging > this.area.w / 3) hanging = 0;
      const rows = [];
      let widest = 0;
      for (let a = 0; a < letters.length || !rows.length;) {
        const indent = rows.length ? hanging : 0, room = this.area.w - indent;
        let b = a, space = -1;
        while (b < letters.length && (/^\s+$/.test(letters[b]) || width(a, b + 1) <= room)) {
          if (/^\s+$/.test(letters[b])) space = b;
          b++;
        }
        if (b < letters.length) {
          if (space >= a) b = space + 1;
          else if (!anywhere || b === a) { // a word wider than the frame stays whole; the caller tries a smaller size
            while (b < letters.length && !/^\s+$/.test(letters[b])) b++;
            while (b < letters.length && /^\s+$/.test(letters[b])) b++;
          }
        }
        let end = b;
        while (end > a && /^\s+$/.test(letters[end - 1])) end--;
        const w = width(a, end), whole = letters.slice(a, b).join(""), rtl = RTL.test(whole);
        const x = left ? (rtl ? this.area.w - w : indent) : indent + (room - w) / 2;
        const at = [0];
        for (let i = a + 1; i <= b; i++) at.push(width(a, i));
        rows.push({ a, b, x, w, at, rtl, text: whole });
        widest = Math.max(widest, w);
        a = b;
        if (!letters.length) break;
      }
      const step = tall * this.look.type.line_height;
      return { rows, font, up, down, tall, step, widest, height: rows.length * step, n: letters.length };
    }

    /** Uncover letters [from, to) of a block in one colour. */
    letters(p, b, y, from, to, colour, glow = 0, dx = 0) {
      if (to <= from) return;
      p.font = b.font;
      p.fillStyle = colour;
      p.textBaseline = "alphabetic";
      b.rows.forEach((r, i) => {
        const s = Math.max(from, r.a) - r.a, e = Math.min(to, r.b) - r.a;
        if (e <= s) return;
        const x = this.area.x + r.x + dx, top = y + i * b.step, pad = glow ? this.size : this.size * 0.12;
        const a = r.at[s], z = r.at[e];
        p.save();
        p.beginPath();
        const start = s === 0 ? -pad : 0, more = e === r.b - r.a || glow ? pad : 0;
        if (r.rtl) p.rect(x + r.w - z - more, top - pad, z - a + more - start, b.tall + 2 * pad);
        else p.rect(x + a + start, top - pad, z - a - start + more, b.tall + 2 * pad);
        p.clip();
        p.direction = r.rtl ? "rtl" : "ltr";
        p.textAlign = r.rtl ? "right" : "left";
        if (glow) { p.shadowColor = colour; p.shadowBlur = this.size * 0.55 * glow; }
        p.fillText(r.text, r.rtl ? x + r.w : x, top + b.up);
        p.restore();
      });
    }

    context(p, texts, y, up) {
      const order = up ? texts.slice().reverse() : texts, prefix = this.display(this.look.layout.prefix);
      order.every((text, i) => {
        const b = this.shape(prefix + this.display(text), this.size * 0.62, this.area.h * 0.25, prefix);
        const top = up ? y - b.height : y;
        if (top < this.area.y - 1 || top + b.height > this.area.y + this.area.h + 1) return false;
        p.globalAlpha = Math.max(0.35, 1 - 0.22 * i);
        this.letters(p, b, top, 0, b.n, this.look.palette.dim);
        y = up ? top - this.size * 0.2 : top + b.height + this.size * 0.2;
        return true;
      });
      p.globalAlpha = 1;
    }

    // -- frame ---------------------------------------------------------------------------------------------------
    paint(p, s, levels = null) {
      const { palette: pal, layout, motion, effects } = this.look, u = this.unit, area = this.area;
      p.save();
      if (this.clear) p.clearRect(0, 0, this.width, this.height);
      else {
        const g = p.createLinearGradient(0, 0, 0, this.height);
        g.addColorStop(0, pal.background);
        g.addColorStop(1, pal.background_end);
        p.fillStyle = g;
        p.fillRect(0, 0, this.width, this.height);
      }
      this.chrome(p);
      if (levels && this.vis) this.bars(p, levels);

      const gap = this.size * 0.35, prefix = this.display(layout.prefix);
      const block = this.shape(prefix + this.display(s.text), this.size, area.h * 0.6, prefix);
      const extra = s.also.slice(0, 3).map((x) => this.shape(x, this.size * 0.6, area.h * 0.25));
      const height = extra.reduce((a, b) => a + b.height + gap, block.height);
      const top = layout.vertical === "top" ? area.y + Math.min(s.before.length * this.size, area.h / 3)
        : layout.vertical === "bottom" ? area.y + area.h - height - s.after.length * this.size
        : area.y + (area.h - height) / 2;
      this.context(p, s.before, top - gap, true);
      this.context(p, s.after, top + height + gap, false);

      const y = top + s.slide * block.tall, n = Engine.count(prefix), upto = n + s.visible;
      const sung = s.words && motion.highlight !== "none" ? n + Math.min(s.sung, s.visible) : n;
      p.globalAlpha = s.opacity;
      if (s.glitch > 0) {
        const reach = this.size * 0.18 * s.glitch;
        p.globalAlpha = s.opacity * 0.45 * s.glitch;
        this.letters(p, block, y, n, upto, pal.accent, 0, reach);
        this.letters(p, block, y, n, upto, pal.cursor, 0, -reach);
        p.globalAlpha = s.opacity;
      }
      const glow = effects.glow * (0.7 + 0.3 * s.pulse);
      this.letters(p, block, y, 0, n, pal.dim, glow);
      this.letters(p, block, y, sung, upto, pal.text, glow);
      this.letters(p, block, y, n, sung, pal.accent, glow);
      if (s.cursor) this.cursor(p, block, y, upto);
      let below = top + block.height + gap;
      for (const b of extra) { this.letters(p, b, below, 0, b.n, pal.dim); below += b.height + gap; }
      p.globalAlpha = 1;
      if (this.front) p.drawImage(this.front, 0, 0);
      p.restore();
    }

    chrome(p) {
      const { layout, palette: pal } = this.look, u = this.unit;
      if (layout.chrome === "none") return;
      const m = layout.margin * u;
      p.strokeStyle = pal.frame;
      p.lineWidth = Math.max(1, 0.35 * u);
      p.beginPath();
      p.roundRect(m, m, this.width - 2 * m, this.height - 2 * m, 1.2 * u);
      if (layout.chrome === "window") { p.moveTo(m, m + 6 * u); p.lineTo(this.width - m, m + 6 * u); }
      p.stroke();
      if (layout.chrome === "window") {
        p.font = this.font(2.7 * u);
        p.fillStyle = pal.dim;
        p.textBaseline = "middle";
        p.textAlign = "left";
        let title = this.title || "lyritty";
        const room = this.width - 2 * m - 6 * u;
        if (p.measureText(title).width > room) {
          while (title && p.measureText(title + "…").width > room) title = title.slice(0, -1);
          title += "…";
        }
        p.fillText(title, m + 3 * u, m + 3.1 * u);
      }
    }

    cursor(p, b, y, at) {
      const i = Math.max(0, b.rows.findIndex((r) => at >= r.a && (at < r.b || r === b.rows[b.rows.length - 1])));
      const r = b.rows[i], x = r.at[at - r.a] ?? r.w;
      p.font = b.font;
      const w = p.measureText("0").width, top = y + i * b.step;
      const left = r.rtl ? this.area.x + r.x + r.w - x - w * 1.02 : this.area.x + r.x + x + w * 0.12;
      p.fillStyle = this.look.palette.cursor;
      const kind = this.look.motion.cursor;
      if (kind === "block") p.fillRect(left, top + b.tall * 0.08, w * 0.9, b.tall * 0.84);
      else if (kind === "bar") p.fillRect(left, top + b.tall * 0.05, Math.max(2, w * 0.14), b.tall * 0.9);
      else p.fillRect(left, top + b.up + b.down * 0.3, w * 0.9, Math.max(2, b.tall * 0.08));
    }

    bars(p, levels) {
      const v = this.look.visualizer, r = this.vis, n = v.bands, slot = r.w / n, width = slot * 0.62;
      const at = (i) => { // the 64 bands of the analysis, regrouped: the loudest of each group
        let high = 0;
        const a = Math.floor((i * levels.length) / n), b = Math.max(a + 1, Math.ceil(((i + 1) * levels.length) / n));
        for (let k = a; k < b; k++) high = Math.max(high, levels[k]);
        return high / 255;
      };
      const base = Math.max(1, 0.25 * this.unit);
      p.globalAlpha = v.opacity;
      p.fillStyle = p.strokeStyle = this.look.palette.accent;
      if (v.kind === "wave") {
        p.lineWidth = Math.max(1.5, 0.45 * this.unit);
        p.lineJoin = p.lineCap = "round";
        for (const sign of [-1, 1]) {
          p.beginPath();
          for (let i = 0; i < n; i++) p.lineTo(r.x + slot * (i + 0.5), r.y + r.h / 2 + (sign * at(i) * r.h) / 2);
          p.stroke();
        }
      } else for (let i = 0; i < n; i++) {
        const x = r.x + slot * i + (slot - width) / 2, h = Math.max(base, at(i) * r.h);
        if (v.kind === "mirror") p.fillRect(x, r.y + r.h / 2 - h / 2, width, h);
        else if (v.kind === "bars") p.fillRect(x, r.y + r.h - h, width, h);
        else {
          const cell = r.h / 8;
          for (let c = 0; c < Math.ceil(at(i) * 8 - 1e-9); c++) p.fillRect(x, r.y + r.h - (c + 1) * cell, width, cell * 0.72);
          p.fillRect(x, r.y + r.h - base, width, base);
        }
      }
      p.globalAlpha = 1;
    }
  }
  return { FramePainter };
})();
