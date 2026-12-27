"""Render the empty room. Usage: python3 empty_room.py out.png [samples] [width]"""
import sys, bpy
import rb
out = sys.argv[1]; samples = int(sys.argv[2]) if len(sys.argv) > 2 else 64; width = int(sys.argv[3]) if len(sys.argv) > 3 else 960
bpy.ops.wm.read_factory_settings(use_empty=True)
floor = rb.textured("floor", "laminate_floor_02", scale=1.6, rough_mul=0.9)
rb.build_shell({"white": "#f1eee8", "yellow": "#e3a81c"}, floor)
rb.setup_world(1.0)
rb.camera(45, 60, 155, 520, 430, 100, lens=15)
rb.render(out, (width, width * 9 // 16), samples)
