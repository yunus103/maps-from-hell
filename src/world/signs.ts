import * as THREE from 'three';
import type { MeshBuilder } from '../meshBuilder';
import type { Place, ShopTag } from '../game/types';
import { lightHooks } from '../lighting';
import type { WorldGraph } from './roadGraph';

// Every place's name, painted like the kit's shop boards (dark timber frame, trade-coloured panel, cream serif
// letters). The Blender city gives each place a storefront (city.json places[i].front, tools/map/export_city.py):
// shops get a name board on the wall over their fascia and a vertical blade sign on brackets at the left edge (it
// reads while driving towards it), sanayi sheds a board on the sign band, homes an apartment plate over the door.
// A place without a storefront (the legacy map) gets the board on a curbside post, the post stopping under it.
// All boards share one canvas atlas and one mesh; brackets, backings and posts go into the world mesh.

type Solid = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) => void;
type Front = { o: [number, number, number]; u: [number, number, number]; n: [number, number, number]; w: number; kind: 'shop' | 'shed' | 'home'; door: number; side?: number };

const STYLE: Record<ShopTag | 'home' | 'mechanic', { bg: string; bg2: string; ink: string }> = {
  kebab: { bg: '#9a2c26', bg2: '#7a201c', ink: '#fbeed2' },
  lahmacun: { bg: '#c4472c', bg2: '#a23722', ink: '#fbeed2' },
  bakery: { bg: '#e7a21e', bg2: '#c98416', ink: '#4a2412' },
  grocer: { bg: '#2f9a54', bg2: '#237a42', ink: '#fbeed2' },
  icecream: { bg: '#17aaa2', bg2: '#11847e', ink: '#fbeed2' },
  pharmacy: { bg: '#d8392e', bg2: '#b02a22', ink: '#ffffff' },
  florist: { bg: '#2a6e48', bg2: '#1e5636', ink: '#f8e0ea' },
  electronics: { bg: '#2f66b8', bg2: '#244f92', ink: '#fbeed2' },
  petshop: { bg: '#7d5aa8', bg2: '#624488', ink: '#fbeed2' },
  stationery: { bg: '#f4c22c', bg2: '#d8a41c', ink: '#2a3a7a' },
  home: { bg: '#24466e', bg2: '#1a3456', ink: '#f6f0e0' },
  mechanic: { bg: '#1d3f6a', bg2: '#142e50', ink: '#f8c628' },
};
const FRAME = '#4a2a1a';
const CELL_W = 512;
const CELL_H = 96;
const COLS = 2;
const ASPECT = CELL_W / CELL_H;
// Every face in the stack covers Turkish (İ ı ş ğ ç ö ü); Rockwell does not, so its İ fell back glyph by glyph.
const FONT = '"Georgia", "Cambria", "Times New Roman", serif';

// Storefront sign sizes (m), heights above the sidewalk at the facade.
const BOARD = { y: 2.77, maxW: 3.0, margin: 0.45, off: 0.12 }; // on the shopfront's empty name field (tools/map/kit3/shops.py SOCKETS)
const BLADE = { x: 0.12, y: 3.8, len: 2.0, off: 0.2 }; // vertical, on two brackets; cumbas keep .25 m from a front's ends
const SHED = { y: 4.25, w: 3.4, off: 0.12 }; // on the corrugated sign band
const PLATE = { y: 2.86, w: 1.5, off: 0.07 }; // over the door's trim (kit door + trim top 2.79)
// Free-standing storefronts (front.side = depth): the name painted big on both side walls, which face the traffic.
const SIDE = { y: 1.5, maxW: 4.6, margin: 0.4, off: 0.06 };
// Curbside fallback.
const POST = { off: 0.5, along: 3.5, y: 2.9, w: 2.2 };

function styleOf(p: Place) {
  return STYLE[p.kind === 'mechanic' || p.kind === 'garage' || p.kind === 'dealer' ? 'mechanic' : p.shop ?? 'home'];
}

function drawAtlas(ctx: CanvasRenderingContext2D, places: Place[]) {
  ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height);
  places.forEach((p, k) => {
    const s = styleOf(p);
    const x = (k % COLS) * CELL_W;
    const y = Math.floor(k / COLS) * CELL_H;
    ctx.fillStyle = FRAME;
    ctx.fillRect(x, y, CELL_W, CELL_H);
    const g = ctx.createLinearGradient(0, y + 8, 0, y + CELL_H - 8);
    g.addColorStop(0, s.bg);
    g.addColorStop(1, s.bg2);
    ctx.fillStyle = g;
    ctx.fillRect(x + 8, y + 8, CELL_W - 16, CELL_H - 16);
    // soft painted highlight along the top and a thin inner line, like the kit's sign atlas
    ctx.fillStyle = 'rgba(255,255,255,0.12)';
    ctx.fillRect(x + 8, y + 8, CELL_W - 16, 10);
    ctx.strokeStyle = 'rgba(255,240,210,0.55)';
    ctx.lineWidth = 2;
    ctx.strokeRect(x + 14, y + 14, CELL_W - 28, CELL_H - 28);
    ctx.fillStyle = s.ink;
    for (const cx of [x + 30, x + CELL_W - 30]) {
      ctx.beginPath();
      ctx.arc(cx, y + CELL_H / 2, 6, 0, Math.PI * 2);
      ctx.fill();
    }

    // In-world signs are always Turkish, whatever the UI language (tr-TR casing: i -> İ, ı -> I).
    const name = p.name.tr.toLocaleUpperCase('tr-TR');
    const maxW = CELL_W - 100;
    let size = 54;
    ctx.font = `bold ${size}px ${FONT}`;
    while (size > 22 && ctx.measureText(name).width > maxW) {
      size -= 2;
      ctx.font = `bold ${size}px ${FONT}`;
    }
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const cx = x + CELL_W / 2;
    const cy = y + CELL_H / 2 + 3;
    ctx.fillStyle = 'rgba(0,0,0,0.35)';
    ctx.fillText(name, cx + 2, cy + 3, maxW);
    ctx.fillStyle = s.ink;
    ctx.fillText(name, cx, cy, maxW);
  });
}

export function buildSigns(scene: THREE.Scene, mb: MeshBuilder, solid: Solid, graph: WorldGraph) {
  const places = graph.places;
  const rows = Math.ceil(places.length / COLS);
  const canvas = document.createElement('canvas');
  canvas.width = CELL_W * COLS;
  canvas.height = CELL_H * rows;
  const ctx = canvas.getContext('2d')!;
  drawAtlas(ctx, places);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  // Web fonts / system fonts may settle after the first draw.
  document.fonts?.ready.then(() => {
    drawAtlas(ctx, places);
    tex.needsUpdate = true;
  });

  const pos: number[] = [];
  const uv: number[] = [];
  const nor: number[] = [];
  const idx: number[] = [];
  const up = new THREE.Vector3(0, 1, 0);
  const m = new THREE.Matrix4();
  const c = new THREE.Vector3();

  // Quad centred at `centre`, `right` along the cell's u (text direction), `top` along its v, facing `n`.
  function quad(k: number, centre: THREE.Vector3, right: THREE.Vector3, top: THREE.Vector3, w: number, h: number, n: THREE.Vector3) {
    const u0 = (k % COLS) / COLS;
    const u1 = u0 + 1 / COLS;
    const v1 = 1 - Math.floor(k / COLS) / rows;
    const v0 = v1 - 1 / rows;
    const base = pos.length / 3;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const p = centre.clone().addScaledVector(right, (a * w) / 2).addScaledVector(top, (b * h) / 2);
      pos.push(p.x, p.y, p.z);
      nor.push(n.x, n.y, n.z);
    }
    uv.push(u0, v0, u1, v0, u1, v1, u0, v1);
    // wind counter-clockwise as seen from n
    const cr = new THREE.Vector3().crossVectors(right, top);
    if (cr.dot(n) > 0) idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    else idx.push(base, base + 2, base + 1, base, base + 3, base + 2);
  }

  // Box with its axes along (a, b, c) of the given sizes, centred at p.
  function box(p: THREE.Vector3, a: THREE.Vector3, b: THREE.Vector3, sa: number, sb: number, sc: number, sw: 'door' | 'metal') {
    const cc = new THREE.Vector3().crossVectors(a, b);
    m.makeBasis(a, b, cc).setPosition(p);
    mb.box(m, sa, sb, sc, sw);
  }

  // Flat board on the facade: centre along u at `x`, bottom at height y, standing `off` out from the wall.
  function wallBoard(k: number, o: THREE.Vector3, u: THREE.Vector3, n: THREE.Vector3, x: number, y: number, w: number, off: number) {
    const h = w / ASPECT;
    c.copy(o).addScaledVector(u, x).addScaledVector(n, off).setY(o.y + y + h / 2);
    box(c.clone().addScaledVector(n, -off / 2 - 0.005), u, up, w + 0.06, h + 0.06, off - 0.01, 'door');
    quad(k, c, u, up, w, h, n);
  }

  // Vertical blade on two brackets, text running bottom to top on both faces.
  function blade(k: number, o: THREE.Vector3, u: THREE.Vector3, n: THREE.Vector3) {
    const wid = BLADE.len / ASPECT;
    const mid = BLADE.off + wid / 2;
    c.copy(o).addScaledVector(u, BLADE.x).addScaledVector(n, mid).setY(o.y + BLADE.y + BLADE.len / 2);
    box(c, u, up, 0.04, BLADE.len + 0.06, wid + 0.06, 'door');
    for (const dy of [-BLADE.len / 2 + 0.2, BLADE.len / 2 - 0.2]) {
      const b = o.clone().addScaledVector(u, BLADE.x).addScaledVector(n, BLADE.off / 2).setY(c.y + dy);
      box(b, u, up, 0.05, 0.05, BLADE.off + 0.02, 'metal');
    }
    for (const s of [-1, 1]) {
      const face = u.clone().multiplyScalar(s);
      const top = new THREE.Vector3().crossVectors(face, up); // text top: the viewer's left
      quad(k, c.clone().addScaledVector(face, 0.025), up, top, BLADE.len, wid, face);
    }
  }

  places.forEach((p, k) => {
    const f = (graph.map.places[p.id] as { front?: Front }).front;
    if (!f) {
      curbside(k, p);
      return;
    }
    const o = new THREE.Vector3(...f.o);
    const u = new THREE.Vector3(...f.u);
    const n = new THREE.Vector3(...f.n);
    if (f.kind === 'shop') {
      const w = Math.min(f.w - 2 * BOARD.margin, BOARD.maxW);
      wallBoard(k, o, u, n, f.w / 2, BOARD.y, w, BOARD.off);
      blade(k, o, u, n);
      if (f.side) sideBoards(k, o, u, n, f.w, f.side);
    } else if (f.kind === 'shed') {
      wallBoard(k, o, u, n, f.w / 2, SHED.y, SHED.w, SHED.off);
    } else {
      wallBoard(k, o, u, n, f.door, PLATE.y, PLATE.w, PLATE.off);
    }
  });

  function sideBoards(k: number, o: THREE.Vector3, u: THREE.Vector3, n: THREE.Vector3, fw: number, dep: number) {
    const w = Math.min(dep - 2 * SIDE.margin, SIDE.maxW);
    const h = w / ASPECT;
    for (const s of [-1, 1]) {
      const face = u.clone().multiplyScalar(s);
      const right = new THREE.Vector3().crossVectors(up, face); // viewer's right
      c.copy(o).addScaledVector(u, s < 0 ? 0 : fw).addScaledVector(n, -dep / 2).addScaledVector(face, SIDE.off);
      c.setY(o.y + SIDE.y + h / 2);
      box(c.clone().addScaledVector(face, -SIDE.off / 2 - 0.005), right, up, w + 0.06, h + 0.06, SIDE.off - 0.01, 'door');
      quad(k, c, right, up, w, h, face);
    }
  }

  function curbside(k: number, p: Place) {
    const e = graph.edges[p.edge];
    const at = graph.sample(p.edge, p.t + POST.along / e.length);
    const lat = new THREE.Vector3(p.side * at.dirZ, 0, -p.side * at.dirX);
    const along = new THREE.Vector3(at.dirX, 0, at.dirZ);
    const curb = at.y + graph.map.curbH;
    const foot = new THREE.Vector3(at.x, curb, at.z).addScaledVector(lat, e.width / 2 + POST.off);
    const h = POST.w / ASPECT;
    const ph = 0.05;
    mb.boxWorld(foot.x - ph, foot.x + ph, curb, curb + POST.y, foot.z - ph, foot.z + ph, 'metal');
    solid(foot.x - ph, foot.x + ph, curb, curb + POST.y, foot.z - ph, foot.z + ph);
    // The board sits on a cap plate at the post top, across the sidewalk, double-sided.
    c.copy(foot).setY(curb + POST.y + 0.04 + h / 2);
    box(foot.clone().setY(curb + POST.y + 0.02), lat, up, POST.w * 0.4, 0.04, 0.12, 'metal');
    box(c, lat, up, POST.w + 0.06, h + 0.06, 0.05, 'door');
    for (const s of [-1, 1]) {
      const face = along.clone().multiplyScalar(s);
      const right = new THREE.Vector3().crossVectors(up, face); // viewer's right
      quad(k, c.clone().addScaledVector(face, 0.03), right, up, POST.w, h, face);
    }
  }

  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  // Lit like the painted kit signs, with their glow: a little by day, backlit in the evening.
  const mat = new THREE.MeshStandardMaterial({ map: tex, emissiveMap: tex, emissive: 0xffffff, emissiveIntensity: 0.3, roughness: 0.7 });
  lightHooks.push((lp) => {
    mat.emissiveIntensity = 0.3 + 0.35 * lp.glow;
  });
  const mesh = new THREE.Mesh(g, mat);
  mesh.name = 'place-signs';
  mesh.receiveShadow = true;
  scene.add(mesh);
}
