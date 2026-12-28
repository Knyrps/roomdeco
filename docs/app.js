// Walkable 3D model of the room. Geometry comes from room.json, which floorplan.py
// writes from the measurements. Plan x/y (cm) map to world x/z (m); y is up.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const $ = (id) => document.getElementById(id);
const fail = (msg) => { $('err').style.display = 'block'; $('err').textContent = msg; };

let room;
try {
  room = await (await fetch('./room.json')).json();
} catch (e) {
  fail('Could not load the room data.');
  throw e;
}

const M = 0.01;
const H = room.ceiling * M;
const corner = Object.fromEntries(Object.entries(room.corners).map(([k, [x, y]]) => [k, new THREE.Vector2(x * M, y * M)]));
const EYE = 1.83;                              // eye height standing, metres: a person of about 1.95 m (seat eye heights in layout.json match)

// ---- wall colour schemes ----------------------------------------------------
// Each scheme gives a colour for the two wall groups in room.json ("white" and
// "yellow" = the walls that are yellow today). More schemes get added with the
// style proposals.
const SCHEMES = {
  today: { label: 'Today', white: '#f1eee8', yellow: '#e3a81c' },
  white: { label: 'All white', white: '#f4f1ea', yellow: '#f4f1ea' },
};

// ---- renderer ---------------------------------------------------------------
const canvas = $('view');
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
} catch (e) {
  fail('This browser could not start 3D graphics (WebGL).');
  throw e;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;

const scene = new THREE.Scene();
scene.background = new THREE.Color('#dfe7ee');
const camera = new THREE.PerspectiveCamera(68, 1, 0.05, 60);

// ---- materials --------------------------------------------------------------
function woodTexture() {
  // 2 m x 2 m of light oak planks, 20 cm wide, staggered.
  const c = document.createElement('canvas');
  c.width = c.height = 1024;
  const g = c.getContext('2d');
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const plankW = 1024 / 10;
  for (let i = 0; i < 10; i++) {
    let y = -rnd() * 600;
    while (y < 1024) {
      const len = 520 + rnd() * 260;
      const l = 68 + rnd() * 5, s = 36 + rnd() * 6, h = 33 + rnd() * 3;
      g.fillStyle = `hsl(${h} ${s}% ${l}%)`;
      g.fillRect(i * plankW, y, plankW, len);
      for (let k = 0; k < 26; k++) {            // grain
        g.strokeStyle = `hsla(${h - 4} ${s}% ${l - 9 - rnd() * 8}% / ${0.10 + rnd() * 0.14})`;
        g.lineWidth = 0.6 + rnd() * 1.2;
        const gx = i * plankW + rnd() * plankW;
        g.beginPath(); g.moveTo(gx, y); g.bezierCurveTo(gx + rnd() * 6 - 3, y + len / 3, gx + rnd() * 6 - 3, y + 2 * len / 3, gx + rnd() * 4 - 2, y + len); g.stroke();
      }
      g.fillStyle = 'rgba(60,40,20,.35)';
      g.fillRect(i * plankW, y + len - 1.5, plankW, 1.5);
      y += len;
    }
    g.fillStyle = 'rgba(60,40,20,.3)';
    g.fillRect(i * plankW, 0, 1.2, 1024);
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(0.5, 0.5);                        // texture spans 2 m
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

const mat = {
  white: new THREE.MeshStandardMaterial({ roughness: 0.95 }),
  yellow: new THREE.MeshStandardMaterial({ roughness: 0.95 }),
  reveal: new THREE.MeshStandardMaterial({ color: '#f1eee8', roughness: 0.95 }),
  ceiling: new THREE.MeshStandardMaterial({ color: '#f6f5f2', roughness: 1 }),
  floor: new THREE.MeshStandardMaterial({ map: woodTexture(), roughness: 0.72, side: THREE.DoubleSide }),
  trim: new THREE.MeshStandardMaterial({ color: '#efe8d6', roughness: 0.6 }),
  skirting: new THREE.MeshStandardMaterial({ color: '#f3f1ec', roughness: 0.6 }),
  frameWhite: new THREE.MeshStandardMaterial({ color: '#f2f0ea', roughness: 0.55 }),
  frameBrown: new THREE.MeshStandardMaterial({ color: '#5a3b27', roughness: 0.6 }),
  glass: new THREE.MeshStandardMaterial({ color: '#cfe3f0', transparent: true, opacity: 0.18, roughness: 0.05, metalness: 0.1 }),
  radiator: new THREE.MeshStandardMaterial({ color: '#f4f3ef', roughness: 0.45 }),
  plate: new THREE.MeshStandardMaterial({ color: '#fbfaf7', roughness: 0.4 }),
  brass: new THREE.MeshStandardMaterial({ color: '#b08d3c', roughness: 0.35, metalness: 0.8 }),
};

function applyScheme(name) {
  const s = SCHEMES[name];
  mat.white.color.set(s.white);
  mat.yellow.color.set(s.yellow);
}

// ---- geometry ---------------------------------------------------------------
const world = new THREE.Group();
scene.add(world);
const ceilingGroup = new THREE.Group();
world.add(ceilingGroup);

const names = Object.keys(room.corners);
const pts = names.map((n) => corner[n]);
const isReflex = (i) => {           // interior angle > 180 degrees (outline runs clockwise on the plan)
  const a = pts[(i + pts.length - 1) % pts.length], b = pts[i], c = pts[(i + 1) % pts.length];
  return (b.x - a.x) * (c.y - b.y) - (b.y - a.y) * (c.x - b.x) < 0;
};
const thickness = (w) => (w.exterior ? 0.36 : 0.14);

// A frame of reference for one wall: u runs along it, y is up, v points out of the room.
function wallFrame(w) {
  const p = corner[w.from], q = corner[w.to];
  const d = q.clone().sub(p);
  const L = d.length();
  d.normalize();
  const n = new THREE.Vector2(d.y, -d.x);       // outward
  const rotY = -Math.atan2(d.y, d.x);
  // Box centred at (u, y, v): u along the wall, v outward from the inner face.
  const place = (mesh, u, y, v) => {
    mesh.position.set(p.x + d.x * u + n.x * v, y, p.y + d.y * u + n.y * v);
    mesh.rotation.y = rotY;
    return mesh;
  };
  return { p, q, d, n, L, place };
}

function box(w, h, d, material) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  m.castShadow = m.receiveShadow = true;
  return m;
}

const wallByName = {};
room.walls.forEach((w, i) => {
  wallByName[w.from + w.to] = w;
  const f = wallFrame(w);
  const t = thickness(w);
  const next = room.walls[(i + 1) % room.walls.length];
  const endIdx = names.indexOf(w.to), startIdx = names.indexOf(w.from);
  // Fill outer corners once: this wall runs on past its end corner by the next wall's thickness.
  const u0 = isReflex(startIdx) ? 0.002 : 0;
  const u1 = f.L + (isReflex(endIdx) ? -0.002 : thickness(next));
  const faces = [mat.reveal, mat.reveal, mat.reveal, mat.reveal, mat[w.color], mat.reveal];   // +z is the room side
  const slab = (a, b, y0, y1) => {
    if (b - a < 1e-4 || y1 - y0 < 1e-4) return;
    world.add(f.place(box(b - a, y1 - y0, t, faces), (a + b) / 2, (y0 + y1) / 2, t / 2));
  };
  const ops = [...w.openings].sort((a, b) => a.start - b.start);
  let u = u0;
  for (const o of ops) {
    const a = o.start * M, b = o.end * M;
    slab(u, a, 0, H);
    slab(a, b, 0, o.sill * M);
    slab(a, b, o.head * M, H);
    u = b;
    if (o.type === 'window') addWindow(f, t, o);
    if (o.type === 'door') addDoor(f, t, o);
  }
  slab(u, u1, 0, H);

  // skirting board, left out across the door frame
  const gaps = ops.filter((o) => o.type === 'door').map((o) => [o.frameStart * M, o.frameEnd * M]);
  let s = 0;
  for (const [a, b] of [...gaps, [f.L, f.L]]) {
    if (a - s > 0.01) world.add(f.place(box(a - s, 0.08, 0.015, mat.skirting), (s + a) / 2, 0.04, -0.0075));
    s = b;
  }
});

function addWindow(f, t, o) {
  const a = o.start * M, b = o.end * M, y0 = o.sill * M, y1 = o.head * M;
  const fm = o.frame === 'brown' ? mat.frameBrown : mat.frameWhite;
  const v = t * 0.55, fw = 0.07, fd = 0.07;     // frame sits past the middle of the wall
  const mid = (a + b) / 2;
  const add = (w, h, u, y, m = fm, d = fd) => world.add(f.place(box(w, h, d, m), u, y, v));
  add(b - a, fw, mid, y0 + fw / 2); add(b - a, fw, mid, y1 - fw / 2);
  add(fw, y1 - y0, a + fw / 2, (y0 + y1) / 2); add(fw, y1 - y0, b - fw / 2, (y0 + y1) / 2);
  add(fw * 1.3, y1 - y0, mid, (y0 + y1) / 2);                       // two sashes
  const glass = box(b - a - fw, y1 - y0 - fw, 0.006, mat.glass);
  glass.castShadow = false;
  world.add(f.place(glass, mid, (y0 + y1) / 2, v));
  world.add(f.place(box(b - a + 0.06, 0.03, v + 0.05, mat.frameWhite), mid, y0 - 0.015, (v - 0.05) / 2));   // sill board
  // surround on the room side, as in the photos
  const tr = 0.07, td = 0.02;
  for (const [w, h, u, y] of [[b - a + 2 * tr, tr, mid, y1 + tr / 2], [tr, y1 - y0, a - tr / 2, (y0 + y1) / 2], [tr, y1 - y0, b + tr / 2, (y0 + y1) / 2]]) {
    world.add(f.place(box(w, h, td, mat.frameWhite), u, y, -td / 2));
  }
}

function addDoor(f, t, o) {
  const a = o.start * M, b = o.end * M, y1 = o.head * M;
  const fa = o.frameStart * M, fb = o.frameEnd * M, mid = (a + b) / 2;
  const td = 0.035, top = fb - b;               // wide old frame around the opening
  world.add(f.place(box(a - fa, y1 + top, td, mat.trim), (fa + a) / 2, (y1 + top) / 2, -td / 2));
  world.add(f.place(box(fb - b, y1 + top, td, mat.trim), (b + fb) / 2, (y1 + top) / 2, -td / 2));
  world.add(f.place(box(b - a, top, td, mat.trim), mid, y1 + top / 2, -td / 2));
  // closed leaf with raised panels
  world.add(f.place(box(b - a, y1, 0.045, mat.trim), mid, y1 / 2, 0.03));
  const panel = (w, h, u, y) => world.add(f.place(box(w, h, 0.012, mat.trim), u, y, 0.002));
  const pw = (b - a) - 0.2;
  panel(pw, 0.36, mid, y1 - 0.30);
  panel(pw / 2 - 0.04, 0.82, mid - pw / 4 - 0.02, y1 - 1.0);
  panel(pw / 2 - 0.04, 0.82, mid + pw / 4 + 0.02, y1 - 1.0);
  panel(pw, 0.36, mid, 0.34);
  const handle = box(0.13, 0.02, 0.05, mat.brass);
  world.add(f.place(handle, b - 0.1, 1.05, -0.03));
}

// floor and ceiling
const shape = new THREE.Shape(pts.map((p) => new THREE.Vector2(p.x, p.y)));
const floor = new THREE.Mesh(new THREE.ShapeGeometry(shape).rotateX(Math.PI / 2), mat.floor);
floor.receiveShadow = true;
world.add(floor);
const ceiling = new THREE.Mesh(new THREE.ShapeGeometry(shape).rotateX(Math.PI / 2), mat.ceiling);
ceiling.position.y = H;
ceilingGroup.add(ceiling);
const lid = box(8, 0.05, 6.6, mat.reveal);       // blocks the sun from above
lid.position.set(3.3, H + 0.03, 2.59);
ceilingGroup.add(lid);

// fixtures
for (const fx of room.fixtures) {
  const w = wallByName[fx.wall];
  const f = wallFrame(w);
  const u = fx.along * M, wd = fx.w * M, h = fx.h * M, d = fx.d * M, y = fx.z * M + h / 2;
  if (fx.type === 'radiator') {
    const ribs = Math.max(4, Math.round(wd / 0.06));
    for (let i = 0; i < ribs; i++) {
      world.add(f.place(box(wd / ribs * 0.72, h, d, mat.radiator), u - wd / 2 + (i + 0.5) * wd / ribs, y, -d / 2 - 0.04));
    }
  } else {
    world.add(f.place(box(wd, h, d, mat.plate), u, y, -d / 2));
  }
}

// ---- light ------------------------------------------------------------------
const hemi = new THREE.HemisphereLight('#ffffff', '#d8cdbd', 1.25);
scene.add(hemi);
const sun = new THREE.DirectionalLight('#fff3dd', 3.2);
sun.position.set(5.2, 5.5, 10.5);                // comes in through the long-wall windows
sun.target.position.set(2.6, 0, 2.2);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 22 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.02;
scene.add(sun, sun.target);
const lamp = new THREE.PointLight('#ffe9c9', 5, 9, 1.6);
lamp.position.set(room.ceilingLight[0] * M, H - 0.75, room.ceilingLight[1] * M);
// the ceiling light point is fixed; show it as a simple globe pendant
const globe = new THREE.Mesh(new THREE.SphereGeometry(0.22, 24, 16), new THREE.MeshStandardMaterial({ color: '#ffffff', emissive: '#fff1d8', emissiveIntensity: 0.9, roughness: 0.9 }));
globe.position.copy(lamp.position);
const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.55), new THREE.MeshStandardMaterial({ color: '#f2f2f2' }));
cord.position.set(lamp.position.x, H - 0.275, lamp.position.z);
world.add(globe, cord);
const emptyLamp = [globe, cord];
scene.add(lamp);

// ---- movement ---------------------------------------------------------------
const MARGIN = 0.22;
const { A, B, C, E } = corner;
let blockers = [];
function inside(x, z) {
  for (const b of blockers) if (x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1) return false;
  const main = x > A.x + MARGIN && x < B.x - MARGIN && z > A.y + MARGIN && z < E.y - MARGIN;
  const band = x > A.x + MARGIN && x < E.x - MARGIN && z > C.y + MARGIN && z < E.y - MARGIN;
  return main || band;
}

const state = { mode: 'walk', pos: new THREE.Vector3(1.1, EYE, 1.6), yaw: -2.25, pitch: -0.06, az: 0.6, pol: 0.5, dist: 11 };
const keys = new Set();
const stick = { x: 0, y: 0 };

function setMode(mode) {
  if (mode !== 'walk' && typeof standUp === 'function' && seated) standUp();
  state.mode = mode;
  ceilingGroup.visible = mode === 'walk';
  $('walk').setAttribute('aria-pressed', String(mode === 'walk'));
  $('over').setAttribute('aria-pressed', String(mode === 'over'));
  $('stick').classList.toggle('on', mode === 'walk');
  $('hint').textContent = mode === 'walk'
    ? (matchMedia('(pointer: coarse)').matches ? 'Drag to look · pad to walk · tap furniture for details' : 'Drag to look · W A S D to walk · E to sit · hold Shift to sneak · click furniture for details')
    : 'Drag to turn · scroll or pinch to zoom · tap furniture for details';
}

addEventListener('keydown', (e) => { keys.add(e.code); if (e.code.startsWith('Arrow')) e.preventDefault(); });
addEventListener('keyup', (e) => keys.delete(e.code));
addEventListener('blur', () => keys.clear());

const pointers = new Map();
let pinch = 0;
let tap = null;
canvas.addEventListener('pointerdown', (e) => {
  canvas.setPointerCapture(e.pointerId);
  pointers.set(e.pointerId, [e.clientX, e.clientY]);
  pinch = 0;
  tap = pointers.size === 1 ? { x: e.clientX, y: e.clientY, t: performance.now() } : null;
});
const drop = (e) => {
  pointers.delete(e.pointerId);
  pinch = 0;
  if (tap && e.type === 'pointerup' && Math.hypot(e.clientX - tap.x, e.clientY - tap.y) < 7 && performance.now() - tap.t < 450) pick(e.clientX, e.clientY);
  tap = null;
};
canvas.addEventListener('pointerup', drop);
canvas.addEventListener('pointercancel', drop);
canvas.addEventListener('pointermove', (e) => {
  const prev = pointers.get(e.pointerId);
  if (!prev) return;
  const dx = e.clientX - prev[0], dy = e.clientY - prev[1];
  pointers.set(e.pointerId, [e.clientX, e.clientY]);
  if (pointers.size === 2 && state.mode === 'over') {
    const [p, q] = [...pointers.values()];
    const gap = Math.hypot(p[0] - q[0], p[1] - q[1]);
    if (pinch) state.dist = THREE.MathUtils.clamp(state.dist * pinch / gap, 4, 18);
    pinch = gap;
    return;
  }
  if (state.mode === 'walk') {
    state.yaw -= dx * 0.0042;
    state.pitch = THREE.MathUtils.clamp(state.pitch - dy * 0.0042, -1.25, 1.25);
  } else {
    state.az -= dx * 0.006;
    state.pol = THREE.MathUtils.clamp(state.pol - dy * 0.005, 0.08, 1.45);
  }
});
canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  if (state.mode === 'over') state.dist = THREE.MathUtils.clamp(state.dist * (1 + Math.sign(e.deltaY) * 0.08), 4, 18);
}, { passive: false });

// touch pad for walking
const pad = $('stick'), knob = pad.firstElementChild;
const moveKnob = (e) => {
  const r = pad.getBoundingClientRect();
  let x = (e.clientX - r.left - r.width / 2) / (r.width / 2), y = (e.clientY - r.top - r.height / 2) / (r.height / 2);
  const l = Math.hypot(x, y);
  if (l > 1) { x /= l; y /= l; }
  stick.x = x; stick.y = y;
  knob.style.transform = `translate(${x * 33}px, ${y * 33}px)`;
};
pad.addEventListener('pointerdown', (e) => { pad.setPointerCapture(e.pointerId); moveKnob(e); });
pad.addEventListener('pointermove', (e) => { if (pad.hasPointerCapture(e.pointerId)) moveKnob(e); });
const release = () => { stick.x = stick.y = 0; knob.style.transform = ''; };
pad.addEventListener('pointerup', release);
pad.addEventListener('pointercancel', release);

$('walk').onclick = () => setMode('walk');
$('over').onclick = () => setMode('over');

// ---- furnished versions -------------------------------------------------------
// Each style is one glTF file (render/export_web.py) in which every piece of furniture is a
// named group standing at the origin. The page places the groups itself, so the visitor can
// choose per area where things go. layout.json gives each group's footprint and the seats.
const FURNISHINGS = { empty: 'Today, empty', plan: 'The plan' };
const AREAS = {
  desk: { label: 'Desk', options: { door: 'By the door', window: 'At the windows' } },
  sofa: { label: 'Sofa', options: { shelf: 'Facing the TV', window: 'At the windows' } },
  wardrobe: { label: 'Wardrobe', options: { door: 'By the door', nook: 'Bed nook' } },
  tv: { label: 'TV wall', options: { board: 'Low board', towers: 'Record towers' } },
};
const area = { desk: 'window', sofa: 'shelf', wardrobe: 'nook', tv: 'towers' };
const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);        // the furniture file is mesh-compressed (render/export_web.py)
const loaded = {};
let layout = null, current = 'empty', seated = null, standPos = null, seats = [];
const BODY = 0.15;                                // how close one can get to furniture, metres

// Where every group stands (plan cm, rotation in degrees clockwise) for the chosen options.
// A group that is not listed is hidden.
function arrangement() {
  const a = area, P = {};
  const classic = a.desk === 'door' && a.sofa === 'shelf';
  const dresserCarriesTv = a.desk === 'door' && a.sofa === 'window';    // no free wall left for the dresser
  P.kallax = [413.5, 224, 90];
  P.bed = [562, 241, 0];          // 11 cm off the right wall, so the curtains hang beside it
  P.music = P.nookside = P.curtains = P.rack = [0, 0, 0];
  P.art_long = [classic ? 0 : -46, 0, 0];
  if (a.sofa === 'shelf') {
    const y = a.desk === 'door' ? 258 : 232;
    P.sofa = [349, y, 90]; P.rug = [198, y, 0]; P.table = [208, y, 0];
  } else {
    P.sofa = [276, 470, 180]; P.rug = [228, 345, 0]; P.table = [232, 362, 90];
  }
  P.wing = a.sofa === 'window' ? [345, 225, 90] : a.desk === 'door' ? [190, 408, 160] : [481, 448, 150];
  if (a.desk === 'door') { P.desk = [290, 45, 0]; P.chair = [300, 112, 195]; }
  else { P.desk = [276, 478, 180]; P.chair = [272, 408, -8]; }
  if (a.wardrobe === 'door') P.wardrobe4 = [286, 29, 0]; else P.wardrobe3 = [632, 440, 90];
  if (dresserCarriesTv) P[a.tv === 'towers' ? 'tvC' : 'tvD'] = [25, 221, -90];
  else {
    P[a.tv === 'towers' ? 'tvB' : 'tvA'] = a.tv === 'towers' ? [24, 242, -90] : [24, 258, -90];
    P.malm = a.wardrobe === 'door' ? [637, 436, 90] : a.desk === 'door' ? [318, 494, 180] : [268, 25, 0];
  }
  P.plant1 = a.sofa === 'window' ? [396, 480, 0] : a.desk === 'door' ? [190, 490, 0] : [402, 482, 0];
  P.plant2 = a.wardrobe === 'nook' ? [562, 478, 0] : [582, 488, 0];      // clear of the wardrobe front
  return P;
}

// A point in a group's own metres (front = -y, as in Blender) -> world x/z in metres.
function toWorld([px, py, rot], lx, ly) {
  const t = -rot * Math.PI / 180;
  return [px * M + lx * Math.cos(t) - ly * Math.sin(t), py * M - (lx * Math.sin(t) + ly * Math.cos(t))];
}

function applyArrangement() {
  const scene3d = loaded[current];
  if (!scene3d || !layout) return;
  standUp();
  const P = arrangement();
  blockers = [];
  for (const [name, rects] of Object.entries(layout.groups)) {
    const node = scene3d.children.find((c) => c.name === 'g_' + name);
    if (!node) { console.error('furniture group missing: ' + name); continue; }
    const place = P[name];
    node.visible = !!place;
    if (!place) continue;
    node.position.set(place[0] * M, name.startsWith('plant') ? 0.015 : 0, place[1] * M);   // the plant models sit a little low
    node.rotation.set(0, -place[2] * Math.PI / 180, 0);
    for (const [x0, x1, y0, y1] of rects) {
      const c = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map(([lx, ly]) => toWorld(place, lx, ly));
      blockers.push({
        name,
        x0: Math.min(...c.map((q) => q[0])) - BODY, x1: Math.max(...c.map((q) => q[0])) + BODY,
        z0: Math.min(...c.map((q) => q[1])) - BODY, z1: Math.max(...c.map((q) => q[1])) + BODY,
      });
    }
  }
  seats = layout.seats.map((s) => {
    if (!s.group) return { name: s.name, x: s.x * M, z: s.y * M, eye: s.eye, yaw: Math.atan2(-s.look[0], -s.look[1]) };
    const place = P[s.group];
    if (!place) return null;
    const [x, z] = toWorld(place, s.lx, s.ly), [fx, fz] = toWorld(place, s.lx, s.ly - 1);
    return { name: s.name, x, z, eye: s.eye, yaw: Math.atan2(-(fx - x), -(fz - z)) };
  }).filter(Boolean);
  scene3d.traverse((o) => { if (o.name.startsWith('i_floorlamp') && !o.userData.moved) { o.position.z -= 0.13; o.position.x += 0.38; o.userData.moved = true; } });   // clear of the curtain
  // the fabric boxes in the big KALLAX are the owner's own: grey-blue
  const big = scene3d.children.find((c) => c.name === 'g_kallax');
  big?.traverse((o) => { if (o.isMesh && /^box/.test(o.name) && !o.userData.blue) { o.material = o.material.clone(); o.material.color.set('#7d8da0'); o.userData.blue = true; } });
  applyAllModels();
  updateRack();
  updateLights();
  if (!inside(state.pos.x, state.pos.z)) state.pos.set(1.1, EYE, 1.55);     // do not end up inside a piece
}

// Some choices exclude each other; picking one moves the other.
function setArea(key, value) {
  area[key] = value;
  if (key === 'desk' && value === 'window') area.sofa = 'shelf';
  if (key === 'desk' && value === 'door') area.wardrobe = 'nook';
  if (key === 'sofa' && value === 'window') { area.desk = 'door'; area.wardrobe = 'nook'; }
  if (key === 'wardrobe' && value === 'door') { area.desk = 'window'; area.sofa = 'shelf'; }
  for (const b of document.querySelectorAll('#areas button[data-area]')) b.setAttribute('aria-pressed', String(area[b.dataset.area] === b.dataset.value));
  applyArrangement();
}

async function setFurnishing(name) {
  for (const b of $('styles').children) b.setAttribute('aria-pressed', String(b.dataset.style === name));
  current = name;
  standUp();
  for (const [k, g] of Object.entries(loaded)) g.visible = k === name;
  $('areas').hidden = name === 'empty';
  $('arrange').hidden = name === 'empty';
  $('listbtn').hidden = name === 'empty';
  select(null);
  try { syncExtras(); } catch { /* at startup, before those pieces exist */ }
  if (name === 'empty') { blockers = []; seats = []; applyScheme('today'); return; }
  applyScheme('white');
  try {
    if (!layout) layout = await (await fetch('./scenes/layout.json')).json();
    if (!loaded[name]) {
      $('loading').hidden = false;
      $('loading').textContent = 'Loading furniture…';
      const gltf = await loader.loadAsync(`./scenes/${name}.glb`, (e) => {
        if (e.total) $('loading').textContent = `Loading furniture… ${Math.round(e.loaded / e.total * 100)} %`;
        else if (e.loaded) $('loading').textContent = `Loading furniture… ${(e.loaded / 1e6).toFixed(1)} MB`;
      });
      gltf.scene.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = o.receiveShadow = true;
        if (o.material.transparent || o.material.emissiveIntensity > 0.5 && o.material.emissive.getHex()) o.castShadow = false;
      });
      loaded[name] = gltf.scene;
      world.add(gltf.scene);
    }
  } catch (e) {
    fail('Could not load the furniture for this style.');
    throw e;
  } finally {
    $('loading').hidden = true;
  }
  loaded[name].visible = current === name;
  if (current === name) applyArrangement();
}

function nearestSeat() {
  if (current === 'empty' || state.mode !== 'walk') return null;
  let best = null, bestD = 1.25;
  for (const s of seats) {
    const d = Math.hypot(s.x - state.pos.x, s.z - state.pos.z);
    if (d < bestD) { best = s; bestD = d; }
  }
  return best;
}

function sitDown(s) {
  standPos = state.pos.clone();
  seated = s;
  state.pos.set(s.x, s.eye, s.z);
  state.yaw = s.yaw;
  state.pitch = -0.05;
}

function standUp() {
  if (!seated) return;
  seated = null;
  state.pos.copy(standPos);
  state.pos.y = EYE;
}

// ---- tap a piece: what it is, whether it stays, and what to buy ------------------
// items.json describes every piece; pieces to buy carry product options with links.
let items = {}, selected = null, selectedId = null;
const choices = (() => { try { return JSON.parse(localStorage.getItem('roomplan.choices')) || {}; } catch { return {}; } })();
const saveChoices = () => { try { localStorage.setItem('roomplan.choices', JSON.stringify(choices)); } catch { /* private mode */ } };
let measurements = {};
fetch('./scenes/measurements.json').then((r) => r.json()).then((d) => { measurements = d; }).catch(() => {});
fetch('./scenes/items.json').then((r) => r.json()).then((d) => { items = d; renderList(); applyAllModels(); }).catch(() => {});

const GROUP_ITEM = { g_malm: 'dresser', g_wardrobe3: 'wardrobe', g_wardrobe4: 'wardrobe', g_plant1: 'plant', g_plant2: 'plant', g_tvA: 'tvboard',
  g_tvB: 'hifi', g_tvC: 'hifi', g_tvD: 'dresser', g_music: 'musicstand', g_nookside: 'art', g_art_long: 'art' };
const MESH_ITEM = [[/^(artframe|mount|print|shape)/, 'art'], [/^(amp|cdplayer|knob|tray)/, 'hifi'], [/^(curtain|rod)/, 'curtains']];

function itemOf(object) {
  for (const [re, id] of MESH_ITEM) if (re.test(object.name)) return [id, object.parent];
  for (let o = object; o; o = o.parent) {
    if (o.name.startsWith('i_')) return [o.name.slice(2).replace(/[._]?\d+$/, ''), o];
    if (o.name.startsWith('g_')) return [GROUP_ITEM[o.name] || o.name.slice(2), o];
  }
  return [null, null];
}

// ---- product stand-ins -----------------------------------------------------------
// models.json gives, per product option ("item/index"), a rough model built from boxes, cylinders
// and spheres at the product's real measurements (cm; origin = centre of the footprint on the floor,
// x = width, y = up, z = depth with the front at +z), or just a colour for things like curtains.
// The option chosen for an item replaces the generic piece in the room.
let models = {};
fetch('./scenes/models.json').then((r) => r.json()).then((d) => { models = d; applyAllModels(); }).catch(() => {});
const SOLO_GROUPS = new Set(['g_wardrobe3', 'g_wardrobe4', 'g_table', 'g_rug']);     // groups that are one product
const RECOLOUR = { art: /^artframe/, curtains: /^curtain/, curtainrods: /^rod/ };
const pendantProxy = new THREE.Group();
world.add(pendantProxy);

function nodesOf(id) {
  const scene3d = loaded[current], out = [];
  if (!scene3d) return out;
  scene3d.traverse((o) => {
    if (o.name.startsWith('i_') && o.name.slice(2).replace(/[._]?\d+$/, '') === id) out.push(o);
    else if (SOLO_GROUPS.has(o.name) && (GROUP_ITEM[o.name] || o.name.slice(2)) === id) out.push(o);
  });
  return out;
}

// ---- evening: which lamps are on, and how far their light reaches ---------------------------------
const NOOK_X = [4.94, 6.30], NOOK_Y = 1.25,          // clear of the two pictures above the bed
  NOOK_UNUSED = 0, NOOK_Z = corner.C.y;      // on the wall behind the headboard
// [x, z, turn]: where they stand in the room (metres); the stand-in's front (+z) is turned to face the room
const EXTRA = {
  guitarcase: () => [0.30, 4.50, Math.PI / 2],
  neonsign: () => [0.005, 3.5, Math.PI / 2],                                     // on the TV wall, above the window-side record tower                                   // along the TV wall, in the practice corner
  boardtop: () => [0.25, 2.42, Math.PI / 2],                                       // on the lowboard's top, under the wall-mounted TV
  bike: () => [2.67, 0.004, 0],                                                    // the owner's road bike, hung above the dresser                                             // on the door wall, centred over the dresser
  tallmirror: () => [3.936, 0.89, -Math.PI / 2],                                   // on the short wall round the corner from the dresser
  deskstorage: () => (area.desk === 'window' ? [3.2, 4.88, Math.PI] : [3.42, 0.3, 0]),      // inside the desk's leg   // under one end of the desk
};
const extraGroups = Object.fromEntries(Object.keys(EXTRA).map((id) => { const g = new THREE.Group(); world.add(g); return [id, g]; }));
const nookLamps = new THREE.Group();
world.add(nookLamps);
const light = { time: 'day', on: { tv: false, sign: false, ceiling: true, floor: true, bedside: true, dresser: true, desk: true, nook: true } };
const LAMPS = { tv: ['TV', 2.6], sign: ['Neon sign', 2.2], ceiling: ['Ceiling', 10], floor: ['Floor lamp', 5], bedside: ['Bedside', 1.6], dresser: ['Dresser', 1.6], desk: ['Desk', 2.5], nook: ['Bed wall', 3] };
const lampLights = [];
function updateLights() {
  const night = light.time === 'evening';
  hemi.intensity = night ? 0.07 : 1.25;
  sun.intensity = night ? 0 : 3.2;
  scene.background.set(night ? '#10151d' : '#dfe7ee');
  lamp.castShadow = night;                 // so the shelf really shades the bed corner from the ceiling light
  lamp.shadow.mapSize.set(1024, 1024); lamp.shadow.bias = -0.002; lamp.shadow.normalBias = 0.03;
  for (const l of lampLights) scene.remove(l);
  lampLights.length = 0;
  lamp.intensity = night ? (light.on.ceiling && current !== 'empty' || current === 'empty' ? LAMPS.ceiling[1] : 0) : 5;
  const scene3d = loaded[current];
  if (night && scene3d) {
    const spots = [];
    const top = (o) => { o.updateWorldMatrix(true, true); const b = new THREE.Box3().setFromObject(o); return b.isEmpty() ? null : [(b.min.x + b.max.x) / 2, b.max.y - 0.13, (b.min.z + b.max.z) / 2]; };
    const shown = (o) => { for (let q = o; q && q !== world; q = q.parent) if (!q.visible) return false; return true; };
    scene3d.traverse((o) => {
      if (!shown(o)) return;
      const key = o.name.startsWith('i_floorlamp') ? 'floor' : o.name.startsWith('i_desklamp') ? 'desk'
        : o.name.startsWith('i_tablelamp') ? (o.parent?.name === 'g_nookside' ? 'bedside' : 'dresser') : null;
      if (key && light.on[key]) { const t = top(o); if (t) spots.push([key, t]); }
    });
    if (light.on.nook && nookLamps.userData.kind === 'strip') spots.push(['nook', [(NOOK_X[0] + NOOK_X[1]) / 2, 1.05, NOOK_Z + 0.06]]);
    else if (light.on.nook && nookLamps.userData.kind) for (const x of NOOK_X) spots.push(['nook', [x, NOOK_Y, NOOK_Z + 0.16]]);
    if (light.on.sign && extraGroups.neonsign.children.length) { spots.push(['sign', [0.10, 1.80, EXTRA.neonsign()[1]]]); spots.push(['sign', [0.45, 1.80, EXTRA.neonsign()[1]]]); }
    if (light.on.tv) scene3d.traverse((o) => {            // a running TV: cool light from a little in front of the screen
      if (!o.isMesh || !o.name.startsWith('screen') || !shown(o)) return;
      o.updateWorldMatrix(true, false);
      const c = new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()), out = new THREE.Vector3(3.3 - c.x, 0, 2.6 - c.z).normalize();
      spots.push(['tv', [c.x + out.x * 0.35, c.y, c.z + out.z * 0.35]]);
    });
    for (const [key, t] of spots) {
      const l = new THREE.PointLight(key === 'sign' ? '#2f55ff' : key === 'tv' ? '#a9c6ff' : '#ffd9a6', LAMPS[key][1], key === 'sign' ? 5 : 8, 1.9);
      l.position.set(...t);
      scene.add(l); lampLights.push(l);
    }
  }
  // the TV's picture: a soft, bright image when it runs, black glass when it is off
  const tvOn = night && light.on.tv;
  scene3d?.traverse((o) => {
    if (!o.isMesh || !o.name.startsWith('screen')) return;
    const m = o.material;
    m.userData.color0 ??= m.color.clone();
    m.emissive.set(tvOn ? '#9fbcff' : '#000000'); m.emissiveIntensity = tvOn ? 1.6 : 0;
    m.color.copy(tvOn ? new THREE.Color('#5f78b8') : m.userData.color0);
  });
  // the sign: off, pale letters on a blue board; on, the letters glow blue and the wall behind it gets a royal-blue halo
  const signOn = night && light.on.sign;
  extraGroups.neonsign.traverse((o) => {
    if (!o.isMesh) return;
    const m = o.material;
    if (m.userData.glow0 === undefined) { m.userData.glow0 = m.emissiveIntensity; m.userData.color0 = m.color.clone(); }
    if (!m.userData.glow0) return;
    const back = m.userData.glow0 >= 0.8;                 // the plate behind the board
    m.emissive.set(back ? '#1238ff' : '#3d6dff');
    m.emissiveIntensity = signOn ? (back ? 3.2 : 1.7) : 0;
    m.color.copy(signOn ? new THREE.Color(back ? '#1238ff' : '#7f9dff') : m.userData.color0);
  });
  for (const b of document.querySelectorAll('#areas button[data-lamp]')) { b.setAttribute('aria-pressed', String(light.on[b.dataset.lamp])); b.disabled = !night; }
  for (const b of document.querySelectorAll('#areas button[data-time]')) b.setAttribute('aria-pressed', String(light.time === b.dataset.time));
}

// Records for a shelf unit, standing in its compartments ("bays", cm): one instanced mesh of thin sleeves.
function recordsFor(def, seed) {
  const palette = ['#e9e4d8', '#2f5f5a', '#d98a3d', '#1c1c1e', '#b5533c', '#f4f2ee', '#3d4a66', '#c9b07a'];
  let n = seed * 7 + 3; const rnd = () => { n = (n * 16807) % 2147483647; return n / 2147483647; };
  const spots = [];
  const depth = Math.min(31.5, def.dims[1] - 1.5);
  for (const b of def.bays) {
    const tall = Math.min(31.5, b.h - 0.6);
    if (b.bin) { for (let z = -depth / 2 + 1; z < depth / 2 - 1; z += 0.9 + rnd() * 0.5) spots.push([(b.x[0] + b.x[1]) / 2, b.y + tall / 2, z - 1, 31.5, tall, 0.5, 0]); continue; }   // browsing bin: sleeves face the front
    const full = rnd() > 0.25 ? 1 : 0.55 + rnd() * 0.3;
    for (let x = b.x[0] + 0.6; x < b.x[0] + (b.x[1] - b.x[0]) * full - 0.6; x += 0.75 + rnd() * 0.45) spots.push([x, b.y + tall / 2, def.dims[1] / 2 - depth / 2 - 1.2, 0.5, tall, depth, (rnd() - 0.5) * 0.05]);
  }
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ roughness: 0.85 }), spots.length);
  const o = new THREE.Object3D(), col = new THREE.Color();
  spots.forEach(([x, y, z, sx, sy, sz, lean], i) => {
    o.position.set(x * M, y * M, z * M); o.scale.set(sx * M, sy * M, sz * M); o.rotation.set(0, 0, lean); o.updateMatrix();
    mesh.setMatrixAt(i, o.matrix); mesh.setColorAt(i, col.set(palette[Math.floor(rnd() * palette.length)]));
  });
  mesh.castShadow = true; mesh.name = 'records';
  return mesh;
}

// Everything on the TV wall follows the chosen board and towers: towers close up to the board, the TV stands on
// the board, the hi-fi stands on the towers; on a unit whose top is partly open, the speakers move onto the board.
const TV_WALL_GAP = 2.5, TV_WALL_BOTTOM = 78;      // cm: a flat wall bracket; lower edge of the set above the floor
function layoutTvWall() {
  const scene3d = loaded[current];
  const bDef = models[`tvboard/${shown.tvboard ?? chosenIndex('tvboard')}`], cDef = models[`cubes/${shown.cubes ?? chosenIndex('cubes')}`];
  for (const g of scene3d?.children || []) {
    if (!/^g_tv[A-D]$/.test(g.name)) continue;
    const board = g.children.find((c) => c.name.startsWith('i_tvboard'));
    const bOn = board?.userData.proxy && bDef?.dims, cOn = cDef?.dims && g.children.some((c) => c.name.startsWith('i_cubes') && c.userData.proxy);
    const boardTop = bOn ? (bDef.top ?? bDef.dims[2]) * M : null, half = bOn ? bDef.dims[0] * M / 2 : 0.70;
    const shift = g.name === 'g_tvB' ? Math.max(half, 0.63) - 0.70 : 0;        // never closer than the 123 cm TV is wide
    const fDef = models['cubeframe/0'], framesOn = (shown.cubeframe ?? chosenIndex('cubeframe')) >= 0;
    const tower = [0, 1].map((k) => {           // each tower by its own model: 0 = left of the TV, 1 = right
      const d = k && shown['cubes:2'] != null ? models[`cubes/${shown['cubes:2']}`] : cDef, on = cOn && d?.dims;
      const fits = !on || (Math.abs(d.dims[0] - 76.5) < 1.5 && d.dims[1] > 38);       // IKEA's underframe carries a 77 cm KALLAX only
      const legs = fits && fDef && framesOn ? fDef.dims[2] * M : 0;
      return { legs, lift: (on ? d.dims[2] * M - 0.765 : 0) + legs, closed: on && d.closedTop ? (d.closedTop[0] + d.closedTop[1]) / 2 * M : null, w: on ? d.dims[0] * M : 0.765 };
    });
    for (const c of g.children) {
      if (c === board) continue;
      c.userData.x0 ??= c.position.x; c.userData.y0 ??= c.position.y;
      const x0 = c.userData.x0, side = Math.sign(x0), { legs, lift, closed, w: towerW } = tower[+(x0 > 0)];
      c.position.x = x0; c.position.y = c.userData.y0;
      if (c.name.startsWith('i_speaker')) c.visible = true;
      if (c.name.startsWith('i_tv')) {
        if (boardTop != null) c.position.y = boardTop;
        const set = c.userData.tvSet, foot = c.userData.tvFoot;
        if (set) {                                    // the real set: on its foot on the board, or hung on the wall behind it
          const [cx, y0, cz] = c.userData.tvAt, wall = rack.tv === 'wall' && /^g_tv[AB]$/.test(g.name);
          foot.visible = !wall;
          set.position.set(cx, y0 + models['tv/stand'].dims[2] * M, cz);
          if (wall) {
            c.updateWorldMatrix(true, false);
            const w = new THREE.Vector3().setFromMatrixPosition(c.matrixWorld), back = c.worldToLocal(new THREE.Vector3(0, w.y, w.z));      // the wall (x = 0) straight behind it
            set.position.z = back.z + (TV_WALL_GAP + models['tv/own'].dims[1] / 2) * M;
            set.position.y = TV_WALL_BOTTOM * M - c.position.y;
          }
        }
        continue;
      }
      if (Math.abs(x0) <= 0.7) continue;
      const grow = g.name === 'g_tvB' ? (towerW - 0.765) / 2 : 0;       // wider towers still start at the board's end
      c.position.x = x0 + side * (shift + grow);
      if (c.name.startsWith('i_cubes')) {                 // on its underframe, or on the floor
        c.position.y = c.userData.y0 + legs;
        if (legs && !c.userData.frame) { const f = buildProxy(fDef); f.userData.extra = true; f.name = 'underframe'; f.position.y = -fDef.dims[2] * M; c.add(f); c.userData.frame = f; }
        if (c.userData.frame) c.userData.frame.visible = legs > 0;
        continue;
      }
      if (c.userData.y0 < 0.5) continue;
      c.position.y = c.userData.y0 + lift;
      if (closed == null) continue;
      c.visible = !c.name.startsWith('i_speaker');      // no closed top left for the speakers: they need their own stands, not shown
      if (!c.visible) continue;
      else c.position.x += side * (closed - 0.105);                    // turntable and amp centred on the closed part
    }
  }
}

let mirrorEnv = null;
function buildProxy(def) {
  const g = new THREE.Group();
  mirrorEnv ??= new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;   // something for mirror doors to reflect
  if (def.svg) {                              // a rug: its pattern is an own drawing (SVG, 1 unit = 1 cm, x = longer side)
    const [w, d] = def.rug, t = (def.thick || 1) * M;
    const img = new Image();
    const tex = new THREE.Texture(img);
    tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
    img.onload = () => { tex.needsUpdate = true; };
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(def.svg.replace('<svg', `<svg width="${Math.round(w * 6)}" height="${Math.round(d * 6)}"`));
    const edge = new THREE.MeshStandardMaterial({ color: def.edge || '#d8cfc0', roughness: 1 });
    const top = new THREE.MeshStandardMaterial({ map: tex, roughness: 1 });
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w * M, t, d * M), [edge, edge, top, edge, edge, edge]);
    mesh.position.y = t / 2; mesh.receiveShadow = true;
    g.add(mesh);
    return g;
  }
  for (const p of def.parts) {
    let geo;
    if (p.shape === 'group') {                // parts that move and turn together
      const sub = buildProxy({ parts: p.parts });
      const at = p.pos || [0, 0, 0];
      sub.position.set(at[0] * M, at[1] * M, at[2] * M);
      if (p.rot) sub.rotation.set(p.rot[0] * Math.PI / 180, p.rot[1] * Math.PI / 180, p.rot[2] * Math.PI / 180);
      if (p.scale) sub.scale.set(...p.scale);
      g.add(sub);
      continue;
    }
    if (p.shape === 'text') {                 // a line of lettering lying on the face: from/to are the ends of its baseline [x, z];
      // the letters stay upright and step up along the line (a vertical shear), they are not rotated
      const [x1, z1] = p.from, [x2, z2] = p.to, wcm = x2 - x1, rise = z1 - z2, hcm = p.h || 1.6, pad = hcm * 0.5, PX = 36;
      const cv = document.createElement('canvas');
      cv.width = Math.round(wcm * PX); cv.height = Math.round((Math.abs(rise) + hcm + 2 * pad) * PX);
      const ctx = cv.getContext('2d');
      ctx.font = `700 ${hcm * PX * 1.38}px Arial, Helvetica, sans-serif`;
      const fit = cv.width / ctx.measureText(p.text).width;
      ctx.setTransform(fit, -rise / wcm * fit, 0, 1, 0, cv.height - pad * PX - (rise < 0 ? -rise * PX : 0));
      ctx.fillStyle = p.color || '#ffffff'; ctx.textBaseline = 'alphabetic';
      ctx.fillText(p.text, 0, 0);
      const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
      const mesh = new THREE.Mesh(new THREE.PlaneGeometry(wcm * M, cv.height / PX * M), new THREE.MeshStandardMaterial({ map: tex, transparent: true, roughness: 0.8, depthWrite: false }));
      mesh.rotation.x = -Math.PI / 2;
      mesh.position.set((x1 + x2) / 2 * M, (p.y || 0) * M, ((z1 + z2) / 2 - hcm / 2) * M);
      g.add(mesh);
      continue;
    }
    if (p.shape === 'prism') {                // an outline [[x, z], ...] in cm, extruded upward by h (smooth: true rounds it)
      const pts = p.outline.map(([x, z]) => new THREE.Vector2(x * M, -z * M));
      const shape = new THREE.Shape(p.smooth ? new THREE.SplineCurve([...pts, pts[0]]).getPoints(pts.length * 8) : pts);
      geo = new THREE.ExtrudeGeometry(shape, { depth: p.h * M, bevelEnabled: !!p.bevel, bevelThickness: (p.bevel || 0) * M, bevelSize: (p.bevel || 0) * M, bevelSegments: 3, curveSegments: 24 });
      geo.rotateX(-Math.PI / 2);              // outline lies on the floor plane, extrusion goes up from y = 0
    } else if (p.shape === 'box') geo = new THREE.BoxGeometry(p.size[0] * M, p.size[1] * M, p.size[2] * M);
    else if (p.shape === 'cyl') geo = new THREE.CylinderGeometry((p.r2 ?? p.r) * M, p.r * M, p.h * M, 40, 1, !!p.open);
    else if (p.shape === 'tube') geo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(p.points.map((q) => new THREE.Vector3(q[0] * M, q[1] * M, q[2] * M))), Math.max(8, p.points.length * 10), p.r * M, 12, false);   // a bent rod through the points
    else geo = new THREE.SphereGeometry(p.r * M, 28, 18);
    const see = p.opacity != null && p.opacity < 1;
    const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
      color: p.color || '#cccccc', roughness: p.rough ?? 0.7, metalness: p.metal ?? 0, transparent: see, opacity: p.opacity ?? 1,
      emissive: p.glow ? p.color : '#000000', emissiveIntensity: p.glow || 0, side: p.open ? THREE.DoubleSide : THREE.FrontSide }));
    if (p.name === 'screen') mesh.name = 'screen';      // the TV's picture: the evening light and the renders look for it
    const at = p.pos || [0, 0, 0];
    mesh.position.set(at[0] * M, at[1] * M, at[2] * M);
    if (p.scale) mesh.scale.set(...p.scale);          // squash a sphere into an ellipsoid, a cylinder into an oval
    if (p.rot) mesh.rotation.set(p.rot[0] * Math.PI / 180, p.rot[1] * Math.PI / 180, p.rot[2] * Math.PI / 180);
    if ((p.metal ?? 0) >= 0.95 && (p.rough ?? 0.7) <= 0.1) { mesh.material.envMap = mirrorEnv; mesh.material.envMapIntensity = 0.9; }
    mesh.castShadow = mesh.receiveShadow = !see && !p.glow;
    g.add(mesh);
  }
  return g;
}

// Show option `idx` of an item in the room (-1 = left out, undefined model = the generic piece).
const shown = {};            // the option each item currently shows (hovering shows one without choosing it)
function applyModel(id, idx, slot) {
  if (slot === 1) shown[id + ':2'] = idx; else { shown[id] = idx; if (slot == null) delete shown[id + ':2']; }
  const def = idx >= 0 ? models[`${id}/${idx}`] : null;
  const it = items[id];
  if (!it?.options?.length) return;
  if (id === 'nooklight') {                // two plug-in wall lamps above the headboard, or a light strip behind it
    nookLamps.clear();
    nookLamps.userData.kind = idx >= 0 ? (def?.kind || 'wall') : null;
    if (idx >= 0 && def?.parts) NOOK_X.forEach((x, i) => { const g = buildProxy(def); g.position.set(x, NOOK_Y, NOOK_Z); if (i === 0) g.scale.x = -1; nookLamps.add(g); });    // a mirrored pair
    if (idx >= 0 && def?.kind === 'strip') {
      const strip = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.012, 0.012), new THREE.MeshStandardMaterial({ color: '#fff1d0', emissive: '#ffd9a0', emissiveIntensity: 1.2 }));
      strip.position.set((NOOK_X[0] + NOOK_X[1]) / 2, 1.02, NOOK_Z + 0.006);
      nookLamps.add(strip);
    }
    updateLights();
    return;
  }
  if (EXTRA[id]) {                         // pieces that stand in the room outside the furniture file
    const g = extraGroups[id];
    g.clear();
    if (idx >= 0 && def?.parts && current !== 'empty') {
      const [x, z, ry] = EXTRA[id]();
      const pr = buildProxy(def);
      g.position.set(x, 0, z); g.rotation.y = ry; g.add(pr);
      if (id === 'boardtop') {             // it stands on whichever board is chosen, and needs the TV on the wall
        const b = models[`tvboard/${shown.tvboard ?? chosenIndex('tvboard')}`];
        g.position.y = ((b?.top ?? b?.dims?.[2] ?? 52)) * M;
        g.visible = rack.tv === 'wall';           // only under a TV that hangs on the wall; with the TV on its foot it is left out, like the underframes under other towers
      }
    }
    if (id === 'neonsign') updateLights();
    if (id === 'bike') { rack.bike = extraGroups.bike.children.length ? 'hung' : 'off'; updateRack(); }       // keeps the Arrange switch in step
    return;
  }
  if (id === 'pendant') {
    pendantProxy.clear();
    const show = def?.parts;
    if (show) { const g = buildProxy(def); g.position.set(lamp.position.x, H, lamp.position.z); pendantProxy.add(g); }
    emptyLamp.forEach((o) => { o.visible = !show && idx >= 0; });
    return;
  }
  if (RECOLOUR[id]) {
    const scene3d = loaded[current];
    if (!scene3d) return;
    scene3d.traverse((o) => {
      if (!o.isMesh || !RECOLOUR[id].test(o.name)) return;
      if (!o.userData.own) { o.userData.own = true; o.userData.base = o.material.color.clone(); o.material = o.material.clone(); }
      // curtains are sheer: daylight washes the fabric colour out, so show it lighter than the swatch
      o.material.color.copy(def?.color ? new THREE.Color(def.color).lerp(new THREE.Color('#ffffff'), id === 'curtains' ? 0.12 : 0) : o.userData.base);
      if (id === 'curtainrods') {            // satin metal that still shows its colour without reflections to pick up
        o.material.metalness = 0.2; o.material.roughness = 0.45;
        const thick = (it.options[idx]?.dims?.dia || 2.8) / 2;      // the generic rod is 2 cm
        if (!o.userData.s0) o.userData.s0 = o.scale.clone();
        const b = new THREE.Box3().setFromObject(o), sz = b.getSize(new THREE.Vector3());
        o.scale.copy(o.userData.s0);
        if (sz.x > sz.z) o.scale.multiply(new THREE.Vector3(1, thick, thick)); else o.scale.multiply(new THREE.Vector3(thick, thick, 1));
      }
      o.visible = idx >= 0;
    });
    if (id === 'art') scene3d.traverse((o) => { if (o.isMesh && /^(mount|print|shape)/.test(o.name)) o.visible = idx >= 0; });      // no frames, no pictures
    return;
  }
  for (const node of nodesOf(id)) {
    if (slot != null && slotOf(id, node) !== slot) continue;
    if (node.userData.proxy) { node.remove(node.userData.proxy); node.userData.proxy = null; }
    const proxy = (def?.parts || def?.svg) ? buildProxy(def) : null;
    // a cube shelf keeps its contents (records, boxes); only its boards are swapped
    // ... but only where they fit: records laid out for the 77 cm cube would poke through other units' boards
    const likeKallax = def?.dims && Math.abs(def.dims[0] - 76.5) < 1.5 && Math.abs(def.dims[2] - 76.5) < 1.5 && def.dims[1] > 38;
    const keep = id === 'cubes' && proxy && likeKallax ? (c) => !/^(top|bottom|side|v|h)(_?\d+)?$/.test(c.name) : () => false;
    // pieces that carry something (TV, turntable, bedside lamp) never vanish: left out means the plain stand-in stays
    const carries = id === 'tvboard' || id === 'sidetable' || id === 'cubes';
    for (const c of node.children) if (!c.userData.extra) c.visible = (!proxy && (idx >= 0 || carries)) || keep(c);
    if (id === 'cubes' && proxy && def.hideBelow) {       // closed doors: nothing shows through them
      const b = new THREE.Box3();
      node.updateWorldMatrix(true, true);          // the tower may just have been lifted onto its underframe
      for (const c of node.children) if (c.visible && !c.userData.extra && c !== proxy) { b.setFromObject(c); if ((b.min.y + b.max.y) / 2 - (node.position.y - (node.userData.y0 ?? node.position.y)) < def.hideBelow * M) c.visible = false; }
    }
    if (proxy) {
      // pieces that stand against a wall keep their back where the generic piece had it
      const generic = { wardrobe: 58, tvboard: 45, cubes: 39 }[id];
      if (generic && def.dims) proxy.position.z = (def.dims[1] - generic) / 2 * M;
      if (id === 'rug') proxy.rotation.y = Math.PI / 2;      // long side parallel to the sofa
      node.add(proxy); node.userData.proxy = proxy;
    }
    if (id === 'cubes' && proxy && def.bays) { const mirrored = node.position.x < 0 && def.closedTop; if (mirrored) proxy.scale.x = -1; proxy.add(recordsFor(def, node.name.length)); }
    if (id === 'sidetable') {               // the bedside lamp stands on it
      const lampNode = node.parent.children.find((c) => c.name.startsWith('i_tablelamp'));
      if (lampNode) { lampNode.userData.y0 ??= lampNode.position.y; lampNode.position.y = proxy && def.dims ? (def.top ?? def.dims[2]) * M : lampNode.userData.y0; }
    }
  }
  if (id === 'cubeframe') { layoutTvWall(); return; }
  if (id === 'cubes' || id === 'cubeboxes') {       // boxes in the towers only when boxes are chosen
    const on = (shown.cubeboxes ?? chosenIndex('cubeboxes')) >= 0;
    loaded[current]?.traverse((o) => {
      if (!/^i_cubes/.test(o.name)) return;
      const contents = o.children.some((c) => /^lp/.test(c.name) && c.visible);       // this tower shows the generic records
      for (const c of o.children) if (/^box/.test(c.name)) c.visible = on && contents;
      // no boxes: their cubes hold records too, unless a door hides them
      const d = models[`cubes/${slotOf('cubes', o) ? (shown['cubes:2'] ?? shown.cubes) : shown.cubes}`];
      o.updateWorldMatrix(true, true);
      for (const c of o.children) {
        if (!/^box/.test(c.name)) continue;
        if (!c.userData.fill) {
          const bb = new THREE.Box3().setFromObject(c), lo = o.worldToLocal(bb.min.clone()), hi = o.worldToLocal(bb.max.clone());
          const cx = (lo.x + hi.x) / 2 / M, y0 = Math.round(Math.min(lo.y, hi.y) / M);
          const f = recordsFor({ dims: [76.5, 39, 76.5], bays: [{ x: [cx - 16.6, cx + 16.6], y: y0, h: 33.5 }] }, o.name.length + Math.round(cx));
          f.userData.extra = true; f.userData.y = y0; o.add(f); c.userData.fill = f;
        }
        const f = c.userData.fill;
        f.visible = !on && contents && !(d?.hideBelow && f.userData.y + 16 < d.hideBelow);
      }
    });
  }
  if (id === 'cubes' || id === 'tvboard') layoutTvWall();
  if (id === 'tvboard' && shown.boardtop >= 0) applyModel('boardtop', shown.boardtop);       // what stands on the board follows its height
  if (selected && selectedId === id) marker.setFromObject(selected);
}

// ---- drying rack: up under the ceiling or lowered to hip height, with or without laundry ----------
const rack = { pos: 'up', laundry: 'on', tv: 'wall', bike: 'off' };       // the TV hangs on the wall unless switched to its foot
const RACK_LOW = 0.95;                         // height of the frame when lowered, metres
function rackNode() {
  const scene3d = loaded[current];
  let n = null;
  scene3d?.traverse((o) => { if (o.name.startsWith('i_rack')) n = o; });
  return n;
}
function updateRack() {
  const node = rackNode();
  if (!node) return;
  node.userData.y0 ??= node.position.y;
  if (!node.userData.extras) {
    const g = new THREE.Group();
    g.userData.extra = true;
    const cloth = (color) => new THREE.MeshStandardMaterial({ color, roughness: 0.95, side: THREE.DoubleSide });
    const laundry = new THREE.Group();
    // [along the rack, line position across it, width, drop] in cm; things hang from the lines, 10 cm below the ceiling when raised
    for (const [x, z, w, drop, color] of [[-48, -26, 52, 62, '#e9e4d8'], [22, -26, 46, 48, '#3f5f5a'], [-12, -13, 70, 66, '#d9a066'], [50, -13, 40, 44, '#f4f2ee'],
      [-40, 0, 48, 58, '#8a8f96'], [28, 0, 60, 70, '#e9e4d8'], [-8, 13, 44, 46, '#2f3d2b'], [48, 13, 46, 60, '#c9c2b4'], [-45, 26, 60, 64, '#f4f2ee'], [20, 26, 50, 52, '#b5533c']]) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(w * M, drop * M, 0.012), cloth(color));
      m.position.set(x * M, -0.105 - drop * M / 2, z * M);
      m.castShadow = true;
      laundry.add(m);
    }
    const ropes = new THREE.Group();
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, 1, 6), new THREE.MeshStandardMaterial({ color: '#edede8' }));
      m.position.set(sx * 0.765, 0, sz * 0.225);
      ropes.add(m);
    }
    // an invisible box so the rack is easy to tap
    const grab = new THREE.Mesh(new THREE.BoxGeometry(1.6, 0.14, 0.75), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }));
    grab.position.y = -0.07;
    // the pull cord: from the frame's end along the ceiling to the TV wall and down to a cleat at hand height
    const cordMat = new THREE.MeshStandardMaterial({ color: '#edede8' });
    const cord = new THREE.Group(); cord.name = 'cord';
    const seg = (len, x, y, z, rz) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.003, 0.003, len, 6), cordMat); m.position.set(x, y, z); m.rotation.z = rz; cord.add(m); return m; };
    cord.userData.along = seg(1, 0, 0, 0, Math.PI / 2); cord.userData.down = seg(1, 0, 0, 0, 0);
    const cleat = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.09, 0.03), new THREE.MeshStandardMaterial({ color: '#d9a877' }));
    cord.userData.cleat = cleat; cord.add(cleat);
    world.add(cord); node.userData.cord = cord;
    g.add(laundry, ropes, grab);
    node.add(g);
    node.userData.extras = { laundry, ropes };
  }
  const drop = rack.pos === 'down' ? node.userData.y0 - 0.12 - RACK_LOW : 0;
  node.position.y = node.userData.y0 - drop;
  const { laundry, ropes } = node.userData.extras;
  // washing and ropes follow the chosen frame's size
  const rd = models[`rack/${Math.max(0, chosenIndex('rack'))}`]?.dims, RL = (rd?.[0] || 157) * M, RW = (rd?.[1] || 71) * M;
  laundry.scale.set(RL / 1.57, 1, RW / 0.71);
  ropes.children.forEach((m, i) => m.position.set((i < 2 ? -1 : 1) * (RL / 2 - 0.06), 0, (i % 2 ? 1 : -1) * (RW - 0.033) / 2 * 0.66));
  {                                           // the cord stays on the wall whatever the rack's height
    const c = node.userData.cord, wp = new THREE.Vector3(); node.getWorldPosition(wp);
    const zEnd = wp.z + RL / 2 - 0.06, top = H - 0.02, wallX = 0.02;
    c.userData.along.scale.y = wp.x - wallX; c.userData.along.position.set((wp.x + wallX) / 2, top, zEnd);
    c.userData.down.scale.y = top - 1.25; c.userData.down.position.set(wallX, (top + 1.25) / 2, zEnd);
    c.userData.cleat.position.set(0.012, 1.25, zEnd);
    c.visible = current !== 'empty' && shown.rack !== -1 && node.visible !== false;
  }
  laundry.visible = rack.laundry === 'on';
  ropes.visible = drop > 0;
  for (const m of ropes.children) { m.scale.y = drop + 0.12; m.position.y = (drop + 0.12) / 2 - 0.12; }
  blockers = blockers.filter((b) => b.name !== 'rack');
  if (drop > 0) {                             // lowered, it stands in the way like furniture
    node.updateWorldMatrix(true, true);
    const box = new THREE.Box3().setFromObject(node.userData.proxy || node);
    blockers.push({ name: 'rack', x0: box.min.x - BODY, x1: box.max.x + BODY, z0: box.min.z - BODY, z1: box.max.z + BODY });
    if (!seated && !inside(state.pos.x, state.pos.z)) state.pos.set(2.6, EYE, 1.55);     // step out from under it
  }
  if (selected && selectedId === 'rack') marker.setFromObject(selected);
  for (const b of document.querySelectorAll('#areas button[data-rack]')) b.setAttribute('aria-pressed', String(rack[b.dataset.rack] === b.dataset.value));
}

function exportText() {
  const lines = ['Room plan – my choices', `Layout: desk ${area.desk}, sofa ${area.sofa}, wardrobe ${area.wardrobe}, TV wall ${area.tv}`, ''];
  let total = 0;
  for (const [id, it] of Object.entries(items)) {
    if (!it?.options?.length) continue;
    const idx = chosenIndex(id), o = it.options[idx];
    if (isMixed(id)) {
      [0, 1].forEach((k) => { const i2 = chosenAt(id, k), o2 = it.options[i2]; if (o2) total += o2.price; lines.push(`${it.title} – ${MIX[id][k].toLowerCase()}: ${o2 ? `${o2.name} (${o2.shop}) – ${money(o2.price)}` : 'left out'} [${id}${k ? ':2' : ''}/${i2}]${isOrdered({ id, idx: i2, option: o2 }) ? ' – ordered' : ''}`); });
      continue;
    }
    if (!o) { lines.push(`${it.title}: left out`); continue; }
    const price = o.price * (o.qty || 1); total += price;
    lines.push(`${it.title}: ${o.qty > 1 ? o.qty + ' × ' : ''}${o.name} (${o.shop}) – ${money(price)} [${id}/${idx}${choices[id] == null ? ', default' : ''}]${isOrdered({ id, idx, option: o }) ? ' – ordered' : ''}`);
  }
  lines.push('', `Total: ${money(total)}`);
  return lines.join('\n');
}

const chosenIndex = (id) => choices[id] ?? (items[id]?.status === 'idea' ? (items[id].default ?? -1) : items[id]?.status === 'optional' ? -1 : (items[id]?.default ?? 0));
// Pieces that come as a pair may differ: the second one ("slot 1") has its own choice, kept as "<id>:2".
const MIX = { cubes: ['Left tower', 'Right tower'], tablelamp: ['By the bed', 'On the dresser'] };
const chosenAt = (id, slot) => slot ? (choices[id + ':2'] ?? items[id]?.default2 ?? chosenIndex(id)) : chosenIndex(id);
const isMixed = (id) => !!MIX[id] && chosenAt(id, 1) !== chosenIndex(id);
const slotOf = (id, node) => id === 'cubes' ? +((node.userData.x0 ?? node.position.x) > 0) : id === 'tablelamp' ? +(node.parent?.name !== 'g_nookside') : 0;
function applyChosen(id) { applyModel(id, chosenIndex(id)); if (isMixed(id)) applyModel(id, chosenAt(id, 1), 1); }
const mixTarget = {};          // which of the pair the option list is choosing for: 'both', 0 or 1
// Things that live outside the furniture file belong to the plan only: in the empty room they are hidden,
// the plain ceiling globe is back and it is daytime.
function syncExtras() {
  const plan = current !== 'empty';
  for (const g of [...Object.values(extraGroups), nookLamps, pendantProxy]) g.visible = plan;
  extraGroups.boardtop.visible = plan && rack.tv === 'wall';
  for (const g of Object.values(loaded)) g.traverse((o) => { if (o.userData.cord) o.userData.cord.visible = plan && shown.rack !== -1; });
  emptyLamp.forEach((o) => { o.visible = !plan || !(pendantProxy.children.length); });
  if (!plan) { for (const l of lampLights) scene.remove(l); lampLights.length = 0; hemi.intensity = 1.25; sun.intensity = 3.2; scene.background.set('#dfe7ee'); lamp.intensity = 5; lamp.castShadow = false; }
  else updateLights();
}
// The owner's own pieces, modelled from their photos (models.json, "<item>/own"): they replace the generic shapes.
const OWN_GROUPS = { sofa: 'g_sofa', wing: 'g_wing', bed: 'g_bed', desk: 'g_desk', chair: 'g_chair', dresser: 'g_malm' };
function applyOwn() {
  const scene3d = loaded[current];
  if (!scene3d) return;
  for (const [key, def] of Object.entries(models)) {
    if (!key.endsWith('/own') || !def.parts) continue;
    const id = key.slice(0, -4);
    if (id === 'tv') {
      scene3d.traverse((t) => {
        if (!/^i_tv([._]?\d+)?$/.test(t.name) || t.userData.own) return;
        const b = new THREE.Box3();                     // where the generic TV stood, in the node's own coordinates
        for (const c of t.children) { c.geometry?.computeBoundingBox(); if (c.geometry) b.union(c.geometry.boundingBox.clone().applyMatrix4(c.matrix)); c.visible = false; }
        const cx = (b.min.x + b.max.x) / 2, cz = (b.min.z + b.max.z) / 2;
        const set = buildProxy(def), foot = buildProxy(models['tv/stand']);
        set.userData.extra = foot.userData.extra = true;
        foot.position.set(cx, b.min.y, cz); set.position.set(cx, b.min.y + models['tv/stand'].dims[2] * M, cz);
        t.add(set, foot); t.userData.own = true; t.userData.tvSet = set; t.userData.tvFoot = foot; t.userData.tvAt = [cx, b.min.y, cz];
      });
      continue;
    }
    const targets = [];
    if (OWN_GROUPS[id]) scene3d.children.forEach((c) => { if (c.name === OWN_GROUPS[id]) targets.push(c); });
    else if (id === 'hifi') scene3d.traverse((o) => { if (o.name === 'amp' || /^amp[._]?\d+$/.test(o.name)) targets.push(o); });
    else scene3d.traverse((o) => { if (o.name.startsWith('i_') && o.name.slice(2).replace(/[._]?\d+$/, '') === id) targets.push(o); });
    for (const t of targets) {
      if (t.userData.own) continue;
      const proxy = buildProxy(def);
      proxy.userData.extra = true;
      if (id === 'hifi') {                    // the generic amp, CD player, knob and tray are loose meshes side by side
        const holder = new THREE.Group(); holder.name = 'own_hifi';
        t.geometry.computeBoundingBox();      // the amp's own box, in its parent's coordinates
        const b = t.geometry.boundingBox.clone().applyMatrix4(t.matrix), c = b.getCenter(new THREE.Vector3());
        holder.position.set(c.x, b.min.y, c.z);
        holder.add(proxy); t.parent.add(holder);
        for (const s of t.parent.children) if (/^(amp|cdplayer|knob|tray)/.test(s.name)) s.visible = false;
      } else {
        for (const c of t.children) if (!c.name.startsWith('i_')) c.visible = false;     // keep lamps, vases and such standing on it
        t.add(proxy);
      }
      t.userData.own = true;
    }
  }
}
function applyAllModels() {
  syncExtras();
  applyOwn();
  for (const id of Object.keys(items)) if (items[id]?.options?.length) applyChosen(id);
}

const raycaster = new THREE.Raycaster();
const marker = new THREE.BoxHelper(undefined, '#e07a1f');
marker.visible = false;
scene.add(marker);

function pick(clientX, clientY) {
  const scene3d = loaded[current];
  if (!scene3d || current === 'empty') return;
  const r = canvas.getBoundingClientRect();
  const shown = (o) => { for (let q = o; q && q !== world; q = q.parent) if (!q.visible) return false; return true; };
  const targets = [...scene3d.children, pendantProxy, nookLamps, ...Object.values(extraGroups), ...emptyLamp];
  // thin things (lamp cords, the drying rack's rails) are hard to hit: try the exact spot first, then a ring around it
  let hit = null;
  for (const [dx, dy] of [[0, 0], [10, 0], [-10, 0], [0, 10], [0, -10], [8, 8], [-8, 8], [8, -8], [-8, -8], [18, 0], [-18, 0], [0, 18], [0, -18]]) {
    raycaster.setFromCamera(new THREE.Vector2((clientX + dx - r.left) / r.width * 2 - 1, -(clientY + dy - r.top) / r.height * 2 + 1), camera);
    hit = raycaster.intersectObjects(targets, true).find((h) => shown(h.object));
    if (hit) break;
  }
  if (!hit) { select(null); return; }
  for (let o = hit.object; o; o = o.parent) {
    if (o === nookLamps) { select('nooklight', nookLamps); return; }
    for (const [eid, g] of Object.entries(extraGroups)) if (o === g) { select(eid, g); return; }
    if (o === pendantProxy || emptyLamp.includes(o)) { select('pendant', o === pendantProxy ? pendantProxy : emptyLamp[0]); return; }
  }
  const [id, node] = itemOf(hit.object);
  select(id, node);
}

function select(id, node) {
  selectedId = id; selected = node || null;
  if (id) $('list').hidden = true;
  marker.visible = !!node;
  if (node) marker.setFromObject(node);
  renderCard();
}

const money = (n) => n.toLocaleString('en-GB', { style: 'currency', currency: 'EUR', maximumFractionDigits: n % 1 ? 2 : 0 });
const STATUS = { keep: 'You already own this', new: 'To buy', optional: 'Nice to have', idea: 'An idea, not a product yet' };

function optionRows(id, it) {
  const wrap = document.createElement('div');
  wrap.className = 'options';
  const names = MIX[id], target = names ? (mixTarget[id] ??= isMixed(id) ? 0 : 'both') : 'both';
  const chosen = target === 'both' ? (isMixed(id) ? null : chosenIndex(id)) : chosenAt(id, target);
  const each = names && target !== 'both';           // one of the pair: priced singly
  if (names) {                // the same for both, or one at a time
    const seg = document.createElement('div');
    seg.className = 'group mix'; seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', 'Which one to choose for');
    for (const [value, text] of [['both', 'Both the same'], [0, names[0]], [1, names[1]]]) {
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = text; b.setAttribute('aria-pressed', String(target === value));
      b.onclick = () => { mixTarget[id] = value; renderCard(); };
      seg.append(b);
    }
    wrap.append(seg);
  }
  const choose = (idx) => {
    if (!names) choices[id] = idx;
    else if (target === 'both') { choices[id] = idx; choices[id + ':2'] = idx; }
    else { const other = chosenAt(id, 1 - target); choices[id] = target ? other : idx; choices[id + ':2'] = target ? idx : other; }
    saveChoices(); applyChosen(id); renderList(); if (names) renderCard();
  };
  const row = (idx, label, sub, price, url, shop) => {
    const l = document.createElement('label');
    l.className = 'opt';
    const input = document.createElement('input');
    input.type = 'radio'; input.name = 'opt-' + id; input.checked = chosen === idx;
    input.onchange = () => choose(idx);
    l.onpointerenter = l.onfocusin = () => applyModel(id, idx, each ? target : undefined);                 // look at it before choosing
    l.onpointerleave = l.onfocusout = () => applyChosen(id);
    const text = document.createElement('span');
    text.className = 'opt-text';
    const b = document.createElement('b'); b.textContent = label;
    text.append(b);
    for (const [line, cls] of sub) if (line) { const small = document.createElement('small'); small.textContent = line; if (cls) small.className = cls; text.append(small); }
    const side = document.createElement('span');
    side.className = 'side';
    if (price != null) { const p = document.createElement('span'); p.className = 'price'; p.textContent = money(price); side.append(p); }
    if (url) { const a = document.createElement('a'); a.href = url; a.target = '_blank'; a.rel = 'noopener'; a.textContent = shop || 'Shop'; a.setAttribute('aria-label', `Open at ${shop || 'the shop'}`); side.append(a); }
    l.append(input, text, side);
    return l;
  };
  const order = it.options.map((_, i) => i).sort((a, b) => (b === (it.default ?? 0)) - (a === (it.default ?? 0)));     // first choice on top
  for (const idx of order) { const o = it.options[idx]; const q = each ? 1 : (o.qty || 1); wrap.append(row(idx, (q > 1 ? `${q} × ` : '') + o.name, [[o.exact || o.size, 'dim'], [o.note]], o.price * q, o.url, o.shop)); }
  wrap.append(it.status === 'keep' ? row(-1, 'Lose it', [['Not in the room']], null, null) : row(-1, 'Leave out for now', [['Not counted in the total']], null, null));
  return wrap;
}

function renderCard() {
  const card = $('card');
  const it = items[selectedId];
  card.hidden = !selectedId;
  if (!selectedId) return;
  card.replaceChildren();
  const close = document.createElement('button');
  close.className = 'close'; close.textContent = 'Close'; close.onclick = () => select(null);
  const h = document.createElement('h2'); h.textContent = it ? it.title : selectedId;
  card.append(close, h);
  if (!it) return;
  const tag = document.createElement('p'); tag.className = 'tag ' + it.status; tag.textContent = STATUS[it.status] || '';
  const text = document.createElement('p'); text.textContent = it.text;
  card.append(tag, text);
  if (it.size) { const sz = document.createElement('p'); sz.className = 'size'; sz.textContent = /in the model/i.test(it.size) ? it.size.replace(/^about/, 'About') : 'In the model: ' + it.size; card.append(sz); }
  if (it.options?.length) { const h3 = document.createElement('h3'); h3.textContent = `${it.options.length} options · hover or tap to see each in the room`; card.append(h3, optionRows(selectedId, it)); }
  if (it.options?.length) {                     // everything the shop page lists, for the chosen option
    const m = measurements[`${selectedId}/${Math.max(0, chosenIndex(selectedId))}`];
    if (m?.dimension_text) {
      const d = document.createElement('details');
      const sum = document.createElement('summary');
      sum.textContent = 'All measurements from the shop page';
      const pre = document.createElement('p');
      pre.className = 'size'; pre.style.whiteSpace = 'pre-wrap';
      pre.textContent = m.dimension_text + (m.pack_contents ? '\n\nIn the pack: ' + m.pack_contents : '');
      d.append(sum, pre);
      card.append(d);
    }
  }
}

// What is already ordered: the options named in items.json ("ordered"), plus whatever is ticked or unticked here.
const ticks = (() => { try { return JSON.parse(localStorage.getItem('roomplan.ordered')) || {}; } catch { return {}; } })();
const tickKey = (r) => `${r.id}/${r.idx}`;
const isOrdered = (r) => !!r.option && (ticks[tickKey(r)] ?? (items[r.id]?.ordered || []).includes(r.idx));
function shopping() {
  const rows = [];
  for (const [id, it] of Object.entries(items)) {
    if (!it?.options?.length || it.status === 'keep') continue;      // things you own are not shopping
    if (it.status === 'idea') { const i = chosenIndex(id); rows.push({ id, idx: i, slot: 0, it, option: null, idea: i >= 0 ? it.options[i].name : 'left out' }); continue; }       // ideas show in the list so they can be opened, but cost nothing
    const idx = chosenIndex(id);
    if (isMixed(id)) { [0, 1].forEach((k) => { const o = it.options[chosenAt(id, k)]; rows.push({ id, idx: chosenAt(id, k), slot: k, it: { ...it, title: `${it.title} – ${MIX[id][k].toLowerCase()}` }, option: o ? { ...o, qty: 1 } : null }); }); continue; }
    rows.push({ id, idx, slot: 0, it, option: idx >= 0 ? it.options[idx] : null });
  }
  return rows;
}

function renderList() {
  const rows = shopping();
  const cost = (r) => r.option ? r.option.price * (r.option.qty || 1) : 0;
  const total = rows.reduce((sum, r) => sum + cost(r), 0), done = rows.reduce((sum, r) => sum + (isOrdered(r) ? cost(r) : 0), 0);
  $('listbtn').textContent = rows.length ? `Shopping list · ${money(total - done)}${done ? ' to go' : ''}` : 'Shopping list';
  const list = $('list');
  list.replaceChildren();
  const close = document.createElement('button');
  close.className = 'close'; close.textContent = 'Close'; close.onclick = () => { list.hidden = true; };
  const h = document.createElement('h2'); h.textContent = 'Shopping list';
  const lead = document.createElement('p'); lead.className = 'size';
  lead.textContent = `Tick what you have ordered. Tap a line to see the piece and change the choice. Prices as found on the shop pages${items._checked ? ' on ' + items._checked : ''}; they can change.`;
  list.append(close, h, lead);
  for (const r of rows) {
    const ordered = isOrdered(r);
    const wrapRow = document.createElement('div'); wrapRow.className = 'row' + (ordered ? ' ordered' : '');
    const tick = document.createElement('input'); tick.type = 'checkbox'; tick.checked = ordered; tick.disabled = !r.option;
    tick.setAttribute('aria-label', `${r.it.title}: ordered`);
    tick.onchange = () => { ticks[tickKey(r)] = tick.checked; try { localStorage.setItem('roomplan.ordered', JSON.stringify(ticks)); } catch { /* private mode */ } renderList(); };
    const line = document.createElement('button');
    line.className = 'line' + (r.option || (r.idea && r.idea !== 'left out') ? '' : ' off');
    const name = document.createElement('span');
    const b = document.createElement('b'); b.textContent = r.it.title;
    const small = document.createElement('small');
    small.textContent = r.option ? `${ordered ? 'Ordered · ' : ''}${r.option.qty > 1 ? r.option.qty + ' × ' : ''}${r.option.name} · ${r.option.shop}` : r.idea ? (r.idea === 'left out' ? 'left out · ideas, not priced' : r.id === 'boardtop' && rack.tv !== 'wall' ? `${r.idea} · not shown while the TV stands on the board` : `${r.idea} · an idea, not priced`) : 'left out';
    name.append(b, small);
    const price = document.createElement('span'); price.className = 'price';
    price.textContent = r.option ? money(r.option.price * (r.option.qty || 1)) : '–';
    line.append(name, price);
    line.onclick = () => { const node = loaded[current]?.children.find((c) => c.visible && (GROUP_ITEM[c.name] || c.name.slice(2)) === r.id); select(r.id, node); };
    wrapRow.append(tick, line); list.append(wrapRow);
  }
  if (done) {
    for (const [label, n] of [['Ordered', done], ['Still to buy', total - done]]) { const p = document.createElement('p'); p.className = 'subtotal'; const a = document.createElement('span'); a.textContent = label; const v = document.createElement('span'); v.textContent = money(n); p.append(a, v); list.append(p); }
  }
  const sum = document.createElement('p'); sum.className = 'total';
  sum.textContent = money(total);
  list.append(sum);
  if (selectedId) renderCard();
  // hand the choices over: plain text that can be pasted into the chat
  const ex = document.createElement('button');
  ex.className = 'export'; ex.textContent = 'Copy my choices';
  const box = document.createElement('textarea');
  box.className = 'exportbox'; box.readOnly = true; box.hidden = true; box.setAttribute('aria-label', 'Your choices as text');
  ex.onclick = async () => {
    const text = exportText();
    box.value = text; box.hidden = false; box.select();
    try { await navigator.clipboard.writeText(text); ex.textContent = 'Copied – paste it into the chat'; }
    catch { ex.textContent = 'Select the text below and copy it'; }
  };
  list.append(ex, box);
}

$('listbtn').onclick = () => { const open = $('list').hidden; select(null); $('list').hidden = !open; };

$('arrange').onclick = () => { const open = $('areas').classList.toggle('open'); $('arrange').setAttribute('aria-expanded', String(open)); $('arrange').setAttribute('aria-pressed', String(open)); };
$('sneak').onclick = () => { sneak = !sneak; $('sneak').setAttribute('aria-pressed', String(sneak)); };
$('sit').onclick = () => { if (seated) standUp(); else { const s = nearestSeat(); if (s) sitDown(s); } };
addEventListener('keydown', (e) => { if (e.code === 'KeyE' || e.code === 'Space') { e.preventDefault(); $('sit').click(); } });

function updateSitButton() {
  const b = $('sit');
  const s = seated ? null : nearestSeat();
  const text = seated ? 'Stand up' : s ? `Sit: ${s.name}` : '';
  b.hidden = !text;
  if (text && b.textContent !== text) b.textContent = text;
}

let inspect = null, sneak = false, p0y = EYE;
// where an item is in the room right now: its box, for tests/view_in_room.js
function itemBox(id) {
  const box = new THREE.Box3();
  const add = (o) => { o.updateWorldMatrix(true, true); box.union(new THREE.Box3().setFromObject(o)); };
  if (id === 'pendant') { add(pendantProxy); if (box.isEmpty()) emptyLamp.forEach(add); }
  else if (id === 'nooklight') add(nookLamps);
  else if (EXTRA[id]) add(extraGroups[id]);
  else if (RECOLOUR[id]) loaded[current]?.traverse((o) => { if (o.isMesh && RECOLOUR[id].test(o.name) && o.visible) add(o); });
  else for (const n of nodesOf(id)) { let vis = true; for (let q = n; q && q !== world; q = q.parent) if (!q.visible) vis = false; if (vis) add(n.userData.proxy || n); }
  return box.isEmpty() ? null : [box.min.toArray(), box.max.toArray()];
}
function step(dt) {
  updateSitButton();
  if (state.mode === 'walk' && seated) {
    const moving = ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].some((k) => keys.has(k)) || Math.hypot(stick.x, stick.y) > 0.5;
    if (moving) standUp();
    else {
      camera.position.copy(state.pos);
      camera.rotation.set(state.pitch, state.yaw, 0, 'YXZ');
      return;
    }
  }
  if (state.mode === 'walk') {
    let f = (keys.has('KeyW') || keys.has('ArrowUp') ? 1 : 0) - (keys.has('KeyS') || keys.has('ArrowDown') ? 1 : 0) - stick.y;
    let s = (keys.has('KeyD') || keys.has('ArrowRight') ? 1 : 0) - (keys.has('KeyA') || keys.has('ArrowLeft') ? 1 : 0) + stick.x;
    const l = Math.hypot(f, s);
    if (l > 1) { f /= l; s /= l; }
    const low = keys.has('ShiftLeft') || keys.has('ShiftRight') || keys.has('KeyC') || sneak;     // sneak: crouch and walk slowly
    const speed = (low ? 0.8 : 1.7) * dt;
    p0y += ((low ? 1.05 : EYE) - p0y) * Math.min(1, dt * 8);
    const dx = (-Math.sin(state.yaw) * f + Math.cos(state.yaw) * s) * speed;
    const dz = (-Math.cos(state.yaw) * f - Math.sin(state.yaw) * s) * speed;
    const p = state.pos;
    p.y = p0y;
    if (inside(p.x + dx, p.z + dz)) { p.x += dx; p.z += dz; }
    else if (inside(p.x + dx, p.z)) p.x += dx;      // slide along the wall
    else if (inside(p.x, p.z + dz)) p.z += dz;
    camera.position.copy(p);
    camera.rotation.set(state.pitch, state.yaw, 0, 'YXZ');
  } else {
    const c = new THREE.Vector3(3.3, 0.6, 2.6);
    camera.position.set(
      c.x + state.dist * Math.sin(state.pol) * Math.sin(state.az),
      c.y + state.dist * Math.cos(state.pol),
      c.z + state.dist * Math.sin(state.pol) * Math.cos(state.az));
    camera.lookAt(c);
  }
  if (inspect) { camera.position.set(...inspect.from); camera.lookAt(...inspect.to); }      // tests/view_in_room.js
}

function resize() {
  const w = innerWidth, h = innerHeight;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.fov = w < h ? 82 : 68;
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);
resize();
// The layout itself is decided (desk at the windows, sofa facing the TV, wardrobe in the bed nook, record towers), so the menu no longer offers it.
for (const [key, label, options] of [['tv', 'TV', { stand: 'On the board', wall: 'Wall-mounted' }], ['bike', 'Bike', { off: 'Not hung', hung: 'Hung' }], ['pos', 'Drying rack', { up: 'Up', down: 'Lowered' }], ['laundry', 'Laundry', { on: 'Hanging', off: 'None' }]]) {
  const pair = document.createElement('span');
  pair.className = 'pair';
  const l = document.createElement('span');
  l.className = 'label'; l.textContent = label;
  const group = document.createElement('div');
  group.className = 'group'; group.setAttribute('role', 'group'); group.setAttribute('aria-label', label);
  for (const [value, text] of Object.entries(options)) {
    const b = document.createElement('button');
    b.textContent = text; b.dataset.rack = key; b.dataset.value = value;
    b.setAttribute('aria-pressed', String(rack[key] === value));
    b.onclick = () => {
      rack[key] = value; updateRack();
      if (key === 'tv') { layoutTvWall(); updateLights(); extraGroups.boardtop.visible = value === 'wall'; renderList(); }
      if (key === 'bike') { choices.bike = value === 'hung' ? Math.max(0, items.bike?.lastChosen ?? 0) : -1; saveChoices(); applyModel('bike', choices.bike); renderList(); }
    };
    group.append(b);
  }
  pair.append(l, group);
  $('areas').append(pair);
}
{
  const mk = (label, cls) => { const pair = document.createElement('span'); pair.className = 'pair'; const l = document.createElement('span'); l.className = 'label'; l.textContent = label;
    const group = document.createElement('div'); group.className = 'group' + (cls ? ' ' + cls : ''); group.setAttribute('role', 'group'); group.setAttribute('aria-label', label); pair.append(l, group); $('areas').append(pair); return group; };
  const time = mk('Time');
  for (const [value, text] of [['day', 'Day'], ['evening', 'Evening']]) {
    const b = document.createElement('button'); b.textContent = text; b.dataset.time = value; b.setAttribute('aria-pressed', String(light.time === value));
    b.onclick = () => { light.time = value; updateLights(); }; time.append(b);
  }
  const lamps = mk('Lamps on', 'multi');
  for (const [key, [text]] of Object.entries(LAMPS)) {
    const b = document.createElement('button'); b.textContent = text; b.dataset.lamp = key; b.disabled = true; b.setAttribute('aria-pressed', 'true');
    b.onclick = () => { light.on[key] = !light.on[key]; updateLights(); }; lamps.append(b);
  }
}
for (const [name, label] of Object.entries(FURNISHINGS)) {
  const b = document.createElement('button');
  b.textContent = label;
  b.dataset.style = name;
  b.onclick = () => setFurnishing(name);
  $('styles').append(b);
}
applyScheme('today');
setMode('walk');
setFurnishing(location.hash.slice(1) in FURNISHINGS ? location.hash.slice(1) : 'plan');

// For checks and screenshots: ?view=over or setting window.roomView.
// The furnished room as it is shown now, as one glTF file (binary), for rendering it elsewhere (tests/export_choices.js).
async function exportScene() {
  const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
  const root = new THREE.Group();
  const cords = []; loaded[current].traverse((o) => { if (o.userData.cord) cords.push(o.userData.cord); });
  const parts = [loaded[current], pendantProxy, nookLamps, ...Object.values(extraGroups), ...cords];
  const back = parts.map((o) => o.parent);
  parts.forEach((o) => root.add(o));
  root.updateMatrixWorld(true);
  try {
    const buf = await new GLTFExporter().parseAsync(root, { binary: true, onlyVisible: true });
    let bin = ''; const u8 = new Uint8Array(buf);
    for (let i = 0; i < u8.length; i += 0x8000) bin += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
    return btoa(bin);
  } finally { parts.forEach((o, i) => back[i].add(o)); }
}
window.roomView = { exportScene, state, setMode, applyScheme, setFurnishing, setArea, sitDown, standUp, get seats() { return seats; }, pick, select, applyModel, applyChosen, exportText, rack, updateRack, light, updateLights, itemBox, set inspect(v) { inspect = v; }, get models() { return models; }, get selectedId() { return selectedId; }, get items() { return items; }, shopping, choices, get furniture() { return loaded[current]; }, area, inside: (x, z) => inside(x, z), get blockers() { return blockers; }, get current() { return current; }, get ready() { return !!loaded[current] || current === 'empty'; } };

let last = performance.now();
renderer.setAnimationLoop((now) => {
  step(Math.min((now - last) / 1000, 0.1));
  last = now;
  renderer.render(scene, camera);
});
