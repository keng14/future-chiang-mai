"""Sculpting with blended distance fields: the Buddha and the nagas, and the cloth simulation that dresses the monk of humans.py."""
import bpy, math, os, sys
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
    mesh = lambda n, v, f: (lambda me: (me.from_pydata(v.tolist(), [], [list(q) for q in f]), me)[1])(bpy.data.meshes.new(n))
    col, o = bpy.data.objects.new('body', mesh('body', *(net(body, lo, hi, .013) if callable(body) else body))), bpy.data.objects.new('cloth', mesh('cloth', V, F))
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


# ---------- faces: one picture per person, projected from the front ----------


#        z     width  depth  y
_made = {}


def naga(b, x, y, mat='goldscale'):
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
        v, t = thin(*net(f, (-.55, -5.25, .02), (.55, 1.4, 3.75), .030), 4500 if WEB else 14000)
        best, uv, run = np.full(len(v), 9.), np.zeros((len(v), 2)), 0.      # scales run along the body: u around it, v from head to tail
        for p, q in zip(np.array(path), np.array(path)[1:]):
            L = norm(q - p); k = (q - p) / L; s = np.clip((v - p) @ k, 0, L); d = v - p - s[:, None] * k; near = norm(d) < best
            uv[near] = np.stack([np.arctan2(d[:, 0], d @ A(0, k[2], -k[1])) / (2 * math.pi) * 1.9, -run - s], 1)[near]; best = np.minimum(best, norm(d)); run += L
        uv = uv[t]; uv[..., 0] -= np.round((uv[..., 0] - uv[:, :1, 0]) / 1.9) * 1.9      # triangles across the belly seam
        _made['naga'] = v, t, uv
    v, t, uv = _made['naga']
    b.add(v + (x, y, 0), t, mat, True, uv)


def lion(b, z):
    """Seated Lanna guardian lion facing -Y: broad chest, open jaw with fangs, a mane of gold flames."""
    def body(p):
        q = p * A(1, 1, 1); q[..., 0] = abs(q[..., 0])
        d = smin(ell(q, (.30, .42, .42), (.25, .46, .42)), seg(p, (0, .55, .48), (0, .02, 1.22), .40, .38), .14)
        d = smin(d, ell(p, (0, -.20, 1.12), (.40, .35, .42)), .12)
        d = smin(d, seg(q, (.25, -.26, 1.0), (.26, -.50, .14), .18, .125), .09)
        d = smin(d, seg(q, (.36, .10, .35), (.42, -.10, .14), .14, .11), .08)
        for c in (.17, .26, .35):      # toes
            d = smin(d, seg(q, (c, -.50, .10), (c, -.76, .065), .075, .055), .025)
            d = smin(d, seg(q, (c + .15, -.02, .10), (c + .15, -.32, .06), .07, .05), .025)
        h = smin(ell(p, (0, -.32, 1.88), (.33, .35, .32)), rbox(p, (0, -.66, 1.76), (.20, .21, .115), .09), .10)
        h = smin(h, ell(q, (.10, -.80, 1.72), (.11, .10, .085)), .04)      # lips
        h = smin(h, seg(p, (0, -.60, 1.95), (0, -.84, 1.87), .07, .085), .05)      # nose
        h = smin(h, seg(q, (.07, -.64, 2.06), (.27, -.50, 2.14), .06, .035), .04)      # brows
        h = smax(h, -ell(q, (.155, -.655, 1.965), (.075, .06, .055)), .03)      # eye sockets
        h = smin(h, smin(rbox(p, (0, -.58, 1.49), (.155, .20, .05), .045), seg(p, (0, -.68, 1.47), (0, -.80, 1.36), .07, .02), .04), .06)      # jaw and beard
        h = smin(h, seg(q, (.135, -.80, 1.68), (.13, -.80, 1.55), .03, .005), .012)      # fangs
        h = smin(h, seg(q, (.115, -.72, 1.51), (.12, -.73, 1.62), .025, .005), .012)
        h = smin(h, seg(q, (.25, -.20, 2.08), (.37, -.12, 2.36), .10, .02), .05)
        return smin(d, h, .12)

    def mane(p):
        d = np.full(p.shape[:-1], 9.)
        for ring, (r, y, z0, out, n) in enumerate(((.36, -.22, 1.86, .17, 9), (.43, -.04, 1.76, .22, 10), (.45, .14, 1.60, .24, 9))):
            for i in range(n):
                a = (i / (n - 1) - .5) * 4.6; c = A(math.sin(a) * r, y, z0 + math.cos(a) * r); o = A(math.sin(a), .45, math.cos(a)) * out
                m = c + o * .7; d = np.minimum(d, smin(seg(p, c, m, .085, .06), seg(p, m, m + o * .6 + A(0, .02, .10), .06, .008), .03))
        for i in range(9):      # necklace with drops
            a = (i / 8 - .5) * 2.6; c = A(math.sin(a) * .40, -.21 - math.cos(a) * .37, 1.17 - .12 * math.cos(a)); d = np.minimum(d, smin(ell(p, c, (.065, .05, .05)), seg(p, c, c - A(0, .01, .13), .035, .012), .03))
        d = np.minimum(d, smin(seg(p, (0, .86, .35), (0, 1.05, .85), .09, .11), smin(seg(p, (0, 1.05, .85), (0, .88, 1.35), .11, .14), seg(p, (0, .88, 1.35), (0, 1.02, 1.95), .13, .01), .06), .06))      # tail
        return np.minimum(d, smin(ell(p, (0, -.28, 2.22), (.16, .16, .08)), seg(p, (0, -.28, 2.26), (0, -.28, 2.72), .10, .008), .05))
    for f, m, n in ((body, 'wallwhite', 4200), (mane, 'gold', 4200)):
        v, t = thin(*net(f, (-.95, -1.0, .01), (.95, 1.25, 2.8), .03), n if WEB else n * 4)
        b.add(v + (0, 0, z), t, m, True)
    b.ball(0, -.55, z + 1.56, .12, .16, .04, 'red', 12, 6)
    for s in (-1, 1):
        b.ball(s * .155, -.645, z + 1.965, .058, .05, .05, 'goldlit', 12, 8); b.ball(s * .155, -.69, z + 1.965, .026, .015, .03, 'c_101010', 8, 6)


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
