import * as THREE from 'three';
import { worldMaterial } from './palette';
import { MOBILE, QUALITY } from './quality';
import { setLampPools } from './world/lampPools';

const DEG = Math.PI / 180;
const SHADOW_EXTENT = 35;
// The shadow box sits ahead of the car, where the chase camera looks: same reach forward as a centred 45 m
// box, but ~40% less area (and fewer world tiles drawn into the shadow map).
const SHADOW_AHEAD = 15;
const SHADOW_MAP_SIZE = QUALITY.shadowMapSize;
const SUN_DISTANCE = 60; // shadow camera distance from its focus
const SKY_RADIUS = 900; // inside the camera's far plane

const LAMP_COLOR = 0xffd59a;
const LAMP_RANGE = 30;
const LAMP_CONE = 1.15; // radians: lights the road and sidewalks, not the upper floors
// Forward shading pays per light in every shader, so only the lamps nearest the car get a real light; the
// pool size never changes (no shader recompiles). Every lens still glows through the world material.
const LAMP_POOL = QUALITY.lampLights;
const LAMP_REFRESH_MS = 500;
// Car lens brightness (unlit materials; > 1 blooms): base + glow × per-glow, tail lights × brake while braking.
const HEAD_PER_GLOW = 0.5;
const TAIL_PER_GLOW = 0.35;
const BRAKE_MUL = 1.9;
// boost: × lightParams.headlights; at the preset value alone the pool vanished next to the street lamps.
const HEADLIGHT = { color: 0xfff2d8, range: 50, angle: 0.62, penumbra: 0.45, y: 0.8, z: 2.3, aim: 12, boost: 2.5 };
// Soft light above the car so it never turns into a black hole at night (a game cheat, not a real light). Straight
// overhead, not behind: from behind it put a specular hot spot on the paint right where the chase camera looks.
const CAR_FILL = { color: 0xdfe6ff, range: 10, y: 4.5, z: 0.5 };
// Phones: an additive light cone painted on the road instead of the spot light.
const CONE = { near: 2.4, far: 17, nearW: 2.2, farW: 9, y: 0.06, opacity: 0.55 };

const DAY = {
  // Istanbul summer afternoon: warm white sun, near-neutral shadows with a warm ground bounce,
  // clear blue overhead fading into a dusty beige haze at the horizon.
  sunElevation: 35, // degrees
  sunAzimuth: 225, // degrees, 0 = +Z
  sunColor: 0xfff1d8,
  sunIntensity: 2.5,
  skyTop: 0x5f9cd4,
  skyHorizon: 0xe6dcc8,
  hemiSky: 0xcddff0,
  hemiGround: 0x9c8466,
  hemiIntensity: 1.1,
  fogNear: 60,
  fogFar: 280,
  glow: 0, // lit windows and lamp lenses
  lampIntensity: 0, // street-lamp lights
  headlights: 0,
  carFill: 0,
};

export const PRESETS: Record<string, typeof DAY> = {
  day: DAY,
  // Low orange sun raking the streets against cool blue shade, so the warm light reads instead of
  // turning the whole frame orange.
  sunset: {
    sunElevation: 8,
    sunAzimuth: 250,
    sunColor: 0xffb877,
    sunIntensity: 2.7,
    skyTop: 0x4a76b0,
    skyHorizon: 0xf0bf96,
    hemiSky: 0xa9b8d2,
    hemiGround: 0x6a5242,
    hemiIntensity: 1.0,
    fogNear: 70,
    fogFar: 340,
    glow: 1.2,
    lampIntensity: 40,
    headlights: 30,
    carFill: 1.5,
  },
  // Blue moonlit night against warm lamps and windows: the cool/warm contrast carries the scene.
  night: {
    sunElevation: 45,
    sunAzimuth: 140,
    sunColor: 0x8fa8d8,
    sunIntensity: 0.5,
    skyTop: 0x0b1628,
    skyHorizon: 0x24304a,
    hemiSky: 0x3d5584,
    hemiGround: 0x2a2520,
    hemiIntensity: 0.8,
    fogNear: 40,
    fogFar: 240,
    glow: 3,
    lampIntensity: 150,
    headlights: 150,
    carFill: 8,
  },
};

export const lightParams = { ...DAY };

// Shift clock (0 = 09:00, 1 = 19:00) to lighting: day through the afternoon, evening in the last ~45 %.
const TIME_KEYS: { t: number; p: typeof DAY }[] = [
  { t: 0, p: DAY },
  { t: 0.55, p: DAY },
  { t: 0.8, p: PRESETS.sunset },
  { t: 1, p: PRESETS.night },
];
const COLOR_KEYS = ['sunColor', 'skyTop', 'skyHorizon', 'hemiSky', 'hemiGround'] as const;
const colorA = new THREE.Color();
const colorB = new THREE.Color();

const skyMaterial = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  fog: false,
  uniforms: {
    top: { value: new THREE.Color() },
    horizon: { value: new THREE.Color() },
    sunColor: { value: new THREE.Color() },
    sunDir: { value: new THREE.Vector3() },
  },
  vertexShader: /* glsl */ `
    varying vec3 vDir;
    void main() {
      vDir = position;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
  fragmentShader: /* glsl */ `
    uniform vec3 top, horizon, sunColor, sunDir;
    varying vec3 vDir;
    void main() {
      vec3 d = normalize(vDir);
      // Haze hugs the horizon, then clears quickly overhead.
      vec3 c = mix(horizon, top, smoothstep(0.0, 0.45, d.y));
      float s = max(dot(d, sunDir), 0.0);
      c += sunColor * (smoothstep(0.9994, 0.9997, s) * 2.0 + pow(s, 24.0) * 0.25);
      gl_FragColor = vec4(c, 1.0);
      #include <colorspace_fragment>
    }`,
});

// `lamps` are street-lamp lens positions; `car` carries the headlight.
// A trapezoid on the road ahead of the car with a soft texture: bright near the bumper, fading out and sideways.
function headlightCone(): THREE.Mesh {
  const c = document.createElement('canvas');
  c.width = 64;
  c.height = 128;
  const g = c.getContext('2d')!;
  const along = g.createLinearGradient(0, 128, 0, 0);
  along.addColorStop(0, 'rgba(255,240,210,1)');
  along.addColorStop(1, 'rgba(255,240,210,0)');
  g.fillStyle = along;
  g.fillRect(0, 0, 64, 128);
  // Fade the sides with a horizontal mask.
  g.globalCompositeOperation = 'destination-in';
  const across = g.createLinearGradient(0, 0, 64, 0);
  across.addColorStop(0, 'rgba(0,0,0,0)');
  across.addColorStop(0.5, 'rgba(0,0,0,1)');
  across.addColorStop(1, 'rgba(0,0,0,0)');
  g.fillStyle = across;
  g.fillRect(0, 0, 64, 128);
  const tex = new THREE.CanvasTexture(c);
  const { near, far, nearW, farW, y } = CONE;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([
    -nearW / 2, y, near, nearW / 2, y, near, farW / 2, y, far, -farW / 2, y, far,
  ], 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1], 2));
  geo.setIndex([0, 2, 1, 0, 3, 2]);
  const mat = new THREE.MeshBasicMaterial({
    map: tex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0, toneMapped: false,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = 1;
  mesh.visible = false;
  return mesh;
}

export function createLighting(scene: THREE.Scene, lamps: THREE.Vector3[], car: THREE.Object3D) {
  const sky = new THREE.Mesh(new THREE.SphereGeometry(SKY_RADIUS, 32, 16), skyMaterial);
  sky.frustumCulled = false;
  sky.renderOrder = -1;
  scene.add(sky);
  scene.fog = new THREE.Fog(0xffffff);

  const hemi = new THREE.HemisphereLight();
  const sun = new THREE.DirectionalLight();
  sun.castShadow = true;
  sun.shadow.mapSize.set(SHADOW_MAP_SIZE, SHADOW_MAP_SIZE);
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.03;
  Object.assign(sun.shadow.camera, {
    left: -SHADOW_EXTENT,
    right: SHADOW_EXTENT,
    top: SHADOW_EXTENT,
    bottom: -SHADOW_EXTENT,
    near: 1,
    far: SUN_DISTANCE + SHADOW_EXTENT * 2,
  });
  scene.add(hemi, sun, sun.target);

  // Lights exist in every preset (intensity 0 by day) so switching never changes the light count,
  // which would recompile every shader.
  const lampLights = lamps.slice(0, LAMP_POOL).map(() => {
    const l = new THREE.SpotLight(LAMP_COLOR, 0, LAMP_RANGE, LAMP_CONE, 0.8, 1.6);
    scene.add(l, l.target);
    return l;
  });
  const byDistance = lamps.map((_, i) => i);
  const lampD = new Float32Array(lamps.length);
  let lampRefresh = -Infinity;
  function assignLamps(target: THREE.Vector3) {
    lamps.forEach((p, i) => (lampD[i] = (p.x - target.x) ** 2 + (p.z - target.z) ** 2));
    byDistance.sort((a, b) => lampD[a] - lampD[b]);
    lampLights.forEach((l, k) => {
      const p = lamps[byDistance[k]];
      l.position.copy(p).setY(p.y - 0.1);
      l.target.position.copy(p).setY(0);
    });
  }
  assignLamps(new THREE.Vector3());
  // Phones skip the headlight spot: another per-pixel light for a cone the glowing lenses already suggest.
  const h = HEADLIGHT;
  const headlight = MOBILE ? null : new THREE.SpotLight(h.color, 0, h.range, h.angle, h.penumbra, 1);
  if (headlight) {
    headlight.position.set(0, h.y, h.z);
    headlight.target.position.set(0, 0, h.aim);
    car.add(headlight, headlight.target);
  }
  const cone = MOBILE ? headlightCone() : null;
  if (cone) car.add(cone);

  // The GLB car's lens materials ('head', 'tail'); the code-built fallback has none, so this stays empty there.
  const lensMats: { mat: THREE.MeshBasicMaterial; base: THREE.Color; tail: boolean }[] = [];
  function collectLenses() {
    if (lensMats.length) return;
    const seen = new Set<THREE.Material>();
    car.traverse((o) => {
      if (!(o instanceof THREE.Mesh) || !(o.material instanceof THREE.MeshBasicMaterial) || seen.has(o.material)) return;
      const name = o.material.name;
      if (name !== 'head' && name !== 'tail') return;
      seen.add(o.material);
      lensMats.push({ mat: o.material, base: o.material.color.clone(), tail: name === 'tail' });
    });
  }
  let braking = false;
  function applyLenses() {
    collectLenses();
    const glow = lightParams.glow;
    for (const l of lensMats) {
      const k = l.tail ? (1 + glow * TAIL_PER_GLOW) * (braking ? BRAKE_MUL : 1) : 1 + glow * HEAD_PER_GLOW;
      l.mat.color.copy(l.base).multiplyScalar(k);
    }
  }
  const fill = new THREE.PointLight(CAR_FILL.color, 0, CAR_FILL.range, 2);
  fill.position.set(0, CAR_FILL.y, CAR_FILL.z);
  car.add(fill);

  const sunDir = new THREE.Vector3();
  const sunRotation = new THREE.Matrix4();
  const sunRotationInv = new THREE.Matrix4();
  const shadowTexel = (SHADOW_EXTENT * 2) / SHADOW_MAP_SIZE;
  const focus = new THREE.Vector3();
  const ahead = new THREE.Vector3();

  function apply() {
    const p = lightParams;
    const el = p.sunElevation * DEG;
    const az = p.sunAzimuth * DEG;
    sunDir.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el));
    sunRotation.lookAt(sunDir, new THREE.Vector3(), new THREE.Vector3(0, 1, 0));
    sunRotationInv.copy(sunRotation).transpose();

    sun.color.set(p.sunColor);
    sun.intensity = p.sunIntensity;
    hemi.color.set(p.hemiSky);
    hemi.groundColor.set(p.hemiGround);
    hemi.intensity = p.hemiIntensity;

    const u = skyMaterial.uniforms;
    u.top.value.set(p.skyTop);
    u.horizon.value.set(p.skyHorizon);
    u.sunColor.value.set(p.sunColor);
    u.sunDir.value.copy(sunDir);

    const fog = scene.fog as THREE.Fog;
    fog.color.set(p.skyHorizon);
    fog.near = p.fogNear;
    fog.far = p.fogFar;

    worldMaterial.emissiveIntensity = p.glow;
    setLampPools(Math.min(p.glow / 3, 1));
    for (const l of lampLights) l.intensity = p.lampIntensity;
    if (headlight) headlight.intensity = p.headlights * h.boost;
    if (cone) {
      (cone.material as THREE.MeshBasicMaterial).opacity = CONE.opacity * Math.min(p.glow / 3, 1);
      cone.visible = p.glow > 0.05;
    }
    fill.intensity = p.carFill;
    applyLenses();
  }

  function setPreset(name: string) {
    Object.assign(lightParams, PRESETS[name]);
    apply();
  }

  // Blends between the time-of-day keyframes; cheap enough to call every frame.
  function setTimeOfDay(t01: number) {
    const t = Math.min(Math.max(t01, 0), 1);
    let k = 0;
    while (k < TIME_KEYS.length - 2 && t > TIME_KEYS[k + 1].t) k++;
    const [a, b] = [TIME_KEYS[k], TIME_KEYS[k + 1]];
    const f = (t - a.t) / (b.t - a.t);
    const out = lightParams as Record<string, number>;
    for (const key of Object.keys(a.p) as (keyof typeof DAY)[]) out[key] = a.p[key] + (b.p[key] - a.p[key]) * f;
    for (const key of COLOR_KEYS) out[key] = colorA.lerpColors(colorA.set(a.p[key]), colorB.set(b.p[key]), f).getHex();
    apply();
  }

  // The shadow box follows the target in whole shadow-map texels; sub-texel moves make shadow edges crawl.
  function follow(target: THREE.Vector3, camera: THREE.Camera) {
    const now = performance.now();
    if (now - lampRefresh > LAMP_REFRESH_MS) {
      lampRefresh = now;
      assignLamps(target);
    }
    camera.getWorldDirection(ahead).setY(0).normalize();
    focus.copy(target).addScaledVector(ahead, SHADOW_AHEAD).applyMatrix4(sunRotationInv);
    focus.x = Math.round(focus.x / shadowTexel) * shadowTexel;
    focus.y = Math.round(focus.y / shadowTexel) * shadowTexel;
    focus.applyMatrix4(sunRotation);
    sun.target.position.copy(focus);
    sun.position.copy(focus).addScaledVector(sunDir, SUN_DISTANCE);
    sky.position.copy(camera.position);
  }

  apply();
  function setBraking(on: boolean) {
    if (on === braking) return;
    braking = on;
    applyLenses();
  }

  return { apply, follow, setPreset, setTimeOfDay, setBraking };
}
