// Shared pedestrian vocabulary (no three.js here: tools/pedSim.ts runs the brain headless).

import { kitKind } from './kitNames';

// kadin: kept as a mesh/look, no longer cast on its own (folded into genc_f / teyze variety, S7).
export const ARCHETYPES = ['teyze', 'amca', 'business', 'genc_m', 'genc_f', 'kadin', 'simitci', 'esnaf', 'taraftar', 'oltaci'] as const;
export type Archetype = (typeof ARCHETYPES)[number];
export const CLIPS = [
  'idle', 'walk', 'run', 'fall', 'dive', 'punch', 'clap', 'stop', 'angry', 'talk', 'startle', 'phone', 'walk_back', 'walk_carry', 'walk_phone', 'sit',
  'film', // phone held up at chest height, filming the player
] as const;
export type Clip = (typeof CLIPS)[number];

// Barks. `kind` is the sound cue the renderer already knows (fallback "hey"/bonk sfx while lines are unvoiced);
// `topic` picks the archetype's line set (src/game/npcLines.ts). A bark without a topic is sound only.
export type BarkKind = 'hey' | 'scream' | 'fist' | 'stop' | 'grumble' | 'simit';
export type BarkTopic = 'hit' | 'near' | 'horn' | 'pass' | 'stopTraffic' | 'gather' | 'argue';
export type PedBark = { kind: BarkKind; topic?: BarkTopic; arch: Archetype; kid: boolean; ped: number; x: number; z: number };
// Ground speed (m/s at 1× playback) of the locomotion clips for an adult: playback rate = speed / this.
export const CLIP_SPEED: Partial<Record<Clip, number>> = { walk: 0.9, walk_back: 0.9, walk_carry: 0.9, walk_phone: 0.9, run: 2.9 }; // measured on the Tripo-retargeted clips (S7)
export const KID_SCALE = 0.62;

// What the map's dressing tells the pedestrians (from public/map/city_layout.json kit instances): obstacles on the
// sidewalks, facade fronts, and the places people gather (simit carts, bus stops, tea-house stools and tables).
export type PedDressing = {
  obstacles: { x: number; z: number; r: number }[];
  facades: { x: number; z: number }[];
  simit: { x: number; z: number }[];
  bus: { x: number; z: number }[];
  stools: { x: number; y: number; z: number }[];
  tables: { x: number; z: number }[];
  counters: { x: number; y: number; z: number }[]; // tea counters: the waiter's base
  shops: { x: number; z: number }[]; // kit shop fronts: shopping goals
  market: { x: number; z: number }[]; // crates, rails, awnings: where the çarşı crowd gathers
};
const OBSTACLE_R: [RegExp, number][] = [
  [/^K_(lamp_street|bollard|bus_stop|bait_bucket|stool)/, 0.17], [/^K_(aframe|trash|pot_|bucket|jerrycans)/, 0.22],
  [/^K_(crate|sacks|elecbox|freezer|fisherman|oil_drum|tyre|engine|planter)/, 0.32], [/^K_(tea_table|chairs)/, 0.35],
  [/^K_tree/, 0.42], [/^K_(simit_cart|tup_cart|rail_|pallet|stall)/, 0.65], [/^K_(bench|scooter)/, 0.7], [/^K_bus_shelter/, 1.3],
];
// Street furniture without a collider as solid footprints (cutscene staging): a segment of half-length `hl` along the
// module's local X, thickened by `r`. Benches and stalls are long; the rest are OBSTACLE_R discs.
export type PropSolid = { x: number; y: number; z: number; ax: number; az: number; hl: number; r: number };
const LONG: [RegExp, number, number][] = [
  [/^K_bench/, 0.8, 0.35], [/^K_(stall|rail_)/, 1, 0.55], [/^K_tup_cart|^K_simit_cart/, 0.6, 0.5], [/^K_cat/, 0, 0.4], [/^K_scooter/, 0.7, 0.35],
  [/^K_pot_(?!hanging)/, 0, 0.35], // door pots: the plant leans out past the pedestrians' 0.22 m
  [/^K_crate_(stand|stack)/, 0.5, 0.45], // produce stands beside shop doors
];
export function propSolids(layout: { modules: string[]; instances: { m: number; p: [number, number, number]; r?: [number, number, number, number] }[] }): PropSolid[] {
  const out: PropSolid[] = [];
  const kinds = layout.modules.map((m) => {
    const name = kitKind(m);
    const long = LONG.find(([re]) => re.test(name));
    return { long, r: long ? long[2] : OBSTACLE_R.find(([re]) => re.test(name))?.[1] };
  });
  for (const i of layout.instances) {
    const { long, r } = kinds[i.m];
    if (r === undefined) continue;
    const [qx, qy, qz, qw] = i.r ?? [0, 0, 0, 1];
    // local +X rotated by the quaternion, flattened
    const ax = 1 - 2 * (qy * qy + qz * qz), az = 2 * (qx * qz - qw * qy);
    const n = Math.hypot(ax, az) || 1;
    out.push({ x: i.p[0], y: i.p[1], z: i.p[2], ax: ax / n, az: az / n, hl: long ? long[1] : 0, r });
  }
  return out;
}

// Sorts the layout's kit instances (module name + game-space position) into PedDressing.
export function dressingFromLayout(layout: { modules: string[]; instances: { m: number; p: [number, number, number] }[] }): PedDressing {
  type P = { x: number; y: number; z: number };
  const obstacles: PedDressing['obstacles'] = [];
  const facades: P[] = [], simit: P[] = [], bus: P[] = [], stools: P[] = [], tables: P[] = [], counters: P[] = [], shops: P[] = [], market: P[] = [];
  const kinds = layout.modules.map((m) => {
    const name = kitKind(m);
    const to: P[][] = [];
    if (/^K_(facade|shop|ground|dress_ground|corner)/.test(name)) to.push(facades);
    if (/^K_simit_cart/.test(name)) to.push(simit);
    if (/^K_bus_(stop|shelter)/.test(name)) to.push(bus);
    if (/^K_stool/.test(name)) to.push(stools);
    if (/^K_tea_counter/.test(name)) to.push(counters);
    if (/^K_shop_/.test(name)) to.push(shops);
    if (/^K_(crate|rail_(bags|carpets|lamps)|tup|awning|stall)/.test(name)) to.push(market);
    if (/^K_tea_table/.test(name)) to.push(tables);
    return { to, r: OBSTACLE_R.find(([re]) => re.test(name))?.[1] };
  });
  for (const i of layout.instances) {
    const { to, r } = kinds[i.m];
    const [x, y, z] = i.p;
    for (const list of to) list.push({ x, y, z });
    if (r !== undefined) obstacles.push({ x, z, r });
  }
  return { obstacles, facades, simit, bus, stools, tables, counters, shops, market };
}
