"""The people of both cities: MakeHuman bodies, skins, hair and clothes (all CC0), redressed, posed and set walking.
Needs a Blender with the MPFB add-on and an unpacked "makehuman_system_assets" pack.
  blender -b -P humans.py -- --one K --pack PACK --tmp TMP     bakes person K (several can run side by side)
  blender -b -P humans.py -- --diver --tmp TMP                 a swimming body for the divers of sea.py
  blender -b -P humans.py -- --join --library --tmp TMP        writes web/assets/folk.glb and humans.blend
"""
import bpy, glob, io, json, math, os, struct, sys
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
get = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
PACK, TMP = get('--pack'), get('--tmp')
SIZE = 2048      # atlas of the stills; the web gets half
A = lambda *v: np.array(v, float)
unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)

# who: sex, age (.5 = 25 years, 1 = 90), weight, height in metres, skin set, skin tone, hair, brows, suit, shoes, long tube skirt, pattern of the shirt
TAN, WARM, FAIR, DARK = (.90, .80, .72), (.98, .88, .79), (1.05, .96, .88), (.80, .69, .61)
PEOPLE = [
    ('m', .50, .45, 1.72, 'young', TAN, 'short02', 1, 'male_casualsuit06', 'shoes05', 0, None),
    ('m', .56, .60, 1.68, 'young', DARK, 'short04', 3, 'male_casualsuit04', 'shoes06', 0, None),
    ('m', .60, .50, 1.75, 'middleage', WARM, 'short01', 1, 'male_casualsuit01', 'shoes02', 0, None),
    ('m', .53, .40, 1.78, 'young', FAIR, 'short02', 5, 'male_casualsuit03', 'shoes04', 0, 'plain'),
    ('m', .74, .70, 1.65, 'middleage', DARK, 'short04', 3, 'male_casualsuit04', 'shoes02', 0, 'batik'),
    ('m', .50, .50, 1.74, 'young', WARM, 'short01', 5, 'male_casualsuit05', 'shoes05', 0, 'keep'),
    ('f', .50, .42, 1.60, 'young', WARM, 'long01', 6, 'female_casualsuit01', 'shoes05', 0, None),
    ('f', .53, .50, 1.57, 'young', TAN, 'ponytail01', 6, 'female_casualsuit01', 'shoes06', 0, None),
    ('f', .56, .45, 1.63, 'young', FAIR, 'bob01', 6, 'female_elegantsuit01', 'shoes04', 0, 'plain'),
    ('f', .60, .55, 1.56, 'middleage', TAN, 'braid01', 6, 'female_casualsuit01', 'shoes02', 1, 'lace'),
    ('f', .76, .65, 1.53, 'middleage', DARK, 'bob02', 6, 'female_casualsuit01', 'shoes02', 1, 'lace'),
    ('f', .50, .45, 1.61, 'young', FAIR, 'long01', 6, 'female_elegantsuit01', 'shoes02', 1, 'plain'),
    ('m', .60, .45, 1.70, 'middleage', TAN, None, None, None, None, 0, 'robe'),      # a monk
    ('f', .68, .60, 1.56, 'middleage', DARK, 'braid01', 6, 'female_casualsuit01', 'shoes02', 0, 'apron'),      # two who sell on the market
    ('m', .62, .60, 1.67, 'middleage', TAN, 'short04', 3, 'male_casualsuit04', 'shoes06', 0, 'apron'),
]
VISITORS, MONK, SELLERS = 12, 12, (13, 14)
SIDES = (('l', 1), ('r', -1))
BONES = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head'] + [b + '_' + s for s, _ in SIDES for b in ('clavicle', 'upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot', 'ball')]
WALK, IDLE, WAI, SIT, RIDE = 32, 16, 8, 16, 16      # pictures of each movement; the web blends between them


# ---------- movement ----------
def rx(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return A(1, 0, 0, 0, c, -s, 0, s, c).reshape(3, 3)
def ry(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return A(c, 0, s, 0, 1, 0, -s, 0, c).reshape(3, 3)
def rz(d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return A(c, -s, 0, s, c, 0, 0, 0, 1).reshape(3, 3)
def arc(a, b): return np.array(Vector(unit(a)).rotation_difference(Vector(unit(b))).to_matrix())
def frame(d, n): d = unit(d); n = unit(np.asarray(n) - d * np.dot(n, d)); return np.stack([d, n, np.cross(d, n)], 1)


# joint angles over one stride, from heel strike to heel strike (degrees; ordinary level walking)
HIP = (26, 23, 14, 4, -5, -10, -5, 11, 23, 28, 26)
KNEE = (4, 14, 15, 9, 5, 11, 36, 58, 48, 18, 4)
ANKLE = (0, -5, 3, 7, 10, 5, -14, -10, 0, 2, 0)
TOE = (0, 0, 0, 0, 8, 26, 18, 0, 0, 0, 0)
def curve(c, t): return float(np.interp((t % 1) * 100, np.arange(-3, 14) * 10, [c[k % 10] for k in range(-3, 14)]))
def smooth_curve(c, t): return sum(curve(c, t + d) * w for d, w in ((-.04, .25), (0, .5), (.04, .25)))


class Rig:
    def __init__(self, heads, parent, palm):
        self.h, self.p, self.palm = heads, parent, palm

    def pose(self, L, up=A(0, 0, 0)):
        """L: turn of each bone, in the axes of the rest pose and relative to its parent -> 4x4 skin matrices"""
        G = {}
        for b in self.p:
            M = np.eye(4); M[:3, :3] = L.get(b, np.eye(3)); M[:3, 3] = self.h[b] - M[:3, :3] @ self.h[b]
            if self.p[b] is None: M[:3, 3] += up
            G[b] = M if self.p[b] is None else G[self.p[b]] @ M
        return G

    def arm(self, L, s, k, up_, low, hand, palm, chest=np.eye(3)):
        """Points the arm: directions of upper arm, forearm and fingers, and where the palm faces."""
        h = self.h; d = lambda a, b: h[b + s] - h[a + s]
        U = arc(d('upperarm_', 'lowerarm_'), up_)
        H = frame(hand, palm) @ frame(self.fing[s], self.palm[s]).T
        half = arc(H @ unit(d('lowerarm_', 'hand_')), low) @ H      # the forearm turns with the wrist
        L['upperarm_' + s], L['lowerarm_' + s], L['hand_' + s] = U, U.T @ half, half.T @ H

    def legs(self, L, s, k, hip, knee, ankle, toe, width=.078):
        h = self.h; a, f = h['thigh_' + s], h['foot_' + s]
        q = math.degrees(math.atan2(abs(f[0]) - width, a[2] - f[2])) * k      # feet under the hips
        L['thigh_' + s] = rx(-hip) @ ry(q); L['calf_' + s] = ry(-q) @ rx(knee) @ ry(q)
        L['foot_' + s] = ry(-q) @ rx(-ankle) @ rz(-4 * k); L['ball_' + s] = rx(-toe)


def moves(rig, sole, skirt, fem, wide, job=None):
    """-> skin matrices of every picture [walk..., idle..., wai..., sit..., ride...], and the metres covered by one stride"""
    out, foot = [], []
    amp = .72 if skirt else .92 if fem else 1.; monk = job == 'robe'

    def rest(L, t, sw=(0, 0), k=1.):
        for i, (s, e) in enumerate(SIDES):
            a = sw[i] * (.45 if monk else 1); el = (30 if monk and e > 0 else 9) + max(0, a) * .8      # a monk holds the end of the robe
            R = rx(-a); low = rx(-a - el)
            rig.arm(L, s, e, R @ A(e * (.13 + wide), .02, -1), low @ A(e * (.05 + wide * .6), 0, -1), low @ A(-e * .03, -.06, -1), A(-e, -.15, 0))

    def low(L): G = rig.pose(L); return min(((v @ G[b][:3, :3].T)[:, 2] + G[b][2, 3]).min() for b, v in sole.items())
    def ground(L): return rig.pose(L, A(0, 0, -low(L)))

    def reach(L, s, k, to, pole, hand, palm):
        """Bends the arm so that the wrist comes to a place; everything in the frame of the chest."""
        h = rig.h; sh, l1, l2 = h['upperarm_' + s], np.linalg.norm(h['lowerarm_' + s] - h['upperarm_' + s]), np.linalg.norm(h['hand_' + s] - h['lowerarm_' + s])
        d = to - sh; D = min(np.linalg.norm(d), l1 + l2 - .01); d = unit(d)
        c = (l1 * l1 + D * D - l2 * l2) / (2 * l1 * D); n = unit(pole - d * (pole @ d)); el = sh + d * l1 * c + n * l1 * math.sqrt(1 - c * c)
        rig.arm(L, s, k, el - sh, sh + d * D - el, hand, palm)
    def reach_out(L, s, k, to, pole, hand, palm):
        """The same for a place in the room, whatever the back does."""
        G = rig.pose(L, A(0, 0, -low(L)))['spine_03']; R = G[:3, :3].T; reach(L, s, k, R @ (to - G[:3, 3]), R @ pole, R @ hand, R @ palm)
    for f in range(WALK):
        t = f / WALK; w = 2 * math.pi * t; L = {}
        turn = 5 * amp * math.cos(w)      # left leg forward at t = 0: the pelvis turns with it, the chest against it
        L['pelvis'] = rz(-turn) @ ry(-3.2 * math.sin(w + .5)) @ rx(2.5)
        for b in ('spine_01', 'spine_02', 'spine_03'): L[b] = rz(turn * .62) @ ry(1.1 * math.sin(w + .5)) @ rx(-.6)
        L['neck_01'], L['head'] = rz(-turn * .45) @ rx(-2), rx(1.5)
        for s, k in SIDES:
            q = t + (0 if k > 0 else .5)
            rig.legs(L, s, k, smooth_curve(HIP, q) * amp, smooth_curve(KNEE, q) * (.8 if skirt else 1), smooth_curve(ANKLE, q), smooth_curve(TOE, q))
        rest(L, t, (-17 * amp * math.cos(w) + 2, 17 * amp * math.cos(w) + 2))
        out.append(ground(L)); foot.append([out[-1]['foot_' + s][:3, :3] @ rig.h['foot_' + s] + out[-1]['foot_' + s][:3, 3] for s, _ in SIDES])
    foot = np.array(foot); step = 0      # the planted foot must stay where it is, so the walker covers what it slides back
    for i in range(WALK):
        j = (i + 1) % WALK; k = 0 if .06 <= i / WALK < .47 else 1 if .56 <= i / WALK < .97 else None
        if k is not None: step += foot[j, k, 1] - foot[i, k, 1]
    stride = step / .82

    def stand(t):
        w = 2 * math.pi * t; L = {}
        L['pelvis'] = ry(2.6); L['spine_01'] = ry(-1.6) @ rx(.4 * math.sin(w)); L['spine_02'] = ry(-1.) @ rx(-.9 * math.sin(w)); L['spine_03'] = rx(-.6 * math.sin(w))
        L['neck_01'], L['head'] = rz(9 * math.sin(w)) @ rx(.6 * math.sin(w)), rz(11 * math.sin(w)) @ rx(2 * math.sin(w * 2))
        rig.legs(L, 'l', 1, 1.5, 3, 1.5, 0, .085); rig.legs(L, 'r', -1, 5, 9, 4, 0, .10); L['foot_l'] = ry(-2.6) @ L['foot_l']; L['foot_r'] = ry(-2.6) @ L['foot_r']
        rest(L, 0, (1.5 + .5 * math.sin(w), -1 + .5 * math.sin(w)))
        if job == 'apron':      # hands busy over the goods
            L['spine_02'], L['spine_03'], L['head'] = L['spine_02'] @ rx(5), L['spine_03'] @ rx(4), rz(9 * math.sin(w)) @ rx(9 + 8 * math.sin(w + 1))
            for s, k in SIDES: reach_out(L, s, k, A(k * (.15 + .04 * math.sin(w + k)), -.35 - .035 * math.sin(2 * w + k), 1.00 + .025 * math.sin(2 * w + 2 * k)), A(k * .6, .3, -1), A(-k * .35, -1, -.35), A(-k * .5, .1, -1))
        return L
    out += [ground(stand(f / IDLE)) for f in range(IDLE)]
    h = rig.h
    for f in range(WAI):
        e = f / (WAI - 1); e = e * e * (3 - 2 * e); L = stand(0); K = {}
        for s, k in SIDES if not monk else ():      # palms together in front of the chest; a monk only bows the head
            sh = h['upperarm_' + s]; reach(K, s, k, A(k * .040, sh[1] - .235, sh[2] - .125), A(k * .55, .25, -1), A(k * .06, -.18, 1), A(-k, 0, 0))
        for b in K:
            a_, b_ = Matrix(L[b]).to_quaternion(), Matrix(K[b]).to_quaternion(); L[b] = np.array(a_.slerp(b_, e).to_matrix())
        L['neck_01'], L['head'] = rx(9 * e), rx(13 * e); L['spine_03'] = rx(5 * e); L['spine_02'] = ry(-1.) @ rx(3 * e)
        out.append(ground(L))
    for f in range(SIT + RIDE):      # on a bench with the hands on the legs; then on a saddle with the hands on the bar
        ride = f >= SIT; w = 2 * math.pi * f / SIT; lean = 9 if ride else 1; L = {}
        L['pelvis'] = rx(-4 + lean); L['spine_01'], L['spine_02'], L['spine_03'] = rx(lean * .5 + 2), rx(3 + .7 * math.sin(w)), rx(2 - .5 * math.sin(w))
        L['neck_01'], L['head'] = rz((4 if ride else 10) * math.sin(w)) @ rx(-lean), rz((5 if ride else 12) * math.sin(w)) @ rx(-lean * .7 + 2 * math.sin(2 * w))
        for i, (s, k) in enumerate(SIDES): rig.legs(L, s, k, 82 + lean, 84 + 5 * i * (not ride), 2 + 3 * i * (not ride), 0, .10 if fem else .125)
        for s, k in SIDES:
            if ride: reach_out(L, s, k, A(k * .285, -.47, .73), A(k * .7, .3, -1), A(-k * .18, -1, -.12), A(0, -.1, -1))
            else: t = rig.h['calf_' + s] - rig.h['thigh_' + s]; G = rig.pose(L, A(0, 0, -low(L)))['thigh_' + s]; p = G[:3, :3] @ (rig.h['thigh_' + s] + t * .62) + G[:3, 3]; reach_out(L, s, k, p + A(k * .005, .02, .085), A(k * .8, .5, -.6), A(-k * .22, -1, -.18), A(0, .1, -1))
        out.append(ground(L))
    return out, stride


def skin(V, J, W, G):
    """Linear blend skinning. J: bone names per column of W."""
    M = np.stack([G[b] for b in J]); P = np.zeros_like(V)
    for k in range(len(J)):
        w = W[:, k:k + 1]; m = w[:, 0] > 0
        P[m] += w[m] * (V[m] @ M[k][:3, :3].T + M[k][:3, 3])
    return P


# ---------- one person ----------
def pixels(path, n=None):
    im = bpy.data.images.load(path, check_existing=False)
    if n and im.size[0] != n: im.scale(n, n)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(im.size[1], im.size[0], 4); bpy.data.images.remove(im); return a


def picture(name, a, data=False):
    h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=a.shape[2] == 4)
    if data: im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set((a if a.shape[2] == 4 else np.dstack([a, np.ones((h, w))])).astype(np.float32).ravel()); im.pack(); return im


def shirt_picture(col, uvs, style):
    """Takes print and colour off a shirt; what is left is grey cloth that can be dyed any colour."""
    n = len(col); inside = np.zeros((n, n), bool); ij = np.clip((uvs * n).astype(int), 0, n - 1); inside[ij[:, 1], ij[:, 0]] = True
    med = np.median(col[inside][:, :3], 0); L = col[..., :3].mean(-1)
    if style == 'plain':      # woven stripes become a tone in tone weave
        g = .74 + .30 * (L - L[inside].mean())
    else:
        off = np.abs(col[..., :3] - med).max(-1) > .10; [off := off | np.roll(off, d_, x_) for d_ in (2, -2, 4, -4) for x_ in (0, 1)]; g = np.where(off, 1., L / med.mean()); g = np.clip(g, .72, 1.25) * .74
        for _ in range(3): b = (np.roll(g, 3, 0) + np.roll(g, -3, 0) + np.roll(g, 3, 1) + np.roll(g, -3, 1)) / 4; g = np.where(off, b, g)      # soft edges where the print was
    g = g + np.random.default_rng(3).normal(0, .012, g.shape)
    out = np.repeat(g[..., None], 3, 2)
    if style in ('batik', 'lace'):
        from surfaces import SPEC
        t = SPEC[style]['tex'][..., :3]; y, x = np.mgrid[0:n, 0:n]; r = n / (3 if style == 'batik' else 7) / t.shape[0]
        out *= t[(y / r).astype(int) % t.shape[0], (x / r).astype(int) % t.shape[1]] / t.mean() * .62; out = out if style == 'lace' else .30 * out + .70 * out * (.055, .11, .24) / .2      # indigo batik
    return np.clip(out, 0, 1)


def material(name, col, nor=None, bump=0.):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = col; nt.links.new(t.outputs[0], p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 1
    if nor:
        q, nm = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeNormalMap'); q.image = nor; nt.links.new(q.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], p.inputs['Normal'])
    if bump:
        no, bu, co = nt.nodes.new('ShaderNodeTexNoise'), nt.nodes.new('ShaderNodeBump'), nt.nodes.new('ShaderNodeTexCoord'); no.inputs['Scale'].default_value = 900; no.inputs['Detail'].default_value = 3
        nt.links.new(co.outputs['Object'], no.inputs['Vector']); nt.links.new(no.outputs[0], bu.inputs['Height']); bu.inputs['Strength'].default_value = bump; bu.inputs['Distance'].default_value = .001; nt.links.new(bu.outputs[0], p.inputs['Normal'])
    return m


def tube_skirt(body, H):
    """A Lanna sinh: hangs from the waist round both legs. -> mesh object with bone groups"""
    V = np.array([v.co for v in body.data.vertices]); keep = np.zeros(len(V), bool); gi = body.vertex_groups['body'].index
    for v in body.data.vertices: keep[v.index] = any(g.group == gi for g in v.groups)
    V = V[keep]; n, rows = 56, 26; z0, z1 = .10 * H / 1.6, (.62 * H); th = np.arange(n) * 2 * math.pi / n; P, prev = [], None
    for r in range(rows):      # from the waist down
        z = z1 + (z0 - z1) * r / (rows - 1); q = V[(abs(V[:, 2] - z) < .02) & (abs(V[:, 0]) < .30)]; q = q[abs(q[:, 0]) < (.26 if z > .45 * H else .30)]
        cy = .012; sup = np.array([(q[:, 0] * .72 * math.sin(a) + (q[:, 1] - cy) * -math.cos(a)).max() for a in th]); c_ = np.cos(th[:, None] - th); sup = np.where(c_ > .2, sup / np.maximum(c_, .2), 9).min(1) - .004 + .026 * min(1, r / 7)      # the line stretched round both legs, brought together
        sup = np.convolve(np.r_[sup[-2:], sup, sup[:2]], np.ones(5) / 5, 'valid')
        if prev is not None: sup = np.maximum(sup, prev * (.985 if z < .5 * H else .97))
        prev = sup; pl = 1 + .010 * np.sin(5 * th + .7) * r / rows + .022 * np.exp(-((th - .55) / .22) ** 2)      # the front fold
        P.append(np.stack([sup * pl * np.sin(th), cy - sup * pl * np.cos(th), np.full(n, z)], 1))
    P = np.concatenate(P); F = [(r * n + i, r * n + n + i, r * n + n + (i + 1) % n, r * n + (i + 1) % n) for r in range(rows - 1) for i in range(n)]
    me = bpy.data.meshes.new('Sinh'); me.from_pydata(P.tolist(), [], F); me.polygons.foreach_set('use_smooth', [True] * len(F)); uv = me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        r, i = divmod(p.index, n)
        for li, (rr, ii) in zip(p.loop_indices, ((r, i), (r + 1, i), (r + 1, i + 1), (r, i + 1))): uv.data[li].uv = (ii / n, 1 - rr / (rows - 1))
    o = bpy.data.objects.new('Sinh', me); bpy.context.scene.collection.objects.link(o)
    W = skirt_weights(P, H)
    for b in ('pelvis', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r'):
        g = o.vertex_groups.new(name=b)
        for i, w in enumerate(W[:, BONES.index(b)]): g.add([i], w, 'REPLACE')
    return o


def skirt_weights(P, H):
    """Cloth round both legs follows the pelvis at the top and each leg further down. -> weight per bone of BONES"""
    s = .5 + .5 * np.tanh(P[:, 0] / .07); d = np.clip((.53 * H - P[:, 2]) / (.14 * H), 0, 1); c = np.clip((.34 * H - P[:, 2]) / (.14 * H), 0, 1) * .55; W = np.zeros((len(P), len(BONES)))
    for b, w in (('pelvis', 1 - d), ('thigh_l', d * s * (1 - c)), ('thigh_r', d * (1 - s) * (1 - c)), ('calf_l', d * s * c), ('calf_r', d * (1 - s) * c)): W[:, BONES.index(b)] = w
    return W


def nearest(P, V, W):
    from mathutils.kdtree import KDTree
    t = KDTree(len(V)); [t.insert(p, i) for i, p in enumerate(V)]; t.balance(); return W[[t.find(p)[1] for p in P]]


def cloth_mesh(name, V, F, uv):
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(F)); me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv[F.ravel()].ravel()); return me


def robe(rig, G, V, W, faces, H):
    """A monk's robe: left shoulder covered, right one bare. Cut round the standing body, dropped onto it as cloth, then taken back to the rest pose."""
    from people import seg, ell, smin, smax, trunk, cut_open, drape
    P = skin(V, BONES, W, G); at = {b: G[b][:3, :3] @ rig.h[b] + G[b][:3, 3] for b in BONES}; arms = W[:, [i for i, b in enumerate(BONES) if 'arm' in b or 'hand' in b]].sum(1) > .4; q = P[~arms]
    prof = []
    for z, w, d, y in ((.10, .200, .165, .01), (.5, .198, .158, .01), (.9, .200, .148, .012), (1.05, .19, .14, .01), (1.2, .185, .135, .004), (1.32, .185, .12, .008), (1.38, .18, .115, .01), (1.455, .13, .085, .014), (1.49, .075, .075, .014)):
        z *= H / 1.70; b = q[abs(q[:, 2] - z) < .03]; g = .022 if z < 1.42 else .012
        prof.append((z, max(w, abs(b[:, 0]).max() + g), max(d, np.ptp(b[:, 1]) / 2 + g), (b[:, 1].max() + b[:, 1].min()) / 2 if z > .8 else y))
    sl, el, wl = at['upperarm_l'], at['lowerarm_l'], at['hand_l']; sr, er, wr = at['upperarm_r'], at['lowerarm_r'], at['hand_r']; neck = at['neck_01']
    shell = lambda p: smin(trunk(p, prof), smin(seg(p, sl + A(-.03, 0, .012), el, .078, .080), seg(p, el, wl, .080, .088), .03), .04)
    base, hand = (lambda p: .115 - p[..., 2]), (lambda p: -ell(p, wl + unit(wl - el) * .085, (.085, .095, .105)))
    bare = lambda p: -smin(ell(p, sr + A(-.02, 0, .05), (.150, .19, .175)), smin(seg(p, sr, er, .062, .055), seg(p, er, wr, .055, .05), .02), .03); ring = lambda p: -ell(p, neck + A(0, -.012, .035), (.078, .088, .075))
    # the opening runs from the left side of the neck down under the right arm
    over = lambda p: (p - (neck + A(.035, 0, -.01))) @ unit(A(-.80, 0, .60));
    full = lambda p: np.maximum.reduce([shell(p), base(p), hand(p), ring(p), bare(p), over(p)])
    lo, hi = P.min(0) - .12, P.max(0) + .12; lo[2], hi[2] = .08, neck[2] + .10
    C, F, rim = cut_open(full, [(base, shell), (hand, shell), (ring, shell), (bare, shell), (over, shell)], lo, hi, .0095)
    pin = rim & (C[:, 2] > 1.15 * H / 1.7) | (C[:, 2] > neck[2] - .035)
    out = drape(C, F, pin, (P, faces), None, None, .09, 34, .7)
    e = np.unique(np.sort(np.concatenate([F[:, [i, (i + 1) % 4]] for i in range(4)]), 1), axis=0); n = np.bincount(e.ravel(), minlength=len(out))[:, None]
    spread = lambda a: (lambda s: (np.add.at(s, e[:, 0], a[e[:, 1]]), np.add.at(s, e[:, 1], a[e[:, 0]]), s / n)[2])(np.zeros_like(a))
    for _ in range(4): out = np.where(rim[:, None], out, .5 * out + .5 * spread(out))      # irons out pinched folds
    print('ROBE', len(out), 'moved', round(float(abs(out - C).max()), 3))
    w = nearest(out, P, W); low = np.clip((.60 * H - out[:, 2]) / (.10 * H), 0, 1)[:, None] * (~(np.linalg.norm(out - wl, axis=1) < .16))[:, None]; w = w * (1 - low) + skirt_weights(out, H) * low
    for _ in range(12): w = .5 * w + .5 * spread(w)
    w /= w.sum(1, keepdims=True); M = np.einsum('ij,jkl->ikl', w, np.stack([G[b] for b in BONES])); back = np.einsum('ijk,ik->ij', np.linalg.inv(M), np.c_[out, np.ones(len(out))])[:, :3]
    return [cloth_mesh('Robe', back, F, np.stack([C[:, 0] - C[:, 1], C[:, 2]], 1) * .9 % 1.), back, w]


def apron(V, W, faces, H):
    """A bib apron laid over the clothes, with its bands."""
    from mathutils.bvhtree import BVHTree
    t = BVHTree.FromPolygons(V.tolist(), faces); front = lambda x, z: (lambda h: h[0].y if h[0] else .05)(t.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))); nx, nz = 27, 44; z = np.linspace(.795, .36, nz) * H; u = np.linspace(-1, 1, nx)
    half = np.interp(z / H, (.36, .56, .62, .66, .70, .795), (.205, .20, .185, .135, .105, .092)) * H / 1.6; X = u[None] * half[:, None]; Y = np.array([[min(front(x + a, zz + b) for a in (-.03, 0, .03) for b in (-.02, 0, .02)) for x in r_] for r_, zz in zip(X, z)])
    for i in range(1, nz): Y[i] = np.minimum(Y[i], Y[i - 1] + (.004 if z[i] < .60 * H else .02))      # hangs from the belly down
    for _ in range(3): Y = np.minimum(Y, (np.pad(Y, 1, 'edge')[:-2, 1:-1] + np.pad(Y, 1, 'edge')[2:, 1:-1] + np.pad(Y, 1, 'edge')[1:-1, :-2] + np.pad(Y, 1, 'edge')[1:-1, 2:]) / 4)
    Y = Y - .009 - .007 * np.sin(u * 9 + 1)[None] * np.clip((.60 * H - z) / .3, 0, 1)[:, None]; P = [np.stack([X, Y, np.repeat(z[:, None], nx, 1)], -1).reshape(-1, 3)]; F = [(i * nx + j, i * nx + nx + j, i * nx + nx + j + 1, i * nx + j + 1) for i in range(nz - 1) for j in range(nx - 1)]; UV = [np.stack(np.meshgrid(u * .5 + .5, 1 - np.arange(nz) / nz), -1).reshape(-1, 2)]; at = nx * nz
    def band(c, across):
        nonlocal at
        c, across = np.array(c), np.array(across); m = len(c); P.append(np.stack([c - across, c + across], 1).reshape(-1, 3)); UV.append(np.stack([np.tile([.45, .55], m), np.repeat(np.linspace(0, 1, m), 2)], 1)); F.extend((at + 2 * i, at + 2 * i + 1, at + 2 * i + 3, at + 2 * i + 2) for i in range(m - 1)); at += 2 * m
    for k in (-1, 1):      # over the shoulders
        a = np.linspace(0, 1, 9); x = k * (.088 * H / 1.6 + (.062 - .088) * a); zz = .79 * H + a * .072 * H; band([(q, front(q, w_) - .006, w_) for q, w_ in zip(x, zz)], [(.011, 0, 0)] * 9)
    zz = .612 * H; ring = []
    for a in np.linspace(.75, 2 * math.pi - .75, 40): d = A(math.sin(a), -math.cos(a), 0); h = t.ray_cast(Vector(A(0, .012, zz) + d * .26), Vector(-d)); ring.append(A(0, .012, zz) + d * (.26 - (h[3] or .1) + .008))
    band(ring, [(0, 0, .014)] * 40)
    P, UV, F = np.concatenate(P), np.concatenate(UV), np.array(F); n = len(P); P = np.concatenate([P, P + A(0, .003, 0)]); UV = np.concatenate([UV, UV]); F = np.concatenate([F, F[:, ::-1] + n])
    w = nearest(P, V, W); low = np.clip((.56 * H - P[:, 2]) / (.10 * H), 0, 1)[:, None]; w = w * (1 - low) + skirt_weights(P, H) * low; return [cloth_mesh('Apron', P, F, UV), P, w]


def make(k):
    import addon_utils
    addon_utils.enable('bl_ext.user_default.mpfb', default_set=True)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService as HS
    from bl_ext.user_default.mpfb.services.targetservice import TargetService as TS
    from bl_ext.user_default.mpfb.services.locationservice import LocationService as LS
    from surfaces import SPEC, define_materials
    S = bpy.context.scene; define_materials()
    sex, age, weight, H, years, tone, hair, brow, suit, shoes, sinh, style = PEOPLE[k]; fem = sex == 'f'; g = np.random.default_rng(40 + k)
    d = TS.get_default_macro_info_dict(); d.update(gender=float(not fem), age=age, muscle=.5 if not fem else .42, weight=weight, proportions=.62, height=.45, race=dict(asian=.86, caucasian=.07, african=.07))
    body = HS.create_human(macro_detail_dict=d)
    T = LS.get_mpfb_data('targets')
    def face(name, w):
        for f in glob.glob(f'{T}/{name}.target.gz'): TS.load_target(body, f, weight=float(w), name=os.path.basename(f)[:-10])
    for a, b in (('head/head-round', 'head/head-oval'), ('nose/nose-scale-horiz-incr', 'nose/nose-scale-horiz-decr'), ('nose/nose-base-up', 'nose/nose-base-down'), ('mouth/mouth-scale-horiz-incr', 'mouth/mouth-scale-horiz-decr'),
                 ('mouth/mouth-lowerlip-volume-incr', 'mouth/mouth-lowerlip-volume-decr'), ('eyes/?-eye-scale-incr', 'eyes/?-eye-scale-decr'), ('cheek/?-cheek-volume-incr', 'cheek/?-cheek-volume-decr'), ('chin/chin-width-incr', 'chin/chin-width-decr'), ('chin/chin-height-incr', 'chin/chin-height-decr')):
        w = g.uniform(-.55, .55); face(a if w > 0 else b, abs(w))
    if age < .7: face('head/head-square' if k % 3 == 1 else 'head/head-oval', .3)
    E = 'expression/units/asian/'      # a relaxed, friendly face
    face(E + 'mouth-corner-puller', g.uniform(.30, .55)); face(E + 'eyebrows-*-inner-up', .35); face(E + 'eyebrows-*-up', .18)
    for t in ('eye-left-opened-up', 'eye-right-opened-up'): face(E + t, .12)
    arm = HS.add_builtin_rig(body, 'game_engine')
    HS.set_character_skin(glob.glob(f'{PACK}/skins/{years}_asian_{"female" if fem else "male"}/*.mhmat')[0], body, skin_type='MAKESKIN')
    put = lambda p, kind: HS.add_mhclo_asset(glob.glob(f'{PACK}/{p}/*.mhclo')[0], body, kind, subdiv_levels=0)
    parts = dict(eyes=put('eyes/low-poly', 'Eyes'), lashes=put('eyelashes/eyelashes01', 'Eyelashes'), body=body)
    if hair: parts.update(brows=put(f'eyebrows/eyebrow{brow:03d}', 'Eyebrows'), hair=put('hair/' + hair, 'Hair'))
    if suit: parts.update(suit=put('clothes/' + suit, 'Clothes'), shoes=put('clothes/' + shoes, 'Clothes'))
    ev = lambda o: o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    if sinh: parts['sinh'] = tube_skirt(body, max(v.co.z for v in ev(body).data.vertices))
    names = [b.name for b in arm.data.bones]; heads = {b.name: np.array(arm.matrix_world @ b.head_local) for b in arm.data.bones}; tails = {b.name: np.array(arm.matrix_world @ b.tail_local) for b in arm.data.bones}; par = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    # every part as arrays, then one mesh
    got = {}
    for n, o in parts.items():
        for m in o.modifiers:
            if m.type == 'ARMATURE': m.show_viewport = False
        me = bpy.data.meshes.new_from_object(ev(o)); me.transform(o.matrix_world)
        V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V); W = np.zeros((len(me.vertices), len(names))); gn = [names.index(q.name) if q.name in names else -1 for q in o.vertex_groups]
        for v in me.vertices:
            for q in v.groups:
                if gn[q.group] >= 0: W[v.index, gn[q.group]] += q.weight
        zero = W.sum(1) == 0; W[zero, names.index('head' if n in ('eyes', 'brows', 'lashes', 'hair') else 'pelvis')] = 1; got[n] = (me, V.reshape(-1, 3), W / W.sum(1, keepdims=True))
    top = max(v[1][:, 2].max() for n, v in got.items() if n == 'body'); sc = H / top
    # relaxed fingers, worked into the rest shape
    palm, fing = {}, {}
    for s, e in SIDES:
        a, b, c = (heads[x + s] for x in ('hand_', 'index_01_', 'pinky_01_')); n_ = unit(np.cross(b - a, c - a)); n_ *= np.sign((heads['thumb_03_' + s] - a) @ n_); palm[s] = n_; fing[s] = unit(heads['middle_01_' + s] - a)
    L = {}
    for f, w in (('index', (7, 12, 8)), ('middle', (9, 14, 9)), ('ring', (11, 16, 10)), ('pinky', (13, 17, 11)), ('thumb', (0, 6, 8))):
        for s, _ in SIDES:
            for i, q in enumerate(w):
                b = f'{f}_0{i + 1}_{s}'; ax = unit(np.cross(tails[b] - heads[b], palm[s])); L[b] = np.array(Matrix.Rotation(math.radians(q), 3, Vector(ax)))
                if i == 0:      # fingers side by side instead of spread
                    m = unit(tails['middle_01_' + s] - heads['middle_01_' + s]); f0 = unit(tails[b] - heads[b]); L[b] = L[b] @ np.array(Matrix(np.eye(3).tolist()).to_quaternion().slerp(Matrix(arc(f0, m).tolist()).to_quaternion(), .85 if f != 'thumb' else .38).to_matrix())
    G = Rig(heads, par, palm).pose(L)
    keep = {n: BONES.index(n) if n in BONES else BONES.index('hand_' + n[-1]) if n[-2:] in ('_l', '_r') else 0 for n in names}
    for n, (me, V, W) in got.items():
        V = skin(V, names, W, G) * sc if n == 'body' else V * sc
        w = np.zeros((len(V), len(BONES)))
        for i, b in enumerate(names): w[:, keep[b]] += W[:, i]
        me.vertices.foreach_set('co', V.ravel()); got[n] = [me, V, w]
    rig = Rig({b: heads[b] * sc for b in BONES}, {b: (par[b] if par[b] in BONES else None) for b in BONES}, palm); rig.fing = fing
    _, shoe, sw = got['shoes' if suit else 'body']; sole = {b: shoe[(sw[:, BONES.index(b)] > .5) & (shoe[:, 2] < shoe[:, 2].min() + .03)] for b in ('foot_l', 'foot_r', 'ball_l', 'ball_r')}; sole = {b: v for b, v in sole.items() if len(v)}
    Ms, stride = moves(rig, sole, sinh or suit in (None, 'female_elegantsuit01'), fem, .03 + .10 * max(0, weight - .5) + .05 * ('suit05' in str(suit)) + .035 * (not suit), style)
    faces = lambda n: [p.vertices[:] for p in got[n][0].polygons]
    if style == 'robe': got['robe'] = robe(rig, Ms[WALK], got['body'][1], got['body'][2], faces('body'), H)
    if style == 'apron': got['apron'] = apron(got['suit'][1], got['suit'][2], faces('suit'), H)
    # colours: skin, cloth and shoes to one picture; hair, brows and lashes to another with see-through edges
    tex = lambda o: [n.image for n in o.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and 'normal' not in n.image.name.lower() and '_ao' not in n.image.name.lower()][0].filepath
    P = lambda f: bpy.path.abspath(f)
    sk = pixels(P(tex(body))); lum = sk[..., :3].mean(-1, keepdims=True); sk = np.clip(sk[..., :3] * tone * 1.02, 0, 1); sk = sk * .94 + .06 * lum * np.array(tone)
    if suit:
        stem = f'{PACK}/clothes/{suit}/{suit}'; col = pixels(stem + '_diffuse.png'); nor = picture('cloth_n', pixels(stem + '_normal.png'), True); ao = pixels(stem + '_ao.png')[..., :3] if os.path.exists(stem + '_ao.png') else np.ones((2048, 2048, 3))
        if ao.shape != col[..., :3].shape: ao = pixels(stem + '_ao.png', col.shape[0])[..., :3]
        me, V, w = got['suit']; loose = np.arange(len(V)); E_ = np.array([e.vertices[:] for e in me.edges])
        for _ in range(4000):
            m = np.minimum(loose[E_[:, 0]], loose[E_[:, 1]]); old = loose.copy(); np.minimum.at(loose, E_[:, 0], m); np.minimum.at(loose, E_[:, 1], m); loose = loose[loose]
            if (loose == old).all(): break
        mean = {q: V[loose == q][:, 2].mean() for q in np.unique(loose)}; upper = np.array([mean[loose[p.vertices[0]]] > .56 * H for p in me.polygons]); uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
        lp = np.array([p.loop_start for p in me.polygons]); ctr = np.array([uv[p.loop_start:p.loop_start + p.loop_total].mean(0) for p in me.polygons]); ls = np.concatenate([uv[p.loop_start:p.loop_start + p.loop_total] for p, u in zip(me.polygons, upper) if u] + [ctr[upper]])
    C = {'skin': (sk, None, .16), 'eyes': (pixels(f'{PACK}/eyes/materials/brown_eye.png')[..., :3], None, 0)}
    if suit: shade = .45 + .55 * ao; C.update(top=((col[..., :3] if style == 'keep' else shirt_picture(col, ls, style)) * shade, nor, 0), bottom=(col[..., :3] * shade, nor, 0), shoes=(pixels(P(tex(parts['shoes'])))[..., :3], None, 0))
    if style in ('robe', 'apron'): C[style] = (np.clip(A(*((.80, .33, .045) if style == 'robe' else (.30, .17, .10) if fem else (.13, .20, .17))) * (1 + g.normal(0, .035, (512, 512, 1))), 0, 1), None, .10)
    if sinh: s_ = SPEC['sinh']['tex'][..., :3]; y, x = np.mgrid[0:1024, 0:1024]; q = s_.shape[0]; C['sinh'] = (s_[(y * q // 1024) % q, (x * 3 * q // 1024) % q], None, 0)
    mats = {n: material(n, picture(n, c), nn, bu) for n, (c, nn, bu) in C.items()}; order = list(mats)
    if sinh:      # nothing of trousers, legs and socks under the skirt
        import bmesh
        def cut(me, dead):
            bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if dead(f)], context='FACES_ONLY'); bm.to_mesh(me); bm.free()
        cut(me, lambda f: not upper[f.index]); upper = upper[upper]
        low = [BONES.index(b + s) for b in ('thigh_', 'calf_') for s in 'lr']; legs = got['body'][2][:, low].sum(1) > .3
        cut(got['body'][0], lambda f: all(legs[v.index] for v in f.verts) and f.calc_center_median().z > .15); cut(got['shoes'][0], lambda f: f.calc_center_median().z > .125)
    from mathutils.bvhtree import BVHTree
    n = 'suit' if suit else 'robe'; suit_ = BVHTree.FromPolygons(got[n][1].tolist(), faces(n)); me, V, w = got['body']; me.update(); n_ = np.empty(len(V) * 3); me.vertex_normals.foreach_get('vector', n_); n_ = n_.reshape(-1, 3); under = np.array([suit_.ray_cast(Vector(v - n * .012), Vector(n), .045)[0] is not None for v, n in zip(V, n_)])
    V[under] -= n_[under] * .008; me.vertices.foreach_set('co', V.ravel())      # skin under cloth steps back, so it never shows through
    if sinh:      # the blouse hangs over the skirt
        t = BVHTree.FromPolygons(got['sinh'][1].tolist(), [p.vertices[:] for p in got['sinh'][0].polygons]); me, V, w = got['suit']; arms = w[:, [i for i, b in enumerate(BONES) if 'arm' in b or 'hand' in b]].sum(1) > .3
        for i in np.flatnonzero((V[:, 2] < .66 * H) & ~arms):
            out = A(V[i, 0], V[i, 1] - .012, 0); r_ = np.linalg.norm(out); hit = t.ray_cast(Vector((0, .012, V[i, 2])), Vector(out / r_))
            if hit[0] and hit[3] > r_ - .018: V[i, :2] += out[:2] / r_ * (hit[3] + .018 - r_)
        me.vertices.foreach_set('co', V.ravel())
    # join
    def join(ns, slot):
        out = bpy.data.meshes.new('P'); VV, FF, UU, MM, WW, at = [], [], [], [], [], 0
        for n in ns:
            me, V, w = got[n]; u = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get('uv', u); u = u.reshape(-1, 2)
            for p in me.polygons: FF.append([v + at for v in p.vertices]); UU.append(u[p.loop_start:p.loop_start + p.loop_total]); MM.append(slot(n, p.index))
            VV.append(V); WW.append(w); at += len(V)
        out.from_pydata(np.concatenate(VV).tolist(), [], FF); out.uv_layers.new(name='src').data.foreach_set('uv', np.concatenate(UU).ravel()); out.polygons.foreach_set('material_index', MM); out.polygons.foreach_set('use_smooth', [True] * len(FF)); W = np.concatenate(WW)
        o = bpy.data.objects.new('P', out); S.collection.objects.link(o)
        for i, b in enumerate(BONES):
            v = o.vertex_groups.new(name=b); nz = np.flatnonzero(W[:, i] > .004)
            for j in nz: v.add([int(j)], float(W[j, i]), 'REPLACE')
        return o
    o = join([n for n in ('body', 'eyes', 'suit', 'shoes', 'sinh', 'robe', 'apron') if n in got], lambda n, i: order.index({'body': 'skin', 'suit': 'top' if n == 'suit' and upper[i] else 'bottom'}.get(n, n)))
    for n in order: o.data.materials.append(mats[n])
    # new picture layout: the face gets the most room
    for q in list(bpy.data.objects):
        if q is not o: bpy.data.objects.remove(q)
    o.data.uv_layers.new(name='atlas'); o.data.uv_layers.active = o.data.uv_layers['atlas']; bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode='OBJECT')
    u = np.empty(len(o.data.loops) * 2); L_ = o.data.uv_layers['atlas'].data; L_.foreach_get('uv', u); u = u.reshape(-1, 2)
    chin = rig.h['head'][2] - .02
    # islands of the unwrap, by shared corners
    key = np.round(np.c_[np.array([l.vertex_index for l in o.data.loops]), u * 1e4]).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); isl = np.arange(inv.max() + 1)
    pl = [inv[p.loop_start:p.loop_start + p.loop_total] for p in o.data.polygons]; EE = np.array([(p[0], q) for p in pl for q in p[1:]])
    for _ in range(4000):
        m = np.minimum(isl[EE[:, 0]], isl[EE[:, 1]]); old = isl.copy(); np.minimum.at(isl, EE[:, 0], m); np.minimum.at(isl, EE[:, 1], m); isl = isl[isl]
        if (isl == old).all(): break
    li = isl[inv]; vz = np.array([o.data.vertices[l.vertex_index].co.z for l in o.data.loops]); mi = np.repeat([p.material_index for p in o.data.polygons], [p.loop_total for p in o.data.polygons])
    u0 = np.empty(len(u) * 2); o.data.uv_layers['src'].data.foreach_get('uv', u0); u0 = u0.reshape(-1, 2)      # the inside of the mouth needs no room
    for q in np.unique(li):
        m = li == q; z = vz[m].mean(); n = order[mi[m][0]]; red = n == 'skin' and (lambda c: c[0] > 1.85 * c[1])(np.median(C['skin'][0][tuple(np.clip(u0[m][:, ::-1] * 2048, 0, 2047).astype(int).T)], 0)); u[m] *= .2 if red else 2.6 if n == 'skin' and z > chin else 1.8 if n == 'eyes' else 1.1 if n == 'skin' else .75 if n == 'shoes' else 1.
    L_.foreach_set('uv', u.ravel()); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.pack_islands(rotate=True, margin=.004); bpy.ops.object.mode_set(mode='OBJECT')
    S.render.engine = 'CYCLES'; S.cycles.samples = 1; S.cycles.use_denoising = False; pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.refresh_devices(); S.cycles.device = 'GPU'
    S.render.bake.margin = 12; files = {}
    for kind, ps in (('c', 'EMIT'), ('n', 'NORMAL')):
        im = bpy.data.images.new(kind, SIZE, SIZE); im.colorspace_settings.name = 'sRGB' if kind == 'c' else 'Non-Color'
        for m in o.data.materials:
            t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = im; m.node_tree.nodes.active = t
            if kind == 'c':
                for nd in m.node_tree.nodes:      # read the clothes from their own layout
                    if nd.type in ('TEX_IMAGE', 'NORMAL_MAP') and nd is not t:
                        if nd.type == 'NORMAL_MAP': nd.uv_map = 'src'
                        else: q = m.node_tree.nodes.new('ShaderNodeUVMap'); q.uv_map = 'src'; m.node_tree.links.new(q.outputs[0], nd.inputs[0])
        bpy.ops.object.bake(type=ps, margin=12); im.filepath_raw = f'{TMP}/folk{k}_{kind}.png'; im.file_format = 'PNG'; im.save()
    # hair card picture: hair on top, brows and lashes in the strip below
    ink = np.array((.050, .038, .032)) if age < .7 else np.array((.13, .12, .115)); hp = np.zeros((1024, 1024, 4), np.float32)
    sheet = lambda f, w, h: (lambda a: a[(np.arange(h) * a.shape[0] // h)][:, (np.arange(w) * a.shape[1] // w)])(pixels(f))
    if hair: a = sheet(glob.glob(f'{PACK}/hair/{hair}/*diffuse.png')[0], 1024, 768); l = a[..., :3].mean(-1); m = a[..., 3] > .3; l = l / max(l[m].mean(), .02); hp[256:, :, :3] = np.clip(np.sqrt(ink)[None, None] * .52 * np.clip(l, .12, 2.6)[..., None] ** 1.25, 0, 1); hp[256:, :, 3] = a[..., 3]
    for f, x in (*([(glob.glob(f'{PACK}/eyebrows/eyebrow{brow:03d}/*.png')[0], 0)] if hair else []), (glob.glob(f'{PACK}/eyelashes/eyelashes01/*.png')[0], 512)):
        a = sheet(f, 512, 256); hp[:256, x:x + 512, :3] = .10; hp[:256, x:x + 512, 3] = a[..., 3]
    im = picture('h', hp); im.filepath_raw = f'{TMP}/folk{k}_h.png'; im.file_format = 'PNG'; im.save()
    h_ = join([n for n in ('hair', 'brows', 'lashes') if n in got], lambda n, i: 0)
    u = np.empty(len(h_.data.loops) * 2); h_.data.uv_layers[0].data.foreach_get('uv', u); u = u.reshape(-1, 2); at = 0
    for n, (ox, oy, sx, sy) in (('hair', (0, .25, 1, .75)), ('brows', (0, 0, .5, .25)), ('lashes', (.5, 0, .5, .25))):
        if n not in got: continue
        c = len(got[n][0].loops); u[at:at + c] = np.clip(u[at:at + c], 0, 1) * (sx, sy) + (ox, oy); at += c
    # which cloth takes which dye: red = shirt, green = trousers, blue = skin (half: the wet eye)
    code = {'skin': (0, 0, 1), 'eyes': (0, 0, .5), 'top': (float(style != 'keep'), 0, 0), 'bottom': (0, 1, 0)}
    def arrays(q, ratio, uvn, hairy):
        if ratio < 1: d_ = q.modifiers.new('d', 'DECIMATE'); d_.ratio = ratio; d_.use_collapse_triangulate = True
        me = bpy.data.meshes.new_from_object(ev(q)); q.modifiers.clear(); me.calc_loop_triangles()
        T = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get('loops', T); vi = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', vi); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V); N = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get('vector', N); U = np.empty(len(me.loops) * 2); me.uv_layers[uvn].data.foreach_get('uv', U)
        mi = np.repeat([p.material_index for p in me.polygons], [p.loop_total for p in me.polygons]); W = np.zeros((len(me.vertices), len(BONES)))
        for v in me.vertices:
            for e in v.groups: W[v.index, e.group] = e.weight
        W = np.where(W >= np.sort(W, 1)[:, -4:-3], W, 0); W /= W.sum(1, keepdims=True)
        K = np.array([(0, 0, 0)] if hairy else [code.get(n, (0, 0, 0)) for n in order])[0 if hairy else mi] * np.ones((len(vi), 3)); U = U.reshape(-1, 2); N = N.reshape(-1, 3)
        row = np.concatenate([vi[:, None], np.round(U * 8192), np.round(N * 20), K * 9], 1); _, first, inv = np.unique(row, axis=0, return_index=True, return_inverse=True)
        return dict(V=V.reshape(-1, 3)[vi[first]], N=N[first], U=U[first], W=W[vi[first]], K=K[first], F=inv.ravel()[T].reshape(-1, 3))
    h_.data.uv_layers[0].data.foreach_set('uv', u.ravel())
    tr = lambda q: sum(p.loop_total - 2 for p in q.data.polygons); data = {}
    for lod, nb, nh in (('hi', 1e9, 1e9), ('near', 21000, 5200), ('far', 2300, 420)):
        for n, q, uvn, want in (('body', o, 'atlas', nb), ('hair', h_, 'src', nh)):
            for a, v in arrays(q, min(1, want / tr(q)), uvn, n == 'hair').items(): data[f'{lod}_{n}_{a}'] = v
    np.savez_compressed(f'{TMP}/folk{k}.npz', M=np.array([[m[b] for b in BONES] for m in Ms]), stride=stride, **data)
    print('MADE', k, suit, 'near', len(data['near_body_F']) + len(data['near_hair_F']), 'far', len(data['far_body_F']) + len(data['far_hair_F']), 'stride %.2f m' % stride, flush=True)
    assert .65 < stride < 1.8, stride


def make_diver():
    """A swimming body without clothes for the wetsuits of sea.py: along +x, face down. Saved as arrays with the places of its joints."""
    import addon_utils
    addon_utils.enable('bl_ext.user_default.mpfb', default_set=True)
    from bl_ext.user_default.mpfb.services.humanservice import HumanService as HS
    from bl_ext.user_default.mpfb.services.targetservice import TargetService as TS
    d = TS.get_default_macro_info_dict(); d.update(gender=.75, age=.52, muscle=.6, weight=.45, proportions=.65, height=.5, race=dict(asian=.8, caucasian=.1, african=.1)); body = HS.create_human(macro_detail_dict=d); arm = HS.add_builtin_rig(body, 'game_engine')
    for m in body.modifiers:
        if m.type == 'ARMATURE': m.show_viewport = False
    x = body.modifiers.new('d', 'DECIMATE'); x.ratio = .42; x.use_collapse_triangulate = True
    me = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get())); names = [b.name for b in arm.data.bones]; heads = {b.name: np.array(arm.matrix_world @ b.head_local) for b in arm.data.bones}; tails = {b.name: np.array(arm.matrix_world @ b.tail_local) for b in arm.data.bones}; par = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    V = np.array([v.co for v in me.vertices]); W = np.zeros((len(V), len(names))); gn = [names.index(q.name) if q.name in names else -1 for q in body.vertex_groups]
    for v in me.vertices:
        for q in v.groups:
            if gn[q.group] >= 0: W[v.index, gn[q.group]] += q.weight
    W[W.sum(1) == 0, 0] = 1; W /= W.sum(1, keepdims=True); face = np.array([V[list(p.vertices)].mean(0) for p in me.polygons]); hd = heads['head']
    oval = (face[:, 1] < hd[1] - .035) & (np.hypot(face[:, 0] / .062, (face[:, 2] - hd[2] - .045) / .088) < 1)      # the opening of the hood
    palm = {}
    for s, e in SIDES: a, b, c = (heads[k + s] for k in ('hand_', 'index_01_', 'pinky_01_')); n = unit(np.cross(b - a, c - a)); palm[s] = n * np.sign((heads['thumb_03_' + s] - a) @ n)
    rig = Rig(heads, par, palm); rig.fing = {s: unit(heads['middle_01_' + s] - heads['hand_' + s]) for s, _ in SIDES}; L = {'neck_01': rx(-26), 'head': rx(-30), 'spine_02': rx(-5), 'spine_03': rx(-5)}
    for s, k in SIDES:
        L['thigh_' + s] = rx(-24 if k > 0 else 13); L['calf_' + s] = rx(26 if k > 0 else 12); L['foot_' + s] = rx(48); L['ball_' + s] = rx(6)
        rig.arm(L, s, k, A(k * .30, -.35, -1), A(-k * .22, -.55, -.75) if k > 0 else A(-k * .10, -.25, -1), A(-k * .3, -.35, -1), A(-k * .5, .8, 0))
    G = rig.pose(L); P = skin(V, names, W, G); to = lambda p: np.stack([p[..., 2] - .95, p[..., 0], p[..., 1]], -1); at = {b: to(G[b][:3, :3] @ heads[b] + G[b][:3, 3]).tolist() for b in names}; P = to(P); mid = P[(abs(P[:, 0] - at['spine_02'][0]) < .10) & (abs(P[:, 1]) < .10)]; at.update(back=float(mid[:, 2].max()), front=float(mid[:, 2].min()))
    np.savez_compressed(f'{TMP}/diver.npz', V=P, F=np.array([p.vertices[:] for p in me.polygons]), face=oval, at=json.dumps(at)); print('DIVER', len(P), int(oval.sum()), 'face pieces'); assert 40 < oval.sum() < 2500


# ---------- sheet to look at ----------
def still(k, pose, lod='hi'):
    """One frozen person as a mesh; the object that uses it carries the dyes as properties "top" and "bottom"."""
    d = np.load(f'{TMP}/folk{k}.npz'); G = d['M'][pose]; P, F, U, K, M, at = [], [], [], [], [], 0
    for j, n in enumerate(('body', 'hair')):
        g = lambda a: d[f'{lod}_{n}_{a}']
        _, f, i = np.unique(np.round(g('V') * 1e5), axis=0, return_index=True, return_inverse=True); f_ = g('F')
        P.append(skin(g('V')[f], range(len(BONES)), g('W')[f], G)); F.append(i.ravel()[f_] + at); U.append(g('U')[f_.ravel()]); K.append(g('K')[f_.ravel()]); M += [j] * len(f_); at += len(f)
    F = np.concatenate(F); me = bpy.data.meshes.new(f'Folk{k}_{pose}'); me.from_pydata(np.concatenate(P).tolist(), [], F.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(F)); me.polygons.foreach_set('material_index', M)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.concatenate(U).ravel()); K = np.concatenate(K); me.color_attributes.new('kind', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', np.c_[K, np.ones(len(K))].ravel())
    for n in ('body', 'hair'): me.materials.append(folk_material(k, n))
    me.validate(); return me      # the thinning can leave a face twice


def dye(o, k, i):
    """Colours for the clothes of the i-th visitor."""
    o['top'] = list(map(float, {'batik': (1, 1, 1), 'robe': (1, 1, 1), 'lace': LACE[i % len(LACE)]}.get(PEOPLE[k][11], DYES[i % len(DYES)]))); o['bottom'] = list(map(float, JEANS[i // 3 % len(JEANS)]))


def folk_material(k, n):
    name = f'folk{k}_{n}'
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; p = next(q for q in nt.nodes if q.type == 'BSDF_PRINCIPLED'); K = nt.links.new
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{TMP}/folk{k}_{"h" if n == "hair" else "c"}.png', check_existing=True)
    if n == 'hair': K(t.outputs[0], p.inputs['Base Color']); K(t.outputs[1], p.inputs['Alpha']); p.inputs['Roughness'].default_value = .55; p.inputs['Specular IOR Level'].default_value = .25; b = nt.nodes.new('ShaderNodeBump'); b.inputs['Distance'].default_value = .004; b.inputs['Strength'].default_value = .8; K(t.outputs[0], b.inputs['Height']); K(b.outputs[0], p.inputs['Normal']); return m
    c, last = nt.nodes.new('ShaderNodeVertexColor'), t.outputs[0]; c.layer_name = 'kind'; s = nt.nodes.new('ShaderNodeSeparateColor'); K(c.outputs[0], s.inputs[0])
    for i, a in ((0, 'top'), (1, 'bottom')):
        q, x = nt.nodes.new('ShaderNodeAttribute'), nt.nodes.new('ShaderNodeMix'); q.attribute_type, q.attribute_name = 'OBJECT', a; x.data_type, x.blend_type = 'RGBA', 'MULTIPLY'; K(s.outputs[i], x.inputs[0]); K(last, x.inputs[6]); K(q.outputs[0], x.inputs[7]); last = x.outputs[2]
    K(last, p.inputs['Base Color']); K(s.outputs[2], p.inputs['Subsurface Weight']); p.inputs['Subsurface Radius'].default_value = (1, .3, .15); p.inputs['Subsurface Scale'].default_value = .008
    r = nt.nodes.new('ShaderNodeMapRange'); K(s.outputs[2], r.inputs[0]); r.inputs[3].default_value, r.inputs[4].default_value = .82, .46; e = nt.nodes.new('ShaderNodeMath'); e.operation = 'COMPARE'; K(s.outputs[2], e.inputs[0]); e.inputs[1].default_value, e.inputs[2].default_value = .5, .1; f = nt.nodes.new('ShaderNodeMath'); f.operation = 'MULTIPLY_ADD'; K(e.outputs[0], f.inputs[0]); f.inputs[1].default_value = -.58; K(r.outputs[0], f.inputs[2]); K(f.outputs[0], p.inputs['Roughness'])
    i, nm = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeNormalMap'); i.image = bpy.data.images.load(f'{TMP}/folk{k}_n.png', check_existing=True); i.image.colorspace_settings.name = 'Non-Color'; K(i.outputs[0], nm.inputs['Color']); K(nm.outputs[0], p.inputs['Normal']); return m


JEANS = [(1, 1, 1), (.42, .42, .46), (.9, .82, .68), (.62, .66, .78)]
LACE = [(1, 1, 1), (.42, 2.1, 2.2), (.62, 2.7, 1.2), (1.35, 3.7, 2.2), (1.3, 2.9, .75)]      # over the pink of the lace
DYES = [(.86, .85, .80), (.10, .16, .30), (.42, .07, .07), (.12, .26, .16), (.55, .38, .10), (.05, .05, .055), (.40, .56, .70), (.62, .30, .36), (.30, .20, .42), (.80, .66, .46)]


def sheet(out, who, poses):
    S = bpy.context.scene
    for i, k in enumerate(who): o = bpy.data.objects.new('p', still(k, poses[i % len(poses)])); S.collection.objects.link(o); o.location.x = i * .85; o.rotation_euler.z = 0 if len(poses) < 3 else (0, .9, -.9, 0)[i % 4]; dye(o, k, k)
    bpy.ops.mesh.primitive_plane_add(size=60); w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND').inputs[0].default_value = (.55, .6, .7, 1)
    l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = 2.6; l.data.angle = .1; l.rotation_euler = (.75, .1, -.6); S.collection.objects.link(l)
    S.render.engine = 'CYCLES'; S.cycles.samples = 24; S.cycles.use_denoising = True; p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.refresh_devices(); S.cycles.device = 'GPU'
    m = (len(who) - 1) * .425
    for tag, loc, tgt, lens in (('all', (m, -8.6, 1.35), (m, 0, .85), 36 * 6 / max(len(who), 6) * 1.45), ('face', (m, -3.4, 1.55), (m, 0, 1.47), 55)):
        c = bpy.data.objects.new(tag, bpy.data.cameras.new(tag)); S.collection.objects.link(c); c.location = loc; c.data.lens = lens; c.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); S.camera = c
        S.render.resolution_x, S.render.resolution_y = 1500, 700; S.render.filepath = f'{out}_{tag}.png'; bpy.ops.render.render(write_still=True)


# ---------- hand over ----------
def pack():
    """folk.glb: bodies and hair with four bones per corner, their pictures, and the skin matrices of every movement."""
    blob, views, acc, js = bytearray(), [], [], dict(asset=dict(version='2.0', extras={}), extensionsUsed=['EXT_texture_webp', 'EXT_meshopt_compression'], extensionsRequired=['EXT_meshopt_compression'], scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)])
    def view(b): blob.extend(b'\0' * (-len(blob) % 4)); views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(b))); blob.extend(b); return len(views) - 1
    from io_scene_gltf2.io.exp.meshopt import MeshoptEncoder as enc
    lib, full = dict(gltf_meshopt_extension='EXT_meshopt_compression'), [0]
    def packed(a, tri):
        """Numbers squeezed with Blender's own Meshopt encoder. The view names a second, empty buffer: where they would lie unpacked."""
        b = (enc.encode_index_buffer(a, lib) if tri else enc.encode_attribute('_PLAIN', a, a.strides[0], lib))[0]; i = view(b); squeezed = views[i]
        views[i] = dict(buffer=1, byteOffset=full[0], byteLength=a.nbytes, extensions=dict(EXT_meshopt_compression=dict(**squeezed, byteStride=a.itemsize if tri else a.strides[0], count=a.size if tri else len(a), mode='TRIANGLES' if tri else 'ATTRIBUTES')))
        full[0] += a.nbytes + -a.nbytes % 4; return i
    def put(a, kind, norm=False, **k): a = np.ascontiguousarray(a); tri = kind == 'SCALAR'; acc.append(dict(bufferView=packed(a, tri), componentType={'f4': 5126, 'i1': 5120, 'u1': 5121, 'u2': 5123, 'u4': 5125}[a.dtype.str[1:]], count=len(a) if kind != 'SCALAR' else a.size, type=kind, **({'normalized': True} if norm else {}), **k)); return len(acc) - 1
    def photo(k, n, size, q):
        im = bpy.data.images.load(f'{TMP}/folk{k}_{n}.png', check_existing=False); im.scale(size, size); s = bpy.context.scene.render.image_settings; f = f'{TMP}/{k}{n}.webp'
        s.file_format = 'WEBP'; s.color_mode = 'RGBA' if n == 'h' else 'RGB'; s.quality = q; im.file_format = 'WEBP'; im.save(filepath=f, quality=q)
        js['images'].append(dict(bufferView=view(open(f, 'rb').read()), mimeType='image/webp')); js['textures'].append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(js['images']) - 1)))); return dict(index=len(js['textures']) - 1)
    C = A(1, 0, 0, 0, 0, 1, 0, -1, 0).reshape(3, 3); R = C.T; folk = []
    for k in range(len(PEOPLE)):
        d = np.load(f'{TMP}/folk{k}.npz'); c, n, h = photo(k, 'c', 1024, 84), photo(k, 'n', 1024, 80), photo(k, 'h', 512, 80); m0 = len(js['materials'])
        js['materials'] += [dict(name='folk', pbrMetallicRoughness=dict(baseColorTexture=c, metallicFactor=0, roughnessFactor=.8), normalTexture=n), dict(name='folkhair', alphaMode='MASK', alphaCutoff=.4, doubleSided=True, pbrMetallicRoughness=dict(baseColorTexture=h, metallicFactor=0, roughnessFactor=.6))]
        for lod, tag in (('near', ''), ('far', 'Far')):
            prim = []
            for i, n in enumerate(('body', 'hair')):
                g = lambda a: d[f'{lod}_{n}_{a}']; V = (np.round(g('V') @ C.T * 16384) / 16384).astype('<f4'); N = np.clip(np.round(g('N') @ C.T * 127), -127, 127).astype('i1'); W = g('W'); J = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, J, 1); w = np.round(w / w.sum(1, keepdims=True) * 255); w[:, 0] += 255 - w.sum(1); U = g('U') * (1, -1) + (0, 1); pad = lambda a, t: np.c_[a, np.zeros(len(a))].astype(t)
                prim.append(dict(attributes=dict(POSITION=put(V, 'VEC3', min=V.min(0).tolist(), max=V.max(0).tolist()), NORMAL=put(pad(N, 'i1'), 'VEC4', True), TEXCOORD_0=put(np.round(np.clip(U, 0, 1) * 65535).astype('<u2'), 'VEC2', True), _BONE=put(J.astype('u1'), 'VEC4'), _WEIGHT=put(w.astype('u1'), 'VEC4', True), _DYE=put(pad(g('K') * 255, 'u1'), 'VEC4', True)), indices=put(g('F').ravel().astype('<u2' if len(V) < 65536 else '<u4'), 'SCALAR'), material=m0 + i))
            js['meshes'].append(dict(name=f'M_Folk{tag}{k}', primitives=prim)); js['nodes'].append(dict(name=f'M_Folk{tag}{k}', mesh=len(js['meshes']) - 1)); js['scenes'][0]['nodes'].append(len(js['nodes']) - 1)
        M = d['M']; T = np.einsum('ij,abjk,kl->abil', C, M[..., :3, :3], R); q = np.concatenate([T, (M[..., :3, 3] @ C.T)[..., None]], -1); folk.append(dict(moves=put((np.round(q.reshape(-1, 4) * 65536) / 65536).astype('<f4'), 'VEC4'), stride=round(float(d['stride']), 3), dye=PEOPLE[k][11] not in ('batik', 'lace', 'keep', 'robe'), fem=PEOPLE[k][0] == 'f'))
    js['asset']['extras'] = dict(folk=folk, bones=len(BONES), rows=[WALK, IDLE, WAI, SIT, RIDE]); js['accessors'], js['bufferViews'], js['buffers'] = acc, views, [dict(byteLength=len(blob) + -len(blob) % 4), dict(byteLength=full[0], extensions=dict(EXT_meshopt_compression=dict(fallback=True)))]
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); blob.extend(b'\0' * (-len(blob) % 4)); f = os.path.join(HERE, 'web', 'assets', 'folk.glb')
    with open(f, 'wb') as o: o.write(struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(blob)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(blob), b'BIN\0') + blob)
    sizes = json.load(open(os.path.join(HERE, 'web', 'assets', 'sizes.json'))); sizes['folk.glb'] = os.path.getsize(f); json.dump(sizes, open(os.path.join(HERE, 'web', 'assets', 'sizes.json'), 'w'))
    print('WEB folk.glb', round(os.path.getsize(f) / 1e6, 1), 'MB')


def library():
    """humans.blend: every person frozen in several moments, for the stills made by sea.py and build.py."""
    for k in range(len(PEOPLE)):
        for p in STILLS + (SEATED if not PEOPLE[k][10] and k < VISITORS and 'elegant' not in PEOPLE[k][8] else ()) + ((WALK + 8, WALK + 12) if k in SELLERS else ()): still(k, p).use_fake_user = True
    d = np.load(f'{TMP}/diver.npz'); me = bpy.data.meshes.new('DiverBody'); me.from_pydata(d['V'].tolist(), [], d['F'].tolist()); me.materials.append(None); me.materials.append(None); me.polygons.foreach_set('material_index', d['face'].astype(int)); me['at'] = str(d['at']); me.use_fake_user = True
    for i in bpy.data.images: i.pack()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'humans.blend'), compress=True); print('LIBRARY', len(bpy.data.meshes))


STILLS = (1, 11, 21, WALK, WALK + 4); SEATED = (WALK + IDLE + WAI, WALK + IDLE + WAI + 4, WALK + IDLE + WAI + SIT)
if __name__ == '__main__':
    bpy.ops.wm.read_homefile(use_empty=True)
    if '--one' in sys.argv: make(int(get('--one')))
    if '--diver' in sys.argv: make_diver()
    if '--sheet' in sys.argv: sheet(get('--sheet'), [int(q) for q in get('--who').split(',')], [int(q) for q in get('--poses').split(',')])
    if '--join' in sys.argv: pack()
    if '--library' in sys.argv: library()
