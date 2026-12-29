import * as THREE from 'three';
import { tailGlow } from './coat';
import { ADDS_LIGHT, directScene } from './direct';
import { worldMaterial } from './palette';
import { MOBILE, QUALITY, SUN_SHADOW, ULTRA, ULTRA_FOG } from './quality';
import { SUNSET_HOUR } from './game/dayHours';
import { setLampPools } from './world/lampPools';
import { createShadowCache } from './shadowCache';

const DEG = Math.PI / 180;

// Forward shading evaluates the full BRDF for every light on every fragment. A lamp spot reaches 30 m inside its
// cone, so for nearly every pixel most of the 18 night lights are out of reach (zero colour, visible = false) and
// their BRDF only adds zero: skip it. Same image; the night frame was ~2 ms GPU heavier than the day one at 1440p.
// Patched before any program compiles (this module loads before the renderer draws anything).
THREE.ShaderChunk.lights_fragment_begin = THREE.ShaderChunk.lights_fragment_begin.replaceAll(
  'RE_Direct( directLight,',
  'if ( directLight.visible ) RE_Direct( directLight,',
);
// And out of a lamp's range nothing else of the spot is needed either: its distance falloff is exactly zero there, so
// return before the normalize and cone maths. Same image (max 1/255 rounding); night ~1.2 ms GPU less at 1440p on an
// iGPU, where most pixels are out of reach of all 16 lamps.
const SPOT_INFO = 'vec3 lVector = spotLight.position - geometryPosition;';
THREE.ShaderChunk.lights_pars_begin = THREE.ShaderChunk.lights_pars_begin.replace(
  SPOT_INFO,
  `${SPOT_INFO}
		if ( spotLight.distance > 0.0 && dot( lVector, lVector ) >= spotLight.distance * spotLight.distance ) {
			light.color = vec3( 0.0 );
			light.visible = false;
			return;
		}`,
);
// A surface turned away from a light gets nothing from it: no lamp maths for it, and no shadow taps for the sun. Same
// image. Only where a material asks (paintedLight in paintKit.ts): the leaves' wrapped light reaches further round.
const facing = (info: string, light: string) => {
  const call = `${info}, directLight );`;
  THREE.ShaderChunk.lights_fragment_begin = THREE.ShaderChunk.lights_fragment_begin.replace(
    call,
    `#ifdef ONE_SIDED_LIGHT
		directLight.visible = dot( geometryNormal, ${light} ) > 0.0;
		if ( directLight.visible ) ${call}
		#else
		${call}
		#endif`,
  );
};
facing('getSpotLightInfo( spotLight, geometryPosition', 'spotLight.position - geometryPosition');
facing('getPointLightInfo( pointLight, geometryPosition', 'pointLight.position - geometryPosition');
facing('getDirectionalLightInfo( directionalLight', 'directionalLight.direction');
// ?shadowcache=0: the sun's shadow map re-renders everything every frame (the old way), for A/B.
const SHADOW_CACHE = new URLSearchParams(location.search).get('shadowcache') !== '0';
// The static casters' shadow is cached (shadowCache.ts) in a box this much larger than the area that must be covered
// (shadowExtent around the focus), with the map grown alike so texels stay the same size. It re-renders only once the
// focus has left the slack, the sun has turned enough to move a shadow tip by SHADOW_POP, or the view has turned.
const SHADOW_GROW = SHADOW_CACHE ? 1.25 : 1;
// Half size of the sun's shadow box: wide enough that the street's building shadows reach well past the car.
const SHADOW_EXTENT = QUALITY.shadowExtent * SHADOW_GROW;
const SHADOW_SLACK = SHADOW_EXTENT - QUALITY.shadowExtent; // m the focus may drift from the box centre
// On a refresh for movement the box centre leads the focus along its drift by this share of the slack, so driving
// straight on crosses nearly twice the slack before the next one.
const SHADOW_LEAD = 0.75;
// The refresh starts this long before the slack runs out: it takes a few frames (shadowCache.ts).
const SHADOW_EARLY = 1.5; // m
// Shadow tip of a building this tall may jump at most SHADOW_POP when the sun's stepped direction catches up: every
// few seconds by day, a few times a second near sunset, when shadows are long and the sun drops fastest.
const SHADOW_POP_H = 20; // m
const SHADOW_POP = 0.3; // m
const SHADOW_JUMP = 1.5; // m: a leap of the clock, not its run; no waiting then
// The city's 64 m cells far from the camera are drawn (and cast) only while in view (cityMap.ts): turning the view
// this much re-renders the cached shadow so newly shown cells cast.
const SHADOW_TURN = (15 * Math.PI) / 180;
// The shadow box sits ahead of the car, where the chase camera looks; not so far ahead that its rear edge (shade
// cut off into sunlight across the street) shows at the bottom of the chase view.
const SHADOW_AHEAD = 8;
const SHADOW_MAP_SIZE = Math.round(QUALITY.shadowMapSize * SHADOW_GROW);
const SHADOW_STRENGTH = 0.76;
const FOG_BLUE = 0.32;
const SUN_DISTANCE = 100; // shadow camera distance from its focus: above the tallest roofs on the hills
const SKY_RADIUS = 2200; // inside the camera's far plane, beyond the skyline
const CLOUD_AMOUNT = 0.85;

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
// boost: × lightParams.headlights. A wide, almost all-penumbra cone: a hard rim and a hot centre burned the
// cobbles and the roofs of parked cars. Aimed far out and dim, so the pool spreads down the road instead of
// flattening into a cream patch in front of the bumper.
const HEADLIGHT = { color: 0xffeed4, range: 40, angle: 0.75, penumbra: 1, y: 0.8, z: 2.3, aim: 18, boost: 0.5 };
// Soft light above the car so it never turns into a black hole at night (a game cheat, not a real light). Straight
// overhead, not behind: from behind it put a specular hot spot on the paint right where the chase camera looks.
const CAR_FILL = { color: 0xdfe6ff, range: 10, y: 4.5, z: 0.5 };
// Phones: an additive light cone painted on the road instead of the spot light.
const CONE = { near: 2.4, far: 17, nearW: 2.2, farW: 9, y: 0.06, opacity: 0.4 };

const DAY = {
  // Istanbul summer morning-to-afternoon: warm sun high enough to light the streets between long building
  // shadows, saturated blue sky over a warm pale haze (style bible). Shade stays near-neutral so the asphalt
  // reads as a warm material, not a blue-grey slab.
  sunElevation: 50, // degrees
  sunAzimuth: 235, // degrees, 0 = +Z
  sunColor: 0xffdfb5,
  sunIntensity: 3.05,
  skyTop: 0x59b6ea,
  skyHorizon: 0xffead1,
  // Sky fill a saturated cool blue: shadows read blue against the golden sun instead of grey.
  hemiSky: 0xbeddfd,
  hemiGround: 0xf0b88d,
  hemiIntensity: 1.65,
  fogNear: 22,
  fogFar: 270,
  glow: 0, // lit windows and lamp lenses
  lampIntensity: 0, // street-lamp lights
  headlights: 0,
  carFill: 0,
};

// Shift start: a lower golden sun for long shadows, cooler shade, closer haze.
const MORNING: typeof DAY = {
  ...DAY,
  sunElevation: 36,
  sunAzimuth: 230,
  sunColor: 0xffd197,
  sunIntensity: 3.3,
  skyHorizon: 0xf0dcc0,
  hemiSky: 0xc5d8f4,
  hemiGround: 0xe5ad86,
  fogNear: 12,
  fogFar: 249,
};

// First light: a low rose sun, the lamps still on, haze over the water.
const DAWN: typeof DAY = {
  ...DAY,
  sunElevation: 11,
  sunAzimuth: 225,
  sunColor: 0xffb089,
  sunIntensity: 2.3,
  skyTop: 0x5577b4,
  skyHorizon: 0xf6c3ae,
  hemiSky: 0xb4c1e6,
  hemiGround: 0xc98f86,
  hemiIntensity: 1.4,
  fogNear: 10,
  fogFar: 225,
  glow: 1.1,
  lampIntensity: 36,
  headlights: 14,
  carFill: 2,
};

export const PRESETS: Record<string, typeof DAY> = {
  dawn: DAWN,
  morning: MORNING,
  day: DAY,
  // Low orange sun raking the streets against cool blue shade, so the warm light reads instead of
  // turning the whole frame orange.
  sunset: {
    // Golden hour: a strong amber sun still reaching the facades, warm bounce in the shade so nothing goes muddy.
    sunElevation: 12,
    sunAzimuth: 245,
    sunColor: 0xffa052,
    sunIntensity: 3.4,
    skyTop: 0x3c6cb8,
    skyHorizon: 0xf3b886,
    hemiSky: 0xb9c8ea,
    hemiGround: 0xe39a76,
    hemiIntensity: 1.55,
    fogNear: 22,
    fogFar: 245,
    glow: 1.2,
    lampIntensity: 40,
    headlights: 10,
    carFill: 1.5,
  },
  // Blue moonlit night against warm lamps and windows: the cool/warm contrast carries the scene.
  night: {
    sunElevation: 45,
    sunAzimuth: 140,
    sunColor: 0x8fa8d8,
    sunIntensity: 0.5,
    skyTop: 0x142443,
    skyHorizon: 0x364867,
    hemiSky: 0x627ba1,
    hemiGround: 0x694956,
    hemiIntensity: 1.02,
    fogNear: 20,
    fogFar: 240,
    glow: 3,
    lampIntensity: 128,
    headlights: 70,
    carFill: 11,
  },
};

export const lightParams = { ...DAY };
// Materials outside the world palette (the Blender city, sea, skyline) follow the lighting through these; called
// on every apply() with the current params and the direction towards the sun.
export const lightHooks: ((p: typeof DAY, sunDir: THREE.Vector3) => void)[] = [];

// Hour of the day to lighting; hours past 24 are the next morning's.
const TIME_KEYS: { t: number; p: typeof DAY }[] = [
  { t: 4.75, p: PRESETS.night },
  { t: 6.25, p: DAWN },
  { t: 8.5, p: MORNING },
  { t: 11.5, p: DAY },
  { t: 15.5, p: DAY },
  { t: SUNSET_HOUR, p: PRESETS.sunset },
  { t: 20.5, p: PRESETS.night },
  { t: 28.75, p: PRESETS.night },
  { t: 30.25, p: DAWN },
  { t: 32.5, p: MORNING },
];
const COLOR_KEYS = ['sunColor', 'skyTop', 'skyHorizon', 'hemiSky', 'hemiGround'] as const;
const colorA = new THREE.Color();
const colorB = new THREE.Color();
const cloudTint = new THREE.Color();

// Low phones read the cloud noise's random values from a texture (one filtered read instead of four sines). The
// sampled noise stays within ±80 cells, so the repeat never shows.
const LATTICE = 256;
function cloudLattice() {
  const f = Math.fround;
  const data = new Uint8Array(LATTICE * LATTICE);
  for (let k = 0; k < data.length; k++) {
    const [x, y] = [k % LATTICE, Math.floor(k / LATTICE)].map((v) => (v < LATTICE / 2 ? v : v - LATTICE));
    const h = f(Math.sin(f(f(x * f(127.1)) + f(y * f(311.7)))) * f(43758.5453));
    data[k] = Math.round((h - Math.floor(h)) * 255);
  }
  const tex = new THREE.DataTexture(data, LATTICE, LATTICE, THREE.RedFormat);
  tex.magFilter = tex.minFilter = THREE.LinearFilter;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.needsUpdate = true;
  return tex;
}
const NOISE = QUALITY.direct
  ? `uniform sampler2D lattice;
    float noise(vec2 p) {
      vec2 i = floor(p), f = p - i;
      return texture2D(lattice, (i + f * f * (3.0 - 2.0 * f) + 0.5) / ${LATTICE}.0).r;
    }`
  : `float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
    float noise(vec2 p) {
      vec2 i = floor(p), f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
    }`;

const skyMaterial = new THREE.ShaderMaterial({
  side: THREE.BackSide,
  depthWrite: false,
  fog: false,
  uniforms: {
    top: { value: new THREE.Color() },
    horizon: { value: new THREE.Color() },
    sunColor: { value: new THREE.Color() },
    sunDir: { value: new THREE.Vector3() },
    cloudLit: { value: new THREE.Color() },
    cloudShade: { value: new THREE.Color() },
    daylight: { value: 0 },
    ...(QUALITY.direct && { lattice: { value: cloudLattice() } }),
  },
  vertexShader: /* glsl */ `
    varying vec3 vDir;
    void main() {
      vDir = position;
      // On the far plane: drawn after the opaque scene, it only shades pixels nothing else covered.
      gl_Position = (projectionMatrix * modelViewMatrix * vec4(position, 1.0)).xyww;
    }`,
  fragmentShader: /* glsl */ `
    uniform vec3 top, horizon, sunColor, sunDir, cloudLit, cloudShade;
    uniform float daylight;
    varying vec3 vDir;
    ${NOISE}
    float fbm(vec2 p) {
      float v = 0.0, a = 0.5;
      for (int k = 0; k < 4; k++) { v += a * noise(p); p *= 2.03; a *= 0.5; }
      return v;
    }
    void main() {
      vec3 d = normalize(vDir);
      // Haze hugs the horizon, then clears quickly overhead.
      // The chase view leaves a narrow strip above the roofs. Keep the
      // peach haze low in daylight so blue still shows through that strip.
      vec3 c = mix(horizon, top, smoothstep(0.0, mix(.45, .32, daylight), d.y));
      // Soft painted clouds on a flat layer, thinning out towards the horizon haze.
      if (d.y > 0.0) {
        vec2 uv = d.xz / (d.y + 0.15) * 1.4;
        float body = fbm(uv);
        float m = smoothstep(.5, .75 - .055 * daylight, body) * smoothstep(.02, .2, d.y) * ${CLOUD_AMOUNT.toFixed(2)};
        // A single noise octave modulates the wash inside each cloud.
        // Reuse the silhouette field rather than evaluating four more octaves.
        float wash = .64 * body + .36 * noise(uv * 2.5 + 3.);
        vec3 cloud = mix(cloudShade, cloudLit, smoothstep(.4, .74, wash));
        cloud += sunColor * pow(max(dot(d, sunDir), 0.0), 4.0) * 0.3; // rims catching the sun
        c = mix(c, cloud, m);
      }
      float s = max(dot(d, sunDir), 0.0);
      // The low sky warms towards the sun; a wide soft glow, then the disc.
      c = mix(c, sunColor, pow(s, 3.0) * 0.3 * (1.0 - smoothstep(0.0, 0.4, d.y)));
      c += sunColor * (smoothstep(0.9994, 0.9997, s) * 2.0 + pow(s, 24.0) * 0.25 + pow(s, 6.0) * 0.12);
      gl_FragColor = vec4(c, 1.0);
      #include <colorspace_fragment>
    }`,
});

const brightness = (c: THREE.Color) => 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
const BACKDROP = 0.11; // a mid-grey street (albedo 0.35) under that much light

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
  mat.defines = ADDS_LIGHT;
  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = 1;
  mesh.visible = false;
  return mesh;
}

export function createLighting(scene: THREE.Scene, lamps: THREE.Vector3[], car: THREE.Object3D) {
  const sky = new THREE.Mesh(new THREE.SphereGeometry(SKY_RADIUS, 32, 16), skyMaterial);
  sky.frustumCulled = false;
  // After every opaque object (renderOrder 0; transparents are a later list anyway): drawn first, the cloud noise was
  // shaded on every pixel of the screen and then overdrawn (~0.5 ms at 2560x1600).
  sky.renderOrder = 0.5;
  scene.add(sky);
  scene.fog = new THREE.Fog(0xffffff);

  const hemi = new THREE.HemisphereLight();
  const sun = new THREE.DirectionalLight();
  sun.castShadow = SUN_SHADOW;
  sun.shadow.mapSize.set(SHADOW_MAP_SIZE, SHADOW_MAP_SIZE);
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.03;
  // Some sky light still reaches a shadow; at full strength a building's shadow on the road read as a black slab.
  sun.shadow.intensity = SHADOW_STRENGTH;
  Object.assign(sun.shadow.camera, {
    left: -SHADOW_EXTENT,
    right: SHADOW_EXTENT,
    top: SHADOW_EXTENT,
    bottom: -SHADOW_EXTENT,
    near: 1,
    far: SUN_DISTANCE + SHADOW_EXTENT * 2,
  });
  scene.add(hemi, sun, sun.target);
  Object.assign(directScene, { sun, hemi });
  // The city batches and the fake streets' set pieces are static casters; everything else that casts (car, traffic, people, props) renders every frame.
  const shadowCache = SHADOW_CACHE && SUN_SHADOW ? createShadowCache(sun, (o) => /^(city-|sign-posts|ramp|trap-)/.test(o.name)) : null;
  if (shadowCache) {
    sky.onBeforeRender = (renderer) => {
      shadowCache.attach(renderer);
      sky.onBeforeRender = () => {};
    };
  }

  // By day the lamp, headlight and car-fill lights are hidden, not just dimmed: forward shading pays for every light
  // on every pixel even at intensity 0 (~25 % of the GPU frame for the lamps alone). That gives exactly two light
  // setups, lit and unlit; main.ts precompiles both (warmLights), so the dusk switch never compiles a shader.
  const lampLights = lamps.slice(0, LAMP_POOL).map(() => {
    const l = new THREE.SpotLight(LAMP_COLOR, 0, LAMP_RANGE, LAMP_CONE, 0.8, 1.6);
    scene.add(l, l.target);
    return l;
  });
  const byDistance = lamps.map((_, i) => i);
  const lampD = new Float32Array(lamps.length);
  let lampRefresh = -Infinity;
  function assignLamps(target: THREE.Vector3) {
    if (!lampLights.length) return;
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
    tailGlow.value = glow * .21 + (braking ? 1.25 : 0);
    for (const l of lensMats) {
      const k = l.tail ? (1 + glow * TAIL_PER_GLOW) * (braking ? BRAKE_MUL : 1) : 1 + glow * HEAD_PER_GLOW;
      l.mat.color.copy(l.base).multiplyScalar(k);
    }
  }
  const fill = QUALITY.direct ? null : new THREE.PointLight(CAR_FILL.color, 0, CAR_FILL.range, 2);
  const fillAt = fill ?? directScene.fillAt;
  fillAt.position.set(0, CAR_FILL.y, CAR_FILL.z);
  car.add(fillAt);
  // Low phones have only the fill left, which the materials work out themselves (direct.ts): nothing to switch, one setup.
  const switched: THREE.Light[] = [...lampLights, fill, headlight].filter((l) => l !== null);
  function showLights(on: boolean) {
    if (!switched.length) return;
    // The shadow pass's depth programs carry the light counts too: a switch renders the static casters again, so the
    // shader warm-up compiles theirs for both setups.
    if (switched[0].visible !== on) shadowCache?.invalidate();
    for (const l of switched) l.visible = on;
  }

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
    // Clouds catch the sun's colour by day and sink into the sky at night.
    const day = 1 - Math.min(p.glow / 3, 1);
    u.daylight.value = Math.max(0, 1 - p.glow / PRESETS.sunset.glow);
    u.cloudLit.value.set(0xffffff).lerp(cloudTint.set(p.sunColor), 0.5).multiplyScalar(0.2 + 0.8 * day);
    u.cloudShade.value.set(p.skyHorizon).lerp(cloudTint.set(p.skyTop), 0.4).multiplyScalar(0.9);

    const fog = scene.fog as THREE.Fog;
    // Aerial perspective: distance fades towards a cooler blend of horizon and sky than the warm horizon itself.
    fog.color.set(p.skyHorizon).lerp(cloudTint.set(p.skyTop), FOG_BLUE + .16 * u.daylight.value);
    fog.near = ULTRA ? 32 : p.fogNear;
    fog.far = ULTRA ? ULTRA_FOG : p.fogFar;

    worldMaterial.emissiveIntensity = p.glow;
    setLampPools(Math.min(p.glow / 3, 1));
    for (const l of lampLights) l.intensity = p.lampIntensity;
    if (headlight) headlight.intensity = p.headlights * h.boost;
    if (cone) {
      (cone.material as THREE.MeshBasicMaterial).opacity = CONE.opacity * Math.min(p.glow / 3, 1);
      cone.visible = p.glow > 0.05;
    }
    if (fill) fill.intensity = p.carFill;
    directScene.fill.set(CAR_FILL.color).multiplyScalar(p.carFill);
    directScene.fillRange = CAR_FILL.range;
    const sunlit = p.sunIntensity * Math.max(sunDir.y, 0) * brightness(sun.color) + p.hemiIntensity * brightness(hemi.color);
    directScene.backdrop = BACKDROP * sunlit;
    showLights(p.lampIntensity > 0 || p.headlights > 0 || p.carFill > 0);
    applyLenses();
    for (const hook of lightHooks) hook(p, sunDir);
  }

  // Hour of the last setTimeOfDay apply. A step of TIME_STEP (~0.05 s of a shift) turns the sun by
  // at most ~0.05° (shadow edges move less than one shadow-map texel) and colours by under 1/255, so the clock only
  // re-runs apply() and its hooks every few frames instead of every frame.
  const TIME_STEP = 1e-3;
  let appliedT = NaN;
  function setPreset(name: string) {
    Object.assign(lightParams, PRESETS[name]);
    appliedT = NaN;
    apply();
  }

  // Blends between the time-of-day keyframes.
  function setTimeOfDay(hour: number) {
    const t = Math.min(Math.max(hour, TIME_KEYS[0].t), TIME_KEYS[TIME_KEYS.length - 1].t);
    if (Math.abs(t - appliedT) < TIME_STEP) return;
    appliedT = t;
    let k = 0;
    while (k < TIME_KEYS.length - 2 && t > TIME_KEYS[k + 1].t) k++;
    const [a, b] = [TIME_KEYS[k], TIME_KEYS[k + 1]];
    const f = (t - a.t) / (b.t - a.t);
    const out = lightParams as Record<string, number>;
    for (const key of Object.keys(a.p) as (keyof typeof DAY)[]) out[key] = a.p[key] + (b.p[key] - a.p[key]) * f;
    for (const key of COLOR_KEYS) out[key] = colorA.lerpColors(colorA.set(a.p[key]), colorB.set(b.p[key]), f).getHex();
    apply();
  }

  // The sun's direction, rotation and box centre (light space) the shadow map was last rendered with. Without the
  // cache the box re-centres every frame.
  const boxDir = new THREE.Vector3();
  const boxRotation = new THREE.Matrix4();
  const boxRotationInv = new THREE.Matrix4();
  const boxCentre = new THREE.Vector3();
  const sunAt = new THREE.Vector3();
  let boxYaw = 0;
  let boxSet = false;
  const tipOf = (d: THREE.Vector3, out: THREE.Vector2) => out.set(d.x, d.z).divideScalar(Math.max(d.y, 0.05));
  const tipA = new THREE.Vector2();
  const tipB = new THREE.Vector2();
  const drift = new THREE.Vector3();

  // The shadow box moves in whole shadow-map texels; sub-texel moves make shadow edges crawl.
  function follow(target: THREE.Vector3, camera: THREE.Camera) {
    const now = performance.now();
    if (now - lampRefresh > LAMP_REFRESH_MS) {
      lampRefresh = now;
      assignLamps(target);
    }
    sky.position.copy(camera.position);
    camera.getWorldDirection(ahead).setY(0).normalize();
    focus.copy(target).addScaledVector(ahead, SHADOW_AHEAD);
    shadowCache?.frame();
    const yaw = Math.atan2(ahead.x, ahead.z);
    let refresh = !shadowCache || !boxSet;
    let jump = refresh;
    if (shadowCache && boxSet) {
      const turn = Math.abs(((yaw - boxYaw + 3 * Math.PI) % (2 * Math.PI)) - Math.PI);
      const pop = SHADOW_POP_H * tipOf(sunDir, tipA).distanceTo(tipOf(boxDir, tipB));
      drift.copy(focus).applyMatrix4(boxRotationInv).sub(boxCentre).setZ(0);
      const off = Math.max(Math.abs(drift.x), Math.abs(drift.y));
      jump = pop > SHADOW_JUMP || off > SHADOW_SLACK;
      refresh = jump || (!shadowCache.busy && (turn > SHADOW_TURN || pop > SHADOW_POP || off > SHADOW_SLACK - SHADOW_EARLY));
      // Lead along the drift (taken in the old box's light space; the sun turns far less between refreshes).
      if (refresh && drift.length() > SHADOW_SLACK / 2) focus.addScaledVector(drift.normalize().applyMatrix4(boxRotation), SHADOW_LEAD * SHADOW_SLACK);
    }
    if (!refresh) return;
    boxSet = true;
    boxYaw = yaw;
    boxDir.copy(sunDir);
    boxRotation.copy(sunRotation);
    boxRotationInv.copy(sunRotationInv);
    focus.applyMatrix4(sunRotationInv);
    focus.x = Math.round(focus.x / shadowTexel) * shadowTexel;
    focus.y = Math.round(focus.y / shadowTexel) * shadowTexel;
    boxCentre.copy(focus);
    focus.applyMatrix4(sunRotation);
    sunAt.copy(focus).addScaledVector(sunDir, SUN_DISTANCE);
    if (shadowCache) shadowCache.move(sunAt, focus, jump);
    else {
      sun.target.position.copy(focus);
      sun.position.copy(sunAt);
    }
  }

  apply();
  function setBraking(on: boolean) {
    if (on === braking) return;
    braking = on;
    applyLenses();
  }

  // Shader warm-up only: forces the lit or unlit light setup until the next apply().
  const warmLights = showLights;
  const setups = switched.length ? [true, false] : [false];

  return { apply, follow, setPreset, setTimeOfDay, setBraking, warmLights, setups };
}
