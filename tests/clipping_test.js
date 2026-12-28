// Checks that no furniture pokes through a wall, the floor or the ceiling, in every arrangement and
// style. Unlike the footprint check in walkthrough_test.js this looks at every single 3D point of
// every visible piece (leaves, lamp arms, curtain rods, pictures ...).
// Usage: serve docs/ on port 8765, then: node tests/clipping_test.js [url]
const {chromium} = require('playwright');
const URL = process.argv[2] || 'http://localhost:8765/index.html';
const STATES = [
  ['desk door, sofa TV, wardrobe nook', [['desk','door'],['sofa','shelf'],['wardrobe','nook']]],
  ['desk door, sofa windows, wardrobe nook', [['sofa','window']]],
  ['desk windows, sofa TV, wardrobe door', [['wardrobe','door']]],
  ['desk windows, sofa TV, wardrobe nook', [['desk','window'],['wardrobe','nook']]],
];
(async () => {
  const b = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const p = await b.newPage({viewport:{width:800,height:500}});
  await p.goto(URL);
  await p.waitForFunction(() => window.roomView && window.roomView.ready, undefined, {timeout: 180000});
  const room = await p.evaluate(async () => (await fetch('./room.json')).json());
  const worst = {};
  let checked = 0;
  for (const style of ['plan']) {
    await p.evaluate(s => roomView.setFurnishing(s), style);
    await p.waitForFunction(s => roomView.current === s && roomView.ready, style, {timeout: 180000});
    for (const [label, steps] of STATES) for (const tv of ['towers','board']) {
      const found = await p.evaluate(({steps, tv, room}) => {
        for (const [k,v] of steps) roomView.setArea(k,v);
        roomView.setArea('tv', tv);
        const C = room.corners, H = room.ceiling / 100;
        const X1 = C.B[0]/100, Z1 = C.F[1]/100, X2 = C.E[0]/100, ZN = C.C[1]/100;      // main part, and the band with the nook
        const scene = roomView.furniture;
        scene.updateMatrixWorld(true);
        const res = {};
        for (const group of scene.children) {
          if (!group.visible) continue;
          let depth = 0, at = null, n = 0;
          group.traverse(o => {
            if (!o.isMesh || o.isInstancedMesh) return;       // record sleeves are placed per instance, inside their cube
            for (let q = o; q && q !== scene; q = q.parent) if (!q.visible) return;
            const e = o.matrixWorld.elements, pos = o.geometry.attributes.position;
            for (let i = 0; i < pos.count; i++) {
              const lx = pos.getX(i), ly = pos.getY(i), lz = pos.getZ(i);
              const x = e[0]*lx + e[4]*ly + e[8]*lz + e[12], y = e[1]*lx + e[5]*ly + e[9]*lz + e[13], z = e[2]*lx + e[6]*ly + e[10]*lz + e[14];
              const outMain = Math.max(-x, x - X1, -z, z - Z1, 0), outBand = Math.max(-x, x - X2, ZN - z, z - Z1, 0);
              const d = Math.max(Math.min(outMain, outBand), -y, y - H);
              n++;
              if (d > depth) { depth = d; at = [x, y, z]; }
            }
          });
          res[group.name.replace(/^g_/, '')] = {depth, at, n};
        }
        return res;
      }, {steps, tv, room});
      for (const [name, r] of Object.entries(found)) {
        checked += r.n;
        if (r.depth > (worst[name]?.depth ?? 0)) worst[name] = {depth: r.depth, at: r.at, where: `${style}, ${label}, TV ${tv}`};
      }
    }
  }
  const bad = Object.entries(worst).filter(([, r]) => r.depth > 0.01);
  console.log(`${checked.toLocaleString('en')} points checked in 24 arrangements`);
  for (const [name, r] of Object.entries(worst).sort((a, c) => c[1].depth - a[1].depth)) if (r.depth > 0.001)
    console.log(`${r.depth > 0.01 ? 'FAIL' : 'ok  '} ${name}: ${(r.depth * 100).toFixed(1)} cm outside at x=${r.at[0].toFixed(2)} height=${r.at[1].toFixed(2)} z=${r.at[2].toFixed(2)} (${r.where})`);
  console.log(bad.length ? `${bad.length} piece(s) stick out by more than 1 cm` : 'nothing sticks out by more than 1 cm');
  await b.close();
  process.exit(bad.length ? 1 : 0);
})();
