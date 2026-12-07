import * as THREE from 'three';

// Chunky cartoon puffs: one Points draw call, a ring buffer that overwrites the oldest puff when full.
// Soft-edged discs with a lit top-left, so they read as cotton balls rather than fog.

const VERT = /* glsl */ `
attribute float aSize;
attribute float aAlpha;
attribute vec3 aColor;
uniform float uScale;
varying float vAlpha;
varying vec3 vColor;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = aSize * uScale / max(-mv.z, 0.1);
  vAlpha = aAlpha;
  vColor = aColor;
}`;

const FRAG = /* glsl */ `
varying float vAlpha;
varying vec3 vColor;
void main() {
  vec2 p = gl_PointCoord * 2.0 - 1.0;
  float r = dot(p, p);
  if (r > 1.0 || vAlpha < 0.003) discard;
  // Soft all the way out (no hard rim): big puffs over the car read as solid discs otherwise.
  float rim = pow(1.0 - r, 1.6);
  // gl_PointCoord.y runs downward: light from the top-left, a darker band at the bottom-right.
  float shade = 0.78 + 0.22 * smoothstep(0.6, -0.6, p.x * 0.6 + p.y * 0.8);
  gl_FragColor = vec4(vColor * shade, vAlpha * rim);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export type Puff = {
  x: number; y: number; z: number;
  vx: number; vy: number; vz: number;
  size0: number; size1: number; // m, start and end diameter
  life: number; // s
  alpha: number;
  color: THREE.Color;
};

export function createSmoke(scene: THREE.Scene, max: number) {
  const pos = new Float32Array(max * 3);
  const size = new Float32Array(max);
  const alpha = new Float32Array(max);
  const color = new Float32Array(max * 3);
  const vel = new Float32Array(max * 3);
  const age = new Float32Array(max).fill(1);
  const life = new Float32Array(max).fill(1);
  const s0 = new Float32Array(max);
  const s1 = new Float32Array(max);
  const a0 = new Float32Array(max);
  const geo = new THREE.BufferGeometry();
  const posAttr = new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage);
  const sizeAttr = new THREE.BufferAttribute(size, 1).setUsage(THREE.DynamicDrawUsage);
  const alphaAttr = new THREE.BufferAttribute(alpha, 1).setUsage(THREE.DynamicDrawUsage);
  const colorAttr = new THREE.BufferAttribute(color, 3).setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('position', posAttr);
  geo.setAttribute('aSize', sizeAttr);
  geo.setAttribute('aAlpha', alphaAttr);
  geo.setAttribute('aColor', colorAttr);
  const mat = new THREE.ShaderMaterial({
    vertexShader: VERT,
    fragmentShader: FRAG,
    uniforms: { uScale: { value: 1 } },
    transparent: true,
    depthWrite: false,
  });
  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  points.renderOrder = 2;
  scene.add(points);
  let next = 0;
  let alive = 0;
  const buf = new THREE.Vector2();

  function emit(p: Puff) {
    const i = next;
    next = (next + 1) % max;
    pos[i * 3] = p.x;
    pos[i * 3 + 1] = p.y;
    pos[i * 3 + 2] = p.z;
    vel[i * 3] = p.vx;
    vel[i * 3 + 1] = p.vy;
    vel[i * 3 + 2] = p.vz;
    color[i * 3] = p.color.r;
    color[i * 3 + 1] = p.color.g;
    color[i * 3 + 2] = p.color.b;
    age[i] = 0;
    life[i] = p.life;
    s0[i] = p.size0;
    s1[i] = p.size1;
    a0[i] = p.alpha;
    alive = max;
  }

  function update(dt: number, camera: THREE.PerspectiveCamera, renderer: THREE.WebGLRenderer) {
    if (alive === 0) return;
    renderer.getDrawingBufferSize(buf);
    mat.uniforms.uScale.value = buf.y * 0.5 * camera.projectionMatrix.elements[5];
    // Air drag slows the puffs quickly; they keep rising a little.
    const drag = Math.exp(-2.2 * dt);
    let live = 0;
    for (let i = 0; i < max; i++) {
      if (age[i] >= life[i]) {
        alpha[i] = 0;
        continue;
      }
      live++;
      age[i] += dt;
      const t = Math.min(age[i] / life[i], 1);
      vel[i * 3] *= drag;
      vel[i * 3 + 1] = vel[i * 3 + 1] * drag + 0.35 * dt;
      vel[i * 3 + 2] *= drag;
      pos[i * 3] += vel[i * 3] * dt;
      pos[i * 3 + 1] += vel[i * 3 + 1] * dt;
      pos[i * 3 + 2] += vel[i * 3 + 2] * dt;
      // Pops up to size fast, then grows slowly; fades over the back half.
      const grow = 1 - (1 - t) * (1 - t) * (1 - t);
      size[i] = s0[i] + (s1[i] - s0[i]) * grow;
      alpha[i] = a0[i] * Math.min(t * 8, 1) * (t < 0.4 ? 1 : 1 - (t - 0.4) / 0.6);
    }
    alive = live;
    posAttr.needsUpdate = sizeAttr.needsUpdate = alphaAttr.needsUpdate = colorAttr.needsUpdate = true;
  }

  function clear() {
    age.fill(1);
    life.fill(1);
    alpha.fill(0);
    alphaAttr.needsUpdate = true;
    alive = 0;
  }

  return { emit, update, clear };
}
