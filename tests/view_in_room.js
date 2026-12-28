// Shows one product option as it stands in the furnished room: applies it in the walkthrough and takes
// three pictures (wide from the room, close from the front-left, close from the front-right), side by side.
//   node tests/view_in_room.js <item> <optionIndex> <out.png> [evening] [--from x,y,z --to x,y,z ...]
// Needs the page served: (cd docs && python3 -m http.server 8765)
const { chromium } = require('playwright');
(async () => {
  const [item, index, out] = process.argv.slice(2); const evening = process.argv.includes('evening');
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 1650, height: 520 } });
  const errs = []; p.on('pageerror', (e) => errs.push(e.message + ' ' + (e.stack || '').split('\n').slice(1, 3).join(' ')));
  await p.goto((process.env.BASE || 'http://localhost:8765') + '/index.html');
  await p.waitForFunction(() => window.roomView && roomView.ready && Object.keys(roomView.models).length > 5, undefined, { timeout: 120000 });
  const info = await p.evaluate(([item, index, evening]) => {
    localStorage.clear();
    document.getElementById('ui').style.display = 'none'; document.getElementById('hint').style.display = 'none'; document.getElementById('sit').style.visibility = 'hidden';
    if (item === 'tvboard' || item === 'cubes' || item === 'cubeboxes') roomView.setArea('tv', 'towers');
    roomView.rack.laundry = 'off'; roomView.updateRack();
    if (evening) { roomView.light.time = 'evening'; roomView.updateLights(); }
    roomView.applyModel(item, +index);
    return { box: roomView.itemBox(item), option: roomView.items[item].options[+index]?.name };
  }, [item, index, evening]);
  if (!info.box) { console.log('nothing visible for', item, index); await b.close(); process.exit(1); }
  const [lo, hi] = info.box, mid = lo.map((v, i) => (v + hi[i]) / 2), size = hi.map((v, i) => v - lo[i]);
  const r = Math.max(size[0], size[1], size[2], 0.5);
  // look from inside the room: towards the room's middle from the item
  // the bed nook is hidden from the main room by the shelf: look at its things from inside the nook
  const room = mid[0] > 4.3 && mid[2] < 3.2 ? [5.4, 0, 4.2] : [3.0, 0, 2.9]; let dx = room[0] - mid[0], dz = room[2] - mid[2]; const l = Math.hypot(dx, dz) || 1; dx /= l; dz /= l;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const eye = (dist, side, h) => { const x = clamp(mid[0] + dx * dist - dz * side, 0.3, 5.9), z = clamp(mid[2] + dz * dist + dx * side, 0.3, 4.9); return [x, h, x > 3.94 ? Math.max(z, 1.6) : z]; };
  // own camera positions instead: --from x,y,z --to x,y,z (metres; may be given up to three times)
  const custom = []; const av = process.argv.slice(5);
  for (let i = 0; i < av.length; i++) if (av[i] === '--from') custom.push({ from: av[i + 1].split(',').map(Number), to: av[i + 3].split(',').map(Number) });
  let shots = [eye(Math.min(3.2, r * 2.2 + 1.6), 0.4, 1.6), eye(r * 1.25 + 0.7, -r * 0.45, Math.max(1.1, mid[1] + 0.35)), eye(r * 1.25 + 0.7, r * 0.45, Math.max(0.9, mid[1] + 0.1))];
  await p.setViewportSize({ width: 550, height: 520 });
  const sharp = [];
  shots = custom.length ? custom : shots.map((from) => ({ from, to: mid }));
  for (const sh of shots) {
    await p.evaluate(([from, to]) => { roomView.inspect = { from, to }; }, [sh.from, sh.to]);
    await p.waitForTimeout(900);
    sharp.push(await p.screenshot());
  }
  await p.setViewportSize({ width: 1650, height: 520 });
  await p.setContent(`<body style="margin:0;display:flex">${sharp.map((s) => `<img src="data:image/png;base64,${s.toString('base64')}">`).join('')}</body>`);
  await p.waitForTimeout(300);
  await p.screenshot({ path: out });
  console.log(`${item}/${index}: ${info.option}`);
  console.log('in the room it occupies (m): x', lo[0].toFixed(2), 'to', hi[0].toFixed(2), '| height', lo[1].toFixed(2), 'to', hi[1].toFixed(2), '| z', lo[2].toFixed(2), 'to', hi[2].toFixed(2));
  if (errs.length) console.log('page errors:', errs.slice(0, 3));
  await b.close();
})();
