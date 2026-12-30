// The wheels bought or won for the two-wheeler. They stand free and are seen from both sides and from up close, so they
// are modelled finer than a car's: the tyre, hub and brake discs of its stock wheel (tools/vehicles/moto_wheels.py)
// round a rim of their own. Drawn in metres and handed over like the other wheels, with radius 1 and walls at x = ±1.
import * as THREE from 'three';
import { MOBILE } from './quality';
import { around, type Rim } from './wheelKit';

const R = 0.2428;
const HALF = 0.055;
// Segments of what is seen as an outline, of what lies inside it, and of the small turned parts
const [FINE, INNER, SMALL] = MOBILE ? [48, 36, 18] : [72, 52, 28];

type V = [number, number, number];
type Tone = [number, number, number];
type Point = [x: number, r: number, shade?: number];

const tone = (hex: number, k = 1): Tone => {
  const c = new THREE.Color(hex);
  return [c.r * k, c.g * k, c.b * k];
};
const shaded = ([r, g, b]: Tone, k: number): Tone => [r * k, g * k, b * k];
const polar = (x: number, r: number, a: number): V => [x, Math.cos(a) * r, Math.sin(a) * r];
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const SIDES = [1, -1];

const RUBBER: Tone = [0.0283, 0.028, 0.0274];
const STEEL: Tone = [0.46, 0.46, 0.45];
const HOLE: Tone = [0.012, 0.012, 0.012];
const CREASE = 0.77; // cos of the angle from which an edge stays sharp

class Mesh {
  private p: number[] = [];
  private n: number[] = [];
  private c: number[] = [];
  private i: number[] = [];

  /** Normals left out are smoothed over the faces. */
  add(points: V[], colors: Tone[], faces: number[][], normals?: V[]) {
    const first = this.p.length / 3;
    const sum = normals ?? points.map((): V => [0, 0, 0]);
    const [a, b, n] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
    for (const f of faces) {
      const [p, q, r] = f.map((k) => points[k]);
      n.crossVectors(a.set(q[0] - p[0], q[1] - p[1], q[2] - p[2]), b.set(r[0] - p[0], r[1] - p[1], r[2] - p[2]));
      if (normals) {
        // The shader tells front from back by the winding.
        const [u, v, w] = f.map((k) => sum[k]);
        if (n.x * (u[0] + v[0] + w[0]) + n.y * (u[1] + v[1] + w[1]) + n.z * (u[2] + v[2] + w[2]) < 0) f.reverse();
      } else for (const k of f) sum[k] = [sum[k][0] + n.x, sum[k][1] + n.y, sum[k][2] + n.z];
      this.i.push(...f.map((k) => k + first));
    }
    points.forEach((p, k) => {
      this.p.push(p[0] / HALF, p[1] / R, p[2] / R);
      n.set(sum[k][0] * HALF, sum[k][1] * R, sum[k][2] * R).normalize(); // squeezed the other way round
      this.n.push(n.x, n.y, n.z);
      this.c.push(...colors[k]);
    });
  }

  /** Surface of revolution, one colour or one per section of the profile; its sharp corners stay sharp. */
  lathe(profile: Point[], color: Tone | Tone[], segs = FINE) {
    const flat = profile.slice(1).map(([x, r], k): [number, number] => {
      const [dx, dr] = [x - profile[k][0], r - profile[k][1]];
      const l = Math.hypot(dx, dr);
      return [dr / l, -dx / l];
    });
    const blend = (k: number, other: number): [number, number] => {
      const [m, o] = [flat[k], flat[other]];
      return !o || m[0] * o[0] + m[1] * o[1] < CREASE ? m : [m[0] + o[0], m[1] + o[1]];
    };
    flat.forEach((_, k) => {
      const c = (Array.isArray(color[0]) ? color[k] : color) as Tone;
      const [points, normals, colors, faces]: [V[], V[], Tone[], number[][]] = [[], [], [], []];
      for (const [[x, r, shade = 1], [nx, nr]] of [[profile[k], blend(k, k - 1)], [profile[k + 1], blend(k, k + 1)]] as const) {
        for (const a of around(segs, (t) => t)) {
          points.push(polar(x, r, a));
          normals.push(polar(nx, nr, a));
          colors.push(shaded(c, shade));
        }
      }
      for (let j = 0; j < segs; j++) {
        const next = (j + 1) % segs;
        if (profile[k][1] > 0) faces.push([j, segs + next, next]);
        if (profile[k + 1][1] > 0) faces.push([j, segs + j, segs + next]);
      }
      this.add(points, colors, faces, normals);
    });
  }

  /** A skin over rows of points; `closed`: the rows are rings. Faces with all their corners `hidden` are left out. */
  loft(rows: V[][], colors: Tone[][], closed: boolean, hidden?: boolean[][]) {
    const n = rows[0].length;
    const faces: number[][] = [];
    for (let i = 0; i < rows.length - 1; i++) {
      for (let j = 0; j < (closed ? n : n - 1); j++) {
        const k = (j + 1) % n;
        if (hidden && hidden[i][j] && hidden[i][k] && hidden[i + 1][j] && hidden[i + 1][k]) continue;
        const [a, b] = [i * n + j, i * n + k];
        faces.push([a, b, b + n], [a, b + n, a + n]);
      }
    }
    this.add(rows.flat(), colors.flat(), faces);
  }

  /** Small polygons lying on a face: holes, bolts, paint. */
  spots(x: number, orbit: number, size: number, color: Tone, count: number, turn = 0, sides = 6, long = 1) {
    for (const a of around(count, (t) => t + turn)) {
      const [ca, sa] = [Math.cos(a), Math.sin(a)];
      const points = around(sides, (t): V => {
        const [u, v] = [orbit + size * Math.cos(t), size * long * Math.sin(t)];
        return [x, u * ca - v * sa, u * sa + v * ca];
      });
      this.add(points, points.map(() => color), Array.from({ length: sides - 2 }, (_, i) => [0, i + 1, i + 2]), points.map((): V => [Math.sign(x), 0, 0]));
    }
  }

  /** A round head standing `high` out of a face at `x`. */
  stud(x: number, high: number, r: number, angle: number, size: number, color: Tone, sides = 8) {
    const mid = polar(0, r, angle);
    const row = (h: number, s: number) => around(sides, (t): V => [x + h * high, mid[1] + Math.cos(t) * size * s, mid[2] + Math.sin(t) * size * s]);
    const rows = [row(0, 1), row(0.7, 0.84), row(1, 0.42)];
    this.loft(rows, [0.6, 1, 1.05].map((k) => rows[0].map(() => shaded(color, k))), true);
    this.add(rows[2], rows[2].map(() => shaded(color, 1.05)), Array.from({ length: sides - 2 }, (_, i) => [0, i + 1, i + 2]), rows[2].map((): V => [Math.sign(high), 0, 0]));
  }

  geometry(): THREE.BufferGeometry {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.n, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.c, 3));
    g.setIndex(this.i);
    g.computeBoundingSphere();
    return g;
  }
}

// ---------- tyre ----------
// Across, as measured on the model: share of the half width, share of the radius.
const CROWN = [[0.1, 1], [0.3, 0.991], [0.5, 0.9735], [0.68, 0.9475], [0.83, 0.915]];
const WALL = [[0.95, 0.876], [1, 0.808], [0.97, 0.744], [0.89, 0.707]];
const [SHOULDER, BEAD] = [0.915, 0.707];
const WEAR = [1.2, 1.2, 1.15, 1.1, 1, 0.93, 0.88, 0.72, 0.45];

// Grooves: how many each side, how far round they sweep and how wide they are (degrees).
type Tread = { grooves: number; sweep: number; wide: number };
const STOCK: Tread = { grooves: 24, sweep: 16, wide: 1.6 };
const TREADS: Record<string, Tread> = {
  2: { grooves: 18, sweep: 21, wide: 2.5 }, // rally: fewer and coarser
  3: { grooves: 12, sweep: 34, wide: 2.3 }, // semi-slick: a few long cuts
};
const GROOVE_DEPTH = 0.0026;

function tyre(m: Mesh, bead: number, { grooves, sweep, wide }: Tread) {
  const profile = [...CROWN, ...WALL.map(([x, r]) => [x, SHOULDER - ((SHOULDER - r) * (SHOULDER - bead)) / (SHOULDER - BEAD)])].map(([x, r]) => [x * HALF, r * R]);
  // Outwards, from the neighbours on both sides; the middle one's is the other half of the tyre.
  const normal = profile.map(([x, r], k): [number, number] => {
    const [a, b] = [profile[k - 1] ?? [-x, r], profile[k + 1] ?? [x, r]];
    const l = Math.hypot(a[0] - b[0], a[1] - b[1]);
    return [(a[1] - b[1]) / l, (b[0] - a[0]) / l];
  });
  normal[normal.length - 1] = [0.6, -0.8];
  const pitch = (Math.PI * 2) / grooves;
  const parts = Math.max(2, Math.round(FINE / grooves));
  const last = CROWN.length - 1;
  const skew = [0, 0.19, 0.47, 0.75, 1].map((k) => THREE.MathUtils.degToRad(sweep * k));
  const half = [0, 1, 1, 0.85, 0].map((k) => THREE.MathUtils.degToRad(wide / 2) * k);
  const ring = (s: number, k: number, angles: number[]) => ({
    points: angles.map((a) => polar(s * profile[k][0], profile[k][1], a)),
    normals: angles.map((a) => polar(s * normal[k][0], normal[k][1], a)),
    colors: angles.map(() => shaded(RUBBER, WEAR[k])),
  });
  const skin = (rings: ReturnType<typeof ring>[], open: (row: number, j: number) => boolean) => {
    const n = rings[0].points.length;
    const faces: number[][] = [];
    for (let k = 0; k < rings.length - 1; k++) {
      for (let j = 0; j < n; j++) {
        if (open(k, j)) continue;
        const [a, b] = [k * n + j, k * n + ((j + 1) % n)];
        faces.push([a, b, b + n], [a, b + n, a + n]);
      }
    }
    m.add(rings.flatMap((r) => r.points), rings.flatMap((r) => r.colors), faces, rings.flatMap((r) => r.normals));
  };
  const middle = around(grooves * parts, (a) => a);
  skin([ring(1, 0, middle), ring(-1, 0, middle)], () => false);
  for (const s of SIDES) {
    const phase = s > 0 ? 0 : (Math.floor(parts / 2) * pitch) / parts; // the sides take turns, on the same corners
    // Per groove its far edge, the ribs up to the next one, and that one's near edge.
    const angles = (k: number) => around(grooves, (a) => Array.from({ length: parts + 1 }, (_, j) => {
      const at = a + phase + skew[k] + (j / parts) * pitch;
      return j === 0 ? at + half[k] : j === parts ? at - half[k] : at;
    })).flat();
    const rows = profile.map((_, k) => ring(s, k, angles(Math.min(k, last))));
    skin(rows, (_, j) => j % (parts + 1) === parts); // what is left open closes itself where the groove has no width
    for (const from of around(grooves, (a) => a + phase)) {
      const line = (side: number) => CROWN.map((_, k) => {
        const deep = side ? 0 : (GROOVE_DEPTH * half[k]) / half[1];
        return polar(s * profile[k][0], profile[k][1] - deep, from + skew[k] + side * half[k]);
      });
      const [near, bottom, far] = [line(-1), line(0), line(1)];
      for (const edge of [near, far]) {
        m.loft([edge, bottom], [edge.map(() => shaded(HOLE, 0.8)), edge.map(() => shaded(HOLE, 0.4))], false);
      }
    }
  }
}

// ---------- rim ----------
/** Where the spokes meet the barrel (m), which is level there. */
const well = ({ r, lip }: Rim) => (r - lip - 0.045) * R;
const LEVEL = 0.47;

function barrel(m: Mesh, rim: Rim, closed: boolean) {
  const { r, lip } = rim;
  const dish = 0.9 - lip * 2.6; // a wide lip is a deep one
  const floor = well(rim) / R;
  for (const s of SIDES) {
    const at = (points: Point[]) => points.map(([x, v, k]): Point => [x * HALF * s, v * R, k]);
    m.lathe(at([[0.9, r + 0.002, 0.7], [0.925, r - 0.013], [0.9, r - 0.026, 0.9], [dish, r - lip, 0.75]]), tone(rim.lipColor));
    if (!closed) m.lathe(at([[dish, r - lip, 0.8], [LEVEL, floor, 0.5]]), tone(rim.barrel, 0.9));
  }
  if (closed) return;
  m.lathe([[-LEVEL * HALF, floor * R, 0.5], [0, floor * R, 0.35], [LEVEL * HALF, floor * R, 0.5]], tone(rim.barrel, 0.9));
  // The valve, pointing at the axle
  const foot = floor * R;
  const rows = [[foot, 0.0042], [foot - 0.017, 0.003], [foot - 0.0171, 0.0023], [foot - 0.026, 0.0023]]
    .map(([y, w]) => around(6, (a): V => [Math.cos(a) * w, -y, Math.sin(a) * w]));
  m.loft(rows, rows.map((row, k) => row.map(() => (k < 2 ? tone(0x2b2b2e) : shaded(STEEL, 0.7)))), true);
}

// ---------- spokes ----------
// A cast bar through stations from the hub outwards: half width, half depth, turn (rad) and shade at each radius (m).
type Station = [r: number, wide: number, deep: number, turn?: number, shade?: number];
const ROUNDED = around(10, (a): [number, number] => [Math.cos(a), Math.sin(a)].map((v) => Math.sign(v) * Math.abs(v) ** 0.6) as [number, number]);
const ROOF: [number, number][] = [[-1, -1], [-0.86, 0.6], [0, 1], [0.86, 0.6], [1, -1]]; // open below

function bar(m: Mesh, angle: number, stations: Station[], color: Tone, x = 0, section = ROUNDED) {
  const s = x < 0 ? -1 : 1;
  const rows = stations.map(([r, wide, deep, turn = 0]) => section.map(([u, h]): V => {
    const [c, n] = [Math.cos(angle + turn), Math.sin(angle + turn)];
    return [x + h * deep * s, c * r - n * u * wide, n * r + c * u * wide];
  }));
  const up = (h: number) => (section === ROOF ? mix(0.45, 1, Math.max(h, 0)) : mix(0.55, 1, Math.abs(h)));
  m.loft(rows, stations.map(([, , , , k = 1]) => section.map(([, h]) => shaded(color, k * up(h)))), section === ROUNDED);
}

function hub(m: Mesh, color: Tone) {
  for (const s of SIDES) m.lathe([[0, 0.042, 0.6], [0.022, 0.042, 0.8], [0.0495, 0.036, 0.6]].map(([x, r, k]): Point => [x * s, r, k]), color, SMALL);
}

// ---------- brakes ----------
function drill(m: Mesh, x: number, from: number, to: number, size: number, count = 12, sides = 6) {
  [0.2, 0.5, 0.8].forEach((k, row) => m.spots(x, mix(from, to, k), size, HOLE, count, (row * Math.PI * 2) / count / 3, sides));
}

/** The end of the hub, with that of the axle. */
function cap(m: Mesh, s: number, color = tone(0x4a4b4f)) {
  const face = HALF - 0.0018;
  const at = (points: Point[]) => points.map(([x, r, k]): Point => [(face + x) * s, r, k]);
  m.lathe(at([[-0.004, 0.0345, 0.7], [0.0012, 0.0325], [0.0012, 0.0125, 0.8]]), color, SMALL);
  m.lathe(at([[0.0012, 0.0125, 0.6], [0.0018, 0.0118], [0.0018, 0]]), shaded(STEEL, 0.7), 12);
  m.spots((face + 0.0016) * s, 0.0225, 0.0036, shaded(STEEL, 0.75), 5, 0.3);
}

/** A floating disc outside the spokes on each side: a drilled steel band on slim arms. */
function outerDiscs(m: Mesh, arms: Tone) {
  const face = HALF - 0.0018;
  const [inner, outer] = [0.0805, 0.1015];
  for (const s of SIDES) {
    const at = (points: Point[]) => points.map(([x, r, k]): Point => [(face + x) * s, r, k]);
    m.lathe(at([[-0.0042, inner, 0.6], [-0.0042, outer, 0.8], [0, outer], [0, inner], [-0.0042, inner, 0.6]]), [0.8, 1.25, 1, 0.7].map((k) => shaded(STEEL, k)), INNER);
    drill(m, (face + 0.0004) * s, inner, outer, 0.0025);
    drill(m, (face - 0.0046) * s, inner, outer, 0.0025, 12, 5); // seen through the spokes
    for (const a of around(6, (t) => t)) {
      bar(m, a, [[0.028, 0.0115, 0.003, 0, 0.8], [0.045, 0.0082, 0.0028, 0.1], [0.066, 0.0072, 0.0026, 0.19], [0.0825, 0.0105, 0.0022, 0.24]], arms, (face - 0.0024) * s, ROOF);
    }
    m.spots((face + 0.0006) * s, 0.0825, 0.0044, shaded(STEEL, 1.5), 6, 0.24, 8);
    cap(m, s, arms);
  }
}

/** Where a face of its own covers the wheel, the disc runs in the middle, behind it; `band`: is its steel to be seen? */
function innerDisc(m: Mesh, color: Tone, band: boolean) {
  const [inner, outer] = [0.36 * R, 0.5 * R];
  for (const s of SIDES) {
    const x = 0.0024 * s;
    m.lathe([[x * 1.6, inner + 0.001], [x * 1.6, 0.17 * R, 0.6]], color, INNER);
    m.spots(x * 1.8, 0.27 * R, 0.0055, HOLE, 10, 0, 8, 1.6);
    if (!band) continue;
    m.lathe([[0, outer, 0.6], [x, outer], [x, inner]], shaded(STEEL, 0.8), INNER);
    drill(m, x * 1.2, inner, outer, 0.003, 10);
  }
}

// ---------- faces ----------
type Face = (m: Mesh, rim: Rim) => void;

const twinSpoke: Face = (m, rim) => {
  const end = well(rim);
  for (const a of around(5, (t) => t + Math.PI / 5)) {
    for (const d of SIDES) {
      bar(m, a, [[0.034, 0.0105, 0.021, 0.27 * d, 0.6], [0.062, 0.0078, 0.0185, 0.19 * d], [0.105, 0.0072, 0.0185, 0.17 * d], [end - 0.012, 0.0077, 0.02, 0.178 * d, 0.95], [end + 0.004, 0.0098, 0.0235, 0.182 * d, 0.5]], tone(0x4b4e55));
    }
  }
};

const rallySpoke: Face = (m, rim) => {
  const end = well(rim);
  for (const a of around(8, (t) => t + Math.PI / 8)) {
    bar(m, a, [[0.034, 0.0145, 0.021, 0, 0.6], [0.062, 0.0118, 0.018], [0.105, 0.0115, 0.0185], [end - 0.012, 0.0122, 0.02, 0, 0.95], [end + 0.004, 0.015, 0.0235, 0, 0.6]], tone(0xcfccc4));
  }
};

const splitSpoke: Face = (m, rim) => {
  const end = well(rim);
  for (const a of around(6, (t) => t + Math.PI / 6)) {
    bar(m, a, [[0.034, 0.0155, 0.022, 0, 0.6], [0.064, 0.0125, 0.019], [0.104, 0.013, 0.0172], [0.116, 0.006, 0.0125, 0, 0.8]], tone(0xd39c30));
    for (const d of SIDES) {
      bar(m, a, [[0.09, 0.0068, 0.0175, 0.05 * d], [0.112, 0.0092, 0.0188, 0.105 * d], [end - 0.012, 0.0092, 0.02, 0.194 * d, 0.95], [end + 0.004, 0.0112, 0.0235, 0.222 * d, 0.55]], tone(0xd39c30));
    }
  }
};

const GOLD = tone(0xcf9a34);
const CHROME = tone(0xb9bdc4);

// The saucer every tea in the country comes on, with the glass still on it, seen from above.
const saucer: Face = (m) => {
  const plate: Point[] = [[0.4, 0.19, 0.6], [0.4, 0.27], [0.44, 0.31], [0.53, 0.43], [0.63, 0.57], [0.73, 0.667]];
  const height = (r: number) => {
    const k = Math.max(1, plate.findIndex(([, v]) => v >= r));
    const [[x0, r0], [x1, r1]] = [plate[k - 1], plate[k]];
    return mix(x0, x1, (r - r0) / (r1 - r0));
  };
  // Painted petals lie on the plate and bend where it does.
  const petal = (s: number, a: number, r0: number, r1: number, wide: number) => {
    const rows = Array.from({ length: 8 }, (_, k) => {
      const [t, r] = [k / 7, mix(r0, r1, k / 7)];
      const w = wide * Math.sin(Math.PI * t ** 1.35) ** 0.8;
      return [-w, w].map((v) => polar((height(r) * HALF + 0.0007) * s, r * R, a + v / r));
    });
    m.loft(rows, rows.map((row) => row.map(() => tone(0xb01f24))), false);
  };
  for (const s of SIDES) {
    const at = (points: Point[]) => points.map(([x, r, k]): Point => [x * HALF * s, r * R, k]);
    m.lathe(at(plate), tone(0xe6e0d4), INNER);
    m.lathe(at([[0.73, 0.667], [0.768, 0.68], [0.735, 0.694, 0.6]]), GOLD, INNER);
    for (const a of around(16, (t) => t)) {
      petal(s, a, 0.345, 0.635, 0.05);
      petal(s, a + Math.PI / 16, 0.54, 0.635, 0.026);
    }
    m.lathe(at([[height(0.312), 0.312], [height(0.334), 0.334]]).map(([x, r, k]): Point => [x + 0.0006 * s, r, k]), GOLD, INNER);
    m.lathe(at([[0.4, 0.2, 0.5], [0.6, 0.2, 0.85], [0.92, 0.232], [0.92, 0.22], [0.8, 0.21, 0.7]]), tone(0xc9d3d2), INNER);
    m.lathe(at([[0.8, 0.211, 0.8], [0.8, 0.165], [0.8, 0]]), [tone(0xa8380c), tone(0x8a2408)], INNER);
  }
};

// A glass eye: domed, with bolts in the blue so that it can be seen turning.
const eye: Face = (m) => {
  const dome = (r: number) => 0.6 + 0.26 * (1 - (r / 0.69) ** 2);
  const colors = [[0.692, 0x12329c], [0.47, 0xe9edf0], [0.31, 0x3f9fdc], [0.17, 0x0c0d14], [0, 0]];
  for (const s of SIDES) {
    const [profile, tones]: [Point[], Tone[]] = [[], []];
    for (let k = 0; k < colors.length - 1; k++) {
      const [from, color] = colors[k];
      for (let j = 0; j < 2; j++) {
        const r = mix(from, colors[k + 1][0], j / 2);
        profile.push([dome(r) * HALF * s, r * R, k || j ? 1 : 0.7]);
        tones.push(tone(color));
      }
    }
    profile.push([dome(0) * HALF * s, 0]);
    m.lathe(profile, tones);
    for (const a of around(5, (t) => t)) m.stud((dome(0.58) * HALF - 0.001) * s, 0.0055 * s, 0.58 * R, a, 0.0105, CHROME, 10);
  }
};

// Two strands of dough wound round each other, sesame on top, on five plain spokes: one round simit that fills the
// rim, seen from both sides.
const SIMIT = { r: 0.1155, turns: 7, off: 0.015, strand: 0.0235, steps: 63, seeds: 104 };
const simit: Face = (m) => {
  for (const a of around(5, (t) => t)) bar(m, a, [[0.034, 0.012, 0.019, 0, 0.6], [0.065, 0.0095, 0.0175], [0.1, 0.0095, 0.0175]], tone(0x55585f));
  const { r, turns, off, strand } = SIMIT;
  // On a strand: `a` round the wheel, `t` round the strand.
  const at = (turn: number, a: number, t: number) => {
    const w = a * turns + turn;
    const [u, h] = [Math.cos(w) * off + Math.cos(t) * strand, Math.sin(w) * off + Math.sin(t) * strand];
    const out = Math.hypot(u, h) / (off + strand); // 1 on the outside, less in the folds
    const inside = Math.hypot(u + Math.cos(w) * off, h + Math.sin(w) * off) < strand; // the other strand
    return { p: polar(h, r + u, a), out, inside };
  };
  const steps = [...around(SIMIT.steps, (a) => a), Math.PI * 2];
  for (const [turn, color] of [[0, 0xa85a1c], [Math.PI, 0xc07428]]) {
    const rows = steps.map((a) => around(11, (t) => at(turn, a, t)));
    m.loft(rows.map((row) => row.map(({ p }) => p)), rows.map((row) => row.map(({ out }) => shaded(tone(color), mix(0.25, 1.1, THREE.MathUtils.smoothstep(out, 0.4, 0.95))))), true,
      rows.map((row) => row.map(({ inside }) => inside)));
  }
  for (let i = 0; i < SIMIT.seeds; i++) {
    const s = i % 2 ? 1 : -1;
    const a = i * 2.39996; // golden angle: scattered, never in rows
    const t = s * (Math.PI / 2 + (((i * 0.618) % 1) - 0.5) * 2.1);
    const [one, two] = [at(0, a, t), at(Math.PI, a, t)];
    seed(m, one.p[0] * s > two.p[0] * s ? one.p : two.p, s, i * 1.7); // on the strand that lies on top there
  }
  for (const s of SIDES) cap(m, s);
};

/** A sesame seed lying flat: a drop, pointed at one end. */
function seed(m: Mesh, [x, y, z]: V, s: number, turn: number) {
  const [c, n] = [Math.cos(turn), Math.sin(turn)];
  const edge = [[0.0062, 0], [0.0014, 0.0031], [-0.0036, 0.0021], [-0.0036, -0.0021], [0.0014, -0.0031]].map(([u, v]): V => [x - 0.0004 * s, y + c * u - n * v, z + n * u + c * v]);
  const points: V[] = [...edge, [x + 0.0019 * s, y, z]];
  m.add(points, points.map((_, k) => tone(0xf3dfae, k < 5 ? 0.8 : 1)), edge.map((_, k) => [k, (k + 1) % 5, 5]));
}

// Crossing bars make lozenges, the cut of a baklava tray, with a pistachio on every outer crossing.
const BARS = 12;
const REACH = (Math.PI / BARS) * 3; // rad a bar goes round on its way out: it meets three others
const PISTACHIO = 0x7fa83a;
const lattice: Face = (m) => {
  const [from, to] = [0.2 * R, 0.695 * R];
  // A bar crosses its second counterpart on the ray halfway between the two: how far out is that?
  const ray = (Math.PI / BARS) * 2;
  const [px, py] = [to * Math.cos(REACH) - from, to * Math.sin(REACH)];
  const t = (from * Math.sin(ray)) / (py * Math.cos(ray) - px * Math.sin(ray));
  const crossing = Math.hypot(from + t * px, t * py);
  const x = (r: number) => mix(0.0375, 0.032, (r - from) / (to - from));
  for (const s of SIDES) {
    for (const a of around(BARS, (v) => v)) {
      for (const d of SIDES) {
        const [one, two] = [polar(x(from) + (d > 0 ? 0.0016 : 0), from, a), polar(x(to) + (d > 0 ? 0.0016 : 0), to, a + REACH * d)];
        const l = Math.hypot(two[1] - one[1], two[2] - one[2]);
        const [ny, nz] = [(one[2] - two[2]) / l, (two[1] - one[1]) / l]; // square to the bar
        m.loft([one, two].map(([h, y, z]) => ROOF.map(([u, v]): V => [(h + v * 0.0052) * s, y + ny * u * 0.0062, z + nz * u * 0.0062])),
          [1, 0.85].map((k) => ROOF.map(([, v]) => shaded(d > 0 ? GOLD : tone(0xb07c26), k * mix(0.45, 1.05, Math.max(v, 0))))), true);
      }
      m.stud((x(crossing) + 0.0035) * s, 0.0085 * s, crossing, a, 0.0088, tone(PISTACHIO, 0.85 + 0.3 * ((a * 3.7) % 1)), 7);
    }
    const at = (points: Point[]) => points.map(([u, r, k]): Point => [u * HALF * s, r * R, k]);
    m.lathe(at([[0.55, 0.245, 0.5], [0.78, 0.24], [0.82, 0.215], [0.77, 0.185, 0.7]]), GOLD, INNER);
    m.lathe(at([[0.77, 0.185, 0.6], [0.85, 0.12], [0.885, 0]]), tone(PISTACHIO), INNER);
  }
};

const FACES: Record<string, Face> = {
  1: twinSpoke, 2: rallySpoke, 3: splitSpoke,
  rim_tea: saucer, rim_nazar: eye, rim_simit: simit, rim_baklava: lattice,
};
const ARMS: Record<string, number> = { 1: 0x2c2e33 }; // the others' take the rim's brake colour
const SOLID = new Set(['rim_tea', 'rim_nazar']); // nothing to be seen behind these

export function motoWheel(look: number | string, rim: Rim): THREE.BufferGeometry {
  const m = new Mesh();
  tyre(m, rim.r - 0.002, TREADS[look] ?? STOCK);
  barrel(m, rim, SOLID.has(String(look)));
  if (rim.hub !== undefined) hub(m, tone(rim.hub));
  if (typeof look === 'number') outerDiscs(m, tone(ARMS[look] ?? rim.disc));
  else if (!SOLID.has(look)) innerDisc(m, tone(rim.disc), look !== 'rim_simit');
  FACES[look](m, rim);
  return m.geometry();
}
