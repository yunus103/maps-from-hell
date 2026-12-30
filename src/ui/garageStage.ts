// The garage's live 3D stage: one vehicle on a concrete floor disc in front of the workshop backdrop (CSS, behind
// the transparent canvas). Drag orbits, wheel/pinch zooms, no pan; after a few idle seconds the slow spin resumes.
// Picking a cosmetic slot flies the camera to that slot's socket. The car is framed into the "hole" the garage UI
// leaves free (a view offset), so the panels never cover it.
// Its own renderer, created on first use and kept (contexts are a scarce resource); it only draws while its canvas
// is mounted, which is while the garage is open. The scrap car's cutscenes borrow it (borrowRenderer). It gets ready in
// small steps behind the garage's UI (raise()): done at once, its shaders alone hold a phone's main thread for over two seconds.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import {
  createCarModel, DEFAULT_MODEL, fetchVehicleModel, loadVehicleModel, setVehicleModel, socketOf, trimVehicleModels, vehicleModelLoaded,
  type CarModel, type ModelDims, type Socket,
} from '../carModel';
import { buildLookLoaded, dressBuild, isBuilt, loadBuildLook, scrapOf, trimScraps } from '../buildLook';
import { loadProps, propsLoaded } from '../buildProps';
import { PARTS, equippedOn, partLevels, wonColor, type PartId, type Slot } from '../game/economy';
import { SLOTS } from '../game/cosmetics';
import { dressModel, inBuild, type Look } from '../game/garageLook';
import { activeVehicle, dealerVehicles, VEHICLES, type VehicleDef } from '../game/vehicles';
import { within } from '../net/files';
import { pipeMouths } from '../partsModel';
import { MOBILE, QUALITY } from '../quality';
import { breathe } from './boot';
import { stagePace } from './stagePace';

const FOV_WIDE = 30; // deg, landscape stage
const FOV_TALL = 42; // deg, portrait stage: a 30° lens would need the camera 25 m out to fit the car's length
const ELEVATION = 0.3; // rad above the horizon, overview
const START_THETA = 0.75; // rad: opens on a front three-quarter view
const FIT = 0.95; // × the fitted overview distance: a little tighter than the worst case
const ROOF_ITEM_H = 0.6; // m above the body bounds kept in frame for roof cosmetics
const IDLE_MS = 4000; // no input this long: the overview's spin resumes
const SPIN = 0.22; // rad/s, idle turntable
const FLIGHT_S = 0.8;
const DISC_MARGIN = 0.45; // m past the footprint's half-diagonal
const SIDE_PAD = 0.14; // × hole width kept clear on each side: the ‹ › buttons sit there
const SHADOW_RADIUS = 3.5; // m, the key light's shadow frustum
const INSET_H = 0.28; // × stage height: the mirror charm's picture-in-picture box (smaller where the hole is small)
const INSET_MARGIN = 16; // px between the inset and what it docks to
const INSET_BADGE = 44; // px kept free at the top of the hole for the try-on badge
const INSET_MIN = 110; // px: smaller, the charm and its caption stop reading
const INSET_FILL = 0.58; // share of the inset's height the charm (string and body) fills, set above the caption
const MIN_POLAR = 0.25; // rad from straight up
const MAX_POLAR = 1.54; // rad: just above the floor

// Views per slot, with the car fixed nose to +z: camera azimuth (OrbitControls theta: 0 = in front, π = behind) and
// elevation (may dip below the aim). Whole-car views take `fit` × the overview distance and aim `aim` of the way
// from the car's centre to the socket; close-ups take `dist` (m, from the bounding radius r, sized for a 4:3 frame
// with a 30° lens) from the socket, `drop` m below it. Paint keeps the overview. A part has no socket but a point.
export type Focus = Slot | PartId | 'ferry';
type View = { theta: number; elev: number; socket: Socket | ((d: ModelDims) => THREE.Vector3); fit?: number; aim?: number; dist?: (r: number) => number; drop?: number };
const VIEWS: Partial<Record<Focus, View>> = {
  engine: { theta: -2.6, elev: 0.14, socket: ({ bounds: b }) => new THREE.Vector3(0, 0.45, b.min.z), dist: (r) => 0.9 + r * 0.85 },
  tyres: { theta: 0.95, elev: 0.1, socket: ({ bounds: b, wheelR }) => new THREE.Vector3(b.max.x * 0.8, wheelR[0], b.max.z * 0.45), dist: (r) => 0.8 + r * 0.7 },
  body: { theta: 0.55, elev: 0.12, socket: ({ bounds: b }) => new THREE.Vector3(0, 0.5, b.max.z * 0.75), dist: (r) => 1 + r * 0.95 },
  rim: { theta: 0.95, elev: 0.1, socket: ({ bounds: b, wheelR }) => new THREE.Vector3(b.max.x * 0.8, wheelR[0], b.max.z * 0.45), dist: (r) => 0.8 + r * 0.7 },
  front: { theta: 0.5, elev: 0.13, socket: ({ bounds: b }) => new THREE.Vector3(0, 0.45, b.max.z), dist: (r) => 0.7 + r * 0.75 },
  // The charm hangs inside behind glass baked opaque: a front three-quarter of the car, the charm itself in the inset.
  mirror: { theta: 0.6, elev: 0.22, socket: 'mirror', fit: 1, aim: 0.3 },
  // Raised behind the car, looking down onto the rear glass (most are raked back), close enough to read the
  // sticker; aimed a touch low so a roof item only peeks in at the top edge.
  sticker: { theta: Math.PI, elev: 0.5, socket: 'rear', dist: (r) => 0.4 + r * 0.45, drop: 0.05 },
  roof: { theta: 2.4, elev: 0.5, socket: 'roof', fit: 1, aim: 0.35 },
  horn: { theta: -0.55, elev: 0.15, socket: 'horn', fit: 0.9, aim: 0.35 },
  ferry: { theta: -0.55, elev: 0.3, socket: 'roof', fit: 0.62, aim: 0.75 }, // the one horn that is on the roof
};

type Stage = {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  model: CarModel;
  probe: CarModel; // off stage: takes the next vehicle to compile and upload it
  blob: THREE.Mesh;
  floor: THREE.Group;
  flames: THREE.Group;
  inset: { scene: THREE.Scene; camera: THREE.PerspectiveCamera; holder: THREE.Group; bar: THREE.Mesh };
};
let st: Stage | null = null; // set once it is ready to draw
let host: HTMLElement | null = null;
let insetEl: HTMLElement | null = null;
let hole: HTMLElement | null = null;
let onGrab: (() => void) | null = null;
const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => measure()) : null;
// The panel changes height with every item: that only moves the inset, it doesn't reframe the car.
const dockObserver = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(() => onDockResize()) : null;
let dockEl: HTMLElement | null = null;

// Floor disc alpha: solid in the middle, fading out to the edge so it melts into the backdrop's floor.
function fadeTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, '#fff');
  grad.addColorStop(0.6, '#fff');
  grad.addColorStop(1, '#000');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

function blobTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, 'rgba(0,0,0,0.85)');
  grad.addColorStop(0.55, 'rgba(0,0,0,0.45)');
  grad.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function createRenderer() {
  // Phones: no shadow map (the blob does the contact shadow), and as sharp as their tier's road, but for what an eye no
  // longer sees. MSAA is cheap next to that, and without it the thin things (spokes, chains, wires) are all steps.
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, MOBILE ? QUALITY.pixelRatios[0] : 2, 2));
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping; // as the game's post chain, so paint reads as on the road
  renderer.shadowMap.enabled = !MOBILE;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.domElement.className = 'gar-canvas';
  return renderer;
}

// The room the paint reflects: RoomEnvironment as PMREMGenerator filters it, baked (tools/models/bake_garage_env.html),
// because its shaders take a phone over a second. Only the levels that roughness 0.2 and up reads: the first 64 rows
// of the file are ENV_FACES wide, the next 32 all of ENV_W, the last 32 of the texture unused.
const ENV_W = 336;
const ENV_H = 128;
const ENV_FACES = 96;
const ENV_FILE = `${import.meta.env.BASE_URL}ui/garage/env.bin`;
const ENV_MS = 6000; // no longer than this for the file; then it is generated after all
async function fetchEnvironment(): Promise<THREE.Texture> {
  const r = await fetch(ENV_FILE);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  const rgb = new Uint16Array(await r.arrayBuffer());
  if (rgb.length !== (64 * ENV_FACES + 32 * ENV_W) * 3) throw new Error(`${rgb.length} values`);
  const px = new Uint16Array(ENV_W * ENV_H * 4);
  for (let y = 0, i = 0; y < 96; y++) {
    const w = y < 64 ? ENV_FACES : ENV_W;
    for (let x = 0; x < w; x++, i += 3) px.set([rgb[i], rgb[i + 1], rgb[i + 2], 0x3c00], (y * ENV_W + x) * 4); // alpha 1 as a half float
  }
  const t = new THREE.DataTexture(px, ENV_W, ENV_H, THREE.RGBAFormat, THREE.HalfFloatType);
  t.mapping = THREE.CubeUVReflectionMapping;
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}
function generateEnvironment(renderer: THREE.WebGLRenderer): THREE.Texture {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const { texture } = pmrem.fromScene(room, 0.04);
  room.dispose();
  pmrem.dispose();
  return texture;
}

function create(renderer: THREE.WebGLRenderer): Stage {
  const scene = new THREE.Scene();
  scene.environmentIntensity = 0.4;

  // Warm workshop light: tungsten key, brown bounce from the floor, a cool rim to lift the silhouette off the wall.
  scene.add(new THREE.HemisphereLight(0xffe2bf, 0x5a3d28, 0.7));
  const key = new THREE.DirectionalLight(0xffd9a6, 2.8);
  key.position.set(4, 7.7, 5);
  if (!MOBILE) {
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.radius = 5;
    key.shadow.bias = -0.0005;
    key.shadow.normalBias = 0.02;
    Object.assign(key.shadow.camera, { left: -SHADOW_RADIUS, right: SHADOW_RADIUS, top: SHADOW_RADIUS, bottom: -SHADOW_RADIUS, near: 1, far: 20 });
  }
  const rim = new THREE.DirectionalLight(0xbcd8ff, 0.9);
  rim.position.set(-5, 4, -6);
  const lamp = new THREE.DirectionalLight(0xffa860, 0.6); // the workbench lamp, low from the front left
  lamp.position.set(-4, 1.5, 4);
  scene.add(key, rim, lamp);

  // Floor: a unit disc of warm workshop concrete, scaled to just past the car's footprint, edges fading out, with
  // a faint orange line where the turntable would end.
  const disc = new THREE.Mesh(
    new THREE.CircleGeometry(1, 72).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: 0x7a6656, roughness: 0.75, alphaMap: fadeTexture(), transparent: true, depthWrite: false }),
  );
  disc.receiveShadow = true;
  const stripe = new THREE.Mesh(
    new THREE.RingGeometry(0.88, 0.895, 72).rotateX(-Math.PI / 2).translate(0, 0.002, 0),
    new THREE.MeshBasicMaterial({ color: 0xd9702e, transparent: true, opacity: 0.3, depthWrite: false }),
  );
  stripe.renderOrder = 1; // over the floor it lies on
  const floor = new THREE.Group();
  floor.add(disc, stripe);
  const blob = new THREE.Mesh(
    new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2).translate(0, 0.004, 0),
    // Lighter where the shadow map darkens the floor too.
    new THREE.MeshBasicMaterial({ map: blobTexture(), transparent: true, depthWrite: false, opacity: MOBILE ? 0.8 : 0.55 }),
  );
  blob.renderOrder = 1; // over the transparent floor
  scene.add(floor, blob);

  // Exhaust flames for the engine part's try-out, one per side; the tips point backwards.
  const flames = new THREE.Group();
  flames.visible = false;
  const cone = new THREE.ConeGeometry(0.06, 0.5, 10, 1, true).rotateX(-Math.PI / 2).translate(0, 0, -0.25);
  const outer = new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.75, blending: THREE.AdditiveBlending, depthWrite: false });
  const inner = new THREE.MeshBasicMaterial({ color: 0xfff2c8, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false });
  for (let i = 0; i < 2; i++) {
    const f = new THREE.Group();
    const core = new THREE.Mesh(cone, inner);
    core.scale.set(0.5, 0.5, 0.55);
    f.add(new THREE.Mesh(cone, outer), core);
    flames.add(f);
  }
  scene.add(flames);

  const camera = new THREE.PerspectiveCamera(FOV_WIDE, 1, 0.1, 120);
  const model = createCarModel(true);
  scene.add(model.group);

  const controls = new OrbitControls(camera, renderer.domElement);
  Object.assign(controls, {
    enableDamping: true, dampingFactor: 0.08, enablePan: false, rotateSpeed: 0.7, zoomSpeed: 0.8,
    minPolarAngle: MIN_POLAR, maxPolarAngle: MAX_POLAR, autoRotateSpeed: (SPIN * 60) / (Math.PI * 2),
  });
  controls.addEventListener('start', () => {
    grabbing = true;
    flight = -1;
    controls.autoRotate = false;
    onGrab?.();
  });
  controls.addEventListener('end', () => {
    grabbing = false;
    idleAt = performance.now();
  });
  return { renderer, scene, camera, controls, model, probe: createCarModel(true), blob, floor, flames, inset: createInset() };
}

// The mirror charm on its own, as seen from the driver's seat: a clone of the car's charm under a dark mirror bar,
// drawn into a corner of the same canvas (scissor), over the DOM box that gives it its sticker frame.
function createInset() {
  const scene = new THREE.Scene();
  scene.environmentIntensity = 0.5;
  scene.add(new THREE.HemisphereLight(0xffe2bf, 0x5a3d28, 1.1));
  const key = new THREE.DirectionalLight(0xffd9a6, 2.2);
  key.position.set(1, 2, 3);
  scene.add(key);
  const bar = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.06, 0.04).translate(0, 0.035, -0.02), new THREE.MeshStandardMaterial({ color: 0x26221f, roughness: 0.5 }));
  const holder = new THREE.Group();
  scene.add(bar, holder);
  const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 5);
  return { scene, camera, holder, bar };
}

// Points the inset camera so the charm, from its hanging point down, fills INSET_FILL of the frame. Charms are
// 0.15–0.25 m tall; framed alike, the dice read as well as the prayer beads. On a dress only.
const charmBox = new THREE.Box3();
const charmMid = new THREE.Vector3();
function frameCharm(camera: THREE.PerspectiveCamera, charm: THREE.Mesh) {
  charm.geometry.computeBoundingBox();
  charmBox.copy(charm.geometry.boundingBox!);
  charmBox.max.y = Math.max(charmBox.max.y, 0);
  charmBox.getCenter(charmMid);
  const span = Math.max(charmBox.max.y - charmBox.min.y, charmBox.max.x - charmBox.min.x) / INSET_FILL;
  const dist = span / 2 / Math.tan((camera.fov * Math.PI) / 360) + charmBox.max.z;
  camera.position.set(charmMid.x + dist * 0.18, charmMid.y + dist * 0.08, dist);
  charmMid.y -= span * 0.12; // the charm sits in the upper part, clear of the caption
  camera.lookAt(charmMid);
}

// ---------- getting ready ----------
let lost = false; // the WebGL context is gone; the browser may give it back
let resume: (() => void)[] = [];
const goOn = () => {
  if ((!host && !lent) || lost) return;
  for (const f of resume.splice(0)) f();
};
// Between two steps: lets the page breathe, and waits out a closed garage (the steps would cost the drive frames). What
// the cutscenes need too (`shared`) goes on for them, the rest of the stage waits until they are over.
async function turn(shared = false) {
  await breathe();
  while (lost || (shared ? !host && !lent : !host || lent)) await new Promise<void>((r) => resume.push(r));
}

// Links the programs that `root` needs in `scene`, side by side where the browser can, then does three's first-use
// work on them one at a time. Whatever is drawn afterwards finds them ready, unless the context was lost meanwhile
// (`used` is another set then).
type Compiled = { isReady(): boolean; getUniforms(): unknown }; // three's WebGLProgram; its types lack isReady
let used = new WeakSet<Compiled>();
async function link({ renderer }: Pick<Stage, 'renderer'>, root: THREE.Object3D, scene: THREE.Scene, camera: THREE.Camera) {
  const own = used;
  const drawn: THREE.Object3D[] = [];
  root.traverse((o) => (o as THREE.Mesh).material && drawn.push(o));
  for (const o of drawn) {
    renderer.compile(o, camera, scene);
    await turn();
  }
  for (const p of [...(renderer.info.programs as unknown as Compiled[])]) {
    if (used.has(p)) continue;
    while (!p.isReady() && !lost) await new Promise((r) => setTimeout(r, 10));
    await turn();
    if (used !== own) return;
    p.getUniforms();
    used.add(p);
  }
  await turn();
}

let based: Promise<Stage> | null = null;
let raised: Promise<void> | null = null;
// The renderer, the lights and what they shine on, nothing of it compiled yet.
function base(): Promise<Stage> {
  based ??= (async () => {
    const env = fetchEnvironment();
    env.catch(() => {});
    await new Promise((r) => requestAnimationFrame(() => setTimeout(r))); // the UI first
    await turn(true);
    const renderer = createRenderer();
    await turn(true);
    const p = create(renderer);
    renderer.domElement.addEventListener('webglcontextlost', () => {
      lost = true;
      st = null;
      renderer.domElement.remove(); // stops the loop
      setWaiting(true);
      lent?.gone();
    });
    renderer.domElement.addEventListener('webglcontextrestored', () => {
      lost = false;
      used = new WeakSet();
      recent.length = 0;
      dressed = '';
      based = light(p, env);
      raised = based.then(furnish);
      goOn();
      redress?.();
    });
    return light(p, env);
  })().catch((err) => {
    based = null; // the next vehicle or the next visit tries again
    throw err;
  });
  return based;
}
async function light(p: Stage, env: Promise<THREE.Texture>): Promise<Stage> {
  const texture = await within(env, ENV_MS).catch(() => undefined);
  await turn(true);
  p.scene.environment = p.inset.scene.environment = texture ?? generateEnvironment(p.renderer);
  return p;
}
// Everything but the vehicle.
function raise(): Promise<void> {
  raised ??= base().then(furnish).catch((err) => {
    raised = null;
    throw err;
  });
  return raised;
}

async function furnish(p: Stage): Promise<void> {
  const own = used;
  await turn();
  await link(p, p.scene, p.scene, p.camera);
  await link(p, p.inset.scene, p.inset.scene, p.inset.camera);
  if (used !== own) return raise(); // the one the restored context started
  st = p;
  setWaiting(waiting);
  show();
}

// ---------- framing ----------
// Stage size and the free hole's centre and size, in canvas px. Read on resize only. `frame` is what the car is
// framed into: the hole, less the inset's band when the inset sits in the hole's corner.
const raw = { hx: 0, hy: 0, hw: 0, hh: 0 };
const frame = { w: 0, h: 0, hx: 0, hy: 0, hw: 0, hh: 0 };
let focus: Focus | null = null;
let fitted: ModelDims | null = null;
let radius = 3; // m, bounding sphere with room for a roof item
let diag = 5; // m, the footprint's diagonal: the widest the car gets on screen as it spins
let tall = 2; // m, body height plus room for a roof item
const center = new THREE.Vector3();
const size = new THREE.Vector3();
const homeTarget = new THREE.Vector3();
let placed = false; // the camera has a pose: later reframes fly instead of jump

function measure() {
  if (!st || !host || !hole) return;
  const w = host.clientWidth;
  const h = host.clientHeight;
  if (!w || !h) return;
  const sr = host.getBoundingClientRect();
  const hr = hole.getBoundingClientRect();
  Object.assign(frame, { w, h });
  Object.assign(raw, { hx: hr.left - sr.left + hr.width / 2, hy: hr.top - sr.top + hr.height / 2, hw: hr.width || w, hh: hr.height || h });
  const { renderer, camera } = st;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.fov = w < h ? FOV_TALL : FOV_WIDE;
  placeInset();
  applyFrame();
  reframe(placed);
}

// `frame` from the hole and the inset; shifts the picture so the orbit centre lands in its middle. True if it moved.
function applyFrame(): boolean {
  if (!st || !frame.w) return false;
  const { hx } = raw;
  let { hy, hh } = raw;
  // Portrait only: a narrow hole has no free corner, the car goes below the inset. A wide one keeps its framing.
  if (insetOn && insetCorner && frame.w < frame.h) {
    const cut = Math.min(hh * 0.45, insetBand - (raw.hy - raw.hh / 2));
    hh -= cut;
    hy += cut / 2;
  }
  const moved = hx !== frame.hx || hy !== frame.hy || hh !== frame.hh || raw.hw !== frame.hw;
  Object.assign(frame, { hx, hy, hw: raw.hw, hh });
  const { camera } = st;
  const { w, h } = frame;
  camera.setViewOffset(w, h, w / 2 - hx, h / 2 - hy, w, h);
  camera.updateProjectionMatrix();
  return moved;
}

// The inset square in the hole's bottom-right corner: canvas px for the viewport (origin bottom-left), CSS for the box.
const insetBox = { x: 0, y: 0, s: 0 };
let insetOn = false;
let insetCorner = false; // in the hole's corner (not under the panel): the car is framed below it
let insetBand = 0; // px from the stage top to just under a corner inset
// Off the car: landscape docks it under the detail panel (right-aligned, no wider than it) when there is room;
// otherwise (portrait, or a panel reaching the bottom) the hole's top-right corner, under the try-on badge's row.
// The ‹ › buttons only show in the dealer and the drag hint sits at the hole's bottom, so neither meets it.
function placeInset() {
  if (!insetEl || !host || !frame.w) return;
  const want = frame.h * INSET_H;
  const sr = host.getBoundingClientRect();
  const pr = dockEl?.getBoundingClientRect();
  let sz = 0, left = 0, top = 0;
  const holeBottom = raw.hy + raw.hh / 2;
  if (pr && frame.w >= frame.h) {
    const room = holeBottom - (pr.bottom - sr.top) - INSET_MARGIN * 2.5;
    sz = Math.min(want, pr.width, room);
    left = pr.right - sr.left - sz;
    top = pr.bottom - sr.top + INSET_MARGIN * 1.5;
  }
  insetCorner = sz < Math.max(want * 0.6, Math.min(INSET_MIN, want));
  if (insetCorner) {
    sz = Math.max(Math.min(want, raw.hh * 0.3, raw.hw * 0.4), Math.min(INSET_MIN, raw.hh - INSET_BADGE - INSET_MARGIN));
    left = raw.hx + raw.hw / 2 - sz - INSET_MARGIN;
    top = raw.hy - raw.hh / 2 + INSET_BADGE;
  }
  sz = Math.round(sz);
  left = Math.round(left);
  top = Math.round(top);
  insetBand = top + sz + INSET_MARGIN;
  Object.assign(insetBox, { x: left, y: frame.h - top - sz, s: sz });
  Object.assign(insetEl.style, { left: `${left}px`, top: `${top}px`, width: `${sz}px`, height: `${sz}px` });
}

// Shown in the mirror slot while a charm is on (tried or equipped); DOM written on a change only.
function showInset(force = false) {
  const on = focus === 'mirror' && !!charm;
  if (on === insetOn && !force) return;
  insetOn = on;
  if (insetEl) insetEl.hidden = !on;
  if (applyFrame()) reframe(placed);
}

function onDockResize() {
  placeInset();
  if (applyFrame()) reframe(true);
}


// Bounds, blob shadow and zoom limits for the model as it now stands (the GLB may arrive after the dress).
function fitModel(p: Stage) {
  const { model, blob, floor } = p;
  fitted = model.dims;
  const { bounds } = model.dims;
  bounds.getSize(size).multiply(model.group.scale);
  bounds.getCenter(center).multiply(model.group.scale);
  blob.scale.set(size.x * 1.35, 1, size.z * 1.18);
  blob.position.set(center.x, 0, center.z);
  size.y += ROOF_ITEM_H;
  radius = size.length() / 2;
  diag = Math.hypot(size.x, size.z);
  tall = size.y;
  floor.scale.setScalar(diag / 2 + DISC_MARGIN);
  homeTarget.set(0, center.y * 0.85, 0);
}

// Overview distance that fits the spinning car into the hole: its footprint diagonal across, its height plus the
// foreshortened footprint up, and half the diagonal again for the near side bulging toward the lens.
function homeDistance(cam: THREE.PerspectiveCamera) {
  const tan = Math.tan((cam.fov * Math.PI) / 360) / frame.h; // per px of the hole
  const up = tall * Math.cos(ELEVATION) + diag * Math.sin(ELEVATION);
  const across = diag / (2 * tan * frame.hw * (1 - 2 * SIDE_PAD)) + diag / 4; // never under the ‹ › buttons
  return Math.max(across, (up / (2 * tan * frame.hh) + diag / 4) * FIT);
}

// A close-up's distance (written for a 4:3 frame and a 30° lens) for this lens, so the subject fills the same share
// of the hole's 4:3 area as it filled the old preview.
const TAN_15 = Math.tan((15 * Math.PI) / 180);
const viewDistance = (cam: THREE.PerspectiveCamera, base: number) =>
  (base * TAN_15 * frame.h) / (Math.tan((cam.fov * Math.PI) / 360) * Math.min(frame.hh, frame.hw * 0.75));

// ---------- camera flights ----------
const sph = new THREE.Spherical();
const fromS = new THREE.Spherical();
const toS = new THREE.Spherical();
const fromT = new THREE.Vector3();
const toT = new THREE.Vector3();
const offset = new THREE.Vector3();
let flight = -1; // 0..1 while flying, -1 at rest
let grabbing = false;
let idleAt = 0;

function setPose(p: Stage, target: THREE.Vector3, s: THREE.Spherical, fly: boolean) {
  const { camera, controls } = p;
  // Settle the controls' damped momentum (a flick, the idle spin) into the current pose now: left in, it would
  // carry on after the flight and swing the camera off the close-up.
  controls.autoRotate = false;
  controls.enableDamping = false;
  controls.update();
  controls.enableDamping = true;
  if (!fly) {
    controls.target.copy(target);
    camera.position.copy(target).add(offset.setFromSpherical(s));
    flight = -1;
    return;
  }
  fromT.copy(controls.target);
  fromS.setFromVector3(offset.copy(camera.position).sub(controls.target));
  toT.copy(target);
  toS.copy(s);
  toS.theta = fromS.theta + THREE.MathUtils.euclideanModulo(toS.theta - fromS.theta + Math.PI, Math.PI * 2) - Math.PI;
  flight = 0;
}

// Sends the camera to the current focus: the slot's close-up, or the overview from the present side.
function reframe(fly: boolean) {
  if (!st || !frame.w) return;
  const p = st;
  if (fitted !== p.model.dims) fitModel(p);
  const view = focus ? VIEWS[focus] : undefined;
  const { controls, camera } = p;
  controls.maxDistance = homeDistance(camera) * 1.7;
  if (view) {
    p.model.group.updateMatrixWorld(true);
    if (typeof view.socket === 'string') socketOf(p.model, view.socket).getWorldPosition(toT);
    else toT.copy(view.socket(p.model.dims)).multiply(p.model.group.scale);
    if (view.aim !== undefined) toT.lerpVectors(homeTarget, toT, view.aim);
    toT.y -= view.drop ?? 0;
    const d = view.fit ? homeDistance(camera) * view.fit : viewDistance(camera, view.dist?.(radius) ?? radius);
    // The view's azimuth is in the car's frame: add the car's yaw (0 on this stage, kept for safety).
    sph.set(d, Math.PI / 2 - view.elev, view.theta + p.model.group.rotation.y);
    controls.minDistance = Math.min(d * 0.6, radius);
    controls.maxPolarAngle = Math.max(MAX_POLAR, sph.phi + 0.02);
    setPose(p, toT, sph, fly);
    return;
  }
  sph.setFromVector3(offset.copy(camera.position).sub(controls.target));
  sph.set(homeDistance(camera), Math.PI / 2 - ELEVATION, placed ? sph.theta : START_THETA);
  controls.minDistance = Math.min(radius * 1.1, sph.radius);
  controls.maxPolarAngle = MAX_POLAR;
  setPose(p, homeTarget, sph, fly);
  placed = true;
}

const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

// ---------- loop ----------
let charm: THREE.Object3D | null = null;
let running = false;

// Two spits of flame, timed to audio.ts revEngine's second blip.
const SPITS = [[0.82, 0.98], [1.04, 1.24]]; // s after the start
let spitting = -1; // s since the start, -1 = not
export function spitFlames(v: VehicleDef, engine: number) {
  if (!st) return;
  const { flames } = st;
  const mouths = pipeMouths(fileOf(v), engine);
  flames.children.forEach((f, i) => {
    f.visible = i < mouths.length;
    if (f.visible) f.position.set(...mouths[i]);
  });
  const outer = (flames.children[0].children[0] as THREE.Mesh).material as THREE.MeshBasicMaterial;
  outer.color.set(v.sound.electric ? 0x2f9dff : 0xff7a1c);
  flames.userData.size = 0.7 + engine * 0.35;
  spitting = 0;
}
function updateFlames({ flames }: Stage, dt: number) {
  if (spitting < 0) return;
  spitting += dt;
  flames.visible = SPITS.some(([a, b]) => spitting > a && spitting < b);
  if (spitting > SPITS[1][1]) spitting = -1;
  if (flames.visible) for (const f of flames.children) f.scale.setScalar(flames.userData.size * (0.75 + Math.random() * 0.5));
}

function loop(p: Stage) {
  let last = performance.now();
  let asked = last;
  let paced = 0;
  let t = 0;
  running = true;
  const pace = stagePace(p.renderer.getPixelRatio(), (ratio) => {
    p.renderer.setPixelRatio(ratio);
    paced = 0; // that emptied the canvas
  });
  const tick = (now: number) => {
    if (!p.renderer.domElement.isConnected || lent) {
      running = false;
      return;
    }
    requestAnimationFrame(tick);
    if (!preparing.size) pace(Math.min((now - asked) / 1000, 0.1)); // a vehicle being made ready is slow for once only
    asked = now;
    // Let direct manipulation and camera flights use every frame. Pace the idle mobile turntable only.
    const interval = 1000 / 30;
    if (MOBILE && !grabbing && flight < 0 && p.controls.autoRotate) {
      if (now - paced < interval - 1) return;
      paced = Math.max(paced + interval, now - interval);
    } else paced = now;
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    t += dt;
    if (!frame.w) return;
    // The GLB landed after the dress: new bounds, new framing.
    if (fitted !== p.model.dims) reframe(true);
    const { controls, camera } = p;
    if (flight >= 0) {
      flight = Math.min(1, flight + dt / FLIGHT_S);
      const k = ease(flight);
      controls.target.lerpVectors(fromT, toT, k);
      sph.set(
        THREE.MathUtils.lerp(fromS.radius, toS.radius, k),
        THREE.MathUtils.lerp(fromS.phi, toS.phi, k),
        THREE.MathUtils.lerp(fromS.theta, toS.theta, k),
      );
      camera.position.copy(controls.target).add(offset.setFromSpherical(sph));
      // The controls sit out the flight: their zoom limits already belong to the destination.
      camera.lookAt(controls.target);
      if (flight === 1) flight = -1;
    } else {
      if (!grabbing && now - idleAt > IDLE_MS && !(focus && VIEWS[focus])) controls.autoRotate = true;
      controls.update(dt);
    }
    charm?.rotation.set(0, 0, Math.sin(t * 2.2) * 0.18);
    updateFlames(p, dt);
    p.renderer.render(p.scene, camera);
    const twin = p.inset.holder.children[0];
    if (insetOn && twin && charm) {
      twin.rotation.copy(charm.rotation);
      p.inset.bar.visible = !p.model.leans; // a two-wheeler has no rear-view mirror: just the charm
      // The scissor clears just this square to transparent (the DOM box shows through), then draws the charm.
      const { renderer } = p;
      renderer.setScissorTest(true);
      renderer.setViewport(insetBox.x, insetBox.y, insetBox.s, insetBox.s);
      renderer.setScissor(insetBox.x, insetBox.y, insetBox.s, insetBox.s);
      renderer.render(p.inset.scene, p.inset.camera);
      renderer.setScissorTest(false);
      renderer.setViewport(0, 0, frame.w, frame.h);
    }
  };
  requestAnimationFrame(tick);
}

// ---------- API ----------
// Puts the stage canvas into `parent` and frames the car into `holeEl`; `grab` runs when the player first drags.
// `box` is the inset's frame and caption (a child of `parent`, under the canvas); `dock` is the detail panel.
export function mountStage(parent: HTMLElement, holeEl: HTMLElement, box: HTMLElement, dock: HTMLElement, grab: () => void) {
  host = parent;
  hole = holeEl;
  setWaiting(waiting);
  insetEl = box;
  dockEl = dock;
  dockObserver?.disconnect();
  dockObserver?.observe(dock);
  showInset(true);
  onGrab = grab;
  placed = false;
  grabbing = false;
  idleAt = performance.now() - IDLE_MS; // spins from the start
  show();
  goOn();
}

// The canvas joins the page once there is something to draw on it.
function show() {
  if (!st || !host || !hole || lent) return;
  host.prepend(st.renderer.domElement);
  observer?.disconnect();
  observer?.observe(host);
  observer?.observe(hole);
  if (!observer) window.addEventListener('resize', measure);
  measure();
  if (!running) loop(st);
}

export function unmountStage() {
  observer?.disconnect();
  dockObserver?.disconnect();
  dockEl = null;
  window.removeEventListener('resize', measure);
  st?.renderer.domElement.remove(); // stops the loop
  host = hole = insetEl = null;
  preloadRun++; // the rest of the downloads would compete with the game
  aheadOf = '';
  onGrab = null;
  spitting = -1;
  waitingFor = '';
  if (st) {
    st.flames.visible = false;
    // The rust, the blocks and the lacquer are for an open garage only.
    const { file } = st.model;
    if (file && isBuilt(file)) {
      dressBuild(st.model, file, null);
      dressed = '';
    }
  }
  trimStage();
  frame.w = 0;
}

// ---------- lent out ----------
// One WebGL context for the stage and the cutscenes. While it is away the stage stands still, open or not. The borrower may
// give it back at any time, also before it was `ready`; `gone` runs when the context is lost meanwhile. `file` is the vehicle
// it shows. That stays loaded for a moment longer: the next scene shows it too, and after the key it is the player's.
const KEEP_MS = 1000;
let lent: { file: string; gone: () => void } | null = null;
export interface RendererLoan {
  ready: Promise<{ renderer: THREE.WebGLRenderer; environment: THREE.Texture }>;
  giveBack(): void;
}
export function borrowRenderer(file: string, gone: () => void): RendererLoan {
  if (lent) throw new Error('the renderer is out already');
  const loan = (lent = { file, gone });
  const giveBack = () => {
    if (lent !== loan) return;
    lent = null;
    if (st) {
      st.renderer.renderLists.dispose();
      st.renderer.setRenderTarget(null);
      st.renderer.domElement.remove();
    }
    setTimeout(trimStage, KEEP_MS);
    show();
    goOn();
  };
  goOn();
  const ready = base().then(({ renderer, scene }) => {
    if (lent !== loan) throw new Error('given back already');
    renderer.domElement.remove(); // stops the stage's loop
    return { renderer, environment: scene.environment! };
  });
  return { ready, giveBack };
}

/** Frees what neither the stage nor a cutscene has any use for: parsed vehicles, and rust that nobody wears. */
export function trimStage() {
  trimVehicleModels(new Set([...recent, ...preparing.keys(), fileOf(activeVehicle()), DEFAULT_MODEL, ...(lent ? [lent.file] : [])]));
  trimScraps(lent?.file ?? (waitingFor ? wanted : ''));
}

// ---------- vehicles ----------
const PARSED = MOBILE ? 4 : 6; // vehicles kept ready to show; more only hold memory
const AHEAD_MS = 600; // the shown one stands this long before the others are looked at
const recent: string[] = []; // ready ones, the last wanted first
const preparing = new Map<string, Promise<void>>();
const fileOf = (v: VehicleDef) => v.model ?? DEFAULT_MODEL;

// Loads a vehicle and does what its first frame would stall on: shader programs and the texture upload. One at a
// time, they share the probe.
let queue: Promise<void> = Promise.resolve();
function prepare(file: string): Promise<void> {
  let p = preparing.get(file);
  if (!p && recent.includes(file)) {
    recent.unshift(...recent.splice(recent.indexOf(file), 1));
    p = Promise.resolve();
  }
  if (!p) {
    p = Promise.all([loadVehicleModel(file), raise()])
      .then(() => (queue = queue.then(() => rehearse(file)).catch((err) => console.warn(`${file} not prepared`, err))))
      .finally(() => preparing.delete(file));
    preparing.set(file, p);
  }
  return p;
}
async function rehearse(file: string): Promise<void> {
  await raise();
  await turn();
  const own = used;
  if (!st) return rehearse(file); // lost since
  if (!vehicleModelLoaded(file)) return;
  const { renderer, probe, camera, scene } = st;
  recent.unshift(file);
  for (const old of recent.slice(PARSED)) {
    if (old !== fileOf(activeVehicle()) && old !== wanted) recent.splice(recent.indexOf(old), 1);
  }
  trimStage();
  setVehicleModel(probe, file);
  dressBuild(probe, file, null); // a built car has a program of its own here
  await turn();
  const maps = new Set<THREE.Texture>();
  probe.group.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    for (const m of [o.material].flat() as THREE.MeshStandardMaterial[]) if (m.map) maps.add(m.map);
  });
  const rust = scrapOf(file);
  if (rust) maps.add(rust);
  for (const m of maps) {
    renderer.initTexture(m);
    await turn();
  }
  await link({ renderer }, probe.group, scene, camera);
  if (used !== own) return rehearse(file);
}

// Fetches every vehicle, one after another: the shown one, its neighbours (ready to show), then the rest outwards.
let preloadRun = 0;
let aheadOf = ''; // the vehicle it starts from
async function preload(file: string) {
  aheadOf = file;
  const run = ++preloadRun;
  const files = dealerVehicles().map((id) => fileOf(VEHICLES[id]));
  const n = files.length;
  const at = files.indexOf(file);
  await prepare(file);
  await new Promise((r) => setTimeout(r, AHEAD_MS));
  for (let k = 1; k <= n / 2; k++) {
    for (const f of [files[(at + k) % n], files[(at - k + n) % n]]) {
      if (run !== preloadRun || !host) return;
      await (k === 1 ? prepare(f) : fetchVehicleModel(f)).catch(() => {}); // picked, it is asked for again
    }
  }
}

// Nothing stands on the stage until the wanted vehicle does: the one before it would pass for it.
let waiting = false;
function setWaiting(on: boolean) {
  waiting = on;
  if (st) st.model.group.visible = st.blob.visible = !on;
  hole?.classList.toggle('is-loading', on);
}

let wanted = '';
let dressed = '';
let redress: (() => void) | null = null; // once more, after a lost context
// Shows `v` wearing the equipped cosmetics, with `look`'s slots tried on over them. Unchanged loadouts are skipped:
// every dress builds fresh meshes (the sticker a canvas texture).
export function dressStage(v: VehicleDef, look: Look) {
  redress = () => dressStage(v, look);
  const parts = { ...partLevels(v.id), ...look.parts };
  const build = inBuild(look);
  const worn = (s: Slot) => (s in look ? look[s] : equippedOn(s, v.id)) ?? '';
  const key = build ? `${v.id}|day ${build.done}|${build.color}` : `${v.id}|${wonColor(v.id)}|${SLOTS.map(worn).join('|')}|${PARTS.map((p) => parts[p])}`;
  const file = fileOf(v);
  // Without them the car is shown all the same: garageLook.ts puts them on when they come.
  const things = build ? (buildLookLoaded(build) ? null : loadBuildLook(build)) : (worn('front') || worn('horn') === 'horn_vapur') && !propsLoaded() ? loadProps() : null;
  wanted = file;
  if (file !== aheadOf) preload(file).catch(() => {});
  if (key === dressed) return;
  if (!st || !recent.includes(file) || preparing.has(file) || things) {
    dressed = '';
    waitingFor = key;
    setWaiting(true);
    const fetched = things ? things.then(() => true, (err) => (console.warn('garage stage', err), false)).finally(() => host || trimStage()) : true; // closed meanwhile
    Promise.all([prepare(file), fetched]).then(([, ok]) => {
      if (waitingFor !== key) return;
      // A scene that played meanwhile has freed the rust when it closed: fetch it again.
      if (ok && build && !buildLookLoaded(build)) dressStage(v, look);
      else dress(v, look, key);
    }, (err) => console.warn('garage stage', err));
    return;
  }
  dress(v, look, key);
}
// Resolves once the vehicle asked for last stands on the stage and has been drawn.
export async function stageReady() {
  await prepare(wanted);
  for (let i = 0; i < 2; i++) await new Promise(requestAnimationFrame);
}

let waitingFor = '';
function dress(v: VehicleDef, look: Look, key: string) {
  if (!st) return;
  waitingFor = '';
  dressed = key;
  const old: THREE.Object3D[] = [];
  st.model.body.traverse((o) => o.name.startsWith('cosmetic-') && old.push(o));
  charm = dressModel(st.model, v, look);
  for (const o of old) if (!o.parent && !o.userData.shared) dispose(o);
  // The inset's twin shares the charm's geometry and material.
  const { holder } = st.inset;
  holder.clear();
  if (charm) {
    holder.add(charm.clone());
    frameCharm(st.inset.camera, charm as THREE.Mesh);
  }
  setWaiting(false);
  showInset();
}

function dispose(root: THREE.Object3D) {
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    o.geometry.dispose();
    // Only the sticker owns its material; the rest share garageLook's one vertex-colour material.
    const m = o.material as THREE.MeshBasicMaterial;
    if (m.map) {
      m.map.dispose();
      m.dispose();
    }
  });
}

// Flies the camera to a slot's or a part's close-up; null (or paint) goes to the overview. A slot asked for again flies back
// to it (the player may have orbited away); within the overview the player's angle stays.
export function focusStage(slot: Focus | null) {
  const view = slot ? VIEWS[slot] : undefined;
  const was = focus ? VIEWS[focus] : undefined;
  focus = slot;
  showInset();
  if (view || was) reframe(placed);
}
