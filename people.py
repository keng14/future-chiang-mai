"""Sculpted people. Each body part is a blended distance field turned into a smooth mesh, then thinned to a triangle budget.
Everyone faces -Y; metres. Preview: blender -b -P people.py -- --web OUT.png"""
import bpy, hashlib, math, os, pickle, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from surfaces import *

A = lambda *v: np.array(v, float)
norm = lambda v: np.sqrt((v * v).sum(-1))


# ---------- distance fields ----------
def seg(p, a, b, ra, rb):
    a, b = A(*a), A(*b)
    pa, ba = p - a, b - a
    t = np.clip(pa @ ba / (ba @ ba), 0, 1)
    return norm(pa - t[..., None] * ba) - (ra + (rb - ra) * t)


def ell(p, c, r):
    q, r = p - A(*c), A(*r)
    k = norm(q / r)
    return k * (k - 1) / (norm(q / r ** 2) + 1e-9)


def rbox(p, c, r, e):
    q = abs(p - A(*c)) - A(*r) + e
    return norm(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - e


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


smax = lambda a, b, k: -smin(-a, -b, k)


def trunk(p, prof, grow=0.):
    """Oval cross-sections stacked up z: rows of (z, half width, half depth, y centre)."""
    z, w, d, y = np.array(prof, float).T
    pz = p[..., 2]
    W, D, Y = np.interp(pz, z, w) + grow, np.interp(pz, z, d) + grow, np.interp(pz, z, y)
    q = ((abs(p[..., 0]) / W) ** 2.3 + (abs(p[..., 1] - Y) / D) ** 2.3) ** (1 / 2.3)
    return np.maximum((q - 1) * np.minimum(W, D) * .9, np.maximum(z[0] - pz, pz - z[-1]))


def net(f, lo, hi, h):
    """Surface nets: one vertex per crossed cell, pulled onto the surface."""
    ax = [np.arange(l, u + h, h) for l, u in zip(lo, hi)]
    X = np.stack(np.meshgrid(*ax, indexing='ij'), -1)
    D = f(X)
    S = D < 0
    cell = tuple(n - 1 for n in D.shape)
    P, C, quads = np.zeros(cell + (3,)), np.zeros(cell, int), []
    cut = lambda a, s: tuple(s if i == a else slice(None) for i in range(3))
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        lo_, hi_ = cut(a, slice(None, -1)), cut(a, slice(1, None))
        X_ = S[lo_] != S[hi_]
        t = np.where(X_, D[lo_] / np.where(X_, D[lo_] - D[hi_], 1), 0)
        Q = X[lo_].copy()
        Q[..., a] += t * h
        for ob in (0, 1):
            for oc in (0, 1):
                s = [slice(None)] * 3
                s[b], s[c] = slice(ob, ob + cell[b]), slice(oc, oc + cell[c])
                s = tuple(s)
                P += Q[s] * X_[s][..., None]
                C += X_[s]
    idx = np.cumsum(C.ravel() > 0).reshape(cell) - 1
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        e = np.argwhere(S[cut(a, slice(None, -1))] != S[cut(a, slice(1, None))])
        e = e[(e[:, b] > 0) & (e[:, c] > 0) & (e[:, b] < cell[b]) & (e[:, c] < cell[c])]
        ring = []
        for ob, oc in ((1, 1), (0, 1), (0, 0), (1, 0)):
            k = e.copy(); k[:, b] -= ob; k[:, c] -= oc
            ring.append(idx[tuple(k.T)])
        q = np.stack(ring, 1)
        back = ~S[tuple(e.T)]
        q[back] = q[back][:, ::-1]
        quads.append(q)
    V = P[C > 0] / C[C > 0][:, None]
    for _ in range(2):
        d = f(V)
        g = np.stack([f(V + np.eye(3)[i] * 1e-4) - d for i in range(3)], 1) / 1e-4
        V -= np.clip(d / np.maximum((g * g).sum(1), .3), -h, h)[:, None] * g
    return V, np.concatenate(quads)


def thin(V, F, tris):
    me = bpy.data.meshes.new('t')
    me.from_pydata(V.tolist(), [], F.tolist())
    o = bpy.data.objects.new('t', me)
    bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new('d', 'DECIMATE')
    m.ratio, m.use_collapse_triangulate = min(1, tris / (2 * len(F))), True
    r = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    V = np.empty(len(r.vertices) * 3); r.vertices.foreach_get('co', V)
    T = np.empty(len(r.loops), int); r.loops.foreach_get('vertex_index', T)
    bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    T = T.reshape(-1, 3)
    q = np.sort(T, 1)      # collapsing can leave two faces on the same three corners
    ok = np.zeros(len(T), bool); ok[np.unique(q, axis=0, return_index=True)[1]] = True
    return V.reshape(-1, 3), T[ok & (q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2])]


# ---------- clothes: cut from an offset of the body, then dropped onto it with a cloth simulation ----------
def cut_open(f, caps, lo, hi, h):
    """Mesh f and take off the lids at the openings. caps: (plane field, side field) of each opening."""
    V, F = net(f, lo, hi, h)
    m = V[F].mean(1)
    keep = np.ones(len(F), bool)
    for clip, side in caps:
        keep &= ~((abs(clip(m)) < h * .6) & (side(m) < -h * .45))
    F = F[keep]
    e = np.sort(np.concatenate([F[:, [i, (i + 1) % 4]] for i in range(4)]), 1)
    e, n = np.unique(e, axis=0, return_counts=True)
    rim = e[n == 1]
    for _ in range(6):      # even out the cut edge
        a, c = np.zeros_like(V), np.zeros(len(V))
        for i, j in ((0, 1), (1, 0)):
            np.add.at(a, rim[:, i], V[rim[:, j]]); np.add.at(c, rim[:, i], 1)
        k = c > 0
        V[k] = .5 * V[k] + .5 * a[k] / c[k][:, None]
    used = np.zeros(len(V), bool); used[F] = True
    edge = np.zeros(len(V), bool); edge[rim] = True
    return V[used], (np.cumsum(used) - 1)[F], edge[used]


def drape(V, F, pin, body, lo, hi, ease, frames=34, stiff=.35):
    """Let the cloth fall onto the body; ease > 0 cuts it larger than the shell, which is what makes folds."""
    a, b_, c_ = V.T
    V = V + .0022 * np.stack([np.sin(b_ * 31 + c_ * 23 + 1), np.sin(a * 27 + c_ * 19 + 2), 0 * a], 1) + .0015 * np.stack([np.sin(c_ * 47 + a * 11), np.sin(a * 53 + c_ * 9 + 4), 0 * a], 1)      # cut unevenly, or it creases exactly down the middle
    S = bpy.data.scenes.new('fit')
    mesh = lambda n, v, f: (lambda me: (me.from_pydata(v.tolist(), [], f.tolist()), me)[1])(bpy.data.meshes.new(n))
    col, o = bpy.data.objects.new('body', mesh('body', *net(body, lo, hi, .013))), bpy.data.objects.new('cloth', mesh('cloth', V, F))
    for q in (col, o):
        S.collection.objects.link(q)
    col.modifiers.new('c', 'COLLISION')
    col.collision.thickness_outer, col.collision.cloth_friction = .003, 12
    g = o.vertex_groups.new(name='pin')
    g.add(np.flatnonzero(pin).tolist(), 1, 'REPLACE')
    m = o.modifiers.new('cl', 'CLOTH')
    c = m.settings
    c.quality, c.mass, c.tension_stiffness, c.compression_stiffness, c.shear_stiffness, c.bending_stiffness = 7, .22, 14, 14, 4, stiff
    c.air_damping, c.vertex_group_mass, c.shrink_min = 2, 'pin', -ease
    m.collision_settings.distance_min, m.collision_settings.collision_quality = .003, 3
    m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    vl = S.view_layers[0]
    for f in range(1, frames + 1):
        S.frame_set(f)
    vl.update()
    r = o.evaluated_get(vl.depsgraph).to_mesh()
    out = np.empty(len(r.vertices) * 3); r.vertices.foreach_get('co', out)
    me = [col.data, o.data]
    bpy.data.objects.remove(o); bpy.data.objects.remove(col); bpy.data.scenes.remove(S)
    for q in me:
        bpy.data.meshes.remove(q)
    out = out.reshape(-1, 3)
    if not np.isfinite(out).all() or abs(out - V).max() > .25:
        print('CLOTH kept as cut: moved', abs(out - V).max(), flush=True)
        return V
    return out


def rest_uv(V, R, v):
    """Pattern coordinates of thinned vertices v, read from the uncreased rest shape R of the cloth V."""
    from mathutils.kdtree import KDTree
    k = KDTree(len(V))
    for i, p in enumerate(V): k.insert(p, i)
    k.balance()
    r = R[[k.find(p)[1] for p in v]] + 0.
    return np.stack([r[:, 0] - r[:, 1], r[:, 2]], 1)


def slope(f, p, e=1e-4):
    d = f(p)
    g = np.stack([f(p + np.eye(3)[i] * e) - d for i in range(3)], -1)
    return d, g / (norm(g)[..., None] + 1e-9)


def press(V, body, over):
    """Cloth under a strap or an apron is held against the body."""
    d, g = slope(body, V)
    w = smooth(.022, .002, over(V - g * (d - .012)[:, None]))
    return V - g * (np.maximum(d - .005, 0) * w)[:, None]


# ---------- hair: tapering strands laid along the skull ----------
HLY, HLZ = (-.080, -.066, -.047, -.030, -.013, .002, .020, .036, .052, .100), (1.778, 1.763, 1.744, 1.708, 1.668, 1.700, 1.720, 1.692, 1.660, 1.624)
hairline = lambda y: np.interp(y, HLY, HLZ)


def strands(skin, body, style, look, fem, count=3600, seg_=7):
    """-> centre lines (count, seg_ + 1, 3), outward normals, half widths; in the frame of the head."""
    g = np.random.default_rng(500 + look)

    def head(q):      # skull with the cap of hair on it
        d = smin(skin(q), ell(q, (0, .040, 1.665), (.060, .066, .070)), .02)
        return np.minimum(d, ell(q, (0, .060, 1.60), (.058, .022, .115))) if style == 'long' else d
    v = g.normal(size=(count * 6, 3)); v /= norm(v)[:, None]
    low_ = (np.arange(len(v)) % 3 == 0)[:, None]      # a third grow on the nape
    p = np.where(low_, A(0, .040, 1.668) + v * (.060, .068, .064), A(0, .014, 1.716) + v * (.074, .094, .090))
    p = p[(low_[:, 0] == 0) | (p[:, 2] < 1.70) & (p[:, 1] > .02)]
    p = p[p[:, 2] > hairline(p[:, 1]) + .001 + .004 * g.random(len(p))][:count]
    for _ in range(3):
        d, n = slope(head, p); p = p - n * d[:, None]
    n_ = len(p)
    top_ = smooth(1.715, 1.785, p[:, 2])
    r1, r2, r3 = g.random((3, n_))
    lean = (1 if look % 2 else -1) * (.35 + .5 * (look % 3) / 2)
    part = .018 * (1 if look % 2 else -1)
    side = np.where(p[:, 0] > part, 1., -1.)
    knot = A(0, .112, 1.752) if style == 'tail' else A(0, .098, 1.778)
    if style == 'long':
        L = .23 + .07 * r1 + .05 * top_
    elif style in ('tail', 'bun'):
        L = norm(p - knot) * 1.12
    else:
        L = (.015 + .008 * r1) * (1 - top_) + (.036 + .020 * r1) * top_
        if fem: L = L * 1.5
    root, P, Nn = p.copy(), [], []
    clump = np.floor(root[:, 0] * 70 + 3 * np.sin(root[:, 1] * 50)) * 2.4      # neighbours lean together
    for k in range(seg_ + 1):
        t = k / seg_
        d, n = slope(lambda q: smin(head(q), body(q), .02) if style == 'long' else head(q), p)
        if style == 'long':
            off = .003 + .008 * r2 * smooth(0, .3, t) + .003 * smooth(1.70, 1.60, p[:, 2])
        elif style in ('tail', 'bun'):
            off = .0042 + .004 * r2 * math.sin(pi * t)
        else:
            off = .001 + top_ * (.004 + .015 * r2) * math.sin(pi * min(1, .15 + t * .75)) + (1 - top_) * (.002 + .004 * r2) * t
        q = p + n * np.where(d < off, off - d, (off - d) * (.5 if style != 'long' else .30 * (p[:, 2] > 1.62) + .12))[:, None]
        if style == 'long':      # clear of the face
            f_ = q[:, 1] < (y_ := np.interp(q[:, 2], (1.5, 1.62, 1.72, 1.765), (.050, .022, -.006, -.07)))
            q[f_, 1] += .75 * (y_ - q[:, 1])[f_]
        P.append(q); Nn.append(n)
        c = q - A(.010 * np.sign(lean), .052, 1.80)
        if style == 'long':
            v = np.stack([side * (.9 * smooth(1.76, 1.80, q[:, 2]) + .02), .30 * smooth(.03, -.05, q[:, 1]) + .12 * smooth(1.70, 1.76, q[:, 2]) + .30 * smooth(1.68, 1.56, q[:, 2]), -.35 - .9 * smooth(1.80, 1.72, q[:, 2])], 1)
        elif style in ('tail', 'bun'):
            v = knot - q
        else:
            front = smooth(.045, -.02, q[:, 1])[:, None] * top_[:, None]
            v = c / (norm(c)[:, None] + .01) * (1 - front) + front * np.stack([lean + .25 * np.sin(clump), -1 - 0 * r1, 0 * r1], 1)
            v[:, 2] -= .9 * (1 - top_)
        jit = .22 if style in ('short', 'side') else .05
        v = v / (norm(v)[:, None] + 1e-9) + jit * np.stack([np.sin(clump + 9 * r2), np.cos(clump * 1.7), np.sin(clump * 2.3 + 5 * r3)], 1)
        v = v - n * (v * n).sum(1)[:, None] * (np.where(d < .03, .95, 0)[:, None] if style == 'long' else .95)
        p = q + v / (norm(v)[:, None] + 1e-9) * (L / seg_)[:, None]
    P, Nn = np.stack(P, 1), np.stack(Nn, 1)
    for _ in range(3):
        P[:, 1:-1] = .5 * P[:, 1:-1] + .25 * (P[:, 2:] + P[:, :-2])
    t = np.linspace(0, 1, seg_ + 1)
    if style in ('tail', 'bun'):      # the gathered part
        m = n_ // 3
        a, r, s_ = g.random(m) * 2 * pi, np.sqrt(g.random(m)), g.random(m)
        if style == 'tail':
            y, z = np.interp(t, (0, .25, .6, 1), (.108, .142, .140, .118)), np.interp(t, (0, .2, .6, 1), (1.752, 1.735, 1.62, 1.47))
            w = np.interp(t, (0, .12, .45, 1), (.008, .019, .024, .007))
            X = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
            Q = np.stack([0 * t, y, z], 1)[None] + X[:, None] * (w[None] * (.45 + .55 * r[:, None]))[..., None]
            Q[..., 2] -= (s_[:, None] - .5) * .05 * t
        else:
            th = a[:, None] + t[None] * 2.2
            u = (s_ * 2 - 1)[:, None] * np.ones_like(t)
            R_ = .034 * np.sqrt(1 - (u * .92) ** 2) + .001 * r[:, None]
            X = np.stack([np.cos(th) * R_, np.sin(th) * R_, .034 * u], -1)
            c_, s1 = math.cos(-.9), math.sin(-.9)      # tilted back
            X = np.stack([X[..., 0], X[..., 1] * c_ - X[..., 2] * s1, X[..., 1] * s1 + X[..., 2] * c_], -1)
            Q = A(0, .108, 1.790) + X
            X = X[:, 0] / norm(X[:, 0])[:, None]
        P, Nn = np.concatenate([P, Q]), np.concatenate([Nn, np.repeat(X[:, None], seg_ + 1, 1)])
    o = g.permutation(len(P))
    w = (.0030 if style == 'long' else .0019) * np.interp(t, (0, .25, 1), (.8, 1, .16)) * (.7 + .6 * g.random(len(P)))[:, None]
    return P[o], Nn[o], w


def ribbons(P, N_, w, n, skip=1, roll=.5):
    """The first n strands as flat tapering strips, wider when there are fewer."""
    n = min(n, len(P))
    at = sorted({*range(0, P.shape[1], skip), P.shape[1] - 1})
    P, N_, w = P[:, at], N_[:, at], w[:, at]
    k = len(at)
    P, N_, w = P[:n], N_[:n], w[:n] * min(5., (len(P) / n) ** .62)
    T = np.gradient(P, axis=1); T /= norm(T)[..., None] + 1e-9
    a = np.cross(T, N_); a /= norm(a)[..., None] + 1e-9
    u = (np.sin(np.arange(n) * 12.9898) * roll)[:, None, None]
    a = a * np.cos(u) + np.cross(T, a) * np.sin(u)
    V = np.stack([P - a * w[..., None], P + a * w[..., None]], 2).reshape(-1, 3)
    i = (np.arange(n)[:, None] * k + np.arange(k - 1)) * 2
    F = np.stack([i, i + 1, i + 3, i + 2], -1).reshape(-1, 4)
    return V, np.concatenate([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])


# ---------- faces: one picture per person, projected from the front ----------
COLS, ROWS, CELL = 4, 3, 384
FX, FZ, FW, FH = -.1, 1.54, .2, .28
TONES = [(.80, .60, .46), (.70, .50, .36), (.84, .65, .51), (.62, .42, .30), (.76, .55, .41), (.86, .69, .56), (.68, .47, .34), (.82, .62, .49), (.57, .38, .27), (.80, .59, .44), (.66, .46, .33), (.74, .54, .40)]
FEMALE = (3, 5, 6, 9)
HEAD = -.045      # the head is sculpted in its own frame and then set down on the neck


def face_atlas():
    out = np.zeros((ROWS * CELL, COLS * CELL, 3))
    zz, xx = np.mgrid[0:CELL, 0:CELL] / (CELL - 1)
    x, z = FX + xx * FW, FZ + zz * FH
    ax = abs(x)
    blob = lambda cx, cz, rx, rz: np.exp(-((ax - cx) / rx) ** 2 - ((z - cz) / rz) ** 2)
    for i, tone in enumerate(TONES):
        g = np.random.default_rng(i)
        fem = i in FEMALE
        mottle, fine = fbm(1.4, n=CELL), g.random((CELL, CELL))
        c = np.array(tone) * (.93 + .13 * mottle + .05 * (fine - .5))[..., None]
        mul = lambda m, col: c * (1 - m[..., None] * (1 - np.array(col)))
        c = mul(.8 * blob(.043, 1.655, .022, .018) + .5 * blob(0, 1.664, .014, .012), (1.02, .90, .87))      # cheeks and nose tip
        c = mul(blob(.030, 1.698, .021, .012), (.80, .74, .72))      # eye sockets
        c = mul(.6 * blob(.030, 1.681, .015, .004), (.84, .78, .78))
        c = mul(.7 * blob(0, 1.622, .022, .005) + .8 * smooth(1.60, 1.575, z), (.74, .68, .66))      # below lip, below chin
        if not fem and i != 10:
            beard = smooth(1.652, 1.625, z) * smooth(1.575, 1.592, z) * smooth(.012, .02, np.hypot(x / 1.6, (z - 1.636) / .8))
            c = mul(beard * (.35 + .4 * g.random()) * (.6 + .8 * fine), (.58, .58, .62))
        for m in np.argwhere(g.random((9, 9)) > .95) / 9:      # a mole or two
            c = mul(np.exp(-((x + .05 - m[0] * .1) ** 2 + (z - 1.61 - m[1] * .11) ** 2) / .0011 ** 2) * .7, (.35, .25, .2))
        # mouth
        W = .0245
        u = np.clip(ax / W, 0, 1)
        top, low = 1.6365 + .0072 * (1 - u ** 2) - .002 * np.exp(-(ax / .004) ** 2), 1.6365 - .0092 * (1 - u ** 2.4)
        lip = smooth(0, .0012, top - z) * smooth(0, .0012, z - low) * (ax < W)
        c = mul(lip, (.86, .52, .52) if fem else (.86, .68, .66))
        c = mul(np.exp(-((z - 1.6365) / .0009) ** 2) * smooth(W + .002, W - .003, ax), (.32, .2, .2))
        c = mul(np.exp(-((ax - .0075) / .0042) ** 2 - ((z - 1.6545) / .0022) ** 2), (.25, .16, .14))      # nostrils
        c = mul(.35 * np.exp(-((ax - .019 - (1.66 - z) * .35) / .003) ** 2) * smooth(1.668, 1.660, z) * smooth(1.638, 1.645, z), (.72, .66, .64))
        # eyes
        e = ax - .031
        k = np.clip(1 - (e / .0148) ** 2, 0, 1)
        up, dn = 1.6925 + .0058 * k ** .8 + .06 * e, 1.6925 - .0040 * k + .06 * e
        inside = smooth(-.0003, .0005, up - z) * smooth(-.0003, .0005, z - dn) * (k > 0)
        eye = np.ones_like(c) * (.80, .76, .73) * (1 - .45 * smooth(.004, 0, up - z))[..., None]
        r = np.hypot(e, z - 1.6932)
        iris = np.array((.20, .11, .06)) * (.6 + .9 * smooth(.001, .0055, r) * (.8 + .4 * np.sin(np.arctan2(z - 1.6932, e) * 23)))[..., None]
        eye = lerp(eye, iris, smooth(.0063, .0057, r)[..., None])
        eye = lerp(eye, A(.01, .01, .01), smooth(.0029, .0024, r)[..., None])
        eye = lerp(eye, A(1, 1, 1), smooth(.0013, .0008, np.hypot(x - np.sign(x) * .031 - .0018, z - 1.6955))[..., None])
        c = lerp(c, eye, inside[..., None])
        lid = np.exp(-((z - up) / (.0013 if fem else .0009)) ** 2) * (abs(e) < .0155 + .003 * fem)
        c = mul(np.clip(lid, 0, 1), (.10, .08, .08))
        c = mul(.45 * np.exp(-((z - dn) / .0007) ** 2) * (abs(e) < .014), (.4, .32, .3))
        c = mul(.45 * np.exp(-((z - up - .0042) / .0008) ** 2) * (abs(e) < .015), (.5, .4, .36))
        # brows
        t = np.clip((ax - .012) / .044, 0, 1)
        arc = 1.7105 + .0065 * np.sin(t * 2.3) - .003 * t
        th = (.0030 if fem else .0045) * (1 - .65 * t) * smooth(0, .12, t)
        brow = smooth(1.25, .5, abs(z - arc) / (th + 1e-5)) * (ax > .012) * (ax < .056)
        c = mul(brow * (.62 + .5 * fine), (.20, .16, .15))
        r0, c0 = i // COLS * CELL, i % COLS * CELL
        out[r0:r0 + CELL, c0:c0 + CELL] = c
    return np.clip(out, 0, 1)


# ---------- the figure ----------
#        z     width  depth  y
MAN = ((.82, .150, .108, .012), (.90, .164, .116, .014), (1.0, .156, .110, .004), (1.10, .152, .108, 0), (1.22, .166, .118, -.004), (1.32, .176, .116, .002), (1.40, .165, .098, .010), (1.46, .115, .076, .014), (1.51, .062, .062, .012))
WOMAN = ((.82, .158, .112, .014), (.90, .168, .120, .018), (1.0, .146, .102, .006), (1.10, .128, .094, 0), (1.22, .140, .102, -.002), (1.32, .152, .102, .004), (1.40, .145, .088, .010), (1.46, .100, .070, .014), (1.51, .054, .056, .012))
_made = {}


def sculpt(look, shirt, legs, walk, sit, skirt, apron, hair, pack, monk, shorts, strap, carry, sleeve_):
    """-> [(verts, quads, material, triangle budget)]"""
    out = []
    fem = look in FEMALE
    g = np.random.default_rng(100 + look)
    dz = -.45 if sit else 0.
    prof = [(z + dz, w, d, y) for z, w, d, y in (WOMAN if fem else MAN)]
    jaw, nose, wide = g.uniform(-.004, .005), g.uniform(.9, 1.2), g.uniform(.97, 1.04)

    def part(f, lo, hi, h, mat, tris):
        out.append((*net(f, lo, hi, h), mat, tris))

    # head
    def skull(p):
        p = p / A(wide, 1, 1)
        q = p * A(1, 1, 1); q[..., 0] = abs(q[..., 0])
        d = ell(q, (0, .014, 1.716), (.074, .094, .090))
        d = smin(d, ell(q, (0, -.018, 1.655), (.058 + jaw, .072, .082)), .03)
        d = smin(d, ell(q, (0, -.066, 1.598), (.024 + jaw, .022, .017)), .028)
        d = smin(d, ell(q, (.041, -.056, 1.664), (.021, .024, .020)), .025)
        d = smin(d, seg(q, (.012, -.080, 1.710), (.050, -.062, 1.710), .011, .010), .018)
        d = smax(d, -ell(q, (.031, -.104, 1.692), (.019, .020, .013)), .016)
        d = smin(d, ell(q, (.031, -.0725, 1.6925), (.0155, .0135, .0125)), .005)
        d = smin(d, seg(q, (0, -.080, 1.702), (0, -.1045, 1.666), .0068, .0095 * nose), .013)
        d = smin(d, ell(q, (.0105 * nose, -.094, 1.6605), (.0075, .010, .0065)), .007)
        d = smin(d, seg(q, (0, -.0915, 1.6405), (.019, -.080, 1.6375), .0052, .003), .006)
        d = smin(d, seg(q, (0, -.0905, 1.6315), (.017, -.080, 1.635), .0064, .003), .006)
        d = smax(d, -seg(q, (0, -.0985, 1.6362), (.022, -.084, 1.6362), .0016, .0012), .003)
        ear = smax(ell(q, (.0745, .012, 1.684), (.0085, .018, .030)), -ell(q, (.0838, .006, 1.688), (.007, .010, .017)), .005)
        d = smin(d, ear, .007)
        return smin(d, seg(q, (0, .016, 1.63), (0, .022, 1.44), .046 if fem else .053, .050 if fem else .060), .03)
    head = lambda p: skull(p - A(0, 0, dz + HEAD))
    part(head, (-.10, -.13, 1.43 + dz + HEAD), (.10, .13, 1.82 + dz + HEAD), .0035 if not monk else .004, 'skin', 3600)

    # hair: a thin dark cap with strands over it
    style = hair or 'short'
    if style != 'none':
        def cap(p):
            p = p - A(0, 0, dz + HEAD)
            q = p * A(1, 1, 1); q[..., 0] = abs(q[..., 0])
            d = smin(ell(p, (0, .014, 1.716), (.0765, .0965, .0925)), ell(q, (0, .040, 1.665), (.060, .066, .070)), .02)
            if style == 'long':
                d = smin(d, ell(p, (0, .060, 1.60), (.058, .022, .115)), .03)
                return smax(d, np.where(p[..., 1] > .035, -1, (hairline(p[..., 1]) - p[..., 2]) * .7), .003)
            return smax(d, (hairline(p[..., 1]) + .002 * np.sin(p[..., 0] * 260) - p[..., 2]) * .7, .003)
        part(cap, (-.10, -.11, (1.46 if style == 'long' else 1.60) + dz + HEAD), (.10, .14, 1.83 + dz + HEAD), .004, 'hair', 900)
        up = A(0, 0, dz + HEAD)
        P_, N_, w_ = strands(skull, lambda p: trunk(p + up, prof, .03), style, look, fem)
        out.append(((P_ + up, N_, w_), None, 'hair', 0))

    # arms
    long_sleeve = sleeve_
    work = sit or apron
    sleeves = []
    for sx in (-1, 1):
        q = sx * walk
        sh = A(sx * (.148 if fem else .168), .010, 1.405 + dz)
        el = A(sx * (.214 if fem else .234), .0 if work else q * .12 + .016, 1.165 + dz)
        ha = A(sx * .15, -.30, 1.10 + dz) if work else A(sx * (.226 if fem else .243), q * .24 - .035, .925 + dz)
        mid = sh * .42 + el * .58
        u = (ha - el) / np.linalg.norm(ha - el)
        n = A(sx, 0, 0) if not work else A(0, 0, 1)
        n = n - u * (n @ u); n /= np.linalg.norm(n)
        v = np.cross(u, n) * (1 if (np.cross(u, n)[1] < 0 if not work else np.cross(u, n)[0] * -sx > 0) else -1)      # towards the thumb
        R = np.stack([u, v, n], 1)

        def arm(p, el=el, ha=ha, mid=mid, R=R):
            d = smin(seg(p, mid, el, .040, .034), seg(p, el, el * .45 + ha * .55, .036, .029), .015)
            d = smin(d, seg(p, el * .45 + ha * .55, ha, .031, .0225), .015)
            h = (p - ha) @ R
            d = smin(d, ell(h, (.046, 0, 0), (.050, .037, .0155)), .014)
            for k in range(4):
                y = (k - 1.5) * -.0185
                L = (.165, .176, .170, .150)[k]
                d = smin(d, smin(seg(h, (.075, y, 0), (.118, y * 1.02, -.004), .0092, .0083), seg(h, (.118, y * 1.02, -.004), (L, y * .95, -.017), .0083, .0066), .003), .005)
            return smin(d, smin(seg(h, (.018, .026, -.003), (.062, .050, -.010), .0125, .0098), seg(h, (.062, .050, -.010), (.092, .049, -.016), .0098, .0072), .004), .010)
        pts = np.array([mid, el, ha, ha + u * .19])
        part(arm, pts.min(0) - .07, pts.max(0) + .07, .0045, 'skin', 1000)
        cuff = ha - u * .012 if long_sleeve else sh + (mid - sh) * 1.10
        ax_ = (cuff - (el if long_sleeve else sh)); ax_ = ax_ / np.linalg.norm(ax_)
        limb = lambda p, sh=sh, el=el, ha=ha: np.minimum(seg(p, sh, el, .046, .036), seg(p, el, ha, .036, .024))

        def tube(p, sh=sh, el=el, cuff=cuff, ax_=ax_):
            if long_sleeve:
                return smin(seg(p, sh, el, .055, .043), seg(p, el, cuff + ax_ * .03, .043, .035), .02)
            return seg(p, sh, cuff + ax_ * .03, .056, .062)
        lid = lambda p, cuff=cuff, ax_=ax_: (p - cuff) @ ax_
        if not monk:
            sleeves.append((tube, lid, limb, np.array([sh, el, cuff]), np.array([sh, el, ha])))

    # clothes
    hem = (1.07 if sit else .875 if not skirt else .955) + dz      # a seated shirt ends on the lap
    if sit:
        hip, knee, ank = [(s * .085, .0, .52) for s in (-1, 1)], [(s * .115, -.42, .52) for s in (-1, 1)], [(s * .115, -.44, .10) for s in (-1, 1)]
    else:
        qs = [s * walk for s in (-1, 1)]
        foot = [-q * .32 + (.1 if q < 0 else 0) for q in qs]
        hip = [(s * .082, .010, .93) for s in (-1, 1)]
        knee = [(s * .092, -q * .22 - .010, .50) for s, q in zip((-1, 1), qs)]
        ank = [(s * .092, f + .012, .095) for s, f in zip((-1, 1), foot)]

    def bust(p):
        if fem:
            q = p * A(1, 1, 1); q[..., 0] = abs(q[..., 0])
            return ell(q, (.064, -.070, 1.265 + dz), (.054, .046, .054))
        return ell(p, (0, -.052, 1.30 + dz), (.120, .060, .080))

    def torso(p):
        d = smin(trunk(p, prof), bust(p), .05)
        for sx in (-1, 1):
            d = smin(d, seg(p, (sx * .045, .016, 1.455 + dz), (sx * .150, .012, 1.408 + dz), .036, .040), .03)
        return d

    def figure(p):
        d = torso(p)
        for h_, k_, a_ in zip(hip, knee, ank):
            d = np.minimum(d, np.minimum(seg(p, h_, k_, .082, .054), seg(p, k_, a_, .052, .036)))
        for a_ in ank:
            d = np.minimum(d, ell(p - A(a_[0], a_[1], 0), (0, -.08, .035), (.044, .105, .045)))
            d = np.minimum(d, seg(p, A(a_[0], a_[1] + .004, .05), A(a_[0], a_[1], .13), .050, .042))
        for s in sleeves:
            d = np.minimum(d, s[2](p))
        return d
    belt = lambda p: np.minimum(figure(p), np.maximum(torso(p) - .014, abs(p[..., 2] - (1.10 if sit else .88) - dz) - .12))
    if not monk:
        def shell(p):
            ease = np.interp(p[..., 2] - dz, (.85, 1.0, 1.2, 1.4), (.034, .032, .022, .010) if not fem else (.024, .024, .016, .009))
            if long_sleeve: ease = np.minimum(ease, .018)
            d = torso(p) - ease
            for s in sleeves:
                d = smin(d, s[0](p), np.interp(p[..., 2] - dz, (1.24, 1.32), (.003, .022)))
            return d
        neck = lambda p: -ell(p, (0, -.016, 1.530 + dz), (.069, .076, .066))
        low = lambda p: hem - p[..., 2]

        def top(p):
            d = np.maximum(np.maximum(shell(p), low(p)), neck(p))
            for s in sleeves:      # cut only where the sleeve is
                d = np.where(s[0](p) < .03, np.maximum(d, np.where(torso(p) > .028, s[1](p), -1)), d)
            return d
        pts = np.concatenate([s[3] for s in sleeves] + [[A(-.2, -.15, hem), A(.2, .15, 1.5 + dz)]])
        reach = np.concatenate([pts] + [s[4] for s in sleeves])
        V, F, rim = cut_open(top, [(low, shell), (neck, shell)] + [(s[1], s[0]) for s in sleeves], pts.min(0) - .08, pts.max(0) + .08, .0078)
        R = V
        V = drape(V, F, rim & (V[:, 2] > 1.42 + dz) & (abs(V[:, 0]) < .1), belt, reach.min(0) - A(.09, .1, .22), reach.max(0) + .09, .09 if not fem else .07, stiff=1.2)
        shirt_at = len(out)
        out.append((V, F, shirt, 4200, R))

        def band(p):      # neck rib
            q = p - A(0, .008, 1.480 + dz)
            q[..., 2] = q[..., 2] - q[..., 1] * .40
            return np.hypot(np.hypot(q[..., 0], q[..., 1]) - .0665, q[..., 2] * .55) - .0055
        part(band, (-.09, -.09, 1.43 + dz), (.09, .11, 1.54 + dz), .004, shirt, 420)
        if strap:       # worn across the body: strap follows the shirt, pouch on the hip
            s_ = 1 if look % 2 else -1
            n_ = A(.90, 0, .44)

            def cross(p):
                q = p - A(-s_ * .052, 0, 1.465 + dz)
                d = smax(torso(p) - .011, abs(q[..., 0] * s_ * n_[0] + q[..., 2] * n_[2]) - .013, .004)
                d = smax(d, .93 + dz - p[..., 2], .004)
                y0 = .165 if fem else -.150
                bag = rbox(p, (s_ * .105, y0, .965 + dz), (.085, .034, .062) if not fem else (.105, .045, .10), .022)
                return smin(d, smin(bag, rbox(p, (s_ * .105, y0 + (.03 if fem else -.026), .955 + dz), (.06, .016, .035), .012), .008), .012)
            part(cross, (-.24, -.24, .84 + dz), (.24, .25, 1.53 + dz), .0065, strap, 1100)
            out[shirt_at] = (press(out[shirt_at][0], torso, cross), *out[shirt_at][1:])

    if skirt:
        sk = [(.085, .178, .146, .01), (.3, .184, .149, .01), (.6, .188, .144, .012), (.82, .184, .132, .014), (.92, .172, .122, .014), (1.0, .150, .106, .004), (1.03, .14, .1, 0)]

        def cloth(p):
            a = np.arctan2(p[..., 0], p[..., 1])
            return trunk(p, sk) + .004 * smooth(.9, .3, p[..., 2]) * np.sin(a * 13 + 1.5 * np.sin(p[..., 2] * 7))
        base_, waist = (lambda p: .10 - p[..., 2]), (lambda p: p[..., 2] - 1.015)
        V, F, rim = cut_open(lambda p: np.maximum(np.maximum(cloth(p), base_(p)), waist(p)), [(base_, cloth), (waist, cloth)], (-.22, -.19, .05), (.22, .20, 1.06), .009)
        out.append((drape(V, F, V[:, 2] > .97, figure, (-.3, -.3, .0), (.3, .3, 1.2), .03, 26, .8), F, legs, 1800, V))
    elif not monk:
        def cloth(p):
            d = trunk(p, prof, .006)
            for h_, k_, a_ in zip(hip, knee, ank):
                L = seg(p, h_, A(*k_) * 1.15 - A(*h_) * .15, .096, .092) if shorts else smin(seg(p, h_, k_, .090, .064), seg(p, k_, A(*a_) - A(0, 0, .06), .066, .064), .025)
                d = smin(d, L, .03)
            return d
        waist = lambda p: p[..., 2] - ((1.10 if sit else .985) + dz)
        cuts = [(waist, cloth)]
        if shorts:
            cuts.append(((lambda p: .545 - p[..., 2]) if not sit else (lambda p: -.33 - p[..., 1]), cloth))
        else:
            cuts.append((lambda p: .072 - p[..., 2], cloth))
        P = np.array(hip + knee + ank)
        lo, hi = P.min(0) - .13, np.maximum(P.max(0) + .13, (.2, .17, 1.15 + dz))
        V, F, rim = cut_open(lambda p: np.maximum(cloth(p), np.maximum(cuts[0][0](p), cuts[1][0](p))), cuts, lo, hi, .0085)
        W = drape(V, F, V[:, 2] > (1.05 if sit else .955) + dz, figure, lo - .03, hi + A(.03, .03, .15), .08 if not shorts else .035, 30, .3)
        d, g_ = slope(torso, W)      # flat under the shirt
        out.append((W - g_ * (np.maximum(d - .011, 0) * smooth(*((1.02, 1.06) if sit else (.84, .88)), W[:, 2] - dz))[:, None], F, legs, 3000, V))
    if shorts:
        for h_, k_, a_ in zip(hip, knee, ank):
            h_, k_, a_ = A(*h_), A(*k_), A(*a_)

            def leg(p):
                d = smin(seg(p, h_ * .55 + k_ * .45, k_, .068, .050), seg(p, k_, a_, .046, .033), .03)
                d = smin(d, ell(p, k_ * .68 + a_ * .32 + A(0, .022, 0), (.043, .042, .115)), .03)      # calf
                return smin(d, ell(p, k_ + A(0, -.022, .004), (.034, .030, .042)), .015)      # kneecap
            Q = np.array([h_ * .55 + k_ * .45, k_, a_])
            part(leg, Q.min(0) - .08, Q.max(0) + .08, .007, 'skin', 800)

    # feet
    shoe = 'skin' if monk else ('f_d8d6d0', 'f_1a1614', 'f_30343c')[look % 3]
    sandal = (shorts and look != 8) or skirt or sit
    for a_ in ank:
        if sandal and not monk:
            def bare(p, a_=a_):
                q = p - A(a_[0], a_[1], .016)
                d = smin(ell(q, (0, -.095, .026), (.038, .078, .026)), ell(q, (0, .004, .036), (.030, .042, .040)), .03)
                d = smin(d, seg(q, (0, .0, .05), (0, .0, .13), .031, .033), .02)
                for k in range(5):
                    d = smin(d, ell(q, (-.026 + .0125 * k, -.168 + .004 * abs(k - 1.5), .014), (.0078, .017, .011)), .004)
                return np.maximum(d, .001 - q[..., 2])
            part(bare, (a_[0] - .06, a_[1] - .21, -.004), (a_[0] + .06, a_[1] + .07, .16), .0055, 'skin', 330)

            def flop(p, a_=a_):
                q = p - A(a_[0], a_[1], 0)
                d = np.maximum(np.minimum(ell(q, (0, -.10, .008), (.047, .100, .03)), ell(q, (0, .004, .008), (.038, .056, .03))), q[..., 2] - .018)
                band = smax(smax(ell(q, (0, -.095, .042), (.046, .086, .036)), -ell(q, (0, -.095, .038), (.040, .080, .031)), .002), abs(q[..., 1] + .098) - .017, .003)
                return np.maximum(np.minimum(d, band), .001 - q[..., 2])
            part(flop, (a_[0] - .06, a_[1] - .215, -.004), (a_[0] + .06, a_[1] + .075, .10), .0055, 'f_2a1c16', 260)
            continue

        def boot(p, a_=a_):
            q = p - A(a_[0], a_[1], 0)
            d = smin(ell(q, (0, -.105, .034), (.044, .085, .040)), ell(q, (0, -.005, .045), (.036, .052, .050)), .035)
            d = smin(d, seg(q, (0, .0, .06), (0, .0, .13), .037, .036), .02)
            sole = np.maximum(np.minimum(ell(q, (0, -.10, .012), (.048, .096, .035)), ell(q, (0, .0, .012), (.040, .060, .035))), q[..., 2] - .022)
            return np.maximum(np.minimum(d, sole), .002 - q[..., 2])
        part(boot, (a_[0] - .065, a_[1] - .21, -.006), (a_[0] + .065, a_[1] + .075, .15), .0065, shoe, 330)

    if carry and not sit:      # shopping: a knotted plastic bag or a paper one, held in the right hand
        h_ = A(-(.226 if fem else .243) - .012, -walk * -.24 - .035, .845)

        def shop(p):
            q = p - h_
            if carry == 'paper':
                d = rbox(q, (-.03, 0, -.235), (.052, .125, .15), .006)
                loop = abs(np.hypot(q[..., 1], (q[..., 2] + .085) * .75) - .062) - .004
                return np.minimum(d, np.maximum(np.maximum(loop, abs(q[..., 0] + .02) - .005), -.09 - q[..., 2]))
            z = q[..., 2]
            a = np.arctan2(q[..., 0], q[..., 1])
            d = ell(q, (-.028, 0, -.235), (.062, .105, .120)) + .004 * np.sin(a * 9 + z * 30)
            return smin(d, seg(q, (-.018, 0, -.14), (0, 0, .005), .026, .010), .05)
        part(shop, h_ - A(.12, .16, .40), h_ + A(.06, .16, .04), .0075, 'f_e6e4de' if carry == 'plastic' else 'f_b08a5a', 420)

    if apron:
        def bib(p):
            d = trunk(p, prof, .034)
            return smax(smax(d, p[..., 1] + .035, .01), np.maximum(abs(p[..., 0]) - .05 - .115 * smooth(1.36 + dz, 1.14 + dz, p[..., 2]), p[..., 2] - 1.36 - dz), .01)
        ap = [(.52 + dz, .17, .125, 0)] + prof
        base = prof
        prof = ap
        part(bib, (-.21, -.19, .56 + dz), (.21, .02, 1.38 + dz), .008, apron, 700)
        out[shirt_at] = (press(out[shirt_at][0], torso, bib), *out[shirt_at][1:])
        prof = base
    if pack:
        def bag(p):
            d = rbox(p, (0, .185, 1.24), (.135, .068, .20), .05)
            d = smin(d, rbox(p, (0, .245, 1.15), (.095, .03, .085), .025), .012)
            for s in (-1, 1):
                for a_, b_ in (((s * .10, .10, 1.44), (s * .105, -.02, 1.475)), ((s * .105, -.02, 1.475), (s * .115, -.112, 1.36)), ((s * .115, -.112, 1.36), (s * .150, -.055, 1.13)), ((s * .150, -.055, 1.13), (s * .13, .13, 1.08))):
                    d = smin(d, seg(p, a_, b_, .015, .015), .008)
            return d
        part(bag, (-.2, -.15, 1.0), (.2, .30, 1.52), .009, 'f_20262c', 1000)
        out[shirt_at] = (press(out[shirt_at][0], torso, bag), *out[shirt_at][1:])
    if monk:
        def robe(p):
            d = trunk(p, [(.10, .200, .165, .01), (.5, .198, .158, .01), (.9, .200, .148, .012), (1.2, .195, .138, .004), (1.38, .188, .115, .01), (1.455, .13, .085, .014), (1.49, .07, .07, .014)])
            d = smin(d, smin(seg(p, (-.17, .008, 1.42), (-.24, .012, 1.165), .066, .074), seg(p, (-.24, .012, 1.165), (-.25, -.03, .90), .074, .080), .03), .03)      # covered left arm
            return smax(d, -ell(p, (.21, .0, 1.47), (.125, .16, .16)), .02)      # bare right shoulder
        base_, over_ = (lambda p: .13 - p[..., 2]), (lambda p: -ell(p, (.21, .0, 1.47), (.125, .16, .16)))
        neck = lambda p: -ell(p, (0, -.010, 1.530), (.066, .074, .066))
        V, F, rim = cut_open(lambda p: np.maximum(np.maximum(robe(p), base_(p)), neck(p)), [(base_, robe), (neck, robe), (over_, lambda p: over_(p) - .02)], (-.36, -.2, .10), (.24, .2, 1.52), .009)
        W = drape(V, F, rim & (V[:, 2] > 1.2) | (V[:, 2] > 1.43), figure, (-.4, -.3, .0), (.4, .3, 1.6), .10, 34, .8)
        out.append((W, F, 'monk', 4200, V))
        part(lambda p: smin(trunk(p, prof, -.012), seg(p, (.165, .008, 1.405), (.215, .010, 1.27), .055, .043), .04), (-.2, -.14, 1.05), (.29, .15, 1.52), .009, 'skin', 700)
    return out


def stored(key):
    """Sculpting and fitting one person takes about half a minute, so the result is kept on disk until this file changes."""
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'people_cache')
    os.makedirs(d, exist_ok=True)
    src = open(__file__, encoding='utf8').read().split('\ndef person(')[0]
    f = os.path.join(d, hashlib.md5((repr(key) + src).encode()).hexdigest() + '.pkl')
    if not os.path.exists(f):
        got = sculpt(*key)
        with open(f, 'wb') as h: pickle.dump(got, h)
    with open(f, 'rb') as h: return pickle.load(h)


def person(b, shirt='f_3a5a80', legs='f_22242c', walk=.0, sit=False, skirt=False, h=1., apron=None, look=None, hair=None, pack=False, monk=False, shorts=False, strap=None, carry=None, sleeve=False, detail=.18 if WEB else 2.5):
    """Add one figure to builder b, facing -Y."""
    look = sum(map(ord, shirt + str(apron))) % 10 if look is None else look
    hair = hair or ('none' if monk else {3: 'bun', 5: 'long', 6: 'tail', 9: 'long'}.get(look, ('short', 'side')[look % 2]))
    key = (look, shirt, legs, walk, sit, skirt, apron, hair, pack, monk, shorts, strap, carry, sleeve)
    if os.environ.get('PEOPLE_KEYS'):      # only list who is needed, for baking side by side
        open(os.environ['PEOPLE_KEYS'], 'a').write(repr(key) + '\n')
        b.add([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)], 'skin')
        return
    if key not in _made:
        _made[key] = stored(key)
    dz = -.45 if sit else 0
    for V, F, mat, tris, *rest in _made[key]:
        if F is None:
            v, t = ribbons(*V, int(np.clip(380 * detail * detail, 60 if detail > .15 else 40, 3600)), 1 if detail > 1.5 else 3 if detail < .5 else 2)
        else:
            v, t = thin(V, F, max(tris * detail, 170 if tris > 600 else 70))
        uv = None
        if mat == 'skin':
            u, w = (v[:, 0] - FX) / FW, (v[:, 2] - dz - FZ) / FH
            w = w - HEAD / FH
            if v[:, 2].max() - dz < 1.60:      # limbs use the plain skin above the hairline
                u, w = .5 + .3 * np.sin(v[:, 2] * 9), .955 + .02 * np.cos(v[:, 1] * 20)
            u, w = np.clip(u, .015, .985), np.clip(w, .015, .985)
            uv = (np.stack([u + look % COLS, w + look // COLS], 1) / (COLS, ROWS))[t]
            back = v[t][:, :, 1].mean(1) > .035      # the picture is a front view: keep it off the nape
            uv[back] = (A(look % COLS, look // COLS) + (.5, .955)) / (COLS, ROWS)
        else:      # cloth wraps round without a break
            uv = (rest_uv(V, rest[0], v) if rest else np.stack([v[:, 0] - v[:, 1], v[:, 2]], 1))[t]
        b.add(v, t, mat, True, uv)



JEANS, BLACK = 'f_2f3f60', 'f_1a1b20'
OUTFITS = (      # evening market crowd: tees, jeans, shorts, sling bags, tube skirts and shopping
    dict(shirt='f_e4e2dc', legs=BLACK, strap='f_17181b'), dict(shirt='f_9fb0c8', legs=JEANS, sleeve=True), dict(shirt='f_1f3558', legs=BLACK, strap='f_4a3424'),
    dict(shirt='lace', legs='sinh', skirt=True, strap='f_241a1a'), dict(shirt='f_17181c', legs='f_766650', shorts=True), dict(shirt='f_d6c8aa', legs='sinh', skirt=True, carry='plastic'),
    dict(shirt='f_7a3a66', legs=JEANS, carry='paper'), dict(shirt='batik', legs=BLACK, carry='plastic'), dict(shirt='f_dcdcd8', legs='f_222a40', shorts=True, strap='f_17181b'),
    dict(shirt='f_454c4a', legs=JEANS, strap='f_5a4030'))


def naga(b, x, y):
    """Lanna stair serpent: scaled body down the balustrade, raised neck, open jaw and flame crest. y: top end of the stair."""
    if 'naga' not in _made:
        path = [(0, 1.0, 2.25), (0, -.4, 2.0), (0, -1.6, 1.45), (0, -2.7, .72), (0, -3.5, .42), (0, -4.15, .72), (0, -4.35, 1.35), (0, -4.15, 2.0), (0, -4.25, 2.5)]
        rad = [.33, .34, .34, .34, .33, .31, .28, .25, .22]

        def f(p):
            q = p * A(1, 1, 1); q[..., 0] = abs(q[..., 0])
            d = np.full(p.shape[:-1], 9.)
            for u, v, r0, r1 in zip(path, path[1:], rad, rad[1:]):
                d = smin(d, seg(p, u, v, r0, r1), .10)
            along = p[..., 1] * .8 - p[..., 2] * .6
            d = d + .014 * np.sin(along * 24 + 2.2 * np.cos(q[..., 0] * 12)) * smooth(2.45, 2.2, p[..., 2])      # scales
            for k in range(11):      # fins along the back and neck
                t = k / 11 * (len(path) - 2); i = int(t); c = A(*path[i]) * (1 - t + i) + A(*path[i + 1]) * (t - i)
                n = A(0, .15, 1) if i < 4 else A(0, .95, .3)
                d = smin(d, seg(p, c + n * .28, c + n * .52 + A(0, .10, .02), .075, .012), .05)
            h = smin(ell(p, (0, -4.36, 2.72), (.235, .33, .235)), seg(p, (0, -4.50, 2.74), (0, -5.02, 2.80), .165, .085), .10)      # skull and upper jaw
            h = smin(h, seg(p, (0, -4.96, 2.83), (0, -5.05, 3.04), .06, .015), .05)      # curled nose
            h = smin(h, seg(p, (0, -4.36, 2.55), (0, -4.84, 2.40), .13, .055), .05)      # lower jaw
            h = smax(h, -seg(p, (0, -4.62, 2.60), (0, -5.1, 2.585), .035, .10), .03)
            h = smin(h, seg(q, (.075, -4.90, 2.73), (.08, -4.92, 2.57), .024, .004), .01)      # fangs
            h = smin(h, ell(q, (.165, -4.50, 2.83), (.06, .075, .062)), .02)
            h = smin(h, seg(q, (.12, -4.62, 2.90), (.20, -4.36, 3.00), .04, .02), .03)      # brows
            for y0, z0, y1, z1, r in ((-4.42, 2.92, -4.30, 3.62, .11), (-4.28, 2.90, -4.02, 3.36, .10), (-4.18, 2.80, -3.82, 3.08, .085)):      # flame crest, bending forward at the tip
                m = (0, (y0 + y1) / 2 + .10, (z0 + z1) / 2)
                h = smin(h, smin(seg(p, (0, y0, z0), m, r, r * .72), seg(p, m, (0, y1 - .06, z1), r * .72, .012), .03), .04)
            h = smin(h, smin(seg(q, (.18, -4.24, 2.66), (.36, -4.04, 2.84), .075, .05), seg(q, (.36, -4.04, 2.84), (.37, -3.98, 3.10), .05, .01), .03), .04)      # cheek fins
            return smin(d, h, .08)
        _made['naga'] = thin(*net(f, (-.55, -5.25, .02), (.55, 1.4, 3.75), .030), 1500 if WEB else 14000)
    v, t = _made['naga']
    b.add(v + (x, y, 0), t, 'gold', True, np.stack([v[:, 0] - v[:, 1], v[:, 2]], 1)[t])


def buddha(b, x, y, z, s):
    """Seated Lanna Buddha, right hand touching the earth. Faces -Y; s = scale (2.7 units tall)."""
    def f(p):
        q = p * A(1, 1, 1); q[..., 0] = abs(q[..., 0])
        d = smin(ell(p, (0, -.22, .20), (.95, .52, .20)), ell(q, (.70, -.30, .22), (.34, .34, .21)), .10)
        d = smin(d, seg(p, (-.55, -.50, .30), (.30, -.62, .34), .15, .11), .06)      # shin and foot on top
        body = smin(ell(p, (0, .06, .80), (.36, .25, .55)), ell(p, (0, .0, 1.18), (.47, .27, .32)), .15)
        body = smin(body, seg(q, (0, .05, 1.42), (.44, .05, 1.38), .15, .155), .10)
        d = smin(d, body, .08)
        d = smin(d, smin(seg(p, (-.53, .03, 1.36), (-.66, -.04, .92), .125, .10), smin(seg(p, (-.66, -.04, .92), (-.64, -.55, .52), .10, .068), seg(p, (-.64, -.58, .50), (-.62, -.67, .16), .070, .035), .04), .04), .05)
        d = smin(d, smin(seg(p, (.53, .03, 1.36), (.64, -.02, .90), .125, .10), smin(seg(p, (.64, -.02, .90), (.20, -.48, .50), .10, .07), ell(p, (.02, -.52, .47), (.21, .11, .05)), .05), .04), .05)
        d = smin(d, seg(p, (.27, -.20, 1.42), (.10, -.27, .72), .055, .05), .02)      # robe fold over the left shoulder
        d = smin(d, seg(p, (0, .02, 1.45), (0, .0, 1.72), .135, .125), .07)
        h = smin(ell(q, (0, .0, 1.96), (.215, .245, .27)), ell(q, (0, -.05, 1.82), (.155, .175, .16)), .08)
        h = smin(h, seg(q, (0, -.215, 2.03), (0, -.292, 1.895), .018, .040), .03)
        h = smin(h, seg(q, (.02, -.236, 2.030), (.135, -.186, 2.055), .017, .011), .012)
        h = smin(h, ell(q, (.082, -.206, 1.972), (.060, .036, .030)), .006)
        h = smin(h, ell(q, (0, -.226, 1.808), (.078, .036, .022)), .006)
        h = smin(h, ell(q, (.222, .02, 1.87), (.026, .052, .17)), .02)
        cap = smin(ell(q, (0, .03, 2.03), (.228, .245, .22)), smin(ell(q, (0, .04, 2.27), (.13, .135, .12)), seg(q, (0, .04, 2.34), (0, .04, 2.66), .062, .008), .04), .05)
        a = np.arctan2(p[..., 0], p[..., 1] - .03)
        cap = smax(cap + .010 * np.sin(a * 26) * np.sin(p[..., 2] * 88), 2.055 - .75 * (p[..., 1] + .20) - p[..., 2], .008)
        return smin(d, np.minimum(h, cap), .012)
    v, t = thin(*net(f, (-1.12, -.92, -.04), (1.12, .52, 2.72), .021), 9500)
    b.add(v * s + (x, y, z), t, 'gold', True, np.stack([v[:, 0] - v[:, 1], v[:, 2]], 1)[t] * s * .3)


if __name__ == '__main__' and '--bake' in sys.argv:      # blender -b -P people.py -- --bake KEYS i n
    f, i, n = sys.argv[-3:]
    for k in sorted(set(open(f).read().splitlines()))[int(i)::int(n)]:
        stored(eval(k)); print('BAKED', k[:60], flush=True)
elif __name__ == '__main__':       # contact sheet for looking at the sculpts
    bpy.ops.wm.read_homefile(use_empty=True)
    from kit import B, put
    define_materials()
    S = bpy.context.scene
    fig = [dict(look=i, **o) for i, o in enumerate(OUTFITS)] + [dict(shirt='f_5a6a50', look=4, apron='f_5a4030')]
    n = 0
    for i, k in enumerate(fig):
        for j, det in enumerate((float(os.environ.get('DETAIL', 2.5)),)):
            b = B(); person(b, detail=det, **k)
            me = b.mesh(f'P{i}{j}'); n = len(me.polygons)
            print('FIG', i, det, n, 'tris')
            put(me, 'P', i * .62, j * 2.2, 0, (.45, -.45, 3.5)[i % 3])
    b = B(); b.box(2, 3, -.1, 40, 40, .1, 'concrete'); put(b.mesh('floor'), 'P', 0, 0)
    w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True
    next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND').inputs[0].default_value = (.5, .6, .8, 1)
    l = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); l.data.energy = 3; l.rotation_euler = (.8, .1, -.6); S.collection.objects.link(l)
    S.render.engine = 'CYCLES'; S.cycles.samples = 12; S.cycles.use_denoising = True
    for d in ('OPTIX',):
        p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = d; p.refresh_devices()
        S.cycles.device = 'GPU'
    for tag, loc, tgt, lens in (('body', (3.1, -6.2, 1.5), (3.1, 0, .92), 34), ('face', (1.4, -2.9, 1.62), (1.4, 0, 1.5), 38)):
        c = bpy.data.objects.new(tag, bpy.data.cameras.new(tag)); S.collection.objects.link(c)
        c.location = loc; c.data.lens = lens
        from mathutils import Vector
        c.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        S.camera = c; S.render.resolution_x, S.render.resolution_y = 1500, 760
        S.render.filepath = sys.argv[-1].replace('.png', f'_{tag}.png')
        bpy.ops.render.render(write_still=True)
