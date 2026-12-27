"""Render a thumbnail of each downloaded model and print its size, to choose pieces."""
import bpy, glob, os, sys, math
from mathutils import Vector
out = sys.argv[-1]
os.makedirs(out, exist_ok=True)
for path in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets/models/*/*.gltf"))):
    name = os.path.basename(os.path.dirname(path))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    sc = bpy.context.scene
    pts = [o.matrix_world @ Vector(c) for o in sc.objects if o.type == 'MESH' for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    size = hi - lo; c = (lo + hi) / 2
    print(f"SIZE {name}: {size.x:.2f} x {size.y:.2f} x {size.z:.2f} m  min z {lo.z:.2f}")
    r = max(size) * 1.5 + 0.2
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam); sc.camera = cam
    cam.location = c + Vector((r * 0.75, -r, r * 0.55))
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.9, 0.9, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.2
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sun.data.energy = 3
    sun.rotation_euler = (math.radians(50), 0, math.radians(30)); sc.collection.objects.link(sun)
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
    sc.render.resolution_x = sc.render.resolution_y = 300
    sc.render.filepath = os.path.join(out, name + ".png")
    bpy.ops.render.render(write_still=True)
