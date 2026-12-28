// Renders a stand-in model to a PNG: three-quarter view, front view, side view, on a 10 cm grid.
//   node tests/render_standin.js <model.json> <out.png>
// <model.json> holds {"parts": [...]} in the format of docs/scenes/models.json. Needs the page served:
//   (cd docs && python3 -m http.server 8765)
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const def = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 1500, height: 560 } });
  await p.goto((process.env.BASE || 'http://localhost:8765') + '/standin.html');
  await p.waitForFunction(() => window.ready, undefined, { timeout: 60000 });
  const size = await p.evaluate((d) => window.show(d), def);
  await p.waitForTimeout(900);                       // a rug's drawing loads as a picture first
  await p.evaluate(() => window.redraw());
  await p.waitForTimeout(200);
  await p.screenshot({ path: process.argv[3] });
  console.log('overall size x, y, z in cm:', size.join(' x '));
  await b.close();
})();
