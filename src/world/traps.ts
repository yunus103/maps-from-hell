import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import type { BlockerKind, RoadEdge, Traps } from '../game/types';
import { textureSoon } from '../bootAssets';
import { MeshBuilder } from '../meshBuilder';
import { lightHooks, PRESETS } from '../lighting';
import { worldMaterial } from '../palette';
import { staticCastersChanged } from '../shadowCache';
import { agentMaterial, CAR_VARIANTS, createInstanced, sedanGeometry } from './agentMesh';
import { buildPiece, type SetPiece } from './blockers';
import { MAP_DIR } from './mapSelect';
import type { WorldGraph } from './roadGraph';
import { blockerT, closeStreets, withMurals } from './trapLayout';

// The painted street (Wile E. Coyote): a wall across the street carrying the real view of that same street beyond
// it. Murals stand only at authored spots (muralSpots.json, kept out of city.json because the map export rewrites
// that), each with its own render by the game itself (tools/map/render_mural.py ->
// public/map/<map>/murals/<id>.webp; run it again when the map changes): exact from the chase camera of a car
// approaching in its lane 14 m before the wall, one render per direction side by side. The render spans building line
// to building line, so the painted curbs land on the real ones, and its sky is cut out: the wall's top edge is the
// painted rooflines against the game's sky. It holds the light of the street by day with the haze beyond the wall, so
// the paint is unlit here and only follows the time of day (tint). GAIN: the light that the image's white stands for.
// MURAL.h must match H in the render script.
const MURAL = { h: 12, d: 0.3 };
const GAIN = 1.3;
const PIER = { w: 0.45, h: 4.6 };
const FOOT = 0.2; // m of bare wall below the paint
// Light on an upward white surface (sun + sky fill, per channel): the render's daylight is 1.
const sky = new THREE.Color();
const lightOn = (p: typeof PRESETS.day, sunY: number, out: THREE.Color) =>
  out.set(p.sunColor).multiplyScalar(p.sunIntensity * Math.max(sunY, 0)).add(sky.set(p.hemiSky).multiplyScalar(p.hemiIntensity));
const DAYLIGHT = lightOn(PRESETS.day, Math.sin((PRESETS.day.sunElevation * Math.PI) / 180), new THREE.Color());
const tint = new THREE.Color(GAIN, GAIN, GAIN);
const muralMats = new Map<string, THREE.MeshBasicMaterial>();
lightHooks.push((p, sunDir) => {
  lightOn(p, sunDir.y, tint);
  tint.setRGB((GAIN * tint.r) / DAYLIGHT.r, (GAIN * tint.g) / DAYLIGHT.g, (GAIN * tint.b) / DAYLIGHT.b);
  for (const m of muralMats.values()) m.color.copy(tint);
});

function muralMaterial(id: string) {
  let mat = muralMats.get(id);
  if (mat) return mat;
  const tex = textureSoon(`${import.meta.env.BASE_URL}${MAP_DIR}murals/${id}.webp`, 'transparent'); // the alpha test drops it
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  // The render has no tone mapping: the game's is the only one applied.
  mat = new THREE.MeshBasicMaterial({ map: tex, color: tint, alphaTest: 0.5 });
  muralMats.set(id, mat);
  return mat;
}

function buildMural(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph, e: RoadEdge, t: number, id: string): SetPiece {
  const half = e.width / 2 + graph.map.sidewalk;
  const at = graph.sample(e.id, t);
  const yaw = Math.atan2(at.dirX, at.dirZ); // local z along the street, x across
  const frame = new THREE.Matrix4().makeTranslation(at.x, at.y, at.z).multiply(new THREE.Matrix4().makeRotationY(yaw));
  const { h, d } = MURAL;
  const mb = new MeshBuilder();
  mb.boxIn(frame, -half, half, -0.4, FOOT, -d - 0.05, d + 0.05, 'concrete'); // the one thing an attentive driver sees in time
  // brick piers where the wall meets the building lines, capped: the wall reads as built, not as a billboard
  for (const s of [-1, 1]) {
    const x0 = s < 0 ? -half : half - PIER.w;
    mb.boxIn(frame, x0, x0 + PIER.w, 0, PIER.h, -d - 0.06, d + 0.06, 'kiremit');
    mb.boxIn(frame, x0 - 0.05, x0 + PIER.w + 0.05, PIER.h, PIER.h + 0.14, -d - 0.1, d + 0.1, 'trim');
  }
  const mesh = new THREE.Mesh(mb.build(), worldMaterial);
  mesh.castShadow = mesh.receiveShadow = true;

  // One quad per face, each showing its own half of the image: the left half is what a car driving along +z (a->b)
  // sees, the right half the other way. The viewer's right is -x on the -z face and +x on the +z face.
  const pos: number[] = [];
  const uv: number[] = [];
  const idx: number[] = [];
  for (const s of [-1, 1]) {
    const z = s * d;
    const base = pos.length / 3;
    const [u0, u1] = s < 0 ? [0.5, 0] : [0.5, 1]; // u at x = -half and at x = +half
    pos.push(-half, 0, z, half, 0, z, half, h, z, -half, h, z);
    uv.push(u0, 1, u1, 1, u1, 0, u0, 0); // v runs down the picture (bootAssets.ts)
    if (s > 0) idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    else idx.push(base, base + 2, base + 1, base, base + 3, base + 2);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.applyMatrix4(frame);
  g.computeVertexNormals();
  const paint = new THREE.Mesh(g, muralMaterial(id));
  paint.castShadow = true;
  mesh.add(paint); // the wall mesh sits at the origin (world-space builder): the child hides and shows with it

  const collider = world.createCollider(
    RAPIER.ColliderDesc.cuboid(half, h / 2, d + 0.05)
      .setTranslation(at.x, at.y + h / 2, at.z)
      .setRotation({ x: 0, y: Math.sin(yaw / 2), z: 0, w: Math.cos(yaw / 2) })
      .setFriction(0.2),
  );
  collider.setEnabled(false);
  mesh.visible = false;
  mesh.name = 'trap-mural';
  scene.add(mesh);
  return { mesh, collider };
}

// Set pieces are built the first time a layout uses them, at that layout's spot, and kept for later layouts.
// reroll only flips visibility, colliders and edge fields once a piece exists. The new ones
// near where a drive starts are built at once, the others one by one, nearest first.
const SOON = 60; // m: seconds of driving, for the frames the others take
const IN_SIGHT = 150; // m
const EVERY = 3; // frames
const CARS = 48; // vehicles in the set pieces that are up, a quarter of them of each model
export function createTraps(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph): Traps {
  // Never shown: the shader warm-up compiles the murals' program with it. The first real one is built as a drive starts.
  const blank = new THREE.DataTexture(new Uint8Array(4), 1, 1);
  blank.colorSpace = THREE.SRGBColorSpace;
  blank.needsUpdate = true;
  const warm = new THREE.Mesh(new THREE.PlaneGeometry(0.01, 0.01), new THREE.MeshBasicMaterial({ map: blank, alphaTest: 0.5 }));
  warm.visible = false;
  warm.castShadow = true;
  warm.name = 'trap-warm';
  scene.add(warm);

  const list = withMurals(graph);
  const traps = list.map((c) => ({ c, edge: graph.edges[c.edge], built: new Map<BlockerKind, { t: number; piece: SetPiece }>() }));

  // The vehicles of the set pieces that are up: slots of the shared vehicle batch, which spreads the variants over them
  // (slot i draws variant i % n) and hides those scaled to nothing.
  const cars = createInstanced(sedanGeometry(false), agentMaterial(), CARS, true);
  const none = new THREE.Matrix4().makeScale(0, 0, 0);
  for (let i = 0; i < CARS; i++) cars.setMatrixAt(i, none);
  scene.add(cars);
  const slots = new Map<SetPiece, number[]>();
  const color = new THREE.Color();
  function show(p: SetPiece, on: boolean) {
    p.mesh.visible = on;
    p.collider.setEnabled(on);
    if (!p.cars || on === slots.has(p)) return;
    if (on) {
      const taken = new Set([...slots.values()].flat());
      slots.set(p, p.cars.flatMap((c) => {
        let i = CAR_VARIANTS.indexOf(c.variant);
        while (taken.has(i)) i += CAR_VARIANTS.length;
        if (i >= CARS) for (i = 0; taken.has(i); ) i++; // no more of that model: another one
        if (i >= CARS) return [];
        taken.add(i);
        cars.setMatrixAt(i, c.at);
        cars.setColorAt(i, color.setHex(c.color));
        return [i];
      }));
    } else {
      for (const i of slots.get(p)!) cars.setMatrixAt(i, none);
      slots.delete(p);
    }
    cars.instanceMatrix.needsUpdate = true;
    if (cars.instanceColor) cars.instanceColor.needsUpdate = true;
  }

  function dispose(p: SetPiece) {
    show(p, false);
    scene.remove(p.mesh);
    p.mesh.traverse((o) => {
      if (o instanceof THREE.Mesh) o.geometry.dispose();
    });
    world.removeCollider(p.collider, false);
  }

  function piece(i: number, kind: BlockerKind, t: number): SetPiece {
    const { edge, built } = traps[i];
    const have = built.get(kind);
    if (have && have.t === t) return have.piece;
    if (have) dispose(have.piece);
    const p = kind === 'mural' && traps[i].c.mural ? buildMural(scene, world, graph, edge, t, traps[i].c.mural) : buildPiece(scene, world, graph, edge, t, kind);
    built.set(kind, { t, piece: p });
    return p;
  }

  // Dev console: __mural.list() names the spots; __mural.force(id, 'ab' | 'ba') puts that spot's wall up now (the rest
  // of the layout stays) and returns the car pose, in its lane, from which the chase camera sees that face 14 m out.
  // __mural.close(edge, kind, face, carBack) puts any set piece up and returns a pose on the street, any distance before
  // it; __mural.layout(seed) rerolls and lists what is closed, __mural.open() clears the streets.
  if (import.meta.env.DEV) {
    const stand = (i: number, kind: BlockerKind, t: number, face: 'ab' | 'ba', carBack: number, straight = false) => {
      const { edge, built } = traps[i];
      const p = piece(i, kind, t);
      for (const { piece: o } of built.values()) show(o, o === p);
      const at = graph.sample(edge.id, t);
      Object.assign(edge, { fake: true, blocker: kind, blockerT: t, blockerX: at.x, blockerZ: at.z });
      graph.refresh();
      const s = face === 'ab' ? 1 : -1; // travel along +dir (a->b) or against it
      const from = graph.sample(edge.id, t - (s * carBack) / edge.length);
      const lat = edge.oneWay ? 0 : edge.width / 4; // the right-hand lane, as the render
      const [dx, dz] = straight ? [at.dirX * s, at.dirZ * s] : [from.dirX * s, from.dirZ * s];
      const [x, z] = straight ? [at.x - dx * carBack, at.z - dz * carBack] : [from.x, from.z];
      return { x: x - dz * lat, z: z + dx * lat, heading: Math.atan2(dx, dz) };
    };
    const api = {
      list: () => traps.filter((tr) => tr.c.mural).map((tr) => ({ id: tr.c.mural, edge: tr.edge.id, t: +tr.c.t.toFixed(3), street: graph.map.edges[tr.edge.id]?.name })),
      force(id: string, face: 'ab' | 'ba' = 'ab', carBack = 8.1) {
        const i = traps.findIndex((tr) => tr.c.mural === id);
        return i < 0 ? null : stand(i, 'mural', traps[i].c.t, face, carBack, true);
      },
      close(edge: number, kind: BlockerKind, face: 'ab' | 'ba' = 'ab', carBack = 20) {
        const i = traps.findIndex((tr) => tr.edge.id === edge);
        return i < 0 ? null : stand(i, kind, kind === 'mural' ? traps[i].c.t : blockerT(graph, traps[i].c, traps[i].edge), face, carBack);
      },
      open: () => traps.forEach(({ built }) => built.forEach(({ piece: p }) => show(p, false))),
      layout(seed: number) {
        out.reroll(seed);
        return traps.filter((tr) => tr.edge.fake).map((tr) => ({ edge: tr.edge.id, kind: tr.edge.blocker, x: tr.edge.blockerX, z: tr.edge.blockerZ, street: graph.map.edges[tr.edge.id]?.name }));
      },
    };
    (window as unknown as { __mural: typeof api }).__mural = api;
  }

  let turn = 0;
  let missing: { d: number; build: () => void }[] = [];
  const extent = new THREE.Box3();
  const building = () => missing.length > 0 && missing[0].d < IN_SIGHT;
  const out: Traps = {
    building,
    reroll(seed, opening) {
      const mine = ++turn;
      missing = [];
      closeStreets(graph, list, seed, opening).forEach((closed, i) => {
        const { edge, built } = traps[i];
        const put = (active: SetPiece | null) => {
          for (const { piece: p } of built.values()) {
            if (p.mesh.visible !== (p === active)) staticCastersChanged(scene, extent.setFromObject(p.mesh));
            show(p, p === active);
          }
        };
        const have = closed && built.get(closed.kind);
        put(have && have.t === closed.t ? have.piece : null);
        if (!closed || have?.t === closed.t) return;
        const d = Math.min(...[graph.map.spawn, graph.map.ftue.spawn].map((s) => Math.hypot(s.x - edge.blockerX, s.z - edge.blockerZ)));
        const build = () => put(piece(i, closed.kind, closed.t));
        if (d < SOON) build();
        else missing.push({ d, build });
      });
      missing.sort((a, b) => a.d - b.d);
      let frame = 0;
      const next = () => {
        if (mine !== turn) return;
        if (frame++ % EVERY === 0 || building()) missing.shift()?.build();
        if (missing.length) requestAnimationFrame(next);
      };
      next();
    },
  };
  return out;
}
