// The map seen from above. Unknown ground stays see-through (the terrain shows), known floor is lit.
// World: metres, x to the right (forwards from the start), y up (left of the start direction).

const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
export const TRUST = { accept: ['--good', 'Accepted'], downweight: ['--caution', 'Less trusted'], reject: ['--stop', 'Rejected'] };

export class FlatMap {
  constructor(canvas) {
    this.c = canvas; this.g = canvas.getContext('2d');
    this.k = Object.fromEntries(['bone', 'ink', 'ink-soft', 'muted', 'rover', 'rover-lift', 'good', 'good-deep', 'caution', 'stop', 'hatch', 'gridline', 'gridline-ink', 'beam', 'ground', 'terrain-crest'].map(n => [n, css('--' + n)]));
    this.view = 'live'; this.path = [[0, 0]]; this.seen = new Map(); this.rover = null; this.lastPos = null;
    this.floor = null; this.floorImg = null; this.replay = null; this.pick = -1; this.tape = []; this.measuring = false; this.showRover = false;
    this.cam = { x: 0.6, y: 0, s: 120 }; this.free = false; this.dirty = true; this.shown = null;
    this.onPick = () => {}; this.onTape = () => {};
    new ResizeObserver(() => { this.dirty = true; }).observe(canvas);
    this._mouse();
    const loop = () => { requestAnimationFrame(loop); if (!canvas.hidden && !document.hidden) this.draw(); };
    requestAnimationFrame(loop);
  }

  // ---------- data ----------
  addLive(fresh, path, seen) {
    if (fresh) { this.path = []; this.seen.clear(); }
    for (const p of path) this.path.push(p);
    for (const [x, y, kind] of seen) this.seen.set(x + ',' + y, [x, y, kind]);
    if (fresh || path.length || seen.length) this.dirty = true;
  }
  setFloor(f) {
    this.floor = f; this.pick = -1; this.tape = []; this.dirty = true;
    if (!f) return;
    const cells = Uint8Array.from(atob(f.grid), ch => ch.charCodeAt(0)), { nx, ny } = f;
    f.cells = cells;
    const img = document.createElement('canvas'); img.width = nx; img.height = ny;
    const g = img.getContext('2d'), d = g.createImageData(nx, ny), hex = v => [1, 3, 5].map(i => parseInt(this.k[v].slice(i, i + 2), 16));
    const free = hex('bone'), wall = hex('ink');
    for (let ix = 0; ix < nx; ix++) for (let iy = 0; iy < ny; iy++) {
      const v = cells[ix * ny + iy], o = ((ny - 1 - iy) * nx + ix) * 4;
      if (v) { const c = v === 1 ? free : wall; d.data[o] = c[0]; d.data[o + 1] = c[1]; d.data[o + 2] = c[2]; d.data[o + 3] = 255; }
    }
    g.putImageData(d, 0, 0); this.floorImg = img;
  }
  show(view) { this.view = view; this.free = false; this.dirty = true; }
  fit() { this.free = false; this.dirty = true; }

  // ---------- camera ----------
  _bounds() {
    let xs = [], ys = [];
    if (this.replay) for (const p of this.replay.track.length ? this.replay.track.map(q => [q[1], q[2]]) : this.replay.frames.map(f => [f.x, f.y])) { xs.push(p[0]); ys.push(p[1]); }
    else if (this.view === 'live') {
      for (const p of this.path) { xs.push(p[0]); ys.push(p[1]); }
      for (const [x, y] of this.seen.values()) { xs.push(x * 0.1, x * 0.1 + 0.1); ys.push(y * 0.1, y * 0.1 + 0.1); }
      if (this.rover) { xs.push(this.rover.x); ys.push(this.rover.y); }
    }
    if (this.floor && (this.replay ? this.withFloor : this.view !== 'live')) { const f = this.floor; xs.push(f.origin[0], f.origin[0] + f.nx * f.cell); ys.push(f.origin[1], f.origin[1] + f.ny * f.cell); }
    const lo = a => a.reduce((m, v) => Math.min(m, v), 0), hi = a => a.reduce((m, v) => Math.max(m, v), 0);
    return [lo(xs) - 0.4, lo(ys) - 0.4, Math.max(hi(xs), 1.0) + 0.4, hi(ys) + 0.4];
  }
  _aim(w, h) {
    if (this.free) return;
    const [x0, y0, x1, y1] = this._bounds(), right = this.view === 'trust' && !this.replay ? Math.min(312, w * 0.45) : 0, top = 56, bottom = this.replay ? 100 : 44;
    const s = Math.min((w - right - 32) / (x1 - x0), (h - top - bottom) / (y1 - y0), 220);
    const want = { x: (x0 + x1) / 2 + right / 2 / s, y: (y0 + y1) / 2 + (top - bottom) / 2 / s, s };
    let still = true;
    for (const k of ['x', 'y', 's']) { const d = want[k] - this.cam[k]; if (Math.abs(d) > (k === 's' ? 0.3 : 0.004)) { this.cam[k] += d * 0.14; still = false; } }
    if (!still) this.dirty = true;
  }
  px(x, y) { return [(x - this.cam.x) * this.cam.s + this.w / 2, this.h / 2 - (y - this.cam.y) * this.cam.s]; }
  world(px, py) { return [(px - this.w / 2) / this.cam.s + this.cam.x, (this.h / 2 - py) / this.cam.s + this.cam.y]; }

  _mouse() {
    let drag = null;
    const at = e => { const r = this.c.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    this.c.addEventListener('pointerdown', e => { const [x, y] = at(e); drag = { x, y, cx: this.cam.x, cy: this.cam.y, moved: false }; this.c.setPointerCapture(e.pointerId); });
    this.c.addEventListener('pointermove', e => {
      const [x, y] = at(e);
      if (this.measuring && this.tape.length === 1) { this.hover = this.world(x, y); this.dirty = true; }
      if (!drag) return;
      if (Math.hypot(x - drag.x, y - drag.y) > 4) drag.moved = true;
      if (drag.moved) { this.free = true; this.cam.x = drag.cx - (x - drag.x) / this.cam.s; this.cam.y = drag.cy + (y - drag.y) / this.cam.s; this.dirty = true; }
    });
    this.c.addEventListener('pointerup', e => {
      const [x, y] = at(e), was = drag; drag = null;
      if (!was || was.moved) return;
      if (this.measuring) { if (this.tape.length > 1) this.tape = []; this.tape.push(this.world(x, y)); this.hover = null; this.dirty = true; this.onTape(this.tape); return; }
      if (this.view === 'trust' && this.floor) {
        let best = -1, d = 16;
        this.floor.frames.forEach((f, i) => { const [a, b] = this.px(f.x, f.y), r = Math.hypot(a - x, b - y); if (r < d) { d = r; best = i; } });
        if (best >= 0) this.onPick(best);
      }
    });
    this.c.addEventListener('wheel', e => {
      e.preventDefault(); const [x, y] = at(e), [wx, wy] = this.world(x, y);
      this.free = true; this.cam.s = Math.min(900, Math.max(12, this.cam.s * Math.exp(-e.deltaY * 0.0012)));
      const [nx, ny] = this.world(x, y); this.cam.x += wx - nx; this.cam.y += wy - ny; this.dirty = true;
    }, { passive: false });
  }

  // ---------- drawing ----------
  draw() {
    const r = this.rover, s = this.shown;                       // glide between the 10 positions a second
    if (r) {
      if (!s) this.shown = { x: r.x, y: r.y, heading: r.heading }, this.dirty = true;
      else {
        const dh = ((r.heading - s.heading + 540) % 360) - 180;
        if (Math.abs(r.x - s.x) + Math.abs(r.y - s.y) > 0.001 || Math.abs(dh) > 0.1) { s.x += (r.x - s.x) * 0.25; s.y += (r.y - s.y) * 0.25; s.heading += dh * 0.25; this.dirty = true; }
      }
    } else if (s) { this.shown = null; this.dirty = true; }
    const dpr = devicePixelRatio || 1, w = this.c.clientWidth, h = this.c.clientHeight;
    this.w = w; this.h = h; this._aim(w, h);
    if (!this.dirty || !w) return;
    this.dirty = false;
    if (this.c.width !== Math.round(w * dpr) || this.c.height !== Math.round(h * dpr)) { this.c.width = Math.round(w * dpr); this.c.height = Math.round(h * dpr); }
    const g = this.g; g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
    const plan = this.floor && (this.replay ? this.withFloor : this.view !== 'live');
    this._hatch(w, h);
    if (plan) this._floor(); else if (this.view === 'live' && !this.replay) this._seen();
    this._grid(w, h, plan);
    if (this.replay) this._replay();
    else if (this.view === 'live') { this._path(this.path); this._home(); this._rover(); }
    else if (plan) {
      this._path(this.floor.frames.filter(f => f.decision !== 'reject').map(f => [f.x, f.y])); this._home();
      if (this.view === 'trust') this._trust();
      if (this.showRover) this._rover();
    }
    if (this.tape.length) this._tape();
    this._scale(w, h);
  }
  _hatch(w, h) { const g = this.g; g.strokeStyle = this.k.hatch; g.lineWidth = 1; g.beginPath(); for (let x = -h; x < w; x += 11) { g.moveTo(x, h); g.lineTo(x + h, 0); } g.stroke(); }
  _seen() {
    const g = this.g, a = 0.1 * this.cam.s;
    g.fillStyle = this.k.bone;
    for (const [ix, iy, kind] of this.seen.values()) if (kind === 1) { const [x, y] = this.px(ix * 0.1, iy * 0.1 + 0.1); g.fillRect(x - 0.4, y - 0.4, a + 0.8, a + 0.8); }
    for (const p of this.path) { const [x, y] = this.px(...p); g.beginPath(); g.arc(x, y, 0.13 * this.cam.s, 0, 7); g.fill(); }
    for (const [ix, iy, kind] of this.seen.values()) if (kind === 2) { const [x, y] = this.px(ix * 0.1, iy * 0.1 + 0.1); g.fillStyle = this.k.ink; g.fillRect(x, y, a, a); g.strokeStyle = this.k['terrain-crest']; g.lineWidth = 1; g.strokeRect(x + 0.5, y + 0.5, a - 1, a - 1); }
  }
  _floor() {
    const g = this.g, f = this.floor, [x, y] = this.px(f.origin[0], f.origin[1] + f.ny * f.cell);
    g.imageSmoothingEnabled = false; g.drawImage(this.floorImg, x, y, f.nx * f.cell * this.cam.s, f.ny * f.cell * this.cam.s);
    // an edge around the blocked squares, so walls stand out from the dark unknown too
    const a = f.cell * this.cam.s, wall = (i, j) => i >= 0 && j >= 0 && i < f.nx && j < f.ny && f.cells[i * f.ny + j] === 2;
    g.strokeStyle = this.k['terrain-crest']; g.lineWidth = 1.5; g.beginPath();
    for (let i = 0; i < f.nx; i++) for (let j = 0; j < f.ny; j++) if (wall(i, j)) {
      const X = x + i * a, Y = y + (f.ny - 1 - j) * a;
      if (!wall(i - 1, j)) { g.moveTo(X, Y); g.lineTo(X, Y + a); } if (!wall(i + 1, j)) { g.moveTo(X + a, Y); g.lineTo(X + a, Y + a); }
      if (!wall(i, j + 1)) { g.moveTo(X, Y); g.lineTo(X + a, Y); } if (!wall(i, j - 1)) { g.moveTo(X, Y + a); g.lineTo(X + a, Y + a); }
    }
    g.stroke();
  }
  _grid(w, h) {
    const g = this.g, step = this.cam.s > 26 ? 1 : 5, [x0, y1] = this.world(0, 0), [x1, y0] = this.world(w, h);
    g.lineWidth = 1; g.font = `600 12px ${css('--font-body')}`; g.textBaseline = 'middle';
    for (let x = Math.ceil(x0 / step) * step; x <= x1; x += step) { const [a] = this.px(x, 0); this._line(a, 0, a, h); }
    for (let y = Math.ceil(y0 / step) * step; y <= y1; y += step) { const [, b] = this.px(0, y); this._line(0, b, w, b); }
  }
  _line(a, b, c, d) { const g = this.g; g.strokeStyle = this.k['gridline-ink']; g.beginPath(); g.moveTo(a + 0.5, b + 0.5); g.lineTo(c + 0.5, d + 0.5); g.stroke(); g.strokeStyle = this.k.gridline; g.stroke(); }
  _path(pts) {
    if (pts.length < 2) return;
    const g = this.g; g.lineJoin = g.lineCap = 'round'; g.beginPath();
    pts.forEach((p, i) => { const q = this.px(p[0], p[1]); i ? g.lineTo(...q) : g.moveTo(...q); });
    g.strokeStyle = this.k.bone; g.lineWidth = 7; g.stroke(); g.strokeStyle = this.k.rover; g.lineWidth = 3.5; g.stroke();
  }
  _label(text, x, y, ink = this.k.bone, back = this.k.ink) {
    const g = this.g; g.font = `600 14px ${css('--font-body')}`; g.textBaseline = 'middle'; const w = g.measureText(text).width;
    g.fillStyle = back; g.fillRect(x - 5, y - 10, w + 10, 20); g.fillStyle = ink; g.fillText(text, x, y + 1);
  }
  _home() {
    const g = this.g, [x, y] = this.px(0, 0);
    g.beginPath(); g.moveTo(x - 9, y + 8); g.lineTo(x - 9, y - 2); g.lineTo(x, y - 11); g.lineTo(x + 9, y - 2); g.lineTo(x + 9, y + 8); g.closePath();
    g.fillStyle = this.k['good-deep']; g.fill(); g.strokeStyle = this.k.bone; g.lineWidth = 2; g.stroke();
    const p = this.shown, near = this.view === 'live' && p && Math.hypot(p.x, p.y) < 0.35;     // below the rover while it stands there
    this._label('Home', x - 18, y + (near ? 40 : 24));
  }
  _rover(p = this.shown, beam = this.rover) {
    if (!p) return;
    const g = this.g, [x, y] = this.px(p.x, p.y), k = Math.max(this.cam.s, 105), m = v => v * k;
    g.save(); g.translate(x, y); g.rotate(-p.heading * Math.PI / 180);
    if (beam && beam.distance_cm >= 0 && beam.state !== 'FAULT') {       // what the front sensor looks across right now
      const L = Math.min(beam.distance_cm / 100, 3) * this.cam.s, a = 0.13, o = 0.12 * this.cam.s;
      g.beginPath(); g.moveTo(o, 0); g.arc(o, 0, L, -a, a); g.closePath(); g.fillStyle = this.k.beam; g.fill();
      if (beam.distance_cm < 300) { g.beginPath(); g.arc(o, 0, L, -a, a); g.lineWidth = 3; g.strokeStyle = beam.state === 'STOP' ? this.k.stop : beam.state === 'SLOW' ? this.k.caution : this.k.rover; g.stroke(); }
    }
    g.fillStyle = this.k.ink;
    for (const a of [-1, 1]) for (const b of [-1, 1]) g.fillRect(m(a * 0.09) - m(0.035), m(b * 0.105) - m(0.015), m(0.07), m(0.03));
    g.beginPath(); g.moveTo(m(-0.12), m(-0.075)); g.lineTo(m(0.08), m(-0.075)); g.lineTo(m(0.145), 0); g.lineTo(m(0.08), m(0.075)); g.lineTo(m(-0.12), m(0.075)); g.closePath();
    g.fillStyle = this.k.rover; g.fill(); g.lineWidth = 2; g.strokeStyle = this.k.bone; g.stroke();
    g.restore();
  }
  _mark(x, y, kind, r = 7) {
    const g = this.g; g.beginPath();
    if (kind === 'accept') g.arc(x, y, r, 0, 7);
    else if (kind === 'downweight') { g.moveTo(x, y - r * 1.25); g.lineTo(x + r * 1.2, y + r * 0.9); g.lineTo(x - r * 1.2, y + r * 0.9); g.closePath(); }
    else { g.rect(x - r, y - r, 2 * r, 2 * r); }
    g.fillStyle = css(TRUST[kind][0]); g.fill(); g.lineWidth = 1.8; g.strokeStyle = this.k.ink; g.stroke();
    if (kind === 'reject') { g.beginPath(); g.moveTo(x - 4, y - 4); g.lineTo(x + 4, y + 4); g.moveTo(x + 4, y - 4); g.lineTo(x - 4, y + 4); g.strokeStyle = this.k.bone; g.lineWidth = 2; g.stroke(); }
  }
  _trust() {
    const g = this.g, all = this.floor.frames;
    const put = (f, i) => {                                      // turns on the spot share a position: fan them out by heading
      const [x, y] = this.px(f.x, f.y), h = f.h * Math.PI / 180, ex = x + Math.cos(h) * 19, ey = y - Math.sin(h) * 19;
      g.beginPath(); g.moveTo(x, y); g.lineTo(ex, ey); g.strokeStyle = this.k.ink; g.lineWidth = i === this.pick ? 3 : 1.2; g.stroke();
      this._mark(ex, ey, f.decision, i === this.pick ? 11 : 6.5);
    };
    all.forEach((f, i) => i !== this.pick && put(f, i));
    if (all[this.pick]) { put(all[this.pick], this.pick); const [x, y] = this.px(all[this.pick].x, all[this.pick].y); this._label(`Photo ${all[this.pick].idx + 1}`, x + 26, y - 26); }
  }
  _tape() {
    const g = this.g, [a, b] = [this.tape[0], this.tape[1] || this.hover], [x, y] = this.px(...a), dot = (p, q) => { g.beginPath(); g.arc(p, q, 5, 0, 7); g.fillStyle = this.k.rover; g.fill(); g.lineWidth = 2; g.strokeStyle = this.k.bone; g.stroke(); };
    if (b) {
      const [u, v] = this.px(...b); g.setLineDash(this.tape[1] ? [] : [6, 5]);
      g.beginPath(); g.moveTo(x, y); g.lineTo(u, v); g.strokeStyle = this.k.bone; g.lineWidth = 6; g.stroke(); g.strokeStyle = this.k.rover; g.lineWidth = 3; g.stroke(); g.setLineDash([]);
      dot(u, v); this._label(`${(Math.hypot(b[0] - a[0], b[1] - a[1]) * 100).toFixed(0)} cm`, (x + u) / 2 + 10, (y + v) / 2 - 16, this.k.bone, this.k.rover);
    }
    dot(x, y);
  }
  _replay() {
    const { frames, track, i } = this.replay, pts = track.length ? track.map(p => [p[1], p[2]]) : frames.map(f => [f.x, f.y]);
    this._path(pts.slice(0, Math.max(2, Math.round((track.length ? this.replay.ti : i) + 1)))); this._home();
    frames.forEach((f, j) => { const [x, y] = this.px(f.x, f.y); this.g.beginPath(); this.g.arc(x, y, j === i ? 8 : 4, 0, 7); this.g.fillStyle = j <= i ? this.k.rover : this.k.muted; this.g.fill(); this.g.strokeStyle = this.k.bone; this.g.lineWidth = 1.5; this.g.stroke(); });
    const p = this.replay.pose; this._rover({ x: p.x, y: p.y, heading: p.h }, { distance_cm: p.cm ?? -1, state: p.state });
  }
  _scale(w, h) {
    const g = this.g, m = [0.1, 0.2, 0.5, 1, 2, 5, 10].find(v => v * this.cam.s > 60) || 20, L = m * this.cam.s, x = w - L - 24, y = h - (this.replay ? 112 : this.view === 'trust' ? 74 : 22), tx = this.view === 'trust' && !this.replay ? Math.min(312, w * 0.45) : 0;
    this._label(m < 1 ? `${m * 100} cm` : `${m} m`, x - tx, y - 16);
    g.fillStyle = this.k.ink; g.fillRect(x - tx - 5, y - 6, L + 10, 14); g.fillStyle = this.k.bone; g.fillRect(x - tx, y - 1, L, 4);
  }
}
