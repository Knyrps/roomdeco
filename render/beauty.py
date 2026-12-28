"""Beauty shots of the room with the products chosen in the walkthrough.

The furniture comes from the web app itself: tests/export_choices.js writes the furnished room, with the chosen
product stand-ins in place, to render/beauty/scene.glb. This script puts that into the measured room shell
(textured floor, windows, daylight) and renders it with Cycles.

    python3 render/beauty.py <view> <out.jpg> [samples] [width]

Views: lounge, sofa, hifi, practice, desk, nook, media, and top (the floor plan, 4:5).

Evening: set LIGHTS to what is switched on, e.g. LIGHTS=tv,sign,floor (any of pendant, floor, desk, bedside,
dresser, tv, sign, pc). The daylight goes, only those lamps light the room.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import rb
from rb import textured

VIEWS = {  # camera x, y, height (plan cm), target x, y, height, lens
    "lounge": ((38, 105, 152), (430, 395, 85), 15.5),
    "sofa": ((318, 236, 112), (10, 244, 78), 19),
    "hifi": ((292, 128, 150), (15, 285, 75), 15.5),
    "practice": ((262, 318, 148), (28, 462, 72), 18),
    "desk": ((306, 268, 152), (282, 512, 92), 17),
    "nook": ((408, 428, 150), (600, 215, 75), 15.5),
    "media": ((397, 418, 150), (55, 170, 90), 15.5),
    "dresser": ((268, 262, 138), (268, 0, 118), 17),
    "board": ((228, 242, 108), (10, 242, 84), 20),
    "corner": ((120, 250, 150), (325, 35, 112), 17),
}

if __name__ == "__main__":
    args = rb.argv()
    view, out = args[0], args[1]
    samples = int(args[2]) if len(args) > 2 else 96
    width = int(args[3]) if len(args) > 3 else 1600
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rb._mats.clear()
    floor = textured("floor", "laminate_floor_02", scale=1.6, rough_mul=0.9, value=1.6, tint="#dcc8a6", tint_mix=0.5)     # pale wood, as in the real room
    rb.build_shell({"white": "#f4f1ea", "yellow": "#f4f1ea"}, floor, frame_override="#f2f0ea")
    NIGHT = "LIGHTS" in os.environ
    ON = set(x.strip() for x in os.environ.get("LIGHTS", "").split(",") if x.strip())
    if NIGHT:                                         # evening: a plain dark-blue sky, no sun
        w = bpy.data.worlds.new("dusk"); bpy.context.scene.world = w; w.use_nodes = True
        bg = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND')
        bg.inputs["Color"].default_value = (0.012, 0.022, 0.06, 1); bg.inputs["Strength"].default_value = 0.12
    else:
        rb.setup_world(1.0)
    SCENE = os.environ.get("SCENE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "beauty")      # folder with scene.glb and scene_lamps.json
    bpy.ops.import_scene.gltf(filepath=os.path.join(SCENE, "scene.glb"))
    if os.environ.get("EXTRA"):                       # a try-out: a script that moves or adds things before the picture is taken
        bpy.context.view_layer.update()
        exec(open(os.environ["EXTRA"]).read())
    for m in bpy.data.materials:                      # flat web colours: give them a believable surface
        if not m.use_nodes:
            continue
        b = m.node_tree.nodes.get("Principled BSDF")
        if b and b.inputs["Metallic"].default_value < 0.5 and not b.inputs["Roughness"].is_linked:
            b.inputs["Roughness"].default_value = max(0.45, b.inputs["Roughness"].default_value)
    for o in bpy.data.objects:                        # curtains let daylight through, as in the other renders
        if o.type == "MESH" and o.name.lower().startswith("curtain") and o.data.materials:
            b = o.data.materials[0].node_tree.nodes.get("Principled BSDF")
            c = b.inputs["Base Color"].default_value if b else (0.8, 0.75, 0.68, 1)
            to8 = lambda v: round(255 * ((0.45 * v + 0.55) ** (1 / 2.2)))     # sheers read lighter with light behind them
            o.data.materials[0] = rb.sheer("sheer_" + o.name, "#%02x%02x%02x" % (to8(c[0]), to8(c[1]), to8(c[2])), 0.55)
    # lamps give warm 2700 K light and their shades glow; by day all are on, in the evening those named in LIGHTS
    import json
    from mathutils import Vector
    WARM = (1.0, 0.74, 0.48)
    WATTS = {"pendant": 16, "floorlamp": 10, "tablelamp": 4, "desklamp": 5, "nooklight": 4}
    key_of = lambda kind, x: {"pendant": "pendant", "floorlamp": "floor", "desklamp": "desk", "nooklight": "nook"}.get(kind) or ("bedside" if x > 400 else "dresser")
    lamps = json.load(open(os.path.join(SCENE, "scene_lamps.json")))
    for l in lamps:
        l["key"] = key_of(l["kind"], l["x"])
        if NIGHT and l["key"] not in ON:
            continue
        if l["kind"] == "desklamp":
            l["lit"] = True                # its light is placed below, under the lamp's head
            continue
        drop = {"pendant": 16}.get(l["kind"], 12)        # the pendant's light sits just under its shade
        rb.lamp_light(l["x"], l["y"], l["z"] - drop, WATTS[l["kind"]], color=WARM, radius=0.07)
    centre = lambda o: o.matrix_world @ (sum((Vector(v) for v in o.bound_box), Vector()) / 8)
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        for m in o.data.materials:
            b = m.node_tree.nodes.get("Principled BSDF") if m and m.use_nodes else None
            if not (b and "Emission Strength" in b.inputs and b.inputs["Emission Strength"].default_value > 0):
                continue
            c = centre(o)                       # which lamp this glowing shade belongs to: the nearest one
            near = min(lamps, key=lambda l: (l["x"] / 100 - c.x) ** 2 + (l["y"] / 100 + c.y) ** 2)
            lit = not NIGHT or near["key"] in ON
            b.inputs["Emission Color"].default_value = (1.0, 0.80, 0.56, 1)
            b.inputs["Emission Strength"].default_value = 2.5 if lit else 0.0
            if near["kind"] == "desklamp" and near.pop("lit", False):       # the bulb in the desk lamp's head: a spot down onto the desk
                L = bpy.data.lights.new("desk", 'SPOT'); L.energy = 16; L.color = WARM; L.spot_size = 2.3; L.spot_blend = 0.6; L.shadow_soft_size = 0.04
                ob = bpy.data.objects.new("desk", L); bpy.context.scene.collection.objects.link(ob)
                ob.location = (c.x, c.y, c.z - 0.05); ob.rotation_euler = (0.25, 0, 0)        # tipped a little towards the middle of the desk
    if NIGHT:
        def glow(mat, color, strength):
            b = mat.node_tree.nodes.get("Principled BSDF")
            b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = strength
        def area(x, y, z, w, h, watts, color, rot=(0, -1.5708, 0)):          # a flat light, by default facing into the room (+x)
            L = bpy.data.lights.new("panel", 'AREA'); L.shape = 'RECTANGLE'; L.size, L.size_y = w, h; L.energy = watts; L.color = color
            ob = bpy.data.objects.new("panel", L); bpy.context.scene.collection.objects.link(ob)
            ob.location = (x, y, z); ob.rotation_euler = rot
        def under(o, name):
            while o:
                if o.name.startswith(name): return True
                o = o.parent
            return False
        if "pc" in ON:
            area(2.95, -4.80, 1.12, 0.9, 0.3, 3.0, (0.55, 0.62, 1.0), rot=(1.5708, 0, 0))      # the monitors' glow towards the chair
        for o in bpy.data.objects:
            if o.type != "MESH" or not o.data.materials or not o.visible_get():
                continue
            c = centre(o); m = o.data.materials[0]
            if "tv" in ON and o.name.startswith("screen") and c.x < 0.6:           # the running TV: bright picture, cool light
                glow(m, (0.42, 0.56, 1.0), 0.11)            # a picture, not a white panel: soft colours fading across the screen
                nt = m.node_tree; b = nt.nodes["Principled BSDF"]
                tc = nt.nodes.new("ShaderNodeTexCoord"); gr = nt.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = 'SPHERICAL'
                mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-0.35, -0.5, -0.6)
                ramp = nt.nodes.new("ShaderNodeValToRGB")
                ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.05, 0.10, 0.32, 1)
                ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (1.0, 0.78, 0.55, 1)
                mid = ramp.color_ramp.elements.new(0.45); mid.color = (0.30, 0.52, 0.95, 1)
                nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], gr.inputs["Vector"])
                nt.links.new(gr.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])
                area(c.x + 0.03, c.y, c.z, 1.15, 0.64, 7, (0.62, 0.74, 1.0))
            if "pc" in ON and under(o, "g_desk") and 2.35 < c.x < 3.35 and c.y < -4.85 and 0.95 < c.z < 1.32:       # the monitors' pictures
                col = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
                if max(col[:3]) > 0.02: glow(m, tuple(col[:3]), 0.6)                  # what is on the screens
                elif col[2] > 1.5 * col[0]: glow(m, (0.05, 0.07, 0.16), 0.6)          # a dark screen background
            if "sign" in ON and c.x < 0.2 and -3.95 < c.y < -3.05 and 1.45 < c.z < 2.3:      # the Cass sign on the TV wall
                col = m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
                if col[0] > 0.4 and col[2] > 0.7 and col[0] < 0.6: glow(m, (0.30, 0.48, 1.0), 3.0)        # the letters
                elif col[2] > 0.9: glow(m, (0.03, 0.12, 1.0), 6.0)                                     # the plate behind the board: the halo
        if "sign" in ON:
            for dy in (-0.22, 0.22):
                rb.lamp_light(16, 350 + dy * 100, 180, 0.9, color=(0.08, 0.2, 1.0), radius=0.12)
    if view == "top":                 # the floor plan: straight down, no perspective, ceiling and everything hanging from it taken off
        from mathutils import Vector as V
        for o in list(bpy.data.objects):
            if o.name.split(".")[0] in ("ceiling", "lid"):
                bpy.data.objects.remove(o, do_unlink=True)
            elif o.type == "MESH" and min((o.matrix_world @ V(v)).z for v in o.bound_box) > 1.9:
                c = o.matrix_world @ (sum((V(v) for v in o.bound_box), V()) / 8)
                if 0.4 < c.x < 3.9 and -4.9 < c.y < -0.3:            # ceiling lamp and drying rack over the open floor; tall furniture keeps its top
                    bpy.data.objects.remove(o, do_unlink=True)
        for o in list(bpy.data.objects):
            if o.type == "LIGHT":
                bpy.data.objects.remove(o, do_unlink=True)
        w = bpy.data.worlds.new("even"); bpy.context.scene.world = w; w.use_nodes = True       # even light from above: no sun, soft shadows
        bg = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND')
        bg.inputs["Color"].default_value = (1, 0.98, 0.95, 1); bg.inputs["Strength"].default_value = 1.0
        cd = bpy.data.cameras.new("top"); cd.type = 'ORTHO'; cd.ortho_scale = 7.5          # metres across the picture
        cam = bpy.data.objects.new("top", cd); bpy.context.scene.collection.objects.link(cam)
        cam.location = rb.W(330, 259, 900); bpy.context.scene.camera = cam
        rb.render(out, (width, width * 4 // 5), samples, exposure=float(os.environ.get("EXPOSURE", "0.2")))
        sys.exit(0)
    (cx, cy, cz), (tx, ty, tz), lens = VIEWS[view]
    rb.camera(cx, cy, cz, tx, ty, tz, lens)
    rb.render(out, (width, width * 9 // 16), samples, exposure=float(os.environ.get("EXPOSURE", "2.2" if NIGHT else "2.7")))
