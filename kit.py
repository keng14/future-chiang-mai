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


HUBS = {}      # mesh name: its wheels, as build.py's wheel() notes them


class B:
    def __init__(s):
        s.V, s.F, s.nv, s.mats, s.stack, s.hubs = [], [], 0, [], [Matrix()], []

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
        if s.hubs: HUBS[name] = s.hubs
        return me


def export_web(path):
    """Write the selected objects for the browser: WebP pictures and Meshopt geometry.
    Blender rounds every number to 12 bits, a metre off at the far end of this 6 km ground; here places keep 18 bits and only directions are rounded hard."""
    from io_scene_gltf2.io.exp import meshopt
    enc, plain = meshopt.MeshoptEncoder, meshopt.MeshoptEncoder.encode_attribute
    def encode(name, data, *more):
        meshopt.EXP_FILTER_BITS = 10 if 'NORMAL' in name or 'TANGENT' in name else 18
        if name.startswith('TEXCOORD'): data = (np.round(data * 8192) / 8192).astype(data.dtype)      # an eighth of a texel, and far fewer digits to send
        return plain(name, data, *more)
    enc.encode_attribute = staticmethod(encode); bits = meshopt.EXP_FILTER_BITS
    try:
        bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_image_format='WEBP', export_image_quality=80, export_meshopt_compression_enable=True,
                                  export_lights=False, export_cameras=False, export_animations=False)
    finally: enc.encode_attribute = staticmethod(plain); meshopt.EXP_FILTER_BITS = bits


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


# ---------- keeping models out of one another ----------
class Room:
    """What already stands where, as points on its surfaces. Things that may still move are fitted in between."""
    points, shape = {}, {}

    def __init__(self): self.cells = {}

    @classmethod
    def surface(cls, me, step):
        if me.name not in cls.points:
            me.calc_loop_triangles(); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t)
            a, b, c = v.reshape(-1, 3)[t.reshape(-1, 3)].transpose(1, 0, 2); n = np.ceil(np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2 / step ** 2).astype(int).clip(1, 4000)
            i = np.repeat(np.arange(len(n)), n); g = np.random.default_rng(1); u, w = g.random((2, len(i), 1)); u, w = np.where(u + w > 1, 1 - u, u), np.where(u + w > 1, 1 - w, w)
            p = a[i] + (b - a)[i] * u + (c - a)[i] * w; key = np.unique(np.floor(p / step * 2).astype(int), axis=0, return_index=True)[1]; cls.points[me.name] = p[key]
        return cls.points[me.name]

    def add(self, o, step=.4):
        m = np.array(o.matrix_basis); p = self.surface(o.data, step) @ m[:3, :3].T + m[:3, 3]; c = np.floor(p[:, :2] / 4).astype(int); i = np.lexsort(c.T); p, c = p[i], c[i]
        for q in np.split(np.arange(len(p)), np.flatnonzero((np.diff(c, axis=0) != 0).any(1)) + 1): self.cells.setdefault(tuple(c[q[0]]), []).append(p[q])

    def hits(self, o, x, y, k=1., box=False, slim=1.):
        """How many of those points lie within o, were it at x, y and k times as big: by its outline of rings, or by its box."""
        me, sc, z = o.data, o.scale.z * k, o.location.z
        if me.name not in self.shape:
            p = self.surface(me, .4); r = np.hypot(p[:, 0], p[:, 1]); R = np.quantile(r, .96); i = np.minimum(r / R * 8, 7.99).astype(int)
            rings = np.array([(p[i == j, 2].min(), p[i == j, 2].max()) if (i == j).any() else (0, 0) for j in range(8)]); self.shape[me.name] = R, rings, p.min(0), p.max(0)
        R, rings, lo, hi = self.shape[me.name]; far = (np.abs([lo, hi])[:, :2].max(0) @ (1, 1) if box else R) * sc
        near = [q for i in range(int((x - far) // 4), int((x + far) // 4) + 1) for j in range(int((y - far) // 4), int((y + far) // 4) + 1) for q in self.cells.get((i, j), ())]
        if not near: return 0
        q = (np.concatenate(near) - (x, y, z)) / sc
        if box:
            a = o.matrix_basis.to_euler().z; q = np.c_[q[:, 0] * math.cos(a) + q[:, 1] * math.sin(a), q[:, 1] * math.cos(a) - q[:, 0] * math.sin(a), q[:, 2]]; q[:, 0] *= sc / o.scale.x / k; m = .12 / sc
            return int(((q > lo + (m, m, .4 / sc)) & (q < hi - m)).all(1).sum())
        r = np.hypot(q[:, 0], q[:, 1]) / R / slim; i = np.minimum(r * 8, 7).astype(int)
        return int(((r < 1) & (q[:, 2] > rings[i, 0] + .15) & (q[:, 2] < rings[i, 1] - .05)).sum())

    def settle(self, objs, scales=(1,), steps=(), ok=lambda x, y: True, box=False, slim=1., allow=2, step=.4):
        """Each takes its own place if that is empty, else another size, else a spot close by, else it goes."""
        gone = moved = 0
        for o in objs:
            x, y = o.location[:2]
            tries = [(0, 0, k) for k in scales] + [(d * math.cos(a), d * math.sin(a), 1) for d in steps for a in np.arange(12) * pi / 6 + d]
            t = next((t for t in tries if (t[:2] == (0, 0) or ok(x + t[0], y + t[1])) and self.hits(o, x + t[0], y + t[1], t[2], box, slim) <= allow), None)
            if t is None: gone += 1; bpy.data.objects.remove(o); continue
            if t != (0, 0, 1): moved += 1; o.location.x += t[0]; o.location.y += t[1]; o.scale = o.scale * t[2]
            self.add(o, step)
        return f'{moved} moved or resized, {gone} left out'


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


# the monorail runs behind the temples and the brick chedi, then down inside the east wall; clear of every hall and tower in both themes
RAIL_LINE = [(-420, 150), (-300, 150), (-190, 156), (-130, 168), (-74, 178), (-20, 188), (45, 202), (110, 204), (165, 194), (202, 168), (218, 125), (221, 70), (226, 25), (243, -10), (275, -38), (335, -90), (470, -150), (800, -220)]
