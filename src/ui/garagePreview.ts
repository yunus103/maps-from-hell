// The garage's shop window: the active vehicle with its equipped cosmetics on a slow turntable; hovering a cosmetic
// slot swings the camera to where that slot sits. Its own small renderer, created on first use and kept (contexts
// are a scarce resource); it only draws while its canvas is on screen, which is while the cosmetics tab shows.
import * as THREE from 'three';
import { createCarModel, socketOf, type CarModel, type Socket } from '../carModel';
import type { Slot } from '../game/economy';
import { dressModel } from '../game/garageLook';
import { activeVehicle } from '../game/vehicles';

const SPIN = 0.35; // rad/s
const START_YAW = -2.3; // rad: opens on a rear three-quarter view, where the sticker and roof read
const FOV = 30;
const ELEVATION = 0.32; // rad above the horizon, turntable view
const EASE = 4; // 1/s, camera and model glide between views
const SHADOW_RADIUS = 4; // m, the key light's shadow frustum
const ROOF_ITEM_H = 0.6; // m above the body bounds kept in frame for roof cosmetics

// Close-ups per slot: model yaw (0 = nose at the camera), camera elevation, distance (m, from the bounding radius
// r) to the slot's socket. Paint keeps the turntable.
// `drop` lowers the aim below the socket (m).
type View = { yaw: number; elev: number; dist: (r: number) => number; socket: Socket; drop?: number };
const VIEWS: Partial<Record<Slot, View>> = {
  // Through the windscreen, low and close, aimed at the hanging charm so the roof stays out of frame.
  mirror: { yaw: 0, elev: 0.04, dist: () => 0.8, socket: 'mirror', drop: 0.1 },
  sticker: { yaw: Math.PI, elev: 0.1, dist: (r) => 0.5 + r * 0.55, socket: 'rear' },
  roof: { yaw: -2.4, elev: 0.6, dist: (r) => r * 2.2, socket: 'roof' },
  horn: { yaw: 0.55, elev: 0.15, dist: (r) => r * 2.4, socket: 'horn' },
};

type Preview = { renderer: THREE.WebGLRenderer; scene: THREE.Scene; camera: THREE.PerspectiveCamera; model: CarModel };
let pv: Preview | null = null;
let focus: Slot | null = null;

function create(): Preview {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap; // PCFSoftShadowMap was removed in r18x; PCF now filters softly itself
  renderer.domElement.className = 'pv-canvas';

  const scene = new THREE.Scene();
  // The game's day light (lighting.ts DAY: sky/ground fill, warm sun at 50°) so the paint reads as it will on the
  // road, plus a faint cool rim to lift the silhouette off the panel.
  scene.add(new THREE.HemisphereLight(0xb9c7de, 0xa88158, 0.95));
  const key = new THREE.DirectionalLight(0xffd9a6, 3.2);
  key.position.set(4, 7.7, 5);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.radius = 6;
  key.shadow.bias = -0.0005;
  Object.assign(key.shadow.camera, { left: -SHADOW_RADIUS, right: SHADOW_RADIUS, top: SHADOW_RADIUS, bottom: -SHADOW_RADIUS, near: 1, far: 20 });
  const rim = new THREE.DirectionalLight(0xbcd8ff, 0.6);
  rim.position.set(-5, 4, -6);
  scene.add(key, rim);

  const floor = new THREE.Mesh(new THREE.CircleGeometry(3.2, 48).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0.28 }));
  floor.receiveShadow = true;
  scene.add(floor);

  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.1, 50);
  const model = createCarModel();
  model.group.rotation.y = START_YAW;
  scene.add(model.group);
  return { renderer, scene, camera, model };
}

const size = new THREE.Vector3();
const center = new THREE.Vector3();
const camPos = new THREE.Vector3();
const camAim = new THREE.Vector3();
const wantPos = new THREE.Vector3();
const wantAim = new THREE.Vector3();
let placed = false;

// Where the camera wants to be this frame: the whole vehicle from a fixed elevation, or the focused slot's socket.
function target(p: Preview) {
  const { camera, model } = p;
  const { bounds } = model.dims;
  bounds.getSize(size).multiply(model.group.scale);
  size.y += ROOF_ITEM_H;
  const radius = size.length() / 2;
  const view = focus ? VIEWS[focus] : undefined;
  if (view) {
    model.group.updateMatrixWorld(true);
    socketOf(model, view.socket).getWorldPosition(wantAim);
    wantAim.y -= view.drop ?? 0;
    const d = view.dist(radius);
    wantPos.set(0, Math.sin(view.elev) * d, Math.cos(view.elev) * d).add(wantAim);
    return;
  }
  bounds.getCenter(center).multiply(model.group.scale);
  const vFov = (FOV * Math.PI) / 360;
  const hFov = Math.atan(Math.tan(vFov) * camera.aspect);
  const dist = (radius / Math.sin(Math.min(vFov, hFov))) * 0.95;
  wantAim.set(0, center.y * 0.85, 0);
  wantPos.set(0, wantAim.y + Math.sin(ELEVATION) * dist, Math.cos(ELEVATION) * dist);
}

let running = false;
function loop(p: Preview) {
  let last = performance.now();
  let t = 0;
  running = true;
  const tick = (now: number) => {
    const canvas = p.renderer.domElement;
    if (!canvas.isConnected) {
      running = false;
      return;
    }
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    t += dt;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    const pr = p.renderer.getPixelRatio();
    if (w && h && (canvas.width !== Math.round(w * pr) || canvas.height !== Math.round(h * pr))) {
      p.renderer.setSize(w, h, false);
      p.camera.aspect = w / h;
      p.camera.updateProjectionMatrix();
    }
    const k = 1 - Math.exp(-EASE * dt);
    const g = p.model.group;
    const view = focus ? VIEWS[focus] : undefined;
    if (view) {
      const diff = THREE.MathUtils.euclideanModulo(view.yaw - g.rotation.y + Math.PI, Math.PI * 2) - Math.PI;
      g.rotation.y += diff * k;
    } else g.rotation.y += SPIN * dt;
    const charm = p.model.body.getObjectByName('cosmetic-mirror');
    charm?.rotation.set(0, 0, Math.sin(t * 2.2) * 0.18);
    target(p);
    if (!placed) {
      camPos.copy(wantPos);
      camAim.copy(wantAim);
      placed = true;
    }
    camPos.lerp(wantPos, k);
    camAim.lerp(wantAim, k);
    p.camera.position.copy(camPos);
    p.camera.lookAt(camAim);
    p.renderer.render(p.scene, p.camera);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

// Puts the turntable into `parent` with the current loadout; call again after every change.
export function showGaragePreview(parent: HTMLElement) {
  pv ??= create();
  dressModel(pv.model, activeVehicle());
  parent.appendChild(pv.renderer.domElement);
  if (!running) loop(pv);
}

// Swings the camera to a cosmetic slot; null (or paint) goes back to the turntable.
export function setGarageFocus(slot: Slot | null) {
  focus = slot;
}
