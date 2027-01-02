"""Six promotional cameras and three times of day. build.py calls setup() so the .blend carries one linked scene per time.
Render:  blender -b chiang_mai_future_v4.blend -P promo.py -- [--quality draft|full|2k|print] [--time Day,Dusk,Night] [--shot Market,Temple,...] [--out folder]
Without --time every camera is rendered once, at its own hour (MOOD)."""
import bpy, math, os, sys, time

SHOTS = {      # position, heading (0 = east, 90 = north), pitch, focal length as a share of the picture width
    'Market': ((61.5, -15.2, 1.66), 9, 4.5, .62), 'Temple': ((-4.2, 32.6, 1.7), 57, 15, .46), 'Street': ((50, -31, 1.75), 12, 7, .56),
    'Viharn': ((15.6, 53.15, 3.2), 32.7, 4, .66),
    'AerialOldTown': ((-95, -130, 64), 60, -6.5, .71), 'AerialGate': ((128, -98, 44), 118, -9, .66)}
#          exposure, haze colour, haze strength, sun: energy, colour, angular size (deg), elevation, bearing it shines from
TIMES = {
    'Day': (-2.35, (3.6, 3.3, 3.2), .50, (34, (1, .78, .52), .53, 24, -62)),
    'Dusk': (.8, (.23, .20, .30), .62, (.9, (.78, .66, .95), 40, 38, 220)),
    'Night': (1.25, (.035, .042, .085), .62, (.16, (.55, .68, 1), 1.2, 48, 205))}
MOOD = {'Market': 'Day', 'AerialOldTown': 'Day', 'Temple': 'Dusk', 'Viharn': 'Dusk', 'AerialGate': 'Dusk', 'Street': 'Night'}
QUALITY = {'draft': (640, 24), 'full': (1920, 160), '2k': (2560, 160), 'print': (3840, 128)}      # picture width, samples


def node(nt, kind, **k):
    n = nt.nodes.new(kind)
    for a, v in k.items():
        setattr(n, a, v)
    return n


def day_sky(bearing, elevation):
    """Late afternoon: a scattering sky with the cloud pattern of the dusk world over it."""
    w = bpy.data.worlds.new('Day'); w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    K = nt.links.new
    sky = node(nt, 'ShaderNodeTexSky', sky_type='MULTIPLE_SCATTERING', sun_disc=False, sun_elevation=math.radians(elevation), sun_rotation=math.radians(90 - bearing), altitude=300, aerosol_density=1.6)
    tc, xyz = node(nt, 'ShaderNodeTexCoord'), node(nt, 'ShaderNodeSeparateXYZ'); K(tc.outputs['Generated'], xyz.inputs[0])
    up = node(nt, 'ShaderNodeMath', operation='MAXIMUM'); K(xyz.outputs[2], up.inputs[0]); up.inputs[1].default_value = .0
    den = node(nt, 'ShaderNodeMath', operation='ADD'); K(up.outputs[0], den.inputs[0]); den.inputs[1].default_value = .16
    flat = node(nt, 'ShaderNodeCombineXYZ')
    for i in (0, 1):
        q = node(nt, 'ShaderNodeMath', operation='DIVIDE'); K(xyz.outputs[i], q.inputs[0]); K(den.outputs[0], q.inputs[1]); K(q.outputs[0], flat.inputs[i])
    noise = node(nt, 'ShaderNodeTexNoise'); K(flat.outputs[0], noise.inputs['Vector'])
    for k, v in (('Scale', .62), ('Detail', 12), ('Roughness', .58), ('Distortion', .5)):
        noise.inputs[k].default_value = v
    r = node(nt, 'ShaderNodeValToRGB'); K(noise.outputs[0], r.inputs[0])
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .50, .70
    r.color_ramp.elements[1].color = (.8, .8, .8, 1)
    m = node(nt, 'ShaderNodeMix', data_type='RGBA'); K(r.outputs[0], m.inputs[0])
    gain = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); gain.inputs[0].default_value = 1
    K(sky.outputs[0], gain.inputs[6]); gain.inputs[7].default_value = (1.0, 1.0, 1.05, 1)
    K(gain.outputs[2], m.inputs[6]); m.inputs[7].default_value = (11, 9.6, 8.6, 1)
    bg, out = node(nt, 'ShaderNodeBackground'), node(nt, 'ShaderNodeOutputWorld')
    K(m.outputs[2], bg.inputs[0]); K(bg.outputs[0], out.inputs[0])
    return w


def night_sky(dusk):
    """The dusk world turned down to blue, with stars."""
    w = dusk.copy(); w.name = 'Night'
    nt, K = w.node_tree, w.node_tree.links.new
    bg, out = next(n for n in nt.nodes if n.type == 'BACKGROUND'), next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
    dim = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY'); dim.inputs[0].default_value = 1
    K(bg.inputs[0].links[0].from_socket, dim.inputs[6]); dim.inputs[7].default_value = (.045, .085, .20, 1)
    tc, vor = node(nt, 'ShaderNodeTexCoord'), node(nt, 'ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 260
    K(tc.outputs['Generated'], vor.inputs['Vector'])
    st = node(nt, 'ShaderNodeValToRGB'); K(vor.outputs['Distance'], st.inputs[0])
    st.color_ramp.elements[0].color, st.color_ramp.elements[1].color, st.color_ramp.elements[1].position = (.35, .37, .42, 1), (0, 0, 0, 1), .075
    add = node(nt, 'ShaderNodeMix', data_type='RGBA', blend_type='ADD'); add.inputs[0].default_value = 1
    K(dim.outputs[2], add.inputs[6]); K(st.outputs[0], add.inputs[7]); K(add.outputs[2], bg.inputs[0])
    return w


def compositor(s, name, colour, amount):
    """Aerial haze worked out from the share of each pixel that is really geometry, so leaf edges against the sky stay clean; then a soft bloom."""
    ng = bpy.data.node_groups.new('Finish ' + name, 'CompositorNodeTree')
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    K = ng.links.new

    def m(op, a, b, clamp=False):
        n = node(ng, 'ShaderNodeMath', operation=op, use_clamp=clamp)
        for k, v in zip(n.inputs, (a, b)):
            if isinstance(v, (int, float)): k.default_value = v
            else: K(v, k)
        return n.outputs[0]

    def mix(f, a, b, kind='MIX'):
        n = node(ng, 'ShaderNodeMix', data_type='RGBA', blend_type=kind)
        for k, v in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float, tuple)): k.default_value = v
            else: K(v, k)
        return n.outputs[2]
    rl = node(ng, 'CompositorNodeRLayers'); rl.scene = s      # or it would draw whichever scene is active
    sky = node(ng, 'CompositorNodeRLayers'); sky.scene = s; sky.layer = 'Sky'
    bare = node(ng, 'CompositorNodeRLayers'); bare.scene = s; bare.layer = 'Clear'      # the city without the ground mist, which would leave grain in these passes
    seen = bare.outputs['Environment']      # sky seen past the leaves; divided by the bare sky it tells how much of the pixel is open
    alpha = m('SUBTRACT', 1, m('DIVIDE', seen, m('MAXIMUM', sky.outputs['Image'], 1e-5), True), True)
    # the sky counts as mist 1, so take it out of mixed pixels before measuring the distance
    far = m('DIVIDE', m('SUBTRACT', bare.outputs['Mist'], m('SUBTRACT', 1, alpha)), m('MAXIMUM', alpha, .01), True)
    f = m('MULTIPLY', m('POWER', far, .75), amount)
    solid = mix(1., rl.outputs['Image'], seen, 'SUBTRACT')
    full = mix(1., mix(f, solid, mix(1., alpha, (*colour, 1), 'MULTIPLY')), seen, 'ADD')
    g, out = node(ng, 'CompositorNodeGlare'), node(ng, 'NodeGroupOutput')
    g.inputs['Type'].default_value = 'Bloom'
    top = 1.2 if name != 'Day' else 30
    g.inputs['Threshold'].default_value, g.inputs['Strength'].default_value, g.inputs['Size'].default_value = top, .35 if name != 'Day' else .12, .45
    K(full, g.inputs['Image']); K(g.outputs['Image'], out.inputs[0])
    return ng


def setup(S):
    """Turn scene S (dusk) into three linked scenes that share every object but the sun, sky, haze and exposure."""
    old = bpy.data.objects.get('Afterglow')
    if old: bpy.data.objects.remove(old)
    col = bpy.data.collections.new('Promo cameras'); S.collection.children.link(col)
    for n, (loc, heading, pitch, f) in SHOTS.items():
        c = bpy.data.cameras.new('Promo_' + n)
        c.sensor_width, c.lens, c.clip_end = 36, 36 * f, 6000
        if n in ('Market', 'Temple'):
            c.dof.use_dof, c.dof.focus_distance, c.dof.aperture_fstop = True, 9, 5.6
        o = bpy.data.objects.new('Promo_' + n, c); o.location = loc
        o.rotation_euler = (math.radians(90 + pitch), 0, math.radians(heading - 90)); col.objects.link(o)
    for k in (-4, 5):      # soft lamps under the ceiling of the hall, or only the altar would show
        l = bpy.data.lights.new('Hall lamp', 'AREA'); l.energy, l.color, l.size = 280, (1, .74, .46), 3
        o = bpy.data.objects.new('Hall lamp', l); o.location = (19 + .84 * k, 55.3 + .54 * k, 5.9); col.objects.link(o)
    dusk = S.world
    scenes = {'Dusk': S}
    for t in ('Day', 'Night'):
        scenes[t] = S.copy()
    for t, s in scenes.items():
        ev, colour, amount, (power, rgb, size, el, bearing) = TIMES[t]
        s.name = t
        s.world = dusk if t == 'Dusk' else day_sky(bearing, el) if t == 'Day' else night_sky(dusk)
        s.view_settings.exposure = ev; s.render.film_transparent = False
        s.world.mist_settings.start, s.world.mist_settings.depth, s.world.mist_settings.falloff = 90, 2300, 'LINEAR'
        v = s.view_layers[0]; v.use_pass_mist = v.use_pass_environment = True
        v2 = s.view_layers.new('Sky'); v2.samples = 8      # the same camera with nothing in front of it
        for c in v2.layer_collection.children: c.exclude = True
        v3 = s.view_layers.new('Clear'); v3.samples = 32; v3.use_pass_mist = v3.use_pass_environment = True
        for c in v3.layer_collection.children: c.exclude = c.name == 'Mist'
        if t == 'Day':      # sky lanterns are let go after dark
            for l in s.view_layers: l.layer_collection.children['Lanterns'].exclude = True
        s.compositing_node_group = compositor(s, t, colour, amount)
        l = bpy.data.lights.new('Sun ' + t, 'SUN'); l.energy, l.color, l.angle = power, rgb, math.radians(size)
        o = bpy.data.objects.new('Sun ' + t, l); o.rotation_euler = (math.radians(90 - el), 0, math.radians(bearing + 90))
        s.collection.objects.link(o)      # the root collection belongs to this scene alone
        s.camera = bpy.data.objects['Promo_Market']
    return scenes


def render(a):
    get = lambda k, d: a[a.index(k) + 1] if k in a else d
    q, out = get('--quality', 'full'), os.path.abspath(get('--out', 'promo'))
    width, samples = QUALITY[q]
    p = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
        try: p.compute_device_type = kind
        except TypeError: continue
        p.refresh_devices()
        if any(d.type == kind for d in p.devices): break
    os.makedirs(out, exist_ok=True)
    times, shots = get('--time', ''), get('--shot', ','.join(SHOTS)).split(',')
    for t in TIMES:
        todo = [n for n in shots if (t in times.split(',') if times else MOOD[n] == t)]
        if not todo: continue
        s = bpy.data.scenes[t]
        bpy.context.window.scene = s      # a scene that is not active is not brought up to date
        s.cycles.device = 'GPU'; s.cycles.samples = samples
        s.render.use_persistent_data = True      # the city is loaded once for all pictures of this time
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, width * 9 // 16, 100
        s.render.image_settings.file_format = 'PNG'
        for n in todo:
            if n == 'Viharn' and t != 'Dusk': continue      # lit by lamps, the same at any hour
            b = time.time(); s.camera = bpy.data.objects['Promo_' + n]
            mist = bpy.data.objects.get('GroundMist')
            if mist:      # none indoors, nor at eye level by night, where the many lamps turn it to grain; thinner for an eye standing in it
                mist.hide_render = n == 'Viharn' or t == 'Night' and s.camera.location.z < 20; mist.active_material.node_tree.nodes['Strength'].outputs[0].default_value = 1 if s.camera.location.z > 20 else .4 if t == 'Day' else .6
            s.render.filepath = os.path.join(out, f'{n}_{t}.png')
            bpy.ops.render.render(write_still=True, scene=t)
            print('SHOT', n, t, f'{width}px', round(time.time() - b), 's', flush=True)


if __name__ == '__main__':
    if 'Day' not in bpy.data.scenes: setup(bpy.context.scene)
    render(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
