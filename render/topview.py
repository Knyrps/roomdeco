"""Top-down view of a furnished layout, without perspective, to judge real floor space.

Usage: python3 render/topview.py <style> <out.jpg> [samples] [width] [board|wall] [a|b|c]
"""
import os, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb, styles

a = rb.argv()
style, out = a[0], a[1]
samples = int(a[2]) if len(a) > 2 else 64
width = int(a[3]) if len(a) > 3 else 1400
styles.build(style, a[4] if len(a) > 4 else "wall", a[5] if len(a) > 5 else "a")
for o in list(bpy.data.objects):
    if o.name.split(".")[0] in ("ceiling", "lid", "pendant") or (o.parent and o.parent.name.split(".")[0] == "pendant"):
        bpy.data.objects.remove(o, do_unlink=True)
cd = bpy.data.cameras.new("top")
cd.type = 'ORTHO'
cd.ortho_scale = 7.5                      # metres across the picture
cam = bpy.data.objects.new("top", cd)
bpy.context.scene.collection.objects.link(cam)
cam.location = rb.W(330, 259, 900)
bpy.context.scene.camera = cam
rb.render(out, (width, width * 4 // 5), samples, exposure=-0.3)
