// Puts the garage loadout on the player's car: active vehicle (physics + placeholder scale/tint) and the cosmetic
// meshes, rebuilt whenever the save changes. Mirror charms swing with the car.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Car } from '../car';
import { ATTACH, modelParams, setAttachment } from '../carModel';
import { onEconomyChange } from './economy';
import { activeVehicle, type VehicleDef } from './vehicles';
import { equippedCosmetic } from './cosmetics';

const SWING_K = 60; // spring
const SWING_D = 3.5; // damping
const SWING_PER_ACCEL = 0.035; // rad per m/s² of lateral/longitudinal acceleration
const SWING_MAX = 0.9; // rad
const STICKER = { w: 1.3, h: 0.17, px: 1024 };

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

function stickerMesh(text: string): THREE.Object3D {
  const c = document.createElement('canvas');
  c.width = STICKER.px;
  c.height = Math.round((STICKER.px * STICKER.h) / STICKER.w);
  const g = c.getContext('2d')!;
  let px = c.height * 0.8;
  const font = () => `italic 900 ${px}px "Nunito", "Segoe UI", system-ui, sans-serif`;
  g.font = font();
  while (g.measureText(text).width > c.width * 0.96 && px > 10) {
    px -= 2;
    g.font = font();
  }
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';
  g.lineWidth = px * 0.18;
  g.strokeStyle = '#26221f';
  g.strokeText(text, c.width / 2, c.height / 2);
  g.fillStyle = '#fff4d6';
  g.fillText(text, c.width / 2, c.height / 2);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  const plane = new THREE.Mesh(
    new THREE.PlaneGeometry(STICKER.w, STICKER.h),
    new THREE.MeshBasicMaterial({ map: tex, transparent: true, alphaTest: 0.2, toneMapped: false }),
  );
  plane.rotation.y = Math.PI; // faces backwards
  const holder = new THREE.Group();
  holder.position.copy(ATTACH.rear.pos);
  holder.rotation.x = ATTACH.rear.tilt;
  holder.add(plane);
  return holder;
}

export function createGarageLook(car: Car) {
  let vehicle: VehicleDef | null = null;
  let charm: THREE.Object3D | null = null;
  const prev = new THREE.Vector3();
  const local = new THREE.Vector3();
  const inv = new THREE.Quaternion();
  let swingX = 0, swingZ = 0, velX = 0, velZ = 0;

  function apply() {
    const v = activeVehicle();
    modelParams.paint = equippedCosmetic('paint')?.color || v.paint;
    if (v !== vehicle) {
      vehicle = v;
      car.setVehicle(v.spec); // also re-applies the paint
    } else car.applyParams();

    const mirror = equippedCosmetic('mirror');
    charm = mirror ? MIRROR[mirror.id]() : null;
    if (charm) charm.position.copy(ATTACH.mirror);
    setAttachment(car.model, 'mirror', charm);

    const sticker = equippedCosmetic('sticker');
    setAttachment(car.model, 'sticker', sticker?.text ? stickerMesh(sticker.text) : null);

    const roof = equippedCosmetic('roof');
    const roofObj = roof ? ROOF[roof.id]() : null;
    roofObj?.position.copy(ATTACH.roof);
    setAttachment(car.model, 'roof', roofObj);
  }

  // Pendulum on the car's acceleration in its own frame: brake and it swings forward, turn and it swings out.
  function update(dt: number) {
    if (!charm || dt <= 0) return;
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
    charm.rotation.set(swingX, 0, swingZ);
  }

  apply();
  onEconomyChange(apply);
  return { apply, update };
}
