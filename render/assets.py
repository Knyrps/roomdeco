"""Download and cache CC0 assets from Poly Haven (models, textures, HDRIs)."""
import json, os, urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
UA = {"User-Agent": "interior-render-script/1.0"}


def _get(url, path=None):
    if path and os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    req = urllib.request.Request(url, headers=UA)
    data = urllib.request.urlopen(req, timeout=120).read()
    if path is None:
        return data
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return path


def _files(asset):
    path = os.path.join(ROOT, "_meta", asset + ".json")
    if not os.path.exists(path):
        _get("https://api.polyhaven.com/files/" + asset, path)
    return json.load(open(path))


def model(asset, res="1k"):
    """Return the local path of the asset's glTF file."""
    g = _files(asset)["gltf"]
    g = g.get(res) or g[sorted(g)[0]]
    g = g["gltf"]
    base = os.path.join(ROOT, "models", asset)
    main = _get(g["url"], os.path.join(base, os.path.basename(g["url"])))
    for rel, inc in g.get("include", {}).items():
        _get(inc["url"], os.path.join(base, rel))
    return main


def texture(asset, res="2k", maps=("Diffuse", "nor_gl", "Rough")):
    f = _files(asset)
    out = {}
    for m in maps:
        if m not in f:
            continue
        e = f[m].get(res) or f[m][sorted(f[m])[0]]
        e = e.get("jpg") or e.get("png")
        out[m] = _get(e["url"], os.path.join(ROOT, "textures", asset, os.path.basename(e["url"])))
    return out


def hdri(asset, res="2k"):
    e = _files(asset)["hdri"][res]["hdr"]
    return _get(e["url"], os.path.join(ROOT, "hdris", os.path.basename(e["url"])))


if __name__ == "__main__":
    import sys
    for a in sys.argv[1:]:
        try:
            print(a, "->", model(a))
        except Exception as ex:
            print(a, "FAILED", ex)
