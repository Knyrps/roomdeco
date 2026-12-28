"""Beauty shots of the room with the products chosen in the walkthrough.

The furniture comes from the web app itself: tests/export_choices.js writes the furnished room, with the chosen
product stand-ins in place, to render/beauty/scene.glb. This script puts that into the measured room shell
(textured floor, windows, daylight) and renders it with Cycles.

    python3 render/beauty.py <view> <out.jpg> [samples] [width]

Views: lounge, sofa, hifi, practice, desk, nook, media.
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
}

if __name__ == "__main__":
    args = rb.argv()
    view, out = args[0], args[1]
    samples = int(args[2]) if len(args) > 2 else 96
    width = int(args[3]) if len(args) > 3 else 1600
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rb._mats.clear()
    floor = textured("floor", "laminate_floor_02", scale=1.6, rough_mul=0.9, value=1.55, tint="#d2b083", tint_mix=0.3)
    rb.build_shell({"white": "#f4f1ea", "yellow": "#f4f1ea"}, floor, frame_override="#f2f0ea")
    rb.setup_world(1.0)
    bpy.ops.import_scene.gltf(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "beauty", "scene.glb"))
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
    (cx, cy, cz), (tx, ty, tz), lens = VIEWS[view]
    rb.camera(cx, cy, cz, tx, ty, tz, lens)
    rb.render(out, (width, width * 9 // 16), samples, exposure=float(os.environ.get("EXPOSURE", "4.0")))
