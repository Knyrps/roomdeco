"""Render every picture the style page uses into docs/renders/.

    blender -b -P render/render_all.py -- [samples] [width] [--force] [--push]
or, with the bpy Python module installed:
    python3 render/render_all.py [samples] [width] [--force]

Defaults: 256 samples, 1920 px wide. Pictures that already exist are skipped
unless --force is given. Uses the graphics card when Blender finds one.
"""
import os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb, styles, empty_room

args = rb.argv()
force = "--force" in args
push = "--push" in args            # commit and push each picture as soon as it is done
nums = [int(a) for a in args if a.isdigit()]
samples = nums[0] if nums else 256
width = nums[1] if len(nums) > 1 else 1920
out_dir = os.path.join(rb.HERE, "..", "docs", "renders")
os.makedirs(out_dir, exist_ok=True)

jobs = [("empty", None, "board")] + [(s, v, "board") for v in ("lounge", "nook", "media") for s in styles.STYLES]
jobs += [(s, "hifi", "wall") for s in styles.STYLES]
for i, (style, view, media) in enumerate(jobs, 1):
    name = "empty.jpg" if view is None else f"{style}_{view}{'_wall' if media == 'wall' else ''}.jpg"
    path = os.path.join(out_dir, name)
    if os.path.exists(path) and not force:
        print(f"[{i}/{len(jobs)}] {name}: already there, skipped")
        continue
    t = time.time()
    if view is None:
        empty_room.main(path, samples, width)
    else:
        styles.build(style, media)
        (cx, cy, cz), (tx, ty, tz), lens = styles.VIEWS_FOR.get("c", {}).get(view, styles.VIEWS[view])
        rb.camera(cx, cy, cz, tx, ty, tz, lens)
        rb.render(path, (width, width * 9 // 16), samples)
    print(f"[{i}/{len(jobs)}] {name}: {time.time() - t:.0f} s", flush=True)
    if push:
        repo = os.path.join(rb.HERE, "..")
        for cmd in (["git", "add", "docs/renders"], ["git", "commit", "-q", "-m", f"Render {name}"], ["git", "push", "-q"]):
            subprocess.run(cmd, cwd=repo)
print("done:", os.path.abspath(out_dir))
