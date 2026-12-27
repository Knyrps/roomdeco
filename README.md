# Room design

A measured floor plan, a walkable 3D model and rendered style proposals for one room.

| Path | What it is |
|---|---|
| `floorplan.py` | All measurements. Writes `floorplan.svg` and the 3D room data `docs/room.json`. |
| `docs/` | The website served by GitHub Pages: `index.html` is the walkable room, `styles.html` the style proposals. |
| `docs/renders/` | The rendered pictures the style page shows. |
| `render/` | Blender scripts that produce those pictures. |

## Rendering the pictures on your own computer

You need [Blender](https://www.blender.org/download/) 5.x (written against 5.3) and git. A graphics card is used automatically when Blender finds one; without one it renders on the CPU, only slower.

Get the project:

```bash
git clone https://github.com/knyrps/roomdeco.git
```

```bash
cd roomdeco
```

Render everything (10 pictures, 1920 px wide, 256 samples):

```bash
blender -b -P render/render_all.py
```

If `blender` is not found, call it by its full path instead:

- macOS: `/Applications/Blender.app/Contents/MacOS/Blender`
- Windows: `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`

The first run downloads about 100 MB of free 3D models and textures from Poly Haven into `render/assets/` (not committed). Pictures land in `docs/renders/`.

Useful variations:

```bash
blender -b -P render/render_all.py -- 64 960
```

renders quick previews (64 samples, 960 px wide), and

```bash
blender -b -P render/render_all.py -- 512 2560 --force
```

re-renders everything at higher quality, replacing pictures that already exist. Without `--force`, pictures that are already there are skipped.

One picture at a time (styles: `nordic`, `japandi`, `retro`; views: `lounge`, `media`, `nook`):

```bash
blender -b -P render/styles.py -- retro lounge docs/renders/retro_lounge.jpg 256 1920
```

Publish the new pictures to the website:

```bash
git pull
```

```bash
git add docs/renders
```

```bash
git commit -m "Update renders"
```

```bash
git push
```

## Rendering on your PC automatically

`.github/workflows/render.yml` renders on a self-hosted GitHub Actions runner and commits the pictures, so a push that changes `render/` is rendered by your own machine. It is switched off until you set it up:

1. On GitHub: Settings → Actions → Runners → New self-hosted runner. Follow the commands shown there on your PC and leave the runner running.
2. Settings → Secrets and variables → Actions → Variables: add `RENDER_ON_PC` = `true`. If `blender` is not on the PATH, also add `BLENDER` with the full path to the Blender program.
3. Because the repository is public: Settings → Actions → General → "Require approval for all external contributors", so nobody else can start jobs on your machine.

## Changing the room

Edit the measurements at the top of `floorplan.py`, then run `python3 floorplan.py`. The floor plan, the walkable room and the renders all read the same data.
