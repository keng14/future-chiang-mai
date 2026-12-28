"""Mesh builder for the Chiang Mai scene. Units: metres."""
import bpy, math
import numpy as np
from mathutils import Matrix, Vector
from surfaces import *


LOD = .55 if WEB else 1      # fewer sides on round things in the browser version
sides = lambda n, least=5: n if n <= least else max(least, round(n * (.8 if WEB and 10 <= n <= 20 else LOD)))      # wheels and lamps are seen up close


def whole_tiles(u, mat):
    """Stretch a closed loop's u so the texture meets itself: no seam where the loop closes."""
    w = TILE.get(mat, (1, 1))[0]
    return u * max(1, round(u[-1] / w)) * w / max(u[-1], 1e-9)


# ---------- mesh builder ----------
BOXF = np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


class B:
    def __init__(s):
        s.V, s.F, s.nv, s.mats, s.stack = [], [], 0, [], [Matrix()]

    # transforms
    def push(s, x=0, y=0, z=0, rot=0, sc=1):
        s.stack.append(s.stack[-1] @ Matrix.LocRotScale(Vector((x, y, z)), Matrix.Rotation(rot, 3, 'Z'), Vector((sc,) * 3)))
        return s

    def pop(s):
        s.stack.pop()

    def add(s, verts, faces, mat, smooth=False, uv=None):
        T = np.array(s.stack[-1])
        verts = np.asarray(verts, float).reshape(-1, 3) @ T[:3, :3].T + T[:3, 3]
        faces = np.asarray(faces, int)
        if mat not in s.mats:
            s.mats.append(mat)
        s.V.append(verts)
        s.F.append((faces + s.nv, s.mats.index(mat), smooth, uv))
        s.nv += len(verts)

    # primitives
    def face(s, pts, mat):
        s.add(pts, [range(len(pts))], mat)

    def box(s, x, y, z, sx, sy, sz, mat, rot=0):
        """x, y centre; z base."""
        a, b = sx / 2, sy / 2
        p = np.array([(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0), (-a, -b, sz), (a, -b, sz), (a, b, sz), (-a, b, sz)], float)
        if rot:
            c, q = math.cos(rot), math.sin(rot)
            p[:, :2] = p[:, :2] @ np.array([(c, q), (-q, c)])
        s.add(p + (x, y, z), BOXF, mat)

    def grid(s, P, mat, closed=False, smooth=True, uv=None):
        P = np.asarray(P, float)
        m, n = P.shape[:2]
        k = n if closed else n - 1
        i, j = np.meshgrid(np.arange(m - 1), np.arange(k), indexing='ij')
        j2 = (j + 1) % n
        F = np.stack([i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j], -1).reshape(-1, 4)
        if uv is None:       # unroll the surface so the pattern runs on across every facet
            row = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).max(0)
            u = np.concatenate([[0], np.cumsum(row)])
            col = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))])
            col = P[0, 0, 2] + col * (-1 if P[-1, :, 2].mean() < P[0, :, 2].mean() else 1)
            uv = np.stack(np.meshgrid(whole_tiles(u, mat) if closed else u[:n], col), -1)
        uv = np.asarray(uv, float)
        uv = np.stack([uv[i, j], uv[i, j + 1], uv[i + 1, j + 1], uv[i + 1, j]], -2).reshape(-1, 4, 2)
        s.add(P.reshape(-1, 3), F, mat, smooth, uv)

    def loft(s, outlines, zs, mat, cap=None, smooth=False, base=False):
        P = np.array([[(x, y, z) for x, y in o] for o, z in zip(outlines, zs)])
        d = np.linalg.norm(np.roll(P[0], -1, 0) - P[0], axis=1)
        u = whole_tiles(np.concatenate([[0], np.cumsum(d)]), mat)
        v = zs[0] + np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))])
        uv = np.array([[(a, z) for a in u] for z in v])
        s.grid(P, mat, True, smooth, uv)
        if cap:
            s.face(P[-1], cap)
        if base:
            s.face(P[0][::-1], cap or mat)

    def lathe(s, prof, mat, x=0, y=0, n=16, smooth=True, cap=True):
        n = sides(n, 8)
        a = np.arange(n) * 2 * pi / n + pi / n
        s.loft([[(x + r * math.cos(t), y + r * math.sin(t)) for t in a] for r, _ in prof], [z for _, z in prof],
               mat, mat if cap else None, smooth)

    def tube(s, path, rad, mat, n=6, smooth=True, flat=1.):
        n = sides(n, 4)
        P = np.asarray(path, float)
        rad = np.broadcast_to(rad, len(P))
        t = np.gradient(P, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
        ref = np.array((0, 0, 1.)) if abs(t[:, 2]).mean() < .8 else np.array((0, 1., 0))
        u = np.cross(ref, t)
        u /= np.linalg.norm(u, axis=1)[:, None] + 1e-9
        v = np.cross(t, u)
        a = np.arange(n) * 2 * pi / n + pi / n
        ring = P[:, None] + rad[:, None, None] * (u[:, None] * np.cos(a)[None, :, None] + flat * v[:, None] * np.sin(a)[None, :, None])
        s.grid(ring, mat, True, smooth)
        s.face(ring[0][::-1], mat)
        s.face(ring[-1], mat)

    def hull(s, secs, mat, p=4., n=20, smooth=True):
        """Rounded body along x. secs: (x, half width, z bottom, z top)."""
        P = [[(x, y, z) for y, z in superellipse(0, (a + c) / 2, 2 * w, c - a, n, p)] for x, w, a, c in secs]
        s.grid(P, mat, True, smooth)
        s.face(P[0][::-1], mat)
        s.face(P[-1], mat)

    def ball(s, x, y, z, rx, ry, rz, mat, n=10, m=6):
        n, m = sides(n), sides(m, 4)
        if .09 < max(rx, ry, rz) < .5:      # lamp globes and fruit are seen up close
            n, m = max(n, 12), max(m, 7)
        th = np.linspace(-pi / 2, pi / 2, m + 1)
        s.grid([[(x + rx * math.cos(t) * math.cos(a), y + ry * math.cos(t) * math.sin(a), z + rz * math.sin(t))
                 for a in np.arange(n) * 2 * pi / n] for t in th], mat, True)

    def leaves(s, C, size, mats=('leaf0', 'leaf1', 'leaf2', 'leaf3')):
        C = np.asarray(C, float).reshape(-1, 3)
        for k, m in enumerate(mats):
            c = C[k::len(mats)]
            grow = 1.
            if WEB and m in CARDS:
                c, grow = c[::5], 1.85
            if not len(c):
                continue
            a = NR.normal(size=c.shape)
            a /= np.linalg.norm(a, axis=1)[:, None]
            b = np.cross(a, NR.normal(size=c.shape))
            b /= np.linalg.norm(b, axis=1)[:, None]
            z = grow * size * NR.uniform(.7, 1.3, (len(c), 1))
            F = np.arange(4 * len(c)).reshape(-1, 4)
            if m in CARDS:      # picture of a whole twig on each quad
                a, b = a * z * 1.5, b * z * 1.5
                s.add(np.stack([c - a - b, c + a - b, c + a + b, c - a + b], 1), F, m, uv=np.tile([(0, 0), (1, 0), (1, 1), (0, 1)], (len(c), 1, 1)).astype(float))
            else:
                s.add(np.stack([c + a * z, c + b * z * .55, c - a * z, c - b * z * .55], 1), F, m)

    def clump(s, x, y, z, r, n, size=.35, flat=.7, **k):
        d = NR.normal(size=(n, 3))
        d /= np.linalg.norm(d, axis=1)[:, None]
        s.leaves(d * NR.uniform(.55, 1, (n, 1)) * (r, r, r * flat) + (x, y, z), size, **k)

    def mesh(s, name):
        V = np.concatenate(s.V)
        nl = [f.shape[0] * f.shape[1] for f, *_ in s.F]
        loops = np.concatenate([f.ravel() for f, *_ in s.F])
        cnt = np.concatenate([np.full(len(f), f.shape[1]) for f, *_ in s.F])
        mi = np.concatenate([np.full(len(f), m) for f, m, *_ in s.F])
        sm = np.concatenate([np.full(len(f), q) for f, _, q, _ in s.F])
        start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        # box-projected UVs in metres, unless given
        p = V[loops]
        n = np.cross(V[loops[start + 1]] - V[loops[start]], V[loops[start + 2]] - V[loops[start]])
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
        t = np.stack([-n[:, 1], n[:, 0], np.zeros(len(n))], 1)
        land = np.isin(mi, [i for i, m in enumerate(s.mats) if m in ('forest', 'soil', 'grass')]) & (abs(n[:, 2]) > .4)      # not the steep banks
        flat = (abs(n[:, 2]) > .98) | land       # terrain is mapped from above, so slopes join up
        n[land] = (0, 0, 1)
        t[flat] = (1, 0, 0)
        t /= np.linalg.norm(t, axis=1)[:, None] + 1e-12
        b = np.cross(n, t)
        fi = np.repeat(np.arange(len(cnt)), cnt)
        uv = np.stack([(p * t[fi]).sum(1), (p * b[fi]).sum(1)], 1)
        o = 0
        for (f, _, _, given), k in zip(s.F, nl):
            if given is not None:
                uv[o:o + k] = given.reshape(-1, 2)
            o += k
        mats = [material(m) for m in s.mats]
        uv /= np.array([TILE[m] for m in s.mats])[mi][fi]
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel().astype(np.float32))
        me.loops.add(len(loops)); me.loops.foreach_set('vertex_index', loops.astype(np.int32))
        me.polygons.add(len(cnt)); me.polygons.foreach_set('loop_start', start.astype(np.int32))
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', mi.astype(np.int32))
        me.polygons.foreach_set('use_smooth', sm.astype(bool))
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel().astype(np.float32))
        me.update(calc_edges=True)
        return me


def collection(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def put(me, col, x=0, y=0, z=0, rot=0, sc=1, name=None):
    if isinstance(me, B):
        me = me.mesh(name)
    o = bpy.data.objects.new(name or me.name, me)
    o.location, o.rotation_euler, o.scale = (x, y, z), (0, 0, rot), (sc,) * 3
    collection(col).objects.link(o)
    return o


# ---------- outlines (counter-clockwise) ----------
def superellipse(cx, cy, w, d, n=40, p=4.):
    n = sides(n, 8)
    out = []
    for i in range(n):
        a = 2 * pi * i / n
        c, q = math.cos(a), math.sin(a)
        out.append((cx + w / 2 * math.copysign(abs(c) ** (2 / p), c), cy + d / 2 * math.copysign(abs(q) ** (2 / p), q)))
    return out


def rect(cx, cy, w, d):
    return [(cx - w / 2, cy - d / 2), (cx + w / 2, cy - d / 2), (cx + w / 2, cy + d / 2), (cx - w / 2, cy + d / 2)]


def redent(w, k=.12):
    """Square with stepped corners, the plan of a Lanna chedi base."""
    a, b, c = w / 2, w / 2 * (1 - k), w / 2 * (1 - 2 * k)
    q = [(a, -c), (a, c), (b, c), (b, b), (c, b), (c, a)]
    q = q[1:]
    out = []
    for r in range(4):
        co, si = [(1, 0), (0, 1), (-1, 0), (0, -1)][r]
        out += [(x * co - y * si, x * si + y * co) for x, y in q]
    return out


def spline(pts, n):
    """Catmull-Rom through pts, n samples."""
    P = np.array([pts[0], *pts, pts[-1]], float)
    out = []
    for u in np.linspace(0, len(pts) - 1 - 1e-6, n):
        i, t = int(u), u % 1
        a, b, c, d = P[i:i + 4]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)
