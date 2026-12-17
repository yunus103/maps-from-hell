import * as THREE from 'three';
import type { Damage } from './types';
import type { CarModel } from '../carModel';

const DAMAGE_MIN_IMPACT = 6; // m/s Δv; drift wall taps (2–5) are free
const DAMAGE_PER_MS = 1.6; // health points per m/s above the threshold
const DAMAGE_COOLDOWN = 0.25; // s
const POOL = 24;
// Puffs start this far above the hood (inside the body they stayed hidden); a moto smokes from its engine, at this
// fraction of its height.
const SMOKE_ABOVE_HOOD = 0.3; // m
const MOTO_ENGINE_Y = 0.4;
const SMOKE_LIGHT_BELOW = 50; // health
const SMOKE_DARK_BELOW = 25;
const PUFF_INTERVAL_LIGHT = 0.2; // s
const PUFF_INTERVAL_DARK = 0.08;
const PUFF_LIFE = 1.2; // s
const PUFF_RISE = 1.1; // m/s
const PUFF_DRIFT = 2.5; // m/s backwards along the car, so the plume trails instead of standing in the view
const PUFF_SIZE_START = 0.4; // m
const PUFF_SIZE_END = 2;
const PUFF_OPACITY = 0.45;
// Puffs fade out as they near the camera (the chase cam sits right in the trail).
const CAM_FADE_NEAR = 3; // m: invisible
const CAM_FADE_FAR = 7; // m: full opacity
const HIT_BURST = 8; // puffs on a damaging hit
const COLOR_LIGHT = 0xe6e3de;
const COLOR_DARK = 0x3d3936;
const COLOR_DUST = 0xa59d92;
// Visual-only popped hood (no physics): a paint panel over the model's measured hood (carModel dims), hinged at the
// windscreen, lifting more as health drops. Built 1 m square, scaled to the hood. Motos have none.
const HOOD_SIZE = { w: 1, h: 0.04, d: 1 };
const HOOD_WIDTH = 0.85; // × body width
const HOOD_POP_BELOW = 50; // health
const HOOD_ANGLE_MIN = 0.2; // rad at HOOD_POP_BELOW
const HOOD_ANGLE_MAX = 0.55; // rad at 0 health
const SOOT_BELOW = 25;

interface Puff {
  sprite: THREE.Sprite;
  mat: THREE.SpriteMaterial;
  age: number;
  vx: number;
  vy: number;
  vz: number;
  alpha: number; // life-based opacity; camera fade applied per frame on top
}

function softDot(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.5, 'rgba(255,255,255,0.5)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

// The smoke stain rides on the raised hood.
function makeSoot(w: number, d: number): THREE.Mesh {
  return new THREE.Mesh(
    new THREE.PlaneGeometry(w, d),
    new THREE.MeshBasicMaterial({ color: 0x141210, transparent: true, opacity: 0.65, depthWrite: false }),
  );
}

function makeHood(paint: THREE.MeshStandardMaterial): { pivot: THREE.Group; soot: THREE.Mesh } {
  const geo = new THREE.BoxGeometry(HOOD_SIZE.w, HOOD_SIZE.h, HOOD_SIZE.d).translate(0, HOOD_SIZE.h / 2, HOOD_SIZE.d / 2);
  const n = geo.attributes.position.count;
  geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).fill(0.85), 3));
  // The plain damage proxy has no atlas UVs. Share the live paint colour only.
  const panel = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: paint.roughness });
  panel.color = paint.color;
  const hood = new THREE.Mesh(geo, panel);
  hood.castShadow = true;
  const soot = makeSoot(HOOD_SIZE.w * 0.8, HOOD_SIZE.d * 0.7);
  soot.rotation.x = -Math.PI / 2;
  soot.position.set(0, HOOD_SIZE.h + 0.005, HOOD_SIZE.d * 0.55);
  hood.add(soot);
  const pivot = new THREE.Group();
  pivot.add(hood);
  pivot.visible = false;
  return { pivot, soot };
}

export function createDamage(scene: THREE.Scene, model: CarModel): Damage {
  const car = model.group;
  const hoodPart = makeHood(model.paint);
  model.body.add(hoodPart.pivot);
  const tex = softDot();
  const puffs: Puff[] = [];
  for (let i = 0; i < POOL; i++) {
    const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0 });
    const sprite = new THREE.Sprite(mat);
    sprite.visible = false;
    sprite.renderOrder = 2;
    const puff: Puff = { sprite, mat, age: PUFF_LIFE, vx: 0, vy: 0, vz: 0, alpha: 0 };
    sprite.onBeforeRender = (_r, _s, camera) => {
      const d = camera.position.distanceTo(sprite.position);
      mat.opacity = puff.alpha * THREE.MathUtils.smoothstep(d, CAM_FADE_NEAR, CAM_FADE_FAR);
    };
    scene.add(sprite);
    puffs.push(puff);
  }
  let next = 0;
  let cooldown = 0;
  let emitTimer = 0;
  const hood = new THREE.Vector3();
  const back = new THREE.Vector3();
  // Re-read every time: the vehicle (and so its hood) can change between calls.
  function showHood(health: number) {
    const h = model.dims.hood;
    const popped = !!h && health < HOOD_POP_BELOW;
    const part = hoodPart.pivot;
    part.visible = popped;
    hoodPart.soot.visible = popped && health < SOOT_BELOW;
    if (!h || !popped) return;
    const { bounds } = model.dims;
    part.position.set(0, h.y, h.z0);
    part.children[0].scale.set((bounds.max.x - bounds.min.x) * HOOD_WIDTH, 1, h.z1 - h.z0);
    const k = 1 - Math.max(0, health) / HOOD_POP_BELOW;
    part.rotation.x = -(HOOD_ANGLE_MIN + (HOOD_ANGLE_MAX - HOOD_ANGLE_MIN) * k);
  }

  function smokeAt(out: THREE.Vector3) {
    const h = model.dims.hood;
    if (h) return out.set(0, h.y + SMOKE_ABOVE_HOOD, (h.z0 + h.z1) / 2);
    return out.set(0, model.dims.bounds.max.y * MOTO_ENGINE_Y, 0);
  }

  function emit(color: number, spread: number) {
    const p = puffs[next];
    next = (next + 1) % POOL;
    car.localToWorld(smokeAt(hood));
    p.sprite.position.copy(hood);
    p.mat.color.setHex(color);
    p.age = 0;
    back.set(0, 0, -PUFF_DRIFT).applyQuaternion(car.quaternion);
    p.vx = back.x + (Math.random() - 0.5) * spread;
    p.vy = PUFF_RISE * (0.8 + Math.random() * 0.4);
    p.vz = back.z + (Math.random() - 0.5) * spread;
    p.sprite.visible = true;
  }

  function update(dt: number, impact: number, health: number): number {
    cooldown -= dt;
    let lost = 0;
    if (impact >= DAMAGE_MIN_IMPACT && cooldown <= 0) {
      lost = (impact - DAMAGE_MIN_IMPACT) * DAMAGE_PER_MS;
      cooldown = DAMAGE_COOLDOWN;
      for (let i = 0; i < HIT_BURST; i++) emit(COLOR_DUST, 3);
    }

    const h = health - lost;
    showHood(h);
    if (h < SMOKE_LIGHT_BELOW) {
      const dark = h < SMOKE_DARK_BELOW;
      emitTimer -= dt;
      if (emitTimer <= 0) {
        emitTimer = dark ? PUFF_INTERVAL_DARK : PUFF_INTERVAL_LIGHT;
        emit(dark ? COLOR_DARK : COLOR_LIGHT, 0.6);
      }
    }

    for (const p of puffs) {
      if (!p.sprite.visible) continue;
      p.age += dt;
      if (p.age >= PUFF_LIFE) {
        p.sprite.visible = false;
        continue;
      }
      const k = p.age / PUFF_LIFE;
      p.sprite.position.x += p.vx * dt;
      p.sprite.position.y += p.vy * dt;
      p.sprite.position.z += p.vz * dt;
      p.sprite.scale.setScalar(PUFF_SIZE_START + (PUFF_SIZE_END - PUFF_SIZE_START) * k);
      p.alpha = PUFF_OPACITY * (1 - k * k); // stays dense for most of its life
    }
    return lost;
  }

  function reset() {
    cooldown = 0;
    showHood(100);
    emitTimer = 0;
    for (const p of puffs) {
      p.age = PUFF_LIFE;
      p.sprite.visible = false;
    }
  }

  return { update, reset };
}
