// A car on its way from the scrapyard to the road, as the garage's stage and the cutscenes show it: rust under the paint, the
// edge of the paint as it is sprayed on, the nose that waits for its bumper, dead or burning lamps, no wheels and concrete
// blocks in their place. It is one more program on top of the coat's own (coat.ts), for the stage alone; the finished car
// stays on it there, for the lacquer: the road's shader keeps to a soft sheen, up close it may mirror the room.
import * as THREE from 'three';
import { BUILDS, BUILD_STEPS, buildParts, type BuildState } from './game/builds';
import { VEHICLES } from './game/vehicles';
import type { CarModel } from './carModel';
import { loadProps, propMesh, propsLoaded } from './buildProps';
import { decodeBitmap, freeImage } from './net/files';
import { KIT_MAT } from './partsModel';
import { MOBILE } from './quality';

const BUILT = new Set(BUILDS.map((b) => VEHICLES[b.vehicle].model!));
const PARTS_DAY = BUILD_STEPS.indexOf('bumper'); // days collected with which there is still rust to be seen: this many at most

const STUDIO = new THREE.Vector3(4.2, 4.2, 6); // the garage stage's room (studioRoom)
export const EYE = 1; // m above the floor: a room's picture is taken there

export type BuildUniforms = {
  scrapMap: { value: THREE.Texture | null };
  roomMap: { value: THREE.CubeTexture | THREE.Texture | null };
  roomSize: { value: THREE.Vector3 }; // half its width, its height and half its length (m): reflections move along the car then
  buildPaint: { value: THREE.Vector4 }; // the paint's edge (m along z, painted behind it), the nose's (m along x), how wet, lacquer
  buildSweep: { value: THREE.Vector3 }; // a lamp carried along over the lacquer: where (m along z), how strong; a light behind the car: how strong
  buildLamps: { value: THREE.Vector4 }; // headlights and tail lamps 0..1, whether their glass is whole again, how bright the room is
  buildBay: { value: number }; // 1: the engine cover is off
};
/** The opening under the engine cover, from the tail forward: half its width at z (m). */
export const BAY = [[0.155, -1.79], [0.272, -1.55], [0.232, -0.585]] as const;
export const buildUniforms = (): BuildUniforms => ({
  scrapMap: { value: null }, roomMap: { value: null }, roomSize: { value: STUDIO.clone() },
  buildPaint: { value: new THREE.Vector4(9, 9, 0, 1) }, buildLamps: { value: new THREE.Vector4(0, 0, 1, 1) }, buildSweep: { value: new THREE.Vector3() }, buildBay: { value: 0 },
});

const f = (x: number) => x.toFixed(3);
const across = (i: 0 | 1) => {
  const [[w0, z0], [w1, z1]] = [BAY[i], BAY[i + 1]];
  return `mix(${f(w0)}, ${f(w1)}, (at.z - ${f(z0)}) / ${f(z1 - z0)})`;
};
// After the coat's own changes, which leave `panel` (the coat's texel), `coat` (the paint mask), `lens` (red glass) and
// vPanelPosition (model space).
export function shadeBuild(sh: { uniforms: Record<string, THREE.IUniform>; fragmentShader: string }, u: BuildUniforms) {
  Object.assign(sh.uniforms, u);
  sh.fragmentShader = `
uniform sampler2D scrapMap;
uniform samplerCube roomMap;
uniform vec3 roomSize;
uniform vec4 buildPaint;
uniform vec4 buildLamps;
uniform vec3 buildSweep;
uniform float buildBay;
float buildHash(vec3 p) {
  p = fract(p * .3183099 + .1) * 17.;
  return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float buildNoise(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  f = f * f * (3. - 2. * f);
  return mix(
    mix(mix(buildHash(i), buildHash(i + vec3(1,0,0)), f.x), mix(buildHash(i + vec3(0,1,0)), buildHash(i + vec3(1,1,0)), f.x), f.y),
    mix(mix(buildHash(i + vec3(0,0,1)), buildHash(i + vec3(1,0,1)), f.x), mix(buildHash(i + vec3(0,1,1)), buildHash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
` + sh.fragmentShader
    .replace('#include <color_fragment>', `
      vec3 at = vPanelPosition;
      if (buildBay > .5 && at.y > .85 && at.z > ${f(BAY[0][1])} && at.z < ${f(BAY[2][1])}
        && abs(at.x) < (at.z < ${f(BAY[1][1])} ? ${across(0)} : ${across(1)})) discard;
      // How far the paint has come here (m), its edge frayed by the gun's passes and by drops.
      float fray = (buildNoise(at * vec3(5., 5., 3.)) - .5) * .30 + (buildNoise(at * 27.) - .5) * .07;
      float laid = min(buildPaint.x - at.z + fray, 9.);
      // The front bumper: under the lamps and ahead of the wheel arches.
      float nose = smoothstep(-.012, .012, min(at.z - 1.60, .735 - .155 * at.z - at.y + .33 - .03 * step(2., at.z)));
      float noseLaid = buildPaint.y - at.x + fray;
      laid = mix(laid, min(laid, noseLaid), nose);
      float painted = smoothstep(-.015, .03, laid);
      // Overspray: drops ahead of the edge, the nearer the more.
      vec3 cell = at * 85.;
      float drop = buildHash(floor(cell) + 3.);
      float away = length(fract(cell) - .35 - .3 * vec3(drop, fract(drop * 7.3), fract(drop * 13.7)));
      painted = max(painted, step(drop, smoothstep(-.42, .02, laid) * .75) * smoothstep(.42, .30, away / (.45 + .7 * fract(drop * 23.1))));
      vec2 lampAt = vec2(abs(at.x), at.z) - vec2(.60, 2.04);
      vec2 lampWay = vec2(.255, -.50);
      float lampGlass = smoothstep(.095, .070, length(lampAt - lampWay * clamp(dot(lampAt, lampWay) / dot(lampWay, lampWay), 0., 1.))) * smoothstep(.42, .48, at.y) * (1. - coat); // the glass is what the coat leaves out
      float whole = max(painted, max(lampGlass, smoothstep(-2.02, -2.08, at.z) * smoothstep(.77, .785, at.y) * smoothstep(.895, .88, at.y) * smoothstep(.40, .42, abs(at.x))) * buildLamps.z);
      float fresh = painted * coat * smoothstep(1.1, .05, laid) * buildPaint.z;
      diffuseColor.rgb = mix(texture2D(scrapMap, vMapUv).rgb, diffuseColor.rgb, whole);
      #include <color_fragment>`)
    .replace('#include <metalnessmap_fragment>', `
      roughnessFactor = mix(.95, mix(roughnessFactor, mix(.42, .3, fresh), coat), whole);
      #include <metalnessmap_fragment>`)
    .replace('#include <opaque_fragment>', `
      // The lights' own shine is wide and would lie on the paint like fog: it takes the paint's colour. White is what
      // the lacquer shows of the room, below.
      vec3 shine = totalSpecular * whole;
      outgoingLight += shine / (1. + shine) * mix(vec3(.4), diffuseColor.rgb * .75 + .03, coat) - shine;
      outgoingLight += vec3(1., .035, .012) * lens * (buildLamps.y * 1.6 * whole - tailGlow);
      outgoingLight += vec3(1., .90, .72) * lampGlass * buildLamps.x * (.25 + 2.6 * smoothstep(.05, .7, panel.g));
      {
        vec3 toEye = normalize(vViewPosition);
        vec3 ray = inverseTransformDirection(reflect(-toEye, normal), viewMatrix);
        // Where the ray meets the room's walls, as seen from where the room's picture was taken.
        vec3 wall = mix(vec3(-roomSize.x, 0., -roomSize.z), roomSize, step(0., ray));
        vec3 way = (wall - at) / (abs(ray) + .0001) * sign(ray);
        ray = at + ray * max(.1, min(way.x, min(way.y, way.z))) - vec3(0., ${EYE.toFixed(1)}, 0.);
        vec3 toRoom = normalize(ray);
        vec3 room = textureLod(roomMap, ray, ${MOBILE ? '.5' : '1.'}).rgb;
        vec3 haze = textureLod(roomMap, ray, 4.2).rgb;
        // The lamps and the window are brighter than a picture can hold; a sunny wall is not.
        room *= 1. + 5. * smoothstep(.55, .88, min(room.r, min(room.g, room.b)));
        float bar = (at.z - buildSweep.x + toRoom.z * .9) * 3.2;
        room += vec3(1., .95, .86) * 5. * buildSweep.y * exp(-bar * bar) * smoothstep(-.05, .45, toRoom.y);
        float edge = 1. - saturate(dot(toEye, normal));
        float edge2 = edge * edge;
        float glass = .055 + .27 * edge2 * edge2 * edge;
        float lacquer = whole * mix(.55, 1. + .5 * fresh, coat) * buildPaint.w;
        vec3 flakes = diffuseColor.rgb * haze * coat * whole * (.55 + .5 * fresh);
        outgoingLight = outgoingLight * (1. - glass * lacquer * .6) + (room * glass * lacquer + flakes * buildPaint.w) * buildLamps.w;
        // Against the dark it is this line that draws the car, whatever its colour.
        outgoingLight += vec3(.50, .62, 1.) * buildSweep.z * edge2 * edge2 * edge2 * mix(.35, 1., coat) * smoothstep(-.1, .7, inverseTransformDirection(normal, viewMatrix).y);
      }
      #include <opaque_fragment>`);
}

// ---------- the rust ----------
type Scrap = { map: THREE.Texture; users: Set<CarModel> };
const scraps = new Map<string, Scrap>();
const loading = new Map<string, Promise<void>>();
/** The texture of the wreck, painted for the coat's own layout (tools/vehicles/won_bake.py). */
export const scrapUrl = (file: string) => `${import.meta.env.BASE_URL}models/vehicles/${MOBILE ? 'm/' : ''}${file.replace('.glb', '_scrap.webp')}`;
export const scrapOf = (file: string): THREE.Texture | null => scraps.get(file)?.map ?? null;

export const isBuilt = (file: string) => BUILT.has(file);
const fileOf = (s: BuildState) => VEHICLES[s.vehicle].model!;
const rusty = (s: BuildState) => s.done <= PARTS_DAY;

/** What the look needs besides the vehicle itself. */
export async function loadBuildLook(s: BuildState): Promise<void> {
  const jobs: Promise<unknown>[] = [];
  if (!propsLoaded()) jobs.push(loadProps());
  if (rusty(s)) jobs.push(loadScrap(fileOf(s)));
  await Promise.all(jobs);
}
export const buildLookLoaded = (s: BuildState) => propsLoaded() && (!rusty(s) || scraps.has(fileOf(s)));

function loadScrap(file: string): Promise<void> {
  if (scraps.has(file)) return Promise.resolve();
  let p = loading.get(file);
  if (!p) {
    p = fetch(scrapUrl(file)).then(async (r) => {
      if (!r.ok) throw new Error(`${file}: rust HTTP ${r.status}`);
      const map = new THREE.Texture(await decodeBitmap(await r.blob()));
      map.flipY = false;
      map.colorSpace = THREE.SRGBColorSpace;
      map.anisotropy = 8;
      map.needsUpdate = true;
      scraps.set(file, { map, users: new Set() });
    }).finally(() => loading.delete(file));
    loading.set(file, p);
  }
  return p;
}

function freeScrap(file: string, { map }: Scrap) {
  map.dispose();
  freeImage(map.image);
  scraps.delete(file);
}
/** Frees the rust nobody wears, but for the file somebody is about to. */
export function trimScraps(keep: string) {
  for (const [f, s] of scraps) if (f !== keep && !s.users.size) freeScrap(f, s);
}

function takeScrap(model: CarModel, file: string | null) {
  for (const [f, s] of scraps) {
    if (f === file) {
      s.users.add(model);
      continue;
    }
    if (s.users.delete(model) && !s.users.size) freeScrap(f, s);
  }
  model.build.uniforms.scrapMap.value = (file && scraps.get(file)?.map) || blank();
}

let one: THREE.DataTexture | null = null;
function blank(): THREE.Texture {
  if (!one) {
    one = new THREE.DataTexture(new Uint8Array([92, 58, 40, 255]), 1, 1);
    one.colorSpace = THREE.SRGBColorSpace;
    one.needsUpdate = true;
  }
  return one;
}

// ---------- the room in the lacquer ----------
// The garage's backdrop is a picture behind the canvas, so its stage mirrors this instead: a dim warm hall with two strip
// lights, a bright doorway in front and a window on the left.
let studio: THREE.CubeTexture | null = null;
export function studioRoom(): THREE.CubeTexture {
  if (studio) return studio;
  const S = 128;
  const face = (draw: (g: CanvasRenderingContext2D) => void) => {
    const c = document.createElement('canvas');
    c.width = c.height = S;
    draw(c.getContext('2d')!);
    return c;
  };
  const wall = (light: (g: CanvasRenderingContext2D) => void) => face((g) => {
    const up = g.createLinearGradient(0, 0, 0, S);
    for (const [at, c] of [[0, '#3a2c20'], [0.3, '#6b513a'], [0.5, '#8a6a4a'], [0.53, '#3b2c21'], [1, '#2a2019']] as const) up.addColorStop(at, c);
    g.fillStyle = up;
    g.fillRect(0, 0, S, S);
    light(g);
  });
  const pane = (x: number, y: number, w: number, h: number, c: string) => (g: CanvasRenderingContext2D) => {
    g.fillStyle = c;
    g.shadowColor = c;
    g.shadowBlur = 10;
    g.fillRect(x, y, w, h);
  };
  const strips = face((g) => {
    g.fillStyle = '#2c221a';
    g.fillRect(0, 0, S, S);
    for (const x of [30, 86]) pane(x, 10, 12, S - 20, '#fff4de')(g);
  });
  const floor = face((g) => {
    const r = g.createRadialGradient(S / 2, S / 2, 8, S / 2, S / 2, S * 0.7);
    r.addColorStop(0, '#15100c');
    r.addColorStop(1, '#4a3828');
    g.fillStyle = r;
    g.fillRect(0, 0, S, S);
  });
  studio = new THREE.CubeTexture([
    wall(pane(20, 34, 40, 18, '#ffe9c4')), wall(pane(62, 28, 46, 26, '#cfe0f5')), strips, floor,
    wall(pane(38, 30, 52, 26, '#d8b488')), wall(pane(44, 40, 34, 10, '#ffc98a')),
  ]);
  studio.colorSpace = THREE.SRGBColorSpace;
  studio.generateMipmaps = true;
  studio.minFilter = THREE.LinearMipmapLinearFilter;
  studio.needsUpdate = true;
  return studio;
}

// ---------- blocks ----------
const BLOCK_H = 0.19;
const BLOCK_MAT = KIT_MAT.clone(); // concrete under warm light: the kit's own grey stands out blue-white
BLOCK_MAT.color.set(0xd2c3b0);
const PLANK_H = 0.045;
/** Two blocks and a plank under each end of the sills (m, model space); `sill`: the underside that rests on them. */
export const STAND = { x: 0.76, z: [0.46, -0.66], sill: 0.152, top: 2 * BLOCK_H + PLANK_H };
export const STAND_LIFT = STAND.top - STAND.sill;

/** One stack, standing on y = 0. `n` turns its blocks, no two look alike. */
export function blockStack(n: number): THREE.Group {
  const stack = new THREE.Group();
  for (let i = 0; i < 2; i++) {
    const b = propMesh('block');
    if (!b) return stack;
    b.material = BLOCK_MAT;
    b.position.set(Math.sin(n * 7 + i) * 0.012, i * BLOCK_H, Math.cos(n * 5 + i * 2) * 0.015);
    b.rotation.y = Math.PI / 2 * (1 + 2 * ((n + i) % 2)) + Math.sin(n * 3 + i * 4) * 0.07;
    stack.add(b);
  }
  const plank = propMesh('plank')!;
  plank.position.y = 2 * BLOCK_H;
  plank.rotation.y = Math.PI / 2 + Math.sin(n * 11) * 0.09;
  stack.add(plank);
  return stack;
}
export function blockStacks(): THREE.Group {
  const g = new THREE.Group();
  STAND.z.forEach((z, i) => [1, -1].forEach((side, k) => {
    const s = blockStack(i * 2 + k);
    s.position.set(side * STAND.x, 0, z);
    g.add(s);
  }));
  return g;
}

// ---------- putting it on ----------
const EDGE = 2.75; // m from the middle of the car: past either end, with room for the frayed edge
/** 0: all rust, 1: painted from the tail to the nose. */
export const setPaintEdge = (m: CarModel, k: number) => void (m.build.uniforms.buildPaint.value.x = -EDGE + 2 * EDGE * k);
export const setNoseEdge = (m: CarModel, k: number) => void (m.build.uniforms.buildPaint.value.y = -1.4 + 2.8 * k);
export const setWet = (m: CarModel, k: number) => void (m.build.uniforms.buildPaint.value.z = k);
export const setSweep = (m: CarModel, z: number, k: number) => void m.build.uniforms.buildSweep.value.setX(z).setY(k);
export const setContour = (m: CarModel, k: number) => void m.build.uniforms.buildSweep.value.setZ(k);
export const openBay = (m: CarModel, on: boolean) => void (m.build.uniforms.buildBay.value = Number(on));
export function setLamps(m: CarModel, front: number, rear: number) {
  m.build.uniforms.buildLamps.value.x = front;
  m.build.uniforms.buildLamps.value.y = rear;
}
const RUNNING = 0.55; // headlights on the stage

// The discs and calipers come with the wheel arches' lining and shine like new: on a wreck they have stood in the rain too.
const RUSTED = new THREE.Color(0x8a5434);
function rustBrakes(model: CarModel, on: boolean) {
  const liners = model.root?.getObjectByName('liners');
  if (!(liners instanceof THREE.Mesh) || !!liners.userData.clean === on) return;
  if (on) {
    liners.userData.clean = liners.material;
    liners.material = (liners.material as THREE.MeshStandardMaterial).clone();
    liners.material.color.multiply(RUSTED);
    liners.material.roughness = 0.95;
  } else {
    liners.material.dispose();
    liners.material = liners.userData.clean;
    delete liners.userData.clean;
  }
}

export const STACKS = 'build-blocks';
/** The car as it stands after `s.done` days; null: finished, or never a wreck. */
export function dressBuild(model: CarModel, file: string, s: BuildState | null) {
  const on = model.stage && isBuilt(file);
  if (model.build.on !== on) {
    model.build.on = on;
    model.paint.needsUpdate = true;
  }
  const { uniforms: u } = model.build;
  const parts = s && buildParts(s);
  takeScrap(model, on && s && rusty(s) ? file : null);
  u.roomMap.value ??= on ? studioRoom() : null;
  setPaintEdge(model, !parts || parts.paint ? 1 : 0);
  setNoseEdge(model, !parts || parts.bumper ? 1 : 0);
  setWet(model, 0);
  setSweep(model, 0, 0);
  setContour(model, 0);
  openBay(model, false);
  const lit = parts?.engine ? RUNNING : 0;
  setLamps(model, lit, lit);
  u.buildLamps.value.z = !parts || parts.engine ? 1 : 0;
  model.wheels.forEach(({ pivot }) => (pivot.visible = !parts || parts.wheels));
  rustBrakes(model, !!parts && !parts.paint);

  const old = model.group.getObjectByName(STACKS);
  const blocks = !!parts && !parts.wheels;
  if (blocks === !!old) return;
  model.body.position.y = blocks ? STAND_LIFT : 0;
  if (old) return void old.removeFromParent();
  const stacks = blockStacks();
  stacks.name = STACKS;
  model.group.add(stacks);
}
