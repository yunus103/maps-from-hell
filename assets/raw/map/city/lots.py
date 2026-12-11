# Re-runs B's deterministic blockout generator (blockout/citygen.py, seed 1453) and records, per building lot,
# what the dressing needs: street frontage, row, corner arc, district. Pure Python (no bpy). The lot polygons
# are the same ones B extrudes into BLD_* / COL_bld_*, so visual buildings and collision boxes coincide.
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "blockout")))
import citygen as G  # noqa: E402
L = G.L  # layout.py, or layout_<MAP_LAYOUT>.py (citygen)

LOTS = []  # dicts: kind (row | corner | filler | rail), poly, front, row, outer, district, zb, zt


class _Lots(G.Lots):
    def add(self, poly, front, d, h, outer, row=0):
        super().add(poly, front, d, h, outer, row)
        _, zb, zt, _ = self.boxes[-1]
        rec = {"poly": [tuple(p[:2]) for p in poly], "zs": [p[2] for p in poly], "district": d, "outer": outer,
               "row": row, "zb": zb, "zt": zt, "h": h}
        if len(poly) > 4:  # corner: front = a[-1] + arc + b[0], then the two back points
            rec["kind"] = "corner"
            rec["front"] = [tuple(p[:3]) for p in poly[:-2]]
        else:
            rec["kind"] = "row"
            rec["front"] = [tuple(poly[0][:3]), tuple(poly[1][:3])]
        LOTS.append(rec)


def build():
    LOTS.clear()
    G.Lots = _Lots
    city, blocks, ex = G.build()
    n_rec = len(LOTS)
    # ex["lots"] = Lots.boxes (recorded above, same order) + filler; rail lots separately.
    for poly, zb, zt, d in ex["lots"][n_rec:]:
        LOTS.append({"kind": "filler", "poly": [tuple(p[:2]) for p in poly], "district": d, "outer": True, "row": 9,
                     "zb": zb, "zt": zt})
    for poly, zb, zt, d in ex["rail_lots"]:
        LOTS.append({"kind": "rail", "poly": [tuple(p[:2]) for p in poly], "district": d, "outer": True, "row": 9,
                     "zb": zb, "zt": zt})
    return city, blocks, ex, list(LOTS)


if __name__ == "__main__":
    import collections
    city, blocks, ex, lots = build()
    c = collections.Counter((l["kind"], l["row"], l["district"]) for l in lots)
    for k in sorted(c):
        print(k, c[k])
    print("total", len(lots), "boxes in ex", len(ex["lots"]), "rail", len(ex["rail_lots"]))
