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
    for (const [k, v] of Object.entries(ch)) { roomView.choices[k] = v; roomView.applyModel(k, v); }
    await new Promise((r) => setTimeout(r, 1500));          // rug drawings load as pictures
    return roomView.exportScene();
  }, choices);
  fs.writeFileSync(process.argv[3], Buffer.from(b64, 'base64'));
  console.log('wrote', process.argv[3], (fs.statSync(process.argv[3]).size / 1e6).toFixed(1), 'MB', errs.length ? errs : '');
  await b.close();
})();
