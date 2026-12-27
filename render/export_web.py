"""Export the furnished room for the web walkthrough.

Writes docs/scenes/<style>.glb (furniture only; the page builds the room shell itself)
and docs/scenes/layout.json (seats to sit on and furniture footprints to walk around).

Usage: python3 render/export_web.py [board|wall] [a|b|c]
"""
import json, math, os, sys
import bpy
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb, styles

rb.EXPORT = True
args = rb.argv()
media = args[0] if args else "wall"
layout = args[1] if len(args) > 1 else "c"
out = os.path.join(rb.HERE, "..", "docs", "scenes")
os.makedirs(out, exist_ok=True)

SHELL = {"wall", "skirting", "floor", "ceiling", "lid", "under", "backstop", "winframe", "glass", "sill", "surround",
         "doorframe", "doorleaf", "doorpanel", "handle", "hall", "radiator", "portal", "world", "cam", "lamp", "pendant"}


def base(o):
    return o.name.split(".")[0]


def top(o):
    while o.parent:
        o = o.parent
    return o


def local_to_plan(pos, rot_deg, lx, ly):
    """A point given in a furniture group's own metres -> plan cm."""
    t = -math.radians(rot_deg)
    X = pos[0] * 0.01 + lx * math.cos(t) - ly * math.sin(t)
    Y = -pos[1] * 0.01 + lx * math.sin(t) + ly * math.cos(t)
    return X * 100, -Y * 100


def seat(name, pos, rot_deg, lx, ly, eye, look=None):
    x, y = local_to_plan(pos, rot_deg, lx, ly)
    if look is None:                               # look where the furniture faces (its local -y)
        fx, fy = local_to_plan(pos, rot_deg, lx, ly - 1)
        look = (fx - x, fy - y)
    return {"name": name, "x": round(x, 1), "y": round(y, 1), "eye": eye, "yaw": round(math.atan2(-look[0], -look[1]), 3)}


for i, style in enumerate(styles.STYLES):
    styles.build(style, media, layout)
    bpy.context.view_layer.update()
    keep = [o for o in bpy.data.objects if base(top(o)) not in SHELL and o.type in ('MESH', 'EMPTY')]
    if i == 0:
        blockers = []
        for e in [o for o in keep if o.parent is None and o.type == 'EMPTY']:
            pts = [c.matrix_world @ Vector(v) for c in e.children_recursive if c.type == 'MESH' for v in c.bound_box]
            if not pts:
                continue
            lo = [min(p[k] for p in pts) for k in range(3)]
            hi = [max(p[k] for p in pts) for k in range(3)]
            if hi[2] < 0.30 or lo[2] > 0.90:        # rugs, and things that hang
                continue
            blockers.append({"name": base(e), "x0": round(lo[0] * 100), "x1": round(hi[0] * 100),
                             "y0": round(-hi[1] * 100), "y1": round(-lo[1] * 100)})
        L = styles.LAYOUTS[layout]
        seats = [seat("Sofa, left seat", L["sofa"][:2], L["sofa"][2], -0.39, -0.12, 1.10),
                 seat("Sofa, right seat", L["sofa"][:2], L["sofa"][2], 0.39, -0.12, 1.10),
                 seat("Wing chair", L["wing"][:2], L["wing"][2], 0, -0.08, 1.14),
                 seat("Desk chair", L["chair"][:2], L["chair"][2], 0, 0, 1.20),
                 seat("Music bench", (98, 470), 0, 0, 0, 1.20, look=(66 - 98, 420 - 470)),
                 seat("Edge of the bed", (572, 241), 0, 0, -0.95, 1.12)]
        json.dump({"layout": layout, "seats": seats, "blockers": blockers}, open(os.path.join(out, "layout.json"), "w"), indent=1)
    for o in bpy.data.objects:
        o.select_set(o in keep)
    path = os.path.join(out, style + ".glb")
    opts = dict(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_cameras=False, export_lights=False,
                export_image_format='JPEG', export_jpeg_quality=78, export_yup=True)
    try:
        bpy.ops.export_scene.gltf(**opts)
    except TypeError as ex:
        print("retrying export with fewer options:", ex)
        for k in ("export_jpeg_quality", "export_image_format"):
            opts.pop(k, None)
        bpy.ops.export_scene.gltf(**opts)
    print(f"{style}: {os.path.getsize(path) / 1e6:.1f} MB, {len(keep)} objects")
