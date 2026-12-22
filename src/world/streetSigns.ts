import * as THREE from 'three';
import type { MeshBuilder } from '../meshBuilder';
import { lightHooks } from '../lighting';
import { MOBILE, QUALITY } from '../quality';
import type { MapData, MapSign } from './mapData';

// Map-wide street signage, driven by city.json: blue Istanbul street-name plates generated at junctions from
// edges[].name, plus the authored signs[] (direction boards, landmark boards, district welcome signs).
// All faces share one canvas atlas and one mesh (one draw call); posts, frames and backs go into the world
// mesh (`mb`), so the whole system costs one extra draw call. A map without names or signs builds nothing.

type Solid = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) => void;
type Arrow = NonNullable<MapSign['arrows']>[number];
type Face = { w: number; h: number; draw: (ctx: CanvasRenderingContext2D, pw: number, ph: number) => void };
type Cell = { x: number; y: number; w: number; h: number };

// Turkish glyphs (İ ı ş ğ ç ö ü) are in every face of this stack.
const FONT = '"Arial", "Helvetica", "Segoe UI", sans-serif';
const NAVY = '#123a8a';
const BROWN = '#6b3e1f';
const PX_PER_M = MOBILE ? 150 : 300; // halved on the mobile tier; the packer shrinks further if the atlas overflows
const MAX_DIM = 2048;
const GUTTER = 2;

const PLATE = { w: 1.1, h: 0.45, bottom: 2.4, along: 1.5, post: 0.04, clear: 0.3 }; // clear: m to every carriageway
const DIRECTION = { w: 2.6, gantryW: 6.0, lineH: 0.5, gantryLineH: 0.8, bottom: 2.2, gantryBottom: 5.2 };
const LANDMARK = { w: 2.0, h: 0.6, bottom: 2.2 };
const DISTRICT = { w: 3.2, h: 1.4, bottom: 1.8 };
const BACK = 0.05; // panel thickness (steel back, so a sign is never see-through from behind)

const up = new THREE.Vector3(0, 1, 0);
const m4 = new THREE.Matrix4();

function fit(ctx: CanvasRenderingContext2D, text: string, maxW: number, size: number, min: number) {
  ctx.font = `bold ${size}px ${FONT}`;
  while (size > min && ctx.measureText(text).width > maxW) {
    size -= 1;
    ctx.font = `bold ${size}px ${FONT}`;
  }
  return size;
}

function border(ctx: CanvasRenderingContext2D, pw: number, ph: number, inset: number, line: number) {
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = line;
  ctx.strokeRect(inset, inset, pw - 2 * inset, ph - 2 * inset);
}

function drawPlate(name: string, mahalle: string | undefined): Face {
  return {
    w: PLATE.w,
    h: PLATE.h,
    draw(ctx, pw, ph) {
      ctx.fillStyle = NAVY;
      ctx.fillRect(0, 0, pw, ph);
      border(ctx, pw, ph, ph * 0.06, Math.max(1, ph * 0.025));
      ctx.fillStyle = '#ffffff';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      const maxW = pw * 0.88;
      const label = name.toLocaleUpperCase('tr-TR');
      if (mahalle) {
        fit(ctx, mahalle, maxW, ph * 0.17, 6);
        ctx.fillText(mahalle, pw / 2, ph * 0.25, maxW);
        fit(ctx, label, maxW, ph * 0.38, 8);
        ctx.fillText(label, pw / 2, ph * 0.65, maxW);
      } else {
        fit(ctx, label, maxW, ph * 0.46, 8);
        ctx.fillText(label, pw / 2, ph / 2, maxW);
      }
    },
  };
}

// Arrow pointing up, centred at (0,0) in a box of side s.
function arrowPath(ctx: CanvasRenderingContext2D, s: number) {
  const h = s / 2;
  ctx.beginPath();
  ctx.moveTo(0, -h);
  ctx.lineTo(h * 0.95, -h * 0.05);
  ctx.lineTo(h * 0.36, -h * 0.05);
  ctx.lineTo(h * 0.36, h);
  ctx.lineTo(-h * 0.36, h);
  ctx.lineTo(-h * 0.36, -h * 0.05);
  ctx.lineTo(-h * 0.95, -h * 0.05);
  ctx.closePath();
  ctx.fill();
}

const ARROW_ROT: Record<Exclude<Arrow, 'none'>, number> = { up: 0, right: Math.PI / 2, down: Math.PI, left: -Math.PI / 2 };

function drawDirection(sign: MapSign, w: number): Face {
  const h = (sign.mount === 'gantry' ? DIRECTION.gantryLineH : DIRECTION.lineH) * sign.lines.length;
  return {
    w,
    h,
    draw(ctx, pw, ph) {
      ctx.fillStyle = NAVY;
      ctx.fillRect(0, 0, pw, ph);
      border(ctx, pw, ph, ph * 0.03, Math.max(1, ph * 0.012));
      ctx.fillStyle = '#ffffff';
      ctx.textBaseline = 'middle';
      const rh = ph / sign.lines.length;
      sign.lines.forEach((line, i) => {
        const cy = rh * (i + 0.5);
        const arrow = sign.arrows?.[i] ?? 'up';
        const s = rh * 0.62;
        const pad = rh * 0.35;
        const onRight = arrow === 'right';
        if (arrow !== 'none') {
          ctx.save();
          ctx.translate(onRight ? pw - pad - s / 2 : pad + s / 2, cy);
          ctx.rotate(ARROW_ROT[arrow]);
          arrowPath(ctx, s);
          ctx.restore();
        }
        const x0 = arrow !== 'none' && !onRight ? pad * 2 + s : pad;
        const x1 = arrow !== 'none' && onRight ? pw - pad * 2 - s : pw - pad;
        const text = line.toLocaleUpperCase('tr-TR');
        fit(ctx, text, x1 - x0, rh * 0.5, 8);
        ctx.textAlign = 'left';
        ctx.fillText(text, x0, cy, x1 - x0);
      });
    },
  };
}

// One row per destination, each with its own pictogram square.
function drawLandmark(sign: MapSign): Face {
  const rows = Math.max(1, sign.lines.length);
  return {
    w: LANDMARK.w,
    h: LANDMARK.h * rows,
    draw(ctx, pw, ph) {
      const rh = ph / rows;
      ctx.fillStyle = BROWN;
      ctx.fillRect(0, 0, pw, ph);
      border(ctx, pw, ph, rh * 0.07, Math.max(1, rh * 0.03));
      const sq = rh * 0.5;
      const x0 = rh * 0.22 * 2 + sq;
      const maxW = pw - x0 - rh * 0.22;
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      sign.lines.forEach((line, i) => {
        const y = i * rh;
        if (i > 0) {
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(rh * 0.15, y - Math.max(1, rh * 0.015), pw - rh * 0.3, Math.max(1, rh * 0.03));
        }
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(rh * 0.22, y + (rh - sq) / 2, sq, sq);
        ctx.fillStyle = BROWN;
        ctx.fillRect(rh * 0.22 + sq * 0.3, y + (rh - sq) / 2 + sq * 0.3, sq * 0.4, sq * 0.4);
        ctx.fillStyle = '#ffffff';
        const text = line.toLocaleUpperCase('tr-TR');
        fit(ctx, text, maxW, rh * 0.42, 8);
        ctx.fillText(text, x0, y + rh / 2, maxW);
      });
    },
  };
}

function drawDistrict(sign: MapSign): Face {
  return {
    w: DISTRICT.w,
    h: DISTRICT.h,
    draw(ctx, pw, ph) {
      ctx.fillStyle = NAVY;
      ctx.fillRect(0, 0, pw, ph);
      border(ctx, pw, ph, ph * 0.05, Math.max(2, ph * 0.02));
      ctx.fillStyle = '#ffffff';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      const maxW = pw * 0.88;
      const [title, ...rest] = sign.lines;
      const titleY = rest.length ? ph * 0.32 : ph / 2;
      fit(ctx, title ?? '', maxW, ph * 0.26, 10);
      ctx.fillText(title ?? '', pw / 2, titleY, maxW);
      const rh = (ph * 0.58) / Math.max(1, rest.length);
      rest.forEach((line, i) => {
        fit(ctx, line, maxW, Math.min(rh * 0.7, ph * 0.15), 8);
        ctx.fillText(line, pw / 2, ph * 0.5 + rh * (i + 0.5), maxW);
      });
    },
  };
}

// Shelf packer over a square atlas; the same cell is reused for identical faces.
function pack(faces: Face[], dim: number, scale: number): Cell[] | null {
  const sizes = faces.map((f) => ({ w: Math.max(8, Math.round(f.w * PX_PER_M * scale)), h: Math.max(8, Math.round(f.h * PX_PER_M * scale)) }));
  const order = sizes.map((_, i) => i).sort((a, b) => sizes[b].h - sizes[a].h);
  const cells: Cell[] = new Array(faces.length);
  let x = 0;
  let y = 0;
  let rowH = 0;
  for (const i of order) {
    const { w, h } = sizes[i];
    if (w + GUTTER > dim) return null;
    if (x + w + GUTTER > dim) {
      x = 0;
      y += rowH + GUTTER;
      rowH = 0;
    }
    if (y + h + GUTTER > dim) return null;
    cells[i] = { x, y, w, h };
    x += w + GUTTER;
    rowH = Math.max(rowH, h);
  }
  return cells;
}

// Where a plate stands: the first/last edge segment pointing away from `node`, horizontal and normalised.
function mouthDir(pts: [number, number, number][], atStart: boolean): THREE.Vector3 | null {
  const n = pts.length;
  if (n < 2) return null;
  const end = atStart ? pts[0] : pts[n - 1];
  for (let k = 1; k < n; k++) {
    const p = atStart ? pts[k] : pts[n - 1 - k];
    const dx = p[0] - end[0];
    const dz = p[2] - end[2];
    if (dx * dx + dz * dz >= 4 || k === n - 1) {
      const l = Math.hypot(dx, dz);
      return l > 1e-4 ? new THREE.Vector3(dx / l, 0, dz / l) : null;
    }
  }
  return null;
}

// Distance from a point to the nearest kerb line of the streets at its height, negative on a carriageway.
function kerbGap(map: MapData, x: number, z: number, y: number) {
  let gap = Infinity;
  for (const { pts, width } of map.edges) {
    for (let i = 1; i < pts.length; i++) {
      const [ax, ay, az] = pts[i - 1];
      const dx = pts[i][0] - ax;
      const dz = pts[i][2] - az;
      const t = Math.min(Math.max(((x - ax) * dx + (z - az) * dz) / Math.max(dx * dx + dz * dz, 1e-9), 0), 1);
      if (Math.abs(ay + (pts[i][1] - ay) * t - y) > 3) continue; // a street above or below
      gap = Math.min(gap, Math.hypot(ax + dx * t - x, az + dz * t - z) - width / 2);
    }
  }
  return gap;
}

// The first free corner for a plate at a street's mouth: right of it, left of it, then further along; null if every one
// is on a carriageway. tools/map/street_rules.py repeats this rule, and the map keeps props clear of the spots it gives.
function plateSpot(map: MapData, node: MapData['nodes'][number], width: number, out: THREE.Vector3, right: THREE.Vector3) {
  const far = PLATE.w / 2 + PLATE.post + 0.01;
  for (const more of [0, 1.5, 3]) {
    for (const side of [1, -1]) {
      const dist = node.radius + PLATE.along + more;
      const off = side * (width / 2 + map.sidewalk * 0.45);
      const x = node.x + out.x * dist + right.x * off;
      const z = node.z + out.z * dist + right.z * off;
      if ([-far, far].every((d) => kerbGap(map, x + right.x * d, z + right.z * d, node.y) >= PLATE.clear)) {
        // The plate reads from both sides, so the post stands beside it (kerb side, clear of corner walls), never
        // across the text.
        return { x, z, px: x - right.x * far * side, pz: z - right.z * far * side };
      }
    }
  }
  return null;
}

type Placed = { face: number; centre: THREE.Vector3; n: THREE.Vector3; both: boolean };

export function buildStreetSigns(scene: THREE.Scene, mb: MeshBuilder, solid: Solid, map: MapData) {
  const faces: Face[] = [];
  const placed: Placed[] = [];
  const plateFace = new Map<string, number>();
  const addFace = (f: Face) => faces.push(f) - 1;
  const post = (x: number, z: number, y0: number, y1: number, half: number) => {
    mb.boxWorld(x - half, x + half, y0, y1, z - half, z + half, 'metal');
    solid(x - half, x + half, y0, y1, z - half, z + half);
  };

  // --- generated plates: one per (junction, street name), at a free corner of that street's mouth ---
  const incident: { edge: number; atStart: boolean }[][] = map.nodes.map(() => []);
  map.edges.forEach((e, i) => {
    incident[e.a]?.push({ edge: i, atStart: true });
    incident[e.b]?.push({ edge: i, atStart: false });
  });
  map.nodes.forEach((node, ni) => {
    const inc = incident[ni];
    const names = new Set(inc.map((r) => map.edges[r.edge].name).filter(Boolean));
    if (names.size === 0 || (inc.length < 3 && names.size < 2)) return;
    const done = new Set<string>();
    for (const { edge, atStart } of inc) {
      const e = map.edges[edge];
      if (!e.name || done.has(e.name)) continue;
      const out = mouthDir(e.pts, atStart);
      if (!out) continue;
      done.add(e.name);
      // Driving in, the travel direction is -out; the right-hand side is up × out.
      const right = new THREE.Vector3().crossVectors(up, out);
      const spot = plateSpot(map, node, e.width, out, right);
      if (!spot) continue;
      const { x, z, px, pz } = spot;
      const key = `${e.name}|${e.mahalle ?? ''}`;
      let face = plateFace.get(key);
      if (face === undefined) {
        face = addFace(drawPlate(e.name, e.mahalle));
        plateFace.set(key, face);
      }
      const ground = node.y + map.curbH;
      post(px, pz, ground, ground + PLATE.bottom + PLATE.h + 0.08, PLATE.post);
      placed.push({ face, centre: new THREE.Vector3(x, ground + PLATE.bottom + PLATE.h / 2, z), n: out, both: true });
    }
  });

  // --- authored signs ---
  const gantries = (map.signs ?? []).filter((s) => s.mount === 'gantry');
  for (const s of map.signs ?? []) {
    const n = new THREE.Vector3(Math.sin(s.heading), 0, Math.cos(s.heading));
    const right = new THREE.Vector3().crossVectors(up, n);
    let face: Face;
    let bottom: number;
    if (s.kind === 'direction') {
      face = drawDirection(s, s.mount === 'gantry' ? DIRECTION.gantryW : DIRECTION.w);
      bottom = s.mount === 'gantry' ? DIRECTION.gantryBottom : DIRECTION.bottom;
    } else if (s.kind === 'landmark') {
      face = drawLandmark(s);
      bottom = LANDMARK.bottom;
    } else {
      face = drawDistrict(s);
      bottom = DISTRICT.bottom;
    }
    const centre = new THREE.Vector3(s.x, s.y + bottom + face.h / 2, s.z);
    const top = s.y + bottom + face.h;
    const at = (d: number) => [s.x + right.x * d, s.z + right.z * d] as const;
    if (s.mount === 'gantry') {
      // Steel frame across the carriageway: two columns and a beam over the panel.
      // Two frames side by side share one beam over the whole street, with no columns in the middle of it.
      const half = (s.span ?? 12) / 2;
      const other = gantries.find((o) => o !== s && Math.hypot(o.x - s.x, o.z - s.z) < half + (o.span ?? 12) / 2 + 2);
      const gap = other ? (other.x - s.x) * right.x + (other.z - s.z) * right.z : 0; // to the other's centre
      const beam = Math.max(top, other ? s.y + bottom + DIRECTION.gantryLineH * other.lines.length : 0) + 0.38;
      for (const d of [-half, half]) {
        if (d * gap > 0) continue;
        const [px, pz] = at(d);
        post(px, pz, s.y, beam + 0.07, 0.14);
      }
      const [from, to] = other ? (gap > 0 ? [-half, gap / 2] : [gap / 2, half]) : [-half, half];
      const [bx, bz] = at((from + to) / 2);
      m4.makeBasis(right, up, n).setPosition(bx, beam, bz);
      mb.box(m4, to - from + 0.3, 0.22, 0.3, 'metal');
      for (const d of [-0.5, 0.5].map((k) => k * face.w * 0.8)) {
        const [px, pz] = at(d);
        mb.boxWorld(px - 0.04, px + 0.04, top, beam, pz - 0.04, pz + 0.04, 'metal');
      }
    } else if (s.kind === 'landmark') {
      post(s.x - n.x * (BACK + 0.06), s.z - n.z * (BACK + 0.06), s.y, top + 0.1, 0.05);
    } else {
      for (const d of [-face.w / 2 + 0.2, face.w / 2 - 0.2]) {
        const [px, pz] = at(d);
        post(px - n.x * (BACK + 0.06), pz - n.z * (BACK + 0.06), s.y, top + 0.1, 0.06);
      }
    }
    m4.makeBasis(right, up, n).setPosition(centre);
    mb.box(m4, face.w + 0.06, face.h + 0.06, BACK, 'metal');
    placed.push({ face: addFace(face), centre, n, both: false });
  }

  if (placed.length === 0) return;

  // --- atlas ---
  let cells: Cell[] | null = null;
  let dim = 512;
  for (; dim <= MAX_DIM && !cells; dim *= 2) cells = pack(faces, dim, 1);
  dim = Math.min(dim / 2, MAX_DIM);
  for (let scale = 0.85; !cells && scale > 0.2; scale *= 0.85) cells = pack(faces, MAX_DIM, scale);
  if (!cells) return;
  const atlas = cells;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = dim;
  const ctx = canvas.getContext('2d')!;
  const paint = () => {
    ctx.clearRect(0, 0, dim, dim);
    faces.forEach((f, i) => {
      const c = atlas[i];
      ctx.save();
      ctx.beginPath();
      ctx.rect(c.x, c.y, c.w, c.h);
      ctx.clip();
      ctx.translate(c.x, c.y);
      f.draw(ctx, c.w, c.h);
      ctx.restore();
    });
  };
  paint();
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = QUALITY.anisotropy;
  document.fonts?.ready.then(() => {
    paint();
    tex.needsUpdate = true;
  });

  // --- face mesh: one quad per side, text reads left to right for a viewer on that side ---
  const pos: number[] = [];
  const nor: number[] = [];
  const uv: number[] = [];
  const idx: number[] = [];
  const quad = (p: Placed, f: Face, c: Cell, n: THREE.Vector3) => {
    const right = new THREE.Vector3().crossVectors(up, n);
    const centre = p.centre.clone().addScaledVector(n, BACK / 2 + 0.003);
    const base = pos.length / 3;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const v = centre.clone().addScaledVector(right, (a * f.w) / 2).addScaledVector(up, (b * f.h) / 2);
      pos.push(v.x, v.y, v.z);
      nor.push(n.x, n.y, n.z);
    }
    const u0 = c.x / dim;
    const u1 = (c.x + c.w) / dim;
    const v1 = 1 - c.y / dim;
    const v0 = 1 - (c.y + c.h) / dim;
    uv.push(u0, v0, u1, v0, u1, v1, u0, v1);
    idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
  };
  for (const p of placed) {
    const f = faces[p.face];
    quad(p, f, atlas[p.face], p.n);
    if (p.both) {
      // Plates are thin boards in the world mesh too: their steel body (BACK thick) sits between the two quads.
      m4.makeBasis(new THREE.Vector3().crossVectors(up, p.n), up, p.n).setPosition(p.centre);
      mb.box(m4, f.w + 0.04, f.h + 0.04, BACK, 'metal');
      quad(p, f, atlas[p.face], p.n.clone().negate());
    }
  }

  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  const mat = new THREE.MeshStandardMaterial({ map: tex, emissiveMap: tex, emissive: 0xffffff, emissiveIntensity: 0.3, roughness: 0.6 });
  lightHooks.push((lp) => {
    mat.emissiveIntensity = 0.3 + 0.35 * lp.glow;
  });
  const mesh = new THREE.Mesh(g, mat);
  mesh.name = 'street-signs';
  mesh.receiveShadow = true;
  scene.add(mesh);
}
