"""Room builder for Blender: shell from docs/room.json plus furniture helpers.

Plan coordinates are centimetres with y pointing down the page (as in floorplan.py).
World coordinates are metres: plan x -> +X, plan y -> -Y, up -> +Z.
"""
import bpy, bmesh, json, math, os, random, sys
import numpy as np
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assets

HERE = os.path.dirname(os.path.abspath(__file__))
ROOM = json.load(open(os.path.join(HERE, "..", "docs", "room.json")))
CEIL = ROOM["ceiling"]
CORNER = {k: Vector(v) for k, v in ROOM["corners"].items()}


def W(x, y, z=0.0):
    """Plan cm -> world m."""
    return Vector((x * 0.01, -y * 0.01, z * 0.01))


def srgb(hex_):
    h = hex_.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]


# ---- materials ----------------------------------------------------------------
_mats = {}


def _new(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m, m.node_tree.nodes, m.node_tree.links


def _bsdf(nodes):
    return next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')


def paint(name, color, rough=0.9, metal=0.0, bump=0.0, bump_scale=300.0, sheen=0.0, emit=0.0):
    if EXPORT:
        bump = 0.0
    key = ("paint", name, color, rough, metal, bump, sheen, emit)
    if key in _mats:
        return _mats[key]
    m, n, l = _new(name)
    b = _bsdf(n)
    b.inputs["Base Color"].default_value = srgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    if emit:
        b.inputs["Emission Color"].default_value = srgb(color)
        b.inputs["Emission Strength"].default_value = emit
    if bump:
        tc = n.new("ShaderNodeTexCoord")
        noise = n.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        noise.inputs["Detail"].default_value = 4
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.002
        l.new(tc.outputs["Object"], noise.inputs["Vector"])
        l.new(noise.outputs["Fac"], bp.inputs["Height"])
        l.new(bp.outputs["Normal"], b.inputs["Normal"])
    _mats[key] = m
    return m


EXPORT = False       # True while building scenes for the web walkthrough: plain colours instead of
                     # box-projected textures and custom shaders, which glTF cannot carry
_avg = {}


def _average_color(asset, res="2k"):
    """Mean colour of a texture's diffuse map, linear RGB."""
    if asset not in _avg:
        img = bpy.data.images.load(assets.texture(asset, res, ("Diffuse",))["Diffuse"], check_existing=True)
        px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        c = px.reshape(-1, 4)[::97, :3].mean(axis=0)
        _avg[asset] = [float(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c]
    return _avg[asset]


def _flat(name, asset, tint, tint_mix, value, rough=0.8):
    key = ("flat", name, asset, tint, tint_mix, value)
    if key in _mats:
        return _mats[key]
    c = [min(1.0, x * value) for x in _average_color(asset)]
    if tint:
        t = srgb(tint)
        c = [a * b for a, b in zip(c, t)] if tint_mix <= 0 else [a + (b - a) * tint_mix for a, b in zip(c, t)]
    m, n, l = _new(name)
    b = _bsdf(n)
    b.inputs["Base Color"].default_value = c[:3] + [1.0]
    b.inputs["Roughness"].default_value = rough
    _mats[key] = m
    return m


def textured(name, asset, scale=1.0, tint=None, tint_mix=0.0, rough_mul=1.0, bump=1.0, res="2k", rot=0.0, value=1.0):
    """Poly Haven PBR texture, box-projected in object space (scale = metres per tile)."""
    if EXPORT:
        return _flat(name, asset, tint, tint_mix, value)
    key = ("tex", name, asset, scale, tint, tint_mix, rough_mul, rot, value)
    if key in _mats:
        return _mats[key]
    maps = assets.texture(asset, res)
    m, n, l = _new(name)
    b = _bsdf(n)
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / scale,) * 3
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])

    def img(path, data=False):
        t = n.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        t.projection = 'BOX'
        t.projection_blend = 0.2
        if data:
            t.image.colorspace_settings.name = 'Non-Color'
        l.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    d = img(maps["Diffuse"])
    hsv = n.new("ShaderNodeHueSaturation")
    hsv.inputs["Value"].default_value = value
    l.new(d.outputs["Color"], hsv.inputs["Color"])
    col = hsv.outputs["Color"]
    if tint:
        mix = n.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY' if tint_mix <= 0 else 'MIX'
        mix.inputs["Factor"].default_value = 1.0 if tint_mix <= 0 else tint_mix
        l.new(col, mix.inputs["A"])
        mix.inputs["B"].default_value = srgb(tint)
        col = mix.outputs["Result"]
    l.new(col, b.inputs["Base Color"])
    if "Rough" in maps:
        r = img(maps["Rough"], True)
        mul = n.new("ShaderNodeMath")
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = rough_mul
        mul.use_clamp = True
        l.new(r.outputs["Color"], mul.inputs[0])
        l.new(mul.outputs["Value"], b.inputs["Roughness"])
    if "nor_gl" in maps and bump:
        nm = img(maps["nor_gl"], True)
        nn = n.new("ShaderNodeNormalMap")
        nn.inputs["Strength"].default_value = bump
        l.new(nm.outputs["Color"], nn.inputs["Color"])
        l.new(nn.outputs["Normal"], b.inputs["Normal"])
    _mats[key] = m
    return m


def glass():
    if "glass" in _mats:
        return _mats["glass"]
    m, n, l = _new("glass")
    out = next(x for x in n if x.type == 'OUTPUT_MATERIAL')
    for x in list(n):
        if x.type == 'BSDF_PRINCIPLED':
            n.remove(x)
    tr = n.new("ShaderNodeBsdfTransparent")
    gl = n.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.02
    lp = n.new("ShaderNodeLightPath")
    fr = n.new("ShaderNodeFresnel")
    mul = n.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    l.new(lp.outputs["Is Camera Ray"], mul.inputs[0])
    l.new(fr.outputs["Fac"], mul.inputs[1])
    mix = n.new("ShaderNodeMixShader")
    l.new(mul.outputs["Value"], mix.inputs["Fac"])
    l.new(tr.outputs["BSDF"], mix.inputs[1])
    l.new(gl.outputs["BSDF"], mix.inputs[2])
    l.new(mix.outputs["Shader"], out.inputs["Surface"])
    _mats["glass"] = m
    return m


def sheer(name, color, translucency=0.5):
    key = ("sheer", color, translucency)
    if key in _mats:
        return _mats[key]
    if EXPORT:
        m, n, l = _new(name)
        b = _bsdf(n)
        b.inputs["Base Color"].default_value = srgb(color)
        b.inputs["Roughness"].default_value = 0.95
        b.inputs["Alpha"].default_value = 0.82
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        _mats[key] = m
        return m
    m, n, l = _new(name)
    out = next(x for x in n if x.type == 'OUTPUT_MATERIAL')
    b = _bsdf(n)
    b.inputs["Base Color"].default_value = srgb(color)
    b.inputs["Roughness"].default_value = 0.95
    tl = n.new("ShaderNodeBsdfTranslucent")
    tl.inputs["Color"].default_value = srgb(color)
    mix = n.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = translucency
    l.new(b.outputs["BSDF"], mix.inputs[1])
    l.new(tl.outputs["BSDF"], mix.inputs[2])
    l.new(mix.outputs["Shader"], out.inputs["Surface"])
    _mats[key] = m
    return m


# ---- mesh helpers -------------------------------------------------------------
def _obj(name, verts, faces, mats, face_mats=None, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if face_mats:
        for p, i in zip(me.polygons, face_mats):
            p.material_index = i
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


BOX_FACES = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 3, 7, 4)]


def bevel(o, width=0.006, segments=3):
    b = o.modifiers.new("bevel", 'BEVEL')
    b.width = width
    b.segments = 1 if EXPORT else segments
    b.limit_method = 'ANGLE'
    for p in o.data.polygons:
        p.use_smooth = True
    try:
        o.modifiers.new("wn", 'WEIGHTED_NORMAL').keep_sharp = True
    except Exception:
        pass
    return o


def lbox(name, c, s, mat, parent=None, bev=0.006, rot=None):
    """Box in local/world metres: centre c, size s."""
    hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
    v = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz), (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    o = _obj(name, v, BOX_FACES, [mat], parent=parent)
    o.location = c
    if rot:
        o.rotation_euler = rot
    if bev:
        bevel(o, min(bev, min(s) * 0.45))
    return o


def cyl(name, c, r, h, mat, parent=None, segs=40, rot=None, r2=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r if r2 is None else r2, depth=h)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = c
    if rot:
        o.rotation_euler = rot
    if parent:
        o.parent = parent
    if smooth:
        for p in me.polygons:
            p.use_smooth = len(p.vertices) == 4
    return o


def sphere(name, c, r, mat, parent=None, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=20, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = c
    o.scale = scale
    if parent:
        o.parent = parent
    return o


def soft(name, c, s, mat, parent=None, puff=0.35, rot=None, seed=0, wrinkle=0.0):
    """A cushion: subdivided, rounded box."""
    o = lbox(name, c, s, mat, parent, bev=0, rot=rot)
    sub = o.modifiers.new("sub", 'SUBSURF')
    sub.levels = sub.render_levels = 1 if EXPORT else 3
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=2, use_grid_fill=True)
    for v in bm.verts:                      # keep corners rounder, faces fuller
        k = 1 - puff * (abs(v.co.x) / (s[0] / 2)) ** 2 * (abs(v.co.y) / (s[1] / 2)) ** 2 * 0.5
        v.co.z *= k
    bm.to_mesh(o.data)
    bm.free()
    for p in o.data.polygons:
        p.use_smooth = True
    if wrinkle:
        tex = bpy.data.textures.new(name + "_n", 'CLOUDS')
        tex.noise_scale = 0.25
        d = o.modifiers.new("disp", 'DISPLACE')
        d.texture = tex
        d.strength = wrinkle
        d.texture_coords = 'GLOBAL'
    return o


def empty(name):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    return e


def place(e, x, y, rot_deg=0.0, z=0.0, scale=1.0):
    """Put a furniture group at plan position (cm); rot is clockwise on the plan."""
    e.location = W(x, y, z)
    e.rotation_euler = (0, 0, -math.radians(rot_deg))
    e.scale = (scale,) * 3
    return e


def model(asset, x, y, rot_deg=0.0, z=0.0, scale=1.0, res="1k"):
    path = assets.model(asset, res)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    e = empty(asset)
    for o in new:
        if o.parent is None:
            o.parent = e
    return place(e, x, y, rot_deg, z, scale)


# ---- wall frame ---------------------------------------------------------------
class Frame:
    """u runs along the wall (cm from its start corner), v points out of the room, z up."""

    def __init__(self, a, b):
        self.p, self.q = CORNER[a], CORNER[b]
        d = self.q - self.p
        self.L = d.length
        self.d = d.normalized()
        self.n = Vector((self.d.y, -self.d.x))

    def pt(self, u, v, z):
        p = self.p + self.d * u + self.n * v
        return W(p.x, p.y, z)

    def slab(self, name, u0, u1, v0, v1, z0, z1, mat, inner=None, bev=0.0):
        if u1 - u0 < 0.01 or z1 - z0 < 0.01:
            return None
        v = [self.pt(u0, v0, z0), self.pt(u1, v0, z0), self.pt(u1, v1, z0), self.pt(u0, v1, z0),
             self.pt(u0, v0, z1), self.pt(u1, v0, z1), self.pt(u1, v1, z1), self.pt(u0, v1, z1)]
        fm = None
        mats = [mat]
        if inner is not None:
            mats = [mat, inner]
            fm = [0, 0, 1, 0, 0, 0]          # face (0,1,5,4) lies at v0 = the room side
        o = _obj(name, v, BOX_FACES, mats, fm)
        if bev:
            bevel(o, bev)
        return o


WALLS = {w["from"] + w["to"]: w for w in ROOM["walls"]}


def thickness(w):
    return 36.0 if w["exterior"] else 14.0


def build_shell(wall_colors, floor_mat, trim="#f1ede4", frame_override=None, ceiling="#f7f6f3"):
    """wall_colors maps the room.json colour groups ('white', 'yellow') to hex colours."""
    names = list(ROOM["corners"])
    pts = [CORNER[n] for n in names]

    def reflex(i):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
        return (b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x) < 0

    plaster = paint("plaster", "#f1eee8", 0.95)
    trim_m = paint("trim", trim, 0.5)
    walls = ROOM["walls"]
    for i, w in enumerate(walls):
        f = Frame(w["from"], w["to"])
        t = thickness(w)
        inner = paint("wall_" + w["color"], wall_colors[w["color"]], 0.93, bump=0.15, bump_scale=120)
        u0 = 0.2 if reflex(names.index(w["from"])) else 0.0
        u1 = f.L - 0.2 if reflex(names.index(w["to"])) else f.L + thickness(walls[(i + 1) % len(walls)])
        u = u0
        for o in sorted(w["openings"], key=lambda o: o["start"]):
            f.slab("wall", u, o["start"], 0, t, 0, CEIL, plaster, inner)
            f.slab("wall", o["start"], o["end"], 0, t, 0, o["sill"], plaster, inner)
            f.slab("wall", o["start"], o["end"], 0, t, o["head"], CEIL, plaster, inner)
            u = o["end"]
            if o["type"] == "window":
                _window(f, t, o, frame_override)
            else:
                _door(f, t, o, trim_m)
        f.slab("wall", u, u1, 0, t, 0, CEIL, plaster, inner)
        # skirting
        s = 0.0
        gaps = [(o["frameStart"], o["frameEnd"]) for o in w["openings"] if o["type"] == "door"] + [(f.L, f.L)]
        for a, b in gaps:
            f.slab("skirting", s, a, -1.4, 0, 0, 8, paint("skirting", "#f4f2ed", 0.45), bev=0.003)
            s = b
    for fx in ROOM["fixtures"]:
        if fx["type"] != "radiator":
            continue
        f = Frame(fx["wall"][0], fx["wall"][1])
        m = paint("radiator", "#f3f1ec", 0.35)
        ribs = max(4, round(fx["w"] / 6))
        for k in range(ribs):
            uc = fx["along"] - fx["w"] / 2 + (k + 0.5) * fx["w"] / ribs
            hw = fx["w"] / ribs * 0.36
            f.slab("radiator", uc - hw, uc + hw, -fx["d"] - 4, -4, fx["z"], fx["z"] + fx["h"], m, bev=0.008)
    # floor and ceiling
    v = [W(p.x, p.y, 0) for p in pts]
    _obj("floor", v, [tuple(range(len(v)))], [floor_mat])
    v = [W(p.x, p.y, CEIL) for p in pts]
    _obj("ceiling", v, [tuple(range(len(v)))], [paint("ceiling", ceiling, 0.95)])
    # a lid and an outer floor so no light leaks in around the shell
    lid = paint("lid", "#888888", 1.0)
    _obj("lid", [W(-80, -80, CEIL + 1), W(760, -80, CEIL + 1), W(760, 600, CEIL + 1), W(-80, 600, CEIL + 1)], [(0, 1, 2, 3)], [lid])
    _obj("under", [W(-80, -80, -1), W(760, -80, -1), W(760, 600, -1), W(-80, 600, -1)], [(0, 1, 2, 3)], [lid])
    # the notch (outside the room) needs closing walls so the lid edge cannot leak
    _obj("backstop", [W(-80, -80, 0), W(760, -80, 0), W(760, -80, CEIL), W(-80, -80, CEIL)], [(0, 1, 2, 3)], [lid])


def _window(f, t, o, frame_override):
    a, b, z0, z1 = o["start"], o["end"], o["sill"], o["head"]
    col = frame_override or ("#5a3b27" if o.get("frame") == "brown" else "#f2f0ea")
    fm = paint("winframe" + col, col, 0.45)
    white = paint("winwhite", "#f2f0ea", 0.45)
    v0, v1, fw = t * 0.5, t * 0.5 + 7, 7
    mid = (a + b) / 2
    for u0, u1, y0, y1 in [(a, b, z0, z0 + fw), (a, b, z1 - fw, z1), (a, a + fw, z0, z1), (b - fw, b, z0, z1), (mid - 4.5, mid + 4.5, z0, z1)]:
        f.slab("winframe", u0, u1, v0, v1, y0, y1, fm, bev=0.004)
    f.slab("glass", a + fw, b - fw, v0 + 3, v0 + 3.6, z0 + fw, z1 - fw, glass())
    f.slab("sill", a - 3, b + 3, -5, v0, z0 - 3, z0, white, bev=0.004)
    for u0, u1, y0, y1 in [(a - 7, b + 7, z1, z1 + 7), (a - 7, a, z0, z1), (b, b + 7, z0, z1)]:
        f.slab("surround", u0, u1, -2, 0, y0, y1, white, bev=0.004)
    # light portal just outside the opening
    L = bpy.data.lights.new("portal", 'AREA')
    L.shape = 'RECTANGLE'
    L.size = (b - a) * 0.01
    L.size_y = (z1 - z0) * 0.01
    L.cycles.is_portal = True
    lo = bpy.data.objects.new("portal", L)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = f.pt(mid, t + 2, (z0 + z1) / 2)
    inward = Vector((-f.n.x, f.n.y, 0))          # plan normal -> world, pointing into the room
    lo.rotation_euler = inward.to_track_quat('-Z', 'Z').to_euler()


def _door(f, t, o, trim_m):
    a, b, z1 = o["start"], o["end"], o["head"]
    fa, fb = o["frameStart"], o["frameEnd"]
    top = fb - b
    mid = (a + b) / 2
    f.slab("doorframe", fa, a, -3.5, 0, 0, z1 + top, trim_m, bev=0.008)
    f.slab("doorframe", b, fb, -3.5, 0, 0, z1 + top, trim_m, bev=0.008)
    f.slab("doorframe", a, b, -3.5, 0, z1, z1 + top, trim_m, bev=0.008)
    f.slab("doorleaf", a, b, 1, 5.5, 0, z1, trim_m)
    pw = (b - a) - 20
    for u0, u1, y0, y1 in [(mid - pw / 2, mid + pw / 2, z1 - 48, z1 - 12), (mid - pw / 2, mid - 3, z1 - 141, z1 - 59),
                           (mid + 3, mid + pw / 2, z1 - 141, z1 - 59), (mid - pw / 2, mid + pw / 2, 16, 52)]:
        f.slab("doorpanel", u0, u1, -0.4, 1, y0, y1, trim_m, bev=0.006)
    f.slab("handle", b - 16, b - 4, -5, -2.5, 104, 106, paint("brass", "#b08d3c", 0.3, metal=1.0), bev=0.004)
    f.slab("hall", fa - 20, fb + 20, t + 1, t + 2, 0, CEIL, paint("hall", "#2a2a2a", 1.0))   # nothing shows behind the door


# ---- world, camera, render -----------------------------------------------------
def setup_world(strength=1.0, sun_from=(-0.45, -1.0), hdri="kloofendal_48d_partly_cloudy_puresky"):
    """HDRI sky, turned so that the sun comes from plan direction sun_from (world x, y)."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("world")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    n, l = w.node_tree.nodes, w.node_tree.links
    bg = next(x for x in n if x.type == 'BACKGROUND')
    env = n.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(assets.hdri(hdri, "2k"))
    px = np.empty(env.image.size[0] * env.image.size[1] * 4, dtype=np.float32)
    env.image.pixels.foreach_get(px)
    lum = px.reshape(env.image.size[1], env.image.size[0], 4)[:, :, :3].sum(axis=2)
    iy, ix = np.unravel_index(np.argmax(lum), lum.shape)
    phi = (ix / lum.shape[1] - 0.5) * 2 * math.pi
    sun_az = math.atan2(math.sin(phi), -math.cos(phi))
    want = math.atan2(sun_from[1], sun_from[0])
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, want - sun_az)
    l.new(tc.outputs["Generated"], mp.inputs["Vector"])
    l.new(mp.outputs["Vector"], env.inputs["Vector"])
    l.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    print(f"sun elevation {math.degrees((iy / lum.shape[0] - 0.5) * math.pi):.0f} deg")


def camera(x, y, z, tx, ty, tz, lens=18.0):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_start = 0.05
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    cam.location = W(x, y, z)
    cam.rotation_euler = (W(tx, ty, tz) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam
    return cam


def lamp_light(x, y, z, watts=20.0, color=(1.0, 0.78, 0.55), radius=0.06):
    L = bpy.data.lights.new("lamp", 'POINT')
    L.energy = watts
    L.color = color
    L.shadow_soft_size = radius
    o = bpy.data.objects.new("lamp", L)
    bpy.context.scene.collection.objects.link(o)
    o.location = W(x, y, z)
    return o


def argv():
    """Script arguments, whether started as `python3 x.py ...` or `blender -b -P x.py -- ...`."""
    a = sys.argv
    return a[a.index("--") + 1:] if "--" in a else a[1:]


def enable_gpu():
    """Use the graphics card for Cycles when there is one; otherwise stay on the CPU."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
            except Exception:
                continue
            (getattr(prefs, "refresh_devices", None) or prefs.get_devices)()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                bpy.context.scene.cycles.device = 'GPU'
                return kind
        prefs.compute_device_type = 'NONE'
    except Exception as ex:
        print("GPU check failed:", ex)
    return None


def render(path, res=(1600, 900), samples=256, exposure=2.7):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    print("render device:", enable_gpu() or "CPU")
    c = sc.cycles
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = True
    c.max_bounces = 8
    c.diffuse_bounces = 4
    c.glossy_bounces = 4
    c.transmission_bounces = 6
    c.transparent_max_bounces = 8
    c.sample_clamp_indirect = 8.0
    c.caustics_reflective = c.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.threads_mode = 'AUTO'
    vs = sc.view_settings
    try:
        vs.view_transform = 'AgX'
        vs.look = 'AgX - Medium High Contrast'
    except Exception as ex:
        print("view transform fallback:", ex)
    vs.exposure = exposure
    if path.lower().endswith((".jpg", ".jpeg")):
        sc.render.image_settings.file_format = 'JPEG'
        sc.render.image_settings.quality = 92
    else:
        sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
