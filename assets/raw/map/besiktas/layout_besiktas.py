# Beşiktaş pilot layout as data (pure Python, no bpy), same format as assets/raw/map/blockout/layout.py.
# Build: MAP_LAYOUT=besiktas blender --background --factory-startup --python assets/raw/map/blockout/build_blockout.py
#        (-> assets/raw/map/besiktas/besiktas.blend), then export_city.py with MAP_OUT=public/map/besiktas.
# Blender coordinates: X east, Y north, Z up, metres. The sea is south / south-east of the coast road.
#
# Traced over the OSM reference (osm_ref.py: osm/ref.png real scale, osm/ref_game.png squeezed through TO_GAME,
# x * 0.33, y * 0.45), then bent by hand: recognisable to a local, not 1:1 (GAME_DESIGN.md §5.0 / §5.2).
#   coast road  Dolmabahçe Cd (C0..C5, palace wall on the sea side) -> Beşiktaş Cd -> Çırağan Cd (C6..C10)
#   meydan      Kartal Meydanı roundabout KM (the only node with >= 5 streets), the bottom of Barbaros (B1)
#   sahil       iskele square IS + ferry pier, the quay promenade Q1..Q3, the whole coast road, stadium side
#   carsi       the alley web between Ortabahçe Cd (O1-O2), Ihlamurdere Cd (I*) and Barbaros: K* = Köyiçi /
#               balık pazarı lane, J* alleys
#   mahalle     Abbasağa slope (A*, Y* crest row), Akaretler (AL lane, SS = Süleyman Seba Cd), the west slope (W*),
#               the Serencebey side east of Barbaros (E*, S* = Serencebey Yokuşu, SW* = the Yıldız switchback)
#   sanayi      only a pocket: the back street off Ihlamurdere with the mechanic, garage and dealer (M1, M2); the
#               exporter needs a sanayi district holding those three places
# Edges of the network: Yıldız Parkı wall (north-east), the stadium (west of the gate road G*), Dolmabahçe Sarayı
# grounds (south of C0..C4), the sea, and three road-works seams (SEAMS: Kabataş, Ortaköy, the Levent tunnel).
# Rules (from layout.py): every node >= 2 streets (dead ends visual only); only KM has >= 5; junctions are flat at
# their z; edge grade <= 12.5 % (exporter), avenues <= ~8 %.
import math

SIDEWALK = 2.5
CURB_H = 0.15
CURB_R = 5.0
WATER_Z = -1.2
TRAP_COUNT = 20
WIDTH = {"alley": 8.0, "street": 10.0, "avenue": 12.0}


def _lerp(x, pts):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
        if x <= x1:
            return v0 + (v1 - v0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def terrain(x, y):
    # Ground height: flat along the coast road, climbing north; steeper east of Barbaros (Serencebey / Yıldız),
    # a gentler valley along Ihlamurdere (x ~ -95), the west slope toward Maçka. d = metres north of the coast road.
    d = y - (-97 + 0.39 * x)
    g = _lerp(x, [(-300, 0.036), (-165, 0.034), (-100, 0.032), (-60, 0.040), (60, 0.046), (110, 0.048), (170, 0.060),
                  (400, 0.060)])
    cap = _lerp(x, [(-300, 13.0), (-165, 12.5), (-100, 11.5), (-60, 15.0), (60, 16.5), (110, 17.5), (170, 20.0),
                    (400, 20.0)])
    # flat band north of the coast road: wide at the meydan / iskele / çarşı, narrow under Akaretler and Serencebey
    u = d - _lerp(x, [(-300, 18.0), (-120, 22.0), (-50, 55.0), (90, 55.0), (140, 35.0), (400, 30.0)])
    rise = 0.0 if u <= 0 else u * u / 40.0 if u < 20 else u - 10.0
    v = g * rise
    return -2.0 * math.log(math.exp(-v / 2.0) + math.exp(-cap / 2.0)) if v > 0 else 0.0  # smooth min(v, cap)


# name: (x, y). z comes from terrain() (rounded to 0.25 m) unless Z overrides it.
XY = {
    # coast road, west (Kabataş works) to east (Ortaköy works)
    "C0": (-295, -212), "C1": (-235, -189), "C15": (-205, -177), "C2": (-170, -163), "C3": (-112, -141),
    "C4": (-55, -118), "C5": (5, -95), "C6": (62, -73), "C7": (122, -50), "C8": (182, -27), "C9": (245, -2),
    "C10": (318, 27),
    # iskele square and the quay promenade
    "IS": (32, -136), "Q1": (110, -106), "Q2": (185, -78), "Q3": (252, -50),
    # stadium gate road (stadium to the west) and Spor Cd
    "G1": (-292, -128), "G2": (-288, -52), "SP1": (-235, -120), "SP2": (-230, -36),
    # Akaretler: the row-house lane AL, Süleyman Seba Cd SS, Beşiktaş Cd stub BC1, Şair Nedim N1
    "AL0": (-205, -114), "AL1": (-170, -106), "AL15": (-140, -98), "AL2": (-112, -90), "SS1": (-85, -72),
    "SS2": (-150, -48), "BC1": (-40, -60), "N1": (-100, -8),
    # meydan
    "KM": (10, -40),
    # carsi web
    "O1": (-28, 8), "K1": (6, 12), "J2": (36, 16), "JA": (62, 24),
    "O2": (-62, 42), "J1": (-28, 44), "K2": (6, 47), "J3": (36, 50), "JB": (64, 58),
    "I1": (-70, 78), "J4": (-30, 80), "K4": (5, 82), "J8": (38, 84),
    "J9": (-40, 114), "K3": (2, 114), "J5": (42, 116),
    # Barbaros Bulvarı, iskele -> crest (Levent tunnel works north of B6)
    "B1": (82, -14), "B2": (90, 60), "B3": (98, 136), "B4": (104, 210), "B5": (110, 278), "B6": (114, 338),
    # Ihlamurdere Cd up the valley
    "I2": (-80, 114), "I3": (-90, 152), "I4": (-97, 206), "I5": (-102, 262), "I6": (-106, 322),
    # Abbasağa slope rows
    "A10": (-50, 152), "A11": (-12, 154), "A12": (24, 152), "A13": (62, 148),
    "A20": (-55, 206), "A21": (-16, 210), "A22": (22, 208), "A23": (62, 204),
    "A30": (-58, 262), "A31": (-18, 266), "A32": (20, 264), "A33": (60, 260),
    "Y1": (-62, 322), "Y2": (-20, 328), "Y3": (22, 332), "Y4": (66, 336),
    # west slope (toward Maçka) and the sanayi pocket M1-M2
    "W1": (-232, 26), "W2": (-165, 18), "W3": (-236, 90), "W4": (-196, 84), "W5": (-152, 80),
    "W6": (-234, 152), "W7": (-194, 150), "M1": (-148, 150), "W8": (-230, 214), "M2": (-155, 212),
    "W9": (-165, 272), "W10": (-228, 276), "W11": (-170, 332), "W12": (-230, 336),
    "W1b": (-198, 24), "W8b": (-192, 214), "W9b": (-197, 274), "W11b": (-200, 334),
    # Serencebey side: E = Sinanpaşa / Asariye streets, S = Serencebey Yokuşu, SW = the Yıldız switchback
    "E0": (130, -8), "E0b": (158, 0), "S0": (187, 8), "T0": (248, 28), "Cm": (152, -38), "Qm": (148, -92),
    "E1": (136, 30), "E1b": (163, 36), "S1": (190, 42), "F1": (220, 52), "E2": (252, 62), "E3": (312, 88),
    "E4": (142, 100), "E4b": (168, 106), "S2": (195, 112), "F2": (226, 120), "E5": (256, 128), "E6": (305, 150),
    "E7": (148, 172), "S3": (198, 182), "E8": (252, 196),
    "E9": (150, 246), "SW1": (240, 240), "SW2": (192, 270),
}
Z = {  # name: z override
    "B2": 2.9, "B3": 6.7, "B4": 10.1, "B5": 13.0, "B6": 15.0,  # Barbaros: an even ~8 % climb to the crest
    "SW1": 10.75, "SW2": 14.0,  # the Yıldız switchback
    # Akaretler steps up from the palace wall to Süleyman Seba Cd and Spor Cd
    "G1": 2.0, "SP1": 2.0, "AL0": 2.0, "AL1": 2.5, "AL15": 3.0, "AL2": 2.5, "SS1": 2.0, "SS2": 5.5, "SP2": 7.0,
    "G2": 6.5, "W2": 7.5, "W1": 8.5, "W1b": 8.0,
}
NODES = {k: (x, y, Z.get(k, round(terrain(x, y) * 4) / 4)) for k, (x, y) in XY.items()}
NODE_RADIUS = {"KM": 17.0}  # Kartal Meydanı roundabout

Q = {"quay": True}
EDGES = [
    # coast road (avenue); the palace side (C0..C4) keeps no buildings: quay flag
    ("C0", "C1", "avenue", Q), ("C1", "C15", "avenue", Q), ("C15", "C2", "avenue", Q), ("C2", "C3", "avenue", Q),
    ("C3", "C4", "avenue", Q), ("C4", "C5", "avenue", {}), ("C5", "C6", "avenue", {}), ("C6", "C7", "avenue", {}),
    ("C7", "Cm", "avenue", {}), ("Cm", "C8", "avenue", {}), ("C8", "C9", "avenue", {}), ("C9", "C10", "avenue", {"bend": (2, 3)}),
    # iskele and the quay promenade
    ("C5", "IS", "street", {}), ("C6", "IS", "street", {}),
    ("IS", "Q1", "street", {"bend": (-3, -2), "quay": True}), ("Q1", "Qm", "street", {"quay": True}), ("Qm", "Q2", "street", {"quay": True}), ("Qm", "Cm", "alley", {}),
    ("Q2", "Q3", "street", {"bend": (-2, -1), "quay": True}), ("Q1", "C7", "street", {}), ("Q2", "C8", "alley", {}),
    ("Q3", "C9", "alley", {}),
    # stadium gate road and Spor Cd
    ("C0", "G1", "street", {"bend": (3, -2)}), ("G1", "G2", "street", {"bend": (2, 1)}),
    ("G1", "SP1", "street", {}), ("G2", "SP2", "street", {"bend": (-2, 2)}),
    ("C1", "SP1", "street", {}), ("SP1", "SP2", "street", {"bend": (-3, 2)}),
    # Akaretler
    ("SP1", "AL0", "alley", {}), ("AL0", "AL1", "alley", {}), ("AL1", "AL15", "alley", {}), ("AL15", "AL2", "alley", {}),
    ("AL2", "SS1", "alley", {}),
    ("C15", "AL0", "alley", {}), ("C2", "AL1", "alley", {}), ("C3", "AL2", "alley", {"bend": (2, -2)}),
    ("AL15", "SS2", "alley", {"bend": (-2, 2)}),
    ("C4", "SS1", "street", {"bend": (-3, 2)}), ("SS1", "SS2", "street", {"bend": (-4, -3)}),
    ("SS2", "SP2", "street", {"bend": (-3, -2)}),
    ("C4", "BC1", "street", {}), ("BC1", "KM", "avenue", {}),
    ("SS1", "N1", "street", {"bend": (3, -2)}), ("SS2", "W2", "street", {"bend": (2, 2)}),
    ("N1", "W2", "street", {"bend": (-2, 3)}), ("N1", "O2", "street", {}),
    # meydan
    ("KM", "C5", "avenue", {}), ("KM", "B1", "avenue", {"bend": (-2, -2)}), ("KM", "O1", "street", {}),
    ("KM", "K1", "street", {}),
    ("C6", "B1", "avenue", {}),
    # carsi web
    ("O1", "K1", "alley", {}), ("K1", "J2", "alley", {}), ("J2", "JA", "alley", {}),
    ("O1", "O2", "street", {"bend": (2, -1)}), ("O2", "J1", "alley", {"oneWay": True}), ("J1", "K2", "alley", {}),
    ("K2", "J3", "alley", {"covered": True}), ("J3", "JB", "alley", {}), ("JB", "B2", "street", {}),
    ("O1", "J1", "alley", {}), ("K1", "K2", "alley", {"bend": (-2, 2)}), ("J2", "J3", "alley", {"oneWay": True}),
    ("JA", "JB", "alley", {"oneWay": True}),
    ("O2", "I1", "street", {"bend": (-1, 2)}), ("I1", "J4", "alley", {}), ("J4", "K4", "alley", {}),
    ("K4", "J8", "alley", {}), ("J1", "J4", "alley", {"oneWay": True}), ("K2", "K4", "alley", {}),
    ("J3", "J8", "alley", {}), 
    ("I1", "I2", "street", {"bend": (1, -2)}), ("I2", "J9", "alley", {}), ("J9", "K3", "alley", {}),
    ("K3", "J5", "alley", {}), ("J4", "J9", "alley", {}), ("K4", "K3", "alley", {}), ("J8", "J5", "alley", {}),
    # Barbaros Bulvarı
    ("B1", "B2", "avenue", {}), ("B2", "B3", "avenue", {}), ("B3", "B4", "avenue", {}), ("B4", "B5", "avenue", {}),
    ("B5", "B6", "avenue", {}),
    # Ihlamurdere Cd
    ("I2", "I3", "street", {"bend": (2, -1)}), ("I3", "I4", "street", {"bend": (-2, 2)}),
    ("I4", "I5", "street", {"bend": (2, -1)}), ("I5", "I6", "street", {"bend": (-1, 2)}),
    # Abbasağa
    ("J9", "A10", "alley", {}), ("K3", "A11", "alley", {"bend": (2, -2)}), ("J5", "A13", "alley", {}),
    ("I3", "A10", "alley", {"bend": (-2, 2)}), ("A10", "A11", "street", {}), ("A11", "A12", "street", {}),
    ("A12", "A13", "street", {}), ("A13", "B3", "street", {}),
    ("A10", "A20", "alley", {"bend": (-2, 2)}), ("A12", "A22", "alley", {}), ("A13", "A23", "alley", {"bend": (2, -2)}),
    ("I4", "A20", "street", {}), ("A20", "A21", "alley", {"bend": (2, 1)}), ("A21", "A22", "alley", {}),
    ("A22", "A23", "street", {}), ("A23", "B4", "street", {}),
    ("A20", "A30", "alley", {}), ("A21", "A31", "alley", {"bend": (-2, 2)}), ("A23", "A33", "alley", {}),
    ("I5", "A30", "street", {"bend": (-2, 1)}), ("A30", "A31", "alley", {}), ("A31", "A32", "alley", {"bend": (2, -1)}),
    ("A32", "A33", "alley", {}), ("A33", "B5", "street", {}),
    ("A30", "Y1", "alley", {}), ("A32", "Y3", "alley", {"bend": (2, -2)}), ("A33", "Y4", "alley", {}),
    ("I6", "Y1", "street", {}), ("Y1", "Y2", "street", {}), ("Y2", "Y3", "street", {}), ("Y3", "Y4", "street", {}),
    ("Y4", "B6", "street", {}),
    # west slope and the sanayi pocket
    ("SP2", "W1", "street", {}), ("W1", "W1b", "street", {}), ("W1b", "W2", "street", {"bend": (2, -1)}), ("W1b", "W4", "alley", {}), ("W1", "W3", "street", {}),
    ("W2", "W5", "street", {"bend": (-2, 2)}), ("W3", "W4", "alley", {}), ("W4", "W5", "alley", {}),
    ("W5", "I1", "street", {"bend": (3, -2)}), ("W3", "W6", "street", {}), ("W4", "W7", "alley", {}),
    ("W6", "W7", "alley", {}), ("W7", "M1", "street", {}), ("W5", "M1", "street", {}),
    ("M1", "I3", "street", {"bend": (-2, 2)}), ("M1", "M2", "street", {"bend": (2, -2)}),
    ("M2", "I4", "street", {"bend": (2, 1)}),
    ("W6", "W8", "street", {}), ("W8", "W8b", "street", {}), ("W8b", "M2", "street", {"bend": (-1, 2)}), ("W7", "W8b", "alley", {}), ("W8", "W10", "street", {}),
    ("M2", "W9", "street", {}), ("W9", "W9b", "alley", {}), ("W9b", "W10", "alley", {}), ("W8b", "W9b", "alley", {"bend": (2, -2)}), ("W9", "I5", "street", {"bend": (-2, 2)}),
    ("W9", "W11", "alley", {"bend": (2, -1)}), ("W10", "W12", "street", {}), ("W11", "W11b", "street", {}), ("W11b", "W12", "street", {}), ("W9b", "W11b", "alley", {}),
    ("W11", "I6", "street", {"bend": (-2, 1)}),
    # Serencebey side
    ("C7", "E0", "street", {}), ("E0", "E1", "street", {}), ("C8", "S0", "street", {}), ("S0", "S1", "street", {}),
    ("C9", "T0", "street", {}), ("T0", "E2", "street", {}), ("C10", "E3", "street", {"bend": (2, -2)}),
    ("E0", "E0b", "alley", {}), ("E0b", "S0", "alley", {}), ("E0b", "Cm", "alley", {}), ("E0b", "E1b", "alley", {}), ("S0", "T0", "alley", {}),
    ("B2", "E1", "street", {}), ("E1", "E1b", "alley", {}), ("E1b", "S1", "alley", {}), ("E1b", "E4b", "alley", {"bend": (-2, 2)}), ("S1", "F1", "alley", {}), ("F1", "E2", "alley", {}),
    ("E2", "E3", "street", {"bend": (2, -1)}),
    ("E1", "E4", "street", {"bend": (-2, 2)}), ("S1", "S2", "street", {"bend": (2, -2)}),
    ("F1", "F2", "alley", {}), ("E2", "E5", "street", {}), ("E3", "E6", "street", {}),
    ("B3", "E4", "street", {}), ("E4", "E4b", "alley", {}), ("E4b", "S2", "alley", {}), ("S2", "F2", "alley", {}), ("F2", "E5", "alley", {}),
    ("E5", "E6", "street", {"bend": (2, -2)}),
    ("E4", "E7", "street", {"bend": (2, -2)}), ("S2", "S3", "street", {"bend": (-2, 2)}), ("E5", "E8", "street", {}),
    ("B4", "E7", "street", {}), ("E7", "S3", "alley", {}), ("S3", "E8", "alley", {}),
    ("E6", "E8", "street", {"bend": (3, -2)}),
    ("E7", "E9", "street", {"bend": (-2, 2)}), ("B5", "E9", "street", {}),
    ("E8", "SW1", "street", {"bend": (-5, 3)}),  # Yıldız switchback: up north-west...
    ("SW1", "SW2", "street", {"bend": (-6, -4)}),  # ...hairpin, back west
    ("E9", "SW2", "street", {}), ("SW2", "B6", "street", {"bend": (-4, -3)}),
]

# Trap candidates: (a, b, t, (kind0, kind1), ftue). kinds[0] is used by the FTUE layout.
TRAPS = [
    # carsi: the balık pazarı lane, stalls, parking
    ("K1", "K2", 0.5, ("market", "bollards"), True),  # the FTUE lie: the fish-market lane straight up from Köyiçi
    ("J1", "K2", 0.5, ("market", "parking"), False),
    ("J1", "J4", 0.5, ("market", "parking"), False),
    ("J4", "K4", 0.5, ("parking", "market"), False),
    ("J9", "K3", 0.5, ("market", "mural"), False),
    ("O1", "J1", 0.5, ("bollards", "parking"), False),
    ("J3", "J8", 0.5, ("parking", "bollards"), False),
    ("N1", "O2", 0.5, ("parking", "mural"), False),
    # Akaretler: stairs between the stepped row houses
    ("C2", "AL1", 0.5, ("stairs", "wall"), True),
    ("AL15", "SS2", 0.5, ("stairs", "mural"), False),
    ("C3", "AL2", 0.5, ("stairs", "wall"), False),
    ("AL0", "AL1", 0.5, ("parking", "stairs"), False),
    # stadium gate road
    ("G1", "SP1", 0.5, ("bollards", "wall"), True),
    # iskele / quay
    ("IS", "Q1", 0.5, ("quay", "bollards"), True),
    ("Qm", "Q2", 0.5, ("quay", "bollards"), False),
    ("Qm", "Cm", 0.5, ("bollards", "parking"), False),
    # Sinanpaşa Camii courtyard
    ("C7", "E0", 0.5, ("mosque", "bollards"), False),
    # Abbasağa: the park tea garden, stairs, the construction pit on the crest
    ("A20", "A21", 0.5, ("teagarden", "wall"), True),
    ("A11", "A12", 0.5, ("teagarden", "mural"), False),
    ("A31", "A32", 0.5, ("mural", "stairs"), False),
    ("A30", "Y1", 0.5, ("stairs", "wall"), False),
    ("A21", "A31", 0.5, ("stairs", "mural"), False),
    ("Y3", "Y4", 0.5, ("pit", "parking"), False),
    ("A32", "Y3", 0.5, ("pit", "stairs"), False),
    ("A13", "A23", 0.5, ("stairs", "mural"), False),
    ("A33", "Y4", 0.5, ("pit", "wall"), False),
    # west slope
    ("W4", "W7", 0.5, ("stairs", "mural"), False),
    ("W3", "W4", 0.5, ("parking", "wall"), False),
    ("W9b", "W10", 0.5, ("mural", "parking"), False),
    ("W6", "W7", 0.5, ("mural", "stairs"), False),
    ("W11", "W11b", 0.5, ("mural", "wall"), False),
    ("W1b", "W4", 0.5, ("stairs", "wall"), False),
    # Serencebey side: Yıldız Parkı gates and wall, steep stair alleys
    ("E6", "E8", 0.5, ("wall", "teagarden"), True),  # Yıldız Parkı gate
    ("E5", "E6", 0.5, ("wall", "mural"), False),
    ("E9", "SW2", 0.5, ("wall", "stairs"), False),
    ("E4b", "S2", 0.5, ("stairs", "mural"), False),
    ("E7", "S3", 0.5, ("stairs", "wall"), False),
    ("F1", "F2", 0.5, ("stairs", "mural"), False),
    ("S0", "T0", 0.5, ("parking", "bollards"), False),
    ("E2", "E3", 0.5, ("teagarden", "parking"), False),
    ("E1b", "E4b", 0.5, ("stairs", "mural"), False),
]

# Places: (a, b, t, side, kind, shop, en, tr[, props]). side +1 = left of a->b travel. props: extra custom props on
# the P_ empty (tucked: hidden-away shop, balcony: basket delivery from the top floor, kapici: doorman), read by the
# anchor exporter.
T, B, K = {"tucked": True}, {"balcony": True}, {"kapici": True}
PLACES = [
    # shops
    ("KM", "K1", 0.6, -1, "shop", "kebab", "Usta Kebap", "Usta Kebap"),  # 0: FTUE pickup, next to the spawn
    ("K2", "K4", 0.55, 1, "shop", "kebab", "Kose Durum", "Köşe Dürüm", T),  # balık pazarı lane
    ("C15", "AL0", 0.6, -1, "shop", "lahmacun", "Dayi Lahmacun", "Dayı Lahmacun", T),  # Akaretler stair alley
    ("C8", "C9", 0.6, 1, "shop", "lahmacun", "Lahmacun Palace", "Lahmacun Sarayı"),
    ("O1", "K1", 0.55, 1, "shop", "bakery", "Koyici Bakery", "Köyiçi Fırını"),
    ("SW1", "SW2", 0.6, 1, "shop", "bakery", "Hill Bakery", "Tepe Fırını", T),  # past the Yıldız hairpin
    ("K2", "J3", 0.55, -1, "shop", "grocer", "Greengrocer Hasan", "Manav Hasan"),  # under the covered bit
    ("A21", "A22", 0.6, 1, "shop", "grocer", "Bakkal Remzi", "Bakkal Remzi", T),  # Abbasağa back street
    ("C6", "IS", 0.55, -1, "shop", "icecream", "Ali's Ice Cream", "Dondurmacı Ali"),  # iskele
    ("B2", "B3", 0.6, -1, "shop", "pharmacy", "Night Pharmacy", "Nöbetçi Eczane"),  # Barbaros
    ("KM", "B1", 0.6, 1, "shop", "florist", "Nergis Florist", "Çiçekçi Nergis"),  # meydan
    ("I2", "I3", 0.6, -1, "shop", "electronics", "Teknik Electronics", "Teknik Elektronik"),  # Ihlamurdere
    ("I4", "I5", 0.3, 1, "shop", "petshop", "Patiler Pet Shop", "Patiler Petshop"),  # Ihlamurdere
    ("A22", "A23", 0.55, 1, "shop", "stationery", "Okul Stationery", "Okul Kırtasiye"),  # hill
    # homes
    ("K3", "J5", 0.6, 1, "home", None, "Muhtar's Office", "Muhtarlık"),  # 14: FTUE dropoff
    ("W6", "W8", 0.5, -1, "home", None, "Lale Apt.", "Lale Apt.", B),
    ("A10", "A11", 0.6, 1, "home", None, "Cinar Apt.", "Çınar Apt.", B),
    ("Q1", "Qm", 0.6, 1, "home", None, "Marti Apt.", "Martı Apt.", K),
    ("C9", "C10", 0.6, -1, "home", None, "Vapur Apt.", "Vapur Apt."),
    ("Q2", "Q3", 0.55, 1, "home", None, "Deniz Apt.", "Deniz Apt.", K),
    ("E5", "E8", 0.6, -1, "home", None, "Yildiz Apt.", "Yıldız Apt."),
    ("I5", "I6", 0.6, 1, "home", None, "Ihlamur Apt.", "Ihlamur Apt.", B),
    ("S1", "S2", 0.6, -1, "home", None, "Serencebey Apt.", "Serencebey Apt.", K),
    ("A12", "A22", 0.6, -1, "home", None, "Abbasaga Apt.", "Abbasağa Apt.", B),
    ("W2", "W5", 0.6, 1, "home", None, "Basak Apt.", "Başak Apt."),
    ("E3", "E6", 0.55, 1, "home", None, "Gul Apt.", "Gül Apt.", K),
    ("Y4", "B6", 0.5, -1, "home", None, "Hayriye Apt.", "Hayriye Apt.", B),
    ("E7", "E9", 0.55, 1, "home", None, "Kardesler Apt.", "Kardeşler Apt."),
    ("B3", "B4", 0.55, 1, "home", None, "Barbaros Apt.", "Barbaros Apt.", K),
    ("Y1", "Y2", 0.6, -1, "home", None, "Student Flat", "Öğrenci Evi"),
    ("SS1", "SS2", 0.28, 1, "home", None, "Row Houses No 3", "Sıra Evler No 3"),  # Akaretler
    ("SS1", "SS2", 0.64, 1, "home", None, "Row Houses No 7", "Sıra Evler No 7"),
    ("SS2", "SP2", 0.55, 1, "home", None, "Row Houses No 11", "Sıra Evler No 11"),
    ("C1", "SP1", 0.55, -1, "home", None, "Pensioners' Club", "Emekli Lokali"),
    ("W10", "W12", 0.5, 1, "home", None, "Kosk Apt.", "Köşk Apt.", B),
    ("W11", "I6", 0.55, -1, "home", None, "Bostan Apt.", "Bostan Apt."),
    # the sanayi pocket off Ihlamurdere
    ("M1", "M2", 0.5, 1, "mechanic", None, "Cemal's Garage", "Oto Tamir Cemal"),
    ("M2", "I4", 0.55, -1, "garage", None, "Kaya Garage", "Kaya Garaj"),
    ("M1", "I3", 0.55, 1, "dealer", None, "Bereket Motors", "Bereket Oto Galeri"),
]

# Spawns: travel from -> to, at fraction t, in the right lane (lane offset m right of the centreline).
SPAWN = {"from": "C4", "to": "C5", "t": 0.4, "lane": 3.5}  # Beşiktaş Cd eastbound, the meydan ahead
FTUE = {
    "spawn": {"from": "BC1", "to": "KM", "t": 0.3, "lane": 3.0},  # into Kartal Meydanı from the west
    "pickup": 0,  # Usta Kebap on Köyiçi (KM -> K1)
    "dropoff": 14,  # Muhtarlık at the top of the çarşı (K3 - J5)
    "lieNode": "K1",
    "lieExit": ("K1", "K2"),  # straight up the balık pazarı lane: stalls across it
}

# Shoreline (quay wall), from the far north-east corner down and along the shore to the south-west. WATER (citygen)
# closes it east / south: listed north-east -> south-west, the sea is on the left of travel (south-east).
COAST = [(720, 620), (720, 210), (560, 120), (420, 40), (340, -10), (290, -40), (252, -64), (185, -92), (110, -121),
         (62, -140), (50, -160), (22, -170), (-20, -190), (-90, -222), (-170, -254), (-250, -283), (-330, -311),
         (-440, -342)]
LAND_N, LAND_S, LAND_W = 620, -380, -460
FERRY_PIER = [(40, -166), (58, -212)]  # centreline; 14 m wide
FISH_PIER = [(275, -52), (295, -98)]  # Çırağan fishermen's pier
RAIL = []
RAIL_W, RAIL_H = 14.0, 4.0

# Kept free of buildings (citygen KEEP_OUT): stadium, Dolmabahçe Sarayı grounds, Yıldız Parkı.
KEEP_OUT = [
    [(-440, -200), (-305, -205), (-302, -40), (-440, -40)],  # stadium block (west of the gate road)
    [(-440, -218), (-300, -222), (-235, -199), (-112, -151), (-60, -128), (-20, -150), (-60, -260), (-440, -360)],
    [(400, 100), (322, 108), (318, 160), (262, 208), (250, 245), (205, 282), (130, 360), (120, 640), (720, 640),
     (720, 200)],
]

# District outlines (Blender XY); edges take the district of their midpoint (first match: sanayi sits inside mahalle).
# The ids are reused as character tags (src/game/types.ts DistrictId); the names say what they are here.
DISTRICTS = {
    "sanayi": ("Ihlamurdere Workshops", "Ihlamurdere Sanayi", [(-168, 132), (-100, 136), (-102, 224), (-170, 226)]),
    "meydan": ("Eagle Square", "Kartal Meydanı", [(-30, -70), (20, -72), (55, -64), (92, -55), (100, -46), (108, 36),
                                                  (76, 36), (50, 4), (20, -2), (-5, -2), (-35, -28)]),
    "carsi": ("Bazaar", "Çarşı", [(-35, -28), (-5, -2), (20, -2), (50, 4), (76, 36), (94, 40), (94, 90), (60, 128),
                                  (-88, 128), (-95, 30), (-70, -10), (-50, -40)]),
    "sahil": ("Pier & Waterfront", "İskele / Sahil", [(-460, -20), (-262, -20), (-250, -140), (-180, -150),
                                                      (-112, -128), (-62, -106), (-30, -70), (20, -72), (55, -64),
                                                      (92, -55), (100, -46), (200, -7), (330, 44), (720, 200),
                                                      (720, -500), (-460, -500)]),
    "mahalle": ("Abbasaga-Serencebey Hill", "Abbasağa–Serencebey", [
        (-460, -20), (-262, -20), (-250, -140), (-180, -150), (-112, -128), (-62, -106), (-30, -70), (-50, -40),
        (-70, -10), (-95, 30), (-88, 128), (60, 128), (94, 90), (94, 40), (108, 36), (100, -46), (200, -7), (330, 44),
        (720, 200), (720, 620), (-460, 620)]),
}

# Open blocks (paved plaza, no buildings): a point inside the block.
SQUARES = [
    (-4, -10),  # Kartal Meydanı: the square between the roundabout, Ortabahçe and Köyiçi
    (33, -108),  # the iskele square (Barbaros statue, ferry terminal)
    (0, 182),  # Abbasağa Parkı (tea garden)
]
# Pocket gaps in the street wall: (x, y, radius).
GAPS = [
    (105, -22, 20),  # Sinanpaşa Camii courtyard
    (-150, -100, 6),  # Akaretler stair landing
]
# Orientation landmarks: LM_<kind> anchors for the dressing pass; only mosque and ferry_terminal get blockout masses.
LANDMARKS = [
    ("mosque", 105, -22),  # Sinanpaşa Camii
    ("ferry_terminal", 46, -160),  # Beşiktaş iskelesi
    ("statue", 54, -118),  # Barbaros Hayrettin Paşa statue on the iskele square
    ("kartal", 10, -40),  # the eagle on the Kartal Meydanı roundabout island
    ("balik_pazari", 8, 30),  # fish market lane (K1-K2)
    ("akaretler", -140, -102),  # stepped row houses along the AL lane
    ("stadium", -372, -122),  # stadium block west of the gate road (no logos)
    ("palace", -180, -215),  # Dolmabahçe Sarayı grounds: wall along the coast road, silhouette later
    ("yildiz_park", 300, 230),  # Yıldız Parkı behind its wall
    ("abbasaga_park", 0, 182),
    ("works_kabatas", -312, -219),  # road works: Dolmabahçe Cd west of C0 (future Karaköy seam)
    ("works_ortakoy", 336, 34),  # road works: Çırağan Cd east of C10 (future Ortaköy seam)
    ("works_levent", 115, 356),  # Barbaros north of B6: tunnel mouth closed for works (future Levent seam)
]
# Road-works seams: the closed arm continues past the node in this direction (unit vector) until the barrier.
SEAMS = {"kabatas": ("C0", (-0.93, -0.37)), "ortakoy": ("C10", (0.93, 0.37)), "levent": ("B6", (0.06, 1.0))}
MOSQUE_Z = 0.0
ISLAND_R = 6.0
LOTS = {
    "mahalle": ((7, 10), 11, (9, 15)),
    "carsi": ((5, 8), 9, (7, 12)),
    "sahil": ((9, 13), 12, (12, 20)),
    "meydan": ((10, 14), 13, (12, 20)),
    "sanayi": ((12, 18), 14, (6, 9)),
}
OUTER_ROWS = {"mahalle": 3, "carsi": 3, "sahil": 2, "meydan": 2, "sanayi": 2}
OUTER_ROW_DEPTH = 14
PASSAGE = {"carsi": 0.2, "mahalle": 0.14}
