"""Render the empty room. Usage: python3 empty_room.py out.png [samples] [width]"""
import sys, os, bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb


def main(out, samples=64, width=960):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rb._mats.clear()
    floor = rb.textured("floor", "laminate_floor_02", scale=1.6, rough_mul=0.9, value=1.6, tint="#dcc8a6", tint_mix=0.5)     # pale wood, as in the real room
    rb.build_shell({"white": "#f1eee8", "yellow": "#e3a81c"}, floor)
    rb.setup_world(1.0)
    rb.camera(45, 60, 155, 520, 430, 100, lens=15)
    rb.render(out, (width, width * 9 // 16), samples, exposure=4.3)   # daylight only, no lamps: needs a longer exposure


if __name__ == "__main__":
    a = rb.argv()
    main(a[0], int(a[1]) if len(a) > 1 else 64, int(a[2]) if len(a) > 2 else 960)
