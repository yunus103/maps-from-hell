import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { QUALITY } from '../quality';
import { ARCHETYPES, CLIPS, KID_SCALE, type Archetype, type Clip } from './pedCast';

// Pedestrian rendering: GPU-skinned instancing. The people GLBs (assets/raw/people/build/build_people.py) hold one
// skinned mesh per archetype on a shared rig plus every clip. On load each rig's clips are baked (30 samples/s) into
// one float texture of bone matrices (both rigs stacked in one); every archetype is a geometry of a BatchedMesh whose
// vertex shader skins from that texture. Per instance: two clip samples (crossfade) and six colour slots, in a small
// data texture. Cost: two multi-draws (near, LOD) + one shadow pass, CPU = a matrix and 8 texels per visible ped.

export { ARCHETYPES, CLIPS, KID_SCALE, type Archetype, type Clip };
const LOOPED: Record<Clip, boolean> = {
  idle: true, walk: true, run: true, fall: false, dive: false, punch: false, clap: true, stop: true, angry: true, talk: true,
  startle: false, phone: true, walk_back: true, walk_carry: true, walk_phone: true, sit: true, film: true,
};

const RIG_OF: Record<Archetype, 'm' | 'f'> = {
  teyze: 'f', genc_f: 'f', kadin: 'f', amca: 'm', business: 'm', genc_m: 'm', simitci: 'm', esnaf: 'm', taraftar: 'm', oltaci: 'm',
};
// kadin's own mesh (short hair under a cap) reads as a man at cutscene distance: she wears genc_f's body, with her
// own older palette below
const GEO_OF: Partial<Record<Archetype, Archetype>> = { kadin: 'genc_f' };
const HEIGHT = { m: 1.76, f: 1.64 };
const FPS = 30;
const SLOTS = ['top', 'top2', 'bottom', 'accent', 'skin', 'hair'] as const; // slot 1..6 in the vertex attribute
const INST_TEXELS = 8; // anim A, anim B, 6 colours
const LOD_DIST = 40; // m from the camera: decimated mesh (~30 % of the triangles), no shadow
// The angler's rod (its own dark part in the oltaci mesh) rises from the hand past the cap's brim in every pose: it is
// leaned forward this far around its butt at load, so it points out ahead of him.
const ROD_MAT = 'c_3a3430';
const ROD_TILT = 0.6; // rad

// ---------- looks: vivid palette (coral / mustard / turquoise / cream) with Istanbul street types ----------
const SKIN = [0xf1c9a5, 0xe6b48c, 0xd29a6e, 0xb27a50, 0x8f5d3d];
const HAIR_DARK = [0x2a1d16, 0x3b2a1e, 0x4a3020, 0x1f1a18];
const HAIR_GREY = [0x8a8580, 0xb9b4ac, 0xd8d4cc];
const LOOKS: Record<Archetype, Record<(typeof SLOTS)[number], number[]>> = {
  teyze: {
    top: [0x7a4b8c, 0x2b3f63, 0x6f7a3e, 0x8c2f3a, 0x6b4a33, 0x5a6b7a, 0x9a5a6a],
    top2: [0x2f9e9a, 0xe0694f, 0xd9a63a, 0x5a8fb8],
    bottom: [0x4a3f3a, 0x3a3a40, 0x6b5a4a],
    accent: [0xefe3c8, 0x2f9e9a, 0xd98a93, 0xd9a63a, 0xe0694f, 0x8fbfd6, 0xf1ece2, 0xb8a0c8],
    skin: SKIN.slice(0, 4), hair: HAIR_GREY,
  },
  amca: {
    top: [0x6b4a33, 0xb8a57a, 0x6f7a3e, 0x3a3a40, 0x8a7a6a, 0x2b3f63, 0x7a5a3a],
    top2: [0xf1ece2, 0xd8c8a8, 0x8fbfd6], bottom: [0x3a3a40, 0x5b4a36, 0x5a5a55, 0x4a4e55], // top: vest, top2: shirt
    accent: [0x4a4540, 0x5b4a36, 0x3a3a40, 0x6a5a48], skin: SKIN.slice(0, 4), hair: HAIR_GREY, // accent: flat cap
  },
  business: {
    top: [0x2b3f63, 0x3a3a40, 0x4a4e55, 0x2b2b30, 0x5a4a3a], top2: [0xf3f0ea], bottom: [],
    accent: [0x8c2f3a, 0x2b3f63, 0x2f9e9a, 0xd9a63a, 0xc0392b], skin: SKIN, hair: HAIR_DARK,
  },
  genc_m: {
    top: [0xe0694f, 0xd9a63a, 0x2f9e9a, 0xf1ece2, 0xc0392b, 0x8fbfd6, 0x26262b, 0x6f7a3e],
    top2: [0xf1ece2, 0x26262b, 0x2b3f63, 0xd9a63a],
    bottom: [0x3e5a80, 0x3a3a40, 0xb8a57a, 0x26262b, 0x4a6a90],
    accent: [0x2b3f63, 0xc0392b, 0xd9a63a, 0x26262b, 0x2f9e9a, 0xe0694f], skin: SKIN, hair: HAIR_DARK,
  },
  genc_f: {
    top: [0xd98a93, 0xefe3c8, 0xe0694f, 0xd9a63a, 0x8fbfd6, 0xf1ece2, 0xa58cc2, 0x2f9e9a],
    top2: [0xf1ece2], bottom: [0x3e5a80, 0x26262b, 0xc8b89a, 0x6f7a3e, 0x4a6a90],
    accent: [0x2b3f63, 0xe0694f, 0xd9a63a, 0x26262b, 0x2f9e9a, 0xd98a93], skin: SKIN, hair: [...HAIR_DARK, 0x6b4a2e, 0x9a5a2a],
  },
  // slots as genc_f's (GEO_OF): coat-like tops, skirt and trouser tones of a woman in her forties
  kadin: {
    top: [0x8c2f3a, 0x7a4b8c, 0xb8875a, 0x2f9e9a, 0xd98a93, 0x9a5a6a, 0xe0694f],
    top2: [0xf1ece2], bottom: [0x26262b, 0x3a3a40, 0x4a3f3a, 0x6b5a4a],
    accent: [0x6b4a33, 0x26262b, 0xd9a63a, 0x8c2f3a, 0x2b3f63], skin: SKIN.slice(0, 4), hair: [...HAIR_DARK, 0x6b4a2e, 0x9a5a2a],
  },
  simitci: {
    top: [0xf1ece2, 0xefe3c8, 0xd8d0c0, 0xe8d8b8], top2: [0xf1ece2], bottom: [0x3a3a40, 0x5a5a55, 0xb8a57a],
    accent: [0xd9a63a], skin: SKIN.slice(1), hair: HAIR_DARK,
  },
  // top: shirt, top2: apron
  esnaf: {
    top: [0x8fbfd6, 0xf1ece2, 0xb8a57a, 0x6f7a3e, 0x5a6b7a], top2: [0xf1ece2, 0xefe3c8, 0x6b4a33, 0x2b3f63],
    bottom: [0x3a3a40, 0x5b4a36, 0x4a4e55],
    accent: [0x2b3f63, 0x6b4a33, 0xc0392b], skin: SKIN.slice(0, 4), hair: [...HAIR_DARK, ...HAIR_GREY.slice(0, 1)],
  },
  // Black and white stripes read as "match day" without a club crest.
  taraftar: {
    top: [0x1f1f24], top2: [0xf1ece2], bottom: [0x3e5a80, 0x26262b, 0x3a3a40],
    accent: [0x1f1f24, 0xf1ece2], skin: SKIN, hair: HAIR_DARK,
  },
  oltaci: {
    // top: fishing vest, top2: shirt, accent: bait bucket
    top: [0x6f7a3e, 0x5b4a36, 0x2b3f63, 0x8a7a6a], top2: [0x9a3a3a, 0x3a4a7a, 0xefe3c8, 0x6f7a3e], bottom: [0xb8a57a, 0x5b4a36, 0x5a5a55],
    accent: [0xd9a63a, 0x2f9e9a, 0xe0694f], skin: SKIN.slice(1, 5), hair: HAIR_GREY,
  },
};
// Kids are genc_m in school colours, scaled down.
const KID: Record<(typeof SLOTS)[number], number[]> = {
  top: [0x2b3f63, 0xc0392b, 0xd9a63a, 0x8fbfd6, 0x2f9e9a, 0xe0694f], top2: [0xf1ece2, 0x2b3f63],
  bottom: [0x2b3f63, 0x3a3a40, 0x3e5a80], accent: [0xc0392b, 0xd9a63a, 0x2f9e9a, 0xe0694f, 0xd98a93], skin: SKIN, hair: HAIR_DARK,
};

const tmpColor = new THREE.Color();
// Six linear colours (18 floats) for one person.
export function pickLook(arch: Archetype, kid: boolean, rand: () => number, out: Float32Array = new Float32Array(18)): Float32Array {
  const L = kid ? KID : LOOKS[arch];
  const pick = (a: number[]) => a[Math.floor(rand() * a.length)];
  let top = 0;
  SLOTS.forEach((s, i) => {
    let hex = L[s].length ? pick(L[s]) : top; // business: trousers match the jacket
    if (s === 'top') top = hex;
    tmpColor.setHex(hex);
    out.set([tmpColor.r, tmpColor.g, tmpColor.b], i * 3);
  });
  return out;
}

// ---------- baking ----------
type ClipInfo = { row: number; frames: number; duration: number; loop: boolean };
type Rig = { boneTex: THREE.DataTexture; clips: Record<Clip, ClipInfo>; geos: Map<string, THREE.BufferGeometry> }; // <arch>, <arch>_lod
let rigs: Promise<Record<'m' | 'f', Rig>> | null = null;
// Meshes that join the scene once their GLBs arrive; main.ts waits for these before precompiling shaders, so their
// first appearance on screen doesn't compile mid-drive.
export const pendingPedMeshes: Promise<unknown>[] = [];

function loadRigs() {
  rigs ??= Promise.all((['m', 'f'] as const).map((k) => new GLTFLoader().loadAsync(`${import.meta.env.BASE_URL}models/people/people_${k}.glb`).then((g) => bake(g, HEIGHT[k]))))
    .then(([m, f]) => {
      // Both rigs in one bone texture (f's rows below m's), so one draw can hold every archetype.
      const [a, b] = [m.boneTex.image, f.boneTex.image];
      const w = Math.max(a.width, b.width);
      const data = new Float32Array(w * (a.height + b.height) * 4);
      for (const [img, y0] of [[a, 0], [b, a.height]] as const) {
        const src = img.data as Float32Array;
        for (let y = 0; y < img.height; y++) data.set(src.subarray(y * img.width * 4, (y + 1) * img.width * 4), (y0 + y) * w * 4);
      }
      const boneTex = new THREE.DataTexture(data, w, a.height + b.height, THREE.RGBAFormat, THREE.FloatType);
      boneTex.needsUpdate = true;
      for (const c of Object.values(f.clips)) c.row += a.height;
      m.boneTex.dispose();
      f.boneTex.dispose();
      m.boneTex = f.boneTex = boneTex;
      return { m, f };
    });
  return rigs;
}

const isPart = (name: string) => (ARCHETYPES as readonly string[]).includes(name.replace(/_lod$/, ''));

function bake(gltf: { scene: THREE.Group; animations: THREE.AnimationClip[] }, height: number): Rig {
  const root = gltf.scene;
  root.updateMatrixWorld(true);
  const skinned: THREE.SkinnedMesh[] = [];
  root.traverse((o) => {
    if ((o as THREE.SkinnedMesh).isSkinnedMesh) skinned.push(o as THREE.SkinnedMesh);
  });
  const skel = skinned[0].skeleton;
  const bones = skel.bones;
  const nb = bones.length;
  const bindMatrix = skinned[0].bindMatrix;
  const mixer = new THREE.AnimationMixer(root);
  const clips = {} as Record<Clip, ClipInfo>;
  let rows = 0;
  const byName = new Map(gltf.animations.map((c) => [c.name, c]));
  for (const name of CLIPS) {
    const c = byName.get(name)!;
    const frames = Math.max(2, Math.round(c.duration * FPS) + 1);
    clips[name] = { row: rows, frames, duration: c.duration, loop: LOOPED[name] };
    rows += frames;
  }
  const data = new Float32Array(nb * 3 * 4 * rows);
  const m = new THREE.Matrix4();
  const norm = new THREE.Matrix4();
  // Normalise from the idle rest pose: feet on y = 0, standing `height` tall.
  const sample = (clip: Clip, t: number, write: (b: number, mat: THREE.Matrix4) => void) => {
    mixer.stopAllAction();
    const action = mixer.clipAction(byName.get(clip)!);
    action.setLoop(THREE.LoopOnce, 1); // t = duration must give the last key, not wrap to the first
    action.clampWhenFinished = true;
    action.play();
    mixer.setTime(t);
    root.updateMatrixWorld(true);
    for (let b = 0; b < nb; b++) write(b, m.multiplyMatrices(bones[b].matrixWorld, skel.boneInverses[b]).multiply(bindMatrix));
  };
  const boneIndex = new Map(bones.map((b, i) => [b.name, i]));
  const groups = new Map<string, THREE.SkinnedMesh[]>();
  for (const sm of skinned) {
    const holder = sm.parent && !(sm.parent as THREE.Object3D & { isBone?: boolean }).isBone && sm.parent !== root ? sm.parent.name : sm.name;
    const key = isPart(holder) ? holder : sm.name.replace(/_\d+$/, '');
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(sm);
  }
  {
    // The plain young adult of the rig (no hat, tray or scarf) sets the scale.
    const ref = [...groups].find(([k]) => k === 'genc_m' || k === 'genc_f')![1];
    const mats: THREE.Matrix4[] = [];
    sample('idle', 0, (b, mat) => (mats[b] = mat.clone()));
    let lo = Infinity;
    let hi = -Infinity;
    const v = new THREE.Vector3();
    for (const part of ref) {
      const pos = part.geometry.attributes.position;
      const si = part.geometry.attributes.skinIndex;
      for (let i = 0; i < pos.count; i++) {
        v.fromBufferAttribute(pos, i).applyMatrix4(mats[boneIndex.get(part.skeleton.bones[si.getX(i)].name)!]);
        lo = Math.min(lo, v.y);
        hi = Math.max(hi, v.y);
      }
    }
    const s = height / (hi - lo);
    norm.makeScale(s, s, s).setPosition(0, -lo * s, 0);
  }
  const e = new THREE.Matrix4();
  for (const name of CLIPS) {
    const info = clips[name];
    for (let f = 0; f < info.frames; f++) {
      const t = (f / (info.frames - 1)) * info.duration;
      sample(name, t, (b, mat) => {
        e.multiplyMatrices(norm, mat);
        const o = ((info.row + f) * nb * 3 + b * 3) * 4;
        const el = e.elements; // column-major; store rows 0..2
        data.set([el[0], el[4], el[8], el[12], el[1], el[5], el[9], el[13], el[2], el[6], el[10], el[14]], o);
      });
    }
  }
  mixer.stopAllAction();
  const boneTex = new THREE.DataTexture(data, nb * 3, rows, THREE.RGBAFormat, THREE.FloatType);
  boneTex.needsUpdate = true;

  // One geometry per archetype: the primitives (one per material) merged, colour + slot per vertex, the two
  // strongest bone weights.
  const geos = new Map<string, THREE.BufferGeometry>();
  for (const [arch, parts] of groups) {
    if (!isPart(arch)) continue;
    let n = 0;
    let ni = 0;
    for (const p of parts) {
      n += p.geometry.attributes.position.count;
      ni += p.geometry.index ? p.geometry.index.count : p.geometry.attributes.position.count;
    }
    const position = new Float32Array(n * 3);
    const normal = new Float32Array(n * 3);
    const color = new Float32Array(n * 3);
    const slot = new Float32Array(n);
    const bonesAttr = new Float32Array(n * 2);
    const weight = new Float32Array(n);
    const index = new Uint32Array(ni);
    let vo = 0;
    let io = 0;
    for (const p of parts) {
      const g = p.geometry;
      const matName = (p.material as THREE.Material).name;
      const s = SLOTS.indexOf(matName as (typeof SLOTS)[number]) + 1;
      if (!s) tmpColor.setHex(parseInt(matName.startsWith('c_') ? matName.slice(2) : '2a2420', 16));
      const remap = p.skeleton.bones.map((b) => boneIndex.get(b.name) ?? 0);
      const P = g.attributes.position;
      const N = g.attributes.normal;
      const J = g.attributes.skinIndex;
      const W = g.attributes.skinWeight;
      // bind pose: the arm lies along x with the rod running from the hand toward the body; turning it about y moves
      // its tip forward (+z), which stays forward when the arm hangs down
      const rod = arch.startsWith('oltaci') && matName === ROD_MAT;
      let bx = Infinity, bz = 0;
      if (rod) for (let i = 0; i < P.count; i++) if (P.getX(i) < bx) [bx, bz] = [P.getX(i), P.getZ(i)];
      const c = Math.cos(ROD_TILT), sn = Math.sin(ROD_TILT);
      const turn = (x: number, z: number, ox: number, oz: number) => [ox + (x - ox) * c - (z - oz) * sn, oz + (x - ox) * sn + (z - oz) * c];
      for (let i = 0; i < P.count; i++) {
        const k = vo + i;
        const [px, pz] = rod ? turn(P.getX(i), P.getZ(i), bx, bz) : [P.getX(i), P.getZ(i)];
        const [nx, nz] = rod ? turn(N.getX(i), N.getZ(i), 0, 0) : [N.getX(i), N.getZ(i)];
        position.set([px, P.getY(i), pz], k * 3);
        normal.set([nx, N.getY(i), nz], k * 3);
        color.set(s ? [1, 1, 1] : [tmpColor.r, tmpColor.g, tmpColor.b], k * 3);
        slot[k] = s;
        // two strongest influences (the build limits to two already)
        const ws = [W.getX(i), W.getY(i), W.getZ(i), W.getW(i)];
        const js = [J.getX(i), J.getY(i), J.getZ(i), J.getW(i)];
        const order = [0, 1, 2, 3].sort((a, b) => ws[b] - ws[a]);
        const w0 = ws[order[0]];
        const w1 = ws[order[1]];
        bonesAttr[k * 2] = remap[js[order[0]]];
        bonesAttr[k * 2 + 1] = remap[js[order[1]]];
        weight[k] = w0 + w1 > 0 ? w0 / (w0 + w1) : 1;
      }
      const I = g.index;
      const cnt = I ? I.count : P.count;
      for (let i = 0; i < cnt; i++) index[io + i] = vo + (I ? I.getX(i) : i);
      vo += P.count;
      io += cnt;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(position, 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(color, 3));
    geo.setAttribute('pedSlot', new THREE.BufferAttribute(slot, 1));
    geo.setAttribute('pedBones', new THREE.BufferAttribute(bonesAttr, 2));
    geo.setAttribute('pedW', new THREE.BufferAttribute(weight, 1));
    geo.setIndex(new THREE.BufferAttribute(index, 1));
    geos.set(arch, geo);
  }
  return { boneTex, clips, geos };
}

// ---------- shader ----------
// The instance's data row is its BatchedMesh instance id (three's batching chunks declare getIndirectIndex).
const SKIN_GLSL = /* glsl */ `
uniform highp sampler2D pedBoneTex;
uniform highp sampler2D pedInstTex;
attribute vec2 pedBones;
attribute float pedW;
attribute float pedSlot;
mat4 pedBone(float row, float b) {
  ivec2 p = ivec2(int(b) * 3, int(row));
  vec4 r0 = texelFetch(pedBoneTex, p, 0);
  vec4 r1 = texelFetch(pedBoneTex, p + ivec2(1, 0), 0);
  vec4 r2 = texelFetch(pedBoneTex, p + ivec2(2, 0), 0);
  return mat4(r0.x, r1.x, r2.x, 0.0, r0.y, r1.y, r2.y, 0.0, r0.z, r1.z, r2.z, 0.0, r0.w, r1.w, r2.w, 1.0);
}
mat4 pedSample(vec4 a) { // rows a.x / a.y, blend a.z
  mat4 m0 = pedBone(a.x, pedBones.x) * pedW + pedBone(a.x, pedBones.y) * (1.0 - pedW);
  if (a.z < 0.001) return m0;
  mat4 m1 = pedBone(a.y, pedBones.x) * pedW + pedBone(a.y, pedBones.y) * (1.0 - pedW);
  return m0 * (1.0 - a.z) + m1 * a.z;
}
mat4 pedSkin(int id) {
  vec4 a = texelFetch(pedInstTex, ivec2(0, id), 0);
  vec4 b = texelFetch(pedInstTex, ivec2(1, id), 0);
  mat4 m = pedSample(vec4(a.xyz, 0.0));
  if (a.w > 0.001) m = m * (1.0 - a.w) + pedSample(vec4(b.xyz, 0.0)) * a.w;
  return m;
}
`;

function inject(shader: THREE.WebGLProgramParametersWithUniforms, u: { pedBoneTex: THREE.IUniform; pedInstTex: THREE.IUniform }, lit: boolean) {
  shader.uniforms.pedBoneTex = u.pedBoneTex;
  shader.uniforms.pedInstTex = u.pedInstTex;
  let vs = shader.vertexShader.replace('#include <common>', `#include <common>\n${SKIN_GLSL}`);
  if (lit) {
    vs = vs
      .replace('#include <beginnormal_vertex>', 'mat4 pedSk = pedSkin(pedId);\nvec3 objectNormal = mat3(pedSk) * vec3(normal);')
      .replace('#include <begin_vertex>', 'vec3 transformed = (pedSk * vec4(position, 1.0)).xyz;')
      .replace(
        '#include <color_vertex>',
        // vColor is vec4 in r186 (vec3 in older three): write .rgb only. `color` is our vec3 attribute.
        `int pedId = int(getIndirectIndex(gl_DrawID));
vColor = vec4(1.0);
vColor.rgb = color.rgb;
if (pedSlot > 0.5) vColor.rgb = texelFetch(pedInstTex, ivec2(1 + int(pedSlot + 0.5), pedId), 0).rgb;`,
      );
  } else {
    vs = vs.replace('#include <begin_vertex>', 'vec3 transformed = (pedSkin(int(getIndirectIndex(gl_DrawID))) * vec4(position, 1.0)).xyz;');
  }
  shader.vertexShader = vs;
}

// ---------- crowd renderer ----------
export type PedPose = {
  arch: Archetype;
  kid: boolean;
  x: number; y: number; z: number;
  yaw: number; // 0 = facing +Z
  pitch: number; // tumble (rad about the ped's right axis)
  roll: number;
  clipA: Clip; tA: number; // seconds into the clip (looped clips wrap, others clamp; negative = from the end)
  clipB: Clip; tB: number;
  mix: number; // 0 = A, 1 = B
  look: Float32Array; // pickLook()
};

export interface PedCrowd {
  /** The first n poses; people farther than LOD_DIST from (camX, camZ) get the decimated mesh, no shadow. */
  draw(poses: readonly PedPose[], n: number, camX?: number, camZ?: number): void;
  readonly drawCalls: number; // meshes drawn last frame
}

export function createPedCrowd(scene: THREE.Scene, capacity: number, shadows = QUALITY.agentShadows): PedCrowd {
  // Two BatchedMeshes, `capacity` instances each: near (full meshes, shadows) and far (decimated, no shadow). Every
  // frame the first n instances of each get this frame's people; the rest are hidden.
  type Batch = {
    mesh: THREE.BatchedMesh; inst: THREE.DataTexture; data: Float32Array;
    geo: Partial<Record<Archetype, number>>; geoAt: Int32Array; n: number; shown: number;
  };
  let near: Batch | null = null;
  let far: Batch | null = null;
  let rigs: Record<'m' | 'f', Rig> | null = null;
  const loaded = loadRigs().then((r) => {
    rigs = r;
    const batch = (lod: boolean): Batch | null => {
      const geos = ARCHETYPES.flatMap((a) => {
        const m = GEO_OF[a] ?? a;
        const g = r[RIG_OF[a]].geos.get(lod ? `${m}_lod` : m);
        return g ? [[a, g] as const] : [];
      });
      if (!geos.length) return null;
      let nv = 0;
      let ni = 0;
      for (const [, g] of geos) {
        nv += g.attributes.position.count;
        ni += g.index!.count;
      }
      const data = new Float32Array(INST_TEXELS * 4 * capacity);
      const inst = new THREE.DataTexture(data, INST_TEXELS, capacity, THREE.RGBAFormat, THREE.FloatType);
      const u = { pedBoneTex: { value: r.m.boneTex }, pedInstTex: { value: inst } };
      const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0 });
      mat.onBeforeCompile = (s) => inject(s, u, true);
      mat.customProgramCacheKey = () => 'ped-lit';
      const mesh = new THREE.BatchedMesh(capacity, nv, ni, mat);
      const depth = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
      depth.onBeforeCompile = (s) => inject(s, u, false);
      depth.customProgramCacheKey = () => 'ped-depth';
      mesh.customDepthMaterial = depth;
      const dist = new THREE.MeshDistanceMaterial(); // point-light shadows, if any light casts them
      dist.onBeforeCompile = (sh) => inject(sh, u, false);
      dist.customProgramCacheKey = () => 'ped-dist';
      mesh.customDistanceMaterial = dist;
      const geo: Batch['geo'] = {};
      for (const [a, g] of geos) geo[a] = mesh.addGeometry(g);
      const first = geo[geos[0][0]]!;
      for (let k = 0; k < capacity; k++) mesh.setVisibleAt(mesh.addInstance(first), false);
      mesh.frustumCulled = false; // instances roam the map; a stale bound would cull them
      mesh.perObjectFrustumCulled = false; // bounds are the raw rig's, not the skinned, scaled person
      mesh.sortObjects = false;
      mesh.castShadow = shadows && !lod;
      mesh.receiveShadow = true;
      mesh.visible = false;
      scene.add(mesh);
      return { mesh, inst, data, geo, geoAt: new Int32Array(capacity).fill(first), n: 0, shown: 0 };
    };
    near = batch(false);
    far = batch(true);
  });
  pendingPedMeshes.push(loaded);

  const m = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const euler = new THREE.Euler(0, 0, 0, 'YXZ');
  const pos = new THREE.Vector3();
  const scl = new THREE.Vector3();
  const rowOf = (rig: Rig, clip: Clip, t: number, out: Float32Array, o: number) => {
    const c = rig.clips[clip];
    let u = t / c.duration;
    if (c.loop) u -= Math.floor(u);
    else u = u < 0 ? Math.max(0, 1 + u) : Math.min(u, 1);
    const f = u * (c.frames - 1);
    const f0 = Math.floor(f);
    out[o] = c.row + f0;
    out[o + 1] = c.row + Math.min(f0 + 1, c.loop ? c.frames - 1 : c.frames - 1);
    out[o + 2] = f - f0;
  };
  const finish = (b: Batch) => {
    for (let k = b.n; k < b.shown; k++) b.mesh.setVisibleAt(k, false);
    b.shown = b.n;
    b.mesh.visible = b.n > 0;
    if (b.n) b.inst.needsUpdate = true;
  };
  let calls = 0;

  return {
    get drawCalls() {
      return calls;
    },
    draw(poses, n, camX, camZ) {
      if (!near || !rigs) return;
      near.n = 0;
      if (far) far.n = 0;
      for (let i = 0; i < n; i++) {
        const p = poses[i];
        const isFar = camX !== undefined && camZ !== undefined && (p.x - camX) ** 2 + (p.z - camZ) ** 2 > LOD_DIST * LOD_DIST;
        const b: Batch = isFar && far && far.geo[p.arch] !== undefined ? far : near;
        const g = b.geo[p.arch];
        if (g === undefined || b.n >= capacity) continue;
        const k = b.n++;
        if (b.geoAt[k] !== g) b.mesh.setGeometryIdAt(k, (b.geoAt[k] = g));
        if (k >= b.shown) b.mesh.setVisibleAt(k, true);
        euler.set(p.pitch, p.yaw, p.roll);
        q.setFromEuler(euler);
        const s = p.kid ? KID_SCALE : 1;
        m.compose(pos.set(p.x, p.y, p.z), q, scl.set(s, s, s));
        b.mesh.setMatrixAt(k, m);
        const rig = rigs[RIG_OF[p.arch]];
        const o = k * INST_TEXELS * 4;
        rowOf(rig, p.clipA, p.tA, b.data, o);
        b.data[o + 3] = p.mix;
        rowOf(rig, p.clipB, p.tB, b.data, o + 4);
        for (let c = 0; c < 6; c++) {
          b.data[o + 8 + c * 4] = p.look[c * 3];
          b.data[o + 9 + c * 4] = p.look[c * 3 + 1];
          b.data[o + 10 + c * 4] = p.look[c * 3 + 2];
        }
      }
      finish(near);
      if (far) finish(far);
      calls = (near.n ? 1 : 0) + (far?.n ? 1 : 0);
    },
  };
}

// Simit carts: a static prop, one InstancedMesh (fixed colours from the GLB's c_RRGGBB materials).
export function createCartMesh(scene: THREE.Scene, spots: readonly { x: number; y: number; z: number; yaw: number }[]) {
  const loaded = new GLTFLoader().loadAsync(`${import.meta.env.BASE_URL}models/people/simit_cart.glb`).then((g) => {
    const parts: { geo: THREE.BufferGeometry; hex: number }[] = [];
    g.scene.updateMatrixWorld(true);
    g.scene.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const name = (mesh.material as THREE.Material).name;
      parts.push({ geo: mesh.geometry.clone().applyMatrix4(mesh.matrixWorld), hex: parseInt(name.slice(2), 16) || 0x888888 });
    });
    let n = 0;
    for (const p of parts) n += p.geo.attributes.position.count;
    const geo = new THREE.BufferGeometry();
    const position = new Float32Array(n * 3);
    const normal = new Float32Array(n * 3);
    const color = new Float32Array(n * 3);
    const index: number[] = [];
    let vo = 0;
    for (const p of parts) {
      const P = p.geo.attributes.position;
      const N = p.geo.attributes.normal;
      tmpColor.setHex(p.hex);
      for (let i = 0; i < P.count; i++) {
        position.set([P.getX(i), P.getY(i), P.getZ(i)], (vo + i) * 3);
        normal.set([N.getX(i), N.getY(i), N.getZ(i)], (vo + i) * 3);
        color.set([tmpColor.r, tmpColor.g, tmpColor.b], (vo + i) * 3);
      }
      const I = p.geo.index;
      for (let i = 0; i < (I ? I.count : P.count); i++) index.push(vo + (I ? I.getX(i) : i));
      vo += P.count;
    }
    geo.setAttribute('position', new THREE.BufferAttribute(position, 3));
    geo.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(color, 3));
    geo.setIndex(index);
    const mesh = new THREE.InstancedMesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7 }), Math.max(1, spots.length));
    mesh.count = spots.length;
    mesh.castShadow = QUALITY.agentShadows;
    mesh.receiveShadow = true;
    const m = new THREE.Matrix4();
    spots.forEach((s, i) => mesh.setMatrixAt(i, m.makeRotationY(s.yaw).setPosition(s.x, s.y, s.z)));
    mesh.computeBoundingSphere();
    scene.add(mesh);
  });
  pendingPedMeshes.push(loaded);
}
