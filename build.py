"""Futuristic Chiang Mai. Run: blender -b -P build.py -- --glb   -> chiang_mai_future_v4.blend + .glb
Layout: +X runs along the south wall, +Y into the old town."""
import bmesh, bpy, math, os, sys
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import *
from people import buddha, lion, naga
from humans import dye, VISITORS, MONK, SELLERS, WALK, IDLE, STILLS, SEATED

assert bpy.app.background, 'this wipes the open file: run it with blender -b'
bpy.ops.wm.read_homefile(use_empty=True)   # not read_factory_settings: that uninstalls extension wheels
S = bpy.context.scene
define_materials()

X0, X1, Y1 = -100, 225, 230           # old town wall rectangle (south side at y=0)
GATES = (-15, 92)                     # gate centres on the south wall
F = 1428 / 2000                       # reference images: focal length / width
LIGHTS = []                           # (pos, watts, colour, radius)
WARM = (1, .55, .22)


# ================= cameras =================
def camera(name, loc, heading, pitch, f=F):
    c = bpy.data.cameras.new(name)
    c.sensor_width, c.lens, c.clip_end = 36, 36 * f, 6000
    o = bpy.data.objects.new(name, c)
    o.location = loc
    o.rotation_euler = (pi / 2 + math.radians(pitch), 0, math.radians(heading - 90))
    collection('Cameras').objects.link(o)
    return o


CAM = [camera('Cam1_Aerial', (-95, -130, 64), 60, -5.5),
       camera('Cam2_Street', (50, -31, 3.6), 14, 7, .56),
       camera('Cam3_Terrace', (-190, -90, 54), 47, -3.5)]
camera('Cam4_DoiSuthep', (32, 338, 77.6), 46.5, -1.5)
camera('Cam5_CityFromHill', (112, 376, 68.6), 252.7, -7)
S.camera = CAM[0]
bpy.context.view_layer.update()


def ray(cam, px, py, dist):
    """World point seen at pixel (px, py) of the 2000x1125 reference."""
    c = CAM[cam]
    f = c.data.lens / 36 * 2000
    return c.matrix_world @ (Vector(((px - 1000) / f, (562 - py) / f, -1)) * dist)


# ================= temples =================
def fins(b, path, up, size=.3, step=.42, thick=.05, mat='gold', lean=.45):
    """Flame leaves along a path. up: which way they rise, for each point of it."""
    P, U = np.asarray(path, float), np.asarray(up, float); d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s = np.arange(step / 2, d[-1], step); p, u = (np.stack([np.interp(s, d, q[:, k]) for k in range(3)], 1) for q in (P, U))
    t = np.stack([np.interp(s, d, np.gradient(P[:, k], d)) for k in range(3)], 1); o = np.cross(t, u) * thick
    m = p + u * size * .5 + t * size * lean * .15      # a broad foot, a belly, and a tip that curls over
    v = np.stack([p - t * step * .5, p + o, p + t * step * .5, p - o, m - t * step * .34, m + o * .8, m + t * step * .24, m - o * .8, p + u * size * 1.15 + t * size * lean], 1)
    b.add(v, (np.arange(len(s))[:, None, None] * 9 + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]).reshape(-1, 4), mat)
    b.add(v, (np.arange(len(s))[:, None, None] * 9 + [(i + 4, (i + 1) % 4 + 4, 8) for i in range(4)]).reshape(-1, 3), mat)


def hoop(b, x, y, z, r, rad, mat, n=32):
    """An upright ring that faces along y."""
    a, c = np.arange(n + 1) * 2 * pi / n, np.arange(6) * pi / 3
    b.grid([[(x + (r + rad * math.cos(k)) * math.cos(t), y + rad * math.sin(k), z + (r + rad * math.cos(k)) * math.sin(t)) for k in c] for t in a], mat, True)


def carving(b, half, z0, H, y, q):
    """What stands out from a gable: beams and posts that divide it, bosses, and the Wheel of the Law. half(z): its half width at a height."""
    lv = [z0 + H * k for k in (.035, .30, .50, .67, .81)]; f = y + q * .09
    for i, z in enumerate(lv):
        w = half(z) - .12
        b.box(0, f, z, 2 * w, .2, .17, 'gold'); b.box(0, f + q * .05, z + .05, 2 * w, .2, .06, 'red')
        top = lv[i + 1] if i < 4 else z0 + H * .93
        m = max(0, int(half(top) / (1.15 if i else 1.3)))
        for k in range(-m, m + 1):
            x = k * half(top) / (m + .35)
            if i or k: b.box(x, f - q * .01, z + .17, .13, .17, top - z - .17, 'gold')
        if i == 0:
            zc, r = (z + top) / 2 + .08, (top - z) * .36
            b.face([(r * 1.3 * math.cos(t), f - q * .03, zc + r * 1.3 * math.sin(t)) for t in np.arange(28) * pi / 14 * -q], 'red')
            for a, c in ((1, .07), (.80, .03), (.24, .06)): hoop(b, 0, f + q * .04, zc, r * a, c, 'gold')
            for k in range(8): t = k * pi / 4; b.tube([(r * .22 * math.cos(t), f + q * .04, zc + r * .22 * math.sin(t)), (r * math.cos(t) + 1e-3, f + q * .04, zc + r * math.sin(t))], .035, 'gold', 5)
            t = np.linspace(0, 2 * pi, 49); u = np.stack([np.cos(t), 0 * t, np.sin(t)], 1); fins(b, u * r * 1.07 + (0, f + q * .03, zc), u, .28 * r, .3 * r, .05)
            for sx in (-1, 1): x = sx * 1.5 * half(top) / (m + .35); hoop(b, x, f, zc, r * .46, .05, 'gold', 20); b.ball(x, f + q * .03, zc, r * .26, .09, r * .26, 'goldlit', 12, 7)      # midway between two posts


def roof(b, w, l, eave, ridge, mat, temple=True, crest=False):
    trim = 'gold' if temple else 'wood'
    H = ridge - eave
    z = lambda t: eave + H * (1 - t) ** 1.35
    for t0, t1, dz in ((0, .6, 0), (.5, 1, -.45)):
        ts = np.linspace(t0, t1, 7)
        for sx in (1, -1):
            top = [[(sx * w * t, y, z(t) + dz) for y in (-l, l)] for t in ts]
            b.grid(top, mat, smooth=False)
            b.grid(np.array(top) - (0, 0, .22), 'wood', smooth=False)
            for y in (-l, l):
                q = math.copysign(1, y)
                if not temple:
                    b.tube([(sx * w * t, y, z(t) + dz + .08) for t in ts], .17, trim, 5)
                    continue
                P = np.array([(sx * w * t, y, z(t) + dz) for t in ts][::-1]); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]      # bargeboard from the eave up, with its row of flames
                u = np.stack([-t[:, 2], 0 * t[:, 0], t[:, 0]], 1) * -sx; o = np.array((0, q * .09, 0))
                b.grid(np.stack([P - u * .26 + o, P + u * .16 + o, P + u * .16 - o, P - u * .26 - o], 1), 'gold', True, False); b.tube(P + u * .02 + o, .06, 'red', 5)
                fins(b, P + u * .15, u, .34, .44)
                e = P[0]
                c = spline([(-.2, 0, .05), (.32, .05, .02), (.74, .12, .26), (.90, .16, .70), (.80, .16, 1.12), (.94, .22, 1.62)], 17) * (sx, q, 1) + e
                b.tube(c, np.linspace(1, 0, 17) ** .7 * .17 + .012, 'gold', 8)
                for k in range(3): f = c[6 + 3 * k]; b.tube([f, f + (sx * .24, 0, .02), f + (sx * .36, 0, .17)], [.07, .05, .004], 'gold', 5)
            b.tube([(sx * w * t1, -l, z(t1) + dz - .08), (sx * w * t1, l, z(t1) + dz - .08)], .1, trim, 4)
    b.tube([(0, -l, ridge + .1), (0, l, ridge + .1)], .2, 'plaster', 8)
    if temple: b.box(0, 0, ridge + .22, .16, 2 * l, .14, 'stone')
    if crest:      # finials along the ridge, and a small tiered spire in the middle
        for y in np.arange(-l + 1.1, l - .6, .9):
            if abs(y) > .8: b.lathe([(.05, ridge + .34), (.10, ridge + .46), (.03, ridge + .56), (.06, ridge + .64), (.01, ridge + .92)], 'gold', 0, y, 8)
        for k in range(5): r = .62 - k * .12; b.lathe([(r * .7, ridge + .3 + k * .36), (r * .7, ridge + .42 + k * .36), (r, ridge + .46 + k * .36), (r * .35, ridge + .66 + k * .36)], 'goldlit', 0, 0, 14)
        b.lathe([(.06, ridge + 2.0), (.09, ridge + 2.2), (.01, ridge + 3.1)], 'gold', 0, 0, 10)
    for q in (-1, 1):
        y = q * (l - .55)
        prof = [(w * t, y, z(t) - .25) for t in np.linspace(0, .97, 7)]
        pts = [(-x, a, c) for x, a, c in prof[:0:-1]] + prof
        b.face(pts if q < 0 else pts[::-1], 'gable' if temple else 'wood')
        if temple:
            carving(b, lambda v: w * (1 - max(0, (v + .25 - eave) / H) ** (1 / 1.35)) - .1, eave - .2, H, y, q)
            p = spline([(0, 0, 0), (0, .42, .45), (0, .62, 1.0), (0, .42, 1.55), (0, .30, 2.05), (0, .52, 2.6), (0, 1.02, 3.2)], 17) * (1, q, 1) + (0, q * l, ridge)
            b.tube(p, np.interp(np.linspace(0, 1, 17), (0, .25, .5, .62, .75, 1), (.27, .25, .15, .17, .10, .01)), 'gold', 9)      # chofa
            b.tube([p[9], p[9] + (0, q * .36, .03), p[9] + (0, q * .52, -.10)], [.10, .06, .01], 'gold', 6)


def pelmet(b, x0, x1, y, z, drop):
    """Carved board under a beam, cut to a hanging arch between two columns."""
    u = np.linspace(-1, 1, 25); x = x0 + (x1 - x0) * (u + 1) / 2
    c = z - .2 - (drop - .2) * abs(u) ** 2.4 - .07 * abs(np.sin(u * 3 * pi))
    for o in (-.05, .05): b.grid([[(a, y + o, k) for a, k in zip(x, c)], [(a, y + o, z) for a in x]], 'gable', smooth=False)
    b.tube([(a, y, k) for a, k in zip(x, c)], .065, 'gold', 6)


def temple_window(b, glass):
    """Temple window in a wall that faces -y at y 0, 4.6 high from the floor: turned bars, open shutters with stencilled gold, a flame pediment."""
    b.box(0, .17, 1.2, 1.1, .46, 2.3, glass)
    b.box(0, -.10, .82, 1.5, .26, .15, 'stone'); b.box(0, -.13, .97, 1.78, .36, .12, 'gold'); b.box(0, -.10, 1.09, 1.6, .26, .07, 'red')
    for sx in (-1, 1):
        b.box(sx * .73, -.08, 1.16, .2, .22, 2.4, 'gold'); b.box(sx * .59, -.06, 1.16, .09, .16, 2.4, 'red')
        b.box(sx * 1.15, -.035, 1.16, .64, .05, 2.36, 'wood'); b.box(sx * 1.15, -.07, 1.24, .52, .04, 2.2, 'laikham')
        b.lathe([(.12, 3.9), (.15, 4.0), (.04, 4.1), (.01, 4.45)], 'gold', sx * .78, -.12, 8)
    for x in np.linspace(-.44, .44, 5): b.lathe([(.035, 1.16), (.05, 1.3), (.028, 1.45), (.055, 1.7), (.028, 1.95), (.05, 2.1), (.035, 2.24)], 'red', x, -.09, 8, cap=False)
    b.box(0, -.09, 2.24, 1.1, .1, .07, 'gold'); b.box(0, -.09, 3.56, 1.78, .3, .14, 'gold'); b.box(0, -.07, 3.7, 1.5, .24, .12, 'red'); b.box(0, -.09, 3.82, 1.7, .3, .08, 'gold')
    a = np.array([(-.78 + .78 * t, -.14, 3.9 + 1.05 * t ** 1.5) for t in np.linspace(0, 1, 7)]); m = a[::-1] * (-1, 1, 1)
    b.face(list(a) + list(m[1:]), 'gable')
    for s, p in ((-1, a), (1, m[::-1])): b.tube(p, .05, 'gold', 5); fins(b, p, np.tile((s * .75, 0, .66), (7, 1)), .17, .19, .035)


def column(b, x, y, z, h, r=.3):
    """Red lacquer with gold stencils between a stone foot and a lotus capital."""
    b.box(x, y, z, r * 3.4, r * 3.4, .16, 'stone')
    b.lathe([(r * 1.6, z + .16), (r * 1.7, z + .3), (r * 1.25, z + .42), (r * 1.3, z + .5)], 'stone', x, y, 20)
    b.lathe([(r * 1.1, z + .5), (r, z + h - .95)], 'laikham', x, y, 20, cap=False)
    for k in (.5, 1.5, h - 1.15): b.lathe([(r * 1.1, z + k), (r * 1.2, z + k + .06), (r * 1.1, z + k + .12)], 'gold', x, y, 20, cap=False)
    b.lathe([(r, z + h - .95), (r * 1.15, z + h - .8), (r * 1.1, z + h - .62), (r * 1.75, z + h - .2), (r * 1.85, z + h - .1), (r * 1.5, z + h)], 'goldlit', x, y, 20)
    t = np.linspace(0, 2 * pi, 25); u = np.stack([np.cos(t), np.sin(t), 0 * t], 1); fins(b, u * r * 1.2 + (x, y, z + h - .72), u * .5 + (0, 0, .87), .42, r * .55, .06, lean=0)


def viharn(name, L=30, W=13, wall='wallwhite', rf='roof_brown', h=5.6):
    b = B()
    foot = ((0, 0), (0, .22), (-.07, .26), (-.10, .36), (-.30, .46), (-.30, .86), (-.14, .94), (-.05, 1.04), (0, 1.08), (0, 1.3))      # lotus moulding round the base
    b.loft([rect(0, 0, W + 3 + 2 * o, L + 3 + 2 * o) for o, _ in foot], [v for _, v in foot], 'wallwhite', 'stone')
    b.loft([rect(0, 0, W + 2.2 + 2 * o, L + 2.2 + 2 * o) for o in (-.05, 0, 0, -.03)], [1.3, 1.36, 1.6, 1.65], 'stone', 'stone')
    z = 1.65
    body = L - 6
    hw, yb, ya = W / 2 - 1, 2.4 + body / 2, 2.4 - body / 2      # a real room: four walls, floor, ceiling and pillars
    for sx in (-1, 1):
        b.box(sx * (hw - .17), 2.4, z, .34, body, h, wall)
        b.box(sx * (hw + 1.2) / 2, ya + .17, z, hw - 1.2, .34, h, wall)
        for i in range(max(2, int(body // 5))):
            y = ya + 2.2 + i * (body - 7) / max(1, int(body // 5) - 1)
            b.lathe([(.34, z), (.34, z + .5), (.26, z + .6), (.25, z + h - .9)], 'laikham', sx * hw * .5, y, 14)
            b.lathe([(.27, z + 1.1), (.275, z + 1.5), (.27, z + 1.52)], 'gold', sx * hw * .5, y, 14, cap=False); b.lathe([(.26, z + h - 1.3), (.42, z + h - .7)], 'gold', sx * hw * .5, y, 14)
            b.box(sx * hw * .5, y, z + h - .75, .3, 1.6, .2, 'wood')
        b.box(sx * 1.35, ya - .75, z, .1, 1.3, 3.6, 'wood'); b.box(sx * 1.29, ya - .75, z + .3, .04, 1.1, 3.0, 'laikham')      # open door leaves
    b.box(0, yb - .17, z, W - 2, .34, h, wall)
    b.box(0, ya + .17, z + 3.7, 2.4, .34, h - 3.7, wall)
    b.box(0, 2.4, z, W - 2.7, body - .7, .03, 'wood'); b.box(0, 1.2, z + .03, 2.2, body - 6, .015, 'f_7a1420')
    b.box(0, 2.4, z + h - .55, W - 2.7, body - .7, .1, 'red')
    b.box(0, 2.4, z + h - .5, W - 1.8, body + .2, .45, 'gold')
    for sx in (-1, 1):      # plinth, open at the door
        for o, k in ((.2, .18), (.06, .34), (.14, .5)):
            b.box(sx * (W / 2 - 1 + o / 2 + .02), 2.4, z + k - (.18 if k < .5 else .16), o + .04, body + .3, .18, 'stone')
        b.box(sx * (W / 2 - .85 + 1.8) / 2, 2.4 - body / 2 - .05, z, W / 2 - .85 - 1.8, .2, .5, 'stone')
    b.box(0, 2.4 + body / 2 + .05, z, W - 1.7, .2, .5, 'stone')
    for sx in (-1, 1):
        n = int(body // 4)
        for i in range(n):
            y = 2.4 - body / 2 + (i + .5) * body / n
            b.push(sx * hw, y, z, sx * pi / 2); temple_window(b, 'interior' if i % 3 else 'wood'); b.pop()
        for i in range(n + 1):      # pilasters, each with a carved bracket that carries the eave
            y = min(max(2.4 - body / 2 + i * body / n, ya + .25), yb - .25); x = sx * hw
            b.box(x + sx * .2, y, z, .45, .5, h, wall); b.box(x + sx * .22, y, z, .55, .6, .6, 'stone'); b.box(x + sx * .22, y, z + h - 3.55, .53, .58, .2, 'gold')
            p = spline([(.40, 0, -3.3), (.62, 0, -2.75), (1.35, 0, -2.45), (1.62, 0, -2.1), (2.05, 0, -1.84)], 11) * (sx, 1, 1) + (x, y, z + h); c = [(x + sx * .42, y, z + h - 2.05), (x + sx * .42, y, z + h - 3.3)]
            for o in (-.05, .05): b.face([v + (0, o, 0) for v in p] + [np.array(v) + (0, o, 0) for v in c], 'gable')
            b.tube(p, np.interp(np.linspace(0, 1, 11), (0, .5, 1), (.05, .10, .07)), 'gold', 6); b.tube([c[0], p[-1]], .05, 'gold', 5)
    yf = 2.4 - body / 2
    for sx in (-1, 1):
        b.box(sx * 1.52, yf - .1, z, .5, .4, 3.7, 'gold'); b.box(sx * 1.30, yf - .08, z, .12, .5, 3.7, 'red'); b.box(sx * 1.52, yf - .14, z, .62, .5, .5, 'stone'); b.box(sx * 1.52, yf - .32, z + .6, .3, .06, 2.9, 'laikham')
    for i, w in enumerate((3.9, 3.2, 2.4, 1.6, .9)):      # a tiered spire over the door
        b.box(0, yf - .14, z + 3.7 + i * .34, w, .5, .1, 'gold'); b.box(0, yf - .12, z + 3.8 + i * .34, w - .35, .4, .24, 'gable')
        for sx in (-1, 1): b.tube([(sx * (w / 2 - .1), yf - .3, z + 3.8 + i * .34), (sx * (w / 2 + .05), yf - .32, z + 3.98 + i * .34), (sx * (w / 2 + .01), yf - .32, z + 4.2 + i * .34)], [.08, .05, .005], 'gold', 5)
    for sx in (-1, 1):
        b.box(sx * W * .3, yf - .04, z + .9, 1.9, .16, 3.3, 'gold'); b.box(sx * W * .3, yf - .1, z + 1.05, 1.6, .1, 3, 'laikham')
        for y in (yf - 2.6, yf - 5):
            for x, c in ((W / 2 - 1.2, h - .9), (W * .2, h)): column(b, sx * x, y, z, c)      # the outer ones stand under the low part of the roof
        b.box(sx * (W / 2 - 1.2), yf - 2.5, z + h - 1.3, .34, 5.2, .42, 'laikham'); b.box(sx * (W * .35 - .6), yf - 5.2, z + h - 1.3, W * .3 - .9, .3, .42, 'gable')
        pelmet(b, sx * (W * .2 + .32), sx * (W / 2 - 1.5), yf - 5.05, z + h - 1.3, .8)
        # naga balustrade
        y0 = -L / 2 - 1.2
        naga(b, sx * 2.68, y0)
    pelmet(b, -W * .2 + .32, W * .2 - .32, yf - 5.05, z + h - .6, 1.3)
    b.box(0, yf - 5.2, z + h - .6, W * .4 + .7, .4, .6, 'gable'); b.box(0, yf - 5.24, z + h - .66, W * .4 + .8, .5, .1, 'gold')
    for i in range(6):
        b.box(0, -L / 2 - 1.3 - (5 - i) * .5 + .25, 0, 4.8, .52, 1.60 - (5 - i) * .27, 'stone'); b.box(0, -L / 2 - 1.3 - (5 - i) * .5 + .23, 1.60 - (5 - i) * .27, 4.84, .56, .05, 'stone')
    e = z + h
    for k, (fl, dz) in enumerate(((.53, 0), (.43, 1.25), (.30, 2.5))):
        roof(b, W / 2 + 1.5 - k * .35, L * fl, e - 1.3 + dz, e + 5.6 + dz, rf, crest=k == 2)
    return b.mesh(name)


def altar():
    """Buddha on a lotus throne with candles, flowers and incense; faces -Y, floor at 0."""
    b = B()
    for w, d, z0, h, m in ((4.2, 3.0, 0, .5, 'red'), (3.7, 2.6, .5, .12, 'gold'), (3.4, 2.4, .62, .4, 'red'), (3.0, 2.1, 1.02, .1, 'gold')):
        b.box(0, .3, z0, w, d, h, m)
    for k in range(22):      # lotus petals
        a = 2 * pi * k / 22
        x, y, c, s = 1.15 * math.cos(a), .25 + .78 * math.sin(a), math.cos(a), math.sin(a)
        b.face([(x - .16 * s, y + .12 * c, 1.12), (x + .16 * s, y - .12 * c, 1.12), (x + .17 * c, y + .14 * s, 1.42)], 'gold')
    b.lathe([(1., 1.1), (.98, 1.4)], 'gold', 0, .25, 24)
    buddha(b, 0, .3, 1.38, .98)
    b.box(0, -2.0, 0, 3.4, .9, .75, 'f_b8862c'); b.box(0, -2.0, .75, 3.5, 1., .04, 'gold')
    for k in range(9):
        x = -1.5 + k * .375
        if k % 2:
            b.lathe([(.05, .79), (.1, .9), (.07, 1.02)], 'p_dcdcda', x, -2.0, 12); b.clump(x, -2.0, 1.12, .13, 14, .08, .8, mats=('flower' if k % 4 == 1 else 'pinkbloom',))
        else:
            b.lathe([(.09, .79), (.03, .83), (.03, .98), (.06, 1.0)], 'gold', x, -2.0, 12); b.tube([(x, -2., 1.0), (x, -2., 1.2)], .02, 'c_e8dcc0', 8); b.ball(x, -2., 1.24, .014, .014, .035, 'bulb', 8, 5)
    b.lathe([(.14, .79), (.17, .95), (.15, .95)], 'gold', 0, -2.3, 14)
    for k in range(5):
        b.tube([(-.05 + k * .025, -2.3, .9), (-.07 + k * .035, -2.3, 1.25)], .004, 'c_8a3a18', 4)
    for sx in (-1, 1):
        b.lathe([(.24, 0), (.2, .1), (.05, .2), (.05, 1.7), (.18, 1.8), (.2, 1.84)], 'gold', sx * 2.3, -1.6, 14); b.ball(sx * 2.3, -1.6, 1.98, .06, .06, .13, 'bulb', 10, 7)
        b.box(sx * .7, -3.4, .03, .62, .62, .09, 'f_b8262a')      # cushions
    return b.mesh('Altar')


def chattra(b, x, y, z, s, mat='goldlit'):
    """Tiered parasol of pierced metal with a fringe."""
    b.tube([(x, y, z), (x, y, z + 6.6 * s)], .07, mat, 7); b.lathe([(.28, z), (.3, z + .25), (.14, z + .4), (.18, z + .7), (.07, z + .9)], mat, x, y, 12)
    for i in range(5):
        r, u = .82 - i * .15, z + (4 + i * .52) * s
        b.lathe([(r * .97, u - .17), (r, u), (r * .55, u + .18 * s), (.07, u + .34 * s)], mat, x, y, 20, cap=False)
        t = np.linspace(0, 2 * pi, 25); c = np.stack([np.cos(t), np.sin(t), 0 * t], 1); fins(b, c * r * .98 + (x, y, u - .15), np.tile((0, 0, -1.), (25, 1)), .14, r * .42, .015, mat, 0)
    b.lathe([(.05, z + 6.5 * s), (.09, z + 6.7 * s), (.01, z + 7.5 * s)], mat, x, y, 8)


def chedi(name, H=34, W=15, mat='goldplate', base='wallwhite'):
    b = B()
    s = H / 34; trim = 'goldlit' if mat == 'goldlit' else 'gold'
    b.loft([rect(0, 0, W + 2 + 2 * o, W + 2 + 2 * o) for o in (0, 0, -.1, -.12, 0, 0)], [0, .2, .3, .7, .82, 1], base, 'paving')
    w, z = W, 1.
    prof = []
    for h, k in ((1.3, 1), (.4, 1.06), (.5, .92), (3., .84), (.5, .93), (.4, .98), (.5, .8), (1.6, .72), (.4, .78), (.5, .66)):      # every course has soft edges; the tall ones carry bands
        h *= s; c = min(.09, h * .2)
        for u, o in ((0, -c), (c, 0), *(((.16 * h, 0), (.16 * h + c, .14), (.16 * h + 2 * c, 0), (.84 * h - 2 * c, 0), (.84 * h - c, .14), (.84 * h, 0)) if h > .9 else ()), (h - c, 0), (h, -c)): prof.append((W * k + 2 * o, z + u))
        z += h
    b.loft([redent(q) for q, _ in prof], [q for _, q in prof], mat, mat)
    r = W * .32
    for i in range(3):
        b.lathe([(r * .98, z), (r, z + .1 * s), (r, z + .42 * s), (r * .96, z + .52 * s), (r * .96, z + .62 * s), (r * .93, z + .8 * s), (r * .93, z + 1.1 * s)], mat, n=14, smooth=False)
        r *= .9
        z += 1.1 * s
    t = np.linspace(0, 2 * pi, 57); c = np.stack([np.cos(t), np.sin(t), 0 * t], 1)
    for k, (q, h) in enumerate(((1.06, .75), (1.0, .6))): fins(b, c * r * q + (0, 0, z - .1 + k * .2), c * .35 + (0, 0, .94), h * s, 2 * pi * r * q / 28, .10, trim, 0)      # lotus under the bell
    b.lathe([(r * 1.02, z), (r * 1.03, z + .2 * s), (r, z + .6 * s), (r * .955, z + 1.2 * s), (r * .92, z + 1.8 * s), (r * .87, z + 2.45 * s), (r * .8, z + 3 * s), (r * .69, z + 3.5 * s), (r * .55, z + 3.9 * s), (r * .4, z + 4.2 * s)], mat, n=64)
    for q, h in ((.965, 1.15), (.935, 1.65)): b.lathe([(r * q, z + h * s), (r * q + .09, z + (h + .07) * s), (r * q - .01, z + (h + .16) * s)], trim, n=64, cap=False)
    z += 4.2 * s
    b.loft([rect(0, 0, r * .85 * q, r * .85 * q) for q in (.9, 1, 1, .9, .9, 1.04, 1.04)], [z + u * s for u in (0, .08, .25, .32, .5, .58, .8)], mat, mat)
    z += .8 * s
    rr, top = r * .42, H
    n = 11
    dz = (top - z) * .62 / n
    pr = []
    for i in range(n):
        q = rr * (1 - i / n * .8)
        pr += [(q * .78, z), (q * .95, z + dz * .2), (q, z + dz * .42), (q * .95, z + dz * .64), (q * .75, z + dz)]
        z += dz
    pr += [(rr * .12, z), (rr * .05, top), (.01, top + 1)]
    b.lathe(pr, trim, n=36)
    for i in range(4):
        zz = z + (top - z) * i * .2; q = rr * (.42 - i * .08)
        b.lathe([(q * .96, zz - .12 * s), (q, zz), (rr * .1, zz + .5 * s)], 'goldlit', n=20, cap=False)
    for k in range(4):
        b.push(rot=k * pi / 2)
        chattra(b, W / 2 + .2, W / 2 + .2, 1, s)
        y, zb = -W * .42, 1 + 2.3 * s      # a shrine on each side, with a Buddha within
        for sx in (-1, 1): b.box(sx * 1.0 * s, y - .25 * s, zb, .36 * s, .9 * s, 2.5 * s, trim); b.box(sx * 1.0 * s, y - .25 * s, zb + 2.3 * s, .5 * s, 1.05 * s, .2 * s, 'goldlit'); b.box(sx * 1.0 * s, y - .25 * s, zb, .5 * s, 1.05 * s, .25 * s, 'goldlit')
        b.box(0, y + .05 * s, zb, 1.7 * s, .3 * s, 2.5 * s, 'red'); b.box(0, y - .25 * s, zb, 1.7 * s, .8 * s, .35 * s, 'goldlit')
        if H > 30: buddha(b, 0, y - .25 * s, zb + .35 * s, .58 * s)
        for i, w in enumerate((2.7, 2.1, 1.5, .8)): b.box(0, y - .25 * s, zb + (2.5 + i * .36) * s, w * s, (1.1 - i * .12) * s, .1 * s, 'goldlit'); b.box(0, y - .25 * s, zb + (2.6 + i * .36) * s, (w - .3) * s, (1. - i * .12) * s, .26 * s, 'gable')
        p = np.array([(1.4 * s * (1 - u), y - .85 * s, zb + (2.5 + 2 * u ** 1.4) * s) for u in np.linspace(0, 1, 7)])
        for sx in (-1, 1): q = p * (sx, 1, 1); b.tube(q, .07 * s, 'goldlit', 5); fins(b, q, np.tile((sx * .8, 0, .6), (7, 1)), .3 * s, .3 * s, .05)
        f = W / 2 + .85      # railing of gilded spears
        for v in (1.35, 1.95): b.box(0, -f, v, 2 * f, .05, .06, 'gold')
        for x in np.linspace(-f, f, int(2 * f / .42), False):
            b.box(x, -f, 1, .05, .05, 1.1, 'gold'); b.lathe([(.055, 2.1), (.07, 2.16), (.005, 2.38)], 'gold', x, -f, 8)
        b.box(-f, -f, 1, .22, .22, 1.3, 'goldlit'); b.lathe([(.13, 2.3), (.18, 2.42), (.02, 2.8)], 'goldlit', -f, -f, 10)
        b.pop()
    return b.mesh(name)


def chedi_luang():
    """Broken brick chedi seen in image 3."""
    b = B()
    prof = []
    for w, z0, z1 in ((34, 0, 3), (32, 3, 6), (27, 6, 8), (24, 8, 9), (22, 9, 19.4)):      # each terrace stands on a foot and ends in a lip
        prof += [(w + .7, z0), (w + .7, z0 + .35), (w + .3, z0 + .5), (w, z0 + .7), (w, z1 - .6), (w + .4, z1 - .45), (w + .7, z1 - .3), (w + .7, z1)]
    prof += [(23.5, 19.5), (23.5, 20.4), (21, 21), (20, 23), (18, 23), (17, 26), (14.5, 26), (13.5, 29), (10, 29.5), (8, 32)]
    b.loft([redent(w, .1) for w, _ in prof], [z for _, z in prof], 'brick', 'brick')
    for k in range(4):
        b.push(rot=k * pi / 2)
        b.box(0, -12.2, 7.9, 8.8, 3., .5, 'stone'); b.box(0, -11.3, 8.4, 4.4, .5, 6.4, 'plaster')      # niche: a real recess with a Buddha in it
        for sx in (-1, 1):
            b.box(sx * 3.1, -12.3, 8.4, 2.1, 2.5, 6., 'brick'); b.box(sx * 3.1, -12.35, 8.4, 2.4, 2.7, .5, 'brick'); b.box(sx * 3.1, -12.35, 13.6, 2.4, 2.7, .3, 'stone')
            b.box(sx * 1.75, -12.3, 13.2, .7, 2.4, .7, 'brick'); b.box(sx * 1.2, -12.3, 13.9, 1.8, 2.4, .5, 'brick')      # corbelled arch
            b.box(sx * 9.6, -11.2, 9, 2.2, 1.2, 9.6, 'brick')
        for i, w in enumerate((8.6, 7.2, 5.4, 3.6, 1.9)):
            b.box(0, -12.3, 14.4 + i * .85, w, 2.6 - i * .22, .7, 'brick'); b.box(0, -12.3, 15.1 + i * .85, w + .3, 2.8 - i * .22, .15, 'stone')
        b.lathe([(.5, 18.6), (.6, 19), (.25, 19.6), (.3, 19.9), (.02, 21.4)], 'stone', 0, -12.3, 10)
        b.box(0, -12.2, 14.3, 1.4, .3, .08, 'warm')
        b.box(0, -12.2, 8.4, 3.4, 1.7, .5, 'goldlit'); buddha(b, 0, -12.1, 8.9, 1.45)
        for i in range(32):      # steps a person can climb: 25 cm high
            y = -13.85 - (31 - i) * .3205
            b.box(0, y, 0, 6, .33, .25 * (i + 1) - .05, 'stone'); b.box(0, y - .025, .25 * (i + 1) - .05, 6, .38, .05, 'stone')
        for sx in (-1, 1):
            b.tube([(sx * 3.4, -13.6, 8.1), (sx * 3.4, -23.9, .1)], .62, 'stone', 4, False)
            b.push(sx * 3.4, -19.3, sc=1.3); naga(b, 0, 0, 'stone'); b.pop()
        b.pop()
    for i in range(230):
        a, r = R.random() * 2 * pi, R.uniform(1, 9.5); k = R.uniform(.5, 1.7)
        b.box(r * math.cos(a), r * math.sin(a), 32 - r * .55 - 1.2, k * 1.5, k, k * R.uniform(.5, 1.1), 'brick', R.random() * 3)
    return b.mesh('ChediLuang')


def sala(name='Sala', rf='roof_brown'):
    b = B()
    b.loft([rect(0, 0, 7 + o, 9 + o) for o in (0, 0, -.3, -.3, 0, 0)], [0, .18, .28, .5, .62, .8], 'stone', 'stone')
    for x in (-2.6, 2.6):
        for y in (-3.6, 0, 3.6): column(b, x, y, .8, 3.2, .17)
        b.box(x, 0, 1.2, .5, 7, .07, 'wood'); b.box(x * 1.06, 0, 1.3, .07, 7.2, .07, 'wood')      # benches with a rail
        for y in np.arange(-3.3, 3.4, .33): b.box(x * 1.06, y, .8, .05, .05, .5, 'wood')
    b.box(0, 0, .8, 3, 5, .5, 'warm')
    roof(b, 4.2, 5, 3.7, 6.6, rf)
    roof(b, 3.4, 3.2, 5, 7.8, rf, crest=True)
    return b.mesh(name)


def lanna_house(name, rf='roof_brown', two=True):
    """Teak house with its ridge along y: posts or a plastered ground floor below, a balcony all round, and crossed kalae on the gables."""
    b = B()
    w, l = 9, 12
    frame = 'c_4a3020'

    def opening(x, z, wide, high, glass, shutters):      # in a wall that faces -y at y 0
        b.box(x, 0, z, wide, .1, high, glass); b.box(x, -.03, z - .12, wide + .36, .2, .12, frame); b.box(x, -.03, z + high, wide + .3, .16, .12, frame)
        for sx in (-1, 1):
            b.box(x + sx * (wide / 2 + .06), -.03, z, .12, .14, high, frame)
            if shutters: b.box(x + sx * (wide * .75 + .14), -.05, z, wide / 2, .05, high, 'wood')
        b.box(x, -.06, z, .05, .03, high, frame); b.box(x, -.06, z + high * .68, wide, .03, .05, frame)
    sides_ = ((-w / 2, 0, -pi / 2, l), (w / 2, 0, pi / 2, l), (0, -l / 2, 0, w), (0, l / 2, pi, w))
    if two:
        b.box(0, 0, 0, w, l, 3, 'wall_cream' if rf == 'roof_grey' else 'plaster'); b.box(0, 0, 0, w + .16, l + .16, .4, 'stone')
    else:      # open below, with a store room
        b.box(.8, 1.5, 0, 5, 6, 3, 'wood'); b.box(0, 0, 0, w, l, .12, 'concrete')
    for x in (-4.2, 0, 4.2):
        for y in (-5.7, -2, 2, 5.7):
            if not two: b.box(x, y, 0, .55, .55, .25, 'stone'); b.tube([(x, y, .2), (x, y, 3)], .17, 'wood', 8)
            elif abs(x) + abs(y) > 9: b.box(x * 1.06, y * 1.04, 0, .3, .3, 3, 'wood')
    b.box(0, 0, 2.86, w + .3, l + .3, .16, 'wood'); b.box(0, 0, 3, w + 1.6, l + 1.6, .2, 'wood')
    b.box(0, 0, 3.2, w, l, 3, 'wood'); b.box(0, 0, 5.3, w + .12, l + .12, .16, frame)
    for i, (x, y, a, L) in enumerate(sides_):
        b.push(x, y, 0, a)
        n = 4 if L > 10 else 3
        for k in range(n):
            u = (k - (n - 1) / 2) * 2.8
            opening(u, 4., 1.1, 1.35, 'interior' if (i + k) % 2 else 'canopy', (i + k) % 3 != 1)
            if two: opening(u, .45 if i == 2 and k == 1 else 1.1, 1.2, 2.1 if i == 2 and k == 1 else 1.3, 'wood' if i == 2 and k == 1 else 'interior' if (i * 2 + k) % 3 == 0 else 'canopy', False)
        for k in range(n + 1): b.box((k - n / 2) * (L - .3) / n, -.05, 3.2, .18, .16, 2.9, frame)
        o, L2 = -.72, L + 1.44      # balcony: rails, balusters, newel posts, and struts under the floor
        for v, h in ((4.18, .08), (3.32, .06)): b.box(0, o, v, L2, .1, h, 'wood')
        x = np.arange(-L2 / 2 + .2, L2 / 2, .36)
        q = np.array([(-.025, -.02, 3.38), (.025, -.02, 3.38), (.025, .02, 3.38), (-.025, .02, 3.38)]); v = np.concatenate([q, q + (0, 0, .8)]) + np.stack([x, 0 * x + o, 0 * x], 1)[:, None]
        b.add(v, (np.arange(len(x))[:, None, None] * 8 + [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]).reshape(-1, 4), 'wood')
        for k in range(n + 1):
            u = (k - n / 2) * (L2 - .12) / n
            b.box(u, o, 3.2, .13, .13, 1.16 if 0 < k < n else 2.3, 'wood')
            if two: b.tube([(u * .97, .0, 2.1), (u * .97, o + .1, 2.95)], .05, 'wood', 4)
        b.pop()
    if two: b.box(0, -l / 2 - .45, 0, 1.7, .8, .22, 'stone')
    R0, e, g = l / 2 + 1.5, 5.6, 9.6
    roof(b, w / 2 + 1.7, R0, e, g, rf, False)
    for q in (-1, 1):
        y = q * (R0 - .5)
        for x in np.arange(-4.2, 4.3, .6):      # battens on the gable
            top = e + 4 * (1 - abs(x) / 6.2) ** 1.35 - .35
            if top > 5.9: b.box(x, y, 5.75, .07, .1, top - 5.75, frame)
        b.box(0, y, 5.7, 10.2, .16, .16, frame); b.box(0, y, 7.2, 5.6, .14, .12, frame)
        for sx in (-1, 1): b.tube(spline([(-sx * .35, q * (R0 + .05), g - .25), (sx * .25, q * (R0 + .05), g + .5), (sx * .62, q * (R0 + .05), g + 1.05), (sx * .62, q * (R0 + .05), g + 1.5), (sx * .95, q * (R0 + .05), g + 1.9)], 9), np.linspace(.13, .03, 9), 'wood', 5, flat=.5)
    b.tube([(0, -R0, g + .12), (0, R0, g + .12)], .17, rf, 6)
    return b.mesh(name)


# ================= greenery =================
def tree(name, h, r, lights=False, flowers=False, clusters=11):
    b = B()
    b.tube([(0, 0, -.3), (.02, .02, .12 * h * .4), (.1, .1, h * .2), (.02, .16, h * .34), (-.1, .15, h * .5)], [.074 * h, .052 * h, .040 * h, .034 * h, .026 * h], 'bark', 15)
    for i in range(6):      # roots spread into the ground
        a = i * 1.05 + .3
        b.tube([(.03 * h * math.cos(a), .03 * h * math.sin(a), .055 * h), (.075 * h * math.cos(a), .075 * h * math.sin(a), .018 * h), (.13 * h * math.cos(a + .2), .13 * h * math.sin(a + .2), -.06)], [.022 * h, .016 * h, .006 * h], 'bark', 6)
    for i in range(clusters):
        a, q = i * 2.4, r * .72 * math.sqrt((i + .5) / clusters)
        c = (q * math.cos(a), q * math.sin(a), h * (.82 - .25 * (q / r) ** 2) + R.uniform(-.4, .4))
        b.tube([(0, .1, h * (.34 + .012 * (i % 7))), (c[0] * .4, c[1] * .4, h * .53), (c[0] * .75, c[1] * .75, c[2] - .1 * h), c], [.02 * h, .014 * h, .009 * h, .003 * h], 'bark', 7)
        for k in range(3):      # twigs inside the crown
            t = a + (k - 1) * .9
            b.tube([(c[0] * .75, c[1] * .75, c[2] - .1 * h), (c[0] * .75 + r * .3 * math.cos(t), c[1] * .75 + r * .3 * math.sin(t), c[2] + .02 * h * k)], [.006 * h, .002 * h], 'bark', 4)
        b.clump(*c, r * .47, 470, .074 * h ** .5, .72)
        if i > clusters * .55:      # lower boughs hang a little at the rim
            b.clump(c[0] * 1.12, c[1] * 1.12, c[2] - .11 * h, r * .27, 100, .07 * h ** .5, .9)
        if lights:
            b.clump(*c, r * .48, 7, .1, .75, mats=('bulb',))
        if flowers:
            b.clump(*c, r * .52, 60, .13, .75, mats=(flowers,))
    return b.mesh(name)


def palm(name='Palm', h=9):
    b = B()
    b.tube([(0, 0, 0), (.3, 0, h * .5), (.2, 0, h)], [.22, .16, .13], 'bark', 6)
    for i in range(15):
        a, up = i * 2.4, .2 + .9 * (i % 3) / 2
        p = [(.2 + 3.4 * t * math.cos(a), 3.4 * t * math.sin(a), h + 1.8 * up * t - 3 * t * t) for t in np.linspace(0, 1, 6)]
        q = np.array([-math.sin(a), math.cos(a), 0])
        p = np.array(p); b.tube(p, [.045, .04, .035, .03, .02, .01], 'palmleaf', 4)
        for t in np.linspace(.1, .99, 13):      # narrow leaflets that hang from the rib
            k = min(int(t * 5), 4); d = p[k + 1] - p[k]; o = p[k] + d * (t * 5 - k); d = d / np.linalg.norm(d); L = 1.15 * math.sin(pi * (.16 + .74 * t))
            for sd in (-1, 1): b.face([o - d * .09, o + sd * q * L * .5 + d * (L * .16 - .03) - (0, 0, L * .10), o + sd * q * L * .92 + d * L * .42 - (0, 0, L * .42), o + sd * q * L * .5 + d * (L * .16 + .13) - (0, 0, L * .06), o + d * .09], 'palmleaf')
    return b.mesh(name)


# ================= towers =================
def planter(b, pts, z, p=.5, r=.9, hang=.4, leaf=.36):
    for x, y in pts:
        if R.random() < p:
            b.clump(x, y, z + .5, r * R.uniform(.7, 1.3), int(3.2 / leaf ** 2), leaf * 1.3)
            if R.random() < hang:
                L = R.uniform(1.5, 4)
                n = int(L * 3 / leaf)
                b.leaves(np.c_[x + NR.normal(0, .35, n), y + NR.normal(0, .35, n), z - NR.uniform(0, L, n)], leaf)


def sickle(name, H, W=24, D=20, flare=26, side=-1, glass='win_tower', fh=3.7):
    """Leaning green tower with flared foot and a horn-tipped solar roof (image 1)."""
    b = B()
    n = int(H / fh)
    ext = lambda t: flare * max(0, 1 - t * 1.55) ** 2.6
    xl = lambda t: -W / 2 - ext(t) - 2.5 * math.sin(pi * t)
    xr = lambda t: W / 2 + ext(t) * .22 - 2.5 * math.sin(pi * t)
    dp = lambda t: D * (1 + .45 * max(0, 1 - 2.2 * t) ** 2)
    m = (lambda o: o) if side < 0 else (lambda o: [(-x, y) for x, y in o][::-1])
    for i in range(n):
        t, z = i / n, i * fh
        c, w, d = (xl(t) + xr(t)) / 2, xr(t) - xl(t), dp(t)
        o = m(superellipse(c, 0, w + 2.4, d + 2.4, 44))
        b.loft([o, o], [z, z + .55], 'white', 'white', base=True)
        g = m(superellipse(c, 0, w - .6, d - .6, 44))
        b.loft([g, g], [z + .55, z + fh], glass)
        planter(b, o, z + .55, .7 if t > .2 else .85, 1.15)
        b.loft([o, o], [z + .55, z + 1.35], 'glass')
    X = -side
    top = m(superellipse((xl(1) + xr(1)) / 2, 0, W, D, 44))
    b.loft([top, top], [n * fh, n * fh + .8], 'white', 'white')
    b.clump(0, 0, H + .5, W * .4, 500, .6, .25)
    a, e, y0 = -X * W * .42, X * W * .52, D * .42
    hz = lambda u: H + 1.5 + 14 * u ** 1.5
    prof = [(a + (e - a) * u, hz(u)) for u in np.linspace(0, 1, 9)]
    b.grid([[(x, -y0, z), (x, y0, z)] for x, z in prof], 'solar', smooth=False)
    b.grid([[(x, -y0, z - .4), (x, y0, z - .4)] for x, z in prof], 'white', smooth=False)
    for sy in (-1, 1):
        b.face([(x, sy * y0, z) for x, z in prof] + [(e, sy * y0, H), (a, sy * y0, H)], 'win_blue')
        # swooping ribs: one crosses the facade, one follows the straight edge
        ts = np.linspace(0, 1, 34)
        yy = [sy * (dp(t) / 2 + 1.3) for t in ts]
        ss = lambda t: t * t * (3 - 2 * t)
        r1 = [(-side * (xl(t) + (xr(t) - xl(t)) * ss(max(0, (t - .12) / .88))), y, t * H) for t, y in zip(ts, yy)]
        r2 = [(-side * (xr(t) + .8), y * .92, t * H) for t, y in zip(ts, yy)]
        r3 = [(-side * (xl(t) + (xr(t) - xl(t)) * (.18 + .3 * math.sin(pi * t))), y, t * H) for t, y in zip(ts, yy)]
        horn = [(e + X * .6, sy * y0 * .98, H + 8), (e + X * 1.6, sy * y0 * .9, H + 17), (e + X * 2.4, sy * y0 * .8, H + 23)]
        b.tube(r1 + horn, [1.05] * 34 + [.8, .5, .05], 'white', 8, flat=.6)
        b.tube(r2 + horn, [.9] * 34 + [.7, .4, .05], 'white', 8, flat=.6)
        b.tube(r3, .6, 'white', 6, flat=.6)
    return b.mesh(name)


def slab_tower(name, w, d, floors, slab='white', glass='win_tower', falls=(), rail='glass', fh=3.7, green=.5):
    """Stepped balcony tower (images 2 and 3)."""
    b, H = B(), floors * fh
    for i in range(floors):
        z = i * fh
        b.loft([rect(0, 0, w, d)] * 2, [z, z + fh], glass)
        b.box(0, 0, z, w + 1, d + 1, .4, slab)
        for sx, sy, L in ((0, -1, w), (0, 1, w), (1, 0, d), (-1, 0, d)):
            nb = int(L // 6)
            for k in range(nb):
                if (k * 7 + i * 3) % 5 == 0 or (i % 9 == 8):
                    continue
                q = -L / 2 + (k + .5) * L / nb
                out = 2.2 + (k + i) % 3 * .7
                cx = sx * (w / 2 + out / 2) if sx else q
                cy = sy * (d / 2 + out / 2) if sy else q
                bx, by = (out, L / nb - .5) if sx else (L / nb - .5, out)
                c = B() if sy < 0 and any(abs(q - x) < bx / 2 + 1.8 and z < H * top for x, top in falls) else b      # no balcony where the water comes down
                c.box(cx, cy, z, bx, by, .4, slab)
                ex, ey = cx + sx * out / 2, cy + sy * out / 2
                c.box(ex, ey, z + .4, .1 if sx else bx, .1 if sy else by, 1, rail)
                span = by if sx else bx
                if R.random() < green * 1.6:
                    planter(c, [(ex + (0 if sx else o), ey + (o if sx else 0)) for o in np.linspace(-span / 2 + .5, span / 2 - .5, 4)], z + .5, .85, 1.)
        if i % 9 == 8:   # sky garden floor
            planter(b, [(x, y) for x in np.linspace(-w / 2, w / 2, 8) for y in (-d / 2 - .3, d / 2 + .3)], z + .4, .9, 1.7)
            b.box(0, 0, z + .4, w + .6, d + .6, .15, 'warm')
    H = floors * fh
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box(sx * w / 2, sy * d / 2, 0, 1.2, 1.2, H + 3, slab)
            n = int(H * 7)   # ivy columns up the corners
            b.leaves(np.c_[sx * w / 2 + NR.normal(0, 1, n), sy * (d / 2 + .7) + NR.normal(0, .5, n), NR.uniform(0, H, n)], .6)
    for sx, sy, L in ((0, -1, w), (0, 1, w), (1, 0, d), (-1, 0, d)):      # fins between the bays, and a glass edge to the roof garden
        for k in range(1, int(L // 6)):
            q = -L / 2 + k * L / int(L // 6)
            if not any(sy < 0 and abs(q - x) < 2.8 for x, _ in falls): b.box(sx * (w / 2 + .35) if sx else q, sy * (d / 2 + .35) if sy else q, 0, .7 if sx else .22, .7 if sy else .22, H, slab)
        b.box(sx * (w / 2 + .3), sy * (d / 2 + .3), H + .8, .08 if sx else w + .6, .08 if sy else d + .6, 1.3, 'glass')
    for x in np.linspace(-w * .42, w * .42, 15): b.box(x, -d * .22, H + 4, .14, d * .36, .3, 'wood')      # pergola, plant room, mast
    for x in (-.4, 0, .4):
        for y in (-.36, -.08): b.box(x * w, y * d, H + .8, .25, .25, 3.2, slab)
    for x in (-.32, -.36 + .16): b.box(x * w, d * .22, H + .8, 2.2, 3, 2., 'concrete'); b.lathe([(.8, H + 2.8), (.8, H + 3.1), (.6, H + 3.1)], 'darkmetal', x * w, d * .22, 14)
    b.tube([(w * .2, d * .3, H + 5), (w * .2, d * .3, H + 13)], [.14, .03], 'darkmetal', 6)
    b.box(0, 0, H, w + 1, d + 1, .8, slab)
    b.box(0, d * .2, H, w * .5, d * .4, 5, 'win_blue')
    b.box(0, d * .2, H + 5, w * .56, d * .48, .3, 'solar')
    b.clump(0, 0, H + 1.4, w * .52, 900, .7, .3)
    for x, top in falls:
        z1 = H * top
        y = -d / 2 - 4.3
        for q, a, l, t in ((x, y - 2.6, 7.4, .5), (x, y + 2.6, 7.4, .5), (x - 3.45, y, .5, 4.8), (x + 3.45, y, .5, 4.8)):      # basin it falls into
            b.box(q, a, -.3, l, t, .85, 'stone')
        b.box(x, y, -.3, 6.5, 4.8, .55, 'water')
        xs = np.linspace(-1.6, 1.6, 9)
        zs = np.linspace(0, z1, 30)
        b.grid([[(x + u * (1 + .3 * (1 - z / z1)), y + .25 * math.sin(u * 7 + z * .15), z) for u in xs] for z in zs], 'fall')
        b.box(x, y + 1.8, z1 - .3, 4.6, 5, .6, slab)
        loose = B()      # thrown away: single threads of water looked like scratches, but the dice must roll on
        for q in range(26):
            loose.tube([(x + R.uniform(-2.2, 2.2), y - R.uniform(.1, .5), z0 := R.uniform(4, z1)), (x + R.uniform(-2, 2), y - .3, max(0, z0 - 9))], .05, 'fall', 3)
    return b.mesh(name)


def podium():
    b = B()
    for i, (w, d, z) in enumerate(((112, 60, 0), (104, 53, 5), (95, 46, 10), (84, 38, 15))):
        o = superellipse(0, 0, w, d, 72, 2.6)
        g = superellipse(0, 0, w - 5, d - 5, 72, 2.6)
        b.loft([g, g], [z, z + 4.4], 'win_shop')
        b.loft([o, o], [z + 4.4, z + 5.2], 'white', 'grass', base=True)
        b.loft([o, o], [z + 5.2, z + 6.1], 'glass')
        b.loft([superellipse(0, 0, w + .1, d + .1, 72, 2.6)] * 2, [z + 4.5, z + 4.65], 'warm')
        planter(b, o, z + 5.2, .75, 1.3, .6)
    return b.mesh('Podium')


# ================= vehicles, lanterns, people =================
def lantern(name, mat):
    b = B()
    n = 6
    prof = [(.84, 0), (.88, .25), (.98, 1.5), (.98, 2.2), (.84, 2.4)]
    a = np.arange(n) * 2 * pi / n
    P = [[(r * math.cos(t), r * math.sin(t), z) for t in a] for r, z in prof]
    b.grid(P, mat, True, False, uv=[[(k / n, z / 2.4) for k in range(n + 1)] for _, z in prof])
    b.face([(r[0], r[1], 2.4) for r in P[-1]], mat)
    b.lathe([(.05, .0), (.16, .15), (.02, .55)], 'bulb', n=6)
    return b.mesh(name)


def trail(mat, n=260):
    b = B()
    t = NR.random(n) ** 1.6
    p = np.c_[-3.2 * t ** 1.5 + NR.normal(0, .1 + .5 * t), .4 * np.sin(5 * t) + NR.normal(0, .1 + .4 * t), -4.8 * t]
    b.leaves(p, .035, mats=(mat,))
    return b.mesh('Trail_' + mat)


def rotor():
    b = B()
    for q in (0, 1):
        b.box(0, 0, q * .05, 2.9, .16, .03, 'darkmetal', q * pi / 2)
    return b.mesh('Rotor')


def boat_hull(b, trim='p_8a2418'):
    b.hull([(-4.6, .06, .85, 1.1), (-3.8, .3, .32, .74), (-2.2, .66, .04, .5), (0, .76, -.05, .44), (2.2, .68, .04, .5), (3.8, .34, .32, .74), (4.5, .08, .8, 1.02)], 'wood', 2.6)
    for sy in (-1, 1):
        b.tube([(-4.5, sy * .08, 1.06), (-3.8, sy * .3, .76), (-2.2, sy * .66, .53), (0, sy * .76, .48), (2.2, sy * .68, .53), (3.8, sy * .34, .76), (4.4, sy * .1, 1.0)], .05, trim, 6)


def boat():
    """Wooden moat boat with a cloth canopy and lanterns; bow towards -x."""
    b = B()
    boat_hull(b)
    for sy in (-1, 1):
        for x in (-1.5, .2, 1.9):
            b.tube([(x, sy * .62, .45), (x, sy * .62, 2.0)], .028, 'wood', 6)
        for x in (-1.5, 1.9):
            b.ball(x, sy * .66, 1.78, .1, .1, .14, 'bulb', 8, 6)
    q = np.linspace(-1, 1, 9)
    b.grid([[(x, .85 * k, 2.32 - .32 * k * k) for k in q] for x in np.linspace(-1.75, 2.15, 6)], 'f_b8862c')
    b.box(-.7, 0, .44, .35, 1.1, .2, 'wood'); b.box(.9, 0, .44, .35, 1.1, .2, 'wood')
    b.tube([(2.6, .3, 1.7), (3.6, .9, .1), (3.8, 1.05, -.5)], [.025, .025, .06], 'wood', 6)
    return b.mesh('Boat')


def market_boat(kind):
    """A seller's boat of the floating market: goods before, umbrella and bench behind; bow towards -x."""
    b = B(); boat_hull(b, ('p_8a2418', 'p_2a6a4a', 'p_c88a28')[kind]); b.box(-.9, 0, .34, 4.6, 1.1, .06, 'wood')
    goods = (('c_c04828', 'c_e8dcc0', 'c_d89a30'), ('c_5a8a3a', 'c_d8c060', 'c_c04828'), ('c_c86a9a', 'c_e8dcc0', 'c_a86ab0'))[kind]
    for i in range(12): basket(b, -2.8 + i // 2 * .52, (-.3, .3)[i % 2], .41, goods[i * 2 % 3 if i % 5 else 1], (2, 0, 0)[kind] if i % 4 else 2, WEB)
    if kind == 0: b.lathe([(.2, .41), (.27, .6), (.27, .8), (.24, .8), (.23, .72)], 'p_b8bcc0', .75, 0, 18, cap=False); b.lathe([(.235, .73), (.01, .74)], 'c_7a4a20', .75, 0, 18)
    b.box(1.9, 0, .44, .35, 1.1, .2, 'wood'); b.tube([(1.2, .42, .3), (1.2, .42, 2.62)], .025, 'wood', 7)
    n, col = 24, ('f_b83a2a', 'f_2a7a6a', 'f_d89a2c')[kind]
    for q in range(8):      # umbrella of eight panels
        a = [2 * pi * (q * 3 + k) / n for k in range(4)]
        b.grid([[(1.2 + r * math.cos(t), .42 * (r < .1) + r * math.sin(t), z - .05 * (k in (1, 2)) * (r > 1)) for k, t in enumerate(a)] for r, z in ((1.42, 1.92), (1.4, 2.04), (.8, 2.42), (.05, 2.6))], CREAM if q % 2 else col)
    b.tube([(1.2, .42, 1.95), (.5, .42, 1.9)], .012, 'wood', 5); b.ball(.5, .42, 1.8, .1, .1, .14, 'bulb', 10, 7)
    b.tube([(-4.3, 1.0, -.9), (-4.3, 1.0, 1.7)], .055, 'bark', 6); b.tube([(-4.3, 1.0, 1.2), (-4.1, .22, .92)], .015, 'c_c8b88a', 4)
    return b.mesh(f'MarketBoat{kind}')


def drone(name='AirTaxi', blades=True):
    b = B()
    prof = [(-2.6, .15, 0), (-2.1, .75, .05), (-1, 1.15, .15), (.5, 1.2, .2), (1.8, .8, .1), (2.8, .3, .15), (3.4, .05, .3)]
    a = np.arange(16) * 2 * pi / 16
    b.grid([[(x, r * math.cos(t), z + r * .82 * math.sin(t)) for t in a] for x, r, z in prof], 'white', True)
    b.ball(-.75, 0, .42, 1.55, 1., .82, 'canopy', 14, 8)
    b.ball(-2.45, 0, -.1, .22, .5, .1, 'headlight', 8, 4)
    b.tube([(-2., -1., -.25), (0, -1.24, -.1), (2, -.75, 0)], .05, 'tealbright', 4)
    b.tube([(-2., 1., -.25), (0, 1.24, -.1), (2, .75, 0)], .05, 'tealbright', 4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            e = (sx * 2.5 + .2, sy * 3.1, .75)
            b.tube([(sx * .9, sy * .9, .3), e], [.17, .1], 'white', 6)
            b.lathe([(.16, .6), (.16, 1.05), (.05, 1.2)], 'darkmetal', e[0], e[1], 8)
            for q in (0, 1) if blades else ():
                b.box(e[0], e[1], 1.1 + q * .05, 2.9, .16, .03, 'darkmetal', q * pi / 2 + sx * .5 + sy)
            b.ball(e[0], e[1], .55, .1, .1, .1, 'headlight' if sx < 0 else 'taillight', 6, 4)
    for sy in (-1, 1):
        b.tube([(-1.8, sy * .95, -1.35), (1.7, sy * .95, -1.35)], .06, 'darkmetal', 5)
        for x in (-1, 1):
            b.tube([(x, sy * .5, -.6), (x, sy * .95, -1.35)], .05, 'darkmetal', 5)
    return b.mesh(name)


def flyer(name='HoverCar'):
    b = B()
    a = np.arange(16) * 2 * pi / 16
    prof = [(-3.4, .1, .08, -.1), (-2.6, .9, .35, 0), (-1, 1.35, .6, .1), (1, 1.4, .6, .15), (2.6, 1.1, .4, .2), (3.2, .8, .2, .25)]
    b.grid([[(x, w * math.cos(t), z + h * math.sin(t)) for t in a] for x, w, h, z in prof], 'white', True)
    b.ball(-.2, 0, .45, 1.9, .95, .55, 'canopy', 14, 6)
    for sy in (-1, 1):
        b.box(2.2, sy * 1.5, .1, 1.6, 1, .12, 'white')
        b.box(3.2, sy * .6, .15, .12, .6, .14, 'taillight')
        b.box(-3, sy * .5, -.05, .3, .4, .1, 'headlight')
    b.face([(3.2, -.7, .25), (3.2, .7, .25), (12, .1, .25), (12, -.1, .25)], 'fall')
    return b.mesh(name)


def train(only=None):
    b = B()
    for c in range(3) if only is None else (only,):
        x = (c - 1) * 13 if only is None else 0
        o = [(-1.4, .2), (1.4, .2), (1.5, 1.2), (1.35, 2.9), (.9, 3.3), (-.9, 3.3), (-1.35, 2.9), (-1.5, 1.2)]
        ends = [(-6.2, 1), (6.2, 1)]
        if c == 0:
            ends = [(-9, .35), (-8, .7), (-6.4, .95)] + ends[1:]
        if c == 2:
            ends = ends[:1] + [(6.4, .95), (8, .7), (9, .35)]
        P = [[(x + ex, y * k, .2 + (z - .2) * k) for y, z in o] for ex, k in ends]
        b.grid(P, 'white', True, False)
        for q in (0, -1):
            b.face(P[q], 'canopy')
        for sy in (-1, 1):
            b.box(x, sy * 1.44, 1.45, 11.6, .12, 1.05, 'canopy')
            for k in range(8):
                b.box(x - 4.9 + k * 1.4, sy * 1.47, 1.5, 1.1, .12, .9, 'warm')
            b.box(x, sy * 1.5, .8, 12, .06, .15, 'c_3a78c8')
    for sy in (-1, 1):
        if only in (None, 0):
            b.box(-21.6 if only is None else -8.6, sy * .5, .9, .3, .3, .15, 'headlight')
        if only in (None, 2):
            b.box(21.6 if only is None else 8.6, sy * .5, .9, .3, .3, .15, 'taillight')
    return b.mesh('MonorailTrain' if only is None else f'TrainCar{only}')


def smooth_secs(secs, k=3):
    """Catmull-Rom through hull sections, so bodywork curves instead of kinking."""
    P = np.array(secs, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    t = np.arange(k)[:, None] / k
    f = lambda a, b_, c, d: .5 * (2 * b_ + (c - a) * t + (2 * a - 5 * b_ + 4 * c - d) * t ** 2 + (3 * b_ - a - 3 * c + d) * t ** 3)
    return np.vstack([*(f(*Q[i:i + 4]) for i in range(len(P) - 1)), P[-1:]])


def car(name, col):
    b = B()
    b.hull(smooth_secs([(-2.22, .55, .38, .62), (-2.15, .76, .3, .74), (-1.9, .84, .24, .84), (-1.0, .87, .22, .96), (1.2, .87, .22, .98), (1.95, .84, .26, .96), (2.16, .76, .34, .9), (2.22, .6, .42, .8)]), col, 5, 26)
    b.hull(smooth_secs([(-1.12, .70, .88, .95), (-.42, .64, .88, 1.40), (.1, .63, .88, 1.46), (.9, .62, .88, 1.43), (1.75, .66, .88, 1.0)]), 'canopy', 5, 26)
    b.hull(smooth_secs([(-.42, .5, 1.36, 1.42), (-.3, .56, 1.38, 1.465), (.2, .57, 1.40, 1.49), (.85, .55, 1.38, 1.465), (1., .48, 1.35, 1.42)], 2), col, 5)
    for sy in (-1, 1):
        for x in (-.35, .32, 1.05):
            b.tube([(x + (.3 if x > 1 else 0), sy * .74, .92), (x, sy * .635, 1.42)], .035, col, 4)
        b.tube([(-.95, sy * .8, .93), (-.8, sy * .93, .99)], .02, 'c_101012', 5); b.ball(-.78, sy * .97, 1.02, .075, .1, .07, col, 12, 8); b.box(-.72, sy * .97, .97, .02, .14, .1, 'canopy')
        for x in (-.85, .33, 1.3):      # door gaps and handles
            b.tube([(x, sy * .874, .34), (x + .02, sy * .876, .62), (x + .04, sy * .84, .92)], .008, 'c_0a0a0b', 4)
        for x in (.12, 1.08):
            b.box(x, sy * .872, .78, .17, .035, .03, 'p_b8bcc0')
        b.tube([(-.9, sy * .85, .27), (.95, sy * .85, .27)], .04, 'c_151515', 5)
        for x in (-1.38, 1.36):
            b.tube([(x, sy * .885, .33), (x, sy * .892, .33)], .39, 'c_0a0a0b', 30, False)
            wheel(b, x, sy * .81, .32, .095, 7)
        b.ball(-2.1, sy * .6, .66, .1, .17, .08, 'headlight', 12, 8)
        b.box(2.16, sy * .62, .72, .1, .26, .13, 'taillight')
        b.box(-2.2, sy * .62, .42, .06, .2, .09, 'c_0a0a0b')
    for k in range(4):
        b.box(-2.225, 0, .53 + k * .035, .03, .8, .014, 'p_b8bcc0')
    b.box(-2.19, 0, .5, .05, .84, .16, 'c_0a0a0b')
    b.box(2.22, 0, .56, .03, .5, .12, 'line'); b.box(-2.23, 0, .4, .03, .5, .11, 'line')
    b.box(2.12, 0, .3, .2, 1.3, .12, 'c_151515')
    return b.mesh(name)


def wheel(b, x, y, r=.27, w=.055, spokes=6, metal='p_b8bcc0'):
    """Rounded tyre, rim lip, spokes and hub, both sides."""
    first = sum(len(f) for f, *_ in b.F)
    b.tube([(x, y + k * w, r) for k in (-1, -.8, -.4, .4, .8, 1)], [r * .72, r * .93, r, r, r * .93, r * .72], 'c_101010', 42)
    a = np.arange(22) * 2 * pi / 22
    for s in (-1, 1):
        b.grid([[(x + R * r * math.cos(t), y + s * w * k, r + R * r * math.sin(t)) for t in a] for R, k in ((.74, 1.0), (.73, 1.14), (.63, 1.12), (.61, 1.0))], metal, True)
        for k in range(spokes):
            t = 2 * pi * k / spokes + .3
            b.tube([(x + .1 * r * math.cos(t), y + s * w * 1.1, r + .1 * r * math.sin(t)), (x + .66 * r * math.cos(t), y + s * w * 1.05, r + .66 * r * math.sin(t))], [r * .1, r * .065], metal, 4, True, .6)
        b.tube([(x, y + s * w * .9, r), (x, y + s * w * 1.3, r)], r * .17, metal, 12)
    b.hubs.append(((x, y, r), (r, w, spokes, metal), range(first, sum(len(f) for f, *_ in b.F))))


ROLL = {}      # wheels on their own, hub at the origin, by size
def unwheel(me):
    """A vehicle that drives: its body without wheels, and [(hub, wheel mesh)] to turn."""
    hubs = HUBS[me.name]
    for _, spec, _ in hubs:
        if spec not in ROLL:
            b = B(); b.push(0, 0, -spec[0]); wheel(b, 0, 0, *spec); ROLL[spec] = b.mesh(f'Wheel{len(ROLL)}')
    body, bm = me.copy(), bmesh.new(); body.name = me.name + '_Body'; bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for *_, q in hubs for i in q], context='FACES'); bm.to_mesh(body); bm.free()
    return body, [(at, ROLL[spec]) for at, spec, _ in hubs]


# ---------- people: bodies of humans.py. The browser gets only their places, since it moves them itself ----------
CAST, FOLK, PR = [], {}, random.Random(11)
if not WEB:
    with bpy.data.libraries.load(os.path.join(HERE, 'humans.blend')) as (src, to):
        to.meshes = [n for n in src.meshes if n.startswith('Folk')]
    FOLK = {tuple(map(int, m.name[4:].split('_'))): m for m in to.meshes}
SITTERS = sorted({k for k, p in FOLK if p == SEATED[0]}) or list(range(8))      # not in a tube skirt


def human(k, pose, x, y, z, rot, sc=1., on=None):
    """Person k frozen in one moment; on: the vehicle that carries them."""
    if WEB:
        return
    o = put(FOLK[k, pose], 'People', x, y, z, rot, sc)
    dye(o, k, PR.randrange(99)); o.parent = on


def stroller(slot, x, y, z, rot, sc=1.):
    k = (slot + 10 * PR.randrange(6)) % VISITORS
    human(k, PR.choice(STILLS), x, y, z, rot, sc)


def sitter(slot, x, y, z, rot):
    k = SITTERS[(slot + PR.randrange(9)) % len(SITTERS)]; z += .03
    CAST.append([x, y, z, rot, k, 2, -1]); human(k, SEATED[slot % 2], x, y, z, rot)


def monk(x, y, z, rot, sc=1.):
    CAST.append([x, y, z, rot, MONK, 0, -1]); human(MONK, WALK, x, y, z, rot, sc)


def seller(goods, x, y, z, rot):
    """Behind the stall at x, y. goods: which price list of the web app."""
    k = SELLERS[(goods + int(abs(x))) % 2]; x, y = x + .3 * math.cos(rot) - .92 * math.sin(rot), y + .3 * math.sin(rot) + .92 * math.cos(rot)
    CAST.append([x, y, z, rot, k, 0, goods]); human(k, PR.choice((WALK, WALK + 4, WALK + 8, WALK + 12)), x, y, z, rot)


# where people sit in a vehicle that points to -x: x, y, z, person, 2 = sitting, 3 = hands on the bar, 0 = standing, turned by; as in web/app.js
RIDERS = dict(TukTuk=[(-.60, 0, .41, 4, 3)], Scooter=[(.18, 0, .345, 0, 3)], ScooterRed=[(.18, 0, .37, 1, 3)], Boat=[(-.7, -.28, .235, 1, 2), (-.7, .28, .235, 7, 2), (.9, 0, .235, 5, 2), (3.1, 0, .50, 14, 0)],
              Songthaew=[(-.22, .36, .36, 4, 3), (.62, .60, .70, 1, 2, pi / 2), (1.75, .60, .70, 6, 2, pi / 2), (1.2, -.60, .70, 7, 2, -pi / 2), (2.15, -.60, .70, 0, 2, -pi / 2)],
              Tram=[(-2.86, .48, .62, 4, 3), (-1.75, -.62, .62, 1, 2), (-.68, .62, .62, 5, 2), (.39, -.75, .62, 7, 2), (.39, -.35, .62, 0, 2), (1.46, .62, .62, 6, 2), (2.53, -.62, .62, 1, 2)])


def crew(o):
    for x, y, z, k, how, *turn in RIDERS[o.data.name]:
        human(k, SEATED[2] if how == 3 else SEATED[k % 2] if how else WALK + 8, x, y, z, -pi / 2 + sum(turn), on=o)


def tuktuk():
    b = B()
    blue = 'p_16357e'
    b.box(.3, 0, .33, 2.6, 1.2, .1, 'darkmetal')
    b.hull([(-1.93, .16, .62, .86), (-1.88, .27, .48, 1.0), (-1.72, .38, .42, 1.12), (-1.45, .5, .4, 1.2), (-1.28, .58, .4, 1.22)], blue, 3.2)      # nose
    b.tube([(-1.45, 0, .62), (-1.45, 0, .3)], .06, 'darkmetal', 8)
    b.hull([(-1.72, .13, .5, .58), (-1.45, .15, .56, .64), (-1.18, .13, .46, .54)], blue, 3)
    b.box(-.7, 0, .38, 1.2, 1.25, .06, 'darkmetal')
    for sy in (-1, 1):
        b.box(.88, sy * .66, .42, 1.6, .05, .56, blue)
        b.box(-.6, sy * .64, .38, 1.4, .05, .16, blue)
        b.box(.88, sy * .69, .62, 1.6, .02, .05, 'p_d8a81c'); b.box(.88, sy * .69, .7, 1.6, .02, .03, 'p_b81c1c')
        b.tube([(.08, sy * .68, 1.0), (1.68, sy * .68, 1.0)], .028, 'stone', 8)
        for x, dx in ((-1.3, .16), (-.02, 0), (1.62, 0)):
            b.tube([(x, sy * .57, .98), (x + dx, sy * .6, 1.93)], .024, 'stone', 8)
        for k in range(4):
            b.tube([(.35 + k * .3, sy * .68, .98), (.35 + k * .3, sy * .68, 1.18)], .012, 'stone', 5)
        b.tube([(.1, sy * .68, 1.18), (1.62, sy * .68, 1.18)], .02, 'stone', 8)
        b.tube([(-1.9, sy * .25, .84), (-1.82, sy * .25, .84)], .11, 'stone', 16)
        b.ball(-1.9, sy * .25, .84, .035, .085, .085, 'headlight', 14, 8)
        b.ball(-1.72, sy * .42, .98, .05, .04, .04, 'taillight', 8, 5)
        b.box(1.7, sy * .52, .66, .05, .16, .1, 'taillight')
        b.tube([(-1.32, sy * .56, 1.32), (-1.42, sy * .74, 1.4)], .012, 'darkmetal', 5); b.ball(-1.43, sy * .77, 1.42, .02, .08, .06, 'darkmetal', 8, 5)
        wheel(b, 1.05, sy * .6)
    wheel(b, -1.45, 0)
    top = lambda x, q: 2.13 - .13 * abs(q) ** 2.4 - .09 * max(0, abs(x - .1) - 1.2) ** 1.5
    xs, qs = np.linspace(-1.62, 1.82, 13), np.linspace(-1, 1, 15)
    b.grid([[(x, .74 * q, top(x, q)) for q in qs] for x in xs], 'f_1c1f2a')
    b.grid([[(x, .72 * q, top(x, q) - .05) for q in qs] for x in xs], 'f_8a7a60')
    for sy in (-1, 1):
        for k in range(17):      # scalloped fringe
            x = -1.55 + k * .205
            b.face([(x, sy * .74, 2.0), (x + .2, sy * .74, 2.0), (x + .2, sy * .745, 1.93), (x + .1, sy * .745, 1.88), (x, sy * .745, 1.93)], 'f_b8262a' if k % 2 else 'f_d8a81c')
    b.hull([(-1.62, .25, 2.08, 2.2), (-1.55, .3, 2.06, 2.24), (-1.42, .3, 2.06, 2.24), (-1.38, .25, 2.08, 2.2)], 'warm')
    b.face([(-1.3, -.55, 1.2), (-1.3, .55, 1.2), (-1.15, .57, 1.9), (-1.15, -.57, 1.9)], 'glass')
    b.tube([(-1.3, -.56, 1.2), (-1.15, -.58, 1.92), (-1.15, .58, 1.92), (-1.3, .56, 1.2)], .02, 'stone', 6)
    b.box(-1.95, 0, .6, .02, .36, .12, 'line')
    b.tube([(-1.1, -.34, 1.06), (-1.2, 0, 1.0), (-1.1, .34, 1.06)], .02, 'darkmetal', 6)
    b.hull([(.75, .56, .5, .82), (.8, .6, .46, .86), (1.35, .6, .46, .86), (1.4, .56, .5, .82)], 'f_7a1420')
    b.hull([(1.38, .56, .8, 1.42), (1.44, .6, .76, 1.48), (1.56, .6, .76, 1.48), (1.6, .56, .8, 1.42)], 'f_7a1420')
    b.box(1.66, 0, .4, .06, 1.32, .5, blue)
    b.hull([(-.72, .22, .5, .76), (-.68, .25, .46, .8), (-.4, .25, .46, .8), (-.36, .22, .5, .76)], 'f_7a1420')
    return b.mesh('TukTuk')


def thai_text(word, mat, size=.62):
    """Raised sign lettering that faces +Y, centred on x."""
    c = bpy.data.curves.new(word, 'FONT')
    c.font = bpy.data.fonts.load('C:/Windows/Fonts/LeelaUIb.ttf', check_existing=True)
    c.body, c.size, c.extrude, c.resolution_u, c.align_x = word, size, .02, 3, 'CENTER'
    o = bpy.data.objects.new(word, c)
    S.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o); bpy.data.curves.remove(c)
    p = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
    me.vertices.foreach_set('co', np.c_[-p[:, 0], p[:, 2], p[:, 1]].ravel().astype(np.float32))
    me.materials.clear(); me.materials.append(material(mat)); me.name = 'Sign_' + word
    me.validate(); me.update()
    return me, float(np.ptp(p[:, 0]))


def letters(b, word, mat, size, x, y, z, rot):
    """Sign lettering as part of a model; rot 0 faces +y."""
    me, _ = thai_text(word, mat); me.calc_loop_triangles()
    b.push(x, y, z, rot, size / .62)
    b.add([v.co for v in me.vertices], [t.vertices for t in me.loop_triangles if t.normal.y > .9], mat)      # the front only
    b.pop(); bpy.data.meshes.remove(me)


def songthaew():
    """Red shared taxi of Chiang Mai: a pickup with a roofed bench box, open at the back."""
    b = B(); red, dark, white, chrome = 'p_b5161a', 'c_151517', 'c_f2efe6', 'p_b8bcc0'
    b.hull(smooth_secs([(-2.52, .66, .44, .80), (-2.46, .78, .38, .90), (-2.1, .83, .34, .96), (-1.3, .85, .32, 1.03), (-.4, .86, .32, 1.05), (.2, .86, .32, 1.05)]), red, 7, 28)
    b.box(-.5, 0, 1.055, 1.2, 1.44, .02, dark)
    b.hull(smooth_secs([(-.74, .60, 1.63, 1.67), (-.6, .68, 1.64, 1.72), (-.1, .70, 1.65, 1.74), (.2, .69, 1.65, 1.73)], 3), red, 6)
    b.face([(-1.22, .76, 1.05), (-1.22, -.76, 1.05), (-.68, -.63, 1.66), (-.68, .63, 1.66)], 'glass')
    b.box(.12, 0, 1.05, .05, 1.42, .28, red); b.box(-.02, 0, 1.05, .14, 1.3, .34, 'f_2c2a2c')
    b.tube([(-.72 + .14 * math.sin(a) * .5, .36 + .19 * math.cos(a), 1.2 + .17 * math.sin(a)) for a in np.linspace(0, 2 * pi, 17)], .014, dark, 5)
    # box: floor, walls, benches, roof
    b.box(1.4, 0, .46, 2.36, 1.66, .24, dark)
    b.box(.24, 0, .46, .05, 1.70, 1.26, red)
    b.hull(smooth_secs([(-.92, .50, 1.98, 2.03), (-.82, .70, 2.0, 2.13), (-.5, .82, 2.05, 2.22), (.3, .87, 2.07, 2.26), (2.4, .87, 2.07, 2.26), (2.66, .84, 2.06, 2.20), (2.72, .76, 2.06, 2.13)]), red, 5, 26)
    for x in (.24, 2.52):
        b.box(x, 0, 2.0, .05, 1.66, .09, red)
    for k in range(3):
        b.tube([(.3, -.45 + k * .45, 2.33), (2.3, -.45 + k * .45, 2.33)], .014, dark, 5)
    for x in (.3, 1.3, 2.3):
        b.tube([(x, -.6, 2.24), (x, -.6, 2.33), (x, .6, 2.33), (x, .6, 2.24)], .016, dark, 5)
    for sy in (-1, 1):
        b.box(1.4, sy * .85, .42, 2.36, .04, .86, red)
        b.box(1.4, sy * .875, .72, 2.36, .012, .035, white)
        b.box(1.4, sy * .60, .70, 2.2, .42, .38, 'f_5a1216'); b.box(1.4, sy * .79, 1.28, 2.2, .05, .04, white)
        for x in (.26, 1.02, 1.78, 2.52):
            b.box(x, sy * .845, 1.26, .07, .045, .84, red)
        for x in (.64, 1.40, 2.15):      # cream window frames, sliding panes half open
            for z in (1.29, 1.99):
                b.box(x, sy * .845, z, .70, .03, .03, white)
            for d in (-.34, .34):
                b.box(x + d, sy * .845, 1.29, .025, .03, .72, white)
            b.face([(x - .33, sy * .84, 1.32), (x, sy * .84, 1.32), (x, sy * .84, 1.99), (x - .33, sy * .84, 1.99)], 'glass')
        b.tube([(-1.22, sy * .78, 1.03), (-.70, sy * .65, 1.67)], .035, red, 6); b.tube([(.14, sy * .80, 1.03), (.12, sy * .67, 1.68)], .05, red, 6)
        b.face([(-1.12, sy * .77, 1.06), (.12, sy * .79, 1.06), (.1, sy * .67, 1.65), (-.66, sy * .65, 1.65)], 'glass')
        for x in (-1.12, .14):      # door gaps
            b.tube([(x, sy * .868, .42), (x, sy * .872, .7), (x, sy * .848, 1.02)], .007, 'c_0a0a0b', 4)
        b.box(-.02, sy * .868, .88, .16, .03, .03, chrome)
        b.tube([(-1.06, sy * .8, 1.06), (-1.08, sy * 1.0, 1.12)], .014, dark, 5); b.ball(-1.08, sy * 1.03, 1.17, .04, .08, .11, dark, 12, 8)
        for x in (-1.62, 1.55):
            b.tube([(x, sy * .862, .36), (x, sy * .882, .36)], .43, 'c_0a0a0b', 30, False)
            wheel(b, x, sy * .82, .35, .1, 7, chrome)
        b.box(-2.47, sy * .60, .70, .1, .28, .15, 'headlight'); b.ball(-2.42, sy * .77, .77, .07, .06, .07, 'c_ff8a1c', 10, 6)
        b.box(2.6, sy * .79, .80, .04, .1, .26, 'taillight')
        b.tube([(2.56, sy * .70, .74), (2.60, sy * .70, 1.3), (2.56, sy * .70, 2.06)], .016, chrome, 6)
        b.tube([(.3, sy * .30, 2.0), (2.5, sy * .30, 2.0)], .013, chrome, 5)
        side = 0 if sy > 0 else pi
        letters(b, 'รถสี่ล้อแดง  เชียงใหม่', white, .21, 1.4, sy * .872, .96, side)
        letters(b, 'รับ-ส่ง ทั่วเมือง', white, .115, -.5, sy * .868, .50, side)
        b.tube([(-.52, sy * .858, .82), (-.52, sy * .868, .82)], .13, white, 24); b.tube([(-.52, sy * .86, .82), (-.52, sy * .872, .82)], .108, red, 24)
        b.tube([(-.52, sy * .864, .82), (-.52, sy * .876, .82)], .06, white, 24)
    b.box(-2.50, 0, .71, .06, .86, .13, dark)
    for k in range(3):
        b.box(-2.535, 0, .73 + k * .04, .012, .82, .012, chrome)
    b.hull(smooth_secs([(-2.68, .70, .42, .54), (-2.62, .83, .38, .60), (-2.44, .87, .38, .60)], 3), dark, 5)
    b.box(-2.69, 0, .44, .02, .44, .16, 'c_e9b41e'); letters(b, 'เชียงใหม่', 'c_151517', .10, -2.70, 0, .49, pi / 2)
    b.box(2.74, 0, .40, .34, 1.1, .05, dark); b.box(2.6, .52, .56, .02, .36, .16, 'c_e9b41e')
    letters(b, 'เชียงใหม่', white, .13, -.93, 0, 2.04, pi / 2)
    return b.mesh('Songthaew')


def tram():
    """Green sightseeing tram on tyres with carved wood and open windows."""
    b = B(); green, wood, cream, dark, chrome = 'p_14614f', 'c_4a2a18', 'c_ead9b4', 'c_151517', 'p_b8bcc0'
    def ring(g=0, L=3.8, W=1.08, f=.60, k=.30):
        """Plan outline grown by g, counter-clockwise from above; the nose is rounder than the tail."""
        out = []
        for cx, cy, q, a0 in ((L - k, W - k, k, 0), (-L + f, W - f, f, 1), (-L + f, -W + f, f, 2), (L - k, -W + k, k, 3)):
            out += [(cx + (q + g) * math.cos(a), cy + (q + g) * math.sin(a)) for a in (a0 + np.linspace(0, 1, 7)) * pi / 2]
        return out
    def trim(z, g, rad, mat):
        o = ring(g); b.tube([(x, y, z) for x, y in o + o[:1]], rad, mat, 6)
    b.loft([ring(-.05), ring(0), ring(0), ring(-.02)], [.36, .46, 1.30, 1.40], green)
    b.face([(x, y, .62) for x, y in ring(-.06)], 'wood')
    b.loft([ring(.02), ring(.03), ring(.03), ring(.06)], [2.40, 2.44, 2.70, 2.76], wood)
    b.loft([ring(.10), ring(.12), ring(.06), ring(-.10)], [2.75, 2.80, 2.90, 2.97], wood, wood, True, True)
    b.loft([ring(-.34), ring(-.34)], [2.95, 3.10], cream); b.loft([ring(-.22), ring(-.20), ring(-.34)], [3.09, 3.13, 3.20], wood, wood, False, True)
    trim(1.40, .005, .028, cream); trim(2.42, .035, .022, 'gold'); trim(2.72, .04, .022, 'gold'); trim(.40, -.01, .05, dark); trim(.52, .005, .012, cream)
    o = np.array(ring(-.02)); nose = o[(o[:, 0] < -2.95)]      # curved windscreen
    b.grid([[(x, y, z) for x, y in nose] for z in (1.41, 2.42)], 'glass')
    for y in (-.36, .36):
        b.tube([(-3.80, y - .3, 1.45), (-3.82, y + .12, 1.80)], .012, dark, 4)
    for sy in (-1, 1):
        for x in (-3.02, -1.95, -.88, .19, 1.26, 2.33, 3.40):
            b.box(x, sy * 1.045, 1.38, .10, .06, 1.05, wood)
            for d in (-1, 1):      # carved brackets under the beam
                b.face([(x + d * .05, sy * 1.045, 2.42), (x + d * .26, sy * 1.045, 2.42), (x + d * .14, sy * 1.045, 2.36), (x + d * .05, sy * 1.045, 2.20)][::d], 'gold')
        for x in (-2.48, -1.41, -.34, .73, 1.80, 2.87):
            b.tube([(x, sy * 1.10, 2.44), (x, sy * 1.10, 2.36)], .006, dark, 4)
            b.push(0, 0, 2.02); b.lathe([(.04, .34), (.09, .27), (.09, .09), (.045, 0)][::-1], 'warm', x, sy * 1.10, 8, False); b.pop()
            b.face([(x - .035, sy * 1.10, 2.03), (x + .035, sy * 1.10, 2.03), (x + .035, sy * 1.10, 1.86), (x, sy * 1.10, 1.80), (x - .035, sy * 1.10, 1.86)], 'f_c8901e')
            b.box(x + .53, sy * 1.082, .56, .012, .01, .80, dark)
        for k in range(24):      # lattice band
            x = -3.05 + k * .275
            for q, d, m in ((.11, 1.112, cream), (.06, 1.115, wood), (.028, 1.118, 'gold')):
                b.face([(x + q, sy * d, 2.57), (x, sy * d, 2.57 + q), (x - q, sy * d, 2.57), (x, sy * d, 2.57 - q)][::sy], m)
        for x in (-1.75, -.68, .39, 1.46, 2.53):      # seats
            b.box(x, sy * .62, .62, .42, .80, .40, wood); b.box(x + .24, sy * .62, 1.0, .06, .80, .52, 'f_2f6a58')
            b.box(x, sy * .62, 1.0, .44, .80, .05, 'f_2f6a58')
        for x in (-2.38, 2.34):
            b.tube([(x, sy * 1.072, .42), (x, sy * 1.09, .42)], .50, 'c_0a0a0b', 30, False)
            wheel(b, x, sy * 1.02, .42, .11, 8, chrome)
        b.tube([(-3.70, sy * .74, .98), (-3.85, sy * .74, .98)], .20, dark, 24); b.tube([(-3.80, sy * .74, .98), (-3.87, sy * .74, .98)], .165, chrome, 24)
        b.ball(-3.86, sy * .74, .98, .05, .125, .125, 'headlight', 16, 8)
        b.tube([(-3.70, sy * .74, .66), (-3.84, sy * .74, .66)], .085, dark, 16); b.ball(-3.84, sy * .74, .66, .03, .062, .062, 'c_ffb43a', 12, 7)
        b.tube([(-3.35, sy * 1.05, 2.0), (-3.55, sy * 1.27, 1.98), (-3.55, sy * 1.27, 1.86)], .014, dark, 5); b.box(-3.55, sy * 1.27, 1.52, .07, .20, .36, dark)
        b.box(3.80, sy * .82, .80, .05, .14, .30, 'taillight')
        b.tube([(-2.9, sy * .5, 2.38), (3.4, sy * .5, 2.38)], .013, 'warm', 6)
        letters(b, 'รถรางชมเมืองเชียงใหม่', cream, .24, .19, sy * 1.085, .92, 0 if sy > 0 else pi)
    b.box(-3.50, 0, .62, .36, 1.5, .76, dark); b.box(-2.62, .48, .62, .06, .62, 1.0, dark); b.box(-2.86, .48, .62, .42, .5, .42, dark)
    b.tube([(-3.24 + .06 * math.sin(a), .48 + .21 * math.cos(a), 1.40 + .19 * math.sin(a)) for a in np.linspace(0, 2 * pi, 19)], .016, dark, 5)
    b.box(-3.86, 0, 2.46, .05, 1.16, .24, 'c_0a0a0b'); letters(b, '5 เวียงแก้ว', 'signtext', .19, -3.89, 0, 2.52, pi / 2)
    b.box(-3.81, 0, .86, .05, .86, .32, cream); letters(b, 'CHIANG MAI', dark, .125, -3.84, 0, 1.04, pi / 2); letters(b, 'TRAM', dark, .125, -3.84, 0, .91, pi / 2)
    b.face([(-3.83, .16, 1.29), (-3.83, 0, 1.37), (-3.83, -.16, 1.29), (-3.83, 0, 1.21)], 'gold')
    b.hull(smooth_secs([(-3.99, .80, .40, .48), (-3.94, .98, .36, .52), (-3.72, 1.06, .36, .52)], 3), green, 5)
    b.box(-3.99, 0, .37, .02, .46, .17, 'c_e9b41e'); letters(b, 'เชียงใหม่', dark, .10, -4.0, 0, .42, pi / 2)
    b.box(3.82, 0, .44, .04, .46, .17, 'c_e9b41e'); b.box(3.76, 0, 1.45, .03, 1.5, .92, 'glass')
    return b.mesh('Tram')


HELMET = (-.02, 0, 1.495)      # middle of the rider's head


def helmet(b, x, y, z):
    """Open face, towards -x."""
    a = np.linspace(-pi, pi, 33); low = 1.15 + .85 * smooth(.9, 1.5, abs(a))      # how far down each side goes: short over the face, long at the back
    rows = [[(x - .148 * math.sin(t * l) * math.cos(q), y + .125 * math.sin(t * l) * math.sin(q), z + .015 + .14 * math.cos(t * l)) for q, l in zip(a, low)] for t in np.linspace(.03, 1, 12)]
    b.grid(rows, 'p_202428')


def scooter(col='p_d8d8d6', rider=True):
    """Step-through scooter, front towards -x."""
    b = B()
    wheel(b, -.62, 0, .24, .05, 5); wheel(b, .6, 0, .24, .055, 5)
    q = np.linspace(-1, 1, 7)
    b.grid([[(-.62 + (.275 - .035 * k * k) * math.cos(t), .085 * k, .24 + (.275 - .035 * k * k) * math.sin(t)) for k in q] for t in np.linspace(.35, 2.9, 11)], col)      # front mudguard
    for sy in (-1, 1):
        b.tube([(-.62, sy * .075, .24), (-.5, sy * .06, .62)], .02, 'darkmetal', 6)
        b.tube([(-.44, sy * .2, 1.06), (-.42, sy * .27, 1.28)], .008, 'darkmetal', 5); b.ball(-.415, sy * .3, 1.31, .015, .065, .045, 'c_101010', 10, 7)
        b.tube([(-.41, sy * .2, 1.035), (-.39, sy * .33, 1.02)], .023, 'c_101010', 8)
        b.ball(-.5, sy * .15, .84, .03, .045, .03, 'c_d8761c', 10, 6)
    prof = ((-.31, .29, .13), (-.40, .40, .17), (-.45, .56, .205), (-.47, .74, .20), (-.455, .9, .13), (-.44, 1.0, .07))      # leg shield: painted in front, dark behind
    b.grid([[(x + .11 * k * k, w * k, z) for k in q] for x, z, w in prof], col)
    b.grid([[(x + .025 + .1 * k * k, w * k * .97, z) for k in q] for x, z, w in prof], 'c_1c1c1e')
    b.hull(smooth_secs([(-.58, .06, .99, 1.09), (-.53, .11, .95, 1.13), (-.42, .11, .96, 1.12), (-.35, .06, 1.0, 1.08)], 2), col, 2.6)
    b.tube([(-.41, -.24, 1.035), (-.44, 0, 1.05), (-.41, .24, 1.035)], .014, 'darkmetal', 6)
    b.ball(-.565, 0, 1.04, .035, .075, .055, 'headlight', 12, 8)
    b.hull([(-.38, .13, .25, .30), (-.3, .15, .24, .32), (.05, .15, .24, .32), (.14, .12, .27, .36)], col, 3)
    b.box(-.14, 0, .318, .34, .24, .012, 'c_151515')
    b.hull(smooth_secs([(.0, .09, .30, .58), (.07, .145, .28, .69), (.28, .165, .33, .72), (.52, .15, .44, .74), (.72, .10, .56, .76), (.84, .04, .66, .75)]), col, 2.4, 22)      # tail bodywork
    b.hull(smooth_secs([(.0, .08, .68, .73), (.06, .13, .68, .77), (.28, .15, .69, .775), (.5, .135, .71, .82), (.68, .08, .74, .81)], 2), 'c_141416', 3)
    b.box(.45, 0, .2, .5, .13, .17, 'darkmetal')
    b.tube([(.28, -.13, .2), (.45, -.15, .2), (.5, -.155, .21), (.88, -.16, .3), (.93, -.16, .31)], [.018, .02, .05, .055, .03], 'p_b8bcc0', 14)
    b.tube([(.62, .11, .28), (.7, .12, .62)], .025, 'p_9a2420', 8)
    b.tube([(.5, -.13, .77), (.76, -.12, .82), (.84, 0, .83), (.76, .12, .82), (.5, .13, .77)], .012, 'p_b8bcc0', 6)
    b.ball(.835, 0, .69, .03, .07, .035, 'taillight', 12, 7)
    b.tube([(.72, 0, .56), (.92, 0, .42)], .03, 'c_151515', 4, False, .3); b.box(.88, 0, .44, .015, .2, .13, 'line')
    if rider:
        helmet(b, *HELMET)
    else:
        b.tube([(.0, .1, .27), (-.02, .2, .0)], .012, 'darkmetal', 5)
    return b.mesh('Scooter')


def parked():
    out = []
    for i, c in enumerate(('p_2a3a6a', 'p_9a1c1c', 'p_202226')):
        out.append(scooter(c, False)); out[-1].name = f'ParkedScooter{i}'
    return out


CREAM = 'f_e8e2d4'


def awning(b, w, d, z, rise, a, c, stripes=10):
    """Gabled cloth roof along x: sagging stripes with a scalloped hem."""
    s = w / stripes
    for k in range(stripes):
        m, x = (a, c)[k % 2], -w / 2 + k * s
        for sy in (-1, 1):
            b.grid([[(x + u * s, sy * d * v, z + rise * (1 - v) - .09 * math.sin(pi * v)) for u in (0, 1)] for v in np.linspace(0, 1, 5)], m)
            b.grid([[(x + u * s, sy * (d + .01), z - h * (.12 + .06 * math.sin(pi * u))) for u in np.linspace(0, 1, 5)] for h in (0, 1)], m)


def shade(mat, f):
    """The same colour, lighter or darker."""
    return mat[:2] + ''.join('%02x' % min(255, int(int(mat[i:i + 2], 16) * f)) for i in (2, 4, 6))


def lump(b, x, y, z, r, mat, n=14, m=8, tall=.94, dimple=.25):
    """A fruit: round, with a hollow where the stalk was."""
    t = np.linspace(-pi / 2, pi / 2, m + 1); a = np.arange(n) * 2 * pi / n
    b.grid([[(x + r * math.cos(q) * math.cos(c), y + r * math.cos(q) * math.sin(c), z + r * tall * math.sin(q) - r * dimple * math.exp(-((pi / 2 - q) / .4) ** 2)) for c in a] for q in t], mat, True)


def basket(b, x, y, z, col, kind, far=False):
    """A tray of goods: fruit, folded cloth or a heaped bowl."""
    if far:
        if kind == 1: b.box(x, y, z, .34, .25, .165, col)
        else:
            b.lathe([(.13, z), (.19, z + .08)], 'c_8a6238' if kind == 0 else 'p_dcdcda', x, y, 8, cap=False)
            for k in range(4 if kind == 0 else 1): lump(b, x + .07 * math.cos(k * 1.57) * (kind == 0), y + .07 * math.sin(k * 1.57) * (kind == 0), z + .09, .08 if kind == 0 else .15, col, 6, 4, .94 if kind == 0 else .4, 0)
        return
    g = np.random.default_rng(int(abs(x * 97 + y * 31) * 10) + kind)
    if kind == 0:
        b.lathe([(.13, z), (.19, z + .07), (.175, z + .07), (.12, z + .03)], 'c_8a6238', x, y, 15, cap=False)
        for k in range(9):
            t = k * 2 * pi / 5 + x + (k > 5) * .6
            r, h = (.098, .085) if k < 5 else (0, .08) if k == 5 else (.052, .155)
            m = shade(col, (.84, .94, 1.06)[g.integers(3)]); px, py = x + r * math.cos(t), y + r * math.sin(t)
            lump(b, px, py, z + h, .056 * g.uniform(.92, 1.06), m)
            b.tube([(px, py, z + h + .036), (px + .006, py, z + h + .056)], .0035, 'c_4a3a1c', 4)
    elif kind == 1:
        for k in range(5):      # each piece folded over, not quite square on the last
            w, d, h = .17 + g.uniform(-.008, .008), .125 + g.uniform(-.006, .006), z + k * .033
            b.push(x, y, 0, g.uniform(-.07, .07))
            b.hull([(-w, d * .86, h + .009, h + .025), (-w + .014, d, h, h + .034), (0, d * 1.01, h, h + .037), (w - .014, d, h, h + .034), (w, d * .9, h + .006, h + .028)], shade((col, CREAM, col, 'f_8a2438', col)[k], g.uniform(.86, 1.06)), 3, 16)
            b.tube([(-w * .9, -d * 1.0, h + .017), (w * .9, -d * 1.0, h + .017)], .004, shade(CREAM, .8), 4)
            b.pop()
    else:
        b.lathe([(.07, z), (.15, z + .05), (.18, z + .11), (.172, z + .113), (.165, z + .11)], 'p_dcdcda', x, y, 24, cap=False)
        b.ball(x, y, z + .085, .155, .155, .06, shade(col, .8), 14, 7)
        for k in range(26):
            r, t = .142 * math.sqrt((k + .5) / 26), k * 2.4
            lump(b, x + r * math.cos(t), y + r * math.sin(t), z + .088 + .058 * math.sqrt(1 - (r / .158) ** 2), .026 * g.uniform(.8, 1.2), shade(col, g.uniform(.78, 1.08)), 7, 4, .7, 0)


def display(kind, far=False):
    """What lies on the table of a stall. Kept apart from it, so that the browser draws the fine one only close by."""
    b = B(); goods = ('c_d89a30', 'c_c04828', 'c_e8dcc0', 'c_5a8a3a', 'c_a86ab0', 'c_d8c060')
    for i in range(18):
        basket(b, -1.13 + (i % 6) * .45, -.4 + (i // 6) * .38, .86 + .05 * (i // 6), goods[(i * 5 + kind) % 6], (i // 2 + kind) % 3, far)
    return b.mesh(f'Goods{"Far" if far else ""}{kind}')


def stall(name, col, kind=0):
    """Market stall: umbrella or awning, draped table, goods, bulbs. Front faces -Y."""
    b = B()
    cloth = ('f_7a1c22', 'f_2a4a5a', 'f_6a4a2a')[kind % 3]
    per = np.concatenate([[(x, -.6) for x in np.linspace(-1.35, 1.35, 28, False)], [(1.35, y) for y in np.linspace(-.6, .6, 12, False)], [(x, .6) for x in np.linspace(1.35, -1.35, 28, False)], [(-1.35, y) for y in np.linspace(.6, -.6, 12, False)]])
    fold = 1 + .022 * np.where(np.arange(80) % 2, 1, -1)[:, None]
    b.grid([[(x, y, .84) for x, y in per], [(x, y, .72) for x, y in per * (1 + .3 * (fold - 1))], [(x, y, .04) for x, y in per * fold * (1.02, 1.03)]], cloth, True)
    b.box(0, 0, .83, 2.74, 1.24, .03, 'wood')
    if kind % 2 == 0:
        b.tube([(0, .3, 0), (0, .3, 2.75)], .03, 'wood', 10)
        n = 32
        rib = lambda j: abs(math.sin(pi * j * 8 / n))       # cloth pulls in and sags between the eight ribs
        ring = lambda r, z, sag: [(r * (1 - .05 * rib(j)) * math.cos(2 * pi * j / n), .3 + r * (1 - .05 * rib(j)) * math.sin(2 * pi * j / n), z - sag * rib(j)) for j in range(n)]
        for q in range(8):
            j = np.arange(q * 4, q * 4 + 5) % n
            rows = [np.array(ring(r, z, sg))[j] for r, z, sg in ((1.76, 1.93, .05), (1.75, 2.08, .04), (1.3, 2.32, .05), (.8, 2.52, .03), (.05, 2.76, 0))]
            b.grid(rows, CREAM if q % 2 and kind % 4 == 0 else col)
            t = 2 * pi * q / 8
            b.tube([(.05 * math.cos(t), .3 + .05 * math.sin(t), 2.72), (1.74 * math.cos(t), .3 + 1.74 * math.sin(t), 2.06)], .009, 'darkmetal', 4)
        b.ball(0, .3, 2.8, .035, .035, .06, 'wood', 8, 5)
    else:
        for x in (-1.36, 1.36):
            for y in (-.68, .68):
                b.tube([(x, y, 0), (x, y, 2.3)], .022, 'p_b8bcc0', 9)
            b.tube([(x, -.68, 2.22), (x, .68, 2.22)], .016, 'p_b8bcc0', 6)
        awning(b, 3, .88, 2.22, .5, col, CREAM)
        b.tube([(-1.36, .66, 2.08), (1.36, .66, 2.08)], .014, 'darkmetal', 6)
        for k, c in enumerate(('f_2a5a90', 'f_c86a28', 'f_e8e2d4', 'f_8a2438', 'f_3a8a4a', 'f_e0b070', 'f_7a5aa0')):       # textiles on a rail
            x, l = -1.17 + k * .39, .75 + .16 * ((k * 3 + kind) % 4)
            b.grid([[(x + u * .17, .66 + .025 * math.sin(u * 7 + k) * (.3 + v), 2.08 - v * l) for u in np.linspace(-1, 1, 7)] for v in (0, .5, 1)], c)
    for x in (-.7, .7):
        b.tube([(x, -.1, 2.02), (x, -.1, 2.2)], .006, 'c_101010', 4); b.lathe([(.03, 2.06), (.13, 1.99), (.12, 1.985)], 'darkmetal', x, -.1, 14, cap=False); b.ball(x, -.1, 1.95, .05, .05, .065, 'bulb', 13, 7)
    return b.mesh(name)


def foodcart():
    b = B()
    steel = 'p_b8bcc0'
    b.box(0, 0, .42, 1.9, .92, .53, steel)
    b.box(0, -.47, .5, 1.8, .03, .36, 'p_9a2420'); b.box(0, -.482, .54, 1.7, .02, .02, 'p_d8a81c'); b.box(0, -.482, .8, 1.7, .02, .02, 'p_d8a81c')
    for x in (-.94, .94):
        for y in (-.45, .45):
            b.tube([(x, y, .2), (x, y, 2.16)], .018, steel, 9)
    b.hull([(-1.06, .55, .95, .985), (-1.04, .57, .945, .995), (1.04, .57, .945, .995), (1.06, .55, .95, .985)], steel, 9)
    for y in (-.56, .56):
        wheel(b, .5, y, .36, .03, 12)
    b.tube([(-.6, 0, .42), (-.6, 0, .2)], .03, 'darkmetal', 8); wheel(b, -.6, 0, .11, .03, 4)
    b.tube([(.95, -.35, .8), (1.3, -.35, .92), (1.3, .35, .92), (.95, .35, .8)], .018, steel, 8)
    b.box(-.48, -.1, 1.3, .98, .66, .02, steel)       # glass display case with trays
    for x in (-.96, 0):
        for y in (-.42, .22):
            b.tube([(x, y, .99), (x, y, 1.31)], .01, steel, 5)
    b.face([(-.96, -.42, .99), (0, -.42, .99), (0, -.42, 1.3), (-.96, -.42, 1.3)], 'glass')
    for i in range(6):
        x, y = -.8 + .32 * (i % 3), -.26 + .3 * (i // 3)
        b.box(x, y, .995, .29, .26, .025, steel)
        for k in range(5):      # skewers
            b.tube([(x - .11 + k * .055, y - .1, 1.035), (x - .11 + k * .055, y + .1, 1.035)], .021, ('c_a85a20', 'c_8a3a18', 'c_c89a40')[i % 3], 9)
    b.lathe([(.1, .99), (.24, 1.06), (.29, 1.16), (.275, 1.16), (.2, 1.08), (.02, 1.05)], 'c_1a1a1c', .42, 0, 20, cap=False)      # wok
    b.ball(.42, 0, 1.08, .2, .2, .05, 'c_c08a38', 14, 7)
    b.lathe([(.13, .99), (.14, 1.25), (.12, 1.27)], steel, .83, .2, 18); b.ball(.83, .2, 1.3, .025, .025, .025, 'c_101010', 8, 5)
    b.lathe([(.1, .05), (.14, .1), (.14, .4), (.08, .47), (.05, .5)], 'p_16357e', 0, .2, 18)      # gas bottle
    awning(b, 2.4, .8, 2.14, .32, 'f_a83a2a', CREAM)
    for x in (-.5, .5):
        b.tube([(x, 0, 2.0), (x, 0, 2.4)], .006, 'c_101010', 4); b.ball(x, 0, 1.95, .05, .05, .065, 'bulb', 13, 7)
    return b.mesh('FoodCart')


def lamp():
    b = B()
    b.lathe([(.2, 0), (.2, .12), (.13, .2), (.12, .75), (.15, .8), (.09, .9)], 'darkmetal', 0, 0, 16)
    b.tube([(0, 0, .8), (0, 0, 6.2), (0, -.15, 6.6), (0, -.6, 6.92), (0, -1.6, 7)], [.075, .06, .055, .05, .045], 'darkmetal', 12)
    b.box(0, -1.7, 6.93, .36, .8, .06, 'darkmetal')
    b.box(0, -1.7, 6.85, .3, .7, .1, 'warm')
    return b.mesh('StreetLamp')


def shophouse(name, w, floors, col, wood=False):
    """Front faces +Y (towards the south street)."""
    b = B()
    d, fh = 12, 3.4
    H = floors * fh
    b.box(0, 0, 0, w, d, H, col)
    b.box(0, d / 2, .1, w - .6, .15, 2.7, 'win_shop')
    b.box(0, d / 2 + .05, .3, w - 1.4, .12, 2.2, 'shopfront')
    for sx in (-1, 1):      # pilasters, downpipe, cornice
        b.box(sx * (w / 2 - .2), d / 2 + .06, 0, .4, .16, H, col)
        b.box(sx * (w / 2 - .2), d / 2 + .1, 0, .5, .26, .45, 'stone')
    b.tube([(w / 2 - .5, d / 2 + .12, .1), (w / 2 - .5, d / 2 + .12, H)], .05, 'c_8a8880', 8)
    b.box(0, d / 2 + .1, H - .3, w, .34, .14, 'concrete'); b.box(0, d / 2 + .16, H - .16, w, .5, .12, 'concrete')
    for k in range(int(w / .5)): b.box(-w / 2 + .3 + k * .5, d / 2 + .2, H - .46, .16, .24, .16, 'concrete')      # dentils
    for f in range(1, floors):
        z = f * fh
        b.box(0, d / 2 + .7, z - .1, w - .2, 1.5, .2, 'concrete'); b.box(0, d / 2 + 1.36, z - .16, w - .1, .2, .1, 'concrete')
        for x in np.linspace(-w / 2 + .5, w / 2 - .5, 4): b.grid([[(x + o, d / 2 + .05, z - .1 - .7 * (1 - u) ** 2 - .02), (x + o, d / 2 + .05 + 1.1 * u, z - .1 - .7 * (1 - u) ** 2)] for o in (-.07, .07) for u in (0, .5, 1)][:3], 'concrete'); b.box(x, d / 2 + .45, z - .3, .14, .8, .2, 'concrete')
        for x in np.arange(-w / 2 + .7, w / 2 - .6, .42): b.box(x, d / 2 + .02, z + 2.78, .3, .1, .26, 'c_2a221c')      # air bricks over the windows
        for k in range(int(w / .35)):
            b.box(-w / 2 + .25 + k * .35, d / 2 + 1.4, z + .1, .05, .05, .9, 'wood' if wood else 'white')
        b.box(0, d / 2 + 1.4, z + 1, w - .2, .1, .08, 'wood' if wood else 'white')
        n = max(2, int(w / 2.4))
        for sy in (-1, 1):
            for k in range(n):
                x = -w / 2 + (k + .5) * w / n
                b.box(x, sy * d / 2, z + .3, 1.3, .14, 2.2, 'c_3a2a20')
                b.box(x, sy * (d / 2 + .1), z + .2, 1.5, .24, .1, 'concrete')
                b.box(x, sy * (d / 2 + .06), z + 2.5, 1.5, .16, .14, 'concrete')
                b.box(x, sy * (d / 2 + .1), z + .5, .05, .04, 1.8, 'c_3a2a20'); b.box(x, sy * (d / 2 + .1), z + 1.7, 1., .04, .05, 'c_3a2a20')
                if (f + k) % 2 and sy > 0:      # louvred shutters, folded back
                    for sx in (-1, 1):
                        b.box(x + sx * .9, sy * (d / 2 + .04), z + .45, .46, .06, 1.95, 'wood')
                        for q in range(6):
                            u, y, v = x + sx * .9, d / 2 + .072, z + .55 + q * .3
                            b.face([(u + .19, y + .045, v), (u - .19, y + .045, v), (u - .19, y, v + .24), (u + .19, y, v + .24)], 'c_4a3020')
                b.box(x, sy * d / 2, z + .5, 1., .2, 1.8, 'interior' if R.random() < .5 else 'canopy')
        if R.random() < .7:
            x = R.uniform(-w / 3, w / 3)      # air conditioner with its fan
            b.box(x, d / 2 + .5, z + 2.4, .9, .4, .6, 'white')
            b.tube([(x - .14, d / 2 + .695, z + 2.7), (x - .14, d / 2 + .71, z + 2.7)], .23, 'c_202224', 28, False)
            for q in range(4):
                b.tube([(x - .14 + .22 * math.cos(q * pi / 4), d / 2 + .72, z + 2.7 + .22 * math.sin(q * pi / 4)), (x - .14 - .22 * math.cos(q * pi / 4), d / 2 + .72, z + 2.7 - .22 * math.sin(q * pi / 4))], .008, 'white', 4)
            b.tube([(x + .4, d / 2 + .4, z + 2.4), (x + .42, d / 2 + .1, z + .1)], .025, 'c_c8c4b8', 5)
        planter(b, [(x, d / 2 + 1.4) for x in np.linspace(-w / 2 + .5, w / 2 - .5, 5)], z + .5, .35, .5, .3, .13)
    b.face([(-w / 2, d / 2, 3.2), (-w / 2, d / 2 + 2.6, 2.6), (w / 2, d / 2 + 2.6, 2.6), (w / 2, d / 2, 3.2)], R.choice(['c_7a2430', 'c_2a5a4a', 'c_8a6a3a', 'roof_grey']))
    b.box(w * .1, d / 2 + 1.2, 3.35 if floors > 1 else 2.9, w * .5, .15, .7, 'signboard')
    if wood or floors < 3:
        b.push(0, 0, 0, pi / 2); roof(b, d / 2 + 1, w / 2 + .3, H, H + 3.6, R.choice(['roof_brown', 'roof_grey', 'roof_red']), False); b.pop()
    else:
        for sx in (-1, 1):
            b.box(sx * w / 2, 0, H, .25, d, .9, col)
            b.box(0, sx * d / 2, H, w, .25, .9, col)
        b.lathe([(.8, H), (.8, H + 1.8), (.1, H + 2.1)], 'stone', w * .2, -2, 12)
        b.box(-w * .2, -3, H, 3, 3, 2.4, col)
        b.box(-w * .2, 1, H + .8, 3, 2, .08, 'solar')
    return b.mesh(name)


# ================= terrain, water, roads =================
HILLS = [(125, 440, 125, 80, 58), (1130, -12, 110, 110, 62)]      # temple hills: middle, spread, height


def plan(x, y):
    """Where hills and mountains stand and how high, before water has shaped them. Above 0 there is no city."""
    n = 0
    for f, a, p in ((.0035, 30, 0), (.008, 14, 2), (.019, 6, 4), (.041, 3, 1)):
        n = n + a * np.sin(x * f + p + 1.7 * np.sin(y * f * .8)) * np.cos(y * f * 1.1 + p)
    g = lambda cx, cy, sx, sy, h: h * np.exp(-((x - cx) / sx) ** 2 - ((y - cy) / sy) ** 2)
    m = g(60, 1330, 340, 330, 290) + g(-560, 1250, 420, 330, 190) + g(700, 1450, 420, 300, 190) + g(1250, 1000, 330, 420, 130) + g(1500, 180, 330, 420, 190) + g(-1300, 900, 400, 600, 170)
    m = np.maximum(m + n * np.clip(m / 90, 0, 1.6) - 9, 0)
    return m, m + sum(g(*h) for h in HILLS) - 1.2


def erode(cell=16, rounds=60):
    """Mountains as rain leaves them: land rises, every slope drains to its lowest neighbour, and the more water a stream carries the deeper it cuts."""
    xs, ys = np.arange(-1760., 2161, cell), np.arange(-760., 2061, cell)
    X, Y = np.meshgrid(xs, ys)
    m = plan(X, Y)[0]
    rng = np.random.default_rng(4)
    z, w = m * .3 + rng.uniform(0, 4, m.shape) * (m > 0), m.shape[1]
    cells = np.flatnonzero(np.pad(m[1:-1, 1:-1] > 0, 1))
    near = [(dy * w + dx, cell * math.hypot(dx, dy)) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
    hard = 1 + .45 * np.sin(X * .0062 + 2.3 * np.sin(Y * .0041 + 1)) * np.cos(Y * .0071 + 1.9 * np.sin(X * .0053)) + .2 * np.sin(X * .019 + 2 * np.sin(Y * .013)) * np.sin(Y * .017 + 2)
    lift, z = (m * hard).ravel() / m.max(), z.ravel()
    for _ in range(rounds):
        fall = np.stack([(z[cells] - z[cells + o]) / d for o, d in near])
        k = (fall * rng.uniform(.6, 1.4, fall.shape)).argmax(0)      # no stream runs straight along the grid
        to = np.where(fall[k, np.arange(len(k))] > 0, cells + np.array([o for o, _ in near])[k], cells)
        run = np.array([d for _, d in near])[k]
        order = np.argsort(-z[cells])
        water, frm, into = np.ones(z.size).tolist(), cells[order].tolist(), to[order].tolist()
        for a, b in zip(frm, into):
            if a != b:
                water[b] += water[a]
        cut = (1.5 * np.array(water)[cells] ** .5 / run)[order].tolist()
        h = (z + 7 * lift).tolist()
        for a, b, c in zip(reversed(frm), reversed(into), reversed(cut)):
            if a != b:
                h[a] = (h[a] + c * h[b]) / (1 + c)
        z = np.array(h)
        z[cells] += .09 * sum(z[cells + o] - z[cells] for o in (-1, 1, -w, w))
    z = z.reshape(m.shape)
    return xs, ys, .3 * m + .7 * z * m.max() / np.percentile(z, 99.9)


EX, EY, EZ = erode()
STAIR = (4.2, 57, 150)      # stair up the first hill: half width, where it leaves the terrace and where it meets the city, from the middle


def height(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    old = plan(x, y)[1]
    u, v = np.clip((x - EX[0]) / (EX[1] - EX[0]), 0, len(EX) - 1.001), np.clip((y - EY[0]) / (EY[1] - EY[0]), 0, len(EY) - 1.001)
    i, j = u.astype(int), v.astype(int)
    u, v = u - i, v - j
    h = (EZ[j, i] * (1 - u) + EZ[j, i + 1] * u) * (1 - v) + (EZ[j + 1, i] * (1 - u) + EZ[j + 1, i + 1] * u) * v - 1.2
    for n, (cx, cy, sx, sy, top) in enumerate(HILLS):      # a flat top for the temple, then wooded slopes with spurs and hollows
        q = np.hypot((x - cx) / sx, (y - cy) / sy) / 1.97
        flat = 64 / (1.97 * min(sx, sy))
        s = np.clip((q - flat) / (1 - flat), 0, 1)
        side = top * (1 - .6 * s - .4 * (.5 - .5 * np.cos(pi * s))) + 4 * s * (1 - s) * (5 * np.sin(x * .043 + 2 * np.sin(y * .031)) * np.cos(y * .037 + 1.5 * np.sin(x * .027 + 1)) + 2 * np.sin(x * .11 + y * .07))
        if not n:
            d = cy - y
            way = np.clip(1 - (np.abs(x - cx) - STAIR[0] - 1.5) / 6, 0, 1) * (d > STAIR[1] - 8) * (d < STAIR[2] + 6)
            side = side * (1 - way) + way * (np.clip(top * (STAIR[2] - d) / (STAIR[2] - STAIR[1]), 0, top) - .5)
        h = np.maximum(h, side - 1.2)
    return np.where(old > 0, np.maximum(h, .05), old)      # the outline stays, so the city around keeps its place


def terrain():
    b = B()
    k = 1 if WEB else 2
    xs, ys = np.linspace(EX[0], EX[-1], (len(EX) - 1) * k + 1), np.linspace(EY[0], EY[-1], (len(EY) - 1) * k + 1)
    X, Y = np.meshgrid(xs, ys)
    Z = height(X, Y)
    far = np.min([np.hypot(X - h[0], Y - h[1]) for h in HILLS], 0) > 260
    Z = Z + np.where((Z > 3) & far, NR.uniform(-1.5, 2.5, Z.shape), 0)
    n, m = len(xs), len(ys)
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n - 1), indexing='ij')
    f = np.stack([i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j], -1).reshape(-1, 4)
    f = f[(Z.ravel()[f].max(1) > -1.05) & ~((abs(X.ravel()[f].mean(1) - 125) < 250) & (abs(Y.ravel()[f].mean(1) - 440) < 164))]
    used, inv = np.unique(f, return_inverse=True)
    b.add(np.c_[X.ravel(), Y.ravel(), Z.ravel()][used], inv.reshape(f.shape), 'forest', True)
    X, Y = np.meshgrid(np.linspace(-131, 381, 129), np.linspace(272, 608, 85))      # finer ground on the temple hill, where people walk
    Z = height(X, Y); n, m = X.shape[1], X.shape[0]
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n - 1), indexing='ij')
    f = np.stack([i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j], -1).reshape(-1, 4)
    b.add(np.c_[X.ravel(), Y.ravel(), Z.ravel()], f[Z.ravel()[f].max(1) > -1.05], 'forest' if WEB else 'grass', True)      # the browser paints near forest floor itself
    return b.mesh('Mountains')


def ground():
    b = B()
    o = 21     # outer moat bank
    b.box((X0 + X1) / 2, Y1 / 2, -3, X1 - X0 + 14, Y1 + 14, 3, 'grass')
    L = 3000
    ax0, ax1, ay0, ay1 = X0 - o, X1 + o, -o, Y1 + o
    b.box(0, ay0 - L / 2, -3, 2 * L, L, 3, 'soil')
    b.box(0, ay1 + L / 2, -3, 2 * L, L, 3, 'soil')
    b.box(ax0 - L / 2, (ay0 + ay1) / 2, -3, L, ay1 - ay0, 3, 'soil')
    b.box(ax1 + L / 2, (ay0 + ay1) / 2, -3, L, ay1 - ay0, 3, 'soil')
    b.box((X0 + X1) / 2, Y1 / 2, -2.2, X1 - X0 + 42, Y1 + 42, .9, 'water')
    # plaza and gate bridge, streets, pavements
    b.box(92, -14, -2.9, 68, 16, 2.95, 'paving')
    b.box(GATES[0], -14, -2.9, 12, 16, 2.95, 'paving')
    b.box(92, -4, 0, 68, 6, .06, 'paving')
    for g in GATES:
        b.box(g, 14, 0, 7, 30, .05, 'paving')
    b.box(200, -29, 0, 1500, 11, .04, 'road')
    b.box(200, -22.4, 0, 1500, 2.4, .16, 'paving')
    b.box(200, -38, 0, 1500, 7, .16, 'paving')
    b.box(X0 - 28, 100, 0, 11, 700, .045, 'road')
    b.box(GATES[0], -200, 0, 9, 330, .045, 'road')
    b.box(X1 + 28, 100, 0, 11, 700, .045, 'road')
    for i in range(170):
        x = -500 + i * 8
        b.box(x, -29, .04, 3.2, .16, .015, 'line')
        b.box(x, -24.0, .04, 8, .13, .015, 'yellow')
    for i in range(700):       # red/white kerb
        b.box(-300 + i * 1.2, -23.55, 0, 1.2, .22, .2, 'c_a83028' if i % 2 else 'line')
    for i in range(80):
        b.box(X0 - 28, -240 + i * 8, .045, .16, 3.2, .015, 'line')
    for g in GATES:            # zebra crossings
        for i in range(8):
            b.box(g - 4 + i * 1.1, -29, .05, .55, 9, .015, 'line')
    # temple garden paths
    for pts in ([(-15, 5), (-18, 28), (-20, 50)], [(-90, 26), (-55, 30), (-18, 28), (30, 26), (92, 24)], [(-18, 28), (12, 40), (40, 60)],
                [(-60, 30), (-55, 44)], [(92, 5), (92, 24), (100, 70)], [(-20, 50), (-46, 62), (-62, 90)]):
        p = spline(pts, 24)
        t = np.gradient(p, axis=0)
        q = np.c_[-t[:, 1], t[:, 0]] / np.linalg.norm(t, axis=1)[:, None] * 2
        b.grid(np.stack([np.c_[p + q, np.full(24, .07)], np.c_[p - q, np.full(24, .07)]], 1), 'paving', smooth=False)
    return b.mesh('Ground')


def city_wall():
    b = B()
    h = 5.2
    lights = B()

    def run(x0, y0, x1, y1):
        L = math.hypot(x1 - x0, y1 - y0)
        a = math.atan2(y1 - y0, x1 - x0)
        b.push(x0, y0, 0, a)
        b.box(L / 2, 0, 0, L, 3.2, 1, 'brick')
        b.box(L / 2, 0, 1, L, 2.6, h - 1.3, 'brick')
        b.box(L / 2, 0, h - .3, L, 3, .35, 'brick')
        n = int(L / 2.6)
        arch = [(-1, 0), (1, 0), (1, 1.1), (.72, 1.55), (.25, 1.85), (-.25, 1.85), (-.72, 1.55), (-1, 1.1)]
        for i in range(n):
            x = (i + .5) * L / n
            fr, bk = [(x + u, -1.4, h + v) for u, v in arch], [(x + u, -.6, h + v) for u, v in arch]
            b.face(fr, 'brick'); b.face(bk[::-1], 'brick')
            b.grid([bk, fr], 'brick', True, False)
            b.box(x, -1.41, h + .75, .22, .04, .3, 'c_1a0c08')
        lights.push(x0, y0, 0, a)
        for i in range(int(L / 5)):
            lights.box((i + .5) * 5, -2.6, 0, .5, .3, .18, 'warm')
            lights.box((i + .5) * 5, 2.6, 0, .5, .3, .18, 'warm')
        lights.pop(); b.pop()
        for i in range(int(L / 9)):
            t = (i + .5) * 9 / L
            nx, ny = math.sin(a), -math.cos(a)
            LIGHTS.append(((x0 + (x1 - x0) * t + nx * 3.4, y0 + (y1 - y0) * t + ny * 3.4, .7), 800, WARM, .4))

    g = [X0, *[v for c in GATES for v in (c - 4.5, c + 4.5)], X1]
    for i in range(0, len(g), 2):
        run(g[i], 0, g[i + 1], 0)
    run(X1, 0, X1, Y1); run(X1, Y1, X0, Y1); run(X0, Y1, X0, 0)
    for c in GATES:
        for sx in (-1, 1):
            x = c + sx * 6
            b.loft([rect(x, 0, w, w * 1.05) for w in (6.6, 6.2, 6, 5.6)], [0, 1, 1.2, 9.2], 'brick', 'brick')
            b.box(x, 0, 9.2, 6.3, 6.6, .6, 'brick')
            for u, v, o in ((1.2, .2, .18), (7.5, .16, .16), (7.9, .16, .3), (8.9, .3, .3)): k = 6 - .4 * (u - 1.2) / 8 + o; b.box(x, 0, u, k, k * 1.05, v, 'brick')      # string courses, corbels, dentils, arrow slits
            for u in np.linspace(-2.6, 2.6, 9):
                for sy in (-1, 1): b.box(x + u, sy * 3.02, 8.5, .3, .3, .4, 'brick')
            for sy in (-1, 1): b.box(x, sy * 3.0, 4.6, .3, .14, 1.1, 'c_1a0c08'); b.box(x, sy * 3.0, 5.7, .8, .3, .16, 'brick'); b.box(x, sy * 3.02, 4.45, .8, .3, .15, 'brick')
            for k in range(3):
                b.box(x, 0, 9.8 + k * .9, 5.6 - k * 1.5, 5.8 - k * 1.5, .95, 'brick')
            b.box(x - sx * 3.6, -1.6, 0, .35, 3.4, 6.8, 'wood')       # open door leaf
            for k in range(4):
                b.box(x - sx * 3.6, -1.6, .9 + k * 1.6, .45, 3.5, .18, 'darkmetal')
            b.box(x - sx * 2.9, .4, 0, .5, .5, 9, 'wood')
            lights.box(x, -4.2, 0, 1, .4, .2, 'warm')
            LIGHTS.append(((x, -5.6, .8), 600, WARM, .5))
    for cx, cy in ((X0, 0), (X1, 0), (X0, Y1), (X1, Y1)):          # round corner bastions
        b.lathe([(8, 0), (7.6, 1), (7, 1.2), (6.8, 6), (7.3, 6.2), (7.3, 6.6), (6.6, 6.7)], 'brick', cx, cy, 32, False)
        for i in range(14):
            a = i * 2 * pi / 14
            b.box(cx + 6.6 * math.cos(a), cy + 6.6 * math.sin(a), 6.6, .9, 1.9, 1.8, 'brick', a)
        for a in range(200, 270, 23) if cx < 0 else ():
            a = math.radians(a)
            LIGHTS.append(((cx + 10 * math.cos(a), cy + 10 * math.sin(a), .6), 500, WARM, .4))
    put(b, 'OldTown', name='CityWall')
    put(lights, 'OldTown', name='WallUplights')
    # projected Lanna motifs by the plaza gate (image 2)
    p = B()
    for x, z, s in ((66, 3.4, 1.1), (69, 2.4, 1.4), (72, 3.9, 1.), (75, 2.8, 1.3), (78.4, 3.6, 1.), (81, 2.3, 1.1), (105, 2.7, 1.2), (109, 3.6, .9), (113, 2.5, 1.1)):
        s *= .92
        p.add([(x - s, -1.66, z - s), (x + s, -1.66, z - s), (x + s, -1.66, z + s), (x - s, -1.66, z + s)], [range(4)], 'motif', uv=np.array([[(0, 0), (1, 0), (1, 1), (0, 1)]], float))
    put(p, 'OldTown', name='ProjectedMotifs')


# ================= assemble =================
put(ground(), 'Terrain')
put(terrain(), 'Terrain')
city_wall()

V_white = viharn('Viharn_White', 34, 15, 'wallwhite', 'roof_brown')
V_red = viharn('Viharn_Red', 34, 14, 'red', 'roof_brown')
V_gold = viharn('Viharn_Gold', 24, 12, 'plaster', 'roof_red')
C_big, C_small = chedi('Chedi_Main', 38, 17), chedi('Chedi_Small', 20, 9)
SALA = sala()
ALTAR, TEMPLES = altar(), []


HALL_W = dict(Viharn_White=15, Viharn_Red=14, Viharn_Gold=12, Viharn_Tall=13)


def hall(me, L, x, y, rot, sc=1.):
    """A prayer hall with its altar at the far end; remembers where a visitor kneels."""
    at = lambda q: (x - math.sin(rot) * q * sc, y + math.cos(rot) * q * sc)
    put(me, 'OldTown', x, y, rot=rot, sc=sc)
    q = 2.4 + (L - 6) / 2 - 2.2
    put(ALTAR, 'OldTown', *at(q), 1.68 * sc, rot, sc * .95)
    TEMPLES.append((*at(q - 4.6), 1.68 * sc, rot, *at(2.4), (HALL_W[me.name] / 2 - 1) * sc, (L - 6) / 2 * sc, 5.6 * sc))      # kneeling place, turn, middle, half width and length, height
    LIGHTS.append(((*at(q - 3), 3 * sc), 420, WARM, .4))


# image 1 group
put(C_big, 'OldTown', -22, 72)
hall(V_white, 34, -56, 66, .55, 1)
hall(V_red, 34, 17, 54, -1.0, 1)
put(C_small, 'OldTown', 38, 28)
put(C_small, 'OldTown', -36, 92, sc=.8)
hall(V_gold, 24, -40, 121, .45, 1.15)
hall(V_white, 34, -81, 34.5, .75, .78)
hall(V_gold, 24, -57.5, 23, 1.35, .6)
put(SALA, 'OldTown', 5, 27, rot=.3)
# walking meditation: a stone path around the red hall, walked with the hall on the right hand
def around(w, front, back, r=3, n=7):
    """Clockwise from the middle of the front, in the hall's own directions."""
    c = [(-w + r, -front + r, -.5), (-w + r, back - r, -1.), (w - r, back - r, -1.5), (w - r, -front + r, -2.)]
    return [(0, -front)] + [(x + r * math.cos((a - t / n * .5) * pi), y + r * math.sin((a - t / n * .5) * pi)) for x, y, a in c for t in range(n + 1)]
_, _, _, q, cx, cy, hw, hl, _ = TEMPLES[1]
turn = lambda x, y: (cx + x * math.cos(q) - y * math.sin(q), cy + x * math.sin(q) + y * math.cos(q))
RING = [turn(*p) for p in around(hw + 4, hl + 13.2, hl + 5)]
b = B()
A, C = [[turn(*p) for p in around(hw + 4 + e, hl + 13.2 + e, hl + 5 + e, 3 + e)] for e in (-.8, .8)]
b.grid([[(*p, .075) for p in (u, v)] for u, v in zip(A + A[:1], C + C[:1])][::-1], 'stone', smooth=False)
for u, v in zip(C, C[1:] + C[:1]):
    for t in np.arange(0, 1, 5.5 / max(math.dist(u, v), 5.5)):
        x, y = np.array(u) * (1 - t) + np.array(v) * t; d = np.array((x - cx, y - cy)); x, y = (x, y) + d / np.linalg.norm(d) * .35
        b.lathe([(.13, 0), (.13, .22), (.09, .26)], 'stone', x, y, 10); b.ball(x, y, .33, .055, .055, .09, 'bulb', 8, 6)
put(b, 'OldTown', name='MeditationPath')
# image 3 group, further into the old town
put(chedi_luang(), 'OldTown', 18, 128)
hall(V_gold, 24, 60, 60, -.5, 1)
hall(V_gold, 24, 96, 52, -.2, .8)
hall(viharn('Viharn_Tall', 26, 13, 'plaster', 'roof_red', 7), 26, 112, 27, .1, .9)
for x, y, p in ((-22, 58, 5000), (-36, 60, 4000), (-8, 66, 4000), (-54, 42, 3000), (-70, 52, 2500), (3, 40, 3000), (24, 38, 2500), (38, 20, 1500), (-76, 20, 2200),
                (-62, 12, 1500), (-40, 92, 2500), (18, 106, 6000), (-3, 118, 5000), (60, 42, 3000), (96, 36, 2000), (112, 12, 1800), (-45, 80, 2500)):
    LIGHTS.append(((x, y, 3), p * .55, WARM, .8))

LANNA = [lanna_house('LannaHouse_A'), lanna_house('LannaHouse_B', 'roof_red', False), lanna_house('LannaHouse_C', 'roof_grey')]

# towers
twin = put(sickle('Tower_Horn_A', 116, 26, 22, 30, -1), 'Towers', 86, 138, rot=-.35)
put(sickle('Tower_Horn_B', 92, 25, 21, 34, 1, 'win_blue'), 'Towers', 134, 118, rot=-.35)
put(podium(), 'Towers', 108, 128, rot=-.42)
put(sickle('Tower_Horn_C', 82, 19, 17, 18, -1), 'Towers', 52, 172, rot=-.3)
put(sickle('Tower_Horn_D', 96, 23, 20, 12, 1), 'Towers', -74, 134 + 70, rot=.1)
put(sickle('Tower_Horn_E', 100, 23, 20, 14, -1), 'Towers', 262, 172, rot=-.4)
put(slab_tower('Tower_Fall_A', 24, 22, 31, falls=((-6, .9), (7, .62))), 'Towers', 196, 74, rot=-.55)
put(slab_tower('Tower_Fall_B', 20, 18, 20, falls=((-3, .92),)), 'Towers', 168, 84, rot=-.55)
FALLS = [(X + x * math.cos(a) - y * math.sin(a), Y + x * math.sin(a) + y * math.cos(a), .2) for X, Y, a, x, y in ((196, 74, -.55, -6, -15.3), (196, 74, -.55, 7, -15.3), (168, 84, -.55, -3, -13.3))]      # foot of each waterfall
put(slab_tower('Tower_Garden', 26, 22, 34), 'Towers', -146, 74, rot=-.4)
put(slab_tower('Tower_Timber_A', 26, 24, 32, 'wood', rail='wood', green=.6), 'Towers', 290, 30, rot=-.2)
put(slab_tower('Tower_Timber_B', 26, 22, 28, 'wood', rail='wood', green=.6), 'Towers', 168, -66, rot=.1)
put(slab_tower('Tower_White_S', 24, 20, 24, green=.5), 'Towers', 232, -64, rot=0)

b = B()   # sky bridges
def bridge(p, q, z, w=5, arch=True):
    p, q = Vector(p), Vector(q)
    d = q - p
    b.push(p.x, p.y, 0, math.atan2(d.y, d.x))
    L = d.length
    b.box(L / 2, 0, z, L, w, .8, 'white')
    b.box(L / 2, 0, z + .8, L, w - .6, .1, 'warm')
    for sy in (-1, 1):
        b.box(L / 2, sy * w / 2, z + .8, L, .12, 1.3, 'glass')
        if arch:
            top = [(x, sy * w / 2, z) for x in np.linspace(0, L, 15)]
            low = [(x, sy * w / 2, z - 11 * abs(2 * x / L - 1) ** 2.2 - .6) for x in np.linspace(0, L, 15)]
            b.grid([low, top], 'white', smooth=False)
    planter(b, [(x, sy * w / 2) for x in np.linspace(0, L, 14) for sy in (-1, 1)], z + .8, .6, .8)
    b.pop()
bridge((92, 136), (128, 120), 72)
bridge((92, 136), (128, 120), 30, 6)
bridge((172, 82), (192, 76), 48, 4, False)
put(b, 'Towers', name='SkyBridges')

b = B()   # glazed skywalk tubes over the street (image 2)
for pts in ([(112, -62, 24), (140, -57, 25), (166, -58, 25)], [(170, -56, 34), (205, -30, 34), (245, 0, 34), (288, 26, 34)], [(170, -66, 30), (232, -66, 30)]):
    p = spline(pts, 70)
    b.tube(p, 2.3, 'glass', 12)
    b.tube(p - (0, 0, 2.1), 1.9, 'concrete', 8, flat=.35)
    b.tube(p - (0, 0, 1.35), .5, 'warm', 4, flat=.2)
    for q in p[::2]:
        i = max(1, min(68, int(np.abs(p - q).sum(1).argmin())))
        t = p[i + 1] - p[i - 1]
        a = math.atan2(t[1], t[0])
        b.tube([(q[0] - math.sin(a) * 2.35 * math.cos(u), q[1] + math.cos(a) * 2.35 * math.cos(u), q[2] + 2.35 * math.sin(u)) for u in np.linspace(-.5, pi + .5, 9)], .08, 'white', 4)
    for q in p[8:-6:20]:
        b.lathe([(1.1, 0), (.9, 2), (.9, q[2] - 4.5), (1.9, q[2] - 2.6)], 'concrete', q[0], q[1], 12)
put(b, 'Transit', name='Skywalks')

# monorail
RAIL = spline(RAIL_LINE, 420)
PLAN = spline([(-420, 150), (-300, 128), (-180, 112), (-100, 104), (-40, 100), (20, 98), (62, 82), (102, 74), (140, 52), (180, 30), (222, 6), (262, -20), (330, -90), (470, -150), (800, -220)], 420)      # the first route: only keeps the dice of trees and houses in step, so the city stays as it is
OR = random.Random(21)      # own dice for the districts round the old town
RIVER = spline([(560, -1500), (640, -1150), (570, -820), (650, -520), (590, -250), (620, -29), (680, 200), (610, 430), (640, 640)], 160)
gap = lambda P, x, y: np.hypot(*(P - (x, y)).T).min()


def soi(x, y):
    """Which small lane runs over this plot: 1 north to south, 2 east to west, 3 a crossing, 0 none. Every sixth column and fifth row of plots is one."""
    return (round((x + 900) / 19) % 6 == 3) + 2 * (round((y + 420) / 19) % 5 == 2)


b = B()
z = 12.5
P3 = np.c_[RAIL, np.full(len(RAIL), z)]
t = np.gradient(RAIL, axis=0)
q = np.c_[-t[:, 1], t[:, 0]] / np.linalg.norm(t, axis=1)[:, None]
sec = [(-2.6, 0), (-1.2, -1.5), (1.2, -1.5), (2.6, 0), (2.6, .5), (2.2, .5), (2.2, 0), (-2.2, 0), (-2.2, .5), (-2.6, .5)]
b.grid([[(p[0] + n[0] * u, p[1] + n[1] * u, z + v) for u, v in sec] for p, n in zip(RAIL, q)], 'concrete', True, False)
for u in (-.9, .9):
    b.tube(np.c_[RAIL + q * u, np.full(len(RAIL), z + .1)], .12, 'darkmetal', 4)
dist = 0
for i in range(1, len(RAIL)):
    dist += np.linalg.norm(RAIL[i] - RAIL[i - 1])
    x, y = RAIL[i]
    if dist > 26 and abs(y + 32) > 12 and abs(x - 253) > 8 and abs(x + 128) > 8 and abs(x - X1) > 3 and abs(x - X0) > 3 and abs(y) > 3 and not (soi(x, y) and min(abs((x + 843 + 57) % 114 - 57), abs((y + 382 + 47.5) % 95 - 47.5)) < 5):      # clear of roads, lanes and wall
        dist = 0
        b.lathe([(1.15, -2), (1., 3), (1., z - 4), (2.3, z - 1.5)], 'concrete', x, y, 12)
put(b, 'Transit', name='MonorailTrack')
TR = train()
for i in (92, 158, 262, 318):
    put(TR, 'Transit', *RAIL[i], z + .1, math.atan2(t[i][1], t[i][0]), name='MonorailTrain')

# hill temples
for hx, hy, sc in ((125, 440, 1.35), (1130, -12, 1.5)):
    hz = float(height(hx, hy)) + .8
    face = math.atan2(-120 - hy, -95 - hx)
    b = B()
    n = 48      # paved court on a brick retaining wall, with a stone balustrade
    b.lathe([(43.4, -9), (42.6, .3)], 'brick', n=n, smooth=False)
    b.lathe([(42.9, .3), (42.9, .62), (42, .62)], 'stone', n=n, smooth=False, cap=False)
    b.face([(42.1 * math.cos(q * 2 * pi / n), 42.1 * math.sin(q * 2 * pi / n), .6) for q in range(n)], 'paving')
    b.lathe([(17.6, .6), (17.6, .85), (16.9, .85), (16.9, .6)], 'stone', n=n, smooth=False, cap=False)
    gate = 4.6 / sc if hx == 125 else 0      # open where the stair arrives
    for i in range(n * 3):
        t = -pi / 2 + (i + .5) * 2 * pi / n / 3
        if abs(41.9 * math.cos(t)) < gate and math.sin(t) < 0:
            continue
        x, y = 41.9 * math.cos(t), 41.9 * math.sin(t)
        b.box(x, y, 1.18, 1.86, .3, .14, 'wallwhite', t + pi / 2)
        b.lathe([(.1, .62), (.16, .8), (.08, 1.), (.12, 1.18)], 'wallwhite', x, y, 8)
        if i % 6 == 0:
            b.box(x, y, .6, .42, .42, .95, 'wallwhite', t + pi / 2); b.lathe([(.2, 1.55), (.24, 1.7), (.04, 2.1)], 'goldlit', x, y, 8)
    for i in range(10):      # clipped trees in stone rings
        t = -pi / 2 + .42 + i * (2 * pi - .84) / 9
        x, y = 37.6 * math.cos(t), 37.6 * math.sin(t)
        if any(math.hypot(x - 38 / sc * math.cos(face + q), y - 38 / sc * math.sin(face + q)) < 14 for q in (-1.5, 1.25)): continue      # the halls stand here
        b.lathe([(1.25, .6), (1.25, 1.), (1.05, 1.), (1.05, .8)], 'stone', x, y, 14, cap=False); b.tube([(x, y, .6), (x, y, 2.9)], [.13, .08], 'bark', 7)
        b.clump(x, y, 3.5, 1.35, 260, .26, .85); b.clump(x, y, .95, .95, 60, .2, .3)
    put(b, 'HillTemple', hx, hy, hz - .6 * sc, sc=sc, name='HillTerrace')
    if gate:      # the long serpent stair down to the city
        b = B()
        w, top, foot = STAIR
        steps = round(hz / .2)
        run = (foot - top) / steps
        prof = [(0., 0.)]
        for i in range(steps):
            prof += [(-(i + 1) * run, -i * hz / steps), (-(i + 1) * run, -(i + 1) * hz / steps)]
        b.grid([[(sx * w, y, z_) for sx in (-1, 1)] for y, z_ in prof], 'stone', smooth=False)
        for sx in (-1, 1):
            b.box(sx * (w + .5), .9, -3, 1.4, 1.8, 3.9, 'wallwhite')
            line = [(sx * (w + .5), -t * (foot - top) - 1.2 * (t > 0), .45 - t * hz + .22 * math.sin(t * 60)) for t in np.linspace(0, .94, 90)]
            b.grid([[(x + dx, y, z_ + dz) for dx, dz in ((-.55, -2.2), (-.55, -.15), (.55, -.15), (.55, -2.2))] for x, y, z_ in line], 'wallwhite', smooth=False)
            b.tube(line, .46, 'goldscale', 10)
            b.push(sx * (w + .5), .94 * (top - foot) - 2.9, .15 - hz, sc=1.7); naga(b, 0, 0); b.pop()
            for t in np.arange(.06, 1, .11):
                x, y, z_ = sx * (w + 1.55), -t * (foot - top), -t * hz
                b.tube([(x, y, z_ - 1.5), (x, y, z_ + 2.5)], .07, 'darkmetal', 6); b.ball(x, y, z_ + 2.7, .24, .24, .3, 'bulb', 8, 6)
        b.box(0, top - foot - 11.5, -hz - .4, 30, 23, .58, 'paving')
        put(b, 'HillTemple', hx, hy - top, hz, name='HillStair')
        for t in np.arange(.06, 1, .11):
            LIGHTS.append(((hx, hy - top - t * (foot - top), (1 - t) * hz + 3), 1500, WARM, .3))
    put(chedi('Chedi_DoiSuthep', 40, 20, 'goldlit'), 'HillTemple', hx, hy, hz, sc=sc)
    for a in (-1.5, 1.25):
        put(V_gold, 'HillTemple', hx + 38 * math.cos(face + a), hy + 38 * math.sin(face + a), hz, a * .6, sc * .82)
    for a in np.arange(-1.6, 1.7, .8):
        LIGHTS.append(((hx + 27 * math.cos(face + a), hy + 27 * math.sin(face + a), hz + 4), 16000, WARM, 1))

# ---------- terrace (image 3), local x = right, y = forward from camera 3 ----------
TX, TY, TA, TZ = -190, -90, math.radians(47 - 90), 47.6
def terr(x, y):
    c, s = math.cos(TA), math.sin(TA)
    return TX + x * c - y * s, TY + x * s + y * c
edge = spline([(9, -4), (6.5, 6), (3, 13), (-1.5, 21), (-6, 28), (-9, 36), (-10, 45), (-8.5, 54), (-12, 62), (-24, 67), (-44, 68)], 60)
outline = [(-46, -4)] + [tuple(p) for p in edge]
outline = outline + [(-46, 68)]
b = B()
b.loft([outline] * 2, [-1.4, 0], 'white', 'deck', base=True)
body = [(x - 3 if x > -40 else x, y) for x, y in outline]
b.loft([body] * 2, [-TZ, -1.4], 'win_city')
for k in range(1, 12):
    b.loft([[(x - 1.8 if x > -40 else x, y) for x, y in outline]] * 2, [-TZ + k * 3.8, -TZ + k * 3.8 + .5], 'white', 'white', base=True)
rail = np.c_[edge + (-.25, 0), np.zeros(60)]
b.grid([rail + (0, 0, .1), rail + (0, 0, 1.15)], 'glass', smooth=False)
b.tube(rail + (0, 0, 1.18), .045, 'darkmetal', 5)
b.tube(rail + (-.12, 0, .06), .05, 'warm', 4)
for p in rail[::2]:
    b.tube([p, p + (0, 0, 1.15)], .03, 'darkmetal', 4)
def bed(pts, h=.55, n=9, flower=None):
    o = [tuple(p) for p in pts]
    b.loft([o, o], [0, h], 'white', 'soil')
    c = np.mean(o, 0)
    b.loft([[tuple(c + (np.array(p) - c) * 1.01) for p in o]] * 2, [.04, .1], 'warm')
    for _ in range(n * 2):
        x, y = c + (np.array(R.choice(o)) - c) * math.sqrt(R.random()) * .92
        r = R.uniform(.5, .95)
        b.clump(x, y, h + r * .5, r, 130, .16)
        if flower and R.random() < .8:
            b.clump(x, y, h + r * .75, r, 26, .075, mats=(R.choice(flower),))
        for _ in range(7):       # strap leaves
            a, L = R.random() * 6.28, R.uniform(.6, 1.2)
            u = np.array([math.cos(a), math.sin(a), 0]); v = np.array([-u[1], u[0], 0]) * .07
            q0 = np.array([x, y, h])
            pr = [q0 + u * L * s + (0, 0, L * 1.5 * s - L * 1.2 * s * s) for s in (0, .35, .7, 1)]
            b.grid([[p - v * (1 - k / 3.05), p + v * (1 - k / 3.05)] for k, p in enumerate(pr)], 'palmleaf', smooth=False)
ell = lambda cx, cy, w, d, r=0: [(cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r)) for x, y in superellipse(0, 0, w, d, 26, 2.6)]
FL = ('flower', 'orchid', 'orchid')
bed(ell(-9.5, 12.5, 6.5, 9, .3), n=26, flower=FL)
bed(ell(-14, 24, 8, 9, .1), n=22, flower=FL)
bed(ell(3.6, 9.2, 2.2, 4.5, .35), n=11, flower=('flower',))
bed(ell(-7.5, 33.5, 2.2, 6, .2), n=9)
bed(ell(-12.5, 52, 4, 9), n=16, flower=('flower',))
bed(ell(-24, 62, 18, 5), n=26)
bed(ell(-38, 30, 9, 26), n=34, flower=FL)
for (x, y, w, r, m) in ((-6.2, 17.5, 5.5, 1.0, 'warm'), (-3.8, 27, 3.6, .9, 'tealbright'), (-11.2, 30.5, 4.6, 1.4, 'warm')):
    o = ell(x, y, w, 1.1, r)
    b.loft([o, o], [0, .38], 'teal' if m == 'tealbright' else 'white', 'white')
    b.loft([o, o], [.38, .47], 'wood', 'wood')
    b.loft([ell(x, y, w + .05, 1.15, r)] * 2, [.02, .08], m)
# pavilion cafe
px, py = -21, 40
b.push(px, py, 0, .15)
b.box(0, 0, 0, 13, 13, .3, 'wood')
for x in (-5.4, 0, 5.4):
    for y in (-5.4, 0, 5.4):
        if x or y:
            b.box(x, y, .3, .4, .4, 4.2, 'wood')
            b.tube([(x, y, 3.2), (x * 1.25, y * 1.25, 4.6)], .1, 'wood', 4)
for w0, w1, z0, z1 in ((9, 3.6, 4.2, 6.4), (5.4, 1.8, 6.6, 8.6), (2.8, .1, 8.8, 10.4)):
    P = [rect(0, 0, 2 * (w0 + (w1 - w0) * k), 2 * (w0 + (w1 - w0) * k)) for k in (0, .5, 1)]
    zs = [z0, z0 + (z1 - z0) * .4, z1]
    b.loft(P, zs, 'roof_red'); b.loft([rect(0, 0, 2 * w0, 2 * w0)] * 2, [z0 - .25, z0], 'wood', base=True)
b.box(0, 1.5, .3, 6, 1, 1.1, 'wood'); b.box(0, 1.5, 1.4, 6.4, 1.3, .08, 'plaster')
b.box(0, .95, .45, 6, .05, .1, 'warm')
b.box(0, 5, .3, 9, .3, 3.4, 'wood')
for k in range(3):
    b.box(0, 4.7, 1.2 + k * .8, 8, .3, .06, 'warm')
for x, y in ((-4, -4), (0, -4), (4, -4), (4, -.5), (-4, 0)):
    b.lathe([(.08, .3), (.06, 1), (.5, 1.02), (.5, 1.07)], 'wood', x, y, 12)
    for a in (0, pi):
        b.box(x + .85 * math.cos(a), y, .3, .42, .42, .45, 'wood'); b.box(x + 1.05 * math.cos(a), y, .75, .05, .42, .45, 'wood')
    b.tube([(x, y, 4), (x, y, 3)], .015, 'darkmetal', 3); b.ball(x, y, 2.9, .16, .16, .13, 'bulb', 8, 5)
b.pop()
# upper white terrace, top left
o = ell(-40, 38, 20, 46, .1)
b.loft([o, o], [9, 10.6], 'white', 'grass', base=True)
b.loft([o, o], [10.6, 11.7], 'glass')
planter(b, o, 10.7, .8, 1.3, .8, .2)
b.box(-42, 38, 0, 6, 30, 9, 'win_shop')
put(b, 'Terrace', TX, TY, TZ, TA, name='SkyTerrace')
for x, y, zz, p in ((px, py - 3, 3.2, 260), (px - 3, py + 1, 3.2, 160), (-9, 20, 1.4, 45), (-5, 30, 1.2, 40), (-14, 31, 1.6, 60), (-12, 15, 1.7, 50), (-9, 50, 2, 90), (-2, 15, .8, 30)):
    LIGHTS.append(((*terr(x, y), TZ + zz), p, (1, .66, .36), .3))

# ---------- trees ----------
TREES = [tree('Tree_A', 9, 5), tree('Tree_B', 12, 6.5, clusters=15), tree('Tree_C', 7, 3.8), tree('Tree_Lights', 8, 4.6, lights=True)]
FRANGI = tree('Tree_Frangipani', 5, 3, flowers='flower')
PINK = tree('Tree_Tabebuia', 6.5, 3.2, flowers='pinkbloom')
PALM = palm()
SOLID = [(-22, 72, 13), (-56, 66, 19), (17, 54, 20), (38, 28, 8), (-36, 92, 8), (-34, 112, 16), (-84, 34, 16), (-62, 24, 10), (5, 27, 6), (18, 128, 25), (60, 60, 14), (96, 52, 11),
         (112, 27, 14), (108, 128, 56), (52, 172, 26), (-74, 204, 20), (196, 74, 18), (168, 84, 16), (-15, 14, 7), (92, 10, 8), (-4, 38, 4), (-20, 22, 9), (45, 14, 5)]
def free(x, y, pad=0):
    return all(math.hypot(x - a, y - c) > r + pad for a, c, r in SOLID) and np.hypot(*(PLAN - (x, y)).T).min() > 6
n = 0
while n < 260:
    x, y = R.uniform(X0 + 7, X1 - 7), R.uniform(7, Y1 - 7)
    if free(x, y, 2):
        k = R.random()
        put(PALM if k < .12 else TREES[3] if k < .3 and y < 60 else R.choice(TREES[:3]), 'Trees', x, y, 0, R.random() * 6, R.uniform(.7, 1.25))
        n += 1
for i in range(0, 48, 2):       # rows on the moat banks and street
    x = X0 - 20 + i * 8
    if not (56 < x < 128) and abs(x + 15) > 9:
        put(R.choice(TREES), 'Trees', x, -20.3, 0, R.random() * 6, R.uniform(.55, .75))
for i in range(26):
    put(R.choice(TREES), 'Trees', X0 - 20.5, 8 + i * 9, 0, R.random() * 6, R.uniform(.6, .8))
put(TREES[1], 'Trees', 118, -12, 0, 1, 1.0); put(TREES[0], 'Trees', 124, -4.5, 0, 2, .8)
keep, HR = R.getstate(), random.Random(8)      # own dice, so the rest of the city stays where it was
def hilltree(name, h, r, crowns):
    b = B()
    b.tube([(0, 0, -2.5), (.1, 0, h * .3), (0, .1, h * .75)], [.05 * h, .035 * h, .012 * h], 'bark', 6)
    for i in range(crowns):
        a, q = i * 2.4 + 1, r * .55 * math.sqrt(i / crowns)
        b.clump(q * math.cos(a), q * math.sin(a), h * (.76 - .34 * q / r), r * .68, 230, .52, .95)
    return b.mesh(name)
WOOD = [hilltree('HillTree_A', 11, 5.2, 4), hilltree('HillTree_B', 14, 5.8, 5), hilltree('HillTree_C', 8.5, 4.4, 3)]
R.setstate(keep)
stood = []
for (hx, hy, sx, sy, _), sc, m in zip(HILLS, (1.35, 1.5), (1500, 420)):
    for _ in range(m * 12):
        a, q = HR.uniform(0, 2 * pi), 1.97 * math.sqrt(HR.random())
        x, y = hx + sx * q * math.cos(a), hy + sy * q * math.sin(a)
        if len(stood) >= m + (hx != 125) * 1500 or math.hypot(x - hx, y - hy) < 43 * sc + 5 or hx == 125 and abs(x - hx) < 10 and y < hy or height(x, y) < 6 or -130 < x - hx < 45 and y < hy and height(x, y) > 38:      # the last keeps the view of the city open
            continue
        if any((x - u) ** 2 + (y - v) ** 2 < 20 for u, v in stood):
            continue
        stood.append((x, y))
        put(HR.choice(WOOD), 'Trees', x, y, float(height(x, y)), HR.random() * 6, HR.uniform(.75, 1.2))
for x, y, s, m in ((-14.5, 23, 1.1, FRANGI), (-30, 60, 1.1, TREES[0]), (-37, 24, 1.1, PINK), (-36, 36, 1.2, PINK), (-30, 27, .8, FRANGI), (-19, 61, .8, TREES[3])):
    put(m, 'Terrace', *terr(x, y), TZ + .4, R.random() * 6, s)
for y in (22, 32, 42, 52):
    put(R.choice([PINK, FRANGI, TREES[2]]), 'Terrace', *terr(-36, y), TZ + 10.6, y, 1)

# ---------- garden pools ----------
b, lily = B(), B()
for x, y, w, d in ((-10, 36, 8, 6), (-20, 22, 0, 0), (45, 14, 10, 6), (28, 12, 9, 7), (-34, 30, 8, 5), (-48, 14, 7, 5), (62, 95, 14, 8), (120, 92, 22, 7)):
    if w:
        o = superellipse(x, y, w, d, 30, 2.2)
        rim = [superellipse(x, y, w + k, d + k, 60, 2.2) for k in (1.3, 1.3, 1.1, 1.15, .1, 0, 0)]
        b.loft(rim, [0, .12, .2, .42, .46, .42, .2], 'stone'); b.loft([superellipse(x, y, w - .02, d - .02, 60, 2.2)] * 2, [.31, .36], 'teal'); b.face([(*p, .33) for p in superellipse(x, y, w, d, 60, 2.2)], 'water')
        b.lathe([(.75, .2), (.7, .5), (.42, .62), (.34, .95), (.5, 1.1), (1.25, 1.34), (1.32, 1.44), (1.2, 1.44), (.3, 1.3), (.22, 1.75), (.62, 1.95), (.66, 2.02), (.16, 1.98), (.12, 2.25), (.2, 2.36), (.02, 2.6)], 'stone', x, y, 24)
        for k in range(11):      # water lilies
            a, q = k * 2.4 + x, .5 + .36 * ((k * 7) % 5) / 4; px, py, r = x + w / 2 * q * math.cos(a), y + d / 2 * q * math.sin(a), .2 + .05 * (k % 4)
            lily.face([(px, py, .35)] + [(px + r * math.cos(a + u), py + r * math.sin(a + u), .35) for u in np.linspace(.2, 2 * pi - .2, 10)], 'lotuspad')
            if k % 3 == 0:
                for u in range(9): t = u * 2.4; f = np.array((math.cos(t), math.sin(t), 0)); n_ = np.array((-f[1], f[0], 0)) * .045; c = np.array((px + .05, py, .36)); m = .17 - .05 * (u > 5); lily.face([c, c + f * m * .6 + n_ + (0, 0, .08), c + f * m + (0, 0, .17 + .06 * (u > 5)), c + f * m * .6 - n_ + (0, 0, .08)], 'lotuspink')
        LIGHTS.append(((x, y, 2.4), 260, (.15, 1, .75), .5))
put(b, 'OldTown', name='LightPools')

# ---------- people, market, traffic ----------
b = B()
for x in range(-96, 130, 6):      # garden lanterns on posts
    for y in (24, 33):
        if free(x, y):
            b.tube([(x, y, 0), (x, y, 1.1)], .06, 'darkmetal', 4); b.lathe([(.10, 1.1), (.13, 1.14), (.12, 1.42), (.05, 1.46)], 'bulb', x, y, 12); b.lathe([(.2, 1.44), (.17, 1.5), (.03, 1.58)], 'darkmetal', x, y, 12); b.lathe([(.12, .3), (.12, .36), (.07, .4)], 'darkmetal', x, y, 10)
put(b, 'OldTown', name='GardenLamps')
def crowd(n, x0, x1, y0, y1, z=0.06, keep=lambda x, y: True):
    k = 0
    while k < n:
        x, y = R.uniform(x0, x1), R.uniform(y0, y1)
        if keep(x, y):
            stroller(R.randrange(10), x, y, z, R.choice((pi / 2, -pi / 2, R.random() * 6)) + R.uniform(-.4, .4), R.uniform(.93, 1.07))
        k += 1
crowd(75, 64, 124, -20, -6, keep=lambda x, y: not (x < 72 and y < -14))
crowd(80, 126, 215, -23.2, -21.6, .16)
crowd(120, -90, 330, -39, -35.2, .16, lambda x, y: not 48 < x < 57)
crowd(35, -90, 55, -23.2, -21.6, .16)
crowd(60, -80, 110, 22, 32, .08, free)
crowd(25, -18.5, -11.5, -20, 24)
cols = ('f_1f6a62', 'f_8a2438', 'f_a83a4a', 'f_3a8a4a', 'f_7a5aa0', 'f_e0b070', 'f_c86a28', 'f_2a5a90')
ST = [stall(f'Stall{i}', c, i) for i, c in enumerate(cols)]
GOODS = [display(i) for i in range(8)]
CART = foodcart()
def stalls(x0, x1, y, rot, step=3.6, z=.06, light=13):
    x, k = x0, 0
    while x < x1:
        i = (k * 3 + int(abs(y))) % 8
        put(CART if k % 7 == 5 else ST[i], 'Market', x, y, z, rot)
        if k % 7 != 5:
            CAST.append([x, y, z, rot, i, -1, -1])      # state -1: not a person but goods
            if not WEB: put(GOODS[i], 'Market', x, y, z, rot)
        seller(3 if k % 7 == 5 else i % 3, x, y, z, rot)
        if k % max(1, int(light / step)) == 0:
            LIGHTS.append(((x, y + (1.2 if rot else -1.2), 2.3), 110, (1, .68, .38), .15))
        x += step + R.uniform(-.2, .3); k += 1
stalls(63, 82, -4.4, 0)
stalls(103, 122, -4.4, 0)
stalls(-92, 330, -39.2, pi, 3.7, .16)
stalls(-90, -28, -22.4, pi, 3.8, .16, 15)
stalls(-2, 52, -22.4, pi, 3.8, .16, 15)
stalls(130, 215, -22.6, pi, 4, .16, 16)
TUK, SCOOT, SCOOT2 = tuktuk(), scooter(), scooter('p_a02020')
SCOOT2.name = 'ScooterRed'; HUBS['ScooterRed'] = HUBS['Scooter']
RED, TRAM = songthaew(), tram()
CARS = [car(f'Car{i}', c) for i, c in enumerate(('p_b8bcc0', 'p_1c1e22', 'p_7a1818', 'p_dcdcda', 'p_2c4468'))]
put(TUK, 'Traffic', 62.5, -26.3, .05, 0); put(TUK, 'Traffic', 76, -26.6, .05, 0)
put(SCOOT, 'Traffic', 68, -29.4, .05, 0); put(SCOOT2, 'Traffic', 84, -28.8, .05, 0)
for i in range(46):
    x = 90 + i * 8 + R.uniform(-2, 2) if i < 30 else -110 + (i - 30) * 10 + R.uniform(-2, 2)
    lane = i % 2
    me = R.choice([*CARS, TUK, SCOOT, SCOOT2])
    put(TRAM if i in (3, 16, 35) else RED if i % 5 == 0 else me, 'Traffic', x, -26.5 if lane == 0 else -31.6, .05, 0 if lane == 0 else pi)
for i in range(36):
    lane = i % 2
    me = R.choice(CARS)
    put(RED if i % 6 == 1 else me, 'Traffic', X0 - 25.5 - lane * 5, -60 + i * 9 + R.uniform(-2, 2), .05, pi / 2 * (1 if lane else -1))
def singha():
    """Seated guardian lion, facing -Y."""
    b = B(); w = 'wallwhite'
    b.box(0, 0, 0, 1.5, 2., .35, 'stone'); b.box(0, 0, .35, 1.3, 1.8, .75, 'brick'); b.box(0, 0, 1.1, 1.5, 2., .15, 'stone')
    lion(b, 1.25)
    return b.mesh('Singha')
SINGHA = singha()
for x, y, a in ((86.5, 7, pi), (97.5, 7, pi), (86.5, -7.2, 0), (97.5, -7.2, 0), (-20.5, 7, pi), (-9.5, 7, pi), (-26, 49, .2), (-13, 50, .2)):
    put(SINGHA, 'OldTown', x, y, .05, a)
b = B()                      # tung: tall Lanna temple banners
for i, (x, y) in enumerate([(-24 + k * 6.5, 25 if k % 2 else 31.5) for k in range(17)] + [(87.6, 12 + k * 4) for k in range(3)] + [(96.4, 12 + k * 4) for k in range(3)] + [(66 + k * 7, -20.6) for k in range(9)]):
    if y > 0 and not free(x, y):
        continue
    b.tube([(x, y, 0), (x, y, 7.2), (x, y + .02, 7.5)], [.05, .035, .01], 'wood', 6); b.tube([(x, y, 7), (x + .9, y, 7.15)], .025, 'wood', 5)
    zz = np.linspace(6.9, 1.9, 15)
    b.add([(x + .5 + sx * (.27 if k < 14 else .04), y + .06 * math.sin(z * 2), z) for k, z in enumerate(zz) for sx in (-1, 1)],
          [(k * 2, k * 2 + 1, k * 2 + 3, k * 2 + 2) for k in range(14)], f'tung{i % 3}', uv=np.array([[(0, k * .7), (1, k * .7), (1, k * .7 + .7), (0, k * .7 + .7)] for k in range(14)]))
put(b, 'OldTown', name='Tung')
b = B()                      # festival lights across the street
for i in range(22):
    x = 46 + i * 13
    b.tube([(x, -21.4, 0), (x, -21.4, 6.8)], [.07, .05], 'darkmetal', 6)
    pts = [np.array([x + 1.5 * math.sin(u * 3), -21.4 - 18 * u, 6.7 - 1.5 * 4 * u * (1 - u) - .3 * u]) for u in np.linspace(0, 1, 25)]
    b.tube(pts, .012, 'c_0c0c0e', 4)
    for k, q in enumerate(pts[1:-1]):
        if k % 6 == 3:
            m = ('lan_amber', 'lan_pink', 'lan_gold', 'lan_teal')[(k // 6 + i) % 4]
            b.lathe([(.09, q[2] - .62), (.24, q[2] - .5), (.29, q[2] - .33), (.24, q[2] - .16), (.09, q[2] - .05)], m, q[0], q[1], 14)
        else:
            b.ball(q[0], q[1], q[2] - .06, .035, .035, .05, 'bulb', 6, 5)
put(b, 'Market', name='LightStrings')
put(lily, 'OldTown', name='LotusPools')
b = B()                      # lotus along the moat banks
for i in range(230):
    x = R.uniform(-108, 224); y = R.choice((-8.0, -20.0)) + R.uniform(-.7, .7) * .8
    if 57 < x < 127 or abs(x + 15) < 7:
        continue
    r, a0 = R.uniform(.25, .5), R.random() * 6; keep, b = b, B() if -97 < x < -32 else b      # no lotus where the market boats lie
    ring = [(x + r * math.cos(a0 + u), y + r * math.sin(a0 + u), -1.27 + .02 * (u > 3)) for u in np.linspace(.15, 2 * pi - .15, 11)]
    b.face([(x, y, -1.28)] + ring, 'lotuspad')
    if i % 4 == 0:
        for k in range(12):
            u, h, w = k * 2.4, .16 + .1 * (k // 6), .17 - .05 * (k // 6)
            c = np.array([x, y, -1.2]); d = np.array([math.cos(u), math.sin(u), 0]); q = np.array([-d[1], d[0], 0]) * .05
            b.face([c, c + d * w * .6 + q + (0, 0, h * .6), c + d * w + (0, 0, h), c + d * w * .6 - q + (0, 0, h * .6)], 'lotuspink')
    b = keep
put(b, 'OldTown', name='Lotus')
BOAT = boat()
for x, y, a in ((-60, -12, 0), (-36, -16, pi), (28, -13, .05), (-113, 60, pi / 2), (150, -13, .03)):
    put(BOAT, 'Boats', x, y, -1.42, a)
# ---------- floating market on the south moat: sellers on both sides of the boat lane ----------
MARKET = [market_boat(k) for k in range(3)]
for i, (x, y) in enumerate([(-38 - 10.6 * i, -19.2) for i in range(6)] + [(-43 - 13 * i, -8.7) for i in range(4)]):
    out, a = y < -14, i % 2 * pi
    put(MARKET[i % 3], 'Market', x, y, -1.42, a)
    k = (5, 1)[i % 2]; p = (x + 1.9 * math.cos(a), y, -1.42 + .235, pi if out else 0)
    CAST.append([*p, k, 2, 4 + i % 3]); human(k, SEATED[i % 2], *p)
    LIGHTS.append(((x, y + (1 if out else -1), .5), 150, (1, .68, .38), .15))
LAMP = lamp()
for i in range(26):
    x = -100 + i * 18
    put(LAMP, 'Traffic', x, -34.9, .16, pi)
    if -100 < x < 270:
        LIGHTS.append(((x, -33, 6.4), 420, (1, .6, .28), .25))
for i in range(10):
    y = -40 + i * 24
    put(LAMP, 'Traffic', X0 - 34.5, y, 0, pi / 2)
    LIGHTS.append(((X0 - 32, y, 6.4), 420, (1, .6, .28), .25))
b = B()
poles = [(-100 + i * 26, -34.4) for i in range(17)]
for x, y in poles:
    b.tube([(x, y, 0), (x, y, 9.2)], [.17, .12], 'concrete', 8)
    for z in (8.7, 7.9):
        b.box(x, y, z, .1, 1.9, .1, 'concrete')
    b.lathe([(.22, 6.6), (.22, 7.3), (.1, 7.4)], 'stone', x + .3, y, 10)
for (xa, ya), (xb, yb) in zip(poles, poles[1:]):
    for k in range(11):
        dy, z, sag = (-.85, -.3, .3, .85, -.8, 0, .8, .15, .2, .12, .18)[k], (8.85,) * 4 + (8.05,) * 3 + (6.5, 6.3, 6.05, 5.9), 0
        zz, sg = z[k], R.uniform(.35, .9)
        b.tube([(xa + (xb - xa) * u, ya + dy, zz - sg * 4 * u * (1 - u)) for u in np.linspace(0, 1, 9)], .014 if k < 7 else .028, 'c_0c0c0e', 4)
for i in range(60):
    x = 40 + i * 5.3 + R.uniform(-1, 1)
    b.lathe([(.2, .16), (.3, .6), (.27, .6)], R.choice(('c_7a4028', 'wall_grey', 'c_2a4a6a')), x, -34.95, 12)
    b.clump(x, -34.95, .95, .42, 110, .085)
for x in (84, 100):
    b.tube([(x, -5.2, 0), (x, -5.2, 13)], .05, 'stone', 6)
    b.grid([[(x + .05 + u * 1.1, -5.2 + .12 * math.sin(u * 7), 12.7 - v * 3.4 - u * .3) for u in np.linspace(0, 1, 8)] for v in (0, .5, 1)], 'f_e0b020')
put(b, 'Traffic', name='StreetClutter')
PARK = parked()
for i in range(44):
    put(PARK[i % 3], 'Traffic', 45 + i * 1.15 + (i // 9) * 16, -33.9, .05, pi / 2 + R.uniform(-.12, .12))
# image 2 foreground
for x, y, r in ((57.2, -20.6, 2), (58, -20, 2.2), (60.5, -19, 2.1), (61.4, -18.2, 1.9), (63, -20.5, -1), (66, -19.5, -1.2), (67.5, -20.2, 2), (70, -18.8, 1.8)):
    stroller(R.randrange(10), x, y, .06, r)
put(CART, 'Market', 59.4, -34.9, .16, pi / 2 + pi)
seller(3, 59.4, -34.9, .16, pi / 2 + pi)
stroller(R.randrange(10), 58, -34.5, .16, 1.2)
# visitors before the red-walled hall: distance in front, sideways, turn
for k, d, s, r in ((9, 24, 1.3, 2.15), (1, 24.6, 2.2, 2.3), (8, 21.8, 3.7, 2.1), (4, 26.5, 5.6, 1.7), (MONK, 22.6, 5., .7)):
    human(k, WALK, 19 - .84 * d - .54 * s, 55.3 - .54 * d + .84 * s, .01, r)
if not WEB:      # and inside it, before the altar
    for k, d, s, r in ((9, 5.2, 1.5, 2.2), (1, 5., 2.3, 2.05), (MONK, 7.6, -2.5, -.2)):
        human(k, WALK, 19 + .84 * d - .54 * s, 55.3 + .54 * d + .84 * s, 1.71, r)
# terrace visitors
for x, y, r in ((-2.2, 17.8, 2.9), (-1.2, 17., 3.1), (-.3, 16.2, 3.3), (-15.5, 36, 0), (-13.8, 36.5, 0), (-9.5, 41, 3), (-11.5, 44, .3), (-12.5, 47, 3), (-10.8, 49, 2.8), (-16, 52, 1), (-14.5, 55, 2), (-20, 56, 0), (-10.8, 57, 3)):
    stroller(R.randrange(10), *terr(x, y), TZ, r + TA)
for x in (-11.9, -10.6):
    monk(*terr(x, 30.6 if x < -11 else 30.2), TZ, 2.9 + TA, 1.03)
for x, y, r in ((-7.2, 16.4, 2.4), (-6.3, 17.7, 2.5), (-5.5, 18.8, 2.4), (-4.2, 26.4, -1), (-3.6, 27.3, -1), (-11.4, 29.9, 1.6), (-11.1, 31.2, 1.6)):
    sitter(R.randrange(6), *terr(x, y), TZ, r + TA)
for x, y in ((-4, -4), (0, -4), (4, -4), (4, -.5), (-4, 0)):
    for s in (-1, 1):
        sitter(R.randrange(6), *terr(px + x + .85 * s, py + y + .1 * s), TZ + .3, TA + .15 - s * pi / 2)

# ---------- buildings ----------
WORDS = ('ร้านอาหาร', 'กาแฟ', 'นวดไทย', 'ข้าวซอย', 'โรงแรม', 'ผ้าไหม', 'ชาไทย', 'ตลาด')
SIGNS, WIDTH = {}, {}
for i, word in enumerate(WORDS):
    SIGNS[word], WIDTH[word] = thai_text(word, 'signred' if i % 3 == 2 else 'signtext')
BLADE = []
for i, m in enumerate(('teal', 'interior', 'signred')):      # projecting light boxes
    b = B()
    b.box(0, .55, 0, .16, .9, 2.2, 'signboard'); b.box(0, .55, .1, .2, .78, 2., m); b.tube([(0, 0, 1.8), (0, .2, 1.8)], .03, 'darkmetal', 5)
    BLADE.append(b.mesh(f'BladeSign{i}'))
x, k, FRONT = -96, 0, -50      # far enough back for the stalls before the shops
while x < 420:
    w = R.choice((7, 8, 9, 11))
    if abs(x + w / 2 + 15) > w / 2 + 5:
        fl = R.choice((2, 2, 3, 3, 4)) if x > 40 else R.choice((1, 2, 2, 3))
        o = put(shophouse(f'Shophouse{k}', w, fl, R.choice(('wallwhite', 'plaster', 'wall_cream', 'wall_grey', 'wood')), R.random() < .35), 'City', x + w / 2, FRONT); o.scale.x = min(1, (w + .26) / np.ptp([v.co.x for v in o.data.vertices]))      # eaves end at the neighbour's wall
        word = WORDS[k % len(WORDS)]
        z = 3.4 if fl > 1 else 2.95
        put(SIGNS[word], 'City', x + w / 2 + w * .1, FRONT + 7.3, z + .2, 0, min(1.15, w * .44 / WIDTH[word]))
        if fl > 1 and k % 2:
            put(BLADE[k % 3], 'City', x + w - .4, FRONT + 6.9, 4.4)
        k += 1
    x += w + .3
b = B()
CLEAR = [(-160, -62, 62), (168, -66, 24), (232, -64, 22), (-146, 74, 24), (290, 30, 26), (262, 172, 24), (112, -62, 8)]
HOUSES, fabric, spare = [], b, B()
for gx in range(-900, 1000, 19):
    for gy in range(-420, 720, 19):
        x, y = gx + R.uniform(-4, 4), gy + R.uniform(-4, 4)
        if X0 - 42 < x < X1 + 42 and -55 < y < Y1 + 28 or -56 < y < -6 or abs(x + 15) < 13 and y < 0 or abs(x - X0 + 28) < 14 and y < 460 or abs(x - X1 - 28) < 14 and y < 460:
            continue
        if height(x, y) > 0 or np.hypot(*(PLAN - (x, y)).T).min() < 14 or any(math.hypot(x - a, y - c) < r for a, c, r in CLEAR) or R.random() < .1:
            continue
        near = math.hypot(x + 95, y + 130)
        w, d = R.uniform(9, 16), R.uniform(9, 16)
        rot = R.choice((0, .06, -.05, .12))
        if near < 22 or (y < -70 and near < 26):
            continue
        fl = R.choice((2, 2, 3, 3, 4, 5, 6))
        if near < 150 and y < 0:
            fl = R.choice((1, 2, 2, 3))
        elif R.random() < .025 and near > 330:
            fl = R.randint(12, 26)
        b = spare if abs(x - 125) < 19 and 240 < y < 292 or fl > 11 and abs(x - 125) < 240 and 235 < y < 420 or np.hypot(*(RAIL - (x, y)).T).min() < 14 or soi(gx, gy) or gap(RIVER, x, y) < 42 else fabric      # leaves the foot of the serpent stair free, and the view from the temple
        h = fl * 3.25
        hw, hd = w / 2 + 1.1, d / 2 + 1.1      # a wide house stands in the middle of its plot, a small one may stray
        if gy == -59:      # right behind the shops
            d = min(d, 10); hd = d / 2 + 1.1; y = min(y, -57.2 - hd)
        else: y = gy + min(max(y - gy, hd - 9.4), 9.4 - hd) if hd < 9.4 else gy
        x = gx + min(max(x - gx, hw - 9.4), 9.4 - hw) if hw < 9.4 else gx
        if fl <= 2 and R.random() < .75:
            if near < 260:
                m, a, k = R.choice(LANNA), rot + R.choice((0, pi / 2)), min(1.04, R.uniform(.9, 1.15))
                if gy == -59: k *= .72; y = -57.2 - 7.7 * k
                else: y = gy
                put(m, 'City', gx, y, 0, a, k)
                continue
            b.push(x, y, 0, rot + R.choice((0, pi / 2)))
            b.box(0, 0, 0, w, d, h, 'win_city')
            q, e = w / 2 + 1, d / 2 + 1
            rm = R.choice(('roof_red', 'roof_brown', 'roof_grey'))
            b.face([(-q, -e, h - .4), (0, -e, h + 3), (0, e, h + 3), (-q, e, h - .4)][::-1], rm)
            b.face([(q, -e, h - .4), (q, e, h - .4), (0, e, h + 3), (0, -e, h + 3)], rm)
            for s in (-1, 1):
                b.face([(-w / 2, s * d / 2, h - .1), (w / 2, s * d / 2, h - .1), (0, s * d / 2, h + 2.7)], 'plaster')
            b.pop()
            continue
        b.push(x, y, 0, rot)
        o = rect(0, 0, w, d)
        off = R.random() * 20
        b.push(0, 0, 0)
        wall = R.choice(('win_city', 'win_city', 'win_city2')) if fl < 12 else R.choice(('win_city', 'win_blue'))
        b.loft([o, o], [0, h], OR.choice(('win_city3', 'win_city4', wall)) if fl < 12 else wall)
        b.pop()
        if near < 480 and gy != -59:      # shops look onto the lane
            for dx, dy, a, half, wide in ((1, 0, 0, w / 2, d), (-1, 0, pi, w / 2, d), (0, 1, pi / 2, d / 2, w), (0, -1, -pi / 2, d / 2, w)):
                if soi(gx + 19 * dx, gy + 19 * dy) and OR.random() < .7:
                    b.push(0, 0, 0, a); b.box(half + .03, 0, .12, .12, wide * .84, 2.7, 'shopfront')
                    b.face([(half + .05, -wide * .44, 3.1), (half + 1.15, -wide * .44, 2.72), (half + 1.15, wide * .44, 2.72), (half + .05, wide * .44, 3.1)], OR.choice(('f_2e6a4a', 'f_8a2c22', 'f_2c4a78', 'f_c08a2c', 'f_d8d2c0'))); b.pop()
        if fl > 11:      # high ones: bands every fourth floor, fins, a crown and a mast
            for f in range(4, fl, 4): b.box(0, 0, f * 3.25 - .2, w + .5, d + .5, .45, 'concrete')
            for k in range(5):
                for s in (-1, 1): b.box((k / 2 - 1) * w / 2, s * (d / 2 + .2), 0, .35, .5, h, 'wall_grey'); b.box(s * (w / 2 + .2), (k / 2 - 1) * d / 2, 0, .5, .35, h, 'wall_grey')
            b.box(0, 0, 0, w + 3, d + 3, 4.2, 'win_shop'); b.box(0, 0, 4.2, w + 3.6, d + 3.6, .4, 'concrete')
            b.box(0, 0, h, w * .7, d * .7, 4, 'win_blue'); b.box(0, 0, h + 4, w * .76, d * .76, .3, 'concrete'); b.tube([(w * .2, 0, h + 4), (w * .2, 0, h + 12)], [.15, .03], 'darkmetal', 6)
        wm = R.choice(('wallwhite', 'concrete', 'plaster', 'wall_cream', 'wall_grey', 'wall_grey'))
        b.box(0, 0, h, w + .4, d + .4, .25, 'concrete')
        far = WEB and near > 230
        for s in (-1, 1) if not far else ():
            b.box(s * (w / 2 + .1), 0, h, .2, d + .4, 1, wm); b.box(0, s * (d / 2 + .1), h, w + .4, .2, 1, wm)
        b.box(R.uniform(-2, 2), R.uniform(-2, 2), h + .25, 3.5, 3.5, 2.5, wm)
        for _ in range(0 if far else R.randint(1, 3)):
            tx, ty = R.uniform(-.35, .35) * w, R.uniform(-.35, .35) * d
            b.lathe([(.65, h + .9), (.65, h + 2.1), (.1, h + 2.35)], R.choice(('stone', 'darkmetal', 'c_3a6a9a')), tx, ty, 10)
            b.box(tx, ty, h + .25, 1.1, 1.1, .65, 'concrete')
        if near < (170 if WEB else 480) and fl < 12:
            side = R.choice((-1, 1))
            for f in range(1, fl):
                b.box(0, 0, f * 3.25 - .15, w + .3, d + .3, .22, wm)
                if d > 11:
                    b.box(0, side * (d / 2 + .7), f * 3.25 - .1, w * .8, 1.4, .16, wm); b.box(0, side * (d / 2 + 1.38), f * 3.25, w * .8, .08, .95, R.choice((wm, 'glass', 'darkmetal')))
                if R.random() < .5:
                    b.box(R.uniform(-.4, .4) * w, -side * (d / 2 + .3), f * 3.25 + 1.8, .9, .45, .65, 'stone')
        if R.random() < .3:
            b.box(R.uniform(-2, 2), -d * .25, h + 1, w * .5, 2.5, .1, 'solar')
        b.pop()
        if near < 420 and R.random() < .5:
            put(R.choice(TREES[:3]), 'Trees', x + 9.5, y + 9.5, 0, R.random() * 6, R.uniform(.6, 1.1))
put(fabric, 'City', name='CityFabric')
for o in list(bpy.data.collections['City'].objects):      # shops and houses under the monorail
    if o.name.startswith(('LannaHouse', 'Shophouse', 'Sign_', 'BladeSign')) and (np.hypot(*(RAIL - o.location.xy).T).min() < 12 or o.name.startswith('Lanna') and (soi(*o.location.xy) or gap(RIVER, *o.location.xy) < 42)): bpy.data.objects.remove(o)
b = B()                    # far tree belts between buildings
for _ in range(1500):
    x, y = R.uniform(-800, 900), R.uniform(260, 760)
    if height(x, y) < 1:
        (spare if abs(x - 125) < 24 and y < 300 or math.hypot(x - 24, y - 262) < 32 or soi(x, y) or gap(RIVER, x, y) < 38 else b).clump(x, y, 4.5, 5, 34, 1.7, .8)
put(b, 'Trees', name='CityTrees')

# ---------- districts round the old town: lanes, gardens, the river and the rice fields ----------
def yard_ok(x, y, pad=0):
    """Is this plot of the city's grid free of the old town, the streets, the hills and the river?"""
    return not (X0 - 42 < x < X1 + 42 and -64 < y < Y1 + 28 or -64 < y < -12 or abs(x + 15) < 13 + pad and y < 0 or min(abs(x - X0 + 28), abs(x - X1 - 28)) < 14 + pad and y < 460) \
        and max(height(x + a, y + c) for a in (-9, 9) for c in (-9, 9)) <= -.1 and gap(RIVER, x, y) > 40 and all(math.hypot(x - a, y - c) > r for a, c, r in CLEAR[:6])


def quad(b, x, y, w, d, z, mat): b.face([(x - w / 2, y - d / 2, z), (x + w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z), (x - w / 2, y + d / 2, z)], mat)


green, walls, posts, lines = B(), B(), B(), {}
CARS_P = []
for i in (0, 1, 3):
    CARS_P.append(CARS[i].copy()); CARS_P[-1].name = f'ParkedCar{i}'
spots = []
for gx in range(-900, 1000, 19):
    for gy in range(-420, 720, 19):
        if not yard_ok(gx, gy): continue
        k, near = soi(gx, gy), math.hypot(gx - 60, gy - 20)
        if k:
            if k != 2: quad(green, gx, gy, 5.4, 19, .036, 'concrete')
            if k != 1: quad(green, gx, gy, 19, 5.4, .036, 'concrete')
            if k == 3: continue
            for s_ in (-1, 1): quad(green, *((gx + s_ * 5.6, gy, 5.8, 19) if k == 1 else (gx, gy + s_ * 5.6, 19, 5.8)), .03, 'grass')
            side = lambda u, v: (gx + u, gy + v) if k == 1 else (gx + v, gy + u)
            if near < 620:
                if (gy if k == 1 else gx) // 19 % 2: lines.setdefault((k, gx if k == 1 else gy), []).append((gy if k == 1 else gx))
                if OR.random() < .22: put(OR.choice(CARS_P), 'City', *side(-4.1, OR.uniform(-4, 4)), .03, (pi / 2 if k == 1 else 0) + OR.choice((0, pi)))
            if OR.random() < .55: spots.append(side(-7.4, OR.uniform(-6, 6)))
            if OR.random() < .55: spots.append(side(7.6, OR.uniform(-6, 6)))
            continue
        if OR.random() < .62: quad(green, gx + OR.uniform(-.4, .4), gy + OR.uniform(-.4, .4), 18.8, 18.8, .024, 'grass')
        if near < 420 and OR.random() < .4:      # garden walls with a gap for the gate
            m = OR.choice(('wallwhite', 'wall_cream', 'brick', 'wall_grey')); g = OR.uniform(-4, 4)
            for s_ in (-1, 1): walls.box(gx + s_ * 9.35, gy, 0, .16, 18.8, 1.1, m)
            walls.box(gx, gy + 9.35, 0, 18.6, .16, 1.1, m); walls.box(gx + (g - 1.8 - 9.3) / 2, gy - 9.35, 0, g - 1.8 + 9.3, .16, 1.1, m); walls.box(gx + (g + 1.8 + 9.3) / 2, gy - 9.35, 0, 9.3 - g - 1.8, .16, 1.1, m)
        if near < 900 and OR.random() < .30: spots.append((gx + OR.choice((-8, 8)), gy + OR.choice((-8, 8))))
for (k, c), q in lines.items():      # power lines along the lanes
    at = lambda u, v: (c + 4.4 + v, u) if k == 1 else (u, c + 4.4 + v)
    for u in q:
        posts.tube([(*at(u, 0), 0), (*at(u, 0), 8.6)], [.15, .11], 'concrete', 6); posts.box(*at(u, 0), 8.1, *((1.7, .1) if k == 1 else (.1, 1.7)), .1, 'concrete')
        if (u // 38) % 2: posts.tube([(*at(u, 0), 6.6), (*at(u, -.9), 7.1), (*at(u, -1.7), 7.1)], .035, 'darkmetal', 4); posts.box(*at(u, -1.8), 7.02, .3, .3, .08, 'warm')
    for u, v in zip(q, q[1:]):
        if v - u > 40: continue
        for w_, z_, sag in ((-.75, 8.25, .5), (0, 8.25, .7), (.75, 8.25, .55), (.12, 6.4, .9)): posts.tube([(*at(u + (v - u) * t_, w_), z_ - sag * 4 * t_ * (1 - t_)) for t_ in np.linspace(0, 1, 6)], .018 if z_ > 7 else .032, 'c_0c0c0e', 3)
for x0, x1, y0, y1 in ((-150, -121.5, -250, 450), (246.5, 275, -250, 450), (-37, 7, -436, -64), (-550, -121.5, -64, -12), (246.5, 950, -64, -12), (-225, -121.5, -128, -64), (-960, 1040, -480, -428)):
    quad(green, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, .012, 'grass')      # verges of the main roads and the edge of the fields; the roads lie higher
put(green, 'City', name='SoiGround'); put(walls, 'City', name='SoiWalls'); put(posts, 'City', name='SoiPoles')
for x, y in spots: put(PALM if OR.random() < .1 else OR.choice(WOOD), 'Trees', x, y, 0, OR.random() * 6, OR.uniform(.5, .85), name='Tree_Yard')

# the river, between grassy banks, with a bridge for the main road
t = np.gradient(RIVER, axis=0); q = np.c_[-t[:, 1], t[:, 0]] / np.linalg.norm(t, axis=1)[:, None]
b = B()
wet = height(*RIVER.T) < -.2
P, Q = RIVER[wet], q[wet]
b.grid([[(*(p + n * u), .07) for u in np.linspace(-23, 23, 5)] for p, n in zip(P, Q)][::-1], 'water', smooth=False)
for s_ in (-1, 1): b.grid([[(*(p + n * u * s_), max(0, v) if abs(p[1] + 29) > 16 else min(v, .05)) for u, v in ((22.4, -.1), (23.6, .75), (28, .85), (34, .0))] for p, n in zip(P, Q)][::-s_], 'grass')
put(b, 'City', name='River')
b = B(); b.box(620, -29, .02, 66, 11, .09, 'road')
for y in (-20.9, -41.8):
    b.box(620, y, 0, 66, .5, 1.05, 'wallwhite'); b.box(620, y, 1.05, 66.6, .8, .14, 'stone')
    for i in range(7): b.box(590 + i * 10, y, 0, .9, .9, 1.7, 'stone'); b.lathe([(.12, 1.7), (.07, 4.4)], 'darkmetal', 590 + i * 10, y, 8); b.ball(590 + i * 10, y, 4.6, .26, .26, .3, 'warm', 10, 6)
put(b, 'City', name='RiverBridge')
MOOR = BOAT.copy(); MOOR.name = 'MooredBoat'
for i in range(9):
    j = OR.randrange(len(P)); put(MOOR, 'City', *(P[j] + Q[j] * OR.choice((-19, 19, OR.uniform(-9, 9)))), -.03, math.atan2(*t[wet][j][::-1]) + OR.choice((0, pi)))
for p, n in zip(P[::2], Q[::2]):
    for s_ in (-1, 1):
        if OR.random() < .75 and abs(p[1] + 29) > 24 and gap(RAIL, *p) > 40: put(PALM if OR.random() < .2 else OR.choice(WOOD), 'Trees', *(p + n * s_ * OR.uniform(26, 33)), .3, OR.random() * 6, OR.uniform(.7, 1.1), name='Tree_Farm')

# rice fields and hamlets beyond the last houses
def hut():
    b = B()
    for x in (-1.6, 1.6):
        for y in (-1.3, 1.3): b.tube([(x, y, -.1), (x, y, 3)], .07, 'bark', 6)
    b.box(0, 0, .8, 3.6, 3, .12, 'wood')
    for s_ in (-1, 1): b.grid([[(x, s_ * y, z) for x in (-2.4, 0, 2.4)] for y, z in ((0, 4.1), (1.1, 3.35), (2.2, 2.75))], 'c_8a7444', smooth=False)
    b.tube([(-1.7, 1.2, 0), (-1.7, 2., -.0), (-1.7, 1.5, .85)], .04, 'bark', 4)
    return b.mesh('FieldHut')


def haystack():
    b = B(); b.lathe([(1.5, 0), (1.75, .7), (1.6, 1.5), (1.05, 2.4), (.35, 3), (.05, 3.2)], 'ricegold', n=16); b.tube([(0, 0, 2.6), (0, 0, 3.8)], .05, 'bark', 5); return b.mesh('Haystack')


def buffalo():
    """Grazing water buffalo, head towards -x."""
    b, c = B(), 'c_2e2a29'
    b.hull(smooth_secs([(-1.15, .22, .78, 1.28), (-.85, .36, .62, 1.42), (-.3, .44, .52, 1.46), (.35, .46, .5, 1.42), (.85, .40, .58, 1.44), (1.12, .2, .78, 1.3)]), c, 2.4)
    b.tube([(-1., 0, 1.12), (-1.4, 0, .98), (-1.72, 0, .66)], [.24, .19, .15], c, 12); b.ball(-1.84, 0, .48, .16, .14, .24, c, 12, 8); b.ball(-1.93, 0, .30, .11, .12, .08, 'c_4a4442', 10, 6)
    for s_ in (-1, 1):
        b.tube([(-1.68, s_ * .10, .74), (-1.6, s_ * .42, .80), (-1.38, s_ * .66, .92), (-1.12, s_ * .60, 1.06)], [.06, .055, .035, .01], 'c_55504a', 7)
        b.ball(-1.62, s_ * .25, .66, .05, .15, .07, c, 8, 5)
        for x in (-.75, .8): b.tube([(x, s_ * .26, .8), (x + .04, s_ * .27, .42), (x, s_ * .26, .0)], [.14, .085, .08], c, 8)
    b.tube([(1.1, 0, 1.25), (1.24, 0, .95), (1.2, 0, .5)], [.04, .03, .05], c, 5)
    return b.mesh('Buffalo')


HUT, HAY, COW = hut(), haystack(), buffalo()
HAMLET = [(-230, -520), (210, -500), (440, -720), (-520, -640), (60, -860), (860, -560), (-760, -470)]
WAT = (330, -545)
b = B()
def dry(x, y, pad=0): return height(x, y) <= -.2 and gap(RIVER, x, y) > 38 + pad and abs(x + 15) > 6 + pad and not (-925 < x < 1000 and y > -436) and not abs(y + 29) < 18
node = {}
def corner(i, j):
    if (i, j) not in node: node[i, j] = (i * 46 + OR.uniform(-6, 6), j * 31 + OR.uniform(-4, 4))
    return np.array(node[i, j])
for i in range(-34, 38):
    for j in range(-48, 22):
        c = [corner(*q) for q in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
        if not all(dry(*p) for p in c): continue
        mid = sum(c) / 4; town = min(math.hypot(mid[0] - x, mid[1] - y) for x, y in HAMLET + [WAT]) < 48; k = OR.random()
        b.face([(*p, .02) for p in c], 'grass')
        if town: continue
        o = np.array([p + (mid - p) / np.linalg.norm(mid - p) * 1.1 for p in c])
        if k < .74: m, h = ('rice', OR.uniform(.3, .5)) if k < .50 else ('ricegold', OR.uniform(.6, .8)); b.loft([o, o], [.02, h], m, m)
        elif k < .86: b.face([(*p, .07) for p in o], 'water')
        elif abs(mid[1]) < 900:
            if k < .90: put(HAY, 'City', *mid, 0, k * 60, OR.uniform(.8, 1.2))
            elif k < .93: put(HUT, 'City', *mid, 0, k * 60)
            else:
                for c_ in range(OR.randint(1, 4)): put(COW, 'City', *(mid + (c_ * 7 - 10.5 + OR.uniform(-1, 1), OR.uniform(-7, 7))), 0, OR.random() * 6, OR.uniform(.9, 1.1))
        if OR.random() < .20 and abs(mid[1]) < 1150: put(PALM if OR.random() < .45 else OR.choice(WOOD), 'Trees', *c[0], 0, OR.random() * 6, OR.uniform(.7, 1.15), name='Tree_Farm')
b.box(-15, -930, 0, 7, 1140, .042, 'road')
put(b, 'City', name='Fields')
for cx, cy in HAMLET:
    n = 0
    for a in range(9):
        t_, d_ = a * 2.4 + cx, 13 * math.sqrt(a + .3); x, y = cx + d_ * math.cos(t_), cy + d_ * math.sin(t_)
        if a % 4 == 3 or not dry(x, y, 8): put(OR.choice(WOOD), 'Trees', x, y, 0, t_, OR.uniform(.8, 1.1), name='Tree_Farm'); continue
        if all(math.hypot(x - u, y - v) > 16.5 for u, v in node.get((cx, cy), ())): put(LANNA[a % 3], 'City', x, y, 0, OR.choice((0, pi / 2)) + OR.uniform(-.1, .1), .8, name='LannaHouse_Farm'); node.setdefault((cx, cy), []).append((x, y))
    for a in range(12): t_ = a * .52 + cx; put(PALM if a % 3 == 0 else OR.choice(WOOD), 'Trees', cx + 45 * math.cos(t_), cy + 45 * math.sin(t_), 0, t_, OR.uniform(.7, 1.1), name='Tree_Farm')
put(V_red, 'City', WAT[0], WAT[1], 0, 0, .9, name='Viharn_Farm'); put(C_small, 'City', WAT[0] + 22, WAT[1] + 18, 0, name='Chedi_Farm'); put(SALA, 'City', WAT[0] - 20, WAT[1] + 2, name='Sala_Farm')
for a in range(14): t_ = a * .449; put(PALM if a % 2 else OR.choice(WOOD), 'Trees', WAT[0] + 44 * math.cos(t_), WAT[1] + 10 + 44 * math.sin(t_), 0, t_, 1, name='Tree_Farm')
b = B()      # hills close the plain in the south
X, Y = np.meshgrid(np.linspace(-3000, 3000, 73), np.linspace(-2950, -1750, 15))
Z = (95 + 60 * np.sin(X * .0031 + 1) + 38 * np.sin(X * .0083 + Y * .004) + 16 * np.sin(X * .021 - Y * .013)) * np.exp(-((Y + 2380) / 330) ** 2) * (1 + .18 * np.sin(X * .043 + Y * .031)) - 5
b.grid(np.stack([X, Y, Z], 2), 'forest'); put(b, 'Terrain', name='MountainsSouth')

# ---------- lanterns ----------
LAN = {k: lantern('Lantern_' + k, 'lan_' + k) for k in ('amber', 'gold', 'pink', 'teal')}
TRAIL = {k: trail('sparkteal' if k == 'teal' else 'spark') for k in ('gold', 'teal')}
def lan(p, size, kind, sparks=False):
    put(LAN[kind], 'Lanterns', p.x, p.y, p.z, R.random(), size)
    if sparks:
        put(TRAIL['teal' if kind == 'teal' else 'gold'], 'Lanterns', p.x, p.y, p.z, R.random() * 6, size)
# hero lanterns: pixel positions read off the three reference images (cam, x, y-bottom, height px, kind)
HERO = [(0, 1456, 272, 112, 'pink'), (0, 1564, 125, 56, 'teal'), (0, 1335, 175, 48, 'pink'), (0, 1035, 306, 66, 'pink'), (0, 787, 473, 47, 'gold'), (0, 863, 492, 40, 'teal'),
        (0, 1195, 517, 40, 'teal'), (0, 1587, 385, 43, 'teal'), (0, 1540, 315, 40, 'pink'), (0, 319, 731, 53, 'gold'), (0, 68, 542, 40, 'gold'), (0, 537, 582, 30, 'pink'),
        (0, 697, 470, 28, 'gold'), (0, 1031, 485, 30, 'pink'), (0, 1816, 278, 28, 'teal'), (0, 126, 560, 26, 'pink'), (0, 437, 543, 26, 'gold'), (0, 970, 231, 26, 'amber'),
        (1, 829, 260, 88, 'gold'), (1, 660, 207, 58, 'gold'), (1, 277, 168, 56, 'gold'), (1, 225, 93, 56, 'teal'), (1, 714, 55, 55, 'gold'), (1, 916, 120, 44, 'amber'),
        (1, 474, 230, 44, 'gold'), (1, 1007, 178, 40, 'amber'), (1, 377, 213, 40, 'gold'), (1, 684, 321, 42, 'gold'), (1, 561, 288, 38, 'gold'), (1, 569, 373, 36, 'gold'),
        (1, 988, 470, 34, 'gold'), (1, 379, 52, 35, 'gold'), (1, 780, 124, 34, 'teal'),
        (2, 1341, 192, 110, 'teal'), (2, 1836, 320, 102, 'gold'), (2, 931, 148, 58, 'amber'), (2, 1072, 305, 44, 'teal'), (2, 1004, 236, 30, 'gold'), (2, 1185, 270, 30, 'amber'),
        (2, 644, 122, 37, 'gold'), (2, 995, 521, 30, 'gold'), (2, 1467, 237, 27, 'amber'), (2, 1184, 73, 28, 'amber'), (2, 1508, 80, 26, 'amber'), (2, 898, 361, 26, 'amber'), (2, 758, 142, 26, 'teal')]
for c, x, y, hp, kind in HERO:
    size = R.uniform(1.0, 1.5) if c != 1 else R.uniform(.7, 1)
    d = size * 2.4 * CAM[c].data.lens / 36 * 2000 / hp
    lan(ray(c, x, y, d), size, kind, hp > 38 and c != 1)
for i in range(330):
    lan(Vector((R.uniform(-160, 420), R.uniform(30, 460), 28 + 150 * R.random() ** 1.2)), R.uniform(.9, 1.7), R.choices(('amber', 'gold', 'pink', 'teal'), (5, 5, 3, 1))[0])

# ---------- aircraft ----------
D, FL_ = drone(), flyer()
for c, x, y, wpx, yaw, me in ((0, 240, 175, 125, .5, D), (0, 1625, 187, 90, 2.7, D), (0, 775, 197, 55, .3, D), (0, 588, 210, 42, .2, D), (0, 403, 311, 62, pi - .3, FL_), (0, 815, 331, 66, pi - .2, FL_),
                              (0, 1832, 383, 52, .3, FL_), (0, 1740, 443, 40, .2, FL_), (0, 341, 470, 40, pi, FL_), (0, 297, 666, 60, .1, FL_), (0, 1560, 410, 45, .4, FL_),
                              (1, 1606, 145, 150, .6, D), (1, 1610, 428, 105, .9, D), (1, 185, 335, 90, -.4, D),
                              (2, 1340, 520, 190, pi - .5, D), (2, 775, 498, 95, pi - .2, FL_), (2, 1875, 503, 70, .3, FL_), (2, 1168, 432, 36, .3, FL_), (2, 838, 322, 24, .3, D)):
    d = 7 * CAM[c].data.lens / 36 * 2000 / wpx
    put(me, 'Aircraft', *ray(c, x, y, d), CAM[c].rotation_euler.z + yaw)

for c in ('Traffic', 'Boats'):
    for o in list(bpy.data.collections[c].objects):
        if o.data.name in RIDERS: crew(o)

# ---------- nothing grows through anything else ----------
bpy.context.view_layer.update(); room = Room(); trees = [o for o in bpy.data.collections['Trees'].objects if o.name.startswith(('Tree_', 'Palm'))]
for c in ('City', 'OldTown', 'Market', 'Towers', 'Transit', 'Terrace', 'HillTemple'):
    for o in bpy.data.collections[c].objects:
        if o.type == 'MESH' and not o.name.startswith(('LightStrings', 'Tree_', 'Goods')): room.add(o, .5)
street, garden = [o for o in trees if -24 < o.location.y < 0], [o for o in trees if X0 + 6 < o.location.x < X1 - 6 and o.location.y > 6]
rest = [o for o in trees if o not in street and o not in garden]
print('TREES street:', room.settle(street, (1, 1.2, 1.4, 1.6, 1.8, .8), allow=0), '| garden:', room.settle(garden, (1, .85), (3, 6, 10, 15, 21, 28, 36, 45), lambda x, y: X0 + 7 < x < X1 - 7 and 7 < y < Y1 - 7 and free(x, y, 1), allow=0),
      '| outside:', room.settle(rest, (1, .8), (2, 4, 6), lambda x, y: abs(x - X0 + 28) > 16 and abs(x - X1 - 28) > 16 and not -60 < y < 0, allow=0))

# ================= browser export =================
if WEB:
    import json
    out = os.path.join(HERE, 'web', 'assets')
    os.makedirs(out, exist_ok=True)
    skip = ('Car', 'TukTuk', 'Songthaew', 'Tram', 'Scooter', 'MonorailTrain', 'Boat')
    cols = ('Terrain', 'OldTown', 'Towers', 'Transit', 'HillTemple', 'Terrace', 'Trees', 'Market', 'City', 'Traffic')
    static = [o for c in cols for o in bpy.data.collections[c].objects if not o.data.name.startswith(skip)]
    movers = {**{m.name: m for m in GOODS + [display(i, True) for i in range(8)]}, **{f'Car{i}': m for i, m in enumerate(CARS)}, 'TukTuk': TUK, 'Songthaew': RED, 'Tram': TRAM, 'ScooterA': SCOOT, 'ScooterB': SCOOT2,
              'Boat': BOAT, 'AirTaxi': drone('AirTaxiBody', False), 'Rotor': rotor(), 'HoverCar': FL_, **{f'TrainCar{i}': train(i) for i in range(3)}, **{f'Lantern_{k}': m for k, m in LAN.items()}}
    turn = {}
    for k in [k for k, m in movers.items() if m.name in HUBS and m.name.startswith(('Car', 'TukTuk', 'Songthaew', 'Tram', 'Scooter'))]:
        movers[k], turn[k] = unwheel(movers[k])
    movers.update({m.name: m for m in ROLL.values()})
    movers = [put(m, 'Movers', name='M_' + k) for k, m in movers.items()]
    def export(objs, name):
        for o in S.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        export_web(os.path.join(out, name))
        print('WEB', name, len(objs), 'objects', sum(len(o.data.polygons) for o in objs), 'faces drawn', os.path.getsize(os.path.join(out, name)) // 10 ** 6, 'MB')
    big = [bpy.data.collections[c] for c in ('Towers', 'Terrace', 'HillTemple', 'Trees')]
    export([o for o in static if o.users_collection[0] not in big], 'city.glb')
    export([o for o in static if o.users_collection[0] in big], 'towers.glb')
    export(movers, 'movers.glb')
    v = lambda p: [round(float(p[0]), 2), round(float(p[2]), 2), round(-float(p[1]), 2)]     # Blender z-up -> three.js y-up
    lane = lambda pts: [v((*terr(x, y), TZ)) for x, y in pts]
    json.dump(dict(cast=[[*v(p[:3]), round(p[3] % (2 * pi), 2), *p[4:]] for p in CAST], riders={n: [[*v(p[:3]), *p[3:]] for p in q] for n, q in RIDERS.items()}, wheels={k: [[*v(at), m.name] for at, m in q] for k, q in turn.items()}, rail=[v((x, y, z + .1)) for (x, y), z in zip(RAIL, np.full(len(RAIL), 12.5))], lights=[[*v(p), round(w), *c] for p, w, c, _ in LIGHTS],
                   terrace=lane([(3, 8), (0, 14), (-3.5, 21), (-7.2, 27.5), (-9.6, 31), (-9.8, 37), (-12.5, 45), (-15.6, 49), (-16, 56), (-19, 58)]),
                   temples=[[*v((x, y, z)), round(r, 3), round(cx, 2), round(-cy, 2), round(hw, 2), round(hl, 2), round(h, 2)] for x, y, z, r, cx, cy, hw, hl, h in TEMPLES], terraceSpawn=v((*terr(1.5, 5), TZ)), ring=[v((*p, .08)) for p in RING], stair=dict(steps=round((float(height(125, 440)) + .8) / .2), half=STAIR[0], path=[v((125, 440 - STAIR[2] - 11, .18)), v((125, 440 - STAIR[2], .1)), v((125, 440 - STAIR[1], float(height(125, 440)) + .8)), v((125, 440 - STAIR[1] + 9, float(height(125, 440)) + .8))]), hill=v((125, 440, float(height(125, 440)))), falls=[v(p) for p in FALLS]), open(os.path.join(out, 'scene.json'), 'w'))
    json.dump({f: os.path.getsize(os.path.join(out, f)) for f in ('city.glb', 'towers.glb', 'movers.glb', 'scene.json', 'folk.glb')}, open(os.path.join(out, 'sizes.json'), 'w'))
    sys.exit(0)

# ================= lighting =================
for i, (p, w, c, r) in enumerate(LIGHTS):
    l = bpy.data.lights.new(f'Glow{i}', 'POINT')
    l.energy, l.color, l.shadow_soft_size = w, c, r
    o = bpy.data.objects.new(f'Glow{i}', l)
    o.location = p
    collection('Lights').objects.link(o)
l = bpy.data.lights.new('Afterglow', 'SUN')
l.energy, l.color, l.angle = .9, (.78, .66, .95), math.radians(40)
o = bpy.data.objects.new('Afterglow', l)
o.rotation_euler = (math.radians(52), 0, math.radians(-50))
collection('Lights').objects.link(o)

w = bpy.data.worlds.new('Dusk')
S.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
N, K = nt.nodes.new, nt.links.new
def math_(op, a, b_):
    n = N('ShaderNodeMath'); n.operation = op
    for s, v in zip(n.inputs, (a, b_)):
        if isinstance(v, (int, float)): s.default_value = v
        else: K(v, s)
    return n.outputs[0]
def ramp(fac, stops):
    n = N('ShaderNodeValToRGB'); e = n.color_ramp.elements
    while len(e) < len(stops): e.new(.5)
    for q, (p, c) in zip(e, stops): q.position, q.color = p, (*c, 1)
    K(fac, n.inputs[0]); return n.outputs[0]
def mix(f, a, b_):
    n = N('ShaderNodeMix'); n.data_type = 'RGBA'
    K(f, n.inputs[0]); K(a, n.inputs[6]); K(b_, n.inputs[7]); return n.outputs[2]
xyz = N('ShaderNodeSeparateXYZ'); tc = N('ShaderNodeTexCoord'); K(tc.outputs['Generated'], xyz.inputs[0])
X, Y, Z = xyz.outputs
west = ramp(Z, ((0, (.95, .42, .20)), (.07, (.80, .42, .34)), (.2, (.36, .26, .42)), (.5, (.07, .09, .24)), (1, (.03, .05, .15))))
east = ramp(Z, ((0, (.30, .22, .34)), (.08, (.20, .19, .36)), (.25, (.08, .11, .27)), (.6, (.03, .05, .16)), (1, (.02, .035, .11))))
side = math_('ADD', math_('MULTIPLY', X, -.75), math_('MULTIPLY', Y, .6))
sky = mix(ramp(side, ((0, (0, 0, 0)), (.75, (1, 1, 1)))), east, west)
den = math_('ADD', math_('MAXIMUM', Z, 0), .16)
cv = N('ShaderNodeCombineXYZ'); K(math_('DIVIDE', X, den), cv.inputs[0]); K(math_('DIVIDE', Y, den), cv.inputs[1])
nz = N('ShaderNodeTexNoise'); K(cv.outputs[0], nz.inputs['Vector'])
nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value, nz.inputs['Roughness'].default_value = .62, 11, .60
nz.inputs['Distortion'].default_value = .55
cl = ramp(nz.outputs[0], ((.44, (0, 0, 0)), (.60, (.92, .92, .92))))
cloud = ramp(Z, ((0, (.60, .32, .30)), (.12, (.27, .17, .25)), (.3, (.105, .085, .165)), (.6, (.045, .05, .11))))
bg = N('ShaderNodeBackground'); K(mix(cl, sky, cloud), bg.inputs[0]); lp = N('ShaderNodeLightPath'); K(math_('SUBTRACT', 2.6, math_('MULTIPLY', lp.outputs['Is Camera Ray'], 1.65)), bg.inputs[1])   # sky lights the scene harder than it looks
out = N('ShaderNodeOutputWorld'); K(bg.outputs[0], out.inputs[0])

# ================= animation, frames 1-250 =================
S.frame_start, S.frame_end = 1, 250
def keys(o, poses):
    """poses: (frame, location, z rotation); linear so loops of traffic keep a steady speed."""
    for f, p, a in poses:
        o.location, o.rotation_euler.z = p, a
        o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_euler', index=2, frame=f)
    for fc in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    o.location, o.rotation_euler.z = poses[0][1], poses[0][2]
bodies, spin = {}, {}
def roll(o, dist):
    """Give a driving vehicle wheels of their own that turn by the distance it covers."""
    if o.data.name not in bodies: bodies[o.data.name] = unwheel(o.data)
    o.data, hubs = bodies[o.data.name]
    for at, m in hubs:
        w = put(m, 'Traffic', *at); w.parent = o
        if m.name in spin:
            a = w.animation_data_create(); a.action = spin[m.name]; a.action_slot = spin[m.name].slots[0]; continue
        for f, t in ((1, 0), (250, -dist / at[2])):      # it drives towards its own -x
            w.rotation_euler.y = t; w.keyframe_insert('rotation_euler', index=1, frame=f)
        spin[m.name] = w.animation_data.action; w.rotation_euler.y = 0
        for k in spin[m.name].layers[0].strips[0].channelbags[0].fcurves[0].keyframe_points: k.interpolation = 'LINEAR'
RAILS = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(RAIL, axis=0), axis=1))])
for c, dist in (('Traffic', 75), ('Aircraft', 60), ('Boats', 14), ('Lanterns', 0), ('Transit', 0)):
    for o in list(bpy.data.collections[c].objects):
        n, p, a = o.data.name, o.location.copy(), o.rotation_euler.z
        if c == 'Lanterns':
            keys(o, [(1, p, a), (250, p + Vector((1.5, .8, 7)), a + .8)])
        elif n == 'MonorailTrain':
            s0 = RAILS[np.hypot(*(RAIL - (p.x, p.y)).T).argmin()]
            at = lambda s: np.array([np.interp(s, RAILS, RAIL[:, 0]), np.interp(s, RAILS, RAIL[:, 1])])
            seq = []
            for f in range(1, 251, 12):
                s = s0 + (f - 1) / 24 * 11
                q, d = at(s), at(s + 8) - at(s - 8)
                seq.append((f, Vector((q[0], q[1], p.z)), math.atan2(d[1], d[0])))
            keys(o, seq)
        elif c != 'Transit' and n.startswith(('Car', 'TukTuk', 'Songthaew', 'Tram', 'Scooter', 'AirTaxi', 'HoverCar', 'Boat')):
            keys(o, [(1, p, a), (250, p - Vector((math.cos(a), math.sin(a), 0)) * dist, a)])
            if c == 'Traffic': roll(o, dist)

# ================= render setup =================
S.render.engine = 'CYCLES'
S.cycles.samples, S.cycles.use_denoising = 160, True
S.cycles.max_bounces, S.cycles.transparent_max_bounces = 6, 48
S.cycles.sample_clamp_indirect = 4
S.render.resolution_x, S.render.resolution_y = 1920, 1080
S.view_settings.view_transform = 'AgX'
S.view_settings.look = 'AgX - Medium High Contrast'
S.view_settings.exposure = .8
ng = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
S.compositing_node_group = ng
rl, gl, go = (ng.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput'))
gl.inputs['Type'].default_value = 'Bloom'
gl.inputs['Threshold'].default_value, gl.inputs['Strength'].default_value, gl.inputs['Size'].default_value = 1.2, .35, .45
S.view_layers[0].use_pass_mist = True
w.mist_settings.start, w.mist_settings.depth, w.mist_settings.falloff = 90, 2300, 'LINEAR'
def cm(op, a, v):
    n = ng.nodes.new('ShaderNodeMath'); n.operation = op; ng.links.new(a, n.inputs[0]); n.inputs[1].default_value = v
    return n.outputs[0]
mist = rl.outputs['Mist']
isgeo = cm('LESS_THAN', mist, .9995)      # leave the sky alone
amt = ng.nodes.new('ShaderNodeMath'); amt.operation = 'MULTIPLY'
ng.links.new(cm('MULTIPLY', cm('POWER', mist, .75), .62), amt.inputs[0]); ng.links.new(isgeo, amt.inputs[1])
hz = ng.nodes.new('ShaderNodeMix'); hz.data_type = 'RGBA'
ng.links.new(amt.outputs[0], hz.inputs[0]); ng.links.new(rl.outputs['Image'], hz.inputs[6]); hz.inputs[7].default_value = (.23, .20, .30, 1)
ng.links.new(hz.outputs[2], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], go.inputs[0])

# ================= self-check, save, export =================
for me in bpy.data.meshes:
    assert len(me.polygons) and all(math.isfinite(v) for v in me.vertices[0].co), me.name
    assert not me.validate(), f'invalid geometry in {me.name}'
assert len(ROLL) == 6 and all(w.parent and w.animation_data.action_slot for w in bpy.data.collections['Traffic'].objects if w.data.name.startswith('Wheel'))
assert len(bpy.data.collections['Lanterns'].objects) > 300 and len(CAM) == 3
print('OBJECTS', len(S.objects), 'UNIQUE FACES', sum(len(m.polygons) for m in bpy.data.meshes), 'LIGHTS', len(LIGHTS))
if '--glb' in sys.argv:      # before enhance: glTF cannot carry the extra shading
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE, 'chiang_mai_future_v4.glb'), export_lights=False, export_cameras=True, export_apply=False, export_animations=False)
enhance_for_render()
def ground_mist():
    """Real mist for the renders: lies in the low ground in banks and thins out upwards. The browser draws its own in the shaders."""
    m = bpy.data.materials.new('mist'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N, K = nt.nodes.new, nt.links.new
    geo, sep, nz, sc, out = N('ShaderNodeNewGeometry'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeTexNoise'), N('ShaderNodeVolumeScatter'), N('ShaderNodeOutputMaterial')
    def f(op, a, b_, c=None):
        n = N('ShaderNodeMath'); n.operation = op
        for s, v in zip(n.inputs, (a, b_, c)):
            if isinstance(v, (int, float)): s.default_value = v
            elif v is not None: K(v, s)
        return n.outputs[0]
    K(geo.outputs['Position'], sep.inputs[0]); K(geo.outputs['Position'], nz.inputs['Vector']); nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = .018, 2
    bank = f('MAXIMUM', f('MULTIPLY_ADD', nz.outputs[0], 3.2, -.95), .12)
    gain = N('ShaderNodeValue'); gain.name = 'Strength'; gain.outputs[0].default_value = 1
    K(f('MULTIPLY', f('MULTIPLY', f('EXPONENT', f('MULTIPLY', sep.outputs[2], -1 / 14), 0), bank), f('MULTIPLY', gain.outputs[0], .0055)), sc.inputs['Density']); sc.inputs['Color'].default_value = (.93, .95, 1, 1); sc.inputs['Anisotropy'].default_value = .45
    K(sc.outputs[0], out.inputs['Volume'])
    me = bpy.data.meshes.new('GroundMist'); v = [(x, y, z) for z in (-3, 70) for x, y in ((-1000, -500), (1100, -500), (1100, 900), (-1000, 900))]
    me.from_pydata(v, [], [(3, 2, 1, 0), (4, 5, 6, 7), *((i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4))]); me.materials.append(m)
    o = bpy.data.objects.new('GroundMist', me); o.display_type = 'WIRE'; o.hide_select = True; collection('Mist').objects.link(o)      # a wire box, or it would hide the city in the plain view
ground_mist()
import promo
promo.setup(S)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'chiang_mai_future_v4.blend'), compress=True)
