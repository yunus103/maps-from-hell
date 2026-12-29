// Finds invisible walls: walks over all ground a player can reach from the streets, and wherever something stops a car
// looks for a thing drawn there. Also: drawn things a car drives through, ground that is not where it is drawn, and
// places a car gets into but not out of.
//   node tools/runSim.mjs walls ['{"list": 200, "dir": "another/besiktas/"}']   (about 4 minutes)
import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';
import { loadMapWorld } from './mapWorld';

const CELL = 0.25; // m
const STEP_UP = 0.35; // m a car climbs; higher is a wall (wallDrive.ts measures it)
const DROP = 4; // m a car may fall and land
const ROOF = 1.3; // m of headroom
const WALL = 0.6; // m above the ground: a wall there is one
const SLIM = 3; // cells², the half width of the moto (0.36 m) around a blocked cell
const NEAR = 2; // cells a collider may stand out of what is drawn (0.5 m)
const SEEN = 40; // cm: anything drawn lower than this doesn't look like it stops a car
const BUMPER = [50, 110]; // cm: a thing drawn between these looks solid
const FLOAT = 25; // cm between the ground and its picture

export async function run(opts: { list?: number; dir?: string } = {}) {
  const t0 = Date.now();
  const { map, world, solids, addPosts, drawn } = await loadMapWorld(opts.dir);
  const xs = map.nodes.map((n) => n.x), zs = map.nodes.map((n) => n.z);
  const pad = 80;
  const X0 = Math.min(...xs) - pad, Z0 = Math.min(...zs) - pad;
  const W = Math.ceil((Math.max(...xs) + pad - X0) / CELL), H = Math.ceil((Math.max(...zs) + pad - Z0) / CELL);
  const at = (x: number, z: number) => Math.floor((z - Z0) / CELL) * W + Math.floor((x - X0) / CELL);
  const px = (c: number) => X0 + ((c % W) + 0.5) * CELL, pz = (c: number) => Z0 + (Math.floor(c / W) + 0.5) * CELL;
  const SIDES = [1, -1, W, -W];
  const border = (c: number) => c < 3 * W || c > (H - 3) * W || c % W < 3 || c % W > W - 4;

  // ---- Ground: spreads from the streets as long as the next step is one a car can take.
  const ground = new Float32Array(W * H).fill(NaN); // of free cells; of blocked ones: where the car stands that hits them
  const state = new Uint8Array(W * H); // 1 free, 2 blocked
  const blocker = new Map<number, { name: string; up: number }>();
  const ray = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: -1, z: 0 });
  const across = SIDES.map((d) => new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: d === 1 ? 1 : d === -1 ? -1 : 0, y: 0, z: d === W ? 1 : d === -W ? -1 : 0 }));
  const queue: number[] = [];
  const seeds: number[] = [];
  const floor = (x: number, z: number, y: number) => {
    ray.origin = { x, y: y + ROOF, z };
    return world.castRay(ray, ROOF + DROP, true);
  };
  for (const e of map.edges) {
    for (let i = 1; i < e.pts.length; i++) {
      const [a, b] = [e.pts[i - 1], e.pts[i]];
      const n = Math.ceil(Math.hypot(b[0] - a[0], b[2] - a[2]) / 2);
      for (let k = 0; k <= n; k++) {
        const [x, y, z] = a.map((v, j) => v + ((b[j] - v) * k) / n);
        const c = at(x, z);
        if (state[c]) continue;
        const hit = floor(px(c), pz(c), y);
        if (!hit || hit.timeOfImpact < ROOF - 0.5) continue;
        state[c] = 1;
        ground[c] = y + ROOF - hit.timeOfImpact;
        queue.push(c);
        seeds.push(c);
      }
    }
  }
  for (let i = 0; i < queue.length; i++) {
    const c = queue[i], g = ground[c];
    if (border(c)) continue;
    for (let k = 0; k < 4; k++) {
      const o = c + SIDES[k];
      if (state[o] === 1) continue;
      // Not every house is solid inside: its wall counts, not only its top.
      across[k].origin = { x: px(c), y: g + WALL, z: pz(c) };
      const wall = world.castRay(across[k], CELL, true);
      if (wall) {
        if (state[o]) continue;
        const s = solids.get(wall.collider.handle)!;
        state[o] = 2;
        ground[o] = g;
        blocker.set(o, { name: s.name, up: s.top - g });
        continue;
      }
      const hit = floor(px(o), pz(o), g);
      if (!hit) continue;
      const y = g + ROOF - hit.timeOfImpact;
      if (y - g > STEP_UP) {
        if (state[o]) continue;
        const s = solids.get(hit.collider.handle)!;
        state[o] = 2;
        ground[o] = g;
        blocker.set(o, { name: s.name, up: (hit.timeOfImpact ? y : s.top) - g });
      } else {
        state[o] = 1;
        ground[o] = y;
        blocker.delete(o);
        queue.push(o);
      }
    }
  }
  const free = queue.length;
  const clock = (what: string) => console.log(`  ${what}: ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  clock('ground');

  // ---- Street clutter, straight into the grid.
  const q = new THREE.Quaternion(), v = new THREE.Vector3();
  const standing = addPosts();
  for (const { name, collider } of standing) {
    const p = collider.translation(), h = collider.halfExtents()!, r = Math.hypot(h.x, h.z) + CELL;
    q.copy(collider.rotation() as THREE.Quaternion).invert();
    for (let z = p.z - r; z <= p.z + r; z += CELL) {
      for (let x = p.x - r; x <= p.x + r; x += CELL) {
        const c = at(x, z);
        if (!(c >= 0 && c < W * H) || state[c] !== 1) continue;
        v.set(px(c) - p.x, 0, pz(c) - p.z).applyQuaternion(q);
        if (Math.abs(v.x) > h.x + CELL / 2 || Math.abs(v.z) > h.z + CELL / 2) continue;
        if (p.y - h.y > ground[c] + ROOF || p.y + h.y < ground[c] + STEP_UP) continue;
        state[c] = 2;
        blocker.set(c, { name, up: p.y + h.y - ground[c] });
      }
    }
  }

  // ---- Where the middle of a moto gets: out from the streets, and from where back to them.
  const tight = new Uint8Array(W * H);
  for (const c of blocker.keys()) {
    if (border(c)) continue;
    for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) if (i * i + j * j <= SLIM) tight[c + j * W + i] = 1;
  }
  const flood = (back: boolean) => {
    const seen = new Uint8Array(W * H);
    const todo = seeds.filter((c) => state[c] === 1 && !tight[c]);
    for (const c of todo) seen[c] = 1;
    for (let i = 0; i < todo.length; i++) {
      const c = todo[i];
      if (border(c)) continue;
      for (const d of SIDES) {
        const o = c + d;
        if (seen[o] || state[o] !== 1 || tight[o]) continue;
        const up = (ground[o] - ground[c]) * (back ? -1 : 1);
        if (up > STEP_UP) continue;
        seen[o] = 1;
        todo.push(o);
      }
    }
    return { seen, list: todo };
  };
  const out = flood(false), home = flood(true).seen;

  // ---- What a car can touch from there, and the ground level around it for the pictures.
  const touch: number[] = [];
  const marked = new Uint8Array(W * H);
  const level = new Float32Array(W * H).fill(NaN);
  for (const c of out.list) level[c] = ground[c];
  for (const c of out.list) {
    if (border(c)) continue;
    for (let j = -2; j <= 2; j++) {
      for (let i = -2; i <= 2; i++) {
        const o = c + j * W + i;
        // A ledge: free ground above, a wall from down here.
        const wall = state[o] === 2 || (state[o] === 1 && ground[o] - ground[c] > STEP_UP && i * i + j * j <= 1);
        if (!wall || marked[o]) continue;
        marked[o] = 1;
        level[o] = ground[c];
        touch.push(o);
      }
    }
  }
  let rim = [...out.list.filter((c) => SIDES.some((d) => Number.isNaN(level[c + d]))), ...touch];
  for (let n = 0; n < NEAR + 1; n++) {
    const next: number[] = [];
    for (const c of rim) {
      if (border(c)) continue;
      for (const d of SIDES) {
        if (!Number.isNaN(level[c + d])) continue;
        level[c + d] = level[c];
        next.push(c + d);
      }
    }
    rim = next;
  }

  // ---- Pictures: per cell the highest thing drawn below the roof of a car (cm), what stands at bumper height, and
  // how far the drawn ground lies from the real one.
  const top = new Uint8Array(W * H);
  const thing = new Uint16Array(W * H);
  const gap = new Int8Array(W * H).fill(127);
  const names: string[] = [''];
  const ids = new Map<string, number>();
  const BLOCK = 8; // cells
  const bw = Math.ceil(W / BLOCK), bh = Math.ceil(H / BLOCK);
  const lo = new Float32Array(bw * bh).fill(Infinity), hi = new Float32Array(bw * bh).fill(-Infinity);
  for (let c = 0; c < W * H; c++) {
    const g = level[c];
    if (Number.isNaN(g)) continue;
    const b = Math.floor(Math.floor(c / W) / BLOCK) * bw + Math.floor((c % W) / BLOCK);
    if (g < lo[b]) lo[b] = g;
    if (g > hi[b]) hi[b] = g;
  }
  const bx = (x: number) => Math.min(Math.max(Math.floor((x - X0) / CELL / BLOCK), 0), bw - 1);
  const bz = (z: number) => Math.min(Math.max(Math.floor((z - Z0) / CELL / BLOCK), 0), bh - 1);
  let id = 0, flat = false;
  const LEAF = 0.2;
  const paint = (ax: number, ay: number, az: number, bX: number, bY: number, bZ: number, cX: number, cY: number, cZ: number) => {
    const y0 = Math.min(ay, bY, cY), y1 = Math.max(ay, bY, cY);
    const i0 = bx(Math.min(ax, bX, cX)), i1 = bx(Math.max(ax, bX, cX)), j0 = bz(Math.min(az, bZ, cZ)), j1 = bz(Math.max(az, bZ, cZ));
    let any = false;
    for (let j = j0; j <= j1 && !any; j++) for (let i = i0; i <= i1; i++) if (y1 >= lo[j * bw + i] - 1.2 && y0 <= hi[j * bw + i] + ROOF) { any = true; break; }
    if (!any) return;
    const ab = Math.hypot(ax - bX, ay - bY, az - bZ), bc = Math.hypot(bX - cX, bY - cY, bZ - cZ), ca = Math.hypot(cX - ax, cY - ay, cZ - az);
    const long = Math.max(ab, bc, ca);
    if (long > LEAF) {
      if (long === ab) {
        const x = (ax + bX) / 2, y = (ay + bY) / 2, z = (az + bZ) / 2;
        paint(ax, ay, az, x, y, z, cX, cY, cZ);
        paint(x, y, z, bX, bY, bZ, cX, cY, cZ);
      } else if (long === bc) {
        const x = (bX + cX) / 2, y = (bY + cY) / 2, z = (bZ + cZ) / 2;
        paint(ax, ay, az, bX, bY, bZ, x, y, z);
        paint(ax, ay, az, x, y, z, cX, cY, cZ);
      } else {
        const x = (ax + cX) / 2, y = (ay + cY) / 2, z = (az + cZ) / 2;
        paint(ax, ay, az, bX, bY, bZ, x, y, z);
        paint(x, y, z, bX, bY, bZ, cX, cY, cZ);
      }
      return;
    }
    const x = (ax + bX + cX) / 3, y = (ay + bY + cY) / 3, z = (az + bZ + cZ) / 3;
    const c = at(x, z);
    if (!(c >= 0 && c < W * H) || x < X0 || x >= X0 + W * CELL) return;
    const up = (y - level[c]) * 100;
    if (Number.isNaN(up) || up > ROOF * 100) return;
    if (up > top[c]) top[c] = up;
    if (up >= BUMPER[0] && up <= BUMPER[1]) thing[c] = id;
    if (flat && Math.abs(up) < Math.abs(gap[c])) gap[c] = Math.round(up);
  };
  const p = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()] as const;
  let tris = 0;
  drawn((name, pos, index, m) => {
    id = ids.get(name) ?? names.push(name) - 1;
    ids.set(name, id);
    for (let t = 0; t < index.length; t += 3) {
      for (let k = 0; k < 3; k++) {
        const i = index[t + k] * 3;
        p[k].set(pos[i], pos[i + 1], pos[i + 2]);
        if (m) p[k].applyMatrix4(m);
      }
      const [a, b, c] = p;
      const ny = (b.z - a.z) * (c.x - a.x) - (b.x - a.x) * (c.z - a.z);
      const nx = (b.y - a.y) * (c.z - a.z) - (b.z - a.z) * (c.y - a.y), nz = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
      flat = ny > 0.7 * Math.hypot(nx, ny, nz);
      paint(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z);
    }
    tris += index.length / 3;
  });

  clock('pictures');

  // ---- Findings, one per connected patch.
  const roads = map.edges.flatMap((e) => e.pts.slice(1).map((b, i) => [e.pts[i][0], e.pts[i][2], b[0], b[2], e.width / 2]));
  const toRoad = (x: number, z: number) => {
    let best = Infinity;
    for (const [ax, az, bX, bZ, half] of roads) {
      const dx = bX - ax, dz = bZ - az, l = dx * dx + dz * dz;
      const t = l ? Math.min(Math.max(((x - ax) * dx + (z - az) * dz) / l, 0), 1) : 0;
      best = Math.min(best, Math.hypot(ax + dx * t - x, az + dz * t - z) - half);
    }
    return Math.max(best, 0);
  };
  const patches = (cells: number[], what: (c: number) => string, reach = 2) => {
    const open = new Uint8Array(W * H);
    const take = (c: number) => open[c] === 1 && ((open[c] = 0), true);
    for (const c of cells) open[c] = 1;
    const found: { what: string; x: number; z: number; x0: number; x1: number; z0: number; z1: number; m2: number; road: number }[] = [];
    for (const first of cells) {
      if (!take(first)) continue;
      const patch = [first];
      const kinds = new Map<string, number>();
      for (let i = 0; i < patch.length; i++) {
        const k = what(patch[i]);
        kinds.set(k, (kinds.get(k) ?? 0) + 1);
        for (let b = -reach; b <= reach; b++) for (let a = -reach; a <= reach; a++) if (take(patch[i] + b * W + a)) patch.push(patch[i] + b * W + a);
      }
      const x = patch.map(px), z = patch.map(pz);
      const min = (l: number[]) => l.reduce((a, b) => Math.min(a, b)), max = (l: number[]) => l.reduce((a, b) => Math.max(a, b));
      const mid = patch[patch.length >> 1];
      found.push({
        what: [...kinds].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([k]) => k).join(' + '),
        x: Math.round(px(mid) * 10) / 10, z: Math.round(pz(mid) * 10) / 10,
        x0: min(x), x1: max(x), z0: min(z), z1: max(z), m2: patch.length * CELL * CELL, road: patch.reduce((d, c, i) => (i % Math.ceil(patch.length / 40) ? d : Math.min(d, toRoad(px(c), pz(c)))), Infinity),
      });
    }
    return found;
  };
  const drawnUp = (c: number) => {
    let best = 0;
    for (let j = -NEAR; j <= NEAR; j++) for (let i = -NEAR; i <= NEAR; i++) best = Math.max(best, top[c + j * W + i]);
    return best;
  };
  const show = (title: string, found: ReturnType<typeof patches>, least: number) => {
    const list = found.filter((f) => f.m2 >= least).sort((a, b) => a.road - b.road || b.m2 - a.m2);
    console.log(`\n# ${title}: ${list.length}`);
    for (const f of list.slice(0, opts.list ?? 60)) {
      console.log(`  (${f.x}, ${f.z})  ${(f.x1 - f.x0).toFixed(1)} × ${(f.z1 - f.z0).toFixed(1)} m, ${f.m2.toFixed(1)} m², ${f.road.toFixed(1)} m from a street  ${f.what}`);
    }
    return list.length;
  };
  console.log(`${free} free cells (${(free * CELL * CELL / 1e4).toFixed(0)} ha), ${out.list.length} for a moto, ${standing.length} props, ${touch.length} cells to bump into, ${(tris / 1e6).toFixed(1)} M triangles, ${((Date.now() - t0) / 1000).toFixed(0)} s`);

  const tell = (c: number) => {
    const b = blocker.get(c);
    return b ? `${b.name} +${b.up < 1 ? b.up.toFixed(1) : Math.round(b.up)}` : 'ledge';
  };
  const bare = touch.filter((c) => !border(c) && drawnUp(c) < SEEN);
  const walls = show('invisible walls (something stops the car, nothing over 40 cm is drawn within 0.5 m)', patches(bare, (c) => `${tell(c)} (drawn ${drawnUp(c)} cm)`), 0.2);
  // Goods and awnings before a shop, and street clutter without a post, are meant to be driven through.
  const goods = names.map((n) => /^(P_sh|P_win|P_prop|P_deco|K_|near_|touch_)/.test(n));
  const ghosts = out.list.filter((c) => thing[c]);
  const loose = new Set(ghosts.filter((c) => goods[thing[c]]).map((c) => names[thing[c]].replace(/_[a-z]$/, '')));
  show('drawn at bumper height, but the car goes through', patches(ghosts.filter((c) => !goods[thing[c]]), (c) => names[thing[c]]), 0.3);
  console.log(`  and ${loose.size} kinds of shop goods and clutter`);
  show(`ground more than ${FLOAT} cm from its picture`, patches(out.list.filter((c) => Math.abs(gap[c]) > FLOAT), (c) => (gap[c] === 127 ? 'no picture' : `${gap[c] > 0 ? 'drawn above' : 'drawn below'}`)), 1);
  show('a car gets in, but not out', patches(out.list.filter((c) => !home[c]), () => 'pit'), 1);
  return walls;
}
