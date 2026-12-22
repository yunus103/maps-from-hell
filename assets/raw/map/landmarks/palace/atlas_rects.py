# Pixel contract of atlas slot 7 (palace), shared by make_atlas.py (system Python) and build_palace.py (Blender):
# SIZES = the pictures, RECTS = where the deterministic packer puts them (x, y, w, h from the slot's top-left).
SLOT_PX = 512
PAD = 2             # free pixels round every picture (its edge colour is bled into them)
SIZES = {
    "leaf": (92, 232),         # one leaf of the white iron gates (inner edge right)
    "wing": (64, 180),         # palace wing: one window bay, two storeys
    "spandrel": (128, 116),    # arch spandrel, left edge = keystone axis, bottom edge = springing
    "bay": (132, 100),         # street-wall bay: rusticated courses fanning round a rosette roundel
    "pavwin": (50, 116),       # corner pavilion: arched window, cut out round the head
    "pavtop": (68, 90),       # corner pavilion, carved upper stage
    "panel": (54, 148),        # Saltanat side panel: salmon marble, wreathed oval
    "crest": (132, 116),       # carved crest cut-out: volutes, shell, foliage, pine cone
    "trophy": (88, 78),       # Hazine: carved field above a blind niche
    "hside": (64, 76),         # Hazine side crest: roundel under an arch, garland, shell
    "pinn": (40, 76),          # attic aedicule: consoles, roundel, segmental hood
    "relief": (24, 110),       # candelabra strip
    "entab": (180, 48),        # architrave + rosette frieze between consoles, 6 modules
    "lattice": (148, 30),      # pierced balustrade
    "cresting": (120, 16),     # lace cresting over the balustrade
    "modil": (120, 14),        # cornice soffit: modillions
    "archi": (120, 16),        # archivolt mouldings, along the arc
    "tymp": (84, 36),          # segmental hood tympanum
    "railing": (96, 58),      # sea-fence iron panel
    "seagate": (50, 78),       # sea-gate iron leaves
    "win_arch": (40, 98),     # Muayede lower window
    "win_twin": (50, 98),     # Muayede upper window: twin lights under one arch
    "balusters": (90, 24),
    "coffer": (60, 38),        # white coffers (Saltanat)
    "coffer_r": (44, 36),      # red ground, white rosettes (Hazine)
    "flutes": (32, 56),
    "capital": (42, 46),
    "urn": (24, 42),
    "rosette": (44, 44),
    "shell": (56, 28),
    "cartouche": (48, 60),
    "garland": (68, 22),
    "marble": (64, 64),        # plain veined marble
    "tugra": (100, 75),
    "spray": (64, 48),        # garden-side oval of both gates: gilt laurel, no lettering
    "gpanel": (120, 18),       # Hazine, garden side: gilt lines on green, unreadable on purpose
    "frond": (100, 30),        # one palm frond, stem on the middle line, cut out
    "setts": (46, 46),         # grey granite setts of the Hazine forecourt
    "flag": (66, 44),
    "sign150": (56, 72),
    "signno": (56, 72),
    "inscription": (218, 32),
}


def pack(sizes=None):
    """Max-rects, best short side fit, biggest first (dolmabahce packs its slot 6 with it too)."""
    free = [(0, 0, SLOT_PX, SLOT_PX)]
    out = {}
    for k, (w, h) in sorted((sizes or SIZES).items(), key=lambda kv: (-max(kv[1]), -min(kv[1]), kv[0])):
        W, H = w + 2 * PAD, h + 2 * PAD
        best = None
        for x, y, fw, fh in free:
            if W <= fw and H <= fh:
                key = (min(fw - W, fh - H), max(fw - W, fh - H), y, x)
                if best is None or key < best[0]:
                    best = (key, x, y)
        if best is None:
            raise SystemExit(f"atlas slot full at {k}")
        _, x, y = best
        out[k] = (x + PAD, y + PAD, w, h)
        nf = []
        for fx, fy, fw, fh in free:
            if x >= fx + fw or x + W <= fx or y >= fy + fh or y + H <= fy:
                nf.append((fx, fy, fw, fh))
                continue
            if x > fx:
                nf.append((fx, fy, x - fx, fh))
            if x + W < fx + fw:
                nf.append((x + W, fy, fx + fw - x - W, fh))
            if y > fy:
                nf.append((fx, fy, fw, y - fy))
            if y + H < fy + fh:
                nf.append((fx, y + H, fw, fy + fh - y - H))
        free = [a for i, a in enumerate(nf) if not any(
            j != i and b[0] <= a[0] and b[1] <= a[1] and b[0] + b[2] >= a[0] + a[2] and b[1] + b[3] >= a[1] + a[3]
            and (a != b or j < i) for j, b in enumerate(nf))]
    return out


if __name__ == "__main__":
    r = pack()
    print(sum(w * h for _, _, w, h in r.values()) / SLOT_PX ** 2, "of the slot used")
