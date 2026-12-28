// Writes the furnished room with a given set of product choices as one glTF file, for rendering in Blender
// (render/beauty.py).   node tests/export_choices.js <choices.json> <out.glb>
// <choices.json>: {"rack": 1, "wardrobe": 4, "art": -1, ...} (option index per item; -1 = left out).
// Needs the page served: (cd docs && python3 -m http.server 8765)
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const choices = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 800, height: 600 } });
  const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto((process.env.BASE || 'http://localhost:8765') + '/index.html');
  await p.waitForFunction(() => window.roomView && roomView.ready && Object.keys(roomView.models).length > 5, undefined, { timeout: 120000 });
  const b64 = await p.evaluate(async (ch) => {
    roomView.rack.laundry = 'off'; roomView.rack.pos = 'up'; roomView.updateRack();
    for (const [k, v] of Object.entries(ch)) roomView.choices[k] = v;
    for (const k of Object.keys(ch)) if (!k.includes(':')) roomView.applyChosen(k);
    await new Promise((r) => setTimeout(r, 1500));          // rug drawings load as pictures
    return roomView.exportScene();
  }, choices);
  // where the lamps are, so the render can switch them on (plan centimetres: x, y, height)
  const lamps = await p.evaluate(() => {
    const out = []; const V = roomView.furniture.position.constructor;
    const shown = (o) => { for (let q = o; q; q = q.parent) if (q.visible === false) return false; return true; };
    const top = (o, kind) => { o.updateWorldMatrix(true, true); let lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; const v = new V();
      o.traverse((c) => { if (c.isMesh && shown(c) && !c.isInstancedMesh) { const a = c.geometry.attributes.position; for (let i = 0; i < a.count; i += 2) { v.fromBufferAttribute(a, i).applyMatrix4(c.matrixWorld); [v.x, v.y, v.z].forEach((n, k) => { lo[k] = Math.min(lo[k], n); hi[k] = Math.max(hi[k], n); }); } } });
      if (hi[1] > -1e8) out.push({ kind, x: Math.round((lo[0] + hi[0]) * 50), y: Math.round((lo[2] + hi[2]) * 50), z: Math.round(hi[1] * 100) }); };
    roomView.furniture.traverse((o) => { if (!shown(o)) return; const m = o.name.match(/^i_(floorlamp|tablelamp|desklamp)/); if (m) top(o, m[1]); });
    const b = roomView.itemBox('pendant'); if (b) out.push({ kind: 'pendant', x: Math.round((b[0][0] + b[1][0]) * 50), y: Math.round((b[0][2] + b[1][2]) * 50), z: Math.round(b[0][1] * 100) + 12 });
    const n = roomView.itemBox('nooklight'); if (n) for (const x of [n[0][0] + 0.1, n[1][0] - 0.1]) out.push({ kind: 'nooklight', x: Math.round(x * 100), y: Math.round(n[1][2] * 100) - 8, z: Math.round((n[0][1] + n[1][1]) * 50) });
    return out;
  });
  fs.writeFileSync(process.argv[3].replace(/\.glb$/, '_lamps.json'), JSON.stringify(lamps, null, 1));
  fs.writeFileSync(process.argv[3], Buffer.from(b64, 'base64'));
  console.log('wrote', process.argv[3], (fs.statSync(process.argv[3]).size / 1e6).toFixed(1), 'MB', errs.length ? errs : '');
  await b.close();
})();
