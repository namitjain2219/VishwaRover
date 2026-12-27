// The live ground behind everything: wind-shaped dunes seen from orbit, drawn on the graphics chip.
// It answers the real rover: the ground slides as the rover drives and the light turns with its heading.
// Half resolution, 30 pictures a second at most, still when hidden or when the system asks for less motion.

const VERT = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;

const FRAG = `#version 300 es
precision highp float;
uniform vec2 res, at; uniform float t, sun, open, level; uniform vec3 shade, body, crest;
out vec4 o;
float h2(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  return mix(mix(h2(i), h2(i+vec2(1,0)), f.x), mix(h2(i+vec2(0,1)), h2(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ float s = 0., a = .5; for(int i=0;i<4;i++){ s += a*n(p); p = mat2(1.6,1.2,-1.2,1.6)*p; a *= .5; } return s; }
float ridge(float x){ float f = fract(x); return f < .72 ? smoothstep(0., .72, f) : 1. - smoothstep(.72, 1., f); }
float ground(vec2 p){
  float w = fbm(p * .55);
  float big = ridge(p.y * .62 + p.x * .22 + w * 2.6 + t * .006);
  float small = ridge(p.y * 3.1 - p.x * .5 + fbm(p * 1.1 + 7.) * 3.2 + t * .014);
  return big * .62 + small * .10 * (1. - big * .5) + w * .5;
}
void main(){
  vec2 q = (gl_FragCoord.xy - .5 * res) / res.y;
  vec2 p = q * 3.4 + at * .55 + vec2(3.1, 1.7);
  float e = .012, c = ground(p);
  vec3 N = normalize(vec3((c - ground(p + vec2(e, 0))) / e, (c - ground(p + vec2(0, e))) / e, 1.9));
  vec3 L = normalize(vec3(cos(sun), sin(sun), .62));
  float d = clamp(dot(N, L), 0., 1.);
  vec3 col = mix(shade, body, smoothstep(.05, .62, d));
  col = mix(col, crest, smoothstep(.70, .99, d) * .85);
  float k = fbm(p * .55) * 9.; float line = abs(fract(k) - .5) / fwidth(k);
  col = mix(crest, col, .84 + .16 * smoothstep(.0, 1.3, line));
  float r = length(q * vec2(.8, 1.)) ;
  float lit = 1. - smoothstep(open - .35, open, r);
  float ring = exp(-pow((r - open + .1) * 14., 2.)) * step(open, 1.7);
  col = col * (.10 + .90 * lit) + crest * ring * .35;
  o = vec4(col * level + (h2(gl_FragCoord.xy + t) - .5) * .012, 1.);
}`;

const rgb = v => { const s = getComputedStyle(document.documentElement).getPropertyValue(v).trim().slice(1); return [0, 2, 4].map(i => parseInt(s.slice(i, i + 2), 16) / 255); };

export function startTerrain(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, powerPreference: 'low-power' });
  const state = { x: 0, y: 0, heading: 0, open: 0.25, level: 1, still: false, frames: 0 };
  if (!gl) { canvas.remove(); return state; }                     // no graphics chip: plain ground colour
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const prog = gl.createProgram();
  for (const [kind, src] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) {
    const s = gl.createShader(kind); gl.shaderSource(s, src); gl.compileShader(s);
    gl.attachShader(prog, s);
  }
  gl.bindAttribLocation(prog, 0, 'p'); gl.linkProgram(prog);
  // Compiling takes seconds the first time. Asking for the result too early would freeze the page, STOP
  // included, so wait beside it; until then the plain ground colour shows.
  const beside = gl.getExtension('KHR_parallel_shader_compile');
  const ready = () => {
    if (beside && !gl.getProgramParameter(prog, beside.COMPLETION_STATUS_KHR)) { setTimeout(ready, 60); return; }
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) { console.error(gl.getProgramInfoLog(prog)); canvas.remove(); return; }
    run();
  };
  const run = () => {
  gl.useProgram(prog);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const u = Object.fromEntries(['res', 'at', 't', 'sun', 'open', 'level', 'shade', 'body', 'crest'].map(k => [k, gl.getUniformLocation(prog, k)]));
  gl.uniform3fv(u.shade, rgb('--terrain-shade')); gl.uniform3fv(u.body, rgb('--terrain-body')); gl.uniform3fv(u.crest, rgb('--terrain-crest'));

  let ax = 0, ay = 0, sun = 2.3, open = 0.25, level = 1, last = 0, slow = 0, scale = 0.5, stillKey = '';
  const draw = now => {
    requestAnimationFrame(draw);
    if (document.hidden || now - last < 32) return;
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    const quiet = state.still || calm.matches;
    const w = Math.round(innerWidth * scale), h = Math.round(innerHeight * scale);
    if (quiet) {                                                 // one still picture, drawn again only when needed
      const key = `${w}x${h}|${state.level}|${state.open}`;
      if (key === stillKey) return;
      stillKey = key; ax = state.x; ay = state.y; open = state.open; level = state.level;
    }
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); }
    const ease = 1 - Math.exp(-dt * 2.2);
    ax += (state.x - ax) * ease; ay += (state.y - ay) * ease;
    const want = 2.3 + state.heading * Math.PI / 180 + Math.sin(now / 21000) * 0.35;
    sun += Math.atan2(Math.sin(want - sun), Math.cos(want - sun)) * ease * 0.6;
    open += (state.open - open) * (1 - Math.exp(-dt * 1.5)); level += (state.level - level) * ease;
    gl.uniform2f(u.res, w, h); gl.uniform2f(u.at, ax, ay); gl.uniform1f(u.t, quiet ? 0 : now / 1000);
    gl.uniform1f(u.sun, sun); gl.uniform1f(u.open, open); gl.uniform1f(u.level, level);
    const t0 = performance.now(); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.flush();
    state.frames++;
    slow = slow * 0.95 + (performance.now() - t0 > 24 || dt > 0.075 ? 0.05 : 0);   // weak graphics chip: fewer pixels
    if (slow > 0.6 && scale > 0.2) { scale = Math.max(0.2, scale - 0.1); slow = 0; }
  };
  requestAnimationFrame(draw);
  };
  setTimeout(ready, 60);
  return state;
}
