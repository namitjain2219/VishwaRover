// The finished map in 3D: the coloured surface, or the trust-coloured points. Drag to turn, wheel to
// come closer, right-drag to shift. Own small viewer, so the page needs no library and no internet.

const VERT = `#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec4 c; uniform mat4 m; uniform float size; out vec3 w; out vec3 col;
void main(){ w = p; col = c.rgb; gl_Position = m * vec4(p, 1.); gl_PointSize = clamp(size / gl_Position.w, 2., 14.); }`;
const FRAG = `#version 300 es
precision highp float; in vec3 w; in vec3 col; uniform float cut, lit; out vec4 o;
void main(){ if (w.z > cut) discard; vec3 c = col;
  if (lit > .5) { vec3 n = normalize(cross(dFdx(w), dFdy(w))); c *= .62 + .5 * abs(dot(n, normalize(vec3(.35, .5, .8)))); }
  o = vec4(pow(c, vec3(.88)), 1.); }`;

const mul = (a, b) => { const o = new Float32Array(16); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) for (let k = 0; k < 4; k++) o[j * 4 + i] += a[k * 4 + i] * b[j * 4 + k]; return o; };

export class SolidMap {
  constructor(canvas) {
    this.c = canvas; this.gl = canvas.getContext('webgl2', { antialias: true, alpha: true, premultipliedAlpha: false });
    this.cut = 1.2; this.turn = -2.2; this.tip = 0.95; this.far = 6; this.at = [1, 0, 0.3]; this.shape = null; this.dirty = true;
    const gl = this.gl; if (!gl) return;
    this.prog = gl.createProgram();
    for (const [k, s] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) { const h = gl.createShader(k); gl.shaderSource(h, s); gl.compileShader(h); gl.attachShader(this.prog, h); }
    gl.linkProgram(this.prog);
    this._mouse(); new ResizeObserver(() => { this.dirty = true; }).observe(canvas);
    const loop = () => { requestAnimationFrame(loop); if (!canvas.hidden && !document.hidden && this.dirty) this.draw(); };
    requestAnimationFrame(loop);
  }
  load(buffer, refit = true) {
    const gl = this.gl, n = new DataView(buffer).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, n)));
    let at = 4 + n;
    const xyz = new Float32Array(buffer, at, head.points * 3); at += head.points * 12;
    const col = new Uint8Array(buffer, at, head.points * 4); at += head.points * 4;
    const tri = new Uint32Array(buffer, at, head.triangles * 3);
    this.clear();
    const vao = gl.createVertexArray(); gl.bindVertexArray(vao); const bufs = [];
    const put = (kind, data) => { const b = gl.createBuffer(); bufs.push(b); gl.bindBuffer(kind, b); gl.bufferData(kind, data, gl.STATIC_DRAW); };
    put(gl.ARRAY_BUFFER, xyz); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    put(gl.ARRAY_BUFFER, col); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.UNSIGNED_BYTE, true, 0, 0);
    if (tri.length) put(gl.ELEMENT_ARRAY_BUFFER, tri);
    gl.bindVertexArray(null);
    this.shape = { vao, bufs, points: head.points, tri: tri.length, lo: head.lo, hi: head.hi }; if (refit) this.fit(); this.dirty = true;
  }
  clear() { if (this.shape) { const gl = this.gl; this.shape.bufs.forEach(b => gl.deleteBuffer(b)); gl.deleteVertexArray(this.shape.vao); this.shape = null; this.dirty = true; } }
  fit() { const s = this.shape; if (!s) return; this.at = [(s.lo[0] + s.hi[0]) / 2, (s.lo[1] + s.hi[1]) / 2, 0.25]; this.far = Math.hypot(s.hi[0] - s.lo[0], s.hi[1] - s.lo[1]) * 1.02; this.turn = -2.2; this.tip = 0.95; this.dirty = true; }
  _mouse() {
    let d = null;
    this.c.addEventListener('contextmenu', e => e.preventDefault());
    this.c.addEventListener('pointerdown', e => { d = { x: e.clientX, y: e.clientY, shift: e.button === 2 || e.shiftKey }; this.c.setPointerCapture(e.pointerId); });
    this.c.addEventListener('pointerup', () => { d = null; });
    this.c.addEventListener('pointermove', e => {
      if (!d) return; const dx = e.clientX - d.x, dy = e.clientY - d.y; d.x = e.clientX; d.y = e.clientY;
      if (d.shift) { const k = this.far / this.c.clientHeight, s = Math.sin(this.turn), c = Math.cos(this.turn); this.at[0] += (s * dx + c * dy) * k; this.at[1] += (-c * dx + s * dy) * k; }
      else { this.turn -= dx * 0.008; this.tip = Math.min(1.55, Math.max(0.08, this.tip + dy * 0.006)); }
      this.dirty = true;
    });
    this.c.addEventListener('wheel', e => { e.preventDefault(); this.far = Math.min(40, Math.max(0.6, this.far * Math.exp(e.deltaY * 0.001))); this.dirty = true; }, { passive: false });
  }
  draw() {
    const gl = this.gl, dpr = devicePixelRatio || 1, w = Math.round(this.c.clientWidth * dpr), h = Math.round(this.c.clientHeight * dpr);
    this.u ||= Object.fromEntries(['m', 'cut', 'lit', 'size'].map(k => [k, gl.getUniformLocation(this.prog, k)]));
    this.dirty = false; if (this.c.width !== w || this.c.height !== h) { this.c.width = w; this.c.height = h; }
    gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if (!this.shape || !h) return;
    const ct = Math.cos(this.turn), st = Math.sin(this.turn), cp = Math.cos(this.tip), sp = Math.sin(this.tip);
    const back = [ct * cp, st * cp, sp], right = [-st, ct, 0], up = [-ct * sp, -st * sp, cp], eye = this.at.map((v, i) => v + back[i] * this.far);
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const V = new Float32Array([right[0], up[0], back[0], 0, right[1], up[1], back[1], 0, right[2], up[2], back[2], 0, -dot(right, eye), -dot(up, eye), -dot(back, eye), 1]);
    const f = 1.7, n = 0.05, z = 80, P = new Float32Array([f * h / w, 0, 0, 0, 0, f, 0, 0, 0, 0, (z + n) / (n - z), -1, 0, 0, 2 * z * n / (n - z), 0]);
    gl.enable(gl.DEPTH_TEST); gl.useProgram(this.prog); gl.uniformMatrix4fv(this.u.m, false, mul(P, V));
    gl.uniform1f(this.u.cut, this.cut); gl.uniform1f(this.u.lit, this.shape.tri ? 1 : 0); gl.uniform1f(this.u.size, 0.024 * f * h / 2);
    gl.bindVertexArray(this.shape.vao);
    if (this.shape.tri) gl.drawElements(gl.TRIANGLES, this.shape.tri, gl.UNSIGNED_INT, 0); else gl.drawArrays(gl.POINTS, 0, this.shape.points);
    gl.bindVertexArray(null);
  }
}
