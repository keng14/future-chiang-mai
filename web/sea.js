// The underwater theme: turns the loaded land city into the drowned one, and brings its water, light and animals.
import * as THREE from 'three';

const V = (x, y, z) => new THREE.Vector3(x, y, z), rnd = (a, b) => a + Math.random() * (b - a), TAU = Math.PI * 2;
const { lerp } = THREE.MathUtils, B = (x, y, z) => V(x, z, -y);

/** Removes, moves and trims parts of the land city as sea.py listed them. */
export function flood(roots, d) {
  const drop = new Set(d.drop); let gone = 0, moved = 0;
  for (const root of roots) for (const o of [...root.children]) {
    const n = o.userData.name || o.name, m = d.move[n], t = d.trim[n];
    if (drop.has(n)) { root.remove(o); gone++; }
    if (m) { o.position.fromArray(m); o.quaternion.fromArray(m, 3); o.scale.setScalar(m[7]); moved++; }
    if (t) {
      const parts = o.isMesh ? [o] : o.children, total = parts.reduce((s, p) => s + p.geometry.index.count / 3, 0);
      if (total !== t.faces) throw Error(`${n}: ${total} faces, sea.json expects ${t.faces}. Run sea.py -- --web again`);
      const dead = new Uint8Array(total); for (const [a, k] of t.runs) dead.fill(1, a, a + k);
      let at = 0;
      for (const p of parts) {
        const ix = p.geometry.index.array, keep = []; for (let i = 0; i < ix.length; i += 3) if (!dead[at++]) keep.push(ix[i], ix[i + 1], ix[i + 2]);
        p.geometry.setIndex(new THREE.BufferAttribute(new Uint32Array(keep), 1));
      }
    }
  }
  if (gone !== drop.size || moved !== Object.keys(d.move).length) throw Error('sea.json does not match the land city. Run sea.py -- --web again');
}

/** Water swallows red first, then green, then blue; silt hangs over the floor. Must run before any material is compiled. */
export function seaFog() {
  THREE.ShaderChunk.fog_fragment = `#ifdef USE_FOG
    vec3 seaT=exp(-vFogDepth*vec3(.015,.0047,.0037)*uMist.w*(1.+.8*exp(-max(cameraPosition.y+vFogRay.y,0.)*.14)));gl_FragColor.rgb=gl_FragColor.rgb*seaT+fogColor*(1.-seaT);
  #endif`;
}
/** Dancing light on everything that faces up. */
export const CAUSTICS = `{float up=clamp(inverseTransformDirection(normal,viewMatrix).y*.85+.15,0.,1.);vec2 q=(vW.xz-uSun.xz*vW.y/max(uSun.y,.35))*.085;
  float a=texture2D(uNoise,q+uTime*vec2(.005,.003)).r,b=texture2D(uNoise,q.yx*1.13-uTime*vec2(.004,.005)+.4).r,c=pow(clamp(1.-abs(a-b)*5.,0.,1.),3.5);
  totalEmissiveRadiance+=diffuseColor.rgb*uSunC*c*.42*up*exp(-distance(vW,cameraPosition)*.012);}`;
/** Green film on old walls, thickest on top faces. */
export const ALGAE = `{float up=smoothstep(.1,.8,normalize(cross(dFdx(vW),dFdy(vW))+vec3(0.,1e-9,0.)).y),n=texture2D(uNoise,vec2(vW.x+vW.z*.8,vW.y+vW.z*.3)*.031).r;
  diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.055,.10,.05)+diffuseColor.rgb*.25,smoothstep(.44,.66,n+up*.09)*(.45+.35*up));}`;

/** Living skin of the corals: a grain of polyps, darker hollows and undersides, pale growing tips. */
export const POLYPS = `{vec2 q=vW.xz+vW.y*vec2(.7,-.6);float n=texture2D(uNoise,q*2.3).g,m=texture2D(uNoise,q*.55).r,up=normalize(cross(dFdx(vW),dFdy(vW))+vec3(0.,1e-9,0.)).y;
  diffuseColor.rgb=mix(vec3(dot(diffuseColor.rgb,vec3(.34))),diffuseColor.rgb,.82)*mix(.55,1.2,smoothstep(.32,.68,n))*mix(.75,1.2,m)*(.62+.42*up);}`;

/** Colours of the water by day, at dusk and by night: far away, straight up, and the sunlight that gets down here. */
const LOOK = { day: [0x0a6186, 0x62cfe6, 0xd2f4ee, 4.2], dusk: [0x0c4c66, 0x3f90a0, 0xffc79a, 2.2], night: [0x03182c, 0x0a3a58, 0x6fa8e0, .9] };
export function seaLook(day, dusk) {
  const mix = i => new THREE.Color(LOOK.night[i]).lerp(new THREE.Color(LOOK.dusk[i]), dusk).lerp(new THREE.Color(LOOK.day[i]), day);
  return { far: mix(0), up: mix(1), sun: mix(2), power: lerp(lerp(LOOK.night[3], LOOK.dusk[3], dusk), LOOK.day[3], day) };
}
export function seaSky(U) {
  return new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { uTime: U.uTime, uNoise: U.uNoise, sunDir: { value: V(0, 1, 0) }, day: { value: 0 }, dusk: { value: 0 }, bake: { value: 0 }, far: { value: new THREE.Color() }, up: { value: new THREE.Color() }, sun: { value: new THREE.Color() } },
    vertexShader: 'varying vec3 d;void main(){d=normalize(position);gl_Position=(projectionMatrix*modelViewMatrix*vec4(position,1.)).xyww;}',
    fragmentShader: `varying vec3 d;uniform float uTime;uniform sampler2D uNoise;uniform vec3 sunDir,far,up,sun;
      void main(){vec3 v=normalize(d);float y=max(v.y,0.),sd=max(dot(v,sunDir),0.);
       // the surface from below: a bright rippled window straight up, and outside it the surface only mirrors the dark water
       vec2 q=v.xz/(y+.10),n=(texture2D(uNoise,q*.55+uTime*vec2(.0030,.0022)).rg-.5)*.55+(texture2D(uNoise,q.yx*vec2(1.3,.9)-uTime*vec2(.0046,.0036)+.3).gr-.5)*.55;
       float s=smoothstep(.06,.45,y),w=smoothstep(.40,.95,y+dot(n,vec2(.8,.6))*.42*s),r=pow(clamp(1.-abs(n.x-n.y)*2.6,0.,1.),4.);
       vec3 c=mix(far,far*.80+up*.10,s)*(1.+dot(n,vec2(.5,.7))*.45*s);c=mix(c,up*.72+sun*.05,w*.85);c+=(sun*.10+up*.12)*r*s*w;
       c*=mix(1.,.45,smoothstep(0.,-.6,v.y));
       c+=sun*(pow(sd,60.)*1.1+pow(sd,7.)*.30)*(.6+.5*r*s);
       gl_FragColor=vec4(c,1.);}`,
  });
}

/** Rays of light, drifting specks and rising bubbles. Everything wraps around the visitor, so a few hundred fill the sea. */
export function seaWater(scene, U, look, columns) {
  const glow = (vertexShader, fragmentShader, uniforms = {}) => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, uniforms: { uTime: U.uTime, uSun: U.uSun, ...look, ...uniforms }, vertexShader, fragmentShader });
  const seeds = (n, f) => new Float32Array(Array.from({ length: n }, f).flat()), add = o => { o.frustumCulled = false; o.layers.set(1); o.renderOrder = 3; scene.add(o); return o; };
  const rays = new THREE.InstancedBufferGeometry(); rays.index = new THREE.PlaneGeometry(1, 1, 1, 6).index; rays.setAttribute('position', new THREE.PlaneGeometry(1, 1, 1, 6).attributes.position); rays.instanceCount = 44;
  rays.setAttribute('seed', new THREE.InstancedBufferAttribute(seeds(44, () => [Math.random(), Math.random(), rnd(1.2, 5.5), rnd(0, 9)]), 4));
  add(new THREE.Mesh(rays, glow(`attribute vec4 seed;uniform vec3 uSun;uniform float uTime;varying vec2 q;varying float a;
    void main(){vec3 s=normalize(vec3(uSun.x*.55,1.,uSun.z*.55));vec2 o=mod(seed.xy*190.-cameraPosition.xz,190.)-95.;vec3 c=vec3(cameraPosition.x+o.x,0.,cameraPosition.z+o.y);
     vec3 p=c+s*(position.y+.42)*120.,side=normalize(cross(s,cameraPosition-p));p+=side*position.x*seed.z*(1.4-position.y);q=vec2(position.x,position.y+.5);
     float dc=length(o);a=smoothstep(8.,26.,dc)*smoothstep(95.,60.,dc)*(.62+.2*sin(uTime*.16+seed.w));gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}`,
    `varying vec2 q;varying float a;uniform vec3 sun;uniform float power;void main(){float e=smoothstep(.5,.0,abs(q.x));gl_FragColor=vec4(sun*power*.030*e*e*max(a,0.)*smoothstep(0.,.55,q.y)*smoothstep(1.,.8,q.y),1.);}`)));
  const cloud = (n, seed, vs, fs) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(seeds(n, seed), 3)); return add(new THREE.Points(g, glow(vs, fs, { px: U.px }))); };
  const wrap = 'vec3 box(vec3 p,float s){return cameraPosition+mod(p*s-cameraPosition,s)-s*.5;}';
  cloud(1100, () => [Math.random(), Math.random(), Math.random()], `uniform float uTime,px;varying float a;${wrap}void main(){vec3 p=box(position+vec3(sin(uTime*.05+position.y*40.)*.02,-uTime*.004,uTime*.006),36.);vec4 m=viewMatrix*vec4(p,1.);a=smoothstep(18.,6.,-m.z)*smoothstep(.4,1.5,-m.z);gl_PointSize=clamp(px*.022/-m.z,1.,7.);gl_Position=projectionMatrix*m;}`,
    'varying float a;uniform vec3 up;void main(){float r=length(gl_PointCoord-.5);gl_FragColor=vec4(up*.5*a*smoothstep(.5,.1,r),1.);}');
  const PEARL = 'varying float a;uniform vec3 up;void main(){vec2 q=gl_PointCoord-.5;float r=length(q);if(r>.5)discard;gl_FragColor=vec4((up*.8+.15)*a*(smoothstep(.28,.47,r)*.8+.07+1.6*smoothstep(.13,.0,length(q-vec2(-.15,-.17)))),1.);}';
  const at = columns.length * 26;
  cloud(at, (_, i) => { const c = columns[Math.floor(i / 26)]; return [c.x + rnd(-.25, .25), c.y + (i % 26) / 26, c.z + rnd(-.25, .25)]; }, `uniform float uTime,px;varying float a;
    void main(){float f=fract(position.y),h=fract(f+uTime*.045);vec3 p=vec3(position.x,floor(position.y),position.z);float s=.7+.6*fract(f*7.3);p.y+=h*22.;p.xz+=vec2(sin(uTime*1.7+f*40.),cos(uTime*1.4+f*31.))*.32*sqrt(h);
     vec4 m=viewMatrix*vec4(p,1.);a=smoothstep(0.,.05,h)*smoothstep(1.,.8,h)*exp(m.z*.018);gl_PointSize=clamp(px*.13*s*(.6+h)/-m.z,1.,40.);gl_Position=projectionMatrix*m;}`, PEARL);
  // the visitor's own breath
  const born = { value: V(0, -999, 0) }, since = { value: 99 };
  const own = add(new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(seeds(46, () => [rnd(-1, 1), Math.random(), rnd(-1, 1)]), 3)), glow(`uniform float uTime,px,since;uniform vec3 born;varying float a;
    void main(){float t=max(0.,since-position.y*1.1);vec3 p=born+vec3(position.x*(.12+.18*t),t*1.5,position.z*(.12+.18*t))+vec3(sin(t*5.+position.x*9.),0.,cos(t*4.+position.z*9.))*.05;vec4 m=viewMatrix*vec4(p,1.);
     a=step(.001,t)*smoothstep(6.,4.,t);gl_PointSize=clamp(px*.09*(.5+position.y)/-m.z,1.,60.);gl_Position=projectionMatrix*m;}`, PEARL, { px: U.px, born, since })));
  return { breathe(p) { born.value.copy(p); since.value = 0; }, tick(dt) { since.value += dt; own.visible = since.value < 7; } };
}

/** Fish, turtles, rays, divers and the submarines. app: { Fleet, curve, Path, tick, riders, scene, camera, get }. */
export function seaLife({ Fleet, curve, tick, riders, scene, get, tunnel, look }) {
  const pos = V(), dir = V(), head = d => Math.atan2(-d.z, d.x);      // these models look along +x
  // schools: some follow the glass tunnel, the others circle over the roofs
  const kinds = [0, 1, 2], lists = [[], [], []];
  for (let s = 0; s < 40; s++) {
    const low = s < 18, k = low ? s % 3 : [0, 0, 2][s % 3], n = low ? 9 : 18;
    const school = low ? { s: rnd(0, tunnel.len), v: rnd(.5, 1.1) * (s % 2 ? 1 : -1), side: rnd(3.6, 6.5) * (s % 4 < 2 ? 1 : -1), y: rnd(1.2, 5) } : { c: B(rnd(-70, 230), rnd(-30, 190), rnd(24, 62)), rx: rnd(14, 42), rz: rnd(14, 42), w: rnd(.03, .07) * (s % 2 ? 1 : -1), ph: rnd(0, TAU) };
    for (let i = 0; i < n; i++) lists[k].push({ school, ox: rnd(-1, 1), oy: rnd(-1, 1), oz: rnd(-1, 1), size: low ? rnd(.7, 1.2) : rnd(2, 3.6), ph: rnd(0, 9) });
  }
  const fleets = kinds.map(k => new Fleet(get('Fish' + k), lists[k].length, { patch: { swim: 1 }, noShadow: 1 }));
  tick.push((dt, t) => kinds.forEach(k => {
    const done = new Set();
    lists[k].forEach((f, i) => {
      const s = f.school;
      if (!done.has(s)) {
        done.add(s); s.at ??= V(); s.dir ??= V();
        if (s.c) { const a = s.ph + t * s.w; s.at.set(s.c.x + Math.cos(a) * s.rx, s.c.y + Math.sin(a * 3) * 2, s.c.z + Math.sin(a) * s.rz); s.dir.set(-Math.sin(a) * s.rx, 0, Math.cos(a) * s.rz).multiplyScalar(Math.sign(s.w)).normalize(); }
        else { s.s += s.v * dt; if (s.s < 2 || s.s > tunnel.len - 2) s.v *= -1, s.s = Math.min(tunnel.len - 2, Math.max(2, s.s)); tunnel.pose(s.s, s.at, dir, 3); s.at.x += dir.z * s.side; s.at.z -= dir.x * s.side; s.at.y += s.y; s.turn = lerp(s.turn ?? Math.sign(s.v), Math.sign(s.v), Math.min(1, dt * 1.5)); s.dir.copy(dir).multiplyScalar(s.v < 0 ? -1 : 1); }
      }
      const r = s.c ? 5.5 : 1.3;
      pos.set(s.at.x + f.ox * r + Math.sin(t * .7 + f.ph) * .25, s.at.y + f.oy * r * .45 + Math.sin(t * .9 + f.ph) * .12, s.at.z + f.oz * r);
      fleets[k].set(i, pos, head(s.dir) + Math.sin(t * .6 + f.ph) * .18, f.size, 0, Math.sin(t * .9 + f.ph) * .08);
    });
    fleets[k].flush();
  }));
  // single swimmers on wide rounds
  const round = (name, patch, list) => {
    const f = new Fleet(get(name), list.length, { patch });
    tick.push((dt, t) => { list.forEach(([x, y, z, r, w, size], i) => { const a = i * 2.1 + t * w, q = Math.sign(w); pos.set(x + Math.cos(a) * r, z + Math.sin(t * .3 + i) * .7, -y + Math.sin(a) * r); dir.set(-Math.sin(a) * q, 0, Math.cos(a) * q); f.set(i, pos, head(dir), size, .22 * q, Math.sin(t * .4 + i) * .08); }); f.flush(); });
  };
  round('Turtle', { flap: .16 }, [[70, -14, 8.5, 9, .09, 1.1], [14, -26, 8, 8, -.10, .9], [140, -28, 9, 10, .08, 1.3], [-20, 30, 26, 18, .05, 2.4], [60, 40, 24, 24, -.04, 2.2]]);
  round('Manta', { flap: .13 }, [[40, -26, 12, 15, .07, 1.1], [110, -18, 14, 18, -.06, 1.4], [20, 50, 34, 30, .04, 2.4], [150, 40, 36, 34, .035, 2.6]]);
  round('Diver', { swim: .6 }, [[60, -20, 6.4, 7, .07, 1], [24, -32, 6.2, 7, -.06, 1], [100, -26, 7, 8, .05, 1], [140, -24, 7, 7, -.05, 1]]);
  round('WhaleShark', { cruise: 1 }, [[70, 60, 46, 95, .035, 11], [40, 190, 34, 60, -.04, 8]]);
  round('Jelly', { pulse: 1 }, Array.from({ length: 34 }, (_, i) => [rnd(-120, 260), rnd(-190, 200), rnd(9, 38), rnd(3, 9), rnd(.03, .07) * (i % 2 ? 1 : -1), rnd(.8, 2.4)]));
  // submarines: one tour low over the canal and the temples, one high round the towers
  const low = curve([[-70, -14, 23], [20, -21, 21], [110, -24, 21], [176, -30, 27], [206, 6, 34], [196, 70, 40], [150, 128, 44], [60, 160, 46], [-40, 138, 44], [-98, 70, 36], [-104, 10, 28]].map(p => B(...p)), 400);
  const high = curve([[-160, -90, 68], [60, -120, 66], [200, -150, 70], [330, -190, 74], [450, -60, 80], [420, 120, 84], [330, 250, 88], [120, 330, 88], [-120, 280, 86], [-240, 90, 80]].map(p => B(...p)), 400);
  const NS = 13, subs = new Fleet(get('Submarine'), NS);
  for (let i = 0; i < NS; i++) riders.sub.push({ path: i < 7 ? low : high, s: i < 7 ? i * low.len / 7 : (i - 7) * high.len / (NS - 7), v: i < 7 ? 4.8 : 8.5, pos: V(), yaw: 0, roll: 0 });
  // headlight beams share the submarines' places
  const g = new THREE.ConeGeometry(4.2, 26, 24, 1, true).rotateZ(Math.PI / 2).translate(17.2, -.6, 0);
  const cone = new THREE.InstancedMesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, uniforms: { up: look.up, dark: look.dark },
    vertexShader: 'varying float l,e;void main(){l=(position.x-4.2)/26.;mat4 m=modelViewMatrix*instanceMatrix;vec4 p=m*vec4(position,1.);vec3 n=normalize(mat3(m)*normal);e=abs(dot(n,normalize(p.xyz)));gl_Position=projectionMatrix*p;l=clamp(l,0.,1.);e*=exp(p.z*.008);}',
    fragmentShader: 'varying float l,e;uniform float dark;void main(){gl_FragColor=vec4(vec3(.75,1.,1.)*pow(clamp(1.-l,0.,1.),2.2)*e*e*(.10+.25*dark),1.);}' }), NS);
  cone.instanceMatrix = subs.m; cone.frustumCulled = false; cone.layers.set(1); scene.add(cone);
  tick.push((dt, t) => {
    riders.sub.forEach((r, i) => {
      r.s += r.v * dt; r.path.pose(r.s, r.pos, dir, 7); r.pos.y += Math.sin(t * .5 + i) * .4;
      const yaw = Math.atan2(dir.z, -dir.x), d = Math.atan2(Math.sin(yaw - r.yaw), Math.cos(yaw - r.yaw)); r.yaw = yaw;      // the seat code counts from a nose along -x
      r.roll = lerp(r.roll, Math.max(-.35, Math.min(.35, d / Math.max(dt, .001) * .9)), Math.min(1, dt * 2));
      subs.set(i, r.pos, yaw + Math.PI, 1, -r.roll, Math.asin(dir.y) * .6);
    });
    subs.flush();
  });
  return { low, high };
}
