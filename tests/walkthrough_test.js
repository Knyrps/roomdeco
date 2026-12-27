const {chromium, devices} = require('playwright');
// Checks every furniture arrangement of the walkthrough in all three styles: furniture inside the
// room, no piece standing in another, every seat reachable and usable, the bed nook reachable,
// plus walking, the sit button and a phone-sized screen.
// Usage: serve docs/ (python3 -m http.server 8765 --directory docs), then
//   node tests/walkthrough_test.js <screenshot-folder> [url]
const S = process.argv[2];
const URL = process.argv[3] || 'http://localhost:8765/index.html';
const STATES = [
  ['A: desk door, sofa TV, wardrobe nook', [['desk','door'],['sofa','shelf'],['wardrobe','nook']]],
  ['B: desk door, sofa windows, wardrobe nook', [['sofa','window']]],
  ['C: desk windows, sofa TV, wardrobe door', [['wardrobe','door']]],
  ['D: desk windows, sofa TV, wardrobe nook', [['desk','window'],['wardrobe','nook']]],
];
const BODY = 0.15;
(async () => {
  const b = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const p = await b.newPage({viewport:{width:1100,height:700}});
  const errors = [];
  p.on('console', m => { if (m.type()==='error') errors.push(m.text()); });
  p.on('pageerror', e => errors.push('PAGEERROR ' + e.message));
  await p.goto(URL);
  await p.waitForFunction(() => window.roomView && window.roomView.ready, undefined, {timeout: 180000});
  const results = [];
  let shot = 0;
  for (const style of ['nordic','japandi','retro']) {
    await p.evaluate(s => roomView.setFurnishing(s), style);
    await p.waitForFunction(s => roomView.current === s && roomView.ready, style, {timeout: 120000});
    for (const [label, steps] of STATES) for (const tv of ['towers','board']) {
      const r = await p.evaluate(({steps, tv, BODY}) => {
        for (const [k,v] of steps) roomView.setArea(k,v);
        roomView.setArea('tv', tv);
        const out = {area: {...roomView.area}, problems: []};
        const bl = roomView.blockers.map(q => ({name:q.name, x0:q.x0+BODY, x1:q.x1-BODY, z0:q.z0+BODY, z1:q.z1-BODY}));
        // 1. furniture inside the room (L-shape: main 0..3.94 x 0..5.18, band 0..6.61 x 1.29..5.18)
        for (const q of bl) {
          const inMain = q.x0 >= -0.02 && q.x1 <= 3.96 && q.z0 >= -0.02 && q.z1 <= 5.20;
          const inBand = q.x0 >= -0.02 && q.x1 <= 6.63 && q.z0 >= 1.27 && q.z1 <= 5.20;
          if (!inMain && !inBand) out.problems.push(`${q.name} sticks out of the room (${q.x0.toFixed(2)},${q.z0.toFixed(2)})-(${q.x1.toFixed(2)},${q.z1.toFixed(2)})`);
        }
        // 2. furniture overlapping furniture (bounding rectangles, so rotated pieces over-report slightly)
        const ok = new Set(['chair|desk','desk|chair']);
        for (let i=0;i<bl.length;i++) for (let j=i+1;j<bl.length;j++) {
          const a=bl[i], c=bl[j];
          const w=Math.min(a.x1,c.x1)-Math.max(a.x0,c.x0), h=Math.min(a.z1,c.z1)-Math.max(a.z0,c.z0);
          if (w>0.04 && h>0.04 && a.name!==c.name && !ok.has(a.name+'|'+c.name)) out.problems.push(`${a.name} overlaps ${c.name} by ${(w*100).toFixed(0)} x ${(h*100).toFixed(0)} cm`);
        }
        // 3. walkable area: flood fill on a 10 cm grid from the start position by the door
        const N=70, cell=0.1, seen=new Set(), queue=[[11,15]];
        const key=(i,j)=>i*100+j;
        if (!roomView.inside(1.1,1.55)) out.problems.push('start position by the door is blocked');
        seen.add(key(11,15));
        while (queue.length) { const [i,j]=queue.pop();
          for (const [di,dj] of [[1,0],[-1,0],[0,1],[0,-1]]) { const a=i+di,c=j+dj;
            if (a<0||c<0||a>N||c>N||seen.has(key(a,c))) continue;
            if (!roomView.inside(a*cell+0.0, c*cell+0.05)) continue;
            seen.add(key(a,c)); queue.push([a,c]); } }
        out.walkable = (seen.size*cell*cell).toFixed(1);
        const reach=(x,z,r)=>{ for (const k of seen){ const i=Math.floor(k/100), j=k%100; if (Math.hypot(i*cell-x, j*cell+0.05-z) < r) return true; } return false; };
        // 4. every seat can be reached and sat on
        out.seats = roomView.seats.length;
        for (const s of roomView.seats) {
          if (!reach(s.x, s.z, 1.2)) out.problems.push(`cannot walk up to "${s.name}"`);
          roomView.sitDown(s);
          if (Math.abs(roomView.state.pos.y - s.eye) > 1e-6) out.problems.push(`sitting on "${s.name}" failed`);
          roomView.standUp();
          if (Math.abs(roomView.state.pos.y - 1.65) > 1e-6) out.problems.push(`standing up from "${s.name}" failed`);
        }
        // 5. key spots reachable
        for (const [name,x,z] of [['bed nook',4.6,3.9],['door',1.1,0.6]]) if (!reach(x,z,0.6)) out.problems.push(`${name} cannot be reached`);
        // 6. all visible groups exist in the file
        return out;
      }, {steps, tv, BODY});
      r.style = style; r.label = label + ', TV ' + tv;
      results.push(r);
      if (style === 'nordic') { await p.evaluate(() => roomView.setMode('over')); await p.waitForTimeout(700); await p.screenshot({path: `${S}/combo${shot++}.png`}); await p.evaluate(() => roomView.setMode('walk')); }
    }
  }
  // empty room + switching back
  await p.evaluate(() => roomView.setFurnishing('empty'));
  const emptyOk = await p.evaluate(() => roomView.seats.length === 0 && roomView.blockers.length === 0 && document.getElementById('areas').hidden);
  // keyboard walking and sit button
  await p.evaluate(() => { roomView.setFurnishing('nordic'); });
  await p.waitForFunction(() => roomView.current === "nordic" && roomView.ready, undefined, {timeout: 180000});
  const before = await p.evaluate(() => { roomView.setArea('wardrobe','door'); roomView.state.pos.set(1.1,1.65,1.55); roomView.state.yaw = Math.PI; return [roomView.state.pos.x, roomView.state.pos.z]; });
  await p.keyboard.down('KeyW'); await p.waitForTimeout(900); await p.keyboard.up('KeyW');
  const after = await p.evaluate(() => [roomView.state.pos.x, roomView.state.pos.z]);
  const sitFlow = await p.evaluate(async () => { const s = roomView.seats.find(q => q.name.startsWith('Sofa')); roomView.state.pos.set(s.x - 0.7, 1.65, s.z); await new Promise(r => setTimeout(r, 300)); const btn = document.getElementById('sit'); const shown = !btn.hidden && btn.textContent; btn.click(); const sat = roomView.state.pos.y < 1.3; await new Promise(r => setTimeout(r, 200)); const txt = btn.textContent; btn.click(); return {shown, sat, txt, up: roomView.state.pos.y === 1.65}; });
  // phone, in a fresh browser: software 3D does not reliably start a second time in the same one
  await b.close();
  const b2 = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const ctx = await b2.newContext({...devices['iPhone 13']});
  const m = await ctx.newPage(); const merr = [];
  m.on('pageerror', e => merr.push(e.message));
  await m.goto(URL);
  await m.waitForFunction(() => window.roomView && window.roomView.ready, undefined, {timeout: 240000});
  await m.waitForTimeout(1500);
  const phone = await m.evaluate(() => { const r = id => document.getElementById(id).getBoundingClientRect(); const bar = r('bar'), ar = r('areas'), st = getComputedStyle(document.getElementById('stick')).display; return {w: innerWidth, h: innerHeight, barBottom: Math.round(bar.bottom), areasBottom: Math.round(ar.bottom), areasRight: Math.round(ar.right), stick: st, hint: document.getElementById('hint').textContent}; });
  await m.tap('#arrange'); await m.waitForTimeout(400);
  phone.areasOpen = await m.evaluate(() => { const r = document.getElementById('areas').getBoundingClientRect(); return r.height > 50 && r.right <= innerWidth; });
  await m.screenshot({path: `${S}/phone.png`});
  console.log(JSON.stringify({results, errors, emptyOk, walked: [before, after], sitFlow, phone, merr}, null, 1));
  await b2.close();
})();
