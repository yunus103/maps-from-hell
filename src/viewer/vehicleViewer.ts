// Dev-only vehicle inspection page (?viewer): orbit any vehicle GLB in a neutral studio, compare all eight in a row,
// drop a .glb on the page to inspect a candidate. Never part of the game; main.ts stops booting when it loads.
import * as THREE from 'three';
import { coatKey, shadeCoat } from '../coat';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { LIVERIES, LIVERY_PARTS, type Livery } from '../carModel';
import { VEHICLES, VEHICLE_ORDER } from '../game/vehicles';

type Entry = { id: string; root: THREE.Group; paint: string | null };
type View = 'front' | 'back' | 'left' | 'right' | 'top' | 'front34' | 'rear34';

// Vehicles face +Z, so their left side is +X.
const VIEW_DIRS: Record<View, THREE.Vector3> = {
  front: new THREE.Vector3(0, 0.12, 1),
  back: new THREE.Vector3(0, 0.12, -1),
  left: new THREE.Vector3(1, 0.08, 0),
  right: new THREE.Vector3(-1, 0.08, 0),
  top: new THREE.Vector3(0, 1, 0.001),
  front34: new THREE.Vector3(0.85, 0.45, 1),
  rear34: new THREE.Vector3(-0.85, 0.45, -1),
};
const VIEW_LABELS: [View, string][] = [
  ['front', 'Front'],
  ['back', 'Back'],
  ['left', 'Left'],
  ['right', 'Right'],
  ['top', 'Top'],
  ['front34', '3/4 front'],
  ['rear34', '3/4 rear'],
];
const ROW_GAP = 1.2; // m between vehicles in compare mode
const PANEL_W = 270; // px; framing centres on the canvas area right of the control panel
const LENS: Record<string, number> = { lens_front: 0xf2e6c0, lens_rear: 0xd8323f };

document.getElementById('boot')?.remove();

const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xd6d6d6);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.35;

const camera = new THREE.PerspectiveCamera(35, innerWidth / innerHeight, 0.05, 500);
camera.position.set(5, 2.5, 6);
function frameViewport() {
  camera.aspect = innerWidth / innerHeight;
  camera.setViewOffset(innerWidth, innerHeight, -PANEL_W / 2, 0, innerWidth, innerHeight);
}
frameViewport();
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.autoRotateSpeed = 2;
controls.screenSpacePanning = true;

scene.add(new THREE.HemisphereLight(0xffffff, 0x9a9590, 1.1));
const key = new THREE.DirectionalLight(0xffffff, 2.2);
key.castShadow = true;
key.shadow.mapSize.set(2048, 2048);
key.shadow.bias = -0.0004;
key.shadow.normalBias = 0.02;
key.shadow.radius = 4;
const fill = new THREE.DirectionalLight(0xdfe8ff, 0.7);
const rim = new THREE.DirectionalLight(0xffffff, 1.2);
scene.add(key, key.target, fill, rim);

const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), new THREE.MeshStandardMaterial({ color: 0xcdcdcd, roughness: 1 }));
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
scene.add(ground);
const grid = new THREE.GridHelper(60, 60, 0x8a8a8a, 0xb4b4b4); // 1 m cells
grid.position.y = 0.002;
scene.add(grid);

const content = new THREE.Group();
scene.add(content);

const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`);
const loader = new GLTFLoader().setDRACOLoader(draco);
const entries = new Map<string, Entry>();

const state = {
  current: 'sedan',
  compare: false,
  gameLook: true,
  livery: 'none' as Livery | 'none',
  wireframe: false,
  view: 'front34' as View,
};

// ---- materials: the game look tints `paint`, makes glass see-through and lenses unlit, like carModel's useModel ----

function gameMaterial(m: THREE.Material, entry: Entry): THREE.Material {
  if (m.name in LENS) return new THREE.MeshBasicMaterial({ name: m.name, color: LENS[m.name] });
  const out = m.clone() as THREE.MeshStandardMaterial;
  if (m.name === 'glass') Object.assign(out, { transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide });
  else out.metalness = 0;
  if (m.name === 'paint' && entry.paint) out.color.set(entry.paint);
  if (m.name === 'paint') {
    out.customProgramCacheKey = () => coatKey(out.map);
    out.onBeforeCompile = shader => shadeCoat(shader, out.map);
  }
  return out;
}

function prepare(entry: Entry) {
  entry.root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    o.castShadow = true;
    o.receiveShadow = true;
    o.userData.rawMat = o.material;
    o.userData.gameMat = Array.isArray(o.material) ? o.material : gameMaterial(o.material, entry);
  });
}

function applyLook(entry: Entry) {
  const show = state.livery === 'none' ? [] : LIVERIES[state.livery].show;
  entry.root.traverse((o) => {
    if (LIVERY_PARTS.includes(o.name)) o.visible = !state.gameLook || show.includes(o.name);
    if (o.name === 'passenger') o.visible = !state.gameLook;
    if (!(o instanceof THREE.Mesh)) return;
    o.material = state.gameLook ? o.userData.gameMat : o.userData.rawMat;
    for (const m of [o.userData.gameMat, o.userData.rawMat].flat() as THREE.Material[]) {
      (m as THREE.MeshStandardMaterial).wireframe = state.wireframe;
    }
  });
}

// ---- loading ----

async function loadVehicle(id: string): Promise<Entry | null> {
  const have = entries.get(id);
  if (have) return have;
  try {
    const gltf = await loader.loadAsync(`${import.meta.env.BASE_URL}models/vehicles/${id}.glb`);
    gltf.scene.getObjectByName('shadow')?.removeFromParent(); // the game's coarse shadow caster
    const def = VEHICLES[id as keyof typeof VEHICLES];
    const entry: Entry = { id, root: gltf.scene, paint: def?.paint ?? null };
    prepare(entry);
    entries.set(id, entry);
    return entry;
  } catch (err) {
    console.warn(`viewer: ${id}.glb failed to load`, err);
    return null;
  }
}

async function loadDropped(file: File) {
  const id = file.name.replace(/\.glb$/i, '');
  const gltf = await loader.parseAsync(await file.arrayBuffer(), '');
  const entry: Entry = { id, root: gltf.scene, paint: null };
  prepare(entry);
  entries.set(id, entry);
  if (!vehicleIds.includes(id)) {
    vehicleIds.push(id);
    addVehicleButton(id);
  }
  state.compare = false;
  state.current = id;
  await show();
}

// ---- layout ----

const box = new THREE.Box3();
function bounds(o: THREE.Object3D, target: THREE.Box3) {
  o.updateMatrixWorld(true);
  return target.setFromObject(o, true);
}

const labels: { el: HTMLDivElement; at: THREE.Vector3 }[] = [];

async function show() {
  const ids = state.compare ? vehicleIds : [state.current];
  const list = (await Promise.all(ids.map(loadVehicle))).filter((e): e is Entry => !!e);
  content.clear();
  for (const l of labels) l.el.remove();
  labels.length = 0;

  // Each vehicle sits on the ground, centred in X and Z; compare mode lines them up along X.
  let x = 0;
  const widths = list.map((e) => {
    e.root.position.set(0, 0, 0);
    applyLook(e);
    return bounds(e.root, box).getSize(new THREE.Vector3()).x;
  });
  const rowWidth = widths.reduce((a, w) => a + w, 0) + ROW_GAP * (list.length - 1);
  x = -rowWidth / 2;
  list.forEach((e, i) => {
    bounds(e.root, box);
    const c = box.getCenter(new THREE.Vector3());
    e.root.position.set(x + widths[i] / 2 - c.x, -box.min.y, -c.z);
    x += widths[i] + ROW_GAP;
    content.add(e.root);
    if (state.compare) {
      const el = document.createElement('div');
      el.className = 'vv-label';
      el.textContent = e.id;
      document.body.appendChild(el);
      bounds(e.root, box);
      labels.push({ el, at: new THREE.Vector3((box.min.x + box.max.x) / 2, box.max.y + 0.15, (box.min.z + box.max.z) / 2) });
    }
  });

  fitShadow();
  updateInfo(list);
  setView(state.view);
  syncButtons();
}

function fitShadow() {
  bounds(content, box);
  const c = box.getCenter(new THREE.Vector3());
  const r = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 1);
  key.position.copy(c).add(new THREE.Vector3(r * 0.8, r * 2, r * 1.2));
  key.target.position.copy(c);
  const s = key.shadow.camera;
  s.left = s.bottom = -r * 1.2;
  s.right = s.top = r * 1.2;
  s.near = 0.1;
  s.far = r * 6;
  s.updateProjectionMatrix();
  fill.position.copy(c).add(new THREE.Vector3(-r * 1.5, r * 0.8, r));
  rim.position.copy(c).add(new THREE.Vector3(0, r * 1.2, -r * 2));
}

// Places the camera along `view` at the distance where every corner of the content box fits the frustum.
function setView(view: View) {
  state.view = view;
  bounds(content, box);
  if (box.isEmpty()) return;
  const target = box.getCenter(new THREE.Vector3());
  const dir = VIEW_DIRS[view].clone().normalize();
  camera.position.copy(target).add(dir);
  camera.lookAt(target);
  camera.updateMatrixWorld();
  const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0);
  const up = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1);
  const tanV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const tanH = (tanV * (innerWidth - PANEL_W)) / innerHeight;
  let dist = 0;
  const v = new THREE.Vector3();
  for (let i = 0; i < 8; i++) {
    v.set(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).sub(target);
    const z = v.dot(dir);
    dist = Math.max(dist, z + Math.abs(v.dot(right)) / tanH, z + Math.abs(v.dot(up)) / tanV);
  }
  camera.position.copy(target).addScaledVector(dir, dist * 1.1);
  controls.target.copy(target);
  controls.update();
  syncButtons();
}

// ---- info ----

function stats(root: THREE.Object3D) {
  let tris = 0;
  const mats = new Set<THREE.Material>();
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh) || !o.visible) return;
    const g = o.geometry as THREE.BufferGeometry;
    tris += (g.index ? g.index.count : g.attributes.position.count) / 3;
    for (const m of [o.material].flat()) mats.add(m);
  });
  const size = bounds(root, box).getSize(new THREE.Vector3());
  return { tris, mats: mats.size, size };
}

function updateInfo(list: Entry[]) {
  const rows = list.map((e) => {
    const s = stats(e.root);
    return `<tr><td>${e.id}</td><td>${s.tris.toLocaleString()}</td><td>${s.mats}</td><td>${s.size.x.toFixed(2)} × ${s.size.y.toFixed(2)} × ${s.size.z.toFixed(2)}</td></tr>`;
  });
  info.innerHTML = `<table><tr><th></th><th>tris</th><th>mats</th><th>W × H × L (m)</th></tr>${rows.join('')}</table>
    <div class="vv-note">visible parts only${state.gameLook ? ' (game look hides livery parts not in the livery)' : ''}</div>`;
}

// ---- UI ----

const vehicleIds = [...VEHICLE_ORDER] as string[];

const style = document.createElement('style');
style.textContent = `
  body { user-select: auto; -webkit-user-select: auto; background: #d6d6d6; }
  .vv-panel { position: fixed; top: 10px; left: 10px; width: 250px; z-index: 10; font: 12px/1.35 system-ui, sans-serif;
    color: #222; background: rgba(255,255,255,0.88); border-radius: 8px; padding: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.15); }
  .vv-panel h4 { margin: 8px 0 4px; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: #666; }
  .vv-panel h4:first-child { margin-top: 0; }
  .vv-row { display: flex; flex-wrap: wrap; gap: 4px; }
  .vv-panel button { font: inherit; padding: 4px 7px; border: 1px solid #bbb; border-radius: 4px; background: #f4f4f4; color: #222; cursor: pointer; }
  .vv-panel button:hover { background: #e6e6e6; }
  .vv-panel button.on { background: #2c6fd6; border-color: #2c6fd6; color: #fff; }
  .vv-panel label { display: inline-flex; align-items: center; gap: 3px; margin-right: 8px; cursor: pointer; }
  .vv-panel select { font: inherit; }
  .vv-info { position: fixed; right: 10px; top: 10px; z-index: 10; font: 12px/1.35 system-ui, sans-serif; color: #222;
    background: rgba(255,255,255,0.88); border-radius: 8px; padding: 8px 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.15); }
  .vv-info td, .vv-info th { padding: 1px 6px; text-align: right; white-space: nowrap; }
  .vv-info td:first-child { text-align: left; font-weight: 600; }
  .vv-note { color: #777; font-size: 11px; margin-top: 4px; }
  .vv-hint { color: #777; font-size: 11px; margin-top: 8px; }
  .vv-label { position: fixed; z-index: 5; transform: translate(-50%, -100%); font: 600 12px system-ui, sans-serif;
    color: #222; background: rgba(255,255,255,0.8); padding: 1px 5px; border-radius: 3px; pointer-events: none; }
  .vv-drop { position: fixed; inset: 0; z-index: 20; display: none; align-items: center; justify-content: center;
    font: 600 22px system-ui, sans-serif; color: #2c6fd6; background: rgba(44,111,214,0.12); border: 4px dashed #2c6fd6; pointer-events: none; }
`;
document.head.appendChild(style);

const panel = document.createElement('div');
panel.className = 'vv-panel';
panel.innerHTML = `
  <h4>Vehicle</h4><div class="vv-row" data-vehicles></div>
  <div class="vv-row" style="margin-top:4px"><button data-compare>Compare all</button><button data-rearrow>Rear row</button></div>
  <h4>View</h4><div class="vv-row" data-views></div>
  <h4>Display</h4>
  <div>
    <label><input type="checkbox" data-t="wireframe">wireframe</label>
    <label><input type="checkbox" data-t="spin">turntable</label>
    <label><input type="checkbox" data-t="grid" checked>grid</label>
  </div>
  <div style="margin-top:4px">
    <label><input type="checkbox" data-t="game" checked>game look</label>
    livery <select data-livery><option>none</option><option>courier</option><option>taxi</option><option>yoldas</option></select>
  </div>
  <h4>Capture</h4><div class="vv-row"><button data-shot>Screenshot PNG</button></div>
  <div class="vv-hint">Drag: orbit · right-drag: pan · wheel: zoom<br>Drop a .glb anywhere to inspect it.<br>Game look = stock paint, see-through glass, livery parts hidden (raw = GLB as exported).</div>
`;
document.body.appendChild(panel);
const info = document.createElement('div');
info.className = 'vv-info';
document.body.appendChild(info);
const drop = document.createElement('div');
drop.className = 'vv-drop';
drop.textContent = 'Drop .glb to inspect';
document.body.appendChild(drop);

const q = <T extends Element>(sel: string) => panel.querySelector(sel) as T;
const vehicleRow = q<HTMLDivElement>('[data-vehicles]');
function addVehicleButton(id: string) {
  const b = document.createElement('button');
  b.textContent = id;
  b.dataset.id = id;
  b.onclick = () => {
    state.compare = false;
    state.current = id;
    void show();
  };
  vehicleRow.appendChild(b);
}
vehicleIds.forEach(addVehicleButton);

const viewRow = q<HTMLDivElement>('[data-views]');
for (const [view, label] of VIEW_LABELS) {
  const b = document.createElement('button');
  b.textContent = label;
  b.dataset.view = view;
  b.onclick = () => setView(view);
  viewRow.appendChild(b);
}

q<HTMLButtonElement>('[data-compare]').onclick = () => {
  state.compare = !state.compare;
  if (state.compare && state.view !== 'back') state.view = 'front34';
  void show();
};
q<HTMLButtonElement>('[data-rearrow]').onclick = () => {
  state.compare = true;
  state.view = 'back';
  void show();
};

function syncButtons() {
  vehicleRow.querySelectorAll('button').forEach((b) => b.classList.toggle('on', !state.compare && b.dataset.id === state.current));
  viewRow.querySelectorAll('button').forEach((b) => b.classList.toggle('on', b.dataset.view === state.view));
  q('[data-compare]').classList.toggle('on', state.compare);
  q('[data-rearrow]').classList.toggle('on', state.compare && state.view === 'back');
}

function refreshLook() {
  const shown = [...entries.values()].filter((e) => e.root.parent === content);
  shown.forEach(applyLook);
  updateInfo(shown);
}

panel.addEventListener('change', (ev) => {
  const t = ev.target as HTMLInputElement | HTMLSelectElement;
  if (t instanceof HTMLSelectElement) {
    state.livery = t.value as Livery | 'none';
    refreshLook();
    return;
  }
  const on = t.checked;
  switch (t.dataset.t) {
    case 'wireframe':
      state.wireframe = on;
      refreshLook();
      break;
    case 'spin':
      controls.autoRotate = on;
      break;
    case 'grid':
      grid.visible = on;
      break;
    case 'game':
      state.gameLook = on;
      refreshLook();
      break;
  }
});

q<HTMLButtonElement>('[data-shot]').onclick = () => {
  renderer.render(scene, camera);
  renderer.domElement.toBlob((blob) => {
    if (!blob) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${state.compare ? 'all' : state.current}_${state.view}_${Date.now()}.png`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }, 'image/png');
};

addEventListener('dragover', (e) => {
  e.preventDefault();
  drop.style.display = 'flex';
});
addEventListener('dragleave', (e) => {
  if (!e.relatedTarget) drop.style.display = 'none';
});
addEventListener('drop', (e) => {
  e.preventDefault();
  drop.style.display = 'none';
  const file = [...(e.dataTransfer?.files ?? [])].find((f) => /\.glb$/i.test(f.name));
  if (file) loadDropped(file).catch((err) => console.warn('viewer: dropped file failed to load', err));
});

addEventListener('resize', () => {
  frameViewport();
  renderer.setSize(innerWidth, innerHeight);
});

const _p = new THREE.Vector3();
renderer.setAnimationLoop(() => {
  controls.update();
  renderer.render(scene, camera);
  for (const { el, at } of labels) {
    _p.copy(at).project(camera);
    el.style.display = _p.z < 1 ? '' : 'none';
    el.style.left = `${(_p.x * 0.5 + 0.5) * innerWidth}px`;
    el.style.top = `${(-_p.y * 0.5 + 0.5) * innerHeight}px`;
  }
});

void show();
