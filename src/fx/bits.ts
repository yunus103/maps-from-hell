import * as THREE from 'three';

// Small flying boxes for sparks, debris, coins, confetti and food: one instanced, unlit draw call.
// Colours above 1 are allowed (instance colours are float), so sparks and coins push into the bloom.

export type Bit = {
  x: number; y: number; z: number;
  vx: number; vy: number; vz: number;
  sx: number; sy: number; sz: number; // m
  life: number; // s
  color: THREE.Color;
  gravity?: number; // m/s², default 14 (a touch above real: reads snappier)
  drag?: number; // 1/s
  bounce?: number; // 0..1 of vy kept off the ground; 0 = sticks
  spin?: number; // rad/s
  streak?: boolean; // stretch along the velocity instead of tumbling (sparks)
};

const GROUND_GAP = 0.02;

export function createBits(scene: THREE.Scene, max: number) {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial(), max);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.setColorAt(0, new THREE.Color());
  mesh.frustumCulled = false;
  mesh.visible = false;
  scene.add(mesh);
  const p = new Float32Array(max * 3);
  const v = new Float32Array(max * 3);
  const sc = new Float32Array(max * 3);
  const age = new Float32Array(max).fill(1);
  const life = new Float32Array(max).fill(1);
  const grav = new Float32Array(max);
  const drag = new Float32Array(max);
  const bounce = new Float32Array(max);
  const spin = new Float32Array(max);
  const ground = new Float32Array(max);
  const streak = new Uint8Array(max);
  const quats = Array.from({ length: max }, () => new THREE.Quaternion());
  const axes = Array.from({ length: max }, () => new THREE.Vector3());
  const m = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const s = new THREE.Vector3();
  const at = new THREE.Vector3();
  const dir = new THREE.Vector3();
  const Z = new THREE.Vector3(0, 0, 1);
  const zero = new THREE.Matrix4().makeScale(0, 0, 0);
  for (let i = 0; i < max; i++) mesh.setMatrixAt(i, zero);
  let next = 0;
  let alive = 0;

  // groundY: height the bit lands on (the spawn surface).
  function emit(b: Bit, groundY: number) {
    const i = next;
    next = (next + 1) % max;
    p.set([b.x, b.y, b.z], i * 3);
    v.set([b.vx, b.vy, b.vz], i * 3);
    sc.set([b.sx, b.sy, b.sz], i * 3);
    age[i] = 0;
    life[i] = b.life;
    grav[i] = b.gravity ?? 14;
    drag[i] = b.drag ?? 0.4;
    bounce[i] = b.bounce ?? 0.35;
    spin[i] = b.spin ?? 8;
    streak[i] = b.streak ? 1 : 0;
    ground[i] = groundY + GROUND_GAP;
    quats[i].setFromAxisAngle(axes[i].randomDirection(), Math.random() * Math.PI);
    mesh.setColorAt(i, b.color);
    mesh.instanceColor!.needsUpdate = true;
    alive = max;
    mesh.visible = true;
  }

  function update(dt: number) {
    if (alive === 0) return;
    let live = 0;
    for (let i = 0; i < max; i++) {
      if (age[i] >= life[i]) {
        mesh.setMatrixAt(i, zero);
        continue;
      }
      live++;
      age[i] += dt;
      const k = Math.exp(-drag[i] * dt);
      const o = i * 3;
      v[o] *= k;
      v[o + 1] = v[o + 1] * k - grav[i] * dt;
      v[o + 2] *= k;
      p[o] += v[o] * dt;
      p[o + 1] += v[o + 1] * dt;
      p[o + 2] += v[o + 2] * dt;
      let resting = false;
      if (p[o + 1] < ground[i]) {
        p[o + 1] = ground[i];
        v[o + 1] = -v[o + 1] * bounce[i];
        v[o] *= 0.55;
        v[o + 2] *= 0.55;
        resting = Math.abs(v[o + 1]) < 0.4;
        if (resting) v[o + 1] = 0;
      }
      // Shrink away over the last 30 % of life.
      const left = life[i] - age[i];
      const fade = Math.min(1, left / (life[i] * 0.3));
      if (streak[i]) {
        dir.set(v[o], v[o + 1], v[o + 2]);
        const speed = dir.length();
        q.setFromUnitVectors(Z, speed > 1e-3 ? dir.divideScalar(speed) : Z);
        s.set(sc[o] * fade, sc[o + 1] * fade, sc[o + 2] * (0.3 + speed * 0.04) * fade);
      } else {
        if (!resting) quats[i].multiply(q.setFromAxisAngle(axes[i], spin[i] * dt));
        q.copy(quats[i]);
        s.set(sc[o] * fade, sc[o + 1] * fade, sc[o + 2] * fade);
      }
      mesh.setMatrixAt(i, m.compose(at.set(p[o], p[o + 1], p[o + 2]), q, s));
    }
    alive = live;
    mesh.instanceMatrix.needsUpdate = true;
    if (live === 0) mesh.visible = false;
  }

  function clear() {
    age.fill(1);
    life.fill(1);
    alive = 0;
    mesh.visible = false;
  }

  return { emit, update, clear };
}
