"""Generated PBR textures (colour, normal, roughness, emission) and materials. All tile, all survive GLB export."""
import os, bpy, math, random, sys
import numpy as np

R = random.Random(7)
NR = np.random.default_rng(7)
pi = math.pi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
WEB = '--web' in sys.argv     # light version for the browser
N = 512 if WEB else 1024


# ---------- image helpers ----------
_cache = {}


def image(name, a, data=False):
    if id(a) in _cache:
        return _cache[id(a)][0]
    h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=a.shape[2] == 4)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    px = np.ones((h, w, 4), np.float32)
    px[..., :a.shape[2]] = np.clip(a, 0, 1)
    im.pixels.foreach_set(px.ravel())
    if a.shape[2] == 3:
        im.file_format = 'JPEG'      # keeps the GLB small
    im.pack()
    _cache[id(a)] = (im, a)     # keep the array alive so its id stays unique
    return im


def normal_map(h, tile):
    """Height in metres -> tangent-space normal map."""
    n = h.shape[0]
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * tile[0] / n)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * tile[1] / n)
    v = np.stack([-dx, -dy, np.ones_like(h)], -1)
    return v / np.linalg.norm(v, axis=-1, keepdims=True) * .5 + .5


def fbm(beta=1.6, ax=1., ay=1., kmin=1, n=None):
    """Tileable fractal noise in 0..1; ax/ay > 1 stretch it along the other axis."""
    n = n or N
    kx, ky = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n)
    k = np.hypot(kx * ax, ky * ay)
    amp = np.where(k >= kmin, 1 / np.maximum(k, 1) ** beta, 0)
    f = np.fft.ifft2(np.fft.fft2(NR.normal(size=(n, n))) * amp).real
    return np.clip(.5 + .2 * (f - f.mean()) / f.std(), 0, 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    t = t[..., None] if np.ndim(t) == 2 else t
    return np.array(a) * (1 - t) + np.array(b) * t


def cells(rows, cols, offset=0., warp=0., n=None):
    """Row/column index and position inside each cell, with optional ragged edges."""
    n = n or N
    y, x = np.mgrid[0:n, 0:n] / n
    if warp:
        x, y = x + (fbm(1.3, n=n) - .5) * warp / cols, y + (fbm(1.3, n=n) - .5) * warp / rows
    r = np.floor(y * rows).astype(int)
    cx = x * cols + (r % 2) * offset
    return r % rows, np.floor(cx).astype(int) % cols, y * rows % 1, cx % 1


def fine(make, *a, **k):
    """A surface the visitor stands next to, 1024 wide in the browser as well. Everything after it still draws the same random numbers."""
    global N
    if not WEB: return make(*a, **k)
    start = NR.bit_generator.state; make(*a, **k); after = NR.bit_generator.state
    NR.bit_generator.state = start; N = 1024
    try: return make(*a, **k)
    finally: N = 512; NR.bit_generator.state = after


# ---------- surfaces: each returns dict(tex, height, rtex) ----------
def brick(rows, cols, tones, mortar, depth=.010, warp=.2):
    r, c, fy, fx = cells(rows, cols, .5, warp)
    pick = NR.integers(0, len(tones), (rows, cols))[r, c]
    v = NR.uniform(.72, 1.18, (rows, cols))[r, c]
    grain, big = fbm(.9), fbm(1.7)
    edge = np.minimum(smooth(0, .16, fy) * smooth(1, .84, fy), smooth(0, .055, fx) * smooth(1, .945, fx))
    col = np.array(tones)[pick] * (v * (.72 + .56 * grain))[..., None]
    col = lerp(np.array(mortar) * (.7 + .6 * grain)[..., None], col, edge)
    col = lerp(col, np.array(mortar) * 1.25, smooth(.68, .9, big) * .45)      # lime bloom
    col = col * (1 - .35 * smooth(.62, .88, fbm(1.6)))[..., None]              # soot
    lift = NR.uniform(.5, 1, (rows, cols))[r, c]
    return dict(tex=col, height=edge * lift * depth + fbm(1.5) * .006, rtex=.95 - .15 * edge)


def tiles(tones):
    rows, cols = 16, 20
    r, c, fy, fx = cells(rows, cols, .5, .12)
    v = NR.uniform(.6, 1.2, (rows, cols))[r, c]
    pick = NR.integers(0, len(tones), (rows, cols))[r, c]
    grain, big = fbm(1.), fbm(1.7)
    tail = smooth(.0, .1, fy - .14 * (2 * fx - 1) ** 2)                        # rounded lower edge, in shadow
    gap = smooth(0, .06, fx) * smooth(1, .94, fx)
    col = np.array(tones)[pick] * (v * (.7 + .6 * grain) * (.3 + .7 * tail) * (.55 + .45 * gap))[..., None]
    col = lerp(col, np.array([.15, .17, .10]) * (.6 + grain)[..., None], smooth(.6, .85, big) * .55)   # moss
    return dict(tex=col, height=(1 - fy) * .022 * tail * gap + fbm(1.5) * .004, rtex=.62 + .3 * grain)


def planks(tone, cols, gloss):
    r, c, _, fx = cells(1, cols)
    v = NR.uniform(.62, 1.2, cols)[c]
    y = np.mgrid[0:N, 0:N][0]
    g = fbm(1.1, 1, 14)
    g = g[(y + (c * 197)) % N, np.mgrid[0:N, 0:N][1]]
    gap = smooth(0, .035, fx) * smooth(1, .965, fx)
    joint = 1 - .8 * (abs((y / N + c * .37) % 1 - .5) < .0025)
    col = np.array(tone) * (v * (.45 + 1.1 * g) * (.15 + .85 * gap) * joint)[..., None]
    return dict(tex=col, height=gap * .006 + g * .0015, rtex=gloss + .3 * g)


def plaster(tone, dirt=.5):
    grain, streak, big = fbm(1.), fbm(1.4, 7, 1), fbm(1.8)
    col = np.array(tone) * (.86 + .22 * grain)[..., None]
    col = lerp(col, np.array(tone) * (.42, .40, .36), smooth(.5, .92, streak * .6 + big * .4) * dirt)
    return dict(tex=col, height=fbm(1.5) * .012, rtex=.75 + .2 * grain)


def asphalt():
    g, big = fbm(.35), fbm(1.8)
    crack = 1 - smooth(0, .012, abs(fbm(1.5) - .5)) * 1.
    col = np.full((N, N, 3), .205) * (.6 + .8 * g)[..., None] * (.75 + .5 * big)[..., None]
    col *= (1 - .55 * crack * smooth(.5, .7, fbm(1.9)))[..., None]
    return dict(tex=col, height=fbm(1.1) * .012, rtex=np.clip(.32 + .5 * big + .15 * g, 0, 1))


def grass():
    f, big = fbm(.55), fbm(1.7)
    col = lerp((.16, .26, .07), (.46, .58, .20), np.clip(f * 1.5 - .25, 0, 1))
    col = lerp(col, np.array([.34, .30, .15]) * (.6 + .7 * f)[..., None], smooth(.62, .9, big) * .5)
    return dict(tex=col, height=fbm(1.1) * .10)


def scales(n=6):
    """Overlapping serpent scales: rounded tips, a ridge down the middle. n must be even to tile."""
    y, x = np.mgrid[0:N, 0:N] / N
    r = np.floor(y * n); d = y * n - r + 1
    a, c = ((x * n + .5 * ((r - k) % 2)) % 1 - .5 for k in (1, 0))
    top = d < .95 + .5 * np.sqrt(np.maximum(0, 1 - 4 * a * a))
    return np.where(top, d, d - 1) / 1.45 - .5 * abs(np.where(top, a, c))


def soil():
    f, big = fbm(.8), fbm(1.8)
    return dict(tex=lerp((.17, .155, .13), (.33, .30, .25), f) * (.7 + .6 * big)[..., None], height=fbm(1.3) * .3)


def canopy(count=1500):
    """Forest seen from above: overlapping rounded crowns."""
    h, tint = np.zeros((N, N)), np.zeros((N, N))
    for _ in range(count):
        cx, cy, r = NR.integers(0, N), NR.integers(0, N), int(NR.uniform(14, 34))
        y, x = np.mgrid[-r:r + 1, -r:r + 1]
        d = np.clip(1 - (x * x + y * y) / r ** 2, 0, 1) ** .5 * r / 34 * NR.uniform(.7, 1)
        ix, iy = (x + cx) % N, (y + cy) % N
        up = d > h[iy, ix]
        h[iy, ix] = np.where(up, d, h[iy, ix])
        tint[iy, ix] = np.where(up, NR.random(), tint[iy, ix])
    f = fbm(.6)
    h = h + (f - .5) * .35
    col = lerp((.10, .19, .10), (.27, .34, .15), tint) * (.25 + 1.05 * np.clip(h, 0, 1))[..., None] * (.6 + .8 * f)[..., None]
    return dict(tex=col, height=h * 5)


def windows(wall, glass, lit_p, rows=8, cols=8, mull=.07, sill=.16):
    """Facade with recessed glass, curtains, furniture silhouettes and lamps behind it."""
    r, c, fy, fx = cells(rows, cols)
    pc = lambda lo=0., hi=1.: NR.uniform(lo, hi, (rows, cols))[r, c]
    grain, blobs, streak = fbm(1.), fbm(1.35, 1, 1.6), fbm(1.4, 7, 1)
    win = (fx > mull) & (fx < 1 - mull) & (fy > sill) & (fy < .95)
    bar = (abs(fx - .5) < .018) | (abs(fy - .74) < .012)
    pane = win & ~bar
    wall_c = np.array(wall) * (.82 + .25 * grain - .28 * smooth(.5, .9, streak))[..., None]
    dark = np.array(glass) * (.5 + 1.1 * fy * pc(.5, 1.2))[..., None]
    q = pc(.0, .34)
    curtain = (fx - mull < q * pc() * 1.6) | (1 - mull - fx < q)
    fold = .62 + .38 * np.sin(fx * 95 + pc(0, 6))
    tint = np.array([[1., .60, .27], [1., .68, .36], [.98, .55, .22], [1., .78, .52], [.86, .90, 1.]])[NR.choice(5, (rows, cols), p=(.3, .3, .2, .15, .05))][r, c]
    glow = pc(.18, .85) * (.22 + .78 * smooth(.1, .95, fy))
    glow = glow * np.where(curtain, .75 * fold + .1, 1 - .72 * (blobs + .22 * pc() > .45 + fy * .62))
    lamp = np.exp(-(((fx - pc(.25, .75)) / .07) ** 2 + ((fy - pc(.6, .85)) / .06) ** 2)) * (pc() < .5)
    lit = pane & (pc() < lit_p)
    e = tint * np.clip(glow + lamp * 1.1, 0, 1)[..., None] * lit[..., None]
    col = np.where(pane[..., None], np.where(curtain[..., None], dark + .07 * fold[..., None], dark), np.where((win & bar)[..., None], np.array(wall) * .45, wall_c))
    return dict(tex=col, etex=e, height=np.where(win, 0, .05) + np.where(win & bar, .03, 0), rtex=np.where(pane, .06, .7 + .2 * grain))


def shopfront():
    """Lit shop interior: shelves packed with goods."""
    r, c, fy, fx = cells(6, 16, .3)
    goods = np.array([[.85, .35, .2], [.9, .75, .4], [.35, .5, .3], [.85, .8, .7], [.3, .4, .6], [.7, .25, .35], [.55, .35, .2]])[NR.integers(0, 7, (6, 16))][r, c]
    top = NR.uniform(.45, .85, (6, 16))[r, c]
    item = (fy > .1) & (fy < top) & (fx > .1) & (fx < .9)
    y = np.mgrid[0:N, 0:N][0] / N
    base = np.array([.95, .72, .45]) * (.35 + .4 * y)[..., None]
    e = np.where((fy < .1)[..., None], .12, np.where(item[..., None], goods * np.array([1, .8, .55]) * (.5 + .4 * fbm(1.))[..., None], base))
    post = (np.mgrid[0:N, 0:N][1] / N * 3 % 1) < .035
    e = np.where(post[..., None], .03, e * (1 - .6 * smooth(.55, .8, fbm(1.7)))[..., None])
    return dict(tex=e * .5, etex=e)


def solar():
    r, c, fy, fx = cells(6, 6)
    fine = ((fx * 6 % 1) < .04) | ((fy * 10 % 1) < .05)
    frame = (fx < .03) | (fy < .03)
    col = np.array([.018, .05, .13]) * (NR.uniform(.8, 1.3, (6, 6))[r, c] * np.where(fine, 1.9, 1))[..., None]
    return dict(tex=np.where(frame[..., None], .5, col), rtex=np.where(frame, .4, .12), height=frame * .01)


def ornament(ground, gold, reps=2):
    y, x = np.mgrid[0:N, 0:N] / N * reps % 1 * 2 - 1
    d, a, rr = abs(x) + abs(y), np.arctan2(y, x), np.hypot(x, y)
    p = smooth(.05, .03, abs(d - .86)) + smooth(.025, .01, abs(d - .74)) + smooth(.05, .03, abs(rr - .34 - .13 * np.cos(4 * a)))
    p = p + smooth(.12, .09, rr) + smooth(.03, .015, abs(rr - .56 - .05 * np.cos(8 * a))) + smooth(.1, .06, np.hypot(abs(x) - 1, abs(y) - 1) - .16)
    p = np.clip(p, 0, 1)
    f = fbm(1.)
    return p, dict(tex=lerp(np.array(ground), np.array(gold), p) * (.65 + .6 * f)[..., None], height=p * .035 + f * .004, rtex=.7 - .42 * p)


def kranok():
    """Gilded wood carving: mirrored vines that curl up, with flame leaves, over dark red lacquer."""
    h = np.zeros((N, N)); g = np.mgrid[-.06:.06:1 / N, -.06:.06:1 / N]; at = np.round(g * N).astype(int)

    def dab(x, y, r, lift=1.):
        for u in (x, 1 - x):
            i, j = (at[0] + int(y * N)) % N, (at[1] + int(u * N)) % N
            h[i, j] = np.maximum(h[i, j], lift * np.sqrt(np.maximum(0, 1 - (g[0] ** 2 + g[1] ** 2) / r ** 2)) * min(1, r / .02))

    def leaf(x, y, a, size, turn):
        for t in np.linspace(0, 1, 26):
            dab(x, y, .026 * size * (1 - t) ** .7 * (.55 + t) + .003, .9); x += math.cos(a) * size * .0042; y += math.sin(a) * size * .0042; a += turn * .055
    for cy, s in ((.25, 1), (.75, -1)):
        for t in np.linspace(0, 1, 260):      # a vine that winds in on itself
            a, r = s * (-.5 * np.pi + t * 3.3 * np.pi), .205 * (1 - t) ** .8 + .018
            dab(.25 + r * math.cos(a), cy + r * math.sin(a), .015 + .013 * t)
        for k in range(13):
            t = k / 17; a, r = s * (-.5 * np.pi + t * 3.3 * np.pi), .205 * (1 - t) ** .8 + .018
            leaf(.25 + r * math.cos(a), cy + r * math.sin(a), a + s * .5, 1.25 - .6 * t, s)
        for k in range(8): dab(.25 + .027 * math.cos(k * .785), cy + .027 * math.sin(k * .785), .011)
        for x, y, z in ((.03, .0, 1.), (.47, .0, 1.), (.5, .25, .8), (0, .25, .8)): leaf(x, cy + y * s - .05, np.pi / 2 + .2, z, -1); leaf(x, cy + y * s - .05, np.pi / 2 - .5, z * .8, 1)
    p = smooth(.08, .42, h)
    return dict(tex=lerp(np.array((.27, .032, .020)), np.array((.95, .66, .24)), p) * (.45 + .6 * h)[..., None] ** np.where(p > .5, .55, 0)[..., None], height=h * .034, rtex=.62 - .32 * p, mtex=p * .92)


def plates():
    """Copper sheets, gilded and nailed on: every sheet lies and shines a little differently."""
    r, c, fy, fx = cells(6, 6, .5); g = np.random.default_rng(5); v, w = g.uniform(.94, 1.03, (6, 6))[r, c], g.uniform(0, 1, (6, 6))[r, c]
    edge = smooth(0, .018, fy) * smooth(0, .013, fx); nail = np.zeros((N, N))
    for x in (.07, .36, .64, .93):
        for y in (.09, .91): nail = np.maximum(nail, 1 - np.hypot((fx - x) * 1.3, fy - y) / .022)
    nail = np.clip(nail, 0, 1); col = np.array((.90, .62, .21)) * (v * (.55 + .45 * edge))[..., None]
    return dict(tex=col, height=edge * .006 + .004 * np.sqrt(nail) + .006 * w * (fx - .5) + .003 * np.sin(fx * 5 + w * 6) * np.sin(fy * 4 + w * 9), rtex=.25 + .09 * w + .25 * (1 - edge))


def sprig(tone, seed, slim=.30, n=256 if WEB else 512, leaves=17):
    """One twig of real leaf shapes with alpha."""
    g = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n
    out = np.zeros((n, n, 4))
    out[..., :3] = np.array(tone) * .7
    stem = (abs(x - .5 - .06 * np.sin(y * 5)) < .006) & (y < .9)
    out[stem] = (.22, .16, .09, 1)
    for k in range(leaves):
        t = k / leaves
        ax, ay = .5 + .06 * math.sin((.04 + .84 * t) * 5), .04 + .84 * t
        an = pi / 2 + (1 if k % 2 else -1) * g.uniform(.55, 1.25) * (1 - .6 * t) if k < leaves - 1 else pi / 2
        L = g.uniform(.27, .40) * (1 - .3 * t)
        L = min(L, .97 - ay) if an == pi / 2 else L
        u = ((x - ax) * math.cos(an) + (y - ay) * math.sin(an)) / L
        v = (-(x - ax) * math.sin(an) + (y - ay) * math.cos(an)) / L
        w = slim * np.sin(pi * np.clip(u, 0, 1) ** .8) ** 1.1
        m = (u > 0) & (u < 1) & (abs(v) < w * .72)
        vein = .82 + .18 * (np.cos((u * 1.2 - abs(v)) * 60) > .75) + .45 * (abs(v) < .012)
        sh = g.uniform(.65, 1.25) * vein * (1.08 - .5 * abs(v) / (w + 1e-3)) * (1 if k % 2 else .88)
        out[m] = np.concatenate([np.array(tone) * sh[m][:, None] * (1 + .18 * (g.random() - .5)), np.ones((m.sum(), 1))], 1)
    return out


def spray(tone, seed, slim=.30, n=512):
    """A branch with side twigs and about seventy small leaves, for the browser where one card stands for a whole bough."""
    g = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n
    out = np.zeros((n, n, 4))
    out[..., :3] = np.array(tone) * .6
    twigs = [((.5, .03), (.5 + g.uniform(-.06, .06), .80), 13)]
    for k in range(8):
        t, s = .10 + .085 * k, 1 if k % 2 else -1
        an, L = pi / 2 - s * g.uniform(.7, 1.05), g.uniform(.27, .36) * (1.05 - .4 * t)
        a = (.5, .03 + .77 * t)
        twigs.append((a, (a[0] + L * math.cos(an), a[1] + L * math.sin(an)), 8))
    leaf = []
    for (ax, ay), (bx, by), m in twigs:
        px, py = bx - ax, by - ay
        u = np.clip(((x - ax) * px + (y - ay) * py) / (px * px + py * py), 0, 1)
        out[np.hypot(x - ax - u * px, y - ay - u * py) < .0042 * (1.2 - .6 * u)] = (.24, .17, .10, 1)
        for k in range(m):
            t = (k + .6) / m
            side = 0 if k == m - 1 else (1 if k % 2 else -1)
            leaf.append((ax + px * t, ay + py * t, math.atan2(py, px) + side * g.uniform(.5, 1.05), g.uniform(.11, .165), g.uniform(.55, 1.2)))
    for ax, ay, an, L, light in sorted(leaf, key=lambda q: q[4]):      # shaded leaves lie behind
        L = min(L, .985 - ay) if math.sin(an) > .3 else L
        u = ((x - ax) * math.cos(an) + (y - ay) * math.sin(an)) / L
        v = (-(x - ax) * math.sin(an) + (y - ay) * math.cos(an)) / L + .05 * np.sin(u * 3)
        w = slim * .72 * np.sin(pi * np.clip(u, 0, 1) ** .8) ** 1.1
        m = (u > 0) & (u < 1) & (abs(v) < w)
        sh = light * (1 + .10 * np.sign(v)) * (1 - .10 * (np.cos((u * 1.2 - abs(v)) * 48) > .8)) + .22 * light * (abs(v) < .018)
        warm = np.array((1 + .25 * (light - .8), 1, 1 - .3 * (light - .8)))
        out[m] = np.concatenate([np.array(tone) * warm * sh[m][:, None], np.ones((m.sum(), 1))], 1)
    return out


def blossom(tone, heart, seed, n=256, count=9):
    """Cluster of five-petalled flowers with alpha."""
    g = np.random.default_rng(seed)
    y, x = np.mgrid[0:n, 0:n] / n
    out = np.zeros((n, n, 4))
    out[..., :3] = tone
    for _ in range(count):
        cx, cy, r, o = g.uniform(.2, .8), g.uniform(.2, .8), g.uniform(.12, .19), g.uniform(0, 6)
        rr, a = np.hypot(x - cx, y - cy) / r, np.arctan2(y - cy, x - cx) + o
        m = rr < .55 + .45 * abs(np.cos(2.5 * a)) ** .6
        c = lerp(np.array(heart), np.array(tone), smooth(.1, .5, rr)) * (.72 + .3 * abs(np.cos(2.5 * a)))[..., None] * g.uniform(.8, 1.1)
        out[m] = np.concatenate([c[m], np.ones((m.sum(), 1))], 1)
    return out


def lantern_paper(lo, hi, pat, motif=True):
    y, x = np.mgrid[0:N, 0:N] / N
    crumple, fibre = fbm(1.5), fbm(.7, 1, 3)
    g = lerp(np.array(lo), np.array(hi), y ** .65)
    g = g * (.62 + .30 * crumple + .22 * fibre)[..., None]
    fx = x * 6 % 1
    g = g * (1 + .75 * np.exp(-(y / .25) ** 2) * np.exp(-((fx - .5) / .45) ** 2))[..., None]       # flame glow
    g = g * (.55 + .45 * smooth(0, .035, np.minimum(fx, 1 - fx)))[..., None]                        # folded panel edge
    g = g * (.5 + .5 * smooth(.0, .03, np.minimum(y, 1 - y)))[..., None]
    if motif:
        p = pat[(np.clip((y - .3) * 1.55, 0, .999) * N).astype(int), (fx * N).astype(int)] * ((y > .3) & (y < .94))
        g = lerp(g, np.array([1., .80, .38]), p * .6)
    return g


# ---------- materials ----------
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


TILE, SPEC = {}, {}
CARDS = {'leaf0', 'leaf1', 'leaf2', 'leaf3', 'flower', 'orchid', 'pinkbloom'}      # quads carrying an alpha picture


def spec(name, color='808080', rough=.7, metal=0., emit=None, power=0., tex=None, etex=None, tile=(1, 1), alpha=1.,
         height=None, rtex=None, mtex=None):
    SPEC[name] = locals().copy()
    TILE[name] = tile


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    if name[:2] == 'c_':
        spec(name, name[2:])
    elif name[:2] == 'f_':       # fabric
        spec(name, name[2:], .92, height=FOLDS, tile=(.9, .9))
    elif name[:2] == 'p_':       # car paint
        spec(name, name[2:], .22, .25)
    s = SPEC[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    i = p.inputs
    i['Base Color'].default_value = (*lin(s['color']), 1)
    i['Roughness'].default_value, i['Metallic'].default_value, i['Alpha'].default_value = s['rough'], s['metal'], s['alpha']
    if s['emit']:
        i['Emission Color'].default_value = (*lin(s['emit']), 1)
    i['Emission Strength'].default_value = s['power']

    def tex(a, tag, data=False):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image(f'{name}_{tag}', a, data)
        return t
    if s['tex'] is not None:
        t = tex(s['tex'], 'colour')
        nt.links.new(t.outputs['Color'], i['Base Color'])
        if s['tex'].shape[2] == 4:
            r = nt.nodes.new('ShaderNodeMath')      # Round: the glTF exporter reads this as alpha MASK
            r.operation = 'ROUND'
            nt.links.new(t.outputs['Alpha'], r.inputs[0])
            nt.links.new((r if name in CARDS or name == 'motif' else t).outputs[0 if name in CARDS or name == 'motif' else 'Alpha'], i['Alpha'])
    if s['etex'] is not None:
        nt.links.new(tex(s['etex'], 'glow').outputs['Color'], i['Emission Color'])
    if s['height'] is not None:
        key = ('n', id(s['height']))
        if key not in _cache:
            _cache[key] = normal_map(s['height'], s['tile'])
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(tex(_cache[key], 'normal', True).outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], i['Normal'])
    if s['rtex'] is not None:
        a = np.stack([np.ones_like(s['rtex']), s['rtex'], np.full_like(s['rtex'], s['metal']) if s['mtex'] is None else s['mtex']], -1)
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(tex(a, 'rough', True).outputs['Color'], sep.inputs[0])
        nt.links.new(sep.outputs[1], i['Roughness'])
        nt.links.new(sep.outputs[2], i['Metallic'])
    m.diffuse_color = (*lin(s['color']), 1)
    return m


FOLDS = fbm(1.1, 1, 1, 12, 512) * .0006      # weave and small creases; the big folds are in the mesh


def define_materials():
    spec('white', 'dcdad4', .35)
    spec('wallwhite', 'e2ddd0', tile=(6, 6), **plaster((.88, .86, .80), .55))
    spec('plaster', 'e6dfd0', tile=(6, 6), **plaster((.86, .80, .69), .6))
    spec('wall_cream', 'c8b8a0', tile=(6, 6), **plaster((.78, .68, .52), .7))
    spec('wall_grey', 'a8a8a0', tile=(6, 6), **plaster((.62, .62, .59), .8))
    spec('stone', 'a59a8a', tile=(3, 3), **plaster((.60, .56, .49), .85))
    spec('concrete', '9a9a96', tile=(7, 7), **plaster((.55, .55, .53), .75))
    spec('darkmetal', '1d1f23', .38, .8)
    dent = fbm(1.5)
    spec('gold', 'eaa838', .3, .95, 'ff9a28', .06, tile=(3, 3), height=dent * .012, rtex=.2 + .22 * dent)
    spec('goldscale', 'eaa838', .3, .95, 'ff9a28', .06, tile=(.475, .475), tex=np.array([.90, .64, .23]) * (.28 + .85 * scales())[..., None], height=scales() * .022, rtex=.42 - .2 * scales())
    spec('goldlit', 'eaa838', .3, .9, 'ff9a20', .4, tile=(3, 3), height=dent * .012)
    pat, gb = ornament((.26, .07, .03), (.92, .62, .20))
    spec('gable', 'd69a32', .4, .55, tile=(1.5, 1.5), **fine(kranok))
    spec('laikham', 'a8702a', .4, .55, tile=(1.1, 1.1), **{**gb, 'height': pat * .004}, mtex=pat * .9)
    spec('goldplate', 'eaa838', .3, .95, 'ff9a28', .06, tile=(3.9, 2.7), **plates())
    m = np.ones((N, N, 4)) * (1, .78, .36, 1)
    m[..., 3] = ornament((0, 0, 0), (1, 1, 1), 1)[0]
    spec('motif', 'ffc860', .6, emit='ffb648', power=2.2, tex=m)
    spec('red', '6b1d14', tile=(5, 5), **plaster((.42, .13, .08), .5))
    spec('brick', '9a4a2c', tile=(2.2, 2.2), **fine(brick, 24, 8, [(.66, .33, .20), (.58, .27, .16), (.72, .42, .27), (.48, .24, .16)], (.45, .38, .31)))
    spec('roof_brown', '5a3527', tile=(4, 4), **tiles([(.40, .24, .18), (.33, .20, .16), (.46, .28, .20)]))
    spec('roof_red', '8a4028', tile=(4, 4), **tiles([(.58, .27, .17), (.48, .22, .14), (.64, .34, .21)]))
    spec('roof_grey', '4a4a4e', tile=(4, 4), **tiles([(.30, .30, .31), (.24, .24, .26), (.36, .35, .34)]))
    spec('wood', '5b3520', tile=(2.4, 4.8), **fine(planks, (.36, .20, .115), 12, .45))
    spec('deck', '7a4a2c', tile=(2, 6), **planks((.47, .28, .175), 14, .26))
    spec('win_city', '9a9a92', power=1.1, tile=(26, 26), **windows((.60, .59, .55), (.06, .08, .11), .30, mull=.2, sill=.3))
    spec('win_city2', '8a8074', power=1.1, tile=(24, 26), **windows((.52, .46, .38), (.05, .07, .10), .28, mull=.24, sill=.34))
    spec('win_tower', '30363a', power=1.2, tile=(21, 29.6), **windows((.13, .14, .14), (.035, .06, .08), .56, mull=.03, sill=.05))
    spec('win_blue', '1c3048', power=1.1, tile=(18, 29.6), **windows((.10, .14, .19), (.03, .085, .16), .36, mull=.03, sill=.05))
    spec('win_shop', '8a7a68', power=1.2, tile=(18, 26), **windows((.56, .49, .39), (.07, .08, .09), .6, mull=.12, sill=.2))
    room = windows((.30, .20, .12), (.05, .05, .05), 1.01, 4, 5, .02, .02)
    spec('interior', 'a07040', power=1.7, tile=(6.5, 9.5), **room)
    spec('shopfront', 'a07848', .5, power=1.6, tile=(4.2, 2.9), **shopfront())
    spec('solar', '0a1a3c', metal=.3, tile=(6, 6), **solar())
    spec('glass', 'b4d2d2', .05, alpha=.17)
    spec('canopy', '0a0f15', .06, .3)
    spec('water', '0c1a1e', .05, tile=(14, 14), height=fbm(1.7, kmin=4) * .22)
    s = fbm(1.0, 9, 1)
    f = np.ones((N, N, 4))
    f[..., :3] = np.array([.78, .88, .93]) * (.6 + .5 * s)[..., None]
    f[..., 3] = smooth(.33, .72, s) * .85
    spec('fall', 'cfe4ea', .25, emit='bcdce6', power=.10, tex=f, tile=(3.4, 26))
    spec('teal', '20a890', .1, emit='18c8a4', power=.8, tile=(5, 5), height=fbm(1.6, kmin=3) * .08)
    spec('tealbright', '70ffe0', .3, emit='40ffd8', power=2)
    spec('warm', 'ffd9a0', .4, emit='ffa848', power=3.2)
    spec('bulb', 'ffe0b0', .4, emit='ffb862', power=25)
    spec('headlight', 'ffffff', .3, emit='e8f2ff', power=22)
    spec('taillight', 'ff2010', .3, emit='ff2010', power=7)
    spec('spark', 'ffc060', .5, emit='ffb040', power=9)
    spec('sparkteal', '80ffe8', .5, emit='50ffe0', power=7)
    spec('signtext', 'fff0d0', .5, emit='ffe2a8', power=3)
    spec('signred', 'ff5040', .5, emit='ff4030', power=3.5)
    spec('lotuspad', '3f6b34', .35)
    spec('lotuspink', 'e8a0b8', .5)
    spec('signboard', '2a1712', .45)
    spec('grass', '3a4f24', 1, tile=(9, 9), **grass())
    spec('soil', '4a453c', 1, tile=(40, 40), **soil())
    spec('forest', '1c2f22', 1, tile=(170, 170), **canopy())
    spec('road', '34353a', tile=(9, 9), **fine(asphalt))
    spec('paving', '8a6a55', tile=(4.8, 4.8), **fine(brick, 12, 8, [(.47, .36, .30), (.42, .31, .26), (.52, .41, .34), (.40, .35, .32)], (.24, .21, .19), .006, .12))
    spec('line', 'c8c4b4', tile=(4, 4), **plaster((.74, .73, .67), .9))
    spec('yellow', 'c89020', tile=(4, 4), **plaster((.78, .55, .10), .9))
    for i, (cloth, trim) in enumerate((((.62, .10, .12), (.96, .74, .26)), ((.93, .66, .16), (.62, .10, .12)), ((.90, .88, .82), (.20, .42, .46)))):
        pp, tt = ornament(cloth, trim, 2)
        spec(f'tung{i}', 'c04030', .9, tile=(1, 1), tex=tt['tex'] * 1.15)
    for i, c in enumerate(((.38, .56, .22), (.48, .66, .27), (.58, .73, .32), (.31, .48, .19))):
        spec(f'leaf{i}', '4a7030', .5, tex=(spray if WEB else sprig)(c, 40 + i, (.30, .36, .27, .33)[i]))
    spec('palmleaf', '4a7030', .5, tile=(1, 1), tex=np.array([.42, .60, .24]) * (.55 + .75 * fbm(.9, 1, 9))[..., None])
    spec('flower', 'fff2e6', .6, tex=blossom((.98, .95, .88), (.98, .76, .22), 5))
    spec('orchid', 'c050c8', .6, tex=blossom((.68, .28, .72), (.95, .82, .90), 6))
    spec('pinkbloom', 'e090b8', .6, tex=blossom((.90, .55, .70), (.95, .85, .6), 8))
    spec('bark', '4a3626', tile=(1.2, 1.2), tex=np.array([.30, .23, .17]) * (.4 + 1.1 * (b := fbm(1.1, 5, 1)))[..., None], height=b * .05)
    y, x = np.mgrid[0:N, 0:N] / N
    zig = lambda n, m: abs((x * n + abs((y * m) % 1 * 2 - 1)) % 1 * 2 - 1)      # woven zigzags
    line = smooth(.80, .95, np.sin(y * 2 * pi * 22))
    c = lerp(np.array((.34, .07, .16)), np.array((.60, .22, .30)), smooth(.55, .8, zig(12, 22)) * .6)
    c = lerp(c, np.array((.72, .50, .26)), line * .45)
    hem = smooth(.06, .07, y) * smooth(.24, .23, y)
    c = lerp(c, lerp(np.array((.16, .04, .09)), np.array((.84, .62, .28)), smooth(.45, .6, zig(8, 12))), hem)
    spec('sinh', '6a2034', .85, tile=(.6, 1.12), tex=c * (.8 + .4 * fbm(.7))[..., None])      # Lanna tube skirt with a gold hem band
    blot = lambda k, a, b, s: lerp(np.array(a), np.array(b), smooth(s, s + .04, fbm(1.5, kmin=k)))
    c = blot(9, (.075, .07, .085), (.40, .16, .15), .60)
    f = smooth(.62, .66, fbm(1.4, kmin=12))
    spec('batik', '2a2024', .8, tile=(.5, .5), tex=lerp(c, np.array((.62, .54, .42)), f) * (.8 + .4 * fbm(.7))[..., None])
    p, _ = ornament((0, 0, 0), (1, 1, 1), 6)
    spec('lace', 'b06a78', .8, tile=(.4, .4), tex=lerp(np.array((.58, .30, .37)), np.array((.80, .56, .60)), p) * (.85 + .3 * fbm(.7))[..., None])
    for nm, lo, hi in (('lan_amber', (1., .62, .22), (.92, .38, .13)), ('lan_gold', (1., .72, .30), (1., .52, .19)),
                       ('lan_pink', (1., .62, .28), (.93, .42, .28)), ('lan_teal', (.78, .96, .62), (.13, .60, .52))):
        t = lantern_paper(lo, hi, pat, True)
        spec(nm, 'ffc080', .8, tex=t * .6, etex=t, power=1.5)
    dice = NR.bit_generator.state      # everything after these still draws the same random numbers
    spec('win_city3', 'b49a70', power=1.1, tile=(25, 26), **windows((.72, .56, .36), (.05, .07, .09), .28, mull=.22, sill=.32))
    spec('win_city4', '8aa098', power=1.1, tile=(23, 26), **windows((.66, .70, .62), (.05, .08, .10), .28, mull=.17, sill=.28))
    y = np.mgrid[0:N, 0:N][0] / N
    row, f, big = .5 + .5 * np.sin(y * 2 * pi * 22 + 1.2 * fbm(1.4)), fbm(.6), fbm(1.7)      # planted in lines
    for n, lo, hi in (('rice', (.10, .17, .045), (.36, .54, .13)), ('ricegold', (.30, .22, .07), (.74, .60, .22))):
        spec(n, '5a7a28', .85, tile=(9, 9), tex=lerp(lo, hi, np.clip(.25 + .5 * row * f + .45 * big, 0, 1)), height=(row * .5 + f) * .12)
    NR.bit_generator.state = dice


# ---------- extra shading for the .blend render only (after GLB export; glTF cannot carry these) ----------
def enhance_for_render():
    grime = {'wallwhite': .8, 'plaster': .8, 'wall_cream': .85, 'wall_grey': .8, 'stone': .75, 'concrete': .75, 'brick': .5, 'roof_brown': .6, 'roof_red': .6, 'roof_grey': .6,
             'red': .55, 'wood': .5, 'deck': .35, 'road': .5, 'paving': .4, 'grass': .3, 'soil': .4, 'forest': .5, 'line': .7, 'yellow': .7, 'win_city': .6, 'win_city2': .6, 'win_city3': .6, 'win_city4': .6, 'rice': .3, 'ricegold': .3,
             'win_shop': .5, 'white': .22, 'bark': .3, 'gold': .2}
    round_ = {'wallwhite': .05, 'plaster': .05, 'wall_cream': .05, 'wall_grey': .05, 'stone': .05, 'concrete': .06, 'brick': .04, 'wood': .02, 'white': .03, 'red': .05}
    wet = {'road': .56, 'paving': .60, 'deck': .66}           # noise level above which water stands
    for m in bpy.data.materials:
        if not m.node_tree or m.name not in TILE:
            continue
        nt = m.node_tree
        p = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        new, link = nt.nodes.new, nt.links.new
        base, rough, nrm = p.inputs['Base Color'], p.inputs['Roughness'], p.inputs['Normal']

        def noise(scale, stretch=(1, 1, 1), detail=6):
            geo, mp, nz = new('ShaderNodeNewGeometry'), new('ShaderNodeMapping'), new('ShaderNodeTexNoise')
            mp.inputs['Scale'].default_value = stretch
            nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value, nz.inputs['Roughness'].default_value = scale, detail, .62
            link(geo.outputs['Position'], mp.inputs['Vector']); link(mp.outputs[0], nz.inputs['Vector'])
            return nz.outputs[0]

        def remap(x, a, b, lo, hi):
            r = new('ShaderNodeMapRange')
            for k, v in (('From Min', a), ('From Max', b), ('To Min', lo), ('To Max', hi)):
                r.inputs[k].default_value = v
            link(x, r.inputs['Value'])
            return r.outputs[0]

        def times(a, b):
            n = new('ShaderNodeMath'); n.operation = 'MULTIPLY'
            link(a, n.inputs[0]); link(b, n.inputs[1])
            return n.outputs[0]

        def scale_base(fac):
            vm = new('ShaderNodeVectorMath'); vm.operation = 'SCALE'
            if base.links:
                link(base.links[0].from_socket, vm.inputs[0])
            else:
                vm.inputs[0].default_value = base.default_value[:3]
            link(fac, vm.inputs['Scale']); link(vm.outputs[0], base)

        if m.name in grime:       # world-space fading, blotches, rain streaks, dirt in corners and splashes at the foot
            g = grime[m.name]
            f = times(remap(noise(.09), .40, .62, 1 - .55 * g, 1.12), remap(noise(.6), .44, .68, 1.05, 1 - .5 * g))
            if m.name not in ('road', 'paving', 'deck', 'grass', 'soil', 'forest', 'line', 'yellow', 'rice', 'ricegold'):
                f = times(f, remap(noise(1.7, (1, 1, .07)), .48, .70, 1.05, 1 - .75 * g))
                geo, xyz = new('ShaderNodeNewGeometry'), new('ShaderNodeSeparateXYZ')
                link(geo.outputs['Position'], xyz.inputs[0])
                f = times(f, remap(xyz.outputs[2], .1, 1.7, 1 - .5 * g, 1))
            if m.name not in ('forest', 'soil', 'grass', 'rice', 'ricegold'):
                ao = new('ShaderNodeAmbientOcclusion'); ao.samples = 4
                ao.inputs['Distance'].default_value = 1.2
                f = times(f, remap(ao.outputs['AO'], .25, .95, 1 - .75 * g, 1))
            scale_base(f)
        if m.name in round_ or m.name[:2] in ('c_', 'p_'):   # rounded edges catch the light
            bv = new('ShaderNodeBevel'); bv.samples = 4
            bv.inputs['Radius'].default_value = round_.get(m.name, .02)
            if nrm.links:
                link(nrm.links[0].from_socket, bv.inputs['Normal'])
            link(bv.outputs[0], nrm)
        if m.name in wet:         # puddles: darker, mirror-smooth, no surface relief
            pud = remap(noise(.17, detail=4), wet[m.name] - .06, wet[m.name] + .02, 0, 1)
            scale_base(remap(pud, 0, 1, 1, .42))
            r = new('ShaderNodeMix'); link(pud, r.inputs[0]); r.inputs[3].default_value = .015
            if rough.links:
                link(rough.links[0].from_socket, r.inputs[2])
            else:
                r.inputs[2].default_value = rough.default_value
            link(r.outputs[0], rough)
            nm = next((n for n in nt.nodes if n.type == 'NORMAL_MAP'), None)
            if nm:
                link(remap(pud, 0, 1, 1, .02), nm.inputs['Strength'])
        if m.name in ('win_tower', 'win_blue', 'canopy', 'solar'):
            p.inputs['IOR'].default_value = 2.1                # coated architectural glass
        if m.name[:2] == 'p_':
            p.inputs['Coat Weight'].default_value, p.inputs['Coat Roughness'].default_value = 1, .04
        if m.name in CARDS or m.name == 'palmleaf':            # light passes through leaves
            out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
            tr, mx = new('ShaderNodeBsdfTranslucent'), new('ShaderNodeMixShader')
            link(base.links[0].from_socket, tr.inputs['Color'])
            mx.inputs[0].default_value = .38
            link(p.outputs[0], mx.inputs[1]); link(tr.outputs[0], mx.inputs[2])
            last, al = mx, p.inputs['Alpha']
            if al.links:
                a = al.links[0].from_socket
                nt.links.remove(al.links[0])
                cut, tp = new('ShaderNodeMixShader'), new('ShaderNodeBsdfTransparent')
                link(a, cut.inputs[0]); link(tp.outputs[0], cut.inputs[1]); link(mx.outputs[0], cut.inputs[2])
                last = cut
            link(last.outputs[0], out.inputs[0])


if __name__ == '__main__':       # self-check: every pattern must meet itself at the tile edge
    define_materials()
    bad = []
    for name, sp in SPEC.items():
        for key in ('tex', 'etex', 'height'):
            a = sp[key]
            if a is None or name in CARDS or name.startswith('lan_') or name == 'motif':
                continue
            a = a[..., :3].mean(-1) if a.ndim == 3 else a
            for ax in (0, 1):
                d = np.abs(np.diff(a, axis=ax)).mean(1 - ax)
                seam = np.abs(np.take(a, 0, ax) - np.take(a, -1, ax)).mean()
                if seam > d.max() * 1.05 + 1e-6 and (name, ax) != ('shopfront', 0):      # shopfront is one storey tall, never stacked
                    bad.append(f'{name}.{key} axis {ax}: {seam:.4f} vs {d.max():.4f}')
    assert not bad, 'seams: ' + '; '.join(bad)
    print('TILES OK', len(SPEC))
