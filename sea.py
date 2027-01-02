"""The same city under the sea. Opens the finished land version, never writes to it, and saves chiang_mai_underwater.blend.
Needs humans.blend (see humans.py).
Build:   blender -b chiang_mai_future_v4.blend --python-exit-code 1 -P sea.py -- --build
Render:  blender -b chiang_mai_underwater.blend -P sea.py -- [--quality draft|full|print] [--shot Bridge,Gate,Aerial] [--out folder]
Browser: blender -b --python-exit-code 1 -P sea.py -- --web     (after build.py -- --web) adds web/assets/sea.glb and sea.json"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh, json, time
from kit import *
from promo import node, QUALITY
from humans import dye, STILLS
QUALITY = {**QUALITY, 'look': (1280, 64)}

SHOTS = {      # position, heading (0 = east, 90 = north), pitch, focal length as a share of the picture width
    'Bridge': ((-13, -37, 6.4), 13, 2.5, .68), 'Gate': ((59, -11.5, 6.2), 2, 4.5, .68), 'Aerial': ((-72, -78, 54), 50, -7.5, .64)}
SUN = (26, 56)      # bearing it shines from, elevation
TWIN, TURN = (266, 50), -1.2      # the horn towers stand behind the drowned street, turned to face it
WRECK, ARCHES = (62, -122, 22), ((-62, -112, 13, 15, .5), (176, -128, 16, 18, -.4))      # x, y and reach of the sunken steamer; x, y, half span, height and turn of the rock arches
HERE = os.path.dirname(os.path.abspath(__file__))
up = lambda a: (math.cos(a), math.sin(a))


def spot(shot, u, v, d):
    """The point that lies d metres away at picture position u, v (0..1 from the top left)."""
    loc, h, p, f = SHOTS[shot]; h, p = math.radians(h), math.radians(p)
    fwd = np.array((math.cos(h) * math.cos(p), math.sin(h) * math.cos(p), math.sin(p))); right = np.array((math.sin(h), -math.cos(h), 0)); top = np.cross(right, fwd)
    q = fwd * f + right * (u - .5) + top * (.5 - v) * 9 / 16
    return np.array(loc) + q / np.linalg.norm(q) * d


def floor(shot, u, v):
    """Where that line of sight meets the ground, about z = 0.8."""
    a = np.array(SHOTS[shot][0]); q = spot(shot, u, v, 1.) - a
    return (a + q * min(400, (a[2] - .8) / max(-q[2], 1e-3)))[:2]


# ---------- materials ----------
def sea_materials():
    define_materials()
    for m in bpy.data.materials: TILE.setdefault(m.name, (1, 1))      # made earlier, already in the file
    spec('drift', '5a5048', tile=(2.4, 4.8), **planks((.27, .19, .13), 12, .6))
    spec('tin', '5a4638', tile=(3, 3), **plaster((.30, .175, .11), 1.))
    spec('oldwall', '9a9a88', tile=(4, 4), **plaster((.74, .73, .64), .9))
    h = fbm(1.5, kmin=3)
    spec('sand', '6a6250', 1, tile=(9, 9), tex=np.array([.30, .25, .17]) * (.55 + .9 * fbm(1.1))[..., None], height=h * .22)
    knob = fbm(.9, kmin=24)
    bump = knob * .03      # one array, so all corals share one normal map
    for i, c in enumerate(((.92, .42, .48), (.95, .50, .22), (.86, .46, .62), (.82, .74, .32), (.36, .66, .68), (.90, .72, .58))):
        spec(f'coral{i}', '906060', .8, tile=(.7, .7), tex=np.array(c) * (.45 + 1.1 * knob)[..., None], height=bump)
    spec('kelp', '4a5a20', .75, tile=(1, 1), tex=np.array([.30, .36, .10]) * (.5 + 1. * fbm(1., 1, 8))[..., None])
    spec('moss', '34461e', .95, tile=(.6, .6), tex=np.array([.20, .28, .10]) * (.4 + 1.2 * fbm(.8))[..., None])
    spec('fish0', 'a8b8c0', .28, .55)
    for k in range(3): c, h = fish_paint(k); spec(f'scale{k}', '8090a0', .42, .12, tile=(1, 1), tex=c, height=h)
    c, h = turtle_paint(); spec('shell', '5a4a2c', .42, tile=(1, 1), tex=c, height=h)
    spec('hide', '6a7450', .6)
    top, belly = manta_paint(); spec('ray', '1c2a38', .5, tile=(1, 1), tex=top); spec('raybelly', 'c8d0d0', .55, tile=(1, 1), tex=belly)
    spec('suit', '0c0e12', .5)
    spec('whaleshark', '2a3a48', .5, tile=(1, 1), tex=whaleshark_paint())
    spec('jelly', 'e0b4ec', .25, alpha=.42, emit='c078e0', power=.35); spec('jellycore', 'f0a8c0', .4, alpha=.7, emit='e880b0', power=.6)
    spec('hull', '9a7a5a', .9, tile=(5, 5), **plaster((.74, .50, .33), 1.))
    spec('jet', '80e8ff', .4, emit='50c8ff', power=30)
    if WEB: spec('aqua', 'c4eef4', .04, alpha=.16)
    for n, tint, strength in () if WEB else (('aqua', (.84, .97, 1), .30),):      # thin clear shells: see-through, bright at the rim
        m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        lw, tr, gl, mx, out = node(nt, 'ShaderNodeLayerWeight'), node(nt, 'ShaderNodeBsdfTransparent'), node(nt, 'ShaderNodeBsdfGlossy'), node(nt, 'ShaderNodeMixShader'), node(nt, 'ShaderNodeOutputMaterial')
        lw.inputs[0].default_value = strength; tr.inputs[0].default_value = (*tint, 1); gl.inputs['Roughness'].default_value = .04
        nt.links.new(lw.outputs['Facing'], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
        TILE[n] = (1, 1)
    spec('bubble', '9cc8d0', .1, emit='a0e0f0', power=.25)
    m = bpy.data.materials.new('beam'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()      # a lamp's light in the water, fading with distance
    tc, xyz, r, e, tr, add, out = (node(nt, k) for k in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeMapRange', 'ShaderNodeEmission', 'ShaderNodeBsdfTransparent', 'ShaderNodeAddShader', 'ShaderNodeOutputMaterial'))
    K = nt.links.new
    K(tc.outputs['Object'], xyz.inputs[0]); K(xyz.outputs[0], r.inputs[0])
    r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = 4, 20, .13, 0
    e.inputs[0].default_value = (.35, .85, 1, 1); lw, inv, soft = node(nt, 'ShaderNodeLayerWeight'), node(nt, 'ShaderNodeMath', operation='SUBTRACT'), node(nt, 'ShaderNodeMath', operation='MULTIPLY')
    inv.inputs[0].default_value = 1; K(lw.outputs['Facing'], inv.inputs[1]); K(inv.outputs[0], soft.inputs[0]); K(r.outputs[0], soft.inputs[1]); K(soft.outputs[0], e.inputs[1]); K(e.outputs[0], add.inputs[0]); K(tr.outputs[0], add.inputs[1]); K(add.outputs[0], out.inputs[0])
    TILE['beam'] = (1, 1)


def shafts(shot, n=46):
    """Sunbeams through the water: soft cards along the sun's direction, turned to one camera (render() hides the other cameras' ones)."""
    if 'shaft' not in TILE:
        m = bpy.data.materials.new('shaft'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); K = nt.links.new; TILE['shaft'] = (1, 1)
        uv, xyz, e, tr, add, out = (node(nt, k) for k in ('ShaderNodeUVMap', 'ShaderNodeSeparateXYZ', 'ShaderNodeEmission', 'ShaderNodeBsdfTransparent', 'ShaderNodeAddShader', 'ShaderNodeOutputMaterial'))
        K(uv.outputs[0], xyz.inputs[0]); f = []
        for k, p in ((0, 2.), (1, 1.)):      # bright along the middle, fading at both ends
            a = node(nt, 'ShaderNodeMath', operation='PINGPONG'); a.inputs[1].default_value = 1
            K(xyz.outputs[k], a.inputs[0]); w = node(nt, 'ShaderNodeMath', operation='POWER'); K(a.outputs[0], w.inputs[0]); w.inputs[1].default_value = p; f.append(w.outputs[0])
        a = node(nt, 'ShaderNodeMath', operation='MULTIPLY'); K(f[0], a.inputs[0]); K(f[1], a.inputs[1])
        b = node(nt, 'ShaderNodeMath', operation='MULTIPLY'); K(a.outputs[0], b.inputs[0]); b.inputs[1].default_value = .075
        e.inputs[0].default_value = (.30, .92, 1, 1); K(b.outputs[0], e.inputs[1]); K(e.outputs[0], add.inputs[0]); K(tr.outputs[0], add.inputs[1]); K(add.outputs[0], out.inputs[0])
    a, e = map(math.radians, SUN); sun = np.array((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))); b = B()
    for _ in range(n):
        d = R.uniform(50, 260); p = spot(shot, R.uniform(-.05, 1.05), .12, d); side = np.cross(sun, p - np.array(SHOTS[shot][0])); side *= R.uniform(.008, .04) * d / np.linalg.norm(side)
        top, low = p + sun * d * .5, p - sun * d * R.uniform(.25, .65)
        b.add([top - side, top + side, low + side, low - side], [range(4)], 'shaft', uv=np.array([[(0, 0), (2, 0), (2, 2), (0, 2)]], float))
    o = put(b, 'Shafts', name='Shafts_' + shot); o.visible_diffuse = o.visible_glossy = o.visible_shadow = o.visible_transmission = False


def cells_edge():
    _, _, fy, fx = cells(6, 6, .5)
    return smooth(0, .12, np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy)))


def overgrow(names):
    """Algae and silt on whatever faces up, in patches elsewhere."""
    for name, amount in names.items():
        m = bpy.data.materials.get(name)
        if not m: continue
        nt = m.node_tree; K = nt.links.new
        p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); base = p.inputs['Base Color']
        geo, xyz, nz, a, r, mx, col = (node(nt, k) for k in ('ShaderNodeNewGeometry', 'ShaderNodeSeparateXYZ', 'ShaderNodeTexNoise', 'ShaderNodeMath', 'ShaderNodeMapRange', 'ShaderNodeMix', 'ShaderNodeValToRGB'))
        mx.data_type = 'RGBA'; a.operation = 'MULTIPLY_ADD'
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value, nz.inputs['Roughness'].default_value = .55, 9, .68
        K(geo.outputs['Position'], nz.inputs['Vector']); K(geo.outputs['Normal'], xyz.inputs[0])
        K(xyz.outputs[2], a.inputs[0]); a.inputs[1].default_value = .16; K(nz.outputs[0], a.inputs[2])
        K(a.outputs[0], r.inputs[0]); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .50, .72, 0, amount
        K(nz.outputs[0], col.inputs[0]); col.color_ramp.elements[0].position, col.color_ramp.elements[1].position = .35, .7
        col.color_ramp.elements[0].color, col.color_ramp.elements[1].color = (.045, .060, .022, 1), (.095, .105, .045, 1)
        if base.links: K(base.links[0].from_socket, mx.inputs[6])
        else: mx.inputs[6].default_value = base.default_value
        K(col.outputs[0], mx.inputs[7]); K(r.outputs[0], mx.inputs[0]); K(mx.outputs[2], base)


# ---------- shapes ----------
def beam(b, p, q, w, h, mat, roll=0.):
    """A timber from p to q."""
    p, q = np.array(p, float), np.array(q, float); d = q - p; d /= np.linalg.norm(d) + 1e-9
    s = np.cross((0, 0, 1.), d) if abs(d[2]) < .95 else np.array((1., 0, 0)); s /= np.linalg.norm(s); t = np.cross(d, s)
    s, t = s * math.cos(roll) + t * math.sin(roll), t * math.cos(roll) - s * math.sin(roll)
    b.add([e + s * i * w / 2 + t * j * h / 2 for e in (p, q) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))], BOXF, mat)


def sheet(b, o, u, v, mat='tin'):
    """Corrugated sheet with corner o and edges u (across the waves) and v."""
    o, u, v = (np.array(x, float) for x in (o, u, v)); n = np.cross(u, v); n /= np.linalg.norm(n)
    k = 17; sag = R.uniform(-.10, .03)
    b.grid([[o + u * i / (k - 1) + v * j / 3 + n * (.028 * math.cos(i * pi / 2) + sag * math.sin(j / 3 * pi)) for i in range(k)] for j in range(4)], mat)


def ruin(name, w, d, along, wreck):
    """Two-storey shophouse, front at y = 0 facing -y. wreck 0..1 is the share of boards and sheets that are gone."""
    b = B(); h1, h2 = 3.1, 3.0; H = h1 + h2; lean = R.uniform(-.25, .25)
    P = lambda x, y, z: (x + lean * z / H, y, z); limed = wreck < .55      # upper floor plastered too
    gone = lambda k=1.: R.random() < wreck * k
    nx = max(3, round(w / 2.6)); xs = np.linspace(-w / 2, w / 2, nx + 1)
    for x in xs:
        for y in (0, d / 2, d):
            beam(b, P(x, y, 0), P(x, y, H), .2, .2, 'drift')
    for y in (0, d / 2, d):
        for z in (h1, H): beam(b, P(-w / 2 - .2, y, z), P(w / 2 + .2, y, z), .16, .24, 'drift')
    for x in np.arange(-w / 2 + .15, w / 2, .3):      # upper floor
        if not gone(.6): beam(b, P(x, -1.3 if R.random() > wreck * .4 else 0, h1 + .15), P(x, d, h1 + .15), .28, .05, 'drift')

    def wall(p, q, ground, holes):
        p, q = np.array(p, float), np.array(q, float); L = np.linalg.norm(q - p); d_ = (q - p) / L; n_ = np.array((d_[1], -d_[0], 0))
        z0, z1 = (0, h1) if ground else (h1 + .2, H)
        if ground or limed:      # masonry with broken edges and brick showing in patches
            h0 = R.uniform(0, 9)
            for i in range(int(L / .5)):
                for j in range(6):
                    a, z = i * .5 + .25, j * .52
                    if any(l - .1 < a < r + .1 and lo <= z < hi for l, r, lo, hi in holes) or gone(.10 + .06 * j): continue
                    bare = math.sin(a * 1.1 + h0) + math.sin(j * .9 + a * .6 + h0 * 2) + R.uniform(-.3, .3) > 1.35 - wreck
                    c = p + d_ * a + (0, 0, z0); beam(b, P(*(c + (0, 0, z))), P(*(c + (0, 0, z + .53))), .51, .17 if bare else .22, 'brick' if bare else 'oldwall', math.atan2(d_[1], d_[0]))
            return
        z = z0
        while z < z1 - .1:
            a = 0
            while a < L - .05:
                e = min(L, a + R.uniform(1.3, 2.6))
                if not gone(.55):
                    cuts = [(l, r) for l, r, lo, hi in holes if lo - .12 < z - z0 < hi]
                    s = a
                    for l, r in sorted(cuts) + [(e, e)]:
                        if min(l, e) > s + .08:
                            c, f = p + d_ * s + n_ * .1, p + d_ * min(l, e) + n_ * .1; t = R.uniform(-.01, .01) if R.random() > .08 else R.uniform(-.22, .22)
                            beam(b, P(*(c + (0, 0, z + .11))), P(*(f + (0, 0, z + .11 + t))), .035, .21, 'drift')
                        s = max(s, r)
                a = e
            z += .2
    span = w / nx
    front = [(i * span + .45, (i + 1) * span - .45, .7 if i % 2 else 0, 2.2) for i in range(nx)]
    door = [(i * span + .3, (i + 1) * span - .3, 0, 2.5) for i in range(nx) if R.random() < .8]
    side = [(d * .3, d * .3 + 1.1, .8, 2.1), (d * .65, d * .65 + 1.1, .8, 2.1)]
    for g, f in ((True, door), (False, front)):
        wall((-w / 2, 0, 0), (w / 2, 0, 0), g, f); wall((w / 2, 0, 0), (w / 2, d, 0), g, side)
        wall((w / 2, d, 0), (-w / 2, d, 0), g, side[:1]); wall((-w / 2, d, 0), (-w / 2, 0, 0), g, side)
    for l, r, lo, hi in front:      # window frames and shutters
        for x in (l, r): beam(b, P(x - w / 2, -.12, h1 + .2 + lo), P(x - w / 2, -.12, h1 + .2 + hi), .1, .08, 'drift')
        beam(b, P(l - w / 2, -.12, h1 + .2 + hi), P(r - w / 2, -.12, h1 + .2 + hi), .08, .1, 'drift')
        if not gone():
            a = R.uniform(.3, 1.9); x = l - w / 2; m = (r - l) / 2
            for k in range(7): beam(b, P(x, -.15, h1 + .4 + lo + k * (hi - lo) / 7), P(x - m * math.cos(a), -.15 - m * math.sin(a), h1 + .4 + lo + k * (hi - lo) / 7), .03, .16, 'drift')
    for x in np.arange(-w / 2, w / 2 + .1, .24):      # balcony rail
        if not gone(.8): beam(b, P(x, -1.3, h1 + .2), P(x + R.uniform(-.04, .04), -1.3, h1 + 1.05), .05, .05, 'drift')
    for x0, x1 in zip(xs, xs[1:]):
        if not gone(.6): beam(b, P(x0, -1.3, h1 + 1.08), P(x1, -1.3, h1 + 1.08 + R.uniform(-.15, .02)), .08, .08, 'drift')
        beam(b, P(x0, -1.3, 0), P(x0, -1.3, H), .13, .13, 'drift')
    rise = (w if not along else d) * .30; o = .8      # roof: ridge along the street, or gable to the street
    A, L = (w / 2 + o, d + 2 * o + 1.2) if not along else (d / 2 + o + .6, w + 2 * o)
    mid = d / 2 - .6
    Q = (lambda a, l, z: P(a, l - o - 1.2, z)) if not along else (lambda a, l, z: P(l - w / 2 - o, mid + a, z))
    zr = lambda a: H + rise * (1 - abs(a) / (A - o)) + .15
    for l in np.linspace(.3, L - .3, max(5, round(L / 1.1))):
        for s in (-1, 1):
            if not gone(.25): beam(b, Q(0, l, zr(0) - .1), Q(s * A, l, zr(A) - .1), .08, .14, 'drift')
    beam(b, Q(0, 0, zr(0) - .05), Q(0, L, zr(0) - .05), .14, .16, 'drift')
    for s in (-1, 1):
        for a in (.35, .7): beam(b, Q(s * A * a, 0, zr(A * a)), Q(s * A * a, L, zr(A * a)), .08, .07, 'drift')
        l = 0
        while l < L - .3:
            for a0, a1 in ((0, .29), (.26, .55), (.52, .80), (.77, 1.03)):
                if gone(.45): continue
                j = (0, 0) if R.random() > .2 + wreck * .3 else (R.uniform(-.25, .25), R.uniform(-.35, .1))
                p0, p1, p2 = Q(s * A * a0, l + j[0], zr(A * a0) + .1), Q(s * A * a0, l + .62 + j[0], zr(A * a0) + .1), Q(s * A * a1 + s * j[1], l + j[0] * 2, zr(A * a1) + .1 + R.uniform(-.06, .03))
                p0, p1, p2 = map(np.array, (p0, p1, p2)); sheet(b, p0, p1 - p0, p2 - p0, 'tin' if R.random() < .7 else 'drift')
            l += .56
    if not along:      # gable boards
        for z in np.arange(0, rise - .3, .22):
            a = (A - o) * (1 - z / rise)
            for y in (0, d):
                if not gone(.5): beam(b, P(-a, y - .08, H + z + .1), P(a, y - .08, H + z + .1), .035, .21, 'drift')
    x = -w / 2      # street awning, partly collapsed
    while x < w / 2:
        if not gone(.7):
            f = R.uniform(.5, 1.5) if R.random() < .4 else .5
            sheet(b, P(x, -.1 if gone() else -1.2, h1 - .1), (.95, 0, R.uniform(-.1, .1)), (R.uniform(-.2, .2), -1.7 + f * .4, -f), 'tin' if R.random() < .6 else 'drift')
        x += .9
    for _ in range(4):
        x = R.uniform(-w / 2, w / 2); beam(b, (x, -2.4, 0), (x + R.uniform(-1.5, 1.5), -.2, R.uniform(2, 5)), .14, .12, 'drift')
    for _ in range(10):      # weed hanging from eaves and rail
        x, z = R.uniform(-w / 2, w / 2), R.choice((h1 + .2, H, h1 - .3)); strands(b, *P(x, -1.35, z), R.uniform(.5, 1.6))
    return b.mesh(name)


def strands(b, x, y, z, L, n=7):
    for _ in range(n):
        u, v, l, a = R.uniform(-.35, .35), R.uniform(-.06, .06), L * R.uniform(.4, 1), R.random() * 3
        c, s = .05 * math.cos(a), .05 * math.sin(a)
        b.grid([[(x + u + c * k * (1.2 - t) + .08 * math.sin(t * 5 + u * 9), y + v + s * k * (1.2 - t) - .04, z - l * t) for k in (-1, 1)] for t in np.linspace(0, 1, 6)], 'moss')


def rubble(name, r, n, wood):
    b = B()
    for _ in range(n):
        a, q = R.random() * 2 * pi, r * math.sqrt(R.random()); x, y = q * math.cos(a), q * math.sin(a) * .7; z = .75 * (1 - q / r) * R.random()
        if R.random() < wood:
            t, l, e = R.random() * pi, R.uniform(.8, 3.2), R.uniform(-.35, .55)
            beam(b, (x, y, z), (x + l * math.cos(t), y + l * math.sin(t) * .8, max(.03, z + l * e)), R.uniform(.1, .26), R.uniform(.05, .16), 'drift', R.random() * 3)
        elif R.random() < .10: sheet(b, (x, y, z + .1), (.95, .1, R.uniform(-.2, .3)), (R.uniform(-.4, .4), 1.6, R.uniform(-.1, .5)))
        else:
            s = R.uniform(.12, .55) if R.random() < .85 else R.uniform(.5, 1.0); v = NR.normal(size=3); v[2] *= .3; v /= np.linalg.norm(v)
            beam(b, np.array((x, y, z + s * .2)) - v * s * .6, np.array((x, y, z + s * .2)) + v * s * .6, s, s * R.uniform(.25, .8), R.choice(('stone', 'brick', 'oldwall', 'stone')), R.random() * 3)
    return b.mesh(name)


def bridge():
    """Brick bridge along x on three arches, balustrades partly fallen. Deck about 3 m up in the middle."""
    b = B(); L, W = 34., 5.6
    top = lambda x: 1.5 + 1.7 * math.cos(x / (L / 2) * pi / 2) ** .9 if abs(x) < L / 2 else 1.5
    arches = [(-9.4, 3.0), (0, 3.7), (9.4, 3.0)]

    def under(x):
        for c, r in arches:
            if abs(x - c) < r: return -1.6 + math.sqrt(r * r - (x - c) ** 2) * (3.7 / r if r < 3.5 else 1.02) * .98
        return -2.4
    xs = sorted({*np.linspace(-L / 2, L / 2, 90), *[c + r * k * .9999 for c, r in arches for k in (-1, 1)], *[c + r * math.cos(t) for c, r in arches for t in np.linspace(0, pi, 17)]})
    for s in (-1, 1):
        for x0, x1 in zip(xs, xs[1:]):
            m = (x0 + x1) / 2; q = [(x0, s * W / 2, under(x0 if abs(under(x0) - under(m)) < 2 else m)), (x1, s * W / 2, under(x1 if abs(under(x1) - under(m)) < 2 else m)), (x1, s * W / 2, top(x1) - .05), (x0, s * W / 2, top(x0) - .05)]
            b.face(q if s < 0 else q[::-1], 'brick')
        for c, r in arches:      # ring of voussoirs
            for t in np.linspace(.08, pi - .08, 19):
                p = np.array((c + r * math.cos(t), s * (W / 2 + .06), under(c + r * math.cos(t) * .999))); e = p + np.array((math.cos(t), 0, math.sin(t))) * .55
                if p[2] < 2.3: beam(b, p, e, .34, .38, 'stone' if R.random() < .3 else 'brick', pi / 2)
        for x0, x1 in zip(np.arange(-L / 2, L / 2, 1.), np.arange(-L / 2 + 1, L / 2 + 1, 1.)): beam(b, (x0, s * (W / 2 + .1), top(x0)), (x1, s * (W / 2 + .1), top(x1)), .5, .28, 'stone')
        for x in (-4.9, 4.9):      # cutwaters
            b.lathe([(1.5, -2.4), (1.5, .7), (1.7, .8), (1.7, 1.), (.6, 1.6)], 'brick', x, s * W / 2, 14, cap=True)
        posts = np.linspace(-L / 2, L / 2, 6)
        for x in posts:
            z = top(x); y = s * (W / 2 - .05)
            b.box(x, y, z, .95, .95, .3, 'brick'); b.box(x, y, z + .3, .78, .78, 1.15, 'brick'); b.box(x, y, z + 1.45, 1., 1., .16, 'stone'); b.box(x, y, z + 1.61, .8, .8, .14, 'brick'); b.box(x, y, z + 1.75, .5, .5, .14, 'brick')
        for k, (x0, x1) in enumerate(zip(posts, posts[1:])):
            broken = (s, k) in ((-1, 1), (1, 3)); y = s * (W / 2 - .05)
            n = 13
            for i in range(n):
                t = (i + .7) / (n + .4); x = x0 + (x1 - x0) * t
                if (broken and .35 < t < .8) or R.random() < .07: continue
                z = top(x) + .2; b.lathe([(.12, z), (.12, z + .08), (.07, z + .14), (.13, z + .38), (.10, z + .55), (.06, z + .72), (.11, z + .82), (.11, z + .9)], 'stone', x, y, 10)
            for u, v in (((.06, .38), (.78, .95)) if broken else ((.05, .5), (.5, .95))):
                p, q = x0 + (x1 - x0) * u, x0 + (x1 - x0) * v; beam(b, (p, y, top(p) + 1.18), (q, y, top(q) + 1.18), .34, .18, 'stone'); beam(b, (p, y, top(p) + .16), (q, y, top(q) + .16), .34, .14, 'stone')
        for _ in range(26):
            x = R.uniform(-L / 2, L / 2); strands(b, x, s * (W / 2 + .36), top(x) + .1, R.uniform(.5, 1.7), 9)
    b.grid([[(x, y, top(x) + .06 + .05 * math.sin(x * 3 + y * 2)) for y in np.linspace(-W / 2, W / 2, 9)] for x in np.linspace(-L / 2, L / 2, 70)], 'paving')
    for s in (-1, 1):      # approach ramps
        for i in range(8): b.box(s * (L / 2 + .3 + i * .6), 0, -.5, .62, W + i * .15, 1.95 - i * .2, 'stone')
    b.grid([[(x, y, min(top(x) - .4, under(x) if under(x) > -2 else 9) if under(x) > -2 else -2.4) for y in (-W / 2, W / 2)] for x in xs], 'brick', smooth=False)
    return b.mesh('OldBridge')


# ---------- life ----------
def corals():
    out = []
    for i in range(3):      # branching
        b = B()
        def grow(p, d, l, r, k):
            q = p + d * l; mid = (p + q) / 2 + NR.normal(size=3) * l * .06
            if WEB: b.tube([p, q], [r, r * .75], f'coral{i}', 3)
            else: b.tube([p, mid, q], [r, r * .9, r * .75], f'coral{i}', 6)
            if not k and WEB: return
            if not k: b.ball(*q, r * .8, r * .8, r * .8, f'coral{i}', 6, 4); return
            for _ in range(3 if k > 1 else 2):
                e = d + NR.normal(size=3) * .55; e[2] = abs(e[2]) + .15; grow(q, e / np.linalg.norm(e), l * .72, r * .74, k - 1)
        for _ in range(5):
            e = NR.normal(size=3) * .5 + (0, 0, 1); grow(np.zeros(3), e / np.linalg.norm(e), .3, .05, 3)
        out.append(b.mesh(f'CoralBranch{i}'))
    for i in (2, 3, 5):      # boulders with grooves
        b = B()
        for _ in range(4):
            x, y, r = R.uniform(-.5, .5), R.uniform(-.5, .5), R.uniform(.25, .55); th, ph = np.linspace(-.35, pi / 2, 22), np.arange(44) * 2 * pi / 44
            w = lambda t, a: r * (1 + .05 * math.sin(9 * a + 4 * math.sin(5 * t)) * math.cos(11 * t + 3 * math.sin(3 * a)))
            b.grid([[(x + w(t, a) * math.cos(t) * math.cos(a), y + w(t, a) * math.cos(t) * math.sin(a), w(t, a) * math.sin(t) * .85) for a in ph] for t in th], f'coral{i}', True)
        out.append(b.mesh(f'CoralBoulder{i}'))
    for i in (0, 1):      # sea fan: a flat net of twigs
        b = B()
        def fan(p, a, l, r, k):
            q = p + np.array((math.sin(a) * l, R.uniform(-.03, .03), math.cos(a) * l)); b.tube([p, q], [r, r * .8], f'coral{i}', 5)
            if k:
                for e in (-.38, .05, .4): fan(q, a + e + R.uniform(-.12, .12), l * .74, r * .7, k - 1)
        fan(np.zeros(3), 0, .42, .04, 5); out.append(b.mesh(f'CoralFan{i}'))
    b = B()      # tubes
    for _ in range(9):
        x, y, h, r = R.uniform(-.35, .35), R.uniform(-.35, .35), R.uniform(.3, .95), R.uniform(.05, .1)
        b.lathe([(r * .7, 0), (r, h * .6), (r * 1.25, h), (r * .8, h), (r * .7, h - .15)], 'coral4', x, y, 12, cap=False)
    out.append(b.mesh('CoralTube'))
    b = B()      # plates
    for k in range(4):
        z, r = .18 + k * .2, .75 - k * .13; x, y = R.uniform(-.2, .2), R.uniform(-.2, .2)
        b.grid([[(x + r * q * math.cos(a) * (1 + .12 * math.sin(5 * a + k)), y + r * q * math.sin(a), z + .10 * q * q + .02 * math.sin(9 * a) * q - s * .035) for a in np.arange(30) * 2 * pi / 30] for q, s in ((.05, 0), (.5, 0), (1, 0), (1, 1), (.4, 1))], 'coral5', True)
        b.tube([(x, y, 0), (x, y, z)], .09, 'coral5')
    out.append(b.mesh('CoralPlate'))
    return out


def kelp(name, H):
    b = B()
    for _ in range(4):
        x, y, h, f = R.uniform(-.5, .5), R.uniform(-.5, .5), H * R.uniform(.6, 1), R.random() * 6
        C = lambda t: np.array((x + .10 * h * math.sin(t * 2.4 + f) * t, y + .07 * h * math.sin(t * 3 + f * 2) * t, h * t))
        b.tube([C(t) for t in np.linspace(0, 1, 14)], np.linspace(.035, .012, 14) * (1 + H * .12), 'kelp', 5)
        for t in np.arange(.08, 1, .30 / h):
            a, l = R.random() * 2 * pi, R.uniform(.35, .75) * (1 + H * .06); c = C(t); d = np.array((*up(a), .75)); s = np.array((-math.sin(a), math.cos(a), 0)) * .075 * (1 + H * .08)
            b.grid([[c + d * l * u + (0, 0, -.35 * l * u * u) + s * k * math.sin(pi * min(1, u * .93 + .07)) * (1 + .15 * math.sin(u * 17)) for k in (-1, 0, 1)] for u in np.linspace(0, 1, 7)], 'kelp')
    return b.mesh(name)


# outline of each fish, nose at x = .5, tail root at x = -.36: height of the back, depth of the belly, height of the back fin and of the belly fin, lobes of the tail and how deep it is forked
FISH = [((.012, .062, .088, .092, .080, .055, .022), (.012, .060, .090, .096, .078, .050, .022), .055, .040, .17, .13),
        ((.012, .085, .205, .262, .250, .170, .038), (.012, .070, .180, .245, .240, .165, .038), .085, .085, .14, .02),
        ((.018, .100, .150, .162, .148, .105, .042), (.018, .080, .130, .150, .140, .100, .042), .070, .060, .19, .10)]


def outline(k, x):
    """Back and belly line of fish k at x."""
    t = np.clip((.5 - np.asarray(x, float)) / .86, 0, 1) * 6; i = np.minimum(t.astype(int), 5); f = t - i; out = []
    for c in FISH[k][:2]:
        c = np.array((2 * c[0] - c[1], *c, 2 * c[-1] - c[-2])); p, a, b, q = c[i], c[i + 1], c[i + 2], c[i + 3]
        out.append(a + .5 * f * (b - p + f * (2 * p - 5 * a + 4 * b - q + f * (3 * (a - b) + q - p))))
    return out


side = lambda x, z: ((x + .66) / 1.2, z / .8 + .5)      # where a point of the fish lies on its picture


def fish_paint(k):
    v, u = np.mgrid[0:N, 0:N] / N; x, z = u * 1.2 - .66, (v - .5) * .8; back, belly = outline(k, x); q = np.where(z > 0, z / np.maximum(back, 1e-3), z / np.maximum(belly, 1e-3)); mix = lambda a, b, t: lerp(np.array(a, float), np.array(b, float), np.clip(t, 0, 1))
    row = z * 62; col_ = x * 46 + .5 * (np.floor(row) % 2); d = np.hypot((col_ % 1) - .25, ((row % 1) - .5) * .9); scale = smooth(.35, .62, d) * smooth(.34, .22, x) * smooth(-.40, -.30, x); g = fbm(1.2)[:N, :N]
    if k == 0:      # blue back, silver flank, yellow line and tail
        c = mix((.78, .84, .86), (.10, .30, .50), smooth(.05, .75, q)); c = lerp(c, np.array((.92, .72, .16)), (np.exp(-((q - .30) / .13) ** 2) * smooth(.42, .30, x) * .9)[..., None]); c = lerp(c, np.array((.90, .68, .14)), smooth(-.28, -.42, x)[..., None])
    elif k == 1:      # white and yellow with dark bars
        c = mix((.90, .88, .80), (.95, .72, .12), smooth(.18, -.25, x) + .35 * smooth(.3, .9, q))
        for at, w in ((.335, .030), (.10, .052), (-.25, .040)): c = lerp(c, np.array((.05, .045, .05)), (smooth(w + .012, w - .008, np.abs(x - at + .05 * z)))[..., None])
    else:      # turquoise with a violet back and rosy scale rims
        c = mix((.20, .58, .56), (.16, .26, .52), smooth(.1, .9, q)); c = lerp(c, np.array((.80, .42, .44)), (scale * .75)[..., None]); c = lerp(c, np.array((.85, .62, .28)), (smooth(.36, .46, x) * .7)[..., None])
    c = c * (1 - .42 * scale)[..., None] * (.82 + .36 * g)[..., None] * (1 + .10 * np.clip(-q, 0, 1))[..., None]
    gill = np.abs(np.hypot((x - .40) * 1.0, z * .72 + .004) - .145); c = c * (1 - .55 * smooth(.010, .002, gill) * (x < .33) * (np.abs(q) < .8))[..., None]
    fin = smooth(.98, 1.06, np.abs(q)) + smooth(-.37, -.39, x); rays_ = .5 + .5 * np.sin(np.where(x < -.37, np.arctan2(z, -x - .26) * 60, (x + .55 * np.abs(z)) * 210)); f = c * (.55 + .5 * rays_)[..., None]
    c = lerp(c, f, np.clip(fin, 0, 1)[..., None]); e = np.hypot(x - .405, z - .28 * back - .004); r = .024 if k != 1 else .028
    c = lerp(c, np.array((.86, .80, .55)), smooth(r, r - .004, e)[..., None]); c = lerp(c, np.array((.01, .01, .012)), smooth(r * .62, r * .5, e)[..., None])
    mouth = smooth(.006, .002, np.abs(z + .010 + .12 * (x - .5))) * (x > .455); c = c * (1 - .7 * mouth)[..., None]
    return np.clip(c, 0, 1), -.010 * scale - .012 * smooth(.012, .002, gill) + .006 * np.clip(fin, 0, 1) * rays_


def fish(name, k, L=.5):
    """Swims towards +x."""
    b = B(); hb, hv, lobe, fork = FISH[k][2:]; X = .5 - .86 * np.linspace(0, 1, 17) ** 1.15; back, belly = outline(k, X); at = np.arange(14) * 2 * pi / 14; mat = f'scale{k}'
    body = [[(x, .40 * (p + q) / 2 * (1 - .35 * smooth(-.05, -.36, x)) * math.copysign(abs(math.cos(a)) ** 1.15, math.cos(a)), (p if math.sin(a) > 0 else q) * math.sin(a)) for a in at] for x, p, q in zip(X, back, belly)]
    strips = [body]
    def fin(P): strips.append(P)
    t = np.linspace(0, 1, 8)
    for x0, x1, h, sg, line in ((.20, -.30, hb, 1, 0), (-.02, -.30, hv, -1, 1)):      # back and belly fins
        x = x0 + (x1 - x0) * t; w = outline(k, x)[line]; fin([[(a, 0, sg * (c - .012)), (a - .045 - .03 * e, 0, sg * (c + h * math.sin(pi * min(1, e * .75 + .22)) ** .6))] for a, c, e in zip(x, w, t)])
    fin([[(-.345, 0, .024 * e), (-.45, 0, .55 * lobe * e), (-.60 + fork * (1 - abs(e)) ** 1.3, 0, lobe * e)] for e in np.linspace(-1, 1, 9)])
    for s_ in (-1, 1):      # side fins
        r_ = .40 * float(sum(outline(k, .20))) / 2 * .8
        fin([[(.225 - .015 * e, s_ * r_, -.03 - .03 * e), (.15 - .02 * e, s_ * (r_ + .035), -.035 - .065 * e), (.075 + .03 * e, s_ * (r_ + .055), -.03 - .10 * e)] for e in np.linspace(0, 1, 4)])
    for P in strips:
        P = np.array(P, float); closed = P.shape[1] == 14; UV = np.stack(side(P[..., 0], P[..., 2]), -1); UV = np.concatenate([UV, UV[:, :1]], 1) if closed else UV
        b.grid((P * L).tolist(), mat, closed, uv=UV)
    e = float(outline(k, .405)[0])
    for s_ in (-1, 1): b.ball(.405 * L, s_ * .40 * float(sum(outline(k, .405))) / 2 * .90 * L, (.28 * e + .004) * L, .013 * L, .008 * L, .013 * L, 'c_0a0a0b', 8, 5)
    return b.mesh(name)


def turtle_paint():
    """Seen from above: horn plates on the shell, scales on the skin."""
    v, u = np.mgrid[0:N, 0:N] / N; x, y = u * 2.2 - 1.1, v * 2.2 - 1.1
    P = [(.44 - .21 * i, 0) for i in range(5)] + [(.33 - .22 * i, s * .235) for i in range(4) for s in (-1, 1)] + [(.50 * math.cos(a), .40 * math.sin(a)) for a in np.arange(24) * 2 * pi / 24]
    d = np.sort(np.stack([np.hypot(x - a, (y - b_) * (.8 if abs(b_) < .3 and abs(b_) > 0 else 1.)) + (.0 if i < 13 else .035) for i, (a, b_) in enumerate(P)]), 0); near = np.argmin(np.stack([np.hypot(x - a, y - b_) + (0 if i < 13 else .035) for i, (a, b_) in enumerate(P)]), 0); edge = smooth(.0, .022, d[1] - d[0])
    c0 = np.array(P)[near]; ang = np.arctan2(y - c0[..., 1], x - c0[..., 0]); streak = .5 + .5 * np.sin(ang * 13 + 5 * fbm(1.4)[:N, :N] + near)
    shell = lerp(np.array((.16, .09, .035)), np.array((.62, .42, .17)), (streak * .75 * smooth(0, .12, d[0]))[..., None]) * (.25 + .75 * edge)[..., None]
    g = cells_edge()[:N, :N]; w = cells_edge()[(np.arange(N) * 5) % N][:, (np.arange(N) * 5) % N]; skin_ = lerp(np.array((.70, .64, .42)), np.array((.20, .20, .13)), smooth(.12, .45, w)[..., None])
    on = smooth(1.03, .99, np.hypot(x / .53, y / .43)); return np.clip(lerp(skin_, shell, on[..., None]) * (.8 + .4 * fbm(1.1)[:N, :N])[..., None], 0, 1), (.016 * edge * on + .008 * smooth(.1, .4, w) * (1 - on))


def manta_paint():
    v, u = np.mgrid[0:N, 0:N] / N; x, y = u * 2.6 - 1.4, (v - .5) * 4.2; g = fbm(1.5)[:N, :N]; h = fbm(1.0, kmin=20)[:N, :N]
    arm = np.exp(-((x - .42 + .42 * np.abs(y)) / .13) ** 2) * smooth(.14, .34, np.abs(y)) * smooth(1.15, .6, np.abs(y)); top = lerp(np.array((.045, .055, .070)), np.array((.62, .66, .68)), (arm * (.6 + .5 * g))[..., None]) * (.6 + .5 * g + .35 * h)[..., None]
    rim = smooth(.95, 1.9, np.abs(y) + .25 * np.maximum(0, -x)); under = lerp(np.array((.80, .82, .80)), np.array((.16, .18, .20)), rim[..., None])
    for i in range(5): under = under * (1 - .75 * np.exp(-((x - .34 + .085 * i + .10 * np.abs(y)) / .011) ** 2) * smooth(.12, .16, np.abs(y)) * smooth(.40, .35, np.abs(y)))[..., None]
    q = np.random.default_rng(5)
    for a, b_, w in zip(q.uniform(-.45, .1, 26), q.uniform(-.5, .5, 26), q.uniform(.012, .045, 26)): under = under * (1 - .85 * smooth(w, w * .6, np.hypot(x - a, y - b_)))[..., None]
    return np.clip(top, 0, 1), np.clip(under * (.85 + .3 * g)[..., None], 0, 1)


def from_above(me, mats, x0, w, h):
    """Lays the picture of an animal on it from above."""
    ix = {i for i, m in enumerate(me.materials) if m.name.split('.')[0] in mats}; uv = me.uv_layers[0].data
    for p in me.polygons:
        if p.material_index in ix:
            for l in p.loop_indices: c = me.vertices[me.loops[l].vertex_index].co; uv[l].uv = ((c.x - x0) / w, c.y / h + .5)
    return me


def whaleshark_paint():
    """Seen from above: slate skin with rows of pale spots and thin bars."""
    v, u = np.mgrid[0:N, 0:N] / N; x, y = u * 1.3 - .75, (v - .5) * .7
    a, b_ = (x * 26 + .5 * (np.floor(y * 40) % 2)) % 1 - .5, (y * 40) % 1 - .5
    spots = smooth(.34, .24, np.hypot(a, b_)) * smooth(.62, .3, np.abs(x + .05)); bars = smooth(.07, .03, np.abs((x * 13) % 1 - .5)) * .5
    return lerp(np.array((.085, .13, .17)), np.array((.70, .76, .74)), np.maximum(spots, bars)[..., None]) * (.7 + .5 * fbm(1.2)[:N, :N])[..., None]


def whaleshark():
    """One unit long, nose towards +x; the browser and the .blend scale it to 8 to 11 m."""
    b = B()
    b.hull([(-.62, .008, .015, .055), (-.5, .022, -.012, .058), (-.35, .045, -.045, .070), (-.15, .080, -.080, .088), (.08, .105, -.092, .098), (.28, .112, -.082, .082), (.40, .108, -.060, .058), (.46, .092, -.040, .036), (.48, .07, -.02, .016)], 'whaleshark', 2.2, 32)
    b.hull([(-.40, .02, -.047, -.03), (-.15, .060, -.0865, -.06), (.08, .086, -.099, -.06), (.28, .092, -.088, -.05), (.44, .07, -.05, -.03)], 'raybelly', 2.2, 24)
    for s in (-1, 1): flipper(b, (.20, s * .09, -.05), (.03, s * .30, -.10), .13, 'whaleshark', .016); flipper(b, (-.25, s * .05, -.03), (-.32, s * .10, -.055), .05, 'whaleshark', .01); b.ball(.42, s * .100, -.012, .008, .006, .008, 'c_0a0a0b', 8, 6)
    fin = lambda P, w: b.grid([[(x, y * w, z) for x, z in P] for y in (-1, 1)] + [[(x, -w, z) for x, z in P]], 'whaleshark', True)
    fin([(-.02, .085), (-.10, .195), (-.13, .19), (-.13, .08)], .006); fin([(-.33, .065), (-.37, .11), (-.39, .06)], .005)
    fin([(-.57, .035), (-.72, .21), (-.755, .205), (-.66, .035), (-.71, -.07), (-.685, -.075)], .006)
    return from_above(b.mesh('WhaleShark'), ('whaleshark',), -.75, 1.3, .7)


def jelly():
    b = B()
    b.lathe([(.50, -.05), (.52, .04), (.46, .20), (.32, .34), (.14, .41), (.01, .42)], 'jelly', n=28); b.lathe([(.44, .0), (.36, .16), (.2, .25), (.01, .28)], 'jelly', n=24)
    for i in range(4): a = i * pi / 2; b.ball(.15 * math.cos(a), .15 * math.sin(a), .17, .10, .10, .05, 'jellycore', 12, 8)
    for i in range(18): a, L = i * 2 * pi / 18, .9 + .5 * ((i * 7) % 5) / 4; b.tube([(.49 * math.cos(a) * (1 - .25 * t), .49 * math.sin(a) * (1 - .25 * t) + .05 * math.sin(t * 9 + i), -.04 - L * t) for t in np.linspace(0, 1, 7)], .006, 'jelly', 4)
    for i in range(5): a = i * 1.257; b.grid([[(.10 * math.cos(a) + w * .06 * math.cos(t * 8 + i), .10 * math.sin(a) + w * .06 * math.sin(t * 8 + i), .12 - 1.05 * t) for w in (-1, 0, 1)] for t in np.linspace(0, 1, 14)], 'jellycore')
    return b.mesh('Jelly')


def shipwreck():
    """An iron river steamer, 44 m, bow towards +x: holed plates on bare ribs, broken deck, leaning funnel."""
    q = np.random.default_rng(12); b = B(); S_ = np.linspace(-1, 1, 67); T = np.linspace(0, 1, 13)
    wide, keel, top = (lambda s: 4.6 * max(0, 1 - abs(s) ** (3.2 if s > 0 else 5)) ** .62 + .05), (lambda s: 2.6 * abs(s) ** 7), (lambda s: 5.6 + 1.7 * s * s)
    at = lambda s, t, k=1.: (s * 22 + (1.6 * t if s > .97 else 0), wide(s) * t ** .42 * k, keel(s) + (top(s) - keel(s)) * t)
    for e in (-1, 1):
        for i in range(66):
            for j in range(12):
                s, t = S_[i], T[j]; hole = math.sin(s * 9 + e * 2) * math.sin(t * 5 + s * 4 + e) + .35 * q.random()
                if hole > .74 and .15 < t < .95: continue
                p = [at(S_[i], T[j]), at(S_[i + 1], T[j]), at(S_[i + 1], T[j + 1]), at(S_[i], T[j + 1])]
                b.face([(x, e * y + q.uniform(-.02, .02), z) for x, y, z in (p if e < 0 else p[::-1])], 'hull')
        for s in S_[2:-2:3]: b.tube([(x, e * y, z) for x, y, z in (at(s, t, .97) for t in T[1:])], .09, 'hull', 5)
        b.tube([(x, e * y, z) for x, y, z in (at(s, 1) for s in S_)], .13, 'hull', 6)
        for s in S_[4:-4:4]:
            if q.random() < .7: x, y, z = at(s, 1, .97); b.tube([(x, e * y, z), (x + q.uniform(-.2, .2), e * y, z + 1.05)], .035, 'hull', 5)
    for i in range(74):      # deck planks, many gone
        x = -19 + i * .5; w = wide(x / 22) * .96
        if q.random() < .68 and not 3 < x < 9: b.box(x, 0, top(x / 22) - .55, .42, 2 * w, .09, 'drift')
    for x, w, d, z, h in ((-9, 5.2, 11, 5.4, 2.7), (-6, 4.2, 5, 8.1, 2.5)):      # cabins with empty windows
        for e in (-1, 1):
            n = int(d / 1.6)
            for i in range(n):
                x0 = x - d / 2 + (i + .5) * d / n
                b.box(x0, e * w / 2, z, d / n, .1, .9, 'oldwall'); b.box(x0, e * w / 2, z + h - .5, d / n, .1, .5, 'oldwall'); b.box(x0 - d / n / 2, e * w / 2, z, .35, .12, h, 'oldwall')
            b.box(x + e * d / 2, 0, z, .1, w, h * (.95 if e < 0 else .4), 'oldwall')
        b.box(x - .4, 0, z + h, d * .9, w + .9, .12, 'hull')
    b.tube([(-12, 0, 8), (-13.4, .5, 13.6)], .85, 'hull', 18); b.tube([(-13.2, .43, 12.7), (-13.35, .48, 13.3)], .92, 'red', 18)
    b.tube([(13, 0, 5), (13.6, .3, 12), (14.6, 1., 14.5)], [.2, .14, .1], 'drift', 8); b.tube([(13.6, .3, 11), (6, 3.6, 5.4)], .05, 'hull', 5)
    b.tube([(-21.5, 0, 1.2), (-23, 0, 1.2)], .14, 'hull', 8)
    for a in range(4): b.tube([(-23, 0, 1.2), (-23.1, 1.2 * math.cos(a * pi / 2 + .4), 1.2 + 1.2 * math.sin(a * pi / 2 + .4))], [.12, .3], 'hull', 6, flat=.3)
    return b.mesh('Shipwreck')


def arch(name, seed, W, H):
    q = np.random.default_rng(seed); f = q.uniform(0, 6, 6); b = B(); G = []
    for u in np.linspace(0, pi, 34):
        c = np.array((-W * math.cos(u), 1.5 * math.sin(u * 2 + f[0]), H * math.sin(u) ** .8 - 2)); r = 3.1 + 2.6 * abs(math.cos(u)) ** 3; n = np.array((-math.cos(u), 0, math.sin(u) * 1.0)); n /= np.linalg.norm(n)
        G.append([c + (n * math.cos(a) + np.array((0, 1, 0)) * math.sin(a)) * r * (1 + .16 * math.sin(3 * a + 5 * u + f[1]) + .10 * math.sin(7 * a - 9 * u + f[2]) + .07 * math.sin(13 * a + 15 * u + f[3])) for a in np.arange(26) * 2 * pi / 26])
    b.grid(G, 'stone', True); return b.mesh(name)


def flipper(b, root, tip, w, mat, t=.05):
    root, tip = np.array(root, float), np.array(tip, float); d = tip - root; s = np.cross((0, 0, 1), d); s /= np.linalg.norm(s)
    P = [[root + d * u + np.array((-.35 * w * u * u * 2, 0, 0)) + s * math.cos(a) * w * (1 - u * .75) * .5 + np.array((0, 0, math.sin(a) * t * (1 - u * .8))) for a in np.arange(10) * 2 * pi / 10] for u in np.linspace(0, 1, 8)]
    b.grid(P, mat, True); b.face(P[-1], mat)


def turtle():
    b = B(); th, ph = np.linspace(0, pi / 2, 11), np.arange(36) * 2 * pi / 36; wide = lambda a: 1 - .20 * max(0., -math.cos(a)) ** 2      # the shell narrows to the back and has a sharp rim
    b.grid([[(.53 * math.cos(t) * math.cos(a), .43 * math.cos(t) * math.sin(a) * wide(a), .015 + .19 * math.sin(t) ** 1.15 + .012 * math.exp(-(math.sin(a) * math.cos(t) / .12) ** 2) * math.sin(t)) for a in ph] for t in th], 'shell', True)
    b.grid([[(.53 * k * math.cos(a), .43 * k * math.sin(a) * wide(a), .015 - .10 * (1 - k * k) ** .6) for a in ph[::-1]] for k in np.linspace(1, .02, 8)], 'hide', True)
    b.tube([(.40, 0, -.01), (.55, 0, .03), (.66, 0, .055)], [.10, .075, .08], 'shell', 14); b.ball(.73, 0, .065, .125, .078, .078, 'shell', 18, 12); b.ball(.835, 0, .045, .045, .038, .045, 'shell', 12, 8)
    for s in (-1, 1): b.ball(.775, s * .062, .085, .022, .014, .022, 'c_0a0a0b', 10, 7)
    for s in (-1, 1): flipper(b, (.30, s * .28, -.02), (.12, s * 1.0, .16), .27, 'shell'); flipper(b, (-.36, s * .22, -.03), (-.66, s * .46, -.08), .2, 'shell')
    return from_above(b.mesh('Turtle'), ('shell',), -1.1, 2.2, 2.2)


def manta():
    b = B(); n = 33
    for k, m in ((1, 'ray'), (-1, 'raybelly')):
        P = []
        for v in np.linspace(-1, 1, n):
            c = .95 * (1 - abs(v)) ** .75 + .03; lead = .75 - 1.05 * abs(v) ** 1.6 - .1 * math.cos(v * 9) * (abs(v) < .3)
            P.append([(lead - c * u * 1.25, v * 2.0, .55 * abs(v) ** 2 * (1 + .3 * v) + k * .15 * (1 - abs(v)) ** .7 * math.sin(pi * min(1, u * .9 + .02)) ** .7) for u in np.linspace(0, 1, 12)])
        b.grid(P, m)
    b.tube([(-.4, 0, 0), (-1.4, 0, .04), (-2.4, .1, .10)], [.04, .02, .005], 'ray')
    for s in (-1, 1): b.tube([(.62, s * .28, 0), (.92, s * .32, -.04), (1.05, s * .22, -.10)], [.06, .05, .02], 'ray', 8, flat=.5); b.ball(.6, s * .36, .02, .03, .02, .03, 'c_0a0a0b', 8, 5)
    return from_above(b.mesh('Manta'), ('ray', 'raybelly'), -1.4, 2.6, 4.2)


def diver():
    """Swims towards +x, legs in a kick: the body comes from humans.blend, the gear is added here."""
    with bpy.data.libraries.load(os.path.join(HERE, 'humans.blend')) as (src, to): to.meshes = ['DiverBody']
    m = to.meshes[0]; at = json.loads(m['at']); V, F = np.array([v.co for v in m.vertices]), [p.vertices[:] for p in m.polygons]; b = B(); head, nk = np.array(at['head']), np.array(at['neck_01'])
    for k, name in ((0, 'suit'), (1, 'c_9a6a4c')): b.add(V, np.array([f for f, p in zip(F, m.polygons) if p.material_index == k]), name, True)
    c = head + (.075, 0, -.055)      # middle of the face, which looks ahead and a little down
    b.ball(*(c + (.055, 0, .035)), .040, .074, .046, 'aqua', 18, 10); b.tube([c + (.060, .080 * math.cos(a), .035 + .052 * math.sin(a)) for a in np.linspace(0, 2 * pi, 25)], .011, 'c_1a1a1c', 8); b.tube([c + (.05 - .15 * math.sin(a), .088 * math.cos(a), .045) for a in np.linspace(0, pi, 13)], .010, 'c_1a1a1c', 6)
    b.ball(*(c + (.075, 0, -.045)), .032, .036, .030, 'darkmetal', 12, 8)
    z = at['back'] + .10; x0, x1 = at['pelvis'][0] + .02, nk[0] - .06
    b.tube([(x0, 0, z), (x0 + .03, 0, z), (x0 + .08, 0, z), (x1 - .08, 0, z), (x1 - .02, 0, z), (x1 + .01, 0, z), (x1 + .06, 0, z)], [.05, .086, .094, .094, .075, .03, .028], 'yellow', 20)
    b.box((x0 + x1) / 2, 0, z - .145, (x1 - x0) * .9, .27, .07, 'c_1a1a1c')
    for x in (x0 + .12, x1 - .14): b.tube([(x, .100 * math.cos(a), z + .100 * math.sin(a)) for a in np.linspace(0, 2 * pi, 21)], .009, 'c_1a1a1c', 6)
    for s in (-1, 1):      # harness, air hoses, lamp, fins
        sh = np.array(at['upperarm_' + 'lr'[s < 0]]); y = sh[1] * .62
        b.tube(spline([(x1 - .05, y * .7, z - .09), (sh[0] + .085, y, sh[2] + .06), (sh[0] + .06, y, at['front'] - .005), (sh[0] - .12, y * .9, at['front'] - .02), (x0 + .10, y * 1.2, at['front'] + .03)], 14), .020, 'c_1a1a1c', 6)
        ft, ba = np.array(at['foot_' + 'lr'[s < 0]]), np.array(at['ball_' + 'lr'[s < 0]]); d = (ba - ft) / np.linalg.norm(ba - ft); n = np.cross(d, (0, 1, 0)); n /= np.linalg.norm(n)
        b.tube([ft + d * .02, ft + d * .09, ba + d * .06], [.050, .058, .056], 'c_1a1a1c', 12); w = np.linspace(-1, 1, 7)
        b.grid([[ba + d * (.03 + .52 * u) + np.array((0, 1, 0)) * v_ * (.058 + .055 * u) + n * (.012 * math.cos(v_ * 9) - .05 * u * u) - d * .05 * u * v_ * v_ for v_ in w] for u in np.linspace(0, 1, 8)], 'c_1a1a1c')
        for e in (-1, 1): b.tube([ba + d * (.03 + .50 * u) + np.array((0, 1, 0)) * e * (.058 + .055 * u) - n * .05 * u * u for u in np.linspace(0, 1, 6)], .009, 'yellow', 6)
    b.tube(spline([c + (.07, -.03, -.045), c + (.02, -.17, -.02), (nk[0] - .02, -.17, z - .02), (x1 + .04, -.02, z)], 16), .011, 'c_1a1a1c', 8); b.tube(spline([(x1 + .04, .02, z), (x1, .20, z - .10), (x1 - .22, .20, at['front'] + .04)], 14), .010, 'c_1a1a1c', 8)
    b.ball(*(head + (.05, .115, .03)), .035, .018, .018, 'jet', 10, 6)
    return b.mesh('Diver')


def submarine():
    """Bubble craft, nose towards +x, about 9 m."""
    b = B()
    b.hull([(-4.2, .30, -.25, .35), (-3.6, .75, -.55, .75), (-2, 1.25, -.85, 1.1), (0, 1.5, -.95, 1.25), (1.8, 1.35, -.85, 1.05), (3.2, .85, -.6, .55), (4.1, .35, -.35, .1), (4.4, .08, -.2, -.1)], 'white', 2.3, 36)
    b.ball(.9, 0, .55, 2.5, 1.12, 1.02, 'canopy', 36, 18)
    for x in (-.5, .8, 2.): b.tube([(x + .1 * abs(u), 1.16 * math.sin(u) * (1 - .12 * max(0, x - .9)), .56 + 1.04 * math.cos(u) * (1 - .10 * max(0, x - .9) ** 2)) for u in np.linspace(-1.5, 1.5, 15)], .05, 'white', 6)
    for s in (-1, 1):
        flipper(b, (-.6, s * 1.3, -.2), (-2.6, s * 2.9, .1), 1.7, 'white', .10); flipper(b, (-3.3, s * .5, .3), (-4.6, s * 1.5, 1.35), 1., 'white', .07)
        b.tube([(-3.9, s * 1.05, -.1), (-3.6, s * 1.1, -.1), (-1.8, s * 1.2, -.1), (-1.3, s * 1.15, -.1)], [.30, .40, .34, .08], 'white', 18); b.ball(-3.9, s * 1.05, -.1, .08, .27, .27, 'jet', 16, 9)
        b.ball(3.55, s * .55, -.12, .16, .15, .11, 'headlight', 12, 8); b.tube([(-1.5, s * 1.36, .05), (0, s * 1.5, .1), (2, s * 1.33, .05), (3.2, s * .84, 0)], .035, 'jet', 6)
    return b.mesh('Submarine')


def cone():
    b = B(); P = lambda r0, r1: [[(4 + 18 * u, (r0 + (r1 - r0) * u) * math.cos(a), -.3 + (r0 + (r1 - r0) * u) * math.sin(a)) for a in np.arange(24) * 2 * pi / 24] for u in np.linspace(0, 1, 8)]
    for k in (1, .7, .4): b.grid(P(.25 * k, 3.4 * k), 'beam', True)
    return b.mesh('HeadBeam')


def bubbles(name, n, H, spread, trail=False):
    b = B()
    for _ in range(n):
        t = R.random(); r = R.uniform(.015, .045) * (1 + t); s = spread * (.25 + t)
        p = (-4.2 - H * t, R.gauss(0, s), R.gauss(0, s) + t * t * 1.5) if trail else (R.gauss(0, s) + .4 * math.sin(t * 9), R.gauss(0, s), H * t)
        b.ball(*p, r, r, r * .85, 'bubble', 8, 5)
    return b.mesh(name)


def dome(r, garden, trees):
    b = B(); n = 48      # radius r
    b.grid([[(r * math.cos(t) * math.cos(a), r * math.cos(t) * math.sin(a), r * .82 * math.sin(t)) for a in np.arange(n) * 2 * pi / n] for t in np.linspace(0, pi / 2, 18)], 'aqua', True)
    b.lathe([(r + .35, -.6), (r + .35, .25), (r - .1, .4)], 'white', n=48, cap=False); b.lathe([(r - .1, .38), (r * .8, .42), (0.01, .5)], 'grass', n=40)
    for a in np.arange(26) * 2 * pi / 26: b.box(*(np.array(up(a)) * (r - .5)), .4, .25, .25, .1, 'tealbright')
    me = b.mesh(f'Dome{r}')

    def at(x, y, z=0, sc=1.):
        put(me, 'Domes', x, y, z, sc=sc)
        if z > 2: b = B(); b.lathe([(r * .5, 0), (r * .3, z * .5), (r * .95, z)], 'white', n=36); put(b, 'Domes', x, y, sc=1., name='DomeStem')
        for _ in range(int(r * 9)):
            a, q = R.random() * 2 * pi, (r - 1.6) * math.sqrt(R.random()); put(R.choice(garden), 'Domes', x + q * math.cos(a) * sc, y + q * math.sin(a) * sc, z + .4 * sc, R.random() * 6, R.uniform(1.4, 3.6) * sc * (1.3 - q / r))
        for k in range(3): put(trees[k % len(trees)], 'Domes', x + r * .3 * math.cos(k * 2.1) * sc, y + r * .3 * math.sin(k * 2.1) * sc, z + .4 * sc, k, R.uniform(.35, .5) * r / 10 * sc)
    return at


# ---------- seabed ----------
def canal(x):
    return float(np.interp(x, (-108, 34, 66, 84, 100, 118, 136, 200), (-30, -30, -25, -21.5, -22.5, -27, -32, -30)))


def bed(x, y):
    """Silt over the old street: raised banks, a channel along canal(x), and the moat left open west of the bridge."""
    d = abs(y - canal(x)); bank = float(smooth(3.6, 7.5, np.float64(d)))
    h = .12 + 1.0 * bank + .22 * math.sin(x * .43 + y * .31) * math.sin(y * .57 - x * .17) * bank + .07 * math.sin(x * 1.7 + 2 * math.sin(y)) * bank
    north = float(smooth(-22.5, -20, np.float64(y))); fill = float(smooth(6, 16, np.float64(x)) * smooth(206, 196, np.float64(x)))
    h = h * (1 - north * (1 - fill)) - 1.9 * north * (1 - fill)
    h -= .02 * float(smooth(26, 12, np.float64(math.hypot(x - 14, (y + 27) * 1.6))))
    return h * float(smooth(-39.5, -36, np.float64(y))) - .15 * (1 - float(smooth(-39.5, -36, np.float64(y))))


free = lambda x, y, m: np.hypot(*(TUNNEL - (x, y)).T).min() > m
TUNNEL = spline([(12, -62), (13, -50), (20, -41), (34, -36), (45, -30), (52, -21), (60, -15.4), (70, -14.4), (80, -14.4), (92, -15.2), (106, -19), (122, -26), (140, -30.5), (160, -30), (182, -27), (204, -23)], 330)


def tunnel(people):
    b = B(); r = 2.45; z0 = 1.9
    t = np.gradient(TUNNEL, axis=0); q = np.c_[-t[:, 1], t[:, 0]] / np.linalg.norm(t, axis=1)[:, None]
    ring = lambda i, u, k=1.: (TUNNEL[i][0] + q[i][0] * r * k * math.cos(u), TUNNEL[i][1] + q[i][1] * r * k * math.cos(u), z0 + .15 + r * 1.1 * k * math.sin(u))
    b.grid([[ring(i, u) for u in np.linspace(-.12, pi + .12, 21)] for i in range(len(TUNNEL))], 'aqua')
    sec = [(-1.08, -.75), (1.08, -.75), (1.12, .22), (1.0, .22), (1.0, .02), (-1.0, .02), (-1.0, .22), (-1.12, .22)]
    b.grid([[(p[0] + n[0] * r * u, p[1] + n[1] * r * u, z0 + v) for u, v in sec] for p, n in zip(TUNNEL, q)], 'concrete', True, False)
    b.grid([[(p[0] + n[0] * r * u, p[1] + n[1] * r * u, z0 + .04) for u in (-.98, .98)] for p, n in zip(TUNNEL, q)], 'stone')
    for s in (-.93, .93):
        b.tube([(p[0] + n[0] * r * s, p[1] + n[1] * r * s, z0 + .16) for p, n in zip(TUNNEL, q)], .035, 'warm', 5); b.tube([(p[0] + n[0] * r * s, p[1] + n[1] * r * s, z0 + 1.05) for p, n in zip(TUNNEL, q)], .03, 'white', 6)
    dist, last = np.r_[0, np.cumsum(np.linalg.norm(np.diff(TUNNEL, axis=0), axis=1))], -9
    for i, d in enumerate(dist):
        if d - last > 3.6:
            last = d; b.tube([ring(i, u, 1.01) for u in np.linspace(-.1, pi + .1, 25)], .05, 'fish0', 8)
            if int(d / 3.6) % 4 == 2: b.lathe([(.8, -.6), (.6, .2), (.6, z0 - .9), (1.3, z0 - .7)], 'concrete', *TUNNEL[i], 14)
    put(b, 'Tunnel', name='GlassTunnel')
    placed, Q = [], random.Random(7)
    for k in range(130 if people else 0):
        i = int(R.triangular(20, 320, R.choice((60, 150)))); s = R.uniform(-.62, .62); a = math.atan2(t[i][1], t[i][0]) + (pi / 2 if R.random() < .55 else -pi / 2)
        for _ in range(60):      # nobody stands inside somebody else
            at = TUNNEL[i] + q[i] * r * s
            if all(math.dist(at, c) > .62 for c in placed): break
            i, s = Q.randrange(20, 320), Q.uniform(-.62, .62)
        placed.append(at); w = k * 7 % 12; o = put(people[w][k % len(people[w])], 'Tunnel', TUNNEL[i][0] + q[i][0] * r * s, TUNNEL[i][1] + q[i][1] * r * s, z0 + .05, a + R.uniform(-.3, .3), R.uniform(.96, 1.03)); dye(o, w, k)
    for i in range(6, 325, 12):      # soft light on the walkers
        l = bpy.data.lights.new('TunnelLamp', 'POINT'); l.energy, l.color, l.shadow_soft_size = 45, (1, .86, .66), .5
        o = bpy.data.objects.new('TunnelLamp', l); o.location = (*TUNNEL[i], z0 + 2.45); o.visible_camera = o.visible_glossy = o.visible_transmission = False; collection('Tunnel').objects.link(o)
    for i, a in ((0, 0), (-1, 0)): b = B(); b.lathe([(3.4, -.3), (3.4, 1.9), (3.6, 1.95), (3.6, 2.1)], 'concrete', n=28); b.grid([[(3.3 * math.cos(e) * math.cos(c), 3.3 * math.cos(e) * math.sin(c), 2 + 3.4 * math.sin(e)) for c in np.arange(28) * 2 * pi / 28] for e in np.linspace(0, pi / 2, 9)], 'aqua', True); put(b, 'Tunnel', *TUNNEL[i], name='TunnelEnd')


# ---------- water, light, picture finish ----------
def water_world():
    """What the water looks like in every direction: dark below, the bright moving surface above."""
    w = bpy.data.worlds.new('Sea'); w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); K = nt.links.new
    def M(op, a, b=0., c=None, clamp=False):
        n = node(nt, 'ShaderNodeMath', operation=op, use_clamp=clamp)
        for k, v in zip(n.inputs, (a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): k.default_value = v
            else: K(v, k)
        return n.outputs[0]
    def mix(f, a, b, kind='MIX'):
        n = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type=kind)
        for k, v in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float, tuple)): k.default_value = v
            else: K(v, k)
        return n.outputs[2]
    tc, xyz = node(nt, 'ShaderNodeTexCoord'), node(nt, 'ShaderNodeSeparateXYZ'); K(tc.outputs['Generated'], xyz.inputs[0])
    z = xyz.outputs[2]; el = M('MAXIMUM', z, .02)
    flat = node(nt, 'ShaderNodeCombineXYZ'); K(M('DIVIDE', xyz.outputs[0], el), flat.inputs[0]); K(M('DIVIDE', xyz.outputs[1], el), flat.inputs[1])
    waves = []
    for scale, detail, dist in ((4.5, 6, 1.4), (15., 4, .8)):
        n = node(nt, 'ShaderNodeTexNoise'); K(flat.outputs[0], n.inputs['Vector']); n.inputs['Scale'].default_value, n.inputs['Detail'].default_value, n.inputs['Distortion'].default_value = scale, detail, dist
        waves.append(M('POWER', M('SUBTRACT', 1, M('MULTIPLY', M('ABSOLUTE', M('SUBTRACT', n.outputs[0], .5)), 5.5), clamp=True), 3.))      # bright creases
    s = (math.cos(math.radians(SUN[1])) * up(math.radians(SUN[0]))[0], math.cos(math.radians(SUN[1])) * up(math.radians(SUN[0]))[1], math.sin(math.radians(SUN[1])))
    dot = node(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT'); K(tc.outputs['Generated'], dot.inputs[0]); dot.inputs[1].default_value = s
    near = M('POWER', M('MAXIMUM', dot.outputs['Value'], 0), 5)
    deep = mix(M('MULTIPLY_ADD', z, 1.6, .12, True), (.0035, .030, .062, 1), (.010, .135, .20, 1))
    glow = mix(near, deep, (.10, .50, .58, 1))
    seen = M('MULTIPLY', M('POWER', M('MULTIPLY_ADD', z, 2.6, -.50, True), 1.7), M('MULTIPLY_ADD', near, 1.5, .10))      # waves only show overhead
    col = mix(M('MULTIPLY', seen, M('ADD', waves[0], M('MULTIPLY', waves[1], .5)), clamp=True), glow, (.48, 1.1, 1.15, 1))
    bg, out = node(nt, 'ShaderNodeBackground'), node(nt, 'ShaderNodeOutputWorld'); K(col, bg.inputs[0]); lp = node(nt, 'ShaderNodeLightPath'); K(M('MULTIPLY_ADD', lp.outputs['Is Diffuse Ray'], 1.3, 1.), bg.inputs[1])      # scattered light fills the shade
    K(bg.outputs[0], out.inputs[0])
    w.mist_settings.start, w.mist_settings.depth, w.mist_settings.falloff = 0, 2500, 'LINEAR'
    return w


def sunlight(col):
    l = bpy.data.lights.new('Sea sun', 'SUN'); l.energy, l.color, l.angle = 7., (.86, 1, .93), math.radians(.22)
    o = bpy.data.objects.new('Sea sun', l); o.rotation_euler = (math.radians(90 - SUN[1]), 0, math.radians(SUN[0] + 90)); col.objects.link(o)
    m = bpy.data.materials.new('caustics'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); K = nt.links.new      # a sheet at the surface that only shadows see: it writes the light pattern on the city
    geo, tr, out = node(nt, 'ShaderNodeNewGeometry'), node(nt, 'ShaderNodeBsdfTransparent'), node(nt, 'ShaderNodeOutputMaterial')
    warp, add, sc = node(nt, 'ShaderNodeTexNoise'), node(nt, 'ShaderNodeMixRGB', blend_type='ADD'), []
    warp.inputs['Scale'].default_value = .16; add.inputs[0].default_value = 3.2; K(geo.outputs['Position'], warp.inputs['Vector']); K(geo.outputs['Position'], add.inputs[1]); K(warp.outputs['Color'], add.inputs[2])
    for scale in (.24, .41):
        v = node(nt, 'ShaderNodeTexVoronoi', feature='SMOOTH_F1'); v.inputs['Scale'].default_value = scale; v.inputs['Smoothness'].default_value = .35; K(add.outputs[0], v.inputs['Vector'])
        p = node(nt, 'ShaderNodeMath', operation='POWER'); K(v.outputs['Distance'], p.inputs[0]); p.inputs[1].default_value = 2.6; sc.append(p.outputs[0])
    s = node(nt, 'ShaderNodeMath', operation='ADD'); K(sc[0], s.inputs[0]); K(sc[1], s.inputs[1])
    r = node(nt, 'ShaderNodeMapRange'); K(s.outputs[0], r.inputs[0]); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .10, 1.0, .10, 1.
    K(r.outputs[0], tr.inputs[0]); K(tr.outputs[0], out.inputs[0]); TILE['caustics'] = (1, 1)
    b = B(); b.face([(-1500, -1500, 0), (1500, -1500, 0), (1500, 1500, 0), (-1500, 1500, 0)], 'caustics'); g = put(b, 'Sea', z=185, name='CausticSheet')
    g.visible_camera = g.visible_diffuse = g.visible_glossy = g.visible_transmission = g.visible_volume_scatter = False


def finish(s):
    """Water between the eye and the city: red goes first, then green; far things turn into the colour of the water behind them. Then sun shafts and bloom."""
    ng = bpy.data.node_groups.new('Finish Sea', 'CompositorNodeTree'); ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); K = ng.links.new
    def m(op, a, b, clamp=False):
        n = node(ng, 'ShaderNodeMath', operation=op, use_clamp=clamp)
        for k, v in zip(n.inputs, (a, b)):
            if isinstance(v, (int, float)): k.default_value = v
            else: K(v, k)
        return n.outputs[0]
    def mix(kind, a, b, f=1.):
        n = node(ng, 'ShaderNodeMix', data_type='RGBA', blend_type=kind)
        for k, v in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float, tuple)): k.default_value = v
            else: K(v, k)
        return n.outputs[2]
    rl, sky = node(ng, 'CompositorNodeRLayers'), node(ng, 'CompositorNodeRLayers'); rl.scene = sky.scene = s; sky.layer = 'Sky'
    calm = []
    for k in ('Environment', 'Mist'):      # clear glass and bubbles leave grain in these passes
        n = node(ng, 'CompositorNodeDenoise'); K(rl.outputs[k], n.inputs['Image']); calm.append(n.outputs[0])
    seen, bare = calm[0], sky.outputs['Image']
    alpha = m('SUBTRACT', 1, m('DIVIDE', seen, m('MAXIMUM', bare, 1e-5), True), True)
    dist = m('MULTIPLY', m('DIVIDE', m('SUBTRACT', calm[1], m('SUBTRACT', 1, alpha)), m('MAXIMUM', alpha, .01), True), m('MULTIPLY', m('MULTIPLY', alpha, 12, True), 2500))      # no distance where only a light beam crosses open water
    clear = node(ng, 'CompositorNodeCombineColor')
    for i, k in enumerate((.0040, .0015, .0011)): K(m('EXPONENT', m('MULTIPLY', dist, -k), 0), clear.inputs[i])
    soft = node(ng, 'CompositorNodeBlur'); K(bare, soft.inputs['Image']); size = s.render.resolution_x * .09
    soft.inputs['Size'].default_value = (size, size)
    solid = mix('SUBTRACT', rl.outputs['Image'], seen)
    fog = mix('MULTIPLY', mix('MULTIPLY', mix('SUBTRACT', (1, 1, 1, 1), clear.outputs[0]), soft.outputs[0]), alpha)
    beams = node(ng, 'CompositorNodeRLayers'); beams.scene = s; beams.layer = 'Rays'
    depth = m('SUBTRACT', 1, m('MULTIPLY', alpha, m('EXPONENT', m('MULTIPLY', dist, -.0075), 0)))
    full = mix('ADD', mix('ADD', mix('MULTIPLY', solid, clear.outputs[0]), fog), seen)
    rays = node(ng, 'CompositorNodeGlare'); rays.inputs['Type'].default_value = 'Sun Beams'
    K(mix('MULTIPLY', mix('SUBTRACT', bare, soft.outputs[0]), mix('ADD', m('SUBTRACT', 1, alpha), (.25, .25, .25, 1))), rays.inputs['Image'])
    rays.name = 'Rays'
    for k, v in (('Threshold', .0), ('Strength', 1.), ('Maximum', 50.), ('Size', .8)):
        if k in rays.inputs: rays.inputs[k].default_value = v
    g, out = node(ng, 'CompositorNodeGlare'), node(ng, 'NodeGroupOutput'); g.inputs['Type'].default_value = 'Bloom'
    g.inputs['Threshold'].default_value, g.inputs['Strength'].default_value, g.inputs['Size'].default_value = 1., .45, .5
    K(mix('ADD', mix('ADD', full, mix('MULTIPLY', mix('SUBTRACT', beams.outputs['Image'], beams.outputs['Environment']), depth)), rays.outputs['Glare'], 2.2), g.inputs['Image']); K(g.outputs['Image'], out.inputs[0])
    s.compositing_node_group = ng


# ---------- build ----------
CUT, TRIMMED = set(), {}      # objects whose mesh was trimmed; which faces went, as [first, count] runs


def cut(ob, inside):
    """Drop the loose pieces of a mesh whose centre satisfies inside(x, y)."""
    CUT.add(ob.name); bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table(); seen, dead = set(), []
    for v in bm.verts:
        if v.index in seen: continue
        part, todo = [], [v]; seen.add(v.index)
        while todo:
            a = todo.pop(); part.append(a)
            for e in a.link_edges:
                c = e.other_vert(a)
                if c.index not in seen: seen.add(c.index); todo.append(c)
        c = ob.matrix_world @ (sum((a.co for a in part), Vector()) / len(part))
        if inside(c.x, c.y): dead += part
    runs = []
    for i in sorted({f.index for v in dead for f in v.link_faces}):
        if runs and i == sum(runs[-1]): runs[-1][1] += 1
        else: runs.append([i, 1])
    TRIMMED[ob.name] = dict(faces=len(bm.faces), runs=runs)
    bmesh.ops.delete(bm, geom=dead, context='VERTS'); bm.to_mesh(ob.data); bm.free(); return len(dead)


ASSETS = os.path.join(HERE, 'web', 'assets')


def build():
    t0 = time.time(); D = bpy.data; ob = D.objects; mesh = lambda n: D.meshes[n]
    if WEB:      # start from the land city the browser already loads
        S = bpy.context.scene; D.batch_remove(list(ob))
        for f in ('city', 'towers'): bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, f + '.glb'))
        for o in ob: o.rotation_mode = 'XYZ'
        bpy.context.view_layer.update(); before = {o.name: o.matrix_world.copy() for o in ob}
    else:
        S = D.scenes['Dusk']; bpy.context.window.scene = S; before = {}
        for n in ('Day', 'Night'): D.scenes.remove(D.scenes[n])
        S.name = 'Underwater'
    people = []
    if not WEB:      # the visitors, frozen in five moments each
        with D.libraries.load(os.path.join(HERE, 'humans.blend')) as (src, to): to.meshes = [n for n in src.meshes if n.startswith('Folk')]
        people = [[m for m in to.meshes if m.name.split('.')[0] in {f'Folk{i}_{p}' for p in STILLS}] for i in range(12)]; assert all(people)
    trees = [mesh('Tree_A'), mesh('Tree_C')]
    gone = {'Mist', 'People', 'Market', 'Traffic', 'Lanterns', 'Aircraft', 'Boats', 'Promo cameras', 'Cameras'}

    drop = [o for c in S.collection.children if c.name in gone for o in c.all_objects]
    yards = [(*o.location.xy, i) for i, o in enumerate(ob) if o.name.startswith('Tree_Yard') and math.hypot(o.location.x - 60, o.location.y) < 460]
    drop += [o for o in ob if o.name.startswith(('Stall', 'FoodCart', 'Vendor', 'Seated', 'Monk', 'Street', 'Parked', 'Buffalo', 'Haystack', 'MooredBoat', 'MarketBoat', 'MeditationPath', 'SoiWalls', 'SoiGround', 'SoiPoles', 'Fields', 'FieldHut', 'River', 'Tree_Yard', 'Tree_Farm', 'LightStrings', 'Shophouse', 'BladeSign', 'Sign_', 'Tree_Lights', 'Skywalks', 'Sun ', 'ProjectedMotifs', 'Lotus', 'Tung', 'Tower_Fall', 'Tower_Timber', 'Tower_White', 'Tower_Garden'))]
    drop += [o for o in ob if o.type == 'LIGHT' and o.name.startswith('Glow') and (o.location.y < -6 or o.location.z > 14)]
    drop += [o for o in ob if o.name.startswith(('Tree_', 'Palm')) and (-60 < o.location.y < -1 and -120 < o.location.x < 420 or 240 < o.location.x < 400 and -20 < o.location.y < 140)]
    drop += [o for o in ob if o.name.startswith('Singha') and o.location.y < 0]
    lanes = ob['SoiGround'].data.copy()
    D.batch_remove({o for o in drop if o.name != 'RiverBridge'})
    cut(ob['SkyBridges'], lambda x, y: x > 165 and y < 93)
    for n in ('Tower_Horn_A', 'Tower_Horn_B', 'Podium', 'SkyBridges'):
        x, y = ob[n].location.x - 110, ob[n].location.y - 128; c, q = math.cos(TURN), math.sin(TURN)
        ob[n].location.x, ob[n].location.y = TWIN[0] + x * c - y * q, TWIN[1] + x * q + y * c; ob[n].rotation_euler.z += TURN
    ob['Tower_Horn_D'].location = (24, 262, 0); ob['Tower_Horn_E'].location = (380, -42, 0); ob['Tower_Horn_E'].rotation_euler.z = -1.6; ob['Tower_Horn_C'].location = (322, 146, 0); ob['Tower_Horn_C'].rotation_euler.z = -1.5; ob['Tower_Horn_C'].scale = (1.25,) * 3; cut(ob['CityWall'], lambda x, y: x > 226 and y > 8)
    e = put(ob['Tower_Horn_E'].data, 'Towers', 292, -104, rot=-1.7)
    old = [o for o in ob if o.name.startswith('LannaHouse') and 200 < o.location.x < 420 and -80 < o.location.y < 130 or o.name.startswith('LannaHouse') and any(math.hypot(o.location.x - a, o.location.y - c) < 32 for a, c, *_ in (WRECK, *ARCHES))]; D.batch_remove(old)
    print('CUT', cut(ob['CityFabric'], lambda x, y: -110 < x < 262 and -69.5 < y < -30 or 180 < x < 400 and -30 < y < 200 or any(math.hypot(x - a, y - c) < 34 for a, c in ((24, 262), (380, -42), (292, -104), (256, -66), WRECK[:2], *((x, y) for x, y, *_ in ARCHES)))), round(time.time() - t0))
    D.batch_remove([o for o in ob if o.name.startswith('LannaHouse') and not free(o.location.x, o.location.y, 12) and o.location.y < -2])      # the land city's houses in the way of the tunnel
    sea_materials()
    for me in D.meshes:      # no water surface at the bottom of the sea: silt fills the moat and the ponds
        for k, m in enumerate(me.materials):
            if m and m.name == 'water': me.materials[k] = material('sand')
    lanes.name = 'SeaLanes'; lanes.materials.append(material('sand')); slot = [m.name for m in lanes.materials]      # the lawns are sand now, and so is much of the lanes
    for p in lanes.polygons:
        if slot[p.material_index] == 'grass' or random.Random(round((p.center.x + 900) / 19) * 997 + round((p.center.y + 420) / 19)).random() < .4: p.material_index = len(slot) - 1
    put(lanes, 'Sea', 0, 0, name='SeaLanes'); b = B()
    for x0, x1, y0, y1 in ((-960, 1040, -480, -64), (-960, -121.5, -64, 740), (246.5, 1040, -64, 740), (-121.5, 246.5, 246.5, 740)): b.face([(x0, y0, .008), (x1, y0, .008), (x1, y1, .008), (x0, y1, .008)], 'sand')
    put(b, 'Sea', name='SeaFloor')
    # temple at the end of the street
    for n, x, y, r, sc in (('Chedi_Main', 226, -40, 0, 1.25), ('Chedi_Small', 206, -40, 0, .8), ('Viharn_Gold', 194, -54, -1.2, .8), ('Viharn_Red', 256, -58, -1.35, 1.)): put(mesh(n), 'OldTown', x, y, .1, r, sc)
    for x, y, p in ((206, -32, 4500), (222, -28, 6000), (188, -44, 3500), (240, -40, 4000), (112, 418, 60000), (140, 418, 60000), (98, 440, 40000)):
        l = D.lights.new('TempleGlow', 'POINT'); l.energy, l.color, l.shadow_soft_size = p, (1, .62, .28), .8; o = ob.new('TempleGlow', l); o.location = (x, y, 4 if y < 0 else 66); collection('Sea').objects.link(o)
    # seabed
    b = B(); X, Y = np.arange(-108, 262, .8), np.arange(-40, -2.2, .7); b.grid([[(x, y, bed(x, y)) for y in Y[::-1]] for x in X], 'sand')
    put(b, 'Sea', name='Seabed')
    # ruins
    kinds = [ruin(f'Ruin{i}', w, d, along, k) for i, (w, d, along, k) in enumerate(((9.5, 8, True, .35), (7.6, 8.5, False, .45), (10.5, 8, True, .6), (8, 9, False, .3), (6.6, 7.5, False, .7), (9, 8, True, .5)))]
    x, i = -96., 0
    while x < 186:
        k = kinds[(i * 5 + i // 6) % 6]; w = k_width(k); near = 78 < x < 118
        if x + w < -17 or x > 37: put(k, 'Ruins', x + w / 2, (-28.2 if near else -40.8) + R.uniform(-.8, .3), -.05, pi + R.uniform(-.06, .06)).scale.x = w / (w + 1.4)      # eaves end at the neighbour's wall
        x += w + (R.uniform(.2, 1.6) if i % 5 else 3.5); i += 1
        if near or R.random() < .5 and not -20 < x < 44: put(kinds[(i + 2) % 6], 'Ruins', x - 4, -44 if near else -53, -.05, pi + R.uniform(-.2, .2))
    for x, y, r, k in ((25, -54, 3.0, 0), (35, -49.5, 2.95, 3), (45, -45.5, 3.0, 5), (18, -14.5, .05, 1), (28.5, -13.5, -.08, 2), (39, -15, .06, 0), (49.5, -13, -.05, 3), (24, -4.8, .1, 4), (110, -5.6, .05, 1), (119, -7, -.04, 2), (128, -13, .05, 5), (138, -14, -.05, 1), (148, -13, .08, 2), (158, -14, 0, 3), (168, -13, .05, 0), (178, -14, -.06, 4), (188, -13, .04, 5)):
        put(kinds[k], 'Ruins', x, y, bed(x, y - 1) - .15, r)
    piles = [rubble(f'Rubble{i}', r, n, w) for i, (r, n, w) in enumerate(((2.6, 90, .75), (3.4, 130, .45), (2., 70, .15), (3., 110, .9)))]
    for _ in range(150):
        x = R.uniform(-100, 200); side = R.random() < .6; y = canal(x) + (-R.uniform(5, 8) if side else R.uniform(5, 9))
        if not (side or 8 < x < 200) or not free(x, y, 3.6) or abs(x - 14) < 20 and abs(y + 26) < 7: continue
        put(R.choice(piles), 'Ruins', x, y, bed(x, y) - .06, R.random() * 6, R.uniform(.6, 1.15))
    put(bridge(), 'Ruins', 14, -26.5, .15, -.13)
    tunnel(people)
    b = B()      # the gate is shut
    for i in range(12): b.box(92 - 2.75 + i * .5, -.9 + R.uniform(-.03, .03), .1, .47, .16, 6.3, 'drift')
    for z in (.7, 3.1, 5.6): b.box(92, -1.02, z, 5.6, .12, .3, 'darkmetal')
    b.box(92, -.8, 6.4, 6.4, .8, .7, 'drift'); put(b, 'Ruins', name='GateDoor')
    # monorail in a tube
    rail = spline(RAIL_LINE, 420)
    b = B(); b.tube(np.c_[rail, np.full(420, 14.6)][10:400], 3.3, 'aqua', 20)
    for k in range(10, 400, 3): d = rail[k + 1] - rail[k - 1]; a = math.atan2(d[1], d[0]); b.tube([(rail[k][0] - math.sin(a) * 3.35 * math.cos(u), rail[k][1] + math.cos(a) * 3.35 * math.cos(u), 14.6 + 3.35 * math.sin(u)) for u in np.linspace(-.6, pi + .6, 13)], .11, 'white', 5)
    put(b, 'Transit', name='RailTube')
    # reef
    reef = corals(); weeds = [kelp('KelpSmall', 2.2), kelp('KelpMid', 5), kelp('KelpTall', 13)]
    at = dome(9, reef, trees); spots = ((*floor('Aerial', .335, .85), .1, 1.2), (*spot('Gate', .54, .53, 150), 1.), (*spot('Gate', .785, .515, 175), 1.15), (*spot('Bridge', .13, .475, 85), 1.2), (*spot('Bridge', .73, .50, 150), 1.2), (-36, 12, .1, .85), (-4, 16, .1, .7), (-70, 10, .1, .8), (24, 20, .1, .9), (41, 43, .1, .7), (64, 14, .1, .7), (185, 40, .1, 1.1), (118, -58.5, 0, 1.), (208, 14, .1, 1.1), (170, 14, .1, 1.1), (140, 20, .1, 1.), (3, -76, 0, 1.2), (150, 44, 0, .9))
    D.batch_remove({o for o in S.objects if o.name.startswith(('Tree_', 'Palm')) and any(math.hypot(o.location.x - x, o.location.y - y) < 9 * k + 3 for x, y, z, k in spots)})
    for q in spots: at(*q)
    cut(ob['GardenLamps'], lambda x, y: any(z < 2 and math.hypot(x - a, y - c) < 9 * k + 1 for a, c, z, k in spots))
    for _ in range(900):
        x = R.uniform(-105, 205) if R.random() < .5 else R.uniform(-20, 110); y = canal(x) + R.choice((-1, 1)) * R.uniform(4.2, 10)
        if -21.5 < y and not 10 < x < 200: continue
        if abs(x - 14) < 21 and abs(y + 26.5) < 6 or y < -38.5 or not free(x, y, 3.4) or 78 < x < 120 and y < -26: continue
        g = R.choice(reef) if R.random() < .9 or -14 < x < 40 or 66 < x < 100 else R.choice(weeds[:2]); put(g, 'Reef', x, y, bed(x, y) - .05, R.random() * 6, R.uniform(.5, 1.5))
    for _ in range(420):      # moat banks and the wall top
        x = R.uniform(-105, 225); k = R.random(); y, z = (R.uniform(-5.5, -2.4), .0) if k < .45 else (R.uniform(-23.5, -21.6), .0) if k < .75 else (R.choice((-1.2, .1, 1.2)), 5.2)
        if abs(x - 92) < 12 or abs(x + 15) < 12 or k < .75 and 8 < x < 200 and y < -6: continue
        put(R.choice(reef), 'Reef', x, y, z, R.random() * 6, R.uniform(.5, 1.7) * (.6 if z > 1 else 1))
    o = put(shipwreck(), 'Ruins', WRECK[0], WRECK[1], -1.1, name='Shipwreck'); o.rotation_euler = (.30, -.05, .55)
    for i, (x, y, w, h, a) in enumerate(ARCHES): put(arch(f'RockArch{i}', 5 + i, w, h), 'Ruins', x, y, 0, a)
    q = random.Random(31)      # own dice
    for x, y, _ in yards:      # kelp woods and coral gardens where the city's gardens were
        if any(math.hypot(x - a, y - c) < 30 for a, c, *_ in (WRECK, *ARCHES)): continue
        if (k := q.random()) < .42: [put(weeds[q.choice((1, 2, 2))], 'Reef', x + q.uniform(-2, 2), y + q.uniform(-2, 2), 0, q.random() * 6, q.uniform(.6, 1.1)) for _ in range(3)]
        elif k < .8: [put(q.choice(reef), 'Reef', x + q.uniform(-2.5, 2.5), y + q.uniform(-2.5, 2.5), 0, q.random() * 6, q.uniform(1.4, 3.2)) for _ in range(4)]
    for a, c, r, n in ((*WRECK, 60), *((x, y, 13, 26) for x, y, *_ in ARCHES)):
        for _ in range(n): t_, d_ = q.random() * 6.3, r * q.uniform(.75, 1.25); put(q.choice(reef + weeds[:2]), 'Reef', a + d_ * math.cos(t_), c + d_ * math.sin(t_), 0, q.random() * 6, q.uniform(.9, 2.6))
    dg = bpy.context.evaluated_depsgraph_get(); bpy.context.view_layer.update(); dg.update()
    roofs = 0
    for cx, cy, r, n, sc in ((-56, 66, 20, 60, 1.6), (17, 54, 18, 50, 1.6), (-84, 34, 17, 60, 1.6), (-62, 24, 9, 30, 1.2), (-34, 112, 16, 25, 1.7), (112, 27, 12, 20, 1.4)):      # corals on the temple roofs
        for _ in range(n):
            ok, p, nrm, _, o, _ = S.ray_cast(dg, Vector((cx + R.uniform(-r, r), cy + R.uniform(-r, r), 60)), Vector((0, 0, -1)))
            if ok and o.name.startswith('Viharn') and 5 < p.z < 17: put(R.choice(reef), 'Reef', *p, R.random() * 6, R.uniform(.7, 1.5) * sc); roofs += 1
    for x, y, k, sc in ((-3.5, -28.4, 1, .75), (-6, -37, 1, .8), (4, -38, 0, 1.4), (69, -16.5, 1, .8), (72, -9, 1, .9), (77, -33.8, 1, .7), (74.5, -35.4, 1, .8), (90, -36, 1, 1), (110, -36, 1, 1.1)): put(weeds[k], 'Reef', x, y, bed(x, y) - .1, R.random() * 6, sc)
    for _ in range(90): 
        a, q, k = R.random() * 6.3, R.uniform(30, 105), R.uniform(1.6, 3.4); x, y = 125 + q * math.cos(a), 440 + q * math.sin(a); ok, p, _, _, o, _ = S.ray_cast(dg, Vector((x, y, 150)), Vector((0, 0, -1)))
        if ok and o.name.startswith(('HillTree', 'Mountains')) and p.z > 4 and not (abs(x - 115) < 32 and y < 400): put(weeds[2], 'Reef', x, y, p.z - 3, a, k)
    for _ in range(60): put(weeds[2], 'Reef', R.uniform(-110, 230), R.uniform(8, 225), 0, R.random() * 6, R.uniform(.5, 1.))
    # foreground of each camera
    def front(shot, u, v, su, sv, n, kinds, lo, hi):
        for _ in range(n):
            x, y = floor(shot, R.gauss(u, su), max(.80, R.gauss(v, sv))); o = put(R.choice(kinds), 'Reef', x, y, bed(x, y) - .06, R.random() * 6, R.uniform(lo, hi))
            if not free(x, y, 3): ob.remove(o)      # nothing inside the glass tunnel
    front('Bridge', .06, .98, .07, .06, 44, reef, .45, .95); front('Bridge', .90, .99, .07, .05, 12, piles, .5, .75); front('Bridge', .42, 1.0, .03, .03, 6, reef, .4, .8); front('Bridge', .04, .90, .02, .02, 3, weeds[:1], .8, 1.1)
    front('Gate', .10, .97, .08, .05, 54, reef, .5, 1.05); front('Gate', .30, .92, .04, .03, 5, piles[2:3], .3, .5); front('Gate', .035, .88, .012, .02, 3, weeds[:1], 1., 1.4); front('Gate', .90, .97, .06, .04, 12, piles, .6, .9); front('Gate', .98, .93, .03, .03, 10, reef, .6, 1.2)
    def mound(shot, u, v, d, rad, n, kinds, lo, hi, tall=(), k=.5):
        c = spot(shot, u, v, d); b = B(); b.ball(c[0], c[1], c[2] - rad * 1.1, rad * 1.25, rad * 1.25, rad * 1.1, 'sand', 34, 18); made = [put(b, 'Reef', name='Outcrop')]
        for i in range(n + len(tall)):
            q, a = rad * .95 * math.sqrt(R.random()) * (i < n or .4), R.random() * 2 * pi; m, w = (R.choice(kinds), R.uniform(lo, hi)) if i < n else (weeds[tall[i - n]], R.uniform(k, k * 1.4))
            made.append(put(m, 'Reef', c[0] + q * math.cos(a), c[1] + q * math.sin(a), c[2] - rad * 1.1 * (1 - math.sqrt(1 - (q / rad / 1.25) ** 2)) - .04 * w, R.random() * 6, w))
        if not free(c[0], c[1], 2.5 + rad * .6): D.batch_remove(made); print('MOUND in the tunnel, left out', shot, u)
    if not WEB: mound('Aerial', .02, 1.03, 24, 5, 90, reef, 1., 2.1, (1, 1, 2, 2), .55)
    mound('Gate', .07, 1.03, 8.5, 1.9, 90, reef, .38, .85, (0, 0, 0), .7); mound('Gate', .97, 1.06, 9.5, 1.9, 16, piles[:2] + reef[:2], .35, .6, (0, 0), .8)
    mound('Bridge', .07, 1.05, 8, 1.7, 90, reef, .35, .75, (0, 0), .7); mound('Bridge', .93, 1.08, 9, 2.1, 18, piles[:2] + reef[:2], .35, .6, (0,), .6)
    grown = 0
    bush = B(); [bush.clump(R.uniform(-1.5, 1.5), R.uniform(-1.5, 1.5), -1.4 * k, 1.9 - .22 * k, 230, .55, .8) for k in range(5)]; bush = bush.mesh('HangingGreen'); green = 0
    for n, u0, u1, v0, v1 in (('Gate', 0, .5, 0, .5), ('Gate', .53, .9, 0, .5), ('Bridge', .25, .6, 0, .45), ('Bridge', .6, .9, 0, .45), ('Aerial', .15, .3, .1, .5), ('Aerial', .65, 1, .03, .5)):
        for _ in range(170):
            p = Vector(SHOTS[n][0]); ok, q, nrm, _, o, _ = S.ray_cast(dg, p + (d := Vector(spot(n, R.uniform(u0, u1), R.uniform(v0, v1), 1.)) - p) * 5, d)
            if ok and o.name.startswith(('Tower_Horn', 'Podium')) and math.sin(q.x * .13 + q.y * .17) + math.sin(q.z * .05 + q.y * .1) > -.3: put(bush, 'Reef', *q, R.random() * 6, R.uniform(.7, 1.5)); green += 1
    for _ in range(620):      # reef taking over the temple gardens
        x, y = R.uniform(-95, 80), R.uniform(3, 60); ok, p, nrm, _, o, _ = S.ray_cast(dg, Vector((x, y, 60)), Vector((0, 0, -1)))
        if ok and p.z < .3: put(R.choice(reef), 'Reef', x, y, 0, R.random() * 6, R.uniform(1., 2.8)); grown += 1
        x, y = R.uniform(-95, 80), R.uniform(3, 95); ok, p, nrm, _, o, _ = S.ray_cast(dg, Vector((x, y, 60)), Vector((0, 0, -1)))
        if ok and o.name.startswith('Ground'): put(bush, 'Reef', x, y, .9, R.random() * 6, R.uniform(.35, .75))
    # nothing stands in anything else
    bpy.context.view_layer.update(); room, soft, ivy = Room(), Room(), Room(); inn = lambda c, *n: [o for o in D.collections[c].objects if o.type == 'MESH' and o.name.startswith(n)]
    shells = inn('Domes', 'Dome') + inn('Tunnel', 'GlassTunnel', 'TunnelEnd') + inn('Transit', 'RailTube') + [o for o in inn('Ruins', '') if not o.name.startswith(('Ruin', 'Rubble'))]
    houses = [o for o in ob if o.type == 'MESH' and o.name.startswith('LannaHouse')]; trees = [o for o in ob if o.type == 'MESH' and o.name.startswith(('Tree_', 'Palm')) and o.users_collection[0].name != 'Domes']
    for o in shells + [o for o in ob if o.type == 'MESH' and o.name.startswith(('Viharn', 'Chedi', 'Tower_', 'Podium', 'CityWall', 'CityFabric'))]: room.add(o, .5)
    print('RUINS', room.settle(inn('Ruins', 'Ruin'), steps=(1, 2, 3, 4.5, 6), ok=lambda x, y: free(x, y, 5), box=True, allow=3), '| houses:', room.settle(houses, box=True, allow=10), '| trees:', room.settle(trees, allow=4))
    for o in shells + inn('Ruins', 'Ruin') + trees_left(ob): soft.add(o)
    print('RUBBLE', soft.settle(inn('Ruins', 'Rubble') + inn('Reef', 'Rubble'), (1, .75, .55), (2, 4), lambda x, y: free(x, y, 3.6) and not -4.5 < y < 4.5, allow=0))
    print('REEF', soft.settle(inn('Domes', 'Coral') + inn('Reef', 'Coral', 'Kelp'), (1, .8, .62, .48), slim=.72, allow=3, step=.25), '| ivy:', ivy.settle(inn('Reef', 'HangingGreen'), slim=.5, allow=8))
    # animals
    kindsf = [fish('FishSilver', 0), fish('FishStriped', 1, .36), fish('FishBlue', 2, .46)]
    T, Ma, Di, Su, Co = turtle(), manta(), diver(), submarine(), None if WEB else cone()
    if WEB:
        for n, me in (*((f'Fish{i}', f) for i, f in enumerate(kindsf)), ('Turtle', T), ('Manta', Ma), ('Diver', Di), ('Submarine', Su), ('WhaleShark', whaleshark()), ('Jelly', jelly())): put(me, 'Movers', name='M_' + n)
        return export(S, before)
    def school(x, y, z, n, spread, head, k, sc=1.):
        for _ in range(n): o = put(kindsf[k], 'Life', x + R.gauss(0, spread), y + R.gauss(0, spread), z + R.gauss(0, spread * .45), head + R.uniform(-.3, .3), sc * R.uniform(.7, 1.3)); o.rotation_euler.y = R.uniform(-.15, .15)
    for shot, u, v, d, n, spread, head, k, sc in (('Bridge', .42, .88, 11, 9, .8, -1.3, 0, .9), ('Bridge', .33, .86, 9, 4, .4, -1.5, 2, .8), ('Bridge', .66, .86, 15, 12, 1.6, 1.9, 1, .8), ('Gate', .11, .70, 9, 3, .4, -1.4, 2, .9), ('Gate', .66, .90, 13, 12, 1.1, .4, 1, .9), ('Gate', .42, .82, 11, 4, .5, 1.7, 0, .8), ('Gate', .92, .30, 70, 9, 3, 3.4, 0, 3.), ('Gate', .36, .20, 90, 14, 4, .3, 0, 2.), ('Bridge', .20, .15, 80, 14, 4, .3, 0, 2.), ('Aerial', .04, .34, 120, 30, 9, .4, 0, 4)): school(*spot(shot, u, v, d), n, spread, head, k, sc)
    for a in ((2, -30.5, 1.9, 9, 1.6, .2, 0), (9, -30, 1.4, 7, 1.7, -.3, 0), (-3, -30.6, 3.4, 5, .9, .4, 2), (68.5, -26.5, 5.4, 7, .8, .3, 1), (72, -22, 3.6, 7, 1.2, 2.6, 2), (78, -31.6, 1.7, 14, 1.5, .4, 1), (71, -18, 4.2, 4, .8, .2, 2), (90, -32, 2.2, 14, 2.4, 3, 2)): school(*a)
    for _ in range(30): school(R.uniform(-90, 330), R.uniform(-40, 220), R.uniform(16, 90), R.randint(9, 26), R.uniform(3, 7), R.random() * 6, R.choice((0, 0, 2)), R.uniform(2.2, 4))
    for x, y, z, r, sc in ((*spot('Bridge', .69, .86, 14), 2.6, .8), (*spot('Gate', .69, .79, 14), .3, .8), (*spot('Aerial', .10, .68, 60), .9, 3.2), (-20, 30, 26, 2.2, 3), (60, 10, 20, .4, 3)): put(T, 'Life', x, y, z, r, sc).rotation_euler.y = -.12
    for x, y, z, r, sc in ((*spot('Bridge', .525, .80, 12.5), 2.9, .62), (150, -8, 32, 3.6, 2.4), (10, 5, 24, .3, 3)): put(Ma, 'Life', x, y, z, r, sc).rotation_euler[:2] = (.12, .55) if z < 9 else (.2, 0)
    Ws, Je, q = whaleshark(), jelly(), random.Random(4)
    for x, y, z, r, sc in ((40, 40, 44, 2.6, 11), (70, -70, 26, .7, 9)): put(Ws, 'Life', x, y, z, r, sc)
    for _ in range(34): put(Je, 'Life', q.uniform(-120, 260), q.uniform(-190, 200), q.uniform(9, 38), q.random() * 6, q.uniform(.8, 2.4))
    air, wake = bubbles('BubbleColumn', 70, 11, .22), bubbles('BubbleWake', 90, 7, .10, True)
    for x, y, z, r, p in ((*spot('Bridge', .185, .60, 14), 1.7, -.35), (*spot('Bridge', .34, .61, 27), 2.8, -.3), (*spot('Bridge', .58, .63, 36), .2, -.9), (40, -23, 5.2, .8, -.9), (100, -20, 7, 2.4, -.2), (124, -22, 6.2, .6, -.3)):
        o = put(Di, 'Life', x, y, z, r); o.rotation_euler.y = p; put(air, 'Life', x + .6 * math.cos(r), y + .6 * math.sin(r), z + .3, sc=.8)
        l = D.lights.new('DiveLamp', 'POINT'); l.energy, l.color = 160, (.6, .9, 1); q = ob.new('DiveLamp', l); q.location = (x + 1.3 * math.cos(r), y + 1.3 * math.sin(r), z + .5); collection('Life').objects.link(q)
    for i, (x, y, z, r, sc) in enumerate(((*spot('Gate', .555, .34, 72), -.45, .8), (*spot('Gate', .745, .24, 66), 3.75, 1.05), (*spot('Gate', .92, .23, 110), 3.5, 1.), (*spot('Bridge', .555, .36, 84), -.35, .9), (*spot('Bridge', .77, .20, 78), 3.8, 1.15), (*spot('Aerial', .12, .155, 95), -.55, 1.35), (*spot('Aerial', .20, .275, 120), -.6, 1.), (*spot('Aerial', .41, .295, 130), -.6, 1.), (*spot('Aerial', .81, .17, 110), 4.6, 1.1), (*spot('Aerial', .39, .175, 170), 2.4, 1.), (60, 60, 92, -.1, 1.2), (30, 130, 112, 2.9, 1.3), (150, -60, 90, 3.7, 1.5), (110, 90, 76, .1, 1.2), (230, -20, 74, 3.4, 1.4), (-30, 40, 40, .2, 1.), (40, -12, 1.4, .1, .5), (150, -14, 1.2, 3.2, .6), (185, -12, 1.2, .1, .6))):
        for me in (Su, Co, wake): put(me, 'Subs', x, y, z, r, sc).rotation_euler.x = 0 if i > 4 else -.6 * math.copysign(1, -math.sin(r) * (59 - x) + math.cos(r) * (-11 - y))      # near ones bank, so the cabin shows from below
    for _ in range(60):
        q = (R.uniform(-60, 250), R.uniform(-48, 150), R.uniform(4, 40))
        if min(math.dist(q[:2], SHOTS[n][0][:2]) for n in SHOTS) > 38: put(air, 'Life', *q, sc=R.uniform(.8, 2.4))
    for x, y in ((25, -14), (52, -40), (97, -38), (112, -37.5), (36, -40)): put(air, 'Life', x, y, 5, sc=.8)
    overgrow({'brick': .75, 'stone': .8, 'concrete': .6, 'oldwall': .8, 'drift': .7, 'tin': .75, 'sand': .55, 'paving': .9, 'road': .9, 'roof_brown': .7, 'roof_red': .7, 'roof_grey': .7, 'white': .25, 'win_tower': .55, 'win_blue': .4, 'wallwhite': .35, 'plaster': .4, 'red': .3, 'grass': .85, 'wall_cream': .6, 'wall_grey': .6})
    for m in D.materials:      # water against a surface hardly mirrors: the step in refraction is small
        p = next((n for n in (m.node_tree.nodes if m.node_tree else ()) if n.type == 'BSDF_PRINCIPLED'), None)
        if p and not m.name.startswith('folk') and m.name not in ('canopy', 'win_tower', 'win_blue', 'solar', 'white'): p.inputs['Specular IOR Level'].default_value = .1
    # light, cameras, picture
    S.world = water_world(); sunlight(collection('Sea'))
    for n, (loc, head, pitch, f) in SHOTS.items():
        c = D.cameras.new('Sea_' + n); c.sensor_width, c.lens, c.clip_end = 36, 36 * f, 6000; o = ob.new('Sea_' + n, c); o.location = loc
        o.rotation_euler = (math.radians(90 + pitch), 0, math.radians(head - 90)); collection('Sea cameras').objects.link(o)
    bpy.context.view_layer.update(); dg.update()      # self-check: nothing stands right in front of a lens, and the reef found its roofs and lawns
    for n in SHOTS:
        p = Vector(SHOTS[n][0])
        for u, v in ((.5, .5), (.3, .5), (.7, .5), (.5, .3), (.5, .7)):
            for _ in range(6):      # a plant or a fish that drifted before the lens goes; anything else is a mistake
                ok, q, _, _, o, _ = S.ray_cast(dg, p, Vector(spot(n, u, v, 1.)) - p)
                if not ok or (q - p).length > 4: break
                assert o.users_collection[0].name in ('Reef', 'Life', 'Subs'), (n, 'is blocked by', o.name)
                print('CLEARED', n, o.name); D.objects.remove(D.objects[o.name]); bpy.context.view_layer.update(); dg.update()
            else: raise AssertionError((n, 'stays blocked'))
    assert roofs > 40 and grown > 100 and green > 150, (roofs, grown, green)
    for n in SHOTS: shafts(n)      # after the check: each is hidden from the other cameras
    S.camera = ob['Sea_Gate']; S.view_settings.exposure = 1.25; S.view_settings.look = 'AgX - Medium High Contrast'; S.render.film_transparent = False; S.cycles.transparent_max_bounces = 32
    if S.view_layers.get('Clear'): S.view_layers.remove(S.view_layers['Clear'])      # only the land city has ground mist
    v = S.view_layers.get('Sky') or S.view_layers.new('Sky')
    w = S.view_layers.new('Rays')
    for l in S.view_layers:
        for c in l.layer_collection.children: c.exclude = l.name == 'Sky' or (c.name == 'Shafts') != (l.name == 'Rays')
    for l in S.view_layers: l.use_pass_mist = l.use_pass_environment = True
    finish(S)
    D.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'chiang_mai_underwater.blend'), compress=True)
    print('BUILT', roofs, grown, green, len(S.objects), 'objects', round(time.time() - t0), 's')


def export(S, before):
    """Only what differs from the land city: new objects as a model, removed and moved ones as a list."""
    ob = bpy.data.objects; bpy.context.view_layer.update()
    v = lambda p: [round(float(p[0]), 2), round(float(p[2]), 2), round(-float(p[1]), 2)]
    CUT.discard('CityFabric')      # 10 MB: the browser trims its own copy from the list of faces
    drop = [n for n in before if n not in ob] + sorted(CUT & set(before)); move = {}
    for n, m in before.items():
        if n in CUT or n not in ob or max(abs(a - b) for x, y in zip(m, ob[n].matrix_world) for a, b in zip(x, y)) < 1e-3: continue
        l, q, k = ob[n].matrix_world.decompose(); move[n] = [*v(l), round(q.x, 5), round(q.z, 5), round(-q.y, 5), round(q.w, 5), round(k.x, 3)]
    new = [o for o in S.objects if o.type == 'MESH' and (o.name not in before or o.name in CUT)]
    for me in {o.data for o in new if o.name.startswith(('Coral', 'Kelp')) and 'Branch' not in o.name}:      # thousands of copies: a third of the faces does
        o = ob.new('Lighter', me); S.collection.objects.link(o); d = o.modifiers.new('d', 'DECIMATE'); d.ratio = .16 if 'Coral' in me.name else .5
        bm = bmesh.new(); bm.from_object(o, bpy.context.evaluated_depsgraph_get()); bpy.data.objects.remove(o); bm.to_mesh(me); bm.free()
    for o in S.objects: o.select_set(o in new)
    f = os.path.join(ASSETS, 'sea.glb')
    export_web(f)
    lamps = [[*v(o.location), round(o.data.energy), *map(float, o.data.color)] for o in S.objects if o.type == 'LIGHT']
    json.dump(dict(drop=drop, move=move, trim={'CityFabric': TRIMMED['CityFabric']}, tunnel=[v((*p, 1.95)) for p in TUNNEL[4:-4:4]], lights=lamps), open(os.path.join(ASSETS, 'sea.json'), 'w'))
    sizes = json.load(open(os.path.join(ASSETS, 'sizes.json'))); sizes.update({n: os.path.getsize(os.path.join(ASSETS, n)) for n in ('sea.glb', 'sea.json', 'folk.glb')}); json.dump(sizes, open(os.path.join(ASSETS, 'sizes.json'), 'w'))
    import collections
    c = collections.Counter()
    for o in new: c[o.data.name] += len(o.data.polygons)
    print('WEB', len(new), 'new', len(drop), 'dropped', len(move), 'moved', sum(c.values()), 'faces drawn', os.path.getsize(f) // 10 ** 6, 'MB', c.most_common(22))


def trees_left(ob):
    return [o for o in ob if o.type == 'MESH' and o.name.startswith(('Tree_', 'Palm'))]


def k_width(me):
    return max(v.co.x for v in me.vertices) - min(v.co.x for v in me.vertices) - 1.4


def aim(s, cam):
    """The shafts start where the sun stands in this picture, usually above its top edge."""
    from bpy_extras.object_utils import world_to_camera_view
    a, e = map(math.radians, SUN); p = cam.matrix_world.translation + Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * 5000
    q = world_to_camera_view(s, cam, p); r = next(n for n in s.compositing_node_group.nodes if n.name == 'Rays')
    r.inputs['Sun Position'].default_value = (min(max(q.x, .2), .8), min(max(q.y, 1.02), 1.25))


def render(a):
    get = lambda k, d: a[a.index(k) + 1] if k in a else d
    out = os.path.abspath(get('--out', 'promo_sea')); width, samples = QUALITY[get('--quality', 'full')]; os.makedirs(out, exist_ok=True)
    p = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
        try: p.compute_device_type = kind
        except TypeError: continue
        p.refresh_devices()
        if any(d.type == kind for d in p.devices): break
    s = bpy.data.scenes['Underwater']; bpy.context.window.scene = s; s.cycles.device = 'GPU'; s.cycles.samples = samples; s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, width * 9 // 16, 100; s.render.image_settings.file_format = 'PNG'
    for n in s.compositing_node_group.nodes:
        if n.type == 'BLUR': n.inputs['Size'].default_value = (width * .09,) * 2
    for n in get('--shot', ','.join(SHOTS)).split(','):
        t = time.time(); s.camera = bpy.data.objects['Sea_' + n]
        for k in SHOTS: bpy.data.objects['Shafts_' + k].hide_render = k != n
        bpy.context.view_layer.update(); aim(s, s.camera)
        s.render.filepath = os.path.join(out, f'{n}.png'); bpy.ops.render.render(write_still=True, scene=s.name); print('SHOT', n, width, round(time.time() - t), 's', flush=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if '--build' in args or WEB: build()
    if not WEB and '--build' not in args or '--out' in args: render(args)
