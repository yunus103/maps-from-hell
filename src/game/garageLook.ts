// Puts the garage loadout on a car model: active vehicle (model, placeholder scale, paint) and the cosmetic meshes on
// the model's sockets. The player's car also gets the vehicle physics, rebuilt whenever the save changes; mirror
// charms swing with it and two-wheelers lean into corners.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Car } from '../car';
import { DEFAULT_MODEL, modelParams, setAttachment, setPaintDeco, setTyres, setVehicleModel, vehicleModelLoaded, type CarModel } from '../carModel';
import { kitMesh } from '../partsModel';
import { loadProps, propMesh, propsLoaded, ramMesh } from '../buildProps';
import { dressBuild } from '../buildLook';
import { REWARD_MIRROR, REWARD_ROOF, stirRoof } from '../rewardModels';
import { BUILD_STEPS, type BuildState } from './builds';
import { PARTS, activeParts, equipped, onEconomyChange, partLevels, wonColor, type PartId, type PartLevels, type Slot } from './economy';
import { activeVehicle, factoryPaint, type VehicleDef } from './vehicles';
import { cosmetic, equippedCosmetic, type CosmeticDef } from './cosmetics';
import { cameraParams } from '../chaseCamera';

const SWING_K = 60; // spring
const SWING_D = 3.5; // damping
const SWING_PER_ACCEL = 0.035; // rad per m/s² of lateral/longitudinal acceleration
const SWING_MAX = 0.9; // rad
const LEAN_MAX = 0.6; // rad
const LEAN_RATE = 8; // 1/s, how fast the lean follows the corner
// Rear sticker size per model (m), sized to the free area around socket_rear.
const STICKER: Record<string, { w: number; h: number }> = {
  'sedan.glb': { w: 1.1, h: 0.16 }, // rear window
  'moto.glb': { w: 0.44, h: 0.19 }, // delivery box back panel
  'van.glb': { w: 1.2, h: 0.18 }, // across the rear doors
  'minivan.glb': { w: 1.0, h: 0.16 }, // rear window
  'taxi.glb': { w: 1.0, h: 0.15 }, // rear window
  'hatch.glb': { w: 0.9, h: 0.14 }, // rear window
  'esuv.glb': { w: 0.7, h: 0.12 }, // tailgate under the light bar
  'muscle.glb': { w: 0.8, h: 0.14 }, // rear window
  'super.glb': { w: 0.62, h: 0.09 }, // the tail panel, under the brake light
};
// Roof items are sized for a car roof; the moto's delivery-box lid needs them smaller or they hide the rider.
const ROOF_SCALE: Record<string, number> = { 'moto.glb': 0.5 };
// Roof item placement per model (m, socket space). `z` slides the item back: the taxi's TAKSİ sign is baked into its
// body (z -0.15..0.15) and the hatch has a shark fin (up to z -0.25). `round` is that for the cat and the tea tray, which are deeper. `rails` lifts the carpet, the one item wider
// than the gap, onto the minivan's roof rails.
const ROOF_FIT: Record<string, { z?: number; round?: number; rails?: number }> = {
  'taxi.glb': { z: -0.15, round: -0.42 },
  'hatch.glb': { z: -0.1 },
  'minivan.glb': { rails: 0.04 },
};
// The ferry horn stands in the middle of a bare roof. Where something else has that place (m, socket space; the sedan always
// carries its box) it moves out of the way: ahead of it, beside the taxi's sign, behind it where the windscreen begins.
const HORN_BESIDE: Record<string, { x?: number; y: number; z: number; tilt?: number; size?: number }> = {
  'sedan.glb': { y: -0.02, z: 0.64, tilt: 0.06 },
  'moto.glb': { y: -0.4, z: 1.24, size: 0.6 },
  'minivan.glb': { y: -0.022, z: 0.64, tilt: 0.06 },
  'van.glb': { y: -0.012, z: 0.66, tilt: 0.04 },
  'taxi.glb': { x: 0.44, y: -0.03, z: 0.56, tilt: 0.06 },
  'hatch.glb': { x: 0.36, y: -0.045, z: 0.58, tilt: 0.12 },
  'esuv.glb': { y: -0.07, z: 0.66, tilt: 0.26 },
  'muscle.glb': { y: -0.04, z: -0.62, tilt: -0.15 },
  'super.glb': { y: -0.125, z: -0.62, tilt: -0.34 },
};
const STICKER_PX_PER_M = 790;

function colored(g: THREE.BufferGeometry, color: number): THREE.BufferGeometry {
  const c = new THREE.Color(color);
  const n = g.attributes.position.count;
  const arr = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) arr.set([c.r, c.g, c.b], i * 3);
  g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
  return g.index ? g.toNonIndexed() : g;
}
const boxAt = (w: number, h: number, d: number, x: number, y: number, z: number, color: number) =>
  colored(new THREE.BoxGeometry(w, h, d).translate(x, y, z), color);
const ballAt = (r: number, x: number, y: number, z: number, color: number) =>
  colored(new THREE.IcosahedronGeometry(r, 0).translate(x, y, z), color);
// Disc facing ±Z.
const discAt = (r: number, depth: number, x: number, y: number, z: number, color: number) =>
  colored(new THREE.CylinderGeometry(r, r, depth, 12).rotateX(Math.PI / 2).translate(x, y, z), color);

const MAT = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, flatShading: true });
function mesh(parts: THREE.BufferGeometry[]): THREE.Mesh {
  const m = new THREE.Mesh(mergeGeometries(parts), MAT);
  m.castShadow = true;
  return m;
}

// Mirror charms hang from y = 0 down.
const string = (len: number) => boxAt(0.006, len, 0.006, 0, -len / 2, 0, 0xf4ecd9);
const MIRROR: Record<string, () => THREE.Mesh> = {
  ...REWARD_MIRROR,
  mirror_nazar: () =>
    mesh([
      string(0.12),
      discAt(0.05, 0.012, 0, -0.17, 0, 0x1f4fb8),
      discAt(0.034, 0.016, 0, -0.17, 0, 0xffffff),
      discAt(0.022, 0.02, 0, -0.17, 0, 0x6fb6e8),
      discAt(0.01, 0.024, 0, -0.17, 0, 0x16161c),
    ]),
  mirror_tespih: () => {
    const parts = [string(0.04)];
    const n = 15;
    for (let i = 0; i < n; i++) {
      const a = (i / (n - 1)) * Math.PI; // a U-shaped loop of beads
      parts.push(ballAt(0.012, Math.cos(a) * 0.045, -0.05 - Math.sin(a) * 0.12, 0, i === 7 ? 0xd8b040 : 0x2f6b3a));
    }
    parts.push(boxAt(0.012, 0.06, 0.012, 0, -0.21, 0, 0xd8b040)); // tassel
    return mesh(parts);
  },
  mirror_pine: () =>
    mesh([
      string(0.06),
      colored(new THREE.ConeGeometry(0.05, 0.13, 3).scale(1, 1, 0.15).translate(0, -0.13, 0), 0x2e8b3e),
      boxAt(0.016, 0.025, 0.006, 0, -0.205, 0, 0x6b4a2a),
    ]),
  mirror_dice: () =>
    mesh([
      string(0.08),
      boxAt(0.05, 0.05, 0.05, -0.03, -0.11, 0, 0xe83a6e),
      boxAt(0.05, 0.05, 0.05, 0.03, -0.13, 0.01, 0xf4ecd9),
    ]),
};

// Roof items sit on y = 0.
const ROOF: Record<string, () => THREE.Object3D> = {
  ...REWARD_ROOF,
  roof_carpet: () => {
    const parts = [colored(new THREE.CylinderGeometry(0.13, 0.13, 1.4, 10).rotateZ(Math.PI / 2).translate(0, 0.13, 0), 0xa8323a)];
    for (const x of [-0.55, -0.2, 0.2, 0.55]) parts.push(colored(new THREE.CylinderGeometry(0.135, 0.135, 0.08, 10).rotateZ(Math.PI / 2).translate(x, 0.13, 0), 0xe8c25a));
    for (const x of [-0.4, 0.4]) parts.push(boxAt(0.05, 0.29, 0.3, x, 0.13, 0, 0x26221f)); // straps
    return mesh(parts);
  },
  roof_cage: () => {
    const parts = [boxAt(0.46, 0.03, 0.36, 0, 0.015, 0, 0x8a5e2a), boxAt(0.46, 0.02, 0.36, 0, 0.5, 0, 0xd8b040)];
    for (const x of [-0.22, -0.11, 0, 0.11, 0.22]) for (const z of [-0.17, 0.17]) parts.push(boxAt(0.012, 0.48, 0.012, x, 0.26, z, 0xd8b040));
    for (const z of [-0.085, 0, 0.085]) for (const x of [-0.22, 0.22]) parts.push(boxAt(0.012, 0.48, 0.012, x, 0.26, z, 0xd8b040));
    parts.push(colored(new THREE.SphereGeometry(0.06, 8, 6).translate(0, 0.62, 0), 0xd8b040)); // hook knob
    parts.push(boxAt(0.3, 0.015, 0.015, 0, 0.2, 0, 0x6b4a2a)); // perch
    parts.push(ballAt(0.07, 0, 0.28, 0, 0xf7d531), ballAt(0.045, 0, 0.37, 0.04, 0xf7d531));
    parts.push(colored(new THREE.ConeGeometry(0.015, 0.04, 4).rotateX(Math.PI / 2).translate(0, 0.37, 0.095), 0xe8902e));
    return mesh(parts);
  },
  roof_armchair: () => {
    const fabric = 0x7a2f4f;
    const g = mesh([
      boxAt(0.7, 0.16, 0.6, 0, 0.2, 0, fabric), // seat
      boxAt(0.7, 0.55, 0.14, 0, 0.47, -0.25, fabric), // back
      boxAt(0.12, 0.22, 0.6, -0.33, 0.37, 0, 0x5e2340),
      boxAt(0.12, 0.22, 0.6, 0.33, 0.37, 0, 0x5e2340),
      boxAt(0.62, 0.05, 0.5, 0, 0.3, 0.03, 0xe8c25a), // cushion
      ...[-0.3, 0.3].flatMap((x) => [-0.24, 0.24].map((z) => boxAt(0.06, 0.12, 0.06, x, 0.06, z, 0x4a2f1a))),
      boxAt(0.04, 0.5, 0.75, -0.2, 0.25, 0, 0x26221f), // straps
      boxAt(0.04, 0.5, 0.75, 0.2, 0.25, 0, 0x26221f),
    ]);
    g.rotation.y = Math.PI; // faces the traffic behind
    return g;
  },
};

// Splits `words` into at most `n` lines of similar length.
function wrap(words: string[], n: number): string[] {
  const target = words.join(' ').length / n;
  const out: string[] = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (cur && next.length > target * 1.15 && out.length < n - 1) {
      out.push(cur);
      cur = w;
    } else cur = next;
  }
  out.push(cur);
  return out;
}

// Plane facing the socket's -Z, as big a text as fits in up to three lines.
function stickerMesh(text: string, size: { w: number; h: number }, gilded = false): THREE.Object3D {
  const c = document.createElement('canvas');
  c.width = Math.max(512, Math.round(size.w * STICKER_PX_PER_M));
  c.height = Math.round((c.width * size.h) / size.w);
  const g = c.getContext('2d')!;
  const font = (px: number) => `italic 900 ${px}px "Nunito", "Segoe UI", system-ui, sans-serif`;
  g.font = font(100);
  let best = { px: 0, lines: [text] };
  for (let n = 1; n <= 3; n++) {
    const lines = wrap(text.split(' '), n);
    const widest = Math.max(...lines.map((l) => g.measureText(l).width));
    const px = Math.min((100 * c.width * 0.94) / widest, (c.height * 0.85) / n);
    if (px > best.px * 1.05) best = { px, lines };
  }
  const { px, lines } = best;
  g.font = font(px);
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';
  g.lineWidth = px * (gilded ? 0.26 : 0.18);
  g.strokeStyle = gilded ? '#7a1016' : '#26221f';
  g.fillStyle = '#fff4d6';
  lines.forEach((l, i) => {
    const y = c.height / 2 + (i - (lines.length - 1) / 2) * px;
    if (gilded) {
      const gold = g.createLinearGradient(0, y - px / 2, 0, y + px / 2);
      for (const [at, tone] of [[0.12, '#fff3b0'], [0.5, '#ffc83a'], [0.56, '#e98a1c'], [0.9, '#ffd866']] as const) gold.addColorStop(at, tone);
      g.fillStyle = gold;
    }
    g.strokeText(l, c.width / 2, y);
    g.fillText(l, c.width / 2, y);
  });
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  const plane = new THREE.Mesh(
    new THREE.PlaneGeometry(size.w, size.h),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.2, toneMapped: false }),
  );
  plane.rotation.y = Math.PI; // faces backwards
  return plane;
}

const ONE = { x: 1, y: 1, z: 1 };

// A loadout override, for the garage's try-on: a slot given here (an id, or null for empty) wins over the equipped
// one, a part level over the bought one. `build`: the car as so many days of the track have made it (buildLook.ts); until
// the key it wears what the track has put on it and nothing of the garage's.
export type Look = Partial<Record<Slot, string | null>> & { parts?: Partial<Record<PartId, number>>; build?: BuildState | null };
const worn = (slot: Slot, v: VehicleDef, look?: Look): CosmeticDef | undefined =>
  look && slot in look ? cosmetic(look[slot] ?? undefined) : equippedCosmetic(slot, v.id);
export const paintOf = (v: VehicleDef, look?: Look): string => worn('paint', v, look)?.color || factoryPaint(v);

const STOCK: PartLevels = { engine: 0, tyres: 0, body: 0 };
const BARE: Look = { paint: null, rim: null, front: null, mirror: null, sticker: null, roof: null, horn: null, face: null, parts: STOCK };
/** What a car on its way shows of the player's own things: none but the ram of its fifth day. */
const underway = (s: BuildState): Look => ({ ...BARE, front: s.done > BUILD_STEPS.indexOf('bumper') ? 'front_kocbasi' : null });
export const inBuild = (look?: Look): BuildState | null => (look?.build && look.build.done < BUILD_STEPS.length ? look.build : null);

// Vehicle model, paint and cosmetics (the equipped ones, or `look`'s) onto `model`; returns the mirror charm (null if none).
export function dressModel(model: CarModel, v: VehicleDef, look?: Look): THREE.Object3D | null {
  const file = v.model ?? DEFAULT_MODEL;
  const build = inBuild(look);
  if (build) look = underway(build);
  setVehicleModel(model, file);
  const s = v.model ? ONE : v.spec.scale;
  model.group.scale.set(s.x, s.y, s.z);
  model.paint.color.set(build?.color ?? paintOf(v, look));
  model.respray = !!worn('paint', v, look)?.color;
  setPaintDeco(model, worn('paint', v, look)?.deco ?? null, file);
  dressBuild(model, file, vehicleModelLoaded(file) ? build : null); // the sedan that stands in for it is no wreck

  const parts = { ...partLevels(v.id), ...look?.parts };
  setTyres(model, parts.tyres, worn('rim', v, look)?.id);
  model.ram = worn('front', v, look)?.id === 'front_kocbasi';
  setAttachment(model, 'kit', 'body', kitMesh(file, parts, model.ram));
  const ferry = build ? build.done > BUILD_STEPS.indexOf('extras') : worn('horn', v, look)?.id === 'horn_vapur';
  fitProps(model, file, !ferry ? null : worn('roof', v, look) || file === DEFAULT_MODEL ? HORN_BESIDE[file] : HORN_FREE);

  const mirror = worn('mirror', v, look);
  const charm = mirror ? MIRROR[mirror.id]() : null;
  setAttachment(model, 'mirror', 'mirror', charm);

  const sticker = worn('sticker', v, look);
  const size = STICKER[file] ?? STICKER[DEFAULT_MODEL];
  setAttachment(model, 'sticker', 'rear', sticker?.text ? stickerMesh(sticker.text, size, sticker.reward) : null);

  const roof = worn('roof', v, look);
  const roofItem = roof ? ROOF[roof.id]() : null;
  if (roof && roofItem) {
    const fit = ROOF_FIT[file];
    roofItem.scale.multiplyScalar(ROOF_SCALE[file] ?? 1);
    roofItem.position.z += (roof.reward ? fit?.round : undefined) ?? fit?.z ?? 0;
    if (roof.id === 'roof_carpet') roofItem.position.y += fit?.rails ?? 0;
    roofItem.userData.cosmetic = roof.id;
  }
  setAttachment(model, 'roof', 'roof', roofItem);
  return charm;
}

// The ram and the ferry horn. Their file is only fetched for whoever has them.
type HornAt = (typeof HORN_BESIDE)[string];
const HORN_FREE: HornAt = { y: 0, z: 0 };
function ferryHorn({ x = 0, y, z, tilt = 0, size = 1 }: HornAt): THREE.Mesh | null {
  const m = propMesh('ferry_horn');
  m?.position.set(x, y, z);
  m?.scale.setScalar(size);
  m?.rotation.set(tilt, 0, 0);
  return m;
}
function fitProps(model: CarModel, file: string, horn: HornAt | null) {
  setAttachment(model, 'front', 'body', model.ram ? ramMesh(file, model.stage) : null);
  setAttachment(model, 'ferry', 'roof', horn && ferryHorn(horn));
  model.ferry = !!horn;
  if ((!model.ram && !horn) || propsLoaded()) return;
  const { ram } = model;
  loadProps().then(() => model.want === file && model.ram === ram && model.ferry === !!horn && fitProps(model, file, horn), (err) => console.warn('build props', err));
}

export function createGarageLook(car: Car) {
  let vehicle: VehicleDef | null = null;
  let charm: THREE.Object3D | null = null;
  const prev = new THREE.Vector3();
  const local = new THREE.Vector3();
  const inv = new THREE.Quaternion();
  let swingX = 0, swingZ = 0, velX = 0, velZ = 0;
  let lean = 0;
  let roofItem: THREE.Object3D | undefined;
  let time = 0;

  const SLOTS: Slot[] = ['paint', 'rim', 'front', 'mirror', 'sticker', 'roof', 'horn'];
  const loadout = () => {
    const { id } = activeVehicle();
    const parts = activeParts();
    return [id, wonColor(id), ...SLOTS.map(equipped), ...PARTS.map((p) => parts[p])].join();
  };
  let dressed = '';

  function apply() {
    const v = activeVehicle();
    dressed = loadout();
    modelParams.paint = paintOf(v);
    if (v !== vehicle) {
      vehicle = v;
      car.setVehicle(v.spec); // also re-applies the paint
    } else car.applyParams();
    charm = dressModel(car.model, v, { parts: activeParts() });
    roofItem = car.model.body.getObjectByName('cosmetic-roof');
    cameraParams.vehicleScale = v.camScale;
  }

  // Visual only: leans into the turn by the angle that balances the cornering acceleration (speed × yaw rate).
  function updateLean(dt: number) {
    const body = car.model.body;
    if (!car.model.leans) {
      lean = 0;
      body.rotation.z = 0;
      return;
    }
    const lat = car.stats.vLong * car.body.angvel().y;
    const target = Math.max(-LEAN_MAX, Math.min(LEAN_MAX, -Math.atan(lat / 9.81)));
    lean += (target - lean) * (1 - Math.exp(-LEAN_RATE * dt));
    body.rotation.z = lean;
  }

  // Pendulum on the car's acceleration in its own frame: brake and it swings forward, turn and it swings out.
  function update(dt: number) {
    if (dt <= 0) return;
    updateLean(dt);
    if (!charm && !roofItem) return;
    const v = car.body.linvel();
    inv.copy(car.model.group.quaternion).invert();
    local.set(v.x, v.y, v.z).applyQuaternion(inv);
    const ax = (local.x - prev.x) / dt;
    const az = (local.z - prev.z) / dt;
    prev.copy(local);
    const h = Math.min(dt, 1 / 30);
    const clamp = (a: number) => Math.max(-SWING_MAX, Math.min(SWING_MAX, a));
    velZ += (-SWING_K * (swingZ - clamp(-ax * SWING_PER_ACCEL)) - SWING_D * velZ) * h;
    velX += (-SWING_K * (swingX - clamp(az * SWING_PER_ACCEL)) - SWING_D * velX) * h;
    swingZ += velZ * h;
    swingX += velX * h;
    charm?.rotation.set(swingX, 0, swingZ);
    if (roofItem?.visible) stirRoof(roofItem, roofItem.userData.cosmetic, (time += dt), swingX, swingZ);
  }

  apply();
  onEconomyChange(() => loadout() !== dressed && apply()); // money alone doesn't rebuild the car's look
  return { apply, update };
}
