// City sounds, all synthesised here: birds, crickets, water, market chatter, engines, air taxis, bells and coins.
const TAU = Math.PI * 2, rnd = (a, b) => a + Math.random() * (b - a);
let ctx = null, out = null, loops = {}, voices = [], nextBird = 0, nextWhale = 0;
export const sound = { on: true, get ctx() { return ctx; }, levels: {} };

function buffer(sec, rate, fill) { const b = ctx.createBuffer(1, Math.round(sec * rate), rate), d = b.getChannelData(0); fill(d, rate); return b; }
/** Join the end to the start so the loop has no click. */
function seam(d, n) { const L = d.length - n; for (let i = 0; i < n; i++) { const k = i / n; d[i] = d[i] * k + d[L + i] * (1 - k); } return L; }
function loop(name, buf, len, filter) {
  const s = ctx.createBufferSource(), g = ctx.createGain(); let node = s;
  s.buffer = buf; s.loop = true; s.loopEnd = len / buf.sampleRate;
  if (filter) { const f = ctx.createBiquadFilter(); Object.assign(f, { type: filter[0] }); f.frequency.value = filter[1]; f.Q.value = filter[2]; node.connect(f); node = f; }
  g.gain.value = 0; node.connect(g).connect(out); s.start(0, Math.random() * s.loopEnd);
  return loops[name] = g;
}
/** Many people talking at once: buzzing voices through moving vowel filters, syllable by syllable. */
function chatter(d, rate) {
  const vowels = [[730, 1090], [270, 2290], [300, 870], [530, 1840], [570, 840], [440, 1020]];
  for (let v = 0; v < 16; v++) {
    const f0 = v % 2 ? rnd(95, 145) : rnd(175, 250), vol = rnd(.35, 1);
    let i = Math.floor(rnd(0, rate)), ph = 0;
    while (i < d.length) {
      const words = Math.floor(rnd(4, 14));
      for (let w = 0; w < words && i < d.length; w++) {
        const n = Math.floor(rnd(.09, .24) * rate), [a, b] = vowels[Math.floor(rnd(0, 6))], tone = rnd(-.18, .22), f = f0 * rnd(.9, 1.2);
        const ra = .965, rb = .955, ca = 2 * ra * Math.cos(TAU * a / rate), cb = 2 * rb * Math.cos(TAU * b / rate); let a1 = 0, a2 = 0, b1 = 0, b2 = 0;
        for (let k = 0; k < n && i < d.length; k++, i++) {
          const e = Math.sin(Math.PI * k / n) ** .7; ph += f * (1 + tone * k / n) / rate; if (ph > 1) ph -= 1;
          const src = (ph < .1 ? 1 : -.11) + (k < n * .15 ? rnd(-.5, .5) : 0);
          const x = src + ca * a1 - ra * ra * a2; a2 = a1; a1 = x; const y = src + cb * b1 - rb * rb * b2; b2 = b1; b1 = y;
          d[i] += (x + y * .6) * e * vol * .012;
        }
        i += Math.floor(rnd(.01, .06) * rate);
      }
      i += Math.floor(rnd(.3, 2.2) * rate);
    }
  }
}
function panner(ref = 5) { const p = ctx.createPanner(); Object.assign(p, { panningModel: 'equalpower', distanceModel: 'inverse', refDistance: ref, rolloffFactor: 1.5, maxDistance: 300 }); return p; }
const put = (p, x, y, z) => { const t = ctx.currentTime; if (p.positionX) { p.positionX.setTargetAtTime(x, t, .06); p.positionY.setTargetAtTime(y, t, .06); p.positionZ.setTargetAtTime(z, t, .06); } else p.setPosition(x, y, z); };
function motor(kind) {
  const g = ctx.createGain(), p = panner(kind === 'drone' ? 12 : 5), f = ctx.createBiquadFilter(), osc = [];
  f.type = 'lowpass'; f.frequency.value = kind === 'drone' ? 1500 : 520; f.Q.value = .8; g.gain.value = 0;
  for (const [type, ratio, vol] of kind === 'drone' ? [['sawtooth', 1, .22], ['sawtooth', 1.013, .22], ['triangle', 2.02, .3], ['sawtooth', .991, .22]] : [['sawtooth', 1, .5], ['square', .5, .32], ['sawtooth', 1.51, .12]]) {
    const o = ctx.createOscillator(), v = ctx.createGain(); o.type = type; v.gain.value = vol; o.connect(v).connect(f); o.start(); osc.push([o, ratio]);
  }
  f.connect(g).connect(p).connect(out);
  return { kind, g, p, f, osc };
}
/** Must be called from a click: browsers keep a page silent until then. */
export function startSound() {
  if (ctx) { if (sound.on) ctx.resume(); return; }
  const AC = window.AudioContext || window.webkitAudioContext; if (!AC) return;
  ctx = new AC(); out = ctx.createGain(); out.gain.value = 0;
  const c = ctx.createDynamicsCompressor(); out.connect(c).connect(ctx.destination);
  const noise = (sec, k) => { let len; const b = buffer(sec, 24000, d => { let y = 0; for (let i = 0; i < d.length; i++) { y += (rnd(-1, 1) - y) * k; d[i] = y / Math.sqrt(k); } len = seam(d, 6000); }); return [b, len]; };
  const [soft, n1] = noise(5, .08), [fizz, n2] = noise(4, .7);
  loop('wind', soft, n1, ['lowpass', 420, .3]);
  // lapping water: slow swells plus small bubbles that rise in pitch
  let nw; const lap = buffer(9, 24000, (d, r) => {
    let y = 0; for (let i = 0; i < d.length; i++) { const t = i / r; y += (rnd(-1, 1) - y) * .22; d[i] = y * (.16 + .22 * Math.max(0, Math.sin(t * 2.1) * Math.sin(t * .77 + 1))); }
    for (let b = 0; b < 150; b++) { const a = Math.floor(rnd(0, d.length - 3000)), f = rnd(380, 1300), v = rnd(.02, .11), n = Math.floor(rnd(500, 2200)); let ph = 0; for (let i = 0; i < n; i++) { ph += f * (1 + .7 * i / n) / r; d[a + i] += Math.sin(TAU * ph) * v * Math.sin(Math.PI * i / n) * (1 - i / n); } }
    nw = seam(d, 6000);
  });
  loop('water', lap, nw); loop('fall', fizz, n2, ['bandpass', 1500, .4]);
  let nc; const talk = buffer(14, 16000, (d, r) => { chatter(d, r); nc = seam(d, 6000); });
  loop('crowd', talk, nc, ['lowpass', 2300, .3]);
  let nk; const cr = buffer(4, 24000, (d, r) => { for (const [f, rate, v, off] of [[4300, 2.1, .10, 0], [4750, 1.7, .07, .3], [3900, 2.6, .05, .1]]) for (let i = 0; i < d.length; i++) { const t = i / r, c = (t * rate + off) % 1; if (c < .38) d[i] += Math.sin(TAU * f * t) * v * Math.max(0, Math.sin(TAU * 32 * t)) * Math.sin(Math.PI * c / .38); } nk = seam(d, 2400); });
  loop('crickets', cr, nk);
  voices = ['car', 'car', 'car', 'drone', 'drone'].map(motor);
  document.addEventListener('visibilitychange', () => document.hidden ? ctx.suspend() : sound.on && ctx.resume());
  setSound(sound.on);
}
export function setSound(on) { sound.on = on; if (!ctx) return; if (on) ctx.resume(); out.gain.setTargetAtTime(on ? .8 : 0, ctx.currentTime, .15); }
function tone(f, t, dur, vol, type = 'sine', to = out, f2 = f) { const o = ctx.createOscillator(), g = ctx.createGain(); o.type = type; o.frequency.setValueAtTime(f, t); if (f2 !== f) o.frequency.exponentialRampToValueAtTime(f2, t + dur); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + Math.min(.012, dur / 3)); g.gain.exponentialRampToValueAtTime(.0004, t + dur); o.connect(g).connect(to); o.start(t); o.stop(t + dur + .02); }
export function bell() { if (ctx) for (const [r, v, d] of [[1, .20, 5], [2.01, .11, 3.6], [2.76, .08, 2.6], [5.4, .04, 1.3]]) tone(392 * r, ctx.currentTime + .02, d, v); }
/** Air rising through water: quick notes that climb. */
function gurgle(n, vol, to = out) { let t = ctx.currentTime + .02; for (let i = 0; i < n; i++) { const f = rnd(260, 900); tone(f, t, rnd(.05, .13), vol * rnd(.4, 1), 'sine', to, f * rnd(1.5, 2.3)); t += rnd(.02, .11); } }
export function blow() { if (ctx) gurgle(22, .11); }
export function coin() { if (ctx) { tone(1568, ctx.currentTime, .12, .13, 'triangle'); tone(2093, ctx.currentTime + .08, .35, .13, 'triangle'); } }
function bird(x, y, z) {
  const p = panner(9), song = Math.floor(rnd(0, 4)), base = rnd(2300, 4200); put(p, x, y, z); p.connect(out);
  let t = ctx.currentTime + .03;
  const n = song === 0 ? 7 : song === 1 ? 3 : song === 2 ? 5 : 2;
  for (let i = 0; i < n; i++) {
    if (song === 3) { tone(rnd(780, 900), t, .22, .16, 'sine', p, 640); t += .3; }      // dove
    else { const f = base * (song === 1 ? [1, 1.3, .9][i] : 1 + .06 * (i % 2)); tone(f, t, song === 0 ? .06 : .15, .13, 'sine', p, f * rnd(.75, 1.35)); t += song === 0 ? .085 : rnd(.14, .24); }
  }
  setTimeout(() => p.disconnect(), 4000);
}
/** s: ear {x,y,z,fx,fz}, day 0..1, water, fall, crowd 0..1, high 0..1, cars and drones [{pos,v,kind}], nearest first. */
export function mix(s, t) {
  if (!ctx || ctx.state !== 'running' || !sound.on) return;
  const now = ctx.currentTime, L = ctx.listener, e = s.ear;
  if (L.positionX) { L.positionX.value = e.x; L.positionY.value = e.y; L.positionZ.value = e.z; L.forwardX.value = e.fx; L.forwardY.value = 0; L.forwardZ.value = e.fz; } else { L.setPosition(e.x, e.y, e.z); L.setOrientation(e.fx, 0, e.fz, 0, 1, 0); }
  const lv = sound.levels = s.sea ? { wind: s.inside ? .16 : .34, water: s.inside ? .05 : .14, fall: 0, crowd: s.inside ? .30 * s.crowd : 0, crickets: 0 } : { wind: .05 + .22 * s.high, water: .55 * s.water, fall: .16 * s.fall, crowd: .55 * s.crowd, crickets: .30 * (1 - s.day) * s.green };
  for (const k in lv) loops[k].gain.setTargetAtTime(lv[k], now, .4);
  let c = 0, d = 0;
  for (const v of voices) {
    const m = v.kind === 'drone' ? s.drones[d++] : s.cars[c++];
    if (!m) { v.g.gain.setTargetAtTime(0, now, .2); continue; }
    const f = s.sea ? 46 + 3 * Math.sin(t * 1.3 + d) : v.kind === 'drone' ? 150 + 12 * Math.sin(t * 2.3 + d) : m.kind === 'scooter' ? 95 + m.v * 9 : m.kind === 'tuk' ? 62 + m.v * 6 : 42 + m.v * 4.5;
    for (const [o, r] of v.osc) o.frequency.setTargetAtTime(f * r, now, .12);
    if (v.kind !== 'drone') v.f.frequency.setTargetAtTime((m.kind === 'car' ? 260 : 620) + m.v * 40, now, .15);
    v.g.gain.setTargetAtTime(v.kind === 'drone' ? .20 : (m.kind === 'car' ? .16 : .20) * (.45 + Math.min(1, m.v / 9) * .6), now, .15);
    put(v.p, m.pos.x, m.pos.y + .5, m.pos.z);
  }
  if (s.sea) {      // bubbles near and far, and now and then a whale a long way off
    if (t > nextBird) { nextBird = t + rnd(.8, 3.6); const p = panner(6), a = rnd(0, TAU), r = rnd(3, 14); put(p, e.x + Math.cos(a) * r, e.y + rnd(-2, 3), e.z + Math.sin(a) * r); p.connect(out); gurgle(Math.floor(rnd(3, 12)), s.inside ? .05 : .12, p); setTimeout(() => p.disconnect(), 4000); }
    if (t > nextWhale) { if (nextWhale) { const f = rnd(110, 190); tone(f, now, 3.2, .05, 'sine', out, f * rnd(1.3, 1.8)); tone(f * 1.6, now + 2.6, 2.8, .035, 'sine', out, f * .8); } nextWhale = t + rnd(18, 45); }
    return;
  }
  if (t > nextBird) { nextBird = t + rnd(.7, 3.4) / Math.max(.15, s.green); if (s.day > .25 && Math.random() < s.day) { const a = rnd(0, TAU), r = rnd(6, 28); bird(e.x + Math.cos(a) * r, e.y + rnd(3, 9), e.z + Math.sin(a) * r); } }
}
