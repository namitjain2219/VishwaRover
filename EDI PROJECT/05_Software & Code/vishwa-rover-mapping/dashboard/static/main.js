// The page itself: shows what the server reports, sends what the person does.
import { startTerrain } from './terrain.js';
import { FlatMap, TRUST } from './flat.js';
import { SolidMap } from './solid.js';

const $ = (q, el = document) => el.querySelector(q), $$ = (q, el = document) => [...el.querySelectorAll(q)];
const icon = name => `<svg class="i" aria-hidden="true"><use href="#${name}"/></svg>`;
const clean = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const clock = t => new Date(t * 1000).toLocaleTimeString('en-GB');
const text = (el, s) => { if (el.textContent !== s) el.textContent = s; };
const html = (el, s) => { if (el._h !== s) { el._h = s; el.innerHTML = s; } };
const flag = (el, on) => { if (el.hidden === on) el.hidden = !on; };
// a reload stays the same tab; a duplicated tab copies this storage, so it must get a name of its own
if (performance.getEntriesByType('navigation')[0]?.type !== 'reload') { delete sessionStorage.tab; delete sessionStorage.entered; }
const tab = sessionStorage.tab ||= Math.random().toString(36).slice(2) + Date.now().toString(36);

const terrain = startTerrain($('#terrain'));
const flat = new FlatMap($('#flat')), solid = new SolidMap($('#solid'));
let ws = null, st = null, stAt = 0, hello = null, runs = [], view = 'live', painted = false, replay = null, zoom = null, wantStop = 0;

// ================================================================ connection
function connect() {
  ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onopen = () => ws.send(JSON.stringify({ id: tab }));
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.t === 'hello') onHello(m);
    else if (m.t === 'answer') { if (m.why) refuse(m.why); if (m.why && m.to === 'drive' && hold && hold.id === m.ref) endHold(false); if (['record', 'build'].includes(m.to)) loadRuns(); }
    else if (m.t === 'status') { st = m; stAt = performance.now(); ws.send(JSON.stringify({ t: 'alive', n: m.n })); onStatus(m); }
  };
  ws.onclose = () => { endHold(false); setTimeout(connect, 500); };
}
const say = m => { if (ws && ws.readyState === 1) { ws.send(JSON.stringify(m)); return true; } return false; };
const connected = () => ws && ws.readyState === 1 && performance.now() - stAt < 1500;

function onHello(m) {
  const first = !hello; hello = m;
  flag($('#simplate'), m.simulator); terrain.still = !m.live_background;
  if (first) { $('#speed').value = m.speed; $('#steps').value = m.record_steps; showSpeed(); }
  loadRuns();
}

// ================================================================ STOP: the button, the Space key, two ways to the server
function stop() {
  endHold(false); wantStop = performance.now();
  if (replay) closeReplay();
  const sent = say({ t: 'stop' });
  const second = () => fetch('/api/stop', { method: 'POST' }).catch(() => {});
  if (!sent) second(); else setTimeout(() => { if (!st?.rover.stop.on) second(); }, 250);
  document.body.classList.add('stopped');
}
$('#stop').addEventListener('pointerdown', e => { e.preventDefault(); stop(); });
$('#stop').addEventListener('click', e => { if (e.detail === 0) stop(); });          // Enter key
$('#release').addEventListener('click', () => { wantStop = 0; say({ t: 'unlock' }); });

// ================================================================ hold to drive
let hold = null;
const speed = () => +$('#speed').value;
function startHold(dir, by) {
  if (hold) endHold();
  if (replay) closeReplay();
  hold = { id: Math.random().toString(36).slice(2), dir, by };
  hold.timer = setInterval(beat, 90); beat();
  $$(`[data-dir="${dir}"]`).forEach(b => b.classList.add('held'));
}
function beat() {
  if (!hold) return;
  if (document.hidden || !document.hasFocus() || !connected()) { endHold(); return; }
  say({ t: 'drive', hold: hold.id, dir: hold.dir, speed: speed(), n: st.n });
}
function endHold(tell = true) {
  if (!hold) return;
  clearInterval(hold.timer); if (tell) say({ t: 'release', hold: hold.id });
  hold = null; $$('.held').forEach(b => b.classList.remove('held'));
}
$$('[data-dir]').forEach(b => {
  b.addEventListener('pointerdown', e => { if (e.button) return; b.setPointerCapture(e.pointerId); startHold(b.dataset.dir, 'pointer'); });
  for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(ev, () => { if (hold?.by === 'pointer') endHold(); });
  b.addEventListener('contextmenu', e => e.preventDefault());
});
addEventListener('blur', () => endHold()); addEventListener('pagehide', () => endHold());
document.addEventListener('visibilitychange', () => { if (document.hidden) endHold(); });

const KEYS = { KeyW: 'forward', KeyS: 'back', KeyA: 'left', KeyD: 'right', KeyJ: 'slide_left', KeyK: 'slide_right', ArrowUp: 'forward', ArrowDown: 'back', ArrowLeft: 'left', ArrowRight: 'right' };
addEventListener('keydown', e => {
  if (e.code === 'Space') { e.preventDefault(); e.stopImmediatePropagation(); if (!e.repeat) stop(); return; }     // everywhere, always
  if (e.code === 'Escape') { if (zoom !== null) setZoom(null); else if (!$('#bench').hidden) $('#simplate').click(); return; }
  const typing = e.target.matches('input[type=text], input[type=number], select') || (e.target.type === 'range' && e.code.startsWith('Arrow'));
  if (typing || e.ctrlKey || e.altKey || e.metaKey || !KEYS[e.code]) return;
  e.preventDefault(); if (!e.repeat) startHold(KEYS[e.code], e.code);
}, true);
addEventListener('keyup', e => { if (e.code === 'Space') e.preventDefault(); if (hold?.by === e.code) endHold(); }, true);
const showSpeed = () => text($('.speed output'), `${Math.round(speed() / 2.55)}%`);
$('#speed').addEventListener('input', showSpeed);
$('#speed').addEventListener('change', e => e.target.blur());

// ================================================================ the other buttons
$('#moves').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const input = $(`[name="${b.dataset.kind}"]`), v = Math.round(+input.value);
  if (!(v >= +input.min && v <= +input.max)) { refuse(`Choose a value from ${input.min} to ${input.max}.`); input.focus(); return; }
  if (replay) closeReplay(); say({ t: 'move', kind: b.dataset.kind, value: v * b.dataset.sign });
});
$('#arm').addEventListener('click', () => say({ t: 'arm', on: !st?.rover.rover?.armed }));
$('#explore').addEventListener('click', () => { const self = ['EXPLORE', 'HOME'].includes(st?.rover.rover?.mode); say({ t: self ? 'halt' : 'explore' }); });
$('#home').addEventListener('click', () => say({ t: 'home' }));
let sure = 0;
$('#sethome').addEventListener('click', () => {                        // two presses: it throws away the path home
  if (performance.now() < sure) { sure = 0; say({ t: 'set_home' }); } else sure = performance.now() + 4000;
});
$('#take').addEventListener('click', () => say({ t: 'control' }));
$('#record').addEventListener('click', () => {
  if (busy()) return say({ t: 'cancel_job' });
  const n = Math.round(+$('#steps').value); if (!(n >= 1 && n <= 60)) return refuse('Choose 1 to 60 moves.');
  say({ t: 'record', place: $('#place').value.trim() || 'room', steps: n });
});
$('#build').addEventListener('click', () => { if (busy()) say({ t: 'cancel_job' }); else if ($('#run').value) say({ t: 'build', run: $('#run').value }); });
$('#replay').addEventListener('click', () => replay ? closeReplay() : openReplay());
$('#simplate').addEventListener('click', () => { const b = $('#bench'); b.hidden = !b.hidden; $('#simplate').setAttribute('aria-expanded', !b.hidden); });
let benchAt = 0;                                                       // the server's answer needs a moment
$('#bench').addEventListener('change', e => { benchAt = performance.now(); say({ t: 'bench', name: e.target.name, on: e.target.checked }); e.target.blur(); });
let refuseTimer;
function refuse(why) { text($('#refusal'), why); flag($('#refusal'), true); clearTimeout(refuseTimer); refuseTimer = setTimeout(() => flag($('#refusal'), false), 4500); }
const busy = () => st?.job.state === 'running';

// ================================================================ status -> page
const PATH = { CLEAR: ['ok', 'good'], SLOW: ['warn', 'caution'], STOP: ['danger', 'danger'], FAULT: ['danger', 'danger'] };
function field(id, content, s = '') { const f = $(id); html($('dd', f), content); if (f.dataset.s !== s) f.dataset.s = s; }

function onStatus(m) {
  const link = m.rover, r = link.rover, sim = hello?.simulator;
  flat.addLive(m.fresh, m.path, m.seen); flat.rover = r; if (m.fresh) flat.dirty = true;
  if (r) { terrain.x = r.x; terrain.y = r.y; terrain.heading = r.heading; }

  // top bar
  const transport = { serial: 'USB', udp: 'Wi-Fi', simulator: 'Simulated' }[link.transport] || '';
  if (link.contact === 'OK') field('#f-contact', `${icon('ok')}${transport}, ${Math.round(link.rate_hz)}/s`, 'good');
  else field('#f-contact', `${icon(link.contact === 'LOST' ? 'danger' : 'wait')}${link.contact === 'LOST' ? 'LOST' : 'Connecting'}`, link.contact === 'LOST' ? 'caution' : '');
  if (!r) field('#f-wifi', 'No data');
  else if (r.rssi === null) field('#f-wifi', 'Not used (USB)');
  else { const n = r.rssi >= -55 ? 4 : r.rssi >= -67 ? 3 : r.rssi >= -78 ? 2 : 1; field('#f-wifi', `<span class="bars" aria-hidden="true">${[1, 2, 3, 4].map(i => `<i class="${i <= n ? 'on' : ''}"></i>`).join('')}</span>${['', 'Weak', 'Usable', 'Good', 'Strong'][n]}, ${r.rssi} dBm`, n === 1 ? 'caution' : ''); }
  field('#f-mode', r ? r.mode : 'No data', r && r.mode !== 'MANUAL' ? 'caution' : '');
  field('#f-path', r ? icon(PATH[r.state]?.[0] || 'info') + r.state : 'No data', r ? PATH[r.state]?.[1] : '');
  const count = r && r.armed && r.auto_in_s >= 0 ? Math.ceil(r.auto_in_s) : null;
  field('#f-auto', !r ? 'No data' : r.armed ? `${icon('warn')}ARMED${count !== null ? `, ${count} s` : ''}` : 'Disarmed', r?.armed ? 'caution' : '');

  // alerts over the map
  const s = link.stop; if (s.on) wantStop = 0;
  const stopped = s.on || (wantStop && performance.now() - wantStop < 1500); document.body.classList.toggle('stopped', !!stopped);
  text($('#stop span'), stopped ? 'STOPPED' : 'STOP'); flag($('#stop small'), !stopped);
  flag($('#al-stop'), !!stopped);
  text($('#al-stop p'), s.confirmed ? 'The rover confirms it. Driving stays blocked until you press Release.' : link.contact === 'OK' ? 'Sent. Waiting for the rover to confirm.' : 'Not confirmed: no contact with the rover. It is sent again until the rover answers.');
  $('#release').disabled = link.contact !== 'OK' || link.control !== 'mine';
  const lost = link.contact === 'LOST' || (link.contact === 'CONNECTING' && !document.body.classList.contains('booting'));
  flag($('#al-lost'), lost); $('#map').classList.toggle('dead', link.contact === 'LOST');
  if (lost) {
    text($('#al-lost strong'), link.contact === 'LOST' ? `No contact with the rover for ${Math.round(link.silent_s)} s` : 'The rover has not answered yet');
    const p = link.last_position;
    text($('#al-lost p'), (link.link_error || 'Trying again by itself.') + (p ? ` Last known position: x ${p[0].toFixed(2)} m, y ${p[1].toFixed(2)} m.` : link.link_error ? '' : ' Is it switched on, and on the same Wi-Fi?'));
  }
  const self = r && ['EXPLORE', 'HOME'].includes(r.mode), soon = count !== null && count <= 10;
  flag($('#al-auto'), !stopped && !lost && !!(self || soon || r?.need_help));
  if (r?.need_help) { text($('#al-auto strong'), 'The rover needs help'); text($('#al-auto p'), 'It parked because it could not go on by itself. Drive it by hand.'); }
  else if (self) { text($('#al-auto strong'), r.mode === 'EXPLORE' ? 'The rover is exploring by itself' : 'The rover is driving itself home'); text($('#al-auto p'), r.mode === 'EXPLORE' ? `${r.explorer || 'starting'}. Any drive button takes over.` : 'Any drive button takes over.'); }
  else if (soon) { text($('#al-auto strong'), `The rover starts by itself in ${count} s`); text($('#al-auto p'), 'Drive, or disarm, to stay in control.'); }
  flag($('#al-ctrl'), link.control !== 'mine' && !lost);   // also while stopped: Release needs control
  text($('#al-ctrl p'), link.control === 'other' ? 'Another browser tab has control. STOP works here too.' : 'This page paused, so the rover was stopped and disarmed. Take control to go on.');

  numbers(r);

  // dock
  const free = link.control === 'mine' && link.contact === 'OK' && !stopped, jobOn = m.job.state === 'running', rec = jobOn && m.job.kind === 'record';
  $$('[data-dir], #moves button, #home').forEach(b => { b.disabled = !free || rec; });
  $('#explore').disabled = !free || rec; text($('#explore'), self ? 'Stop that' : 'Explore now');
  $('#arm').disabled = r?.armed ? false : !free || rec; text($('#arm'), r?.armed ? 'Disarm' : 'Arm autonomy');
  $('#sethome').disabled = !free || rec || !!r?.moving; text($('#sethome'), performance.now() < sure ? 'Press again to set home' : 'Set home here');
  $('#auto').classList.toggle('armed', !!r?.armed); text($('#auto header span'), r?.armed ? 'can move by itself' : 'off at every start');
  text($('#auto > p'), r?.armed ? (count !== null ? `Starts exploring in ${count} s. If the link drops, it drives home.` : 'If the link drops, it drives home by itself.') : 'When armed, it explores 15 s after your last command.');

  // jobs
  const j = m.job, share = j.total ? j.done / j.total : 0, bar = $('.progress');
  $('i', bar).style.transform = `scaleX(${j.kind ? share : 0})`; bar.setAttribute('aria-valuenow', Math.round(share * 100));
  text($('#jobcount'), j.kind ? `${j.kind === 'record' ? 'photo pair' : 'photo'} ${j.done} of ${j.total}` : '');
  const note = $('#jobtext'); text(note, j.text || 'A run is a series of photo pairs. The map is built afterwards, not while driving.'); note.className = 'jobtext ' + (j.state === 'running' ? '' : j.state);
  text($('#record'), rec ? 'Cancel' : 'Record run'); $('#record').disabled = rec ? false : !free || jobOn;
  text($('#build'), jobOn && !rec ? 'Cancel' : 'Build map'); const chosen = runs.find(x => x.name === $('#run').value);
  $('#build').disabled = jobOn ? rec : !chosen || !chosen.has_photos || link.control !== 'mine';
  $('#replay').disabled = !replay && !chosen?.has_photos;
  if (jobWas !== `${j.kind}${j.state}${j.run}`) { const before = jobWas; jobWas = `${j.kind}${j.state}${j.run}`; if (before !== null) jobChanged(j); }

  // cameras and depth
  if (!replay) ['left', 'right'].forEach((side, i) => camera(i, m.cameras[side])); depthPanel(m.depth);
  const g = m.cameras.gap_ms;
  if (!replay) html($('#gap'), g === null ? 'Time between left and right picture: needs both cameras live' : `Left and right picture are <b>${g} ms</b> apart${sim ? '' : m.cameras.gap_measured ? '' : ' (estimate: camera delay not measured yet)'}`);
  if (m.bench && performance.now() - benchAt > 700) $$('#bench input').forEach(b => { b.checked = m.bench[b.name]; });
  m.events.forEach(event); legend();
  if (replay && (self || rec)) closeReplay();
  if (document.body.classList.contains('booting')) boot(m);
}
function numbers(r) {
  const a = $('#n-ahead'), unit = $('.ahead span');
  const big = r && r.state !== 'FAULT' && r.distance_cm >= 0 && r.distance_cm < 400;
  text(a, big ? r.distance_cm.toFixed(0) : !r ? 'No data' : r.state === 'FAULT' ? 'Sensor fault' : r.distance_cm < 0 ? 'No reading yet' : 'Nothing within 4 m');
  a.classList.toggle('text', !big); text(unit, big ? 'cm' : '');
  $('.gauge i').style.transform = `scaleX(${big ? Math.min(1, r.distance_cm / 200) : r && r.distance_cm >= 400 ? 1 : 0})`;
  const put = (id, v, why = 'No data') => { const el = $(id); text(el, v ?? why); el.classList.toggle('none', v == null); };
  put('#n-heading', r && `${Math.abs(r.heading).toFixed(0)}°${r.heading > 0.5 ? ' left' : r.heading < -0.5 ? ' right' : ''}`);
  put('#n-pos', r && `x ${r.x.toFixed(2)}, y ${r.y.toFixed(2)} m`);
  put('#n-home', r && `${r.home_m.toFixed(2)} m`);
  put('#n-tilt', r && r.tilt_ok ? `${Math.max(Math.abs(r.roll), Math.abs(r.pitch)).toFixed(0)}°` : null, r ? 'Sensor not found' : 'No data');
  put('#n-batt', r && r.battery_v !== null ? `${r.battery_v.toFixed(1)} V${r.battery_low ? ', low' : ''}` : null, r ? 'Not fitted' : 'No data');
  const checks = [['Wheels', r?.stuck, 'Stuck', 'bad'], ['Level', r?.tilt_alarm, 'Too steep', 'bad'], ['Last move', r?.move_failed, 'Move failed', 'warn'], ['No help needed', r?.need_help, 'Needs help', 'bad']];
  html($('#checks'), checks.map(([good, on, bad, kind], i) => !r || (i === 1 && !r.tilt_ok) ? `<li class="na">${icon('info')}${['Stuck', 'Tilt', 'Last move', 'Help'][i]}: no data</li>` : on ? `<li class="${kind}">${icon('danger')}${bad}</li>` : `<li>${icon('ok')}${good}${i < 3 ? ' OK' : ''}</li>`).join(''));
}
let jobWas = null;
async function jobChanged(j) {
  await loadRuns(j.run && (j.kind === 'record' || j.state === 'done') ? j.run : null);
  if (j.kind === 'record' && j.state === 'running') show('live');
  if (j.kind === 'build' && j.state === 'done') { floorOf = null; shapeOf = ''; show('plan'); }
}
const LEVEL = { ok: 'ok', warn: 'warn', danger: 'danger', info: 'info' };
function event(e) {
  const li = document.createElement('li'); li.className = e.level;
  li.innerHTML = `<time>${clock(e.t)}</time>${icon(LEVEL[e.level] || 'info')}<span>${clean(e.text)}</span>`;
  const ol = $('#events'); ol.prepend(li); while (ol.children.length > 150) ol.lastChild.remove();
}
setInterval(() => { const gone = !connected() && hello; flag($('#al-gone'), !!gone); if (gone) { endHold(false); flat.rover = null; $$('[data-dir], #moves button, #home, #explore, #arm, #sethome, #record, #build').forEach(b => { b.disabled = true; }); for (const id of ['contact', 'wifi', 'mode', 'path', 'auto']) field(`#f-${id}`, 'No data');
  // nothing on the page may look current any more
  const none = { state: 'OFFLINE', fps: 0, why: 'The dashboard program is not answering', last: null };
  if (!replay) { camera(0, none); camera(1, none); html($('#gap'), 'Time between left and right picture: no data'); } depthPanel({ status: 'WAIT', note: 'The dashboard program is not answering', max_m: 0 }); numbers(null);
} }, 300);

// ================================================================ pictures
const cams = $$('.cam').map(el => ({ el, c: $('canvas', el), g: $('canvas', el).getContext('2d'), plate: $('.plate', el), drawn: 0 }));
let pics;
function pictures() {
  pics = new WebSocket(`ws://${location.host}/ws/pictures`); pics.binaryType = 'arraybuffer';
  pics.onopen = () => { pics.send(JSON.stringify({ depth: true, large: zoom === null ? null : ['left', 'right'][zoom] })); };
  pics.onmessage = async e => {
    const ch = new DataView(e.data).getUint8(0);
    try {
      const img = await createImageBitmap(new Blob([new Uint8Array(e.data, 24)], { type: 'image/jpeg' }));
      // a picture still on its way when the camera dropped must not come back
      const live = ch > 1 || (!replay && connected() && st.cameras[['left', 'right'][ch]].state === 'LIVE');
      if (live) paint(ch, img); img.close();
    } catch { /* a damaged picture is skipped */ }
    if (pics.readyState === 1) pics.send(JSON.stringify({ drawn: ch }));       // only now may the next one come
  };
  pics.onclose = () => setTimeout(pictures, 700);
}
function paint(ch, img) {
  const k = cams[ch]; if (k.c.width !== img.width || k.c.height !== img.height) { k.c.width = img.width; k.c.height = img.height; }
  k.g.drawImage(img, 0, 0); k.drawn = performance.now();
  if (zoom === ch) { const z = $('#zoom canvas'); if (z.width !== img.width || z.height !== img.height) { z.width = img.width; z.height = img.height; } z.getContext('2d').drawImage(img, 0, 0); }
}
function plate(k, title, why) { if (title) html(k.plate, `<strong>${clean(title)}</strong>${why ? `<span>${clean(why)}</span>` : ''}`); if (k.plate.hidden === !!title) { flag(k.plate, !!title); if (title) k.g.clearRect(0, 0, k.c.width, k.c.height); } }
function camera(i, c) {
  const k = cams[i], b = $('b', k.el), late = c.state === 'LIVE' && performance.now() - k.drawn > 1500, state = late ? 'RECONNECTING' : c.state;
  html(b, state === 'LIVE' ? `${icon('ok')}LIVE` : state === 'OFFLINE' ? `${icon('danger')}OFFLINE` : `${icon('wait')}RECONNECTING`); b.className = { LIVE: 'live', OFFLINE: 'off' }[state] || 'wait';
  text($('.fps', k.el), state === 'LIVE' ? `${c.fps.toFixed(0)} fps` : '');
  plate(k, state === 'LIVE' ? '' : state, (late ? 'Waiting for the next picture' : c.why) + (c.last && state !== 'LIVE' ? `. Last picture ${clock(c.last)}` : ''));
  if (zoom === i && state !== 'LIVE') { const z = $('#zoom canvas'); z.getContext('2d').clearRect(0, 0, z.width, z.height); text($('#zoom h2'), `${['Left', 'Right'][i]} camera, ${state}`); }
  else if (zoom === i) text($('#zoom h2'), `${['Left', 'Right'][i]} camera, live`);
}
function depthPanel(d) {
  const k = cams[2], late = performance.now() - k.drawn > 3000;
  const [t, w] = d.status === 'UNCALIBRATED' ? ['Calibration needed', 'Take the calibration photos once (start menu). Everything else works without it.'] : d.status === 'ERROR' ? ['Depth not possible', d.note] : d.status !== 'OK' || late ? ['Waiting', d.note || 'Starting'] : ['', ''];
  plate(k, t, w); html($('#depthnote'), t ? '' : `<b>${Math.round(d.valid * 100)}%</b> of the picture measured. Black means unknown.`); $('.scale', k.el).title = `Nearest is red, ${d.max_m} m is dark blue, black is unknown`;
}
function setZoom(i) {
  zoom = i; flag($('#zoom'), i !== null); if (i !== null) $('#zoom canvas').getContext('2d').clearRect(0, 0, 9999, 9999);
  if (pics?.readyState === 1) pics.send(JSON.stringify({ large: i === null ? null : ['left', 'right'][i] }));
  if (replay && i !== null) showPhotos(true);
}
cams.slice(0, 2).forEach((k, i) => $('.eye', k.el).addEventListener('click', () => setZoom(zoom === i ? null : i)));
$('#zoom button').addEventListener('click', () => setZoom(null));

// ================================================================ saved runs and the map area
const get = async (url, kind = 'json') => { const r = await fetch(url); if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || 'The dashboard program did not answer.'); return r[kind](); };
const when = t => new Date(t * 1000).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
async function loadRuns(pick) {
  try { runs = await get('/api/runs'); } catch { return; }
  const sel = $('#run'), old = pick || sel.value || (runs.find(r => r.has_map) || runs[0])?.name;
  sel.innerHTML = runs.length ? runs.map(r => `<option value="${r.name}">${clean(r.place)}, ${when(r.when)}, ${r.photos ?? 0} photos${r.has_map ? ', map ready' : ''}</option>`).join('') : '<option value="">No saved runs yet</option>';
  if (runs.some(r => r.name === old)) sel.value = old;
  if (view !== 'live') show(view);
}
$('#run').addEventListener('change', e => { e.target.blur(); if (replay) { closeReplay(); openReplay(); } else show(view === 'live' ? 'plan' : view); });

let floorOf = null, shapeOf = '';
$$('[data-view]').forEach(b => b.addEventListener('click', () => { if (replay) closeReplay(); show(b.dataset.view); }));
async function show(v) {
  view = v; $$('[data-view]').forEach(b => b.setAttribute('aria-selected', b.dataset.view === v));
  const run = runs.find(r => r.name === $('#run').value), needs = v !== 'live', has = !!run?.has_map;
  flag($('#flat'), v !== 'solid'); flag($('#solid'), v === 'solid'); flag($('#cut'), v === 'solid' && has); flag($('#paint'), v === 'solid' && has);
  flag($('#measure'), (v === 'plan' || v === 'trust') && has); if (!needs || v === 'solid') measuring(false);
  flag($('#trust'), v === 'trust' && has); terrain.level = v === 'solid' ? 0.4 : v === 'live' ? 0.62 : 0.55;
  flat.show(v); empty();
  if (!needs) return;
  if (!run) return empty('No saved run yet', 'Record a run first: the rover drives, stops and takes photo pairs. The map is built from them afterwards.');
  if (!has) { flat.setFloor(null); solid.clear(); floorOf = null; shapeOf = ''; return empty(`No map of ${run.place} yet`, run.can_build ? `Its ${run.photos} photo pairs are ready. Building takes roughly ${Math.max(5, Math.round(run.photos * 1.8))} s.` : `${run.why_not}. This run can be replayed, but not built into a map.`, run.can_build && 'Build this map'); }
  try {
    if (v === 'solid') {
      const kind = painted ? 'trust' : 'mesh', key = run.name + kind; if (shapeOf !== key) { if (!solid.gl) return empty('No 3D here', 'This browser has no graphics support switched on.'); empty('Loading the 3D map', ''); const data = await get(`/api/runs/${run.name}/shape/${kind}`, 'arrayBuffer'); const again = shapeOf.startsWith(run.name); solid.load(data, !again); shapeOf = key; if (view === 'solid') empty(); }
    } else if (floorOf !== run.name) { const f = await get(`/api/runs/${run.name}/floor`); floorOf = run.name; flat.setFloor(f); trustList(f); }
    flat.showRover = !!flat.floor?.same_zero;
  } catch (err) { floorOf = null; empty('This map can not be shown', err.message); }
  legend();
}
function empty(title, why, button) {
  const e = $('#empty'); flag(e, !!title); if (!title) return;
  e.innerHTML = `<strong>${clean(title)}</strong><p>${clean(why)}</p>${button ? `<button type="button">${button}</button>` : ''}`;
  $('button', e)?.addEventListener('click', () => $('#build').click());
}
function trustList(f) {
  const cls = { accept: 'acc', downweight: 'dow', reject: 'rej' }, ic = { accept: 'ok', downweight: 'warn', reject: 'danger' };
  $('#trust .counts').innerHTML = Object.entries(TRUST).map(([k, [, name]]) => `<div><dt>${name}</dt><dd class="${cls[k]}">${icon(ic[k])}${f.counts[k]}</dd></div>`).join('');
  $('#trust ol').innerHTML = f.frames.map((p, i) => ({ p, i })).sort((a, b) => ['reject', 'downweight', 'accept'].indexOf(a.p.decision) - ['reject', 'downweight', 'accept'].indexOf(b.p.decision) || a.i - b.i)
    .map(({ p, i }) => { const why = p.reasons || (p.decision === 'accept' ? '' : p.weak.join(', ')); return `<li><button type="button" data-i="${i}" aria-pressed="false"><span class="${cls[p.decision]}">${icon(ic[p.decision])}</span><b>Photo ${p.idx + 1}</b><span>${Math.round((p.score ?? 0) * 100)}%</span>${why ? `<em>${clean(why[0].toUpperCase() + why.slice(1))}</em>` : ''}</button></li>`; }).join('');
}
const pickPhoto = i => { flat.pick = flat.pick === i ? -1 : i; flat.dirty = true; $$('#trust li button').forEach(b => { const on = +b.dataset.i === flat.pick; b.setAttribute('aria-pressed', on); if (on) b.scrollIntoView({ block: 'nearest' }); }); };
$('#trust ol').addEventListener('click', e => { const b = e.target.closest('button'); if (b) pickPhoto(+b.dataset.i); });
flat.onPick = pickPhoto;
function measuring(on) { flat.measuring = on; flat.tape = []; flat.dirty = true; $('#measure').setAttribute('aria-pressed', on); $('#flat').classList.toggle('measuring', on); }
$('#measure').addEventListener('click', () => { measuring(!flat.measuring); legend(); });
flat.onTape = () => legend();
$('#fit').addEventListener('click', () => view === 'solid' ? solid.fit() : flat.fit());
$('#paint').addEventListener('click', () => { painted = !painted; $('#paint').setAttribute('aria-pressed', painted); show('solid'); });
$('#cut input').addEventListener('input', e => { solid.cut = +e.target.value; solid.dirty = true; text($('#cut output'), `${solid.cut.toFixed(1)} m`); });
$('#cut input').addEventListener('change', e => e.target.blur());

function legend() {
  const el = $('#legend'), run = runs.find(r => r.name === $('#run').value), f = flat.floor;
  const key = (c, t) => `<span><i class="${c}"></i>${t}</span>`;
  let title, sub, keys = '';
  if (view === 'live') { title = 'Where the rover is now'; sub = 'Position is an estimate from wheels and gyro'; keys = key('lit', 'Front sensor saw free floor') + key('block', 'Sensor echo') + key('dark', 'Not looked at yet') + key('way', 'Path driven'); }
  else {
    title = run ? `${run.place}, ${when(run.when)}` : 'No run chosen'; sub = run?.has_map ? `Not live, built after the run${run.simulated ? ' in the simulator' : ''}` : '';
    if (run?.has_map && f && view !== 'solid') keys = flat.measuring ? `<span>${flat.tape.length === 1 ? 'Click the second point' : flat.tape.length === 2 ? 'Click again for a new measurement' : 'Click the first point'}. The plan is drawn in ${Math.round(f.cell * 100)} cm squares, so expect a few cm of error.</span>` : key('lit', `Free, ${f.floor.free_m2 ?? '?'} m²`) + key('block', `Blocked, ${f.floor.blocked_m2 ?? '?'} m²`) + key('dark', 'Unknown') + key('way', 'Path');
    if (view === 'solid' && run?.has_map) keys = painted ? `<span class="acc">${icon('ok')}Accepted</span><span class="dow">${icon('warn')}Less trusted</span><span class="rej">${icon('danger')}Rejected</span>` : '<span>Drag to turn, wheel to come closer, right-drag to shift</span>';
  }
  if (replay) { title = `Replay: ${replay.title}`; sub = 'Recorded, not live'; }
  html($('#which'), `<b>${clean(title)}</b>${clean(sub)}`); html(el, keys); flag(el, !!keys);
}

// ================================================================ replay
async function openReplay() {
  const run = runs.find(r => r.name === $('#run').value); if (!run) return refuse('Choose a saved run first.');
  try {
    const d = await get(`/api/runs/${run.name}/replay`);
    replay = { ...d, title: `${run.place}, ${when(run.when)}`, at: d.t0, i: 0, ti: 0, playing: false, shown: -1, w: 0 };
  } catch (e) { return refuse(e.message); }
  if (run.has_map) { if (floorOf !== run.name) { try { const f = await get(`/api/runs/${run.name}/floor`); floorOf = run.name; flat.setFloor(f); trustList(f); } catch { /* replay works without the plan */ } } flat.withFloor = floorOf === run.name; } else flat.withFloor = false;
  document.body.classList.add('replaying'); flat.replay = replay; flat.free = false;
  flag($('#flat'), true); flag($('#solid'), false); flag($('#trust'), false); flag($('#cut'), false); flag($('#paint'), false); flag($('#measure'), false); measuring(false); empty();
  flag($('#replaybar'), true); text($('#replay'), 'Close replay'); html($('#gap'), 'These are saved photos from the recording, not the live cameras');
  cams.slice(0, 2).forEach(k => { html($('b', k.el), 'REPLAY'); $('b', k.el).className = 'rep'; text($('.fps', k.el), ''); plate(k, ''); });
  if (zoom !== null) text($('#zoom h2'), 'Saved photo'); seek(replay.t0); play(true); legend();
}
function closeReplay() {
  if (!replay) return; replay = null; flat.replay = null; document.body.classList.remove('replaying');
  flag($('#replaybar'), false); text($('#replay'), 'Replay'); cams.slice(0, 2).forEach(k => { k.drawn = 0; k.g.clearRect(0, 0, k.c.width, k.c.height); });
  if (st) ['left', 'right'].forEach((side, i) => camera(i, st.cameras[side])); show(view); legend();
}
function seek(t) {
  const r = replay; r.at = Math.min(r.t1, Math.max(r.t0, t));
  let i = 0; while (i + 1 < r.frames.length && r.frames[i + 1].t <= r.at) i++; r.i = i;
  let k = 0; if (r.track.length) { let hi = r.track.length - 1; while (k < hi) { const mid = (k + hi + 1) >> 1; if (r.track[mid][0] <= r.at) k = mid; else hi = mid - 1; } } r.ti = k;
  const f = r.frames[i], q = r.track[k]; r.pose = q ? { x: q[1], y: q[2], h: q[3], cm: q[4], state: q[5] } : { x: f.x, y: f.y, h: f.h, cm: f.cm, state: f.state };
  $('#r-pos').value = r.t1 > r.t0 ? (r.at - r.t0) / (r.t1 - r.t0) * 1000 : 0; text($('#r-time'), `${(r.at - r.t0).toFixed(0)} of ${(r.t1 - r.t0).toFixed(0)} s, photo ${i + 1} of ${r.frames.length}`);
  const said = r.events.filter(e => e.t <= r.at + 0.05).pop();
  text($('#r-text'), said ? said.text : `Photo ${i + 1}${f.command ? ` after ${f.command.startsWith('T') ? 'a turn of' : 'a move of'} ${f.command.slice(2)}${f.command.startsWith('T') ? '°' : ' cm'}` : ' at the start'}, ${f.cm ?? 'no'} cm ahead`);
  flat.dirty = true; showPhotos();
}
async function showPhotos(force) {
  const r = replay; if (!r || (r.shown === r.i && !force)) return; const i = r.shown = r.i, f = r.frames[i];
  await Promise.all(['left', 'right'].map(async (side, ch) => {
    try { const img = await createImageBitmap(await get(`/api/runs/${r.name}/photo/${side}/${f.idx}?w=${zoom === ch ? 1280 : 640}`, 'blob')); if (replay === r && r.i === i) { plate(cams[ch], ''); paint(ch, img); } img.close(); }
    catch { if (replay === r) plate(cams[ch], 'Photo missing', ''); }
  }));
}
function play(on) { if (!replay) return; replay.playing = on; replay.tick = performance.now(); text($('#r-play'), on ? 'Pause' : 'Play'); }
$('#r-play').addEventListener('click', () => { if (!replay.playing && replay.at >= replay.t1) seek(replay.t0); play(!replay.playing); });
$('#r-pos').addEventListener('input', e => { play(false); seek(replay.t0 + e.target.value / 1000 * (replay.t1 - replay.t0)); });
$('#r-close').addEventListener('click', closeReplay);
setInterval(() => { if (!replay?.playing) return; const n = performance.now(), dt = (n - replay.tick) / 1000 * $('#r-speed').value; replay.tick = n; seek(replay.at + dt); if (replay.at >= replay.t1) play(false); }, 60);

// ================================================================ loading screen: real checks, not a pretend bar
const bootStart = performance.now(); let bootReady = 0;
function boot(m) {
  const link = m?.rover, c = m?.cameras, item = (state, name, why) => `<li class="${state}">${icon({ ok: 'ok', bad: 'warn', '': 'wait' }[state])}${name}<span>${clean(why)}</span></li>`;
  const cam = (s, n) => !c ? item('', n, 'Waiting for the program') : c[s].state === 'LIVE' ? item('ok', n, `Live, ${c[s].size?.join(' x ')}`) : item(c[s].state === 'OFFLINE' ? 'bad' : '', n, c[s].state === 'OFFLINE' ? c[s].why : 'Looking for the phone');
  html($('#bootlist'), (m ? item('ok', 'Dashboard program', hello?.simulator ? 'Simulator: no real rover, no real phones' : 'Running on this laptop') : item('', 'Dashboard program', 'Connecting')) +
    (!link ? item('', 'Rover', 'Waiting for the program') : link.contact === 'OK' ? item('ok', 'Rover', `Answering, ${Math.round(link.rate_hz)} messages a second`) : item(link.link_error ? 'bad' : '', 'Rover', link.link_error || 'Calling the rover')) + cam('left', 'Left camera') + cam('right', 'Right camera'));
  const good = m ? 1 + (link.contact === 'OK') + (c.left.state === 'LIVE') + (c.right.state === 'LIVE') : 0; terrain.open = 0.35 + good * 0.24;
  const age = performance.now() - bootStart; if (good === 4 && !bootReady) bootReady = age;
  if ((bootReady && age > Math.max(3200, bootReady + 900)) || age > 14000) enter();
}
function enter() { if (!document.body.classList.contains('booting')) return; document.body.classList.remove('booting'); terrain.open = 2.4; $('#boot').classList.add('leaving'); setTimeout(() => $('#boot').remove(), 600); sessionStorage.entered = '1'; show(view); }
$('#enter').addEventListener('click', enter);
if (sessionStorage.entered) enter(); else boot(null);

connect(); pictures(); legend();
