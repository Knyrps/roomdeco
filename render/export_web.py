"""Export the furniture for the web walkthrough.

Writes docs/scenes/<style>.glb and docs/scenes/layout.json.

Every piece (or fixed cluster of pieces) is exported once, as a named group standing at the
origin. The page moves the groups itself, so one file per style covers every arrangement:
desk by the door or at the windows, sofa at the shelf or at the windows, and so on.
layout.json lists each group's footprint (to walk around it) and where one can sit.

Usage: python3 render/export_web.py [style ...]      (default: plan)
"""
import json, math, os, sys
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb, styles
from rb import empty, paint, textured, Frame
from styles import fabric

rb.EXPORT = True
out = os.path.join(rb.HERE, "..", "docs", "scenes")
os.makedirs(out, exist_ok=True)


def put(child, parent, lx=0.0, ly=0.0, z=0.0, rot_deg=0.0):
    """Stand a piece on/next to another one, in the parent's own metres (front = -y)."""
    child.parent = parent
    child.location = (lx, ly, z)
    child.rotation_euler = (0, 0, -math.radians(rot_deg))
    return child


def build_parts(style):
    """Create every group at the origin; returns {name: empty} and the names of fixed clusters."""
    s = styles.STYLES[style]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rb._mats.clear()
    wood = textured("wood", s["wood"], scale=0.9, value=s["wood_value"], rough_mul=0.9)
    white = paint("lacquer", "#f3f1ec", 0.35)
    metal = paint("metal", s["metal"], 0.35, metal=1.0)
    books = [paint("book%d" % i, c, 0.7) for i, c in enumerate(["#e9e2d0", "#3b3835", "#a9856a", "#7f8f86", "#c9b79a", "#5b6b73", "#d7cdbd"])]
    covers = [paint("lp%d" % i, c, 0.6) for i, c in enumerate(["#e9e2d0", "#22201f", "#b5533c", "#3f5f5a", "#d9a066", "#f4f1ea", "#5b6b73"])]
    body = white if style == "nordic" else wood
    legs = metal if style != "nordic" else wood
    lampbase = paint("lampbase", "#e8e1d4", 0.4) if style != "retro" else metal
    boxfab = fabric("hifibox", s["box"], mix=0.85)
    G, fixed = {}, []

    def add(name, e):
        e.name = "g_" + name          # prefixed, so no part inside a piece can share a group's name
        G[name] = e
        return e

    def cluster(name, before):
        """Gather everything created since `before` under one group that stays where it was built."""
        e = empty(name)
        for o in [o for o in bpy.data.objects if o not in before and o.parent is None and o is not e]:
            o.parent = e
        fixed.append(name)
        return add(name, e)

    add("kallax", styles.kallax(white, fabric("drona", s.get("kallax_box", s["box"]), mix=0.85), books, wood))
    add("sofa", styles.sofa(fabric("sofa", "#2f3d2b", "rough_linen", 0.92), s["cushions"]))
    add("bed", styles.bed(fabric("bedframe", "#3a3836", mix=0.92), fabric("sheet", "#f5f3ef", mix=0.85), fabric("duvet", s["duvet"], mix=0.85),
                          fabric("bedpillow", s["pillow"], "wool_boucle", 0.8), fabric("throw", s["throw"], "poly_wool_herringbone", 0.75, 0.25)))
    add("wing", styles.wing_chair(textured("wingchair", "poly_wool_herringbone", scale=0.22, tint="#d8ccb4", tint_mix=0.35, value=1.15), paint("chairleg", "#3a2a1f", 0.5)))
    add("chair", styles.office_chair())
    desk = add("desk", styles.desk())
    put(rb.model("desk_lamp_arm_01", 0, 0), desk, -0.85, 0.06, 0.75, 200)

    malm = add("malm", styles.malm(white))                      # free-standing dresser, with a lamp and a vase
    put(styles.table_lamp(0, 0, 0, s["lamp_shade"], lampbase), malm, 0.56, 0, 0.78)
    put(rb.model("ceramic_vase_01", 0, 0, scale=0.8), malm, -0.58, 0, 0.78)

    add("wardrobe3", styles.wardrobe(paint("wardrobe", s["wardrobe"], 0.4), metal))
    add("wardrobe4", styles.wardrobe(paint("wardrobe", s["wardrobe"], 0.4), metal, w=2.00, doors=4))

    rug_asset, rug_col, rug_mix = s["rug"]
    rug = add("rug", empty("rug"))
    rb.lbox("rugmesh", (0, 0, 0.007), (2.40, 1.70, 0.014), textured("rugmat", rug_asset, scale=0.6, tint=rug_col, tint_mix=rug_mix), rug, 0.005)
    add("table", styles.round_table(wood, metal) if s["table"] == "round" else rb.model(s["table"], 0, 0))
    add("plant1", rb.model("potted_plant_01", 0, 0))
    add("plant2", rb.model("potted_plant_02", 0, 0, scale=0.85))

    # TV wall, four versions
    tva = add("tvA", styles.lowboard(body, wood, legs, slatted=(style == "retro")))            # low board
    put(styles.tv(), tva, -0.10, 0.03, 0.50)
    put(styles.turntable(), tva, 0.76, -0.01, 0.50)
    put(styles.records(covers), tva, -0.82, -0.01, 0.50, 90)
    put(styles.speaker(), tva, 1.20, 0.01)
    put(styles.speaker(), tva, -1.22, 0.01)
    board = styles.lowboard(body, wood, legs, w=1.40, h=0.45, doors=3, slatted=(style == "retro"))
    add("tvB", styles.hifi_wall(body, boxfab, covers, books, wood, board))                     # record towers + board
    add("tvC", styles.hifi_wall(body, boxfab, covers, books, wood, styles.malm(white), 1.60, 0.78))   # towers + dresser
    tvd = add("tvD", empty("tvD"))                                                             # dresser alone
    put(styles.malm(white), tvd)
    put(styles.tv(), tvd, 0, 0, 0.78)
    put(styles.speaker(), tvd, 1.0, 0.01)
    put(styles.speaker(), tvd, -1.0, 0.01)

    # clusters that never move, built at their real place in the room
    before = set(bpy.data.objects)
    styles.place(styles.music_stand(), 66, 420, -30)
    styles.place(styles.stool(), 98, 470, 60)
    styles.floor_lamp(34, 490, s["lamp_shade"], metal)
    cluster("music", before)

    before = set(bpy.data.objects)
    styles.place(styles.side_table(wood, metal, 0.19, 0.48), 453, 158)
    styles.table_lamp(453, 158, 49, s["lamp_shade"], metal, 0.85)
    notch = Frame("C", "D")
    styles.art(notch, 562 - 394 - 32, 172, 50, 70, wood, s["art"], 3)
    styles.art(notch, 562 - 394 + 32, 172, 50, 70, wood, s["art"][1:] + s["art"][:1], 4)
    cluster("nookside", before)

    before = set(bpy.data.objects)
    long_wall = Frame("E", "F")
    styles.art(long_wall, 661 - 296, 170, 50, 70, wood, s["art"], 1)
    styles.art(long_wall, 661 - 352, 170, 50, 70, wood, s["art"][::-1], 2)
    cluster("art_long", before)
    fixed.remove("art_long")                    # this one slides along the wall, but never blocks the floor

    before = set(bpy.data.objects)
    styles.place(styles.drying_rack(textured("rackwood", "white_oak_veneer", scale=0.9, value=1.5), paint("rackrope", "#f1efe9", 0.8), metal), *styles.RACK, z=rb.CEIL)
    cluster("rack", before)

    before = set(bpy.data.objects)
    styles.curtains(rb.sheer("curtain", s["curtain"], 0.42), metal if style != "nordic" else white)
    cluster("curtains", before)
    return G, fixed


def footprint(root, meshes):
    """Floor rectangle taken up by some meshes, in the root group's own metres; None if it does not block walking."""
    inv = root.matrix_world.inverted()
    pts = [inv @ (m.matrix_world @ Vector(v)) for m in meshes for v in m.bound_box]
    if not pts:
        return None
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    if hi[2] < 0.30 or lo[2] > 0.90:            # rugs, and things that hang on the wall
        return None
    return [round(lo[0], 3), round(hi[0], 3), round(lo[1], 3), round(hi[1], 3)]


def meshes_under(o):
    return ([o] if o.type == 'MESH' else []) + [c for c in o.children_recursive if c.type == 'MESH']


# Names for the individual things inside a group, so the page can tell what was tapped.
ITEMS = {"tv": "tv", "turntable": "turntable", "speaker": "speaker", "cubeunit": "cubes", "lowboard": "tvboard", "records": "records",
         "musicstand": "musicstand", "bench": "bench", "floorlamp": "floorlamp", "tablelamp": "tablelamp", "sidetable": "sidetable",
         "malm": "dresser", "desk_lamp_arm_01": "desklamp", "ceramic_vase_01": "vase", "rack": "rack"}

for i, style in enumerate(rb.argv() or ["plan"]):
    G, fixed = build_parts(style)
    for o in bpy.data.objects:
        if o.type == 'EMPTY' and not o.name.startswith("g_") and o.name.split(".")[0] in ITEMS:
            o.name = "i_" + ITEMS[o.name.split(".")[0]]
    bpy.context.view_layer.update()
    if i == 0:
        groups = {}
        for name, e in G.items():
            if name in ("curtains", "art_long", "chair", "rack"):   # the desk chair rolls out of the way
                rects = []
            elif name.startswith("plant"):                  # only the pot blocks, not the leaves
                rects = [[-0.18, 0.18, -0.18, 0.18]]
            elif name == "desk":                            # the lamp arm reaches past the top
                rects = [[-1.0, 1.0, -0.4, 0.4]]
            elif name in fixed:                 # one rectangle per piece, so the gaps between them stay walkable
                rects = [r for r in (footprint(e, meshes_under(c)) for c in e.children) if r]
            else:
                rects = [r for r in [footprint(e, meshes_under(e))] if r]
            groups[name] = rects
        seats = [
            {"name": "Sofa, left seat", "group": "sofa", "lx": -0.39, "ly": -0.12, "eye": 1.18},
            {"name": "Sofa, right seat", "group": "sofa", "lx": 0.39, "ly": -0.12, "eye": 1.18},
            {"name": "Wing chair", "group": "wing", "lx": 0, "ly": -0.08, "eye": 1.22},
            {"name": "Desk chair", "group": "chair", "lx": 0, "ly": 0, "eye": 1.31},
            {"name": "Music bench", "x": 98, "y": 470, "look": [66 - 98, 420 - 470], "eye": 1.31},
            {"name": "Edge of the bed", "x": 562, "y": 336, "look": [0, 1], "eye": 1.20},
        ]
        json.dump({"groups": groups, "seats": seats}, open(os.path.join(out, "layout.json"), "w"), indent=1)
    for img in bpy.data.images:                      # small textures: this is a walkthrough, not a render
        if img.size[0] > 512:
            img.scale(512, 512 * img.size[1] // img.size[0])
    path = os.path.join(out, style + ".glb")
    opts = dict(filepath=path, export_format='GLB', export_apply=True, export_cameras=False, export_lights=False,
                export_image_format='JPEG', export_jpeg_quality=72, export_yup=True,
                export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)
    try:
        bpy.ops.export_scene.gltf(**opts)
    except TypeError as ex:
        print("retrying export with fewer options:", ex)
        for k in ("export_jpeg_quality", "export_image_format", "export_draco_mesh_compression_enable", "export_draco_mesh_compression_level"):
            opts.pop(k, None)
        bpy.ops.export_scene.gltf(**opts)
    raw = os.path.getsize(path) / 1e6
    # Shrink it for phones: fewer triangles, then mesh compression (the page decodes it with three's
    # MeshoptDecoder). Needs Node.js; without it the uncompressed file still works.
    import shutil, subprocess, tempfile
    if shutil.which("npx"):
        tmp = tempfile.mkdtemp()
        try:
            subprocess.run(["npx", "--yes", "@gltf-transform/cli", "simplify", path, tmp + "/s.glb", "--ratio", "0.5", "--error", "0.002"], check=True, capture_output=True)
            subprocess.run(["npx", "--yes", "@gltf-transform/cli", "meshopt", tmp + "/s.glb", path], check=True, capture_output=True)
        except Exception as ex:
            print("compression skipped:", ex)
    print(f"{style}: {raw:.1f} MB exported, {os.path.getsize(path) / 1e6:.1f} MB after compression, groups: {', '.join(G)}")
