// A soft dark patch under the player's vehicle, for the road on Ultra Performance: no sun shadow is drawn there.
import * as THREE from 'three';

// As wide as the car it reaches out from under it dark, and is gone half a metre on.
const SIZE = 64;
function patch(): THREE.DataTexture {
  const px = new Uint8Array(SIZE * SIZE * 4);
  for (let i = 0; i < SIZE * SIZE; i++) {
    const [x, y] = [i % SIZE, Math.floor(i / SIZE)].map((p) => Math.abs(((p + 0.5) / SIZE) * 2 - 1));
    px[i * 4 + 3] = 235 * (1 - THREE.MathUtils.smoothstep(Math.cbrt(x ** 3 + y ** 3), 0.5, 0.97));
  }
  const t = new THREE.DataTexture(px, SIZE, SIZE);
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}

const LIFT = 0.03; // m off the road
const past = (width: number) => 0.2 + width * 0.18; // m, wider than the car on every side: its rim is transparent
const FADE = 0.06; // m of the wheels' last travel: they only hang that low in the air, and the patch must not fly along
const NARROW = 1.9; // m: under less, light gets in from both sides
type Shaded = {
  group: THREE.Group;
  body: THREE.Object3D; // raised by the springs' sag, the wheels with it
  wheels: { pivot: THREE.Object3D }[]; // FL FR RL RR; a two-wheeler's stand in for four as well
  dims: { bounds: THREE.Box3 };
};

/** Lies on the road under this car, whatever the body on its springs does: the wheels' hubs say where the road is. */
export function addRoadBlob(car: Shaded, hub: { rest: number; lowest: number; track: number; base: number }) {
  const material = new THREE.MeshBasicMaterial({ map: patch(), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
  const blob = new THREE.Mesh(new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), material);
  blob.name = 'road-blob';
  blob.frustumCulled = false; // placed as it is drawn
  blob.onBeforeRender = () => {
    const [fl, fr, rl, rr] = car.wheels.map(({ pivot }) => pivot.position);
    const [front, rear, left, right] = [(fl.y + fr.y) / 2, (rl.y + rr.y) / 2, (fl.y + rl.y) / 2, (fr.y + rr.y) / 2];
    const mean = (front + rear) / 2;
    const { min, max } = car.dims.bounds;
    const width = max.x - min.x;
    const rim = past(width) * 2;
    blob.position.set((min.x + max.x) / 2, car.body.position.y + mean - hub.rest + LIFT, (min.z + max.z) / 2);
    blob.rotation.set(Math.atan2(rear - front, hub.base), 0, Math.atan2(left - right, hub.track));
    blob.scale.set(width + rim, 1, max.z - min.z + rim);
    blob.updateMatrix();
    blob.matrixWorld.multiplyMatrices(car.group.matrixWorld, blob.matrix);
    material.opacity = THREE.MathUtils.clamp((mean - hub.lowest) / FADE, 0, 1) * Math.min(1, width / NARROW);
  };
  car.group.add(blob);
}
