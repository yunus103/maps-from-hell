# Beşiktaş layout as data (pure Python, no bpy), same format as assets/raw/map/blockout/layout.py.
# Build: MAP_LAYOUT=besiktas blender --background --factory-startup --python assets/raw/map/blockout/build_blockout.py
#        (-> assets/raw/map/besiktas/besiktas.blend), then export_city.py with MAP_OUT=public/map/besiktas.
# Blender coordinates: X east, Y north, Z up, metres. The sea is south-east of the shore road.
#
# S3b: traced over the OSM reference at ONE uniform scale (osm_ref.py TO_GAME: game = 0.5 (real + (100, 130)),
# osm/ref_game.png), so the real angles survive: Barbaros Bulvarı runs straight up from the shore, the shore road is
# the long SW -> NE diagonal (Meclis-i Mebusan / Dolmabahçe Cd past the stadium and the palace -> Beşiktaş Cd ->
# Çırağan Cd), Ortabahçe Cd and Şair Nedim Cd fan out NNW from the square, the çarşı is a tight grid of short
# blocks between Ortabahçe, Köyiçi and Barbaros. Simplified (one street where OSM has three), widened to the width
# rule, a few streets nudged so blocks still hold houses; the landmarks stand where they really are (SPOTS).
# Node coordinates are game metres read off ref_game.png / the OSM junction dump; "via" points trace the curves.
#   sahil    shore road, palace, stadium, Dolmabahçe Camii + saat kulesi, iskele square, the strip along Çırağan
#   meydan   Beşiktaş square round the Ortabahçe / Beşiktaş Cd / Barbaros mouths
#   carsi    the market grid (Köyiçi, Şehit Asım = balık pazarı, Hasfırın, Mumcu Bakkal)
#   mahalle  Akaretler / Vişnezade / Maçka slope, Türkali, Abbasağa, Cihannüma / Serencebey, Yıldız
#   sanayi   only a pocket: Dolmabahçe Gazhane (the old gasworks) west of the stadium, mechanic / garage / dealer
# Seams (road works, the map continues later): Kabataş (D0), Harbiye (KN), Maçka (MC), Levent (B5), Ortaköy (C10).
# Rules (layout.py): every node >= 2 streets (dead ends visual only); a node with >= 5 streets drives as a
# roundabout (none here); junctions are flat at their z; grade <= 12.5 % (exporter), avenues <= ~8 %.
import math

SIDEWALK = 2.5
CURB_H = 0.15
CURB_R = 5.0
JUNCTION_PAD = 0.5
WATER_Z = -1.2
TRAP_COUNT = 20
# Width rule (S3b contract): one-way >= 8 m, two-way >= 10 m, avenues 13 m, shore road 16 m, Barbaros 2 x 9 m + 3 m
# median. Class defaults below; streets override with opts "w". check_layout.py and export_city.py enforce it.
WIDTH = {"alley": 10.0, "street": 10.0, "avenue": 13.0}
WIDTH_ONEWAY = {"alley": 8.0, "street": 9.0, "avenue": 13.0}
SHORE_W = 16.0
BARBAROS_W, BARBAROS_MEDIAN = 21.0, 3.0
WIDTH_MIN_BY_NAME = {"Barbaros Bulvarı": BARBAROS_W, "Beşiktaş Caddesi": SHORE_W, "Dolmabahçe Caddesi": SHORE_W,
                     "Çırağan Caddesi": SHORE_W, "Meclis-i Mebusan Caddesi": SHORE_W}


def width_min(one_way, speed, name):
    """Minimum carriageway width for a street (the contract's rule)."""
    w = 8.0 if one_way else 10.0
    if speed == "avenue":
        w = max(w, 13.0)
    return max(w, WIDTH_MIN_BY_NAME.get(name, 0.0))


def _lerp(x, pts):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
        if x <= x1:
            return v0 + (v1 - v0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def fillet(prev, corner, nxt, r, n=4):
    """Round a street bend: the arc of radius r tangent to prev -> corner and corner -> nxt. Returns the arc's via
    points (first tangent point included) and its end tangent point, where the node goes. Used where two streets
    met at a sharp two-street node: citygen closes the outside of such a node with a straight chord, which cut the
    carriageway, and the block behind it (garden wall, buildings) stood in the road and in the pedestrians' path."""
    ux, uy = corner[0] - prev[0], corner[1] - prev[1]
    vx, vy = nxt[0] - corner[0], nxt[1] - corner[1]
    lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
    ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
    turn = math.acos(max(-1.0, min(1.0, ux * vx + uy * vy)))
    t = r * math.tan(turn / 2)
    s = 1 if ux * vy - uy * vx > 0 else -1   # left turn: centre on the left
    t1 = (corner[0] - ux * t, corner[1] - uy * t)
    t2 = (corner[0] + vx * t, corner[1] + vy * t)
    c = (t1[0] - uy * s * r, t1[1] + ux * s * r)
    a0 = math.atan2(t1[1] - c[1], t1[0] - c[0])
    arc = [(round(c[0] + r * math.cos(a0 + s * turn * k / n), 2), round(c[1] + r * math.sin(a0 + s * turn * k / n), 2))
           for k in range(n)]
    return arc, (round(t2[0], 2), round(t2[1], 2))


def toward(p, q, d):
    """The point d metres from p towards q."""
    k = d / math.hypot(q[0] - p[0], q[1] - p[1])
    return round(p[0] + (q[0] - p[0]) * k, 2), round(p[1] + (q[1] - p[1]) * k, 2)


SHORE_Y = [(-480, -330), (-400, -280), (-361, -207), (-292, -138), (-219, -97), (-188, -53), (-81, -14), (-9, 11),
           (57, 28), (148, 49), (262, 80), (480, 140)]


def terrain(x, y):
    # Ground height: flat along the shore road, climbing inland. d = metres north of the shore road. Gentle in the
    # Dolmabahçe valley (stadium), the Akaretler / Maçka slope to the west, the flat çarşı band, Barbaros an even
    # climb, steep Serencebey / Yıldız to the east.
    d = y - _lerp(x, SHORE_Y)
    g = _lerp(x, [(-480, 0.030), (-330, 0.030), (-260, 0.055), (-120, 0.060), (-40, 0.050), (60, 0.050),
                  (150, 0.055), (200, 0.075), (480, 0.075)])
    cap = _lerp(x, [(-480, 12.0), (-330, 13.0), (-200, 13.0), (-60, 12.0), (60, 12.0), (150, 14.0), (220, 16.0),
                    (480, 16.0)])
    u = d - _lerp(x, [(-480, 70.0), (-330, 40.0), (-250, 20.0), (-120, 18.0), (-40, 30.0), (20, 60.0), (140, 60.0),
                      (200, 25.0), (480, 25.0)])
    rise = 0.0 if u <= 0 else u * u / 40.0 if u < 20 else u - 10.0
    v = g * rise
    return -2.0 * math.log(math.exp(-v / 2.0) + math.exp(-cap / 2.0)) if v > 0 else 0.0  # smooth min(v, cap)


XY = {
    # shore road, Kabataş works (SW) -> Ortaköy works (NE)
    "D0": (-400, -280), "D1": (-361, -207), "C0": (-292, -138), "C1": (-219, -97), "C2": (-188, -53),
    "C3": (-130, -31.5), "C4": (-81, -14), "C5": (-9, 11.5), "KM": (57, 28), "C7": (88, 33), "B1": (148, 49),
    "C8": (177, 57), "C9": (262, 80), "C10": (367, 111),
    # stadium loop: Dolmabahçe Gazhane Cd (GS, GN, west), Kadırgalar Cd (C0 -> KN, east), Bayıldım Cd up to Maçka
    "GS": (-462, -150), "GN": (-462, -40), "KN": (-384, -8), "BY0": (-304, 2), "BY1": (-335, 68), "MC": (-350, 121),
    # iskele square: Hayrettin İskelesi Sk (C5 -> IS -> Q1), Cezayir Cd (Q1 -> C7)
    "IS": (64, -62), "Q1": (117, -8),
    # Akaretler / Vişnezade: Süleyman Seba Cd (C5, SS1 .. SS9 -> MC), Spor Cd (C4 -> SS2), Vişnezade Tekne (C2 -> VZ),
    # Baba Efendi (VZ -> AY1), Vişneli Tekke (VZ -> AY3), Prof. Alaaddin Yavaşça (AY4 -> AY3 -> AY1), Acısu (AY4)
    "SS1": (-38, 40), "SS2": (-85, 52), "SS4": (-155, 65), "SS7": (-233, 98), "SS9": (-282, 118),
    "VZ": (-190, -20), "AY1": (-160, 25), "AY3": (-222, 48), "AY4": (-277, 49),
    # Maçka slope: Enis Akaygen (SS4 -> EA1 -> EA3 -> MM1), Maçka Meydanı (SS7 -> MM1), Maçka Talimyeri (SS9 -> MT1),
    # Çatlakçeşme (CC1 -> EA3 -> SN5)
    "EA1": (-162, 134), "EA3": (-178, 168), "MM1": (-216, 156), "MT1": (-289, 152), "CC1": (-247, 215),
    # Şair Nedim Cd (SS1 -> SN2 -> SN4 -> SN5 -> SN7), Çelebioğlu / Şair Veysi (CE), Hattat Tahsin (HT)
    "SN2": (-55, 90), "SN4": (-116, 161), "SN5": (-136, 176), "SN7": (-148, 237), "CE": (-45, 140), "HT": (-62, 178),
    # Ihlamurdere Cd (O3 -> I1 .. I4)
    "I1": (-19, 148), "I2": (-36, 177), "I3": (-33, 222), "I4": (-45, 252),
    # çarşı: Ortabahçe Cd (KM -> O2 -> O3), Köyiçi Cd (K1 .. HF), Hasfırın Cd (HF -> H2 -> B2), the alleys X1 .. X3
    "O2": (12, 95), "O3": (-8, 122), "K1": (24, 123), "K2": (48, 122), "K3": (72, 121), "HF": (98, 112),
"X1": (42, 90), "X2": (78, 62), "X3": (70, 92),
    # Abbasağa: Şehit Asım Cd (K1 -> SA1 -> SA2 -> SA4), Uzuncaova (SA4 -> UZ), Maşuklar Yokuşu (SA2 -> MY -> MY2),
    # Selamlık Cd (MY -> AK1), Akmazçeşme (HF -> AK1 -> AK3), Akdoğan (AK3 -> AD2)
    "SA1": (25, 147), "SA2": (34, 180), "SA4": (26, 226), "UZ": (20, 254), "MY": (66, 230), "MY2": (70, 258),
    "AK1": (105, 147), "AK3": (106, 198), "AD2": (110, 258),
    # Barbaros Bulvarı, shore -> Levent works
    "B2": (147, 108), "B4": (150, 195), "B5": (157, 255),
    # Cihannüma / Serencebey: Serencebey Yokuşu (C8 -> SE2 .. SE5), Dalbudak (B3 -> CH), Mazharpaşa (B4 -> MZ -> SE3),
    # Mehmet Ali Bey (B5 -> MA), Saray Cd (MA -> SR), Sadıkoğlu / Sinanpaşa Kuyu (SE2 -> SK -> C9)
    "SE2": (201, 124), "SE3": (217, 160), "SE4": (248, 211), "SE5": (270, 254), "MZ": (190, 178),
    "MA": (201, 212), "SR": (204, 262), "SK": (242, 98),
    # Yıldız: Asariye Cd (C10 -> AS1 -> AS2 -> AS4), Çitlenbik (SE3 -> AS1), Sinanpaşa Mescidi (AS2 -> EM -> HV),
    # Hasırcı Veli (SE4 -> HV -> EK), Eskikonak (EM -> EK -> EK2), Döngel (EK2 -> NF), Şair Naifi (HV -> NF -> SE5)
    "AS1": (362, 135), "AS2": (364, 166), "AS4": (356, 240), "EM": (325, 167), "HV": (290, 190), "EK": (328, 199),
    "EK2": (328, 226), "NF": (287, 228),
}
# Sharp two-street bends, filleted (fillet()). The arc goes in one street and the node on the other's straight run,
# a few metres clear of the arc where there is room: a junction disc that still holds part of the curve closes it
# with a chord again. X1 (Leşger -> Köyiçi Meydan Sk): arc in Leşger, node 2.5 m up Köyiçi Meydan (the grocer's
# place needs the rest). I4 (Ihlamurdere Cd -> Yaverağa Sk) and SR (Saray Cd -> SE5): arc in the arriving street,
# node 4 m along the leaving one. MA (Mehmet Ali Bey Sk -> Saray Cd), SK (Sadıkoğlu -> Sinanpaşa Kuyu) and AS4 (Asariye
# Cd -> Şerefli Veli Sk): the leaving street bends again soon after, so the arc is in it and the node 6 m back on the
# arriving street's straight run.
_arc, _t2 = fillet(XY["X3"], XY["X1"], XY["K2"], 7.0)
ARC_X1, XY["X1"] = _arc + [_t2], toward(_t2, XY["K2"], 2.5)
_arc, _t2 = fillet(XY["I3"], XY["I4"], (-12, 258), 8.0)
ARC_I4, XY["I4"] = _arc + [_t2], toward(_t2, (-12, 258), 4.0)
_arc, _t2 = fillet((178, 238), XY["MA"], (212, 230), 8.0)
ARC_MA, XY["MA"] = _arc + [_t2], toward(_arc[0], (178, 238), 6.0)
_arc, _t2 = fillet((230, 120), XY["SK"], (256, 98), 8.0)
ARC_SK, XY["SK"] = _arc + [_t2], toward(_arc[0], (230, 120), 6.0)
_arc, _t2 = fillet((212, 230), XY["SR"], XY["SE5"], 8.0)
ARC_SR, XY["SR"] = _arc + [_t2], toward(_t2, XY["SE5"], 4.0)
_arc, _t2 = fillet((365, 203), XY["AS4"], (342, 230), 8.0)
ARC_AS4, XY["AS4"] = _arc + [_t2], toward(_arc[0], (365, 203), 6.0)
Z = {  # name: z override (rounded terrain otherwise); fixed for the grade fit
    "B1": 0.0, "B2": 1.75, "B4": 5.5, "B5": 7.25,  # Barbaros: an even <= 8 % climb between its wide junctions
}
GRADE_FIT = {"avenue": 0.08, "street": 0.115, "alley": 0.115}  # citygen pulls node heights down to these
NODES = {k: (x, y, Z.get(k, round(terrain(x, y) * 4) / 4)) for k, (x, y) in XY.items()}
NODE_RADIUS = {}

SH = {"w": SHORE_W}
BB = {"w": BARBAROS_W, "median": BARBAROS_MEDIAN, "name": "Barbaros Bulvarı"}


def nm(name, **kw):
    return dict(name=name, **kw)


EDGES = [
    # shore road; the palace side (C0 .. C4) keeps no buildings: quay flag
    ("D0", "D1", "avenue", nm("Meclis-i Mebusan Caddesi", **SH)),
    ("D1", "C0", "avenue", nm("Meclis-i Mebusan Caddesi", **SH)),
    ("C0", "C1", "avenue", nm("Dolmabahçe Caddesi", quay=True, via=[(-266.5, -121)], **SH)),
    ("C1", "C2", "avenue", nm("Dolmabahçe Caddesi", quay=True, via=[(-200, -67)], **SH)),
    ("C2", "C3", "avenue", nm("Dolmabahçe Caddesi", quay=True, **SH)),
    ("C3", "C4", "avenue", nm("Dolmabahçe Caddesi", quay=True, **SH)),
    ("C4", "C5", "avenue", nm("Beşiktaş Caddesi", **SH)),
    ("C5", "KM", "avenue", nm("Beşiktaş Caddesi", **SH)),
    ("KM", "C7", "avenue", nm("Beşiktaş Caddesi", **SH)),
    ("C7", "B1", "avenue", nm("Beşiktaş Caddesi", **SH)),
    ("B1", "C8", "avenue", nm("Beşiktaş Caddesi", **SH)),
    ("C8", "C9", "avenue", nm("Çırağan Caddesi", **SH)),
    ("C9", "C10", "avenue", nm("Çırağan Caddesi", **SH)),
    # stadium loop
    ("D1", "GS", "street", nm("Dolmabahçe Gazhane Caddesi", via=[(-404, -182)])),
    ("D0", "GS", "street", nm("İnönü Caddesi", via=[(-452, -222)])),
    ("GS", "GN", "street", nm("Dolmabahçe Gazhane Caddesi")),
    ("GN", "KN", "street", nm("Kadırgalar Caddesi", via=[(-425, -20)])),
    ("C0", "KN", "avenue", nm("Kadırgalar Caddesi")),
    ("KN", "BY0", "street", nm("Bayıldım Caddesi", via=[(-366, 4), (-356, -30), (-330, -46), (-306, -30)])),
    ("BY0", "BY1", "street", nm("Bayıldım Caddesi", via=[(-316, 34)])),
    ("BY1", "MC", "street", nm("Bayıldım Caddesi")),
    # iskele square
    ("C5", "IS", "street", nm("Hayrettin İskelesi Sokağı", via=[(14, -12), (42, -46)])),
    ("IS", "Q1", "street", nm("Hayrettin İskelesi Sokağı")),
    ("Q1", "C7", "street", nm("Cezayir Caddesi", via=[(105, -3), (90, 20)])),
    # Akaretler / Vişnezade
    ("C5", "SS1", "street", nm("Süleyman Seba Caddesi", w=12.0)),
    ("SS1", "SS2", "street", nm("Süleyman Seba Caddesi", w=12.0)),
    ("SS2", "SS4", "street", nm("Süleyman Seba Caddesi", w=12.0)),
    ("SS4", "SS7", "street", nm("Süleyman Seba Caddesi", w=12.0, via=[(-195, 79)])),
    ("SS7", "SS9", "street", nm("Süleyman Seba Caddesi", w=12.0)),
    ("SS9", "MC", "street", nm("Süleyman Seba Caddesi", w=12.0, via=[(-320, 128)])),
    ("C4", "SS2", "street", nm("Spor Caddesi", via=[(-84, 20)])),
    ("C2", "VZ", "alley", nm("Vişnezade Tekne Sokağı")),
    ("VZ", "AY1", "alley", nm("Baba Efendi Sokağı", oneWay=True, via=[(-163, 3)])),
    ("VZ", "AY3", "alley", nm("Vişneli Tekke Sokağı", via=[(-201, -12)])),
    ("AY3", "AY1", "alley", nm("Prof. Alaaddin Yavaşça Sokağı", oneWay=True, via=[(-186, 31)])),
    ("AY4", "AY3", "street", nm("Prof. Alaaddin Yavaşça Sokağı", via=[(-250, 50)])),
    ("AY1", "SS4", "alley", nm("Enis Akaygen Sokağı")),
    ("AY4", "BY0", "street", nm("Acısu Sokağı", via=[(-262, 24), (-280, 10)])),
    ("AY4", "SS9", "street", nm("Acısu Sokağı", via=[(-283, 82)])),
    # Maçka slope
    ("SS4", "EA1", "street", nm("Enis Akaygen Sokağı", via=[(-153, 105)])),
    ("EA1", "EA3", "street", nm("Enis Akaygen Sokağı")),
    ("EA3", "MM1", "alley", nm("Enis Akaygen Sokağı")),
    ("SS7", "MM1", "street", nm("Maçka Meydanı Sokağı", via=[(-226, 126)])),
    ("SS9", "MT1", "street", nm("Maçka Talimyeri Sokağı")),
    ("MT1", "MM1", "alley", nm("Aktarlar Sokağı", via=[(-252, 146)])),
    ("MT1", "CC1", "street", nm("Silahhane Sokağı", via=[(-276, 190)])),
    ("CC1", "EA3", "street", nm("Çatlakçeşme Sokağı", via=[(-214, 188)])),
    ("EA3", "SN5", "street", nm("Çatlakçeşme Sokağı", via=[(-150, 167)])),
    ("EA1", "SN4", "alley", nm("Kireçhane Sokağı", via=[(-140, 133)])),
    # Şair Nedim Cd and the Türkali side
    ("SS1", "SN2", "street", nm("Şair Nedim Caddesi", via=[(-44, 60)])),
    ("SN2", "SN4", "street", nm("Şair Nedim Caddesi", via=[(-68, 120), (-88, 145)])),
    ("SN4", "SN5", "street", nm("Şair Nedim Caddesi")),
    ("SN5", "SN7", "street", nm("Şair Nedim Caddesi", via=[(-148, 200)])),
    ("SN2", "O2", "alley", nm("Sinanpaşa Köprüsü Sokağı", via=[(-10, 95)])),
    ("O3", "CE", "alley", nm("Çelebioğlu Sokağı", via=[(-36, 116)])),
    ("CE", "I1", "alley", nm("Şair Veysi Sokağı", oneWay=True)),
    ("HT", "CE", "alley", nm("Şair Veysi Sokağı", oneWay=True, via=[(-60, 158)])),
    ("SN5", "HT", "street", nm("Hattat Tahsin Sokağı", via=[(-100, 181)])),
    ("HT", "I2", "street", nm("Hattat Tahsin Sokağı")),
    ("SN7", "I3", "street", nm("Yeniyol Sokağı", via=[(-100, 233), (-62, 229)])),
    # Ihlamurdere Cd
    ("O3", "I1", "street", nm("Ihlamurdere Caddesi")),
    ("I1", "I2", "street", nm("Ihlamurdere Caddesi", via=[(-28, 160)])),
    ("I2", "I3", "street", nm("Ihlamurdere Caddesi", via=[(-37, 200)])),
    ("I3", "I4", "street", nm("Ihlamurdere Caddesi", via=ARC_I4)),
    ("I4", "UZ", "alley", nm("Yaverağa Sokağı", via=[(-12, 258)])),
    # çarşı
    ("KM", "O2", "street", nm("Ortabahçe Caddesi", via=[(42, 46)])),
    ("O2", "O3", "street", nm("Ortabahçe Caddesi")),
    ("O3", "K1", "alley", nm("Mumcu Bakkal Sokağı")),
    ("K1", "K2", "alley", nm("Köyiçi Caddesi")),
    ("K2", "K3", "alley", nm("Köyiçi Caddesi")),
    ("K3", "HF", "alley", nm("Köyiçi Caddesi")),
    ("HF", "B2", "street", nm("Hasfırın Caddesi", via=[(122, 99)])),
    ("O2", "K1", "alley", nm("Şehit Asım Caddesi")),  # balık pazarı
    ("X1", "K2", "alley", nm("Köyiçi Meydan Sokağı", oneWay=True)),
    ("X3", "X1", "alley", nm("Leşger Sokağı", oneWay=True, via=ARC_X1)),
    ("X3", "K3", "alley", nm("Kazan Sokağı")),
    ("X2", "X3", "alley", {}),
    ("C7", "X2", "alley", {"oneWay": True}),
    ("X2", "HF", "alley", {"oneWay": True, "via": [(92, 78)]}),
    # Abbasağa
    ("K1", "SA1", "alley", nm("Şehit Asım Caddesi")),
    ("I1", "SA1", "alley", nm("Alaybeyi Sokağı")),
    ("SA1", "SA2", "street", nm("Şehit Asım Caddesi")),
    ("SA2", "SA4", "street", nm("Şehit Asım Caddesi", via=[(30, 200)])),
    ("I2", "SA2", "alley", nm("Altıntaş Sokağı", via=[(0, 184)])),
    ("SA4", "I3", "alley", nm("Mecit Ali Sokağı")),
    ("SA4", "UZ", "street", nm("Uzuncaova Caddesi")),
    ("UZ", "MY2", "alley", nm("Asmalıkahve Sokağı")),
    ("SA2", "MY", "street", nm("Maşuklar Yokuşu Sokağı", via=[(46, 200)])),
    ("MY", "MY2", "street", nm("Maşuklar Yokuşu")),
    ("MY", "AK1", "street", nm("Selamlık Caddesi", via=[(82, 178)])),
    ("HF", "AK1", "street", nm("Akmazçeşme Sokağı")),
    ("AK1", "AK3", "street", nm("Akmazçeşme Sokağı", via=[(113, 175)])),
    ("AK3", "B4", "street", nm("Abbasağa Sokağı")),
    ("AK3", "AD2", "street", nm("Akdoğan Sokağı", via=[(104, 225)])),
    ("AD2", "B5", "street", nm("Ressam Hamdi Bey Sokağı")),
    # Barbaros Bulvarı: one 21 m edge (2 x 9 m + 3 m median)
    ("B1", "B2", "avenue", BB), ("B2", "B4", "avenue", BB),
    ("B4", "B5", "avenue", dict(BB, via=[(153, 225)])),
    # Cihannüma / Serencebey
    ("C8", "SE2", "street", nm("Serencebey Yokuşu", via=[(180, 80)])),
    ("SE2", "SE3", "street", nm("Serencebey Yokuşu", via=[(206, 136)])),
    ("SE3", "SE4", "street", nm("Serencebey Yokuşu", via=[(232, 186)])),
    ("SE4", "SE5", "street", nm("Serencebey Yokuşu", via=[(262, 234)])),
    ("B2", "SE2", "street", nm("Muhtar-ı Evvel Sokağı", via=[(175, 122)])),
    ("B4", "MZ", "street", nm("Mazharpaşa Sokağı")),
    ("MZ", "SE3", "street", nm("Mazharpaşa Sokağı")),
    ("B5", "MA", "street", nm("Mehmet Ali Bey Sokağı", via=[(178, 238)])),
    ("MA", "SR", "street", nm("Saray Caddesi", via=ARC_MA + [(212, 230)] + ARC_SR)),
    ("SR", "SE5", "street", {}),
    ("SE2", "SK", "street", nm("Sadıkoğlu Sokağı", via=[(230, 120)])),
    ("SK", "C9", "street", nm("Sinanpaşa Kuyu Sokağı", via=ARC_SK + [(256, 98)])),
    # Yıldız
    ("SE3", "AS1", "street", nm("Çitlenbik Sokağı", via=[(282, 133)])),
    ("C10", "AS1", "street", nm("Asariye Caddesi")),
    ("AS1", "AS2", "street", nm("Asariye Caddesi")),
    ("AS2", "AS4", "street", nm("Asariye Caddesi", via=[(365, 203)])),
    ("AS2", "EM", "alley", nm("Sinanpaşa Mescidi Sokağı")),
    ("EM", "HV", "alley", nm("Sinanpaşa Mescidi Sokağı", via=[(294, 170)])),
    ("SE4", "HV", "street", nm("Hasırcı Veli Sokağı")),
    ("HV", "EK", "street", nm("Hasırcı Veli Sokağı", via=[(300, 196)])),
    ("EM", "EK", "alley", nm("Eskikonak Sokağı")),
    ("EK", "EK2", "alley", nm("Eskikonak Sokağı")),
    ("EK2", "NF", "alley", nm("Döngel Sokağı")),
    ("HV", "NF", "street", nm("Şair Naifi Sokağı")),
    ("NF", "SE5", "street", nm("Şair Naifi Sokağı")),
    ("AS4", "EK2", "street", nm("Şerefli Veli Sokağı", via=ARC_AS4 + [(342, 230)])),
]

# Trap candidates: (a, b, t, (kind0, kind1), ftue). kinds[0] is used by the FTUE layout.
# No "stairs" on streets under ~80 m: traps.ts puts the blocker mid-street there, and the 2.4 m stair hump was in
# plain view from inside the junction (S3 owner playtest, E_64). Edges under 55 m only ever show van / wedding.
TRAPS = [
    # çarşı: the balık pazarı lane (Şehit Asım), stalls, the tight market grid
    ("O2", "K1", 0.5, ("market", "bollards"), True),  # FTUE lie: straight up the fish market from Ortabahçe
    ("X2", "X3", 0.5, ("market", "mural"), True),
    ("K1", "K2", 0.5, ("market", "parking"), False),
    ("K2", "K3", 0.5, ("market", "van"), False),
    ("C7", "X2", 0.5, ("van", "bollards"), False),
    ("X2", "HF", 0.5, ("market", "parking"), False),
    ("SN2", "O2", 0.5, ("parking", "mural"), False),
    ("K3", "HF", 0.5, ("market", "bollards"), False),
    ("X3", "K3", 0.5, ("van", "market"), False),
    ("O2", "O3", 0.5, ("market", "parking"), False),
    ("SN2", "SN4", 0.5, ("parking", "mural"), False),
    ("SS4", "EA1", 0.5, ("pit", "parking"), False),
    ("SE2", "SE3", 0.5, ("pit", "parking"), False),
    ("KN", "BY0", 0.5, ("pit", "wall"), False),  # the Bayıldım hairpin
    # Türkali / Ihlamurdere back streets
    ("O3", "CE", 0.5, ("wall", "parking"), False),
    ("CE", "I1", 0.5, ("stairs", "mural"), False),
    ("HT", "CE", 0.5, ("stairs", "wall"), False),
    ("I1", "SA1", 0.5, ("bollards", "wedding"), True),
    ("I2", "I3", 0.5, ("pit", "van"), False),
    ("SA4", "I3", 0.5, ("mural", "pit"), False),
    ("SN4", "SN5", 0.5, ("parking", "pit"), False),
    ("EA1", "SN4", 0.5, ("wall", "parking"), False),
    # Akaretler / Vişnezade / Maçka slope
    ("SS1", "SN2", 0.5, ("parking", "pit"), True),
    ("VZ", "AY1", 0.5, ("wall", "pit"), False),
    ("AY3", "AY1", 0.5, ("wall", "parking"), False),
    ("AY1", "SS4", 0.5, ("stairs", "mural"), False),
    ("AY4", "BY0", 0.5, ("pit", "parking"), False),
    ("SS7", "MM1", 0.5, ("parking", "wedding"), False),
    ("MT1", "MM1", 0.5, ("mural", "parking"), False),
    ("EA3", "MM1", 0.5, ("wall", "parking"), False),
    ("SS9", "MT1", 0.5, ("pit", "wall"), False),
    # Abbasağa
    ("HF", "AK1", 0.5, ("market", "van"), False),
    ("AK1", "AK3", 0.5, ("parking", "mural"), False),
    ("AK3", "B4", 0.5, ("mosque", "wall"), False),  # Abbasağa Camii
    ("SA4", "UZ", 0.5, ("pit", "parking"), False),
    # Cihannüma / Serencebey / Yıldız
    ("B2", "SE2", 0.5, ("van", "parking"), False),
    ("SE3", "SE4", 0.5, ("pit", "parking"), False),
    ("AS1", "AS2", 0.5, ("mosque", "parking"), False),  # Asariye Camii
    ("AS2", "EM", 0.5, ("stairs", "mural"), False),
    ("EM", "HV", 0.5, ("wall", "teagarden"), False),
    ("EM", "EK", 0.5, ("stairs", "wall"), False),
    ("EK", "EK2", 0.5, ("stairs", "mural"), False),
    ("EK2", "NF", 0.5, ("teagarden", "wall"), False),  # Yıldız Parkı wall
    ("HV", "NF", 0.5, ("stairs", "parking"), False),
    ("SE4", "HV", 0.5, ("parking", "mural"), False),
]

# Places: (a, b, t, side, kind, shop, en, tr[, props]). side +1 = left of a->b travel.
T, B, K = {"tucked": True}, {"balcony": True}, {"kapici": True}
PLACES = [
    # shops
    ("KM", "O2", 0.62, -1, "shop", "kebab", "Usta Kebap", "Usta Kebap"),  # 0: FTUE pickup, Ortabahçe Cd
    ("O3", "K1", 0.6, -1, "shop", "kebab", "Kose Durum", "Köşe Dürüm", T),  # çarşı alley
    ("VZ", "AY3", 0.58, -1, "shop", "lahmacun", "Dayi Lahmacun", "Dayı Lahmacun", T),  # Vişneli Tekke
    ("C8", "C9", 0.62, 1, "shop", "lahmacun", "Lahmacun Palace", "Lahmacun Sarayı"),  # Çırağan Cd
    ("HF", "B2", 0.55, 1, "shop", "bakery", "Hasfirin Bakery", "Hasfırın Fırını"),
    ("SE4", "SE5", 0.62, 1, "shop", "bakery", "Hill Bakery", "Tepe Fırını", T),  # top of Serencebey
    ("X1", "K2", 0.48, 1, "shop", "grocer", "Greengrocer Hasan", "Manav Hasan"),
    ("I2", "SA2", 0.62, 1, "shop", "grocer", "Bakkal Remzi", "Bakkal Remzi", T),  # Altıntaş
    ("C5", "IS", 0.62, 1, "shop", "icecream", "Ali's Ice Cream", "Dondurmacı Ali"),  # iskele square
    ("B2", "B4", 0.62, -1, "shop", "pharmacy", "Night Pharmacy", "Nöbetçi Eczane"),  # Barbaros
    ("C7", "B1", 0.6, 1, "shop", "florist", "Nergis Florist", "Çiçekçi Nergis"),  # Beşiktaş Cd
    ("I1", "I2", 0.62, -1, "shop", "electronics", "Teknik Electronics", "Teknik Elektronik"),  # Ihlamurdere
    ("SS2", "SS4", 0.58, -1, "shop", "petshop", "Patiler Pet Shop", "Patiler Petshop"),
    ("SA2", "SA4", 0.62, 1, "shop", "stationery", "Okul Stationery", "Okul Kırtasiye"),
    # homes
    ("SA1", "SA2", 0.35, -1, "home", None, "Muhtar's Office", "Muhtarlık"),  # 14: FTUE dropoff, up Şehit Asım
    ("EA1", "EA3", 0.5, -1, "home", None, "Lale Apt.", "Lale Apt.", B),
    ("MY", "AK1", 0.55, 1, "home", None, "Cinar Apt.", "Çınar Apt.", B),
    ("C9", "C10", 0.3, -1, "home", None, "Marti Apt.", "Martı Apt.", K),
    ("C8", "C9", 0.3, -1, "home", None, "Vapur Apt.", "Vapur Apt."),
    ("C9", "C10", 0.75, -1, "home", None, "Deniz Apt.", "Deniz Apt.", K),
    ("AS2", "AS4", 0.55, 1, "home", None, "Yildiz Apt.", "Yıldız Apt."),
    ("SN7", "I3", 0.6, 1, "home", None, "Ihlamur Apt.", "Ihlamur Apt.", B),
    ("C8", "SE2", 0.6, -1, "home", None, "Serencebey Apt.", "Serencebey Apt.", K),
    ("AK3", "AD2", 0.55, 1, "home", None, "Abbasaga Apt.", "Abbasağa Apt.", B),
    ("CC1", "EA3", 0.6, 1, "home", None, "Basak Apt.", "Başak Apt."),
    ("HV", "EK", 0.55, 1, "home", None, "Gul Apt.", "Gül Apt.", K),
    ("B5", "MA", 0.6, 1, "home", None, "Hayriye Apt.", "Hayriye Apt.", B),
    ("SE3", "AS1", 0.5, -1, "home", None, "Kardesler Apt.", "Kardeşler Apt."),
    ("B2", "B4", 0.3, 1, "home", None, "Barbaros Apt.", "Barbaros Apt.", K),
    ("I4", "UZ", 0.55, -1, "home", None, "Student Flat", "Öğrenci Evi"),
    ("SS1", "SS2", 0.5, 1, "home", None, "Row Houses No 3", "Akaretler Sıra Evler No 3"),  # Akaretler
    ("SS1", "SS2", 0.6, -1, "home", None, "Row Houses No 7", "Akaretler Sıra Evler No 7"),
    ("C4", "SS2", 0.58, 1, "home", None, "Row Houses No 11", "Akaretler Sıra Evler No 11"),
    ("AY4", "AY3", 0.5, 1, "home", None, "Pensioners' Club", "Emekli Lokali"),
    ("MT1", "CC1", 0.5, -1, "home", None, "Kosk Apt.", "Köşk Apt.", B),
    ("SN5", "SN7", 0.55, 1, "home", None, "Bostan Apt.", "Bostan Apt."),
    # by the landmarks
    ("C0", "KN", 0.5, -1, "shop", "kebab", "Tribune Kebab", "Tribün Kebap"),  # Kadırgalar Cd, by the stadium
    ("D1", "GS", 0.55, 1, "home", None, "Saray Apt.", "Saray Apt."),  # across from Dolmabahçe Camii
    ("Q1", "C7", 0.6, -1, "shop", "bakery", "Iskele Simit", "İskele Simitçisi"),  # Cezayir Cd, the ferry crowd
    ("B2", "B4", 0.3, -1, "shop", "grocer", "Barbaros Kiosk", "Barbaros Büfe"),  # across from the statue
    ("KM", "O2", 0.3, 1, "shop", "kebab", "Kartal Pide", "Kartal Pide"),  # on the square, facing the eagle
    # the sanayi pocket: Dolmabahçe Gazhane (the old gasworks)
    ("GS", "GN", 0.3, 1, "mechanic", None, "Cemal's Garage", "Oto Tamir Cemal"),
    ("GS", "GN", 0.72, 1, "garage", None, "Kaya Garage", "Kaya Garaj"),
    ("GS", "D0", 0.5, 1, "dealer", None, "Bereket Motors", "Bereket Oto Galeri"),
]

# Authored signs (contract: S_<n> empties -> city.json signs[]). at = (a, b, t): the sign serves traffic going a -> b
# and faces it; posts stand on the right-hand sidewalk, gantries span the right-hand carriageway (on Barbaros the
# one carriageway, columns on the median and the sidewalk). Arrows are driver-relative (up = straight on).
DIR, LMK, DST = "direction", "landmark", "district"
WELCOME = ["Beşiktaş Belediyesi", "Hoş Geldiniz"]
SIGNS = [
    dict(kind=DIR, at=("B2", "B1", 0.45), mount="gantry", lines=["Beşiktaş İskele", "Dolmabahçe - Kabataş", "Ortaköy"],
         arrows=["up", "right", "left"]),  # straight on = up (TR signs)
    dict(kind=DIR, at=("B1", "B2", 0.55), mount="gantry", lines=["Zincirlikuyu", "Levent"], arrows=["up", "up"]),
    dict(kind=DIR, at=("C7", "B1", 0.3), lines=["Ortaköy - Bebek", "Barbaros"], arrows=["up", "left"], kerb=0.5),
    dict(kind=DIR, at=("KM", "C5", 0.35), lines=["Dolmabahçe - Kabataş", "Taksim", "Stadyum"], arrows=["up", "up", "up"]),
    dict(kind=DIR, at=("SS1", "SS2", 0.25), lines=["Akaretler", "Maçka"], arrows=["up", "up"]),
    dict(kind=LMK, at=("C1", "C0", 0.55), lines=["Beşiktaş Stadyumu"]),
    dict(kind=LMK, at=("KN", "C0", 0.6), lines=["Beşiktaş Stadyumu", "Dolmabahçe Saat Kulesi"]),
    dict(kind=LMK, at=("C0", "D1", 0.35), lines=["Dolmabahçe Saat Kulesi", "Dolmabahçe Camii"]),
    dict(kind=LMK, at=("D0", "D1", 0.55), lines=["Dolmabahçe Camii", "Dolmabahçe Saat Kulesi"]),
    dict(kind=LMK, at=("C4", "C5", 0.55), lines=["Beşiktaş İskelesi", "Kartal Heykeli"]),
    dict(kind=LMK, at=("B1", "C7", 0.45), lines=["Beşiktaş İskelesi"]),
    dict(kind=LMK, at=("O2", "KM", 0.5), lines=["Kartal Heykeli", "Beşiktaş İskelesi"]),
    dict(kind=LMK, at=("B4", "B2", 0.6), lines=["Barbaros Hayrettin Paşa Anıtı"]),
    dict(kind=LMK, at=("C8", "B1", 0.4), lines=["Barbaros Hayrettin Paşa Anıtı", "Beşiktaş İskelesi"]),
    dict(kind=DST, at=("D0", "D1", 0.2), lines=WELCOME),
    dict(kind=DST, at=("C10", "C9", 0.25), lines=WELCOME),
    dict(kind=DST, at=("B5", "B4", 0.25), lines=WELCOME),
]
SIGN_KERB = 1.2  # post foot: metres onto the sidewalk past the kerb line (per sign: kerb=)

SPAWN = {"from": "C2", "to": "C3", "t": 0.5, "lane": 5.0}
FTUE = {"spawn": {"from": "C5", "to": "KM", "t": 0.3, "lane": 5.0}, "pickup": 0, "dropoff": 14,
        "lieNode": "O2", "lieExit": ("O2", "K1")}

# Shoreline (quay wall), listed north-east -> south-west: the sea is on the left of travel (south-east).
COAST = [(620, 420), (600, 170), (470, 104), (378, 73), (273, 42), (205, 16), (175, 0), (148, -20), (110, -32),
         (92, -46), (84, -70), (62, -78), (40, -88), (-50, -122), (-180, -170), (-295, -213), (-318, -236),
         (-352, -300), (-372, -336), (-420, -420)]
LAND_N, LAND_S, LAND_W = 330, -460, -540
FERRY_PIER = [(74, -74), (82, -112)]  # Beşiktaş iskelesi (Kadıköy pier), centreline; 14 m wide
FISH_PIER = [(300, 48), (312, 18)]  # small pier off Çırağan Cd
RAIL = []
RAIL_W, RAIL_H = 14.0, 4.0

# Kept free of buildings (citygen KEEP_OUT): [0] stadium block, [1] Dolmabahçe Sarayı grounds, [2] Yıldız Parkı,
# [3] the Dolmabahçe Camii waterfront.
# (landmarks_besiktas.py reads them by index.)
KEEP_OUT = [
    # the whole stadium block between Kadırgalar, Meclis-i Mebusan and Gazhane Cd (the stadium stands free behind
    # its forecourt); the Gazhane-side workshop row west of x -440 stays
    [(-292, -138), (-384, -8), (-425, -20), (-440, -45), (-440, -160), (-404, -182), (-361, -207)],
    [(-296, -152), (-224, -112), (-196, -71), (-82, -29), (-14, -2), (4, -8), (30, -46), (50, -70), (56, -82),
     (40, -88), (-50, -122), (-180, -170), (-295, -213), (-312, -170)],
    [(386, 128), (480, 150), (480, 340), (372, 340), (372, 252), (378, 190)],
    # [3] open stone waterfront from the saat kulesi to past Dolmabahçe Camii: no houses, the sea right behind
    [(-392, -265), (-361, -207), (-318, -160), (-296, -170), (-300, -215), (-318, -236), (-352, -300), (-380, -330)],
    # [4] the iskele root: open waterfront beside the square (two houses stood on both sides of the pier walk)
    [(48, -62), (66, -54), (90, -50), (95, -62), (86, -72), (62, -80), (46, -86)],
]
# Road -> pier head sight lines (Hayrettin İskelesi Sk, Cezayir Cd): no trees within 6 m (dress_besiktas)
ISKELE_VIEWS = [((34, -37), (82, -112)), ((98, 6), (82, -112))]

# Districts (Blender XY): edges take the district of their midpoint (first match in this order); mahalle last and
# catches the rest.
DISTRICTS = {
    "sanayi": ("Gazhane Workshops", "Gazhane Sanayi", [(-500, -250), (-430, -250), (-447, -175), (-447, -25),
                                                       (-500, -25)]),
    "meydan": ("Beşiktaş Square", "Beşiktaş Meydanı", [(-20, -5), (60, -20), (160, 20), (165, 60), (140, 70),
                                                       (95, 50), (58, 42), (-15, 25)]),
    "carsi": ("Bazaar", "Çarşı", [(-15, 25), (58, 42), (95, 50), (140, 70), (140, 128), (100, 132), (40, 136),
                                  (-2, 132), (-20, 105)]),
    "sahil": ("Shore & Iskele", "Sahil / İskele", [(-540, -500), (720, -500), (720, 160), (480, 150), (262, 92),
                                                  (165, 60), (160, 20), (60, -20), (-20, -5), (-81, -6), (-188, -44),
                                                  (-212, -88), (-288, -128), (-372, -40), (-447, -25), (-447, -175),
                                                  (-430, -250), (-500, -250), (-540, -250)]),
    "mahalle": ("Hill Quarters", "Yokuş Mahalleleri", [(-540, -250), (-500, -250), (-500, -25), (-447, -25),
                                                       (-372, -40), (-288, -128), (-212, -88), (-188, -44),
                                                       (-81, -6), (-20, -5), (-15, 25), (-20, 105), (-2, 132),
                                                       (40, 136), (100, 132), (140, 128), (140, 70), (165, 60),
                                                       (262, 92), (480, 150), (720, 160), (720, 620), (-540, 620)]),
}

# Mahalle line for the street plates (approximate real boundaries).
def mahalle_at(p):
    x, y = p[0], p[1]
    if x < -300:
        return "Vişnezade Mah."
    if x < -20:
        ss = _lerp(x, [(-300, 120), (-233, 98), (-155, 65), (-85, 52), (-30, 33), (-20, 30)])
        if y < ss + 4 or x < -200:
            return "Vişnezade Mah."
        return "Türkali Mah."
    if x < 140:
        return "Sinanpaşa Mah." if y < 132 else "Abbasağa Mah."
    if x < 300:
        return "Sinanpaşa Mah." if y < 110 else "Cihannüma Mah."
    return "Yıldız Mah."


# Open blocks (paved plaza, no buildings): a point inside the block. [0] Beşiktaş meydanı round the kartal and the
# iskele (dress_besiktas.kartal_plaza); the Barbaros statue stands on the sahil land (promenade), not in a block.
SQUARES = [
    (40, -10),
]
GAPS = []

# Signature spots (Blender x, y, yaw deg) at their real OSM positions, adapted. yaw = Blender Z rotation; the
# model's front (local -Y) looks the way each comment says. landmarks_besiktas.py (C) builds / places the meshes.
SPOTS = {
    "stadium": (-388.0, -115.0, -51.0),      # Tüpraş Stadyumu: long axis along local X = NW-SE (yaw -51)
    "mosque": (-354.0, -258.0, -118.0),      # Dolmabahçe Camii: front to Meclis-i Mebusan Cd, the sea behind it
    "saat_kulesi": (-313.5, -203.0, -131.0),  # Dolmabahçe saat kulesi: face to the shore road, the sea behind
    "kartal": (36.0, 4.0, -20.0),            # Kartal heykeli on its island in Beşiktaş meydanı, looking to sea
    "barbaros": (148.0, 6.0, -5.0),          # Barbaros Hayrettin Paşa Anıtı at the foot of the Bulvar, facing the sea
    "iskele": (78.0, -93.0, 168.0),          # Beşiktaş iskelesi: pier centre, vapur berth on its east side
}

# Orientation anchors for the blockout / review (LM_<kind>): only mosque and ferry_terminal get blockout masses.
LANDMARKS = [
    ("mosque", 114, 70),  # Sinanpaşa Camii (small, dress_besiktas builds it) beside the Barbaros mouth
    ("ferry_terminal", 70, -68),
    ("statue", 148, 6),
    ("kartal", 36, 4),
    ("stadium", -388, -115),
    ("dolmabahce_camii", -354, -258),
    ("saat_kulesi", -313.5, -203),
    ("palace", -160, -150),
    ("akaretler", -55, 35),
    ("balik_pazari", 18, 109),
    ("yildiz_park", 420, 240),
    ("works_kabatas", -420, -316),
    ("works_harbiye", -402, 24),
    ("works_macka", -380, 128),
    ("works_levent", 160, 282),
    ("works_ortakoy", 395, 119),
]
SEAMS = {"kabatas": ("D0", (-0.48, -0.88)), "harbiye": ("KN", (-0.5, 0.87)), "macka": ("MC", (-0.97, 0.25)),
         "levent": ("B5", (0.12, 0.99)), "ortakoy": ("C10", (0.96, 0.28))}
MOSQUE_Z = 0.0
ISLAND_R = 6.0
LOTS = {
    "mahalle": ((7, 10), 11, (9, 15)),
    "carsi": ((5, 8), 8, (7, 12)),
    "sahil": ((9, 13), 12, (12, 20)),
    "meydan": ((10, 14), 12, (12, 20)),
    "sanayi": ((12, 18), 14, (6, 9)),
}
OUTER_ROWS = {"mahalle": 3, "carsi": 3, "sahil": 2, "meydan": 2, "sanayi": 2}
OUTER_ROW_DEPTH = 14
PASSAGE = {"carsi": 0.2, "mahalle": 0.14}


# Karaköy–Galata + the Kabataş link (karakoy/layout_karakoy.py) are appended to this map: same frame, same lists.
import os as _os  # noqa: E402
import sys as _sys  # noqa: E402
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "karakoy"))
import layout_karakoy as _K  # noqa: E402
_K.merge(globals())
