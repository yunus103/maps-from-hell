# Pure-Python geometry for the blockout: edge centrelines with road profiles, junction radii and polygons,
# city blocks (planar faces of the street graph), sidewalks, building lots. No bpy here; build_blockout.py
# turns the results into Blender objects. Blender coordinates (X east, Y north, Z up).
import importlib
import math
import os
import random
import sys

# MAP_LAYOUT=<name> (env) builds assets/raw/map/<name>/layout_<name>.py instead of layout.py (the original city).
MAP = os.environ.get("MAP_LAYOUT")
if MAP:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", MAP))
L = importlib.import_module(f"layout_{MAP}" if MAP else "layout")
KEEP_OUT = getattr(L, "KEEP_OUT", [])  # optional polygons kept free of buildings (parks, palace grounds, stadium)

SAMPLE = 2.5  # geometry / exported polyline spacing, m


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def mul(a, k):
    return (a[0] * k, a[1] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def norm(a):
    d = math.hypot(a[0], a[1])
    return (a[0] / d, a[1] / d) if d > 1e-9 else (0.0, 0.0)


def left(u):
    return (-u[1], u[0])


def point_in_poly(p, poly):
    x, y = p[0], p[1]
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i][:2]
        x2, y2 = poly[(i + 1) % n][:2]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def signed_area(poly):
    return 0.5 * sum(cross(poly[i][:2], poly[(i + 1) % len(poly)][:2]) for i in range(len(poly)))


def district_at(p):
    for d, _, _, poly in getattr(L, "DISTRICT_POLYS", ()):   # extra outlines (a second district on the map) first
        if point_in_poly(p, poly):
            return d
    for d, (_, _, poly) in L.DISTRICTS.items():
        if point_in_poly(p, poly):
            return d
    return "meydan"


class Edge:
    def __init__(self, idx, a, b, speed, opts, nodes):
        self.id, self.a, self.b, self.speed = idx, a, b, speed
        self.one_way = bool(opts.get("oneWay"))
        # per-street width (opts "w") over the class default; a layout may give one-way streets their own default
        wd = getattr(L, "WIDTH_ONEWAY", {}) if self.one_way else {}
        self.width = float(opts.get("w", wd.get(speed, L.WIDTH[speed])))
        self.h = self.width / 2
        self.lanes = int(opts.get("lanes", 1 if self.one_way else 2))
        self.median = float(opts.get("median", 0.0))  # raised central strip (m), inside the width
        self.name = opts.get("name", "")  # street name for the plates (Turkish)
        self.mahalle = opts.get("mahalle", "")
        self.ramp = bool(opts.get("ramp"))
        self.quay = bool(opts.get("quay"))
        self.covered = bool(opts.get("covered"))
        A, B = nodes[a][:2], nodes[b][:2]
        d = sub(B, A)
        n = left(norm(d))
        o1, o2 = opts.get("bend", (0.0, 0.0))
        if opts.get("arc"):
            # Bow outward around the hub: midpoint pushed out to the mean radius of the end nodes.
            r = (math.hypot(*A) + math.hypot(*B)) / 2
            m = mul(add(A, B), 0.5)
            bulge = r - math.hypot(*m)
            sgn = 1 if dot(n, norm(m)) > 0 else -1
            o1 = o2 = sgn * bulge * 4 / 3
        P1 = add(add(A, mul(d, 1 / 3)), mul(n, o1))
        P2 = add(add(A, mul(d, 2 / 3)), mul(n, o2))
        raw = []
        N = 200
        if opts.get("via"):
            # traced polyline: a Catmull-Rom curve through the given points (OSM tracing)
            raw = catmull([A] + [tuple(v) for v in opts["via"]] + [B], max(8, N // (len(opts["via"]) + 1)))
            o1 = 1.0
        for i in range(0 if raw else N + 1):
            t = i / N
            mt = 1 - t
            raw.append((mt ** 3 * A[0] + 3 * mt * mt * t * P1[0] + 3 * mt * t * t * P2[0] + t ** 3 * B[0],
                        mt ** 3 * A[1] + 3 * mt * mt * t * P1[1] + 3 * mt * t * t * P2[1] + t ** 3 * B[1]))
        self.pts = raw
        self.cum = [0.0]
        for i in range(1, len(raw)):
            self.cum.append(self.cum[-1] + math.hypot(raw[i][0] - raw[i - 1][0], raw[i][1] - raw[i - 1][1]))
        self.L = self.cum[-1]
        self.za, self.zb = nodes[a][2], nodes[b][2]
        self.ra = self.rb = 0.0
        self.curved = abs(o1) > 1e-6 or abs(o2) > 1e-6

    def _seg(self, s):
        s = min(max(s, 0.0), self.L)
        lo, hi = 0, len(self.cum) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.cum[mid] <= s:
                lo = mid
            else:
                hi = mid
        return lo, s

    def pos(self, s):
        i, s = self._seg(s)
        seg = self.cum[i + 1] - self.cum[i]
        f = (s - self.cum[i]) / seg if seg > 0 else 0
        p, q = self.pts[i], self.pts[i + 1]
        return (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f)

    def tan(self, s):
        i, _ = self._seg(s)
        return norm(sub(self.pts[i + 1], self.pts[i]))

    def z(self, s):
        # Flat inside both junction radii; between them a constant grade eased in and out over e metres.
        lm = self.L - self.ra - self.rb
        if s <= self.ra or lm <= 0:
            return self.za
        if s >= self.L - self.rb:
            return self.zb
        u = (s - self.ra) / lm
        q = min(8.0, lm / 4) / lm
        k = 1 / (1 - q)
        if u < q:
            f = k * u * u / (2 * q)
        elif u <= 1 - q:
            f = k * (u - q / 2)
        else:
            f = 1 - k * (1 - u) ** 2 / (2 * q)
        return self.za + (self.zb - self.za) * f

    def max_grade(self):
        lm = self.L - self.ra - self.rb
        e = min(8.0, lm / 4)
        return abs(self.zb - self.za) / (lm - e) if lm > 0 else 99

    def samples(self, s0, s1, step=SAMPLE):
        n = max(1, math.ceil((s1 - s0) / step))
        return [s0 + (s1 - s0) * i / n for i in range(n + 1)]

    def centreline(self):
        # Exported polyline: straight flat edges are just their two ends.
        if not self.curved and abs(self.za - self.zb) < 1e-6:
            ss = [0.0, self.L]
        else:
            ss = self.samples(0.0, self.L)
        return [(*self.pos(s), self.z(s)) for s in ss]

    def other(self, n):
        return self.b if n == self.a else self.a

    def out_dir(self, n):
        # Direction leaving node n, measured over the first few metres.
        s0 = min(10.0, self.L / 3)
        if n == self.a:
            return norm(sub(self.pos(s0), self.pos(0)))
        return norm(sub(self.pos(self.L - s0), self.pos(self.L)))

    def offset_run(self, n, lat):
        # Points `lat` m left of travel, leaving node n, between the junction radii (travel order).
        ss = self.samples(self.ra, self.L - self.rb)
        sgn = 1
        if n == self.b:
            ss = ss[::-1]
            sgn = -1
        out = []
        for s in ss:
            p = self.pos(s)
            nl = left(self.tan(s))
            out.append((p[0] + nl[0] * lat * sgn, p[1] + nl[1] * lat * sgn, self.z(s), self.id))
        return out


class SegGrid:
    """Segments of a long open polyline bucketed in square cells, for exact nearest-segment queries (the two-district
    map made the plain scans over the ~2000-point network outline / ~3000-point coast dominate the build)."""

    def __init__(self, line, cell=16.0):
        self.line, self.c = line, cell
        self.cells = {}
        for i in range(len(line) - 1):
            a, b = line[i], line[i + 1]
            for gx in range(math.floor(min(a[0], b[0]) / cell), math.floor(max(a[0], b[0]) / cell) + 1):
                for gy in range(math.floor(min(a[1], b[1]) / cell), math.floor(max(a[1], b[1]) / cell) + 1):
                    self.cells.setdefault((gx, gy), []).append(i)
        self.n = len(line) - 1
        ks = list(self.cells)
        self.box = (min(k[0] for k in ks), max(k[0] for k in ks), min(k[1] for k in ks), max(k[1] for k in ks))

    def rings(self, p):
        """Segment indices ring by ring around p's cell: yields (r, [new indices]); r * cell is a lower bound on the
        distance from p to every segment not yet yielded. Starts at the first ring that can reach an occupied cell."""
        cx, cy = math.floor(p[0] / self.c), math.floor(p[1] / self.c)
        x0, x1, y0, y1 = self.box
        seen = set()
        r = max(0, x0 - cx, cx - x1, y0 - cy, cy - y1)
        while len(seen) < self.n:
            new = []
            for gx in range(cx - r, cx + r + 1):
                for gy in ((cy - r, cy + r) if r and gx not in (cx - r, cx + r) else range(cy - r, cy + r + 1)):
                    for i in self.cells.get((gx, gy), ()):
                        if i not in seen:
                            seen.add(i)
                            new.append(i)
            yield r, new
            r += 1


_GRIDS = {}


def seg_grid(line):
    g = _GRIDS.get(id(line))
    if g is None or g.line is not line:
        g = _GRIDS[id(line)] = SegGrid(line)
    return g


def _seg_dist(p, a, b):
    d = sub(b, a)
    l2 = dot(d, d)
    t = 0 if l2 == 0 else max(0.0, min(1.0, dot(sub(p, a), d) / l2))
    return math.hypot(p[0] - a[0] - d[0] * t, p[1] - a[1] - d[1] * t)


def dist_to_polyline(p, line):
    if len(line) > 64:   # same result as the scan below, through the cell index
        g = seg_grid(line)
        best = 1e9
        for r, idx in g.rings(p):
            for i in idx:
                best = min(best, _seg_dist(p, line[i], line[i + 1]))
            if best < r * g.c:
                break
        return best
    best = 1e9
    for a, b in zip(line, line[1:]):
        d = sub(b, a)
        l2 = dot(d, d)
        t = 0 if l2 == 0 else max(0.0, min(1.0, dot(sub(p, a), d) / l2))
        best = min(best, math.hypot(p[0] - a[0] - d[0] * t, p[1] - a[1] - d[1] * t))
    return best


def catmull(pts, per=8):
    # Smooth open polyline through pts (Catmull-Rom), per samples per segment.
    out = []
    ext = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                                    + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in (0, 1)))
    out.append(tuple(pts[-1]))
    return out


def densify(pts, step):
    out = []
    for a, b in zip(pts, pts[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        out.extend((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n))
    out.append(pts[-1])
    return out


def offset_line(line, d):
    # Open polyline offset d to the left (miter, no clamp needed for gentle lines).
    out = []
    for i, p in enumerate(line):
        a = line[max(i - 1, 0)]
        b = line[min(i + 1, len(line) - 1)]
        n = left(norm(sub(b, a)))
        out.append((p[0] + n[0] * d, p[1] + n[1] * d))
    return out


COAST = catmull(L.COAST)
# SEA_TAIL: where the sea goes after the coast's last point (default: straight south); a coast that ends heading
# west (Karaköy's Golden Horn) needs the sea to wrap round the land plate's corner instead.
WATER = [(COAST[0][0], 1500)] + COAST + list(getattr(L, "SEA_TAIL", [(COAST[-1][0], -1500)])) + [(1500, -1500), (1500, 1500)]


def in_water(p):
    return point_in_poly(p, WATER)


class City:
    def __init__(self):
        self.names = list(L.NODES)
        self.nid = {n: i for i, n in enumerate(self.names)}
        self.nodes = [L.NODES[n] for n in self.names]
        self.edges = []
        self.pair = {}
        for i, (a, b, sp, op) in enumerate(L.EDGES):
            e = Edge(i, self.nid[a], self.nid[b], sp, op, self.nodes)
            key = frozenset((e.a, e.b))
            if key in self.pair:
                raise ValueError(f"duplicate edge {a}-{b}")
            self.pair[key] = e
            self.edges.append(e)
        self.inc = [[] for _ in self.nodes]
        for e in self.edges:
            self.inc[e.a].append(e)
            self.inc[e.b].append(e)
        self.warnings = []
        for n, inc in enumerate(self.inc):
            if len(inc) >= 5 and self.names[n] not in L.NODE_RADIUS:
                self.warnings.append(f"{self.names[n]} has {len(inc)} streets: the game drives it as a roundabout")
        self._junctions()
        if hasattr(L, "GRADE_FIT"):
            self._fit_grades(L.GRADE_FIT)
        for e in self.edges:
            e.district = district_at(e.pos(e.L / 2))
            if e.name and not e.mahalle and hasattr(L, "mahalle_at"):
                e.mahalle = L.mahalle_at(e.pos(e.L / 2))

    def _fit_grades(self, lim):
        # Pull node heights (terrain-sampled) down until every edge's grade between its flat junction discs is
        # within lim[speed]; nodes in L.Z are fixed (the other end moves). Heights stay on a 0.25 m grid.
        fixed = {self.nid[k] for k in getattr(L, "Z", {})}
        z = [p[2] for p in self.nodes]
        for _ in range(400):
            worst = 0.0
            for e in self.edges:
                lm = e.L - e.ra - e.rb
                run = max(lm - min(8.0, lm / 4), 1.0)
                cap = lim[e.speed] * run
                dz = z[e.b] - z[e.a]
                if abs(dz) <= cap + 1e-6:
                    continue
                hi, lo = (e.b, e.a) if dz > 0 else (e.a, e.b)
                ex = abs(dz) - cap
                worst = max(worst, ex)
                if hi not in fixed:
                    z[hi] = math.floor((z[hi] - ex) * 4) / 4
                elif lo not in fixed:
                    z[lo] = math.ceil((z[lo] + ex) * 4) / 4
            if worst == 0.0:
                break
        self.nodes = [(p[0], p[1], zz) for p, zz in zip(self.nodes, z)]
        for k, p in zip(self.names, self.nodes):  # readers of L.NODES (dressing, landmarks) see the fitted heights
            L.NODES[k] = p
        for e in self.edges:
            e.za, e.zb = z[e.a], z[e.b]

    def edge(self, a, b):
        return self.pair[frozenset((self.nid[a], self.nid[b]))]

    # ---- junctions ----
    def _junctions(self):
        self.sorted = []
        corner = []  # per node, per CCW index i: True if streets i and i+1 meet at a corner
        self.radius = []
        for n, (x, y, _) in enumerate(self.nodes):
            items = []
            for e in self.inc[n]:
                u = e.out_dir(n)
                items.append((math.atan2(u[1], u[0]), e, u))
            items.sort(key=lambda it: it[0])
            self.sorted.append(items)
            flags = []
            pad = getattr(L, "JUNCTION_PAD", 1.5)   # layouts may tighten their junction discs
            r = max(e.h for e in self.inc[n]) + pad
            for i in range(len(items)):
                th0, e0, u0 = items[i]
                th1, e1, u1 = items[(i + 1) % len(items)]
                delta = (th1 - th0) % (2 * math.pi)
                if delta < math.radians(25):
                    self.warnings.append(f"acute junction at {self.names[n]}: {math.degrees(delta):.0f} deg")
                if delta >= math.radians(165) or len(items) < 2:
                    flags.append(False)
                    continue
                rhs = sub(mul(left(u1), -e1.h), mul(left(u0), e0.h))
                det = u0[0] * -u1[1] - (-u1[0]) * u0[1]
                s1 = (rhs[0] * -u1[1] - (-u1[0]) * rhs[1]) / det
                s2 = (u0[0] * rhs[1] - u0[1] * rhs[0]) / det
                flags.append(s1 >= 0 and s2 >= 0)
                if flags[-1]:
                    r = max(r, s1, s2)
            r = max(min(r + pad, 35.0), L.NODE_RADIUS.get(self.names[n], 0.0))
            corner.append(flags)
            self.radius.append(r)
        for e in self.edges:
            e.ra, e.rb = self.radius[e.a], self.radius[e.b]
            if e.L - e.ra - e.rb < 6:
                self.warnings.append(f"edge {self.names[e.a]}-{self.names[e.b]} too short for its junctions")
        # Curb corners: intersect the real curb lines at the ribbon ends, then round them with a fillet.
        self.arc = []
        for n, items in enumerate(self.sorted):
            arcs = []
            for i in range(len(items)):
                arcs.append(None)
                if not corner[n][i]:
                    continue
                e0, e1 = items[i][1], items[(i + 1) % len(items)][1]
                p0, d0 = self._end(e0, n, 1)
                p1, d1 = self._end(e1, n, -1)
                det = cross(d0, d1)
                if abs(det) < 1e-6:
                    continue
                w = sub(p1, p0)
                a, b = cross(w, d1) / det, cross(w, d0) / det
                if a <= 0 or b <= 0:
                    continue
                P = add(p0, mul(d0, a))
                alpha = math.acos(max(-1.0, min(1.0, dot(d0, d1))))  # interior angle of the curb corner
                t = min(L.CURB_R / max(math.tan(alpha / 2), 1e-3), 0.95 * a, 0.95 * b)
                T1, T2 = sub(P, mul(d0, t)), sub(P, mul(d1, t))
                arc = []
                for k in range(7):
                    u = k / 6
                    arc.append(tuple((1 - u) ** 2 * T1[c] + 2 * (1 - u) * u * P[c] + u * u * T2[c] for c in (0, 1)))
                arcs[-1] = arc
            self.arc.append(arcs)

    def _end(self, e, n, side):
        # Curb point (side +1 left / -1 right of travel away from n) at the ribbon end, and the direction back
        # toward the node.
        s = e.ra if n == e.a else e.L - e.rb
        t = e.tan(s) if n == e.a else mul(e.tan(s), -1)
        p = add(e.pos(s), mul(left(t), side * e.h))
        return p, mul(t, -1)

    def junction_poly(self, n):
        z = self.nodes[n][2]
        out = []
        for i, (_, e, _) in enumerate(self.sorted[n]):
            s = e.ra if n == e.a else e.L - e.rb
            p = e.pos(s)
            t = e.tan(s)
            if n == e.b:
                t = (-t[0], -t[1])
            nl = left(t)
            out.append((p[0] - nl[0] * e.h, p[1] - nl[1] * e.h, z))
            out.append((p[0] + nl[0] * e.h, p[1] + nl[1] * e.h, z))
            for c in self.arc[n][i] or []:
                out.append((c[0], c[1], z))
        clean = []
        for p in out:
            if not clean or math.dist(p[:2], clean[-1][:2]) > 0.05:
                clean.append(p)
        return clean

    def ribbon(self, e):
        rows = []
        for s in e.samples(e.ra, e.L - e.rb):
            p = e.pos(s)
            nl = left(e.tan(s))
            z = e.z(s)
            rows.append(((p[0] - nl[0] * e.h, p[1] - nl[1] * e.h, z), (p[0] + nl[0] * e.h, p[1] + nl[1] * e.h, z)))
        return rows

    # ---- blocks ----
    def faces(self):
        # Planar faces, each traced with the face on the left; vertices are (x, y, z, tag): tag = edge id along a
        # street, -1 on a rounded corner.
        seen = set()
        faces = []
        for e0 in self.edges:
            for start in (e0.a, e0.b):
                if (e0.id, start) in seen:
                    continue
                poly = []
                e, n = e0, start
                while (e.id, n) not in seen:
                    seen.add((e.id, n))
                    m = e.other(n)
                    poly.extend(e.offset_run(n, e.h))
                    items = self.sorted[m]
                    k = next(i for i, it in enumerate(items) if it[1] is e)
                    j = (k - 1) % len(items)
                    zm = self.nodes[m][2]
                    for c in reversed(self.arc[m][j] or []):
                        poly.append((c[0], c[1], zm, -1))
                    e, n = items[j][1], m
                clean = []
                for p in poly:
                    if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.3:
                        clean.append(p)
                if len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 0.3:
                    clean.pop()
                faces.append(despike(clean))
        return faces


def despike(poly, max_turn=150):
    # Drop vertices where the outline nearly reverses (sub-metre zig-zags would explode in the miter offset).
    changed = True
    while changed and len(poly) > 3:
        changed = False
        for i in range(len(poly)):
            a = norm(sub(poly[i], poly[i - 1]))
            b = norm(sub(poly[(i + 1) % len(poly)], poly[i]))
            if abs(math.degrees(math.atan2(cross(a, b), dot(a, b)))) > max_turn:
                del poly[i]
                changed = True
                break
    return poly


def _hit(p, q, r, s):
    d1, d2 = sub(q, p), sub(s, r)
    den = cross(d1, d2)
    if abs(den) < 1e-9:
        return None
    w = sub(r, p)
    t, u = cross(w, d2) / den, cross(w, d1) / den
    if 0 < t < 1 and 0 < u < 1:
        return (p[0] + d1[0] * t, p[1] + d1[1] * t, p[2] + (q[2] - p[2]) * t, -1)
    return None


def _first_hit(poly):
    """unloop's search (the smallest i, then the smallest j > i + 1, whose segments cross), through a cell index."""
    n = len(poly)
    cell = 16.0
    cells = {}
    box = []
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        bx = (math.floor(min(a[0], b[0]) / cell), math.floor(max(a[0], b[0]) / cell),
              math.floor(min(a[1], b[1]) / cell), math.floor(max(a[1], b[1]) / cell))
        box.append(bx)
        for gx in range(bx[0], bx[1] + 1):
            for gy in range(bx[2], bx[3] + 1):
                cells.setdefault((gx, gy), []).append(k)
    for i in range(n - 2):
        bx = box[i]
        cand = set()
        for gx in range(bx[0], bx[1] + 1):
            for gy in range(bx[2], bx[3] + 1):
                cand.update(cells.get((gx, gy), ()))
        for j in sorted(k for k in cand if k >= i + 2 and not (i == 0 and k == n - 1)):
            x = _hit(poly[i], poly[i + 1], poly[j], poly[(j + 1) % n])
            if x:
                return (i, j, x)
    return None


def unloop(poly):
    # Cut the self-intersection loops an offset makes at tight corners; keep the biggest outline.
    for _ in range(80):
        n = len(poly)
        found = _first_hit(poly)
        if not found:
            return poly
        i, j, x = found
        a = [x] + poly[i + 1:j + 1]
        b = poly[:i + 1] + [x] + poly[j + 1:]
        sgn = 1 if signed_area(poly) >= 0 else -1
        poly = max((a, b), key=lambda p: sgn * signed_area(p))
    return poly


def offset_poly(poly, d, maxk=2.5):
    # Miter offset of a closed polygon, d metres to the left of travel; z and tag are kept per vertex.
    n = len(poly)
    out = []
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]
        n0 = left(norm(sub(p1, p0)))
        n1 = left(norm(sub(p2, p1)))
        m = add(n0, n1)
        if math.hypot(*m) < 1e-6:
            m, k = n0, d
        else:
            m = norm(m)
            k = min(d / max(dot(m, n0), 0.25), d * maxk)
        out.append((p1[0] + m[0] * k, p1[1] + m[1] * k) + tuple(p1[2:]))
    return out


def walk(run, s):
    acc = 0.0
    for i in range(len(run) - 1):
        p, q = run[i], run[i + 1]
        seg = math.hypot(q[0] - p[0], q[1] - p[1])
        if acc + seg >= s or i == len(run) - 2:
            f = min(max((s - acc) / seg, 0), 1) if seg > 0 else 0
            return (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f)
        acc += seg
    return run[-1][:3]


def run_len(run):
    return sum(math.hypot(run[i + 1][0] - run[i][0], run[i + 1][1] - run[i][1]) for i in range(len(run) - 1))


def split_runs(poly):
    # Closed outline -> alternating groups: ("run", pts of one street side) and ("corner", rounded corner pts).
    n = len(poly)
    start = next((i for i in range(n) if poly[i][3] != poly[i - 1][3]), 0)
    seq = poly[start:] + poly[:start]
    groups = []
    for p in seq:
        kind = "corner" if p[3] < 0 else "run"
        if groups and groups[-1][0] == kind and (kind == "corner" or groups[-1][1][-1][3] == p[3]):
            groups[-1][1].append(p)
        else:
            groups.append((kind, [p]))
    return groups


class Lots:
    """Row-house boxes along a footprint outline. Inner blocks: one row, back corners kept inside the block.
    Outer face: several rows going away from the streets (more city), pasajlar / stair lanes, never into the
    network, the sea or the railway."""

    def __init__(self, city, rng, network):
        self.city, self.rng, self.network = city, rng, network
        self.boxes = []  # (poly2d, z_base, z_top, district)
        self.steps = []

    def ok(self, pts, foot, outer):
        for p in pts:
            if any(point_in_poly(p, k) for k in KEEP_OUT):   # inner rows too: deep lots reached into the stadium
                return False
            if outer:
                if point_in_poly(p, self.network) or in_water(p) or dist_to_polyline(p, L.RAIL) < L.RAIL_W / 2 + 1.5:
                    return False
            elif not point_in_poly(p, foot):
                return False
        return True

    def gap(self, c):
        return any(math.hypot(c[0] - gx, c[1] - gy) < gr for gx, gy, gr in L.GAPS) or any(point_in_poly(c, k) for k in KEEP_OUT)

    def build(self, foot, outer):
        groups = split_runs(foot)
        for gi, (kind, pts) in enumerate(groups):
            if kind == "run":
                e = self.city.edges[pts[0][3]]
                if not (outer and e.quay):
                    self.run(pts, foot, outer)
            else:
                prev = groups[gi - 1]
                nxt = groups[(gi + 1) % len(groups)]
                if prev[0] == "run" and nxt[0] == "run":
                    self.corner(prev[1], pts, nxt[1], foot, outer)

    def params(self, p):
        d = district_at(p)
        (w0, w1), depth, (h0, h1) = L.LOTS[d]
        return d, (w0, w1), depth, (h0, h1)

    def add(self, poly, front, d, h, outer, row=0):
        zs = [p[2] for p in front]
        rise = 0.0
        if outer:
            c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
            rise = max(0.0, L.terrain(*c) - max(zs))
        zb = min(zs) - (4.0 if outer else 1.0)
        self.boxes.append(([p[:2] for p in poly], zb, max(zs) + L.CURB_H + h + rise, d))

    def run(self, pts, foot, outer):
        rl = run_len(pts)
        d, (w0, w1), depth, (h0, h1) = self.params(walk(pts, rl / 2))
        if rl < 0.6 * w0:
            return
        cnt = max(1, round(rl / ((w0 + w1) / 2)))
        rows = L.OUTER_ROWS[d] if outer else 1
        for k in range(cnt):
            f0, f1 = walk(pts, rl * k / cnt), walk(pts, rl * (k + 1) / cnt)
            c = walk(pts, rl * (k + 0.5) / cnt)
            if self.gap(c):
                continue
            u = norm(sub(f1, f0))
            if u == (0.0, 0.0):
                continue
            nl = left(u)
            passage = outer and self.rng.random() < L.PASSAGE.get(d, 0.0)
            skip_rows = (rows if d == "mahalle" else rows - 1) if passage else 0
            off = 0.0
            for row in range(rows):
                dep = depth if row == 0 else L.OUTER_ROW_DEPTH
                h = self.rng.uniform(h0, h1) if row == 0 else self.rng.uniform(h0, h1 + 4)
                placed = False
                for f in ((1.0, 0.75, 0.5, 0.3) if row == 0 else (1.0, 0.6)):
                    b0, b1 = add(f0, mul(nl, off + dep * f)), add(f1, mul(nl, off + dep * f))
                    if self.ok([b0, b1], foot, outer):
                        placed = True
                        break
                if not placed:
                    break
                a0, a1 = add(f0, mul(nl, off)), add(f1, mul(nl, off))
                if row >= skip_rows:
                    self.add([(*a0, f0[2]), (*a1, f1[2]), (*b1, f1[2]), (*b0, f0[2])], [f0, f1, c], d, h, outer, row)
                off += dep * f
            if passage and d == "mahalle":
                self.stairs(f0, f1, c, nl, off)

    def stairs(self, f0, f1, c, nl, length):
        # Stair lane climbing out of the street between the houses (visual: the hill goes on).
        w = max(2.5, math.dist(f0[:2], f1[:2]) - 2.0)
        u = norm(sub(f1, f0))
        n = max(4, int(length / 3))
        top = max(c[2] + 3.0, L.terrain(*add(c, mul(nl, length))))
        for k in range(n):
            o0, o1 = length * k / n, length * (k + 1) / n
            m0, m1 = add(c, mul(nl, o0)), add(c, mul(nl, o1))
            poly = [add(m0, mul(u, -w / 2)), add(m0, mul(u, w / 2)), add(m1, mul(u, w / 2)), add(m1, mul(u, -w / 2))]
            z = c[2] + L.CURB_H + (top - c[2]) * (k + 1) / n
            self.steps.append((poly, c[2] - 1.0, z, "mahalle"))

    def corner(self, a, arc, b, foot, outer):
        # Convex corner (a left turn): one building wraps the rounded corner.
        da = norm(sub(a[-1], a[-2])) if len(a) > 1 else None
        db = norm(sub(b[1], b[0])) if len(b) > 1 else None
        if not da or not db or cross(da, db) <= 0:
            return
        ea, eb = self.city.edges[a[0][3]], self.city.edges[b[0][3]]
        if outer and (ea.quay or eb.quay):
            return
        c = arc[len(arc) // 2]
        if self.gap(c):
            return
        d, _, depth, (h0, h1) = self.params(c)
        for f in (1.0, 0.6):
            ia = add(a[-1], mul(left(da), depth * f))
            ib = add(b[0], mul(left(db), depth * f))
            if self.ok([ia, ib], foot, outer):
                front = [a[-1]] + arc + [b[0]]
                poly = [p[:3] for p in front] + [(*ib, b[0][2]), (*ia, a[-1][2])]
                self.add(poly, front, d, self.rng.uniform(h0, h1) + 1.5, outer)
                return


def land_plate(ring):
    # Land beyond the streets: from the outer sidewalk edge (hole) out to LAND_* and the coast, as one ngon with
    # a slit. z: the street edge, the terrain, the quay at curb height.
    zc = L.CURB_H
    north = densify([(L.LAND_W, L.LAND_N), COAST[0]], 10)
    south = densify([COAST[-1], (L.LAND_W, L.LAND_S)], 10)
    west = densify([(L.LAND_W, L.LAND_S), (L.LAND_W, L.LAND_N)], 10)
    outer = [(x, y, L.terrain(x, y) + zc) for x, y in north[:-1]]
    outer += [(x, y, zc) for x, y in COAST]
    outer += [(x, y, L.terrain(x, y) + zc) for x, y in south[1:] + west[1:-1]]
    if signed_area(outer) < 0:
        outer.reverse()
    hole = [(p[0], p[1], p[2] + zc) for p in ring]
    if signed_area(hole) > 0:
        hole.reverse()
    i, j = min(((i, j) for i in range(0, len(outer), 3) for j in range(0, len(hole), 2)),
               key=lambda ij: math.dist(outer[ij[0]][:2], hole[ij[1]][:2]))
    return outer[i:] + outer[:i] + [outer[i]] + hole[j:] + hole[:j] + [hole[j]], outer


def rail_lots(rng):
    # A row of buildings past the railway: the city goes on.
    if not L.RAIL:
        return []
    line = densify(L.RAIL, 2.0)
    out = []
    s, total = 0.0, run_len([(*p, 0) for p in line])
    pts = [(*p, 0.0) for p in offset_line(line, -(L.RAIL_W / 2 + 3))]
    while s < total - 6:
        w = rng.uniform(10, 16)
        f0, f1 = walk(pts, s), walk(pts, min(s + w, total))
        s += w
        nl = left(norm(sub(f0, f1)))  # away from the rail (south)
        poly = [f0[:2], add(f0, mul(nl, 14)), add(f1, mul(nl, 14)), f1[:2]]
        if any(in_water(p) for p in poly):
            continue
        out.append((poly, -3.0, rng.uniform(7, 14), "sanayi"))
    return out


def filler(network, land, rng):
    # The city beyond the edge rows: brick-bonded cells of houses (rotated off the axes) on the remaining land.
    ang = math.radians(8)
    ca, sa = math.cos(ang), math.sin(ang)
    land2 = [p[:2] for p in land]
    net_line = [p[:2] for p in network] + [network[0][:2]]
    out = []
    pitch, cell = 25.0, 22.0
    i0, i1, j0, j1 = getattr(L, "FILLER_CELLS", (-17, 17, -17, 17))
    for j in range(j0, j1 + 1):
        for i in range(i0, i1 + 1):
            cx, cy = (i + (0.5 if j % 2 else 0.0)) * pitch, j * pitch
            corners = [(cx + dx * cell / 2, cy + dy * cell / 2) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            corners = [(x * ca - y * sa, x * sa + y * ca) for x, y in corners]
            c = (sum(p[0] for p in corners) / 4, sum(p[1] for p in corners) / 4)
            d = district_at(c)
            margin = L.LOTS[d][1] + 3  # packs against the edge row; deeper rows may overlap
            if any(not point_in_poly(p, land2) or in_water(p) or point_in_poly(p, network)
                   or dist_to_polyline(p, L.RAIL) < L.RAIL_W / 2 + 3 or dist_to_polyline(p, net_line) < margin
                   or dist_to_polyline(p, COAST) < 30 or any(point_in_poly(p, k) for k in KEEP_OUT)
                   for p in corners):
                continue
            k = rng.choice((1, 2, 2, 3))
            (h0, h1) = L.LOTS[d][2]
            for m in range(k):
                a0, a1 = corners[0], corners[1]
                b0, b1 = corners[3], corners[2]
                f0, f1 = m / k, (m + 1) / k
                poly = [add(a0, mul(sub(a1, a0), f0)), add(a0, mul(sub(a1, a0), f1)),
                        add(b0, mul(sub(b1, b0), f1)), add(b0, mul(sub(b1, b0), f0))]
                out.append((poly, -4.0, L.terrain(*c) + L.CURB_H + rng.uniform(h0, h1 + 3), d))
    return out


def build():
    city = City()
    rng = random.Random(1453)
    faces = city.faces()
    outer_face = min(faces, key=signed_area)
    network = unloop(offset_poly(outer_face, L.SIDEWALK))  # outline of streets + sidewalks
    lots = Lots(city, rng, network)
    blocks = []
    for poly in faces:
        outer = poly is outer_face
        ring = offset_poly(poly, L.SIDEWALK)  # vertex i pairs with curb vertex i (sidewalk quads)
        foot = network if outer else unloop(list(ring))
        cen = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
        square = (not outer) and any(point_in_poly(s, poly) for s in L.SQUARES)
        blk = {"curb": poly, "ring": ring, "foot": foot, "outer": outer, "square": square,
               "district": district_at(cen), "core": None}
        if not square:
            lots.build(foot, outer)
            if not outer and not any(point_in_poly(g[:2], poly) for g in L.GAPS):
                blk["core"] = unloop(offset_poly(foot, 1.0))  # follows the ground: z - 2 .. z + 6 per vertex
        blocks.append(blk)
    plate, land_outline = land_plate(network)
    return city, blocks, {"lots": lots.boxes + filler(network, land_outline, rng), "steps": lots.steps, "plate": plate, "land": land_outline,
                          "rail_lots": rail_lots(rng), "network": network}


if __name__ == "__main__":
    c, bl, ex = build()
    print("nodes", len(c.nodes), "edges", len(c.edges), "blocks", len(bl), "lots", len(ex["lots"]))
    for w in c.warnings:
        print("WARN", w)
    for e in c.edges:
        g = e.max_grade()
        if g > 0.10:
            print(f"grade {c.names[e.a]}-{c.names[e.b]} {g * 100:.1f}% L={e.L:.0f} ra={e.ra:.1f} rb={e.rb:.1f}")
