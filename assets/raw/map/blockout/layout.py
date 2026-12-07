# City layout as data (pure Python, no bpy). Blender coordinates: X east, Y north, Z up, metres.
# The game converts x = bx, y = bz, z = -by (tools/map/export_city.py). The Bosphorus is east of COAST.
#
# Districts: meydan (centre hub roundabout, flat), mahalle (north, the only hill, crowned by the mosque),
# carsi (west bazaar web), sanayi (south industry, railway embankment behind it), sahil (east waterfront
# along a curved coast with a cove, a cape with the ferry pier, and a fishing pier in the south bay).
# There is no perimeter road: the network ends in blocks, stairs and passages; the land beyond is more city.
# Rules worth knowing before editing:
#   - the game drives any node with >= 5 streets as a roundabout (world/trafficPaths.ts): only H has 5+.
#   - every node needs >= 2 streets (trap layouts never leave a dead end), so dead ends are visual only.
# Edit the data here and re-run build_blockout.py; the exporter validates everything.

SIDEWALK = 2.5
CURB_H = 0.15
CURB_R = 5.0  # curb corner radius at junctions
WATER_Z = -1.2
TRAP_COUNT = 18
WIDTH = {"alley": 8.0, "street": 10.0, "avenue": 12.0}

# name: (x, y, z). Junctions are flat at z; only mahalle (and the sahil streets under it) rise above 0.
NODES = {
    # meydan: hub roundabout + ring of eight at ~75 m
    "H": (0, 0, 0),
    "RN": (5, 75, 0), "RNE": (68, 58, 0), "RE": (80, 3, 0), "RSE": (62, -58, 0),
    "RS": (-4, -78, 0), "RSW": (-62, -60, 0), "RW": (-78, -4, 0), "RNW": (-58, 62, 0),
    # mahalle: a (low), b (mid slope), c (crest); c2 is the top of the western switchback loop
    "a0": (-196, 100, 2.0), "a1": (-128, 104, 3.0), "a2": (-62, 128, 4.0), "a3": (6, 140, 3.5), "a4": (76, 120, 2.0),
    "b1": (-176, 160, 5.0), "b2": (-108, 172, 7.5), "b3": (-46, 186, 7.5), "b4": (22, 196, 6.5), "b5": (90, 186, 3.5),
    "c2": (-150, 218, 9.0), "c3": (-80, 228, 10.0), "c4": (-20, 252, 10.0), "c5": (66, 244, 8.0),
    # carsi: k = main streets, j = bazaar web, w = west edge (each w joins two j: a ragged edge, no ring road)
    "k1": (-128, 46, 0), "k2": (-140, -6, 0), "k3": (-132, -70, 0), "k4": (-142, -148, 0), "k10": (-150, -200, 0),
    "j1": (-174, 58, 0), "j2": (-184, 14, 0), "j3": (-166, -44, 0), "j4": (-196, -80, 0), "j5": (-162, -112, 0),
    "j6": (-190, -162, 0),
    "w1": (-218, 70, 0.8), "w2": (-214, -26, 0), "w3": (-222, -124, 0),
    # sanayi (s7 is the yard junction that dents the southern edge)
    "s1": (-6, -140, 0), "s2": (-24, -206, 0), "s3": (72, -128, 0), "s4": (88, -190, 0),
    "s5": (-84, -136, 0), "s6": (-104, -196, 0), "s7": (34, -172, 0),
    # sahil: inland street e (irregular) and the quay avenue Q following the coast, north to south
    "e5": (140, 182, 1.5), "e4": (132, 128, 0.8), "e3": (138, 66, 0), "e2": (150, 8, 0), "e1": (146, -52, 0),
    "e0": (138, -128, 0), "ez": (150, -196, 0),
    "Q1": (196, 200, 0), "Q2": (184, 146, 0), "Q3": (182, 96, 0), "Q4": (200, 56, 0), "Q5": (226, 20, 0),
    "Q6": (218, -36, 0), "Q7": (194, -92, 0), "Q8": (190, -146, 0), "Q9": (200, -196, 0),
}
NODE_RADIUS = {"H": 21.0}  # the roundabout: traffic circulates at 0.6 * radius around the island

# (a, b, speed, opts). opts: bend=(o1, o2) lateral offsets (m, + = left of a->b) of the cubic Bezier's inner
# control points; arc=True bows the edge outward around the hub H; oneWay (a->b only, 1 lane); ramp;
# quay (sea-side street: no buildings on its outer side); covered (the bazaar arcade roof).
EDGES = [
    # meydan spokes and ring
    ("H", "RN", "avenue", {}), ("H", "RE", "avenue", {}), ("H", "RS", "avenue", {}), ("H", "RW", "avenue", {}),
    ("H", "RNW", "street", {}), ("H", "RSE", "street", {}),
    ("RNE", "RN", "street", {"arc": True}), ("RE", "RNE", "street", {"arc": True}),
    ("RSE", "RE", "street", {"arc": True}), ("RS", "RSE", "street", {"arc": True}),
    ("RSW", "RS", "street", {"arc": True}), ("RW", "RSW", "street", {"arc": True}),
    ("RNW", "RW", "street", {"arc": True}), ("RN", "RNW", "street", {"arc": True}),
    # mahalle
    ("RN", "a3", "street", {"bend": (-4, 3)}),
    ("RNW", "a2", "street", {"bend": (5, -3)}),
    ("RNE", "a4", "street", {"bend": (-3, 2)}),
    ("a0", "a1", "street", {"bend": (-10, -6)}),
    ("a1", "a2", "alley", {"bend": (7, -5)}),
    ("a2", "a3", "alley", {"bend": (-5, 3)}),
    ("a3", "a4", "street", {"bend": (6, 4)}),
    ("a1", "k1", "street", {"bend": (3, -3)}),
    ("a1", "b1", "alley", {"bend": (-8, 6)}),
    ("a2", "b3", "alley", {"bend": (6, -6)}),
    ("a3", "b4", "street", {"bend": (-3, 2)}),  # the mosque axis: hub -> RN -> a3 -> b4 -> mosque
    ("a4", "b5", "street", {"bend": (4, -4)}),
    ("a0", "b1", "street", {"bend": (6, -4)}),
    ("b1", "b2", "street", {"bend": (-8, 4)}),
    ("b2", "b3", "street", {"bend": (6, -4)}),
    ("b4", "b5", "street", {}),  # straight down to the sea
    ("b1", "c2", "alley", {"bend": (34, 30), "oneWay": True}),  # switchback up the west slope
    ("c2", "b2", "alley", {"bend": (6, -4), "oneWay": True}),  # and steeply back down
    ("b2", "c3", "alley", {"bend": (-5, 6)}),
    ("b3", "c3", "alley", {"bend": (4, -3)}),
    ("c3", "c4", "street", {"bend": (-6, 4)}),
    ("b4", "c4", "alley", {"bend": (3, -2)}),
    ("b4", "c5", "alley", {"bend": (-4, 4)}),
    ("c4", "c5", "street", {"bend": (-10, -6)}),  # crest lane behind the mosque
    ("c5", "Q1", "street", {"bend": (8, 10)}),  # long descent to the quay
    ("b5", "e5", "street", {}),
    ("a4", "e4", "street", {"bend": (-2, 1)}),
    # carsi
    ("RW", "k2", "avenue", {}),
    ("RSW", "k3", "street", {"bend": (2, -2)}),
    ("k1", "k2", "street", {"bend": (2, -2)}),
    ("k2", "k3", "street", {"bend": (-3, 2)}),
    ("k3", "k4", "street", {"bend": (2, 3)}),
    ("k4", "s5", "street", {"bend": (-3, 2)}),
    ("k4", "k10", "street", {"bend": (-2, 2)}),
    ("a0", "j1", "street", {"bend": (-3, 2)}),
    ("a0", "w1", "alley", {"bend": (4, -3)}),
    ("k1", "j1", "alley", {"bend": (2, -2)}),
    ("j1", "j2", "alley", {"bend": (-3, 3)}),
    ("w1", "j2", "alley", {"bend": (3, 2)}),
    ("j2", "j3", "alley", {"bend": (3, -2)}),
    ("k2", "j3", "alley", {"bend": (2, -2), "covered": True}),  # the covered bazaar street
    ("j3", "w2", "alley", {"bend": (-3, 2)}),
    ("w2", "j4", "alley", {"bend": (-2, 3)}),
    ("j3", "j5", "alley", {"bend": (-3, 3)}),
    ("j4", "j5", "alley", {"bend": (2, -3)}),
    ("j4", "w3", "alley", {"bend": (3, 2)}),
    ("w3", "j6", "alley", {"bend": (-2, 2)}),
    ("j5", "k4", "alley", {"bend": (2, -2)}),
    ("j5", "j6", "alley", {"bend": (-2, 2)}),
    ("j6", "k10", "street", {"bend": (-3, -2)}),
    ("k10", "s6", "street", {"bend": (-4, -3)}),
    # sanayi (wide: avenues on the main runs)
    ("RS", "s1", "avenue", {}), ("s1", "s2", "avenue", {"bend": (3, -2)}),
    ("RSE", "s3", "avenue", {}), ("s3", "s4", "street", {"bend": (-2, 2)}),
    ("RSW", "s5", "street", {}), ("s5", "s6", "street", {"bend": (2, -2)}),
    ("s1", "s3", "avenue", {"ramp": True}),
    ("s5", "s2", "street", {}),
    ("s1", "s7", "street", {"bend": (-2, 2)}),
    ("s7", "s2", "street", {"bend": (-4, -2)}),
    ("s7", "s4", "street", {"bend": (-3, 2)}),
    ("s6", "s2", "street", {"bend": (-5, -3)}),
    ("s3", "e0", "avenue", {}),
    ("s4", "ez", "street", {"bend": (3, 2)}),
    # sahil
    ("e5", "e4", "street", {"bend": (3, -2)}), ("e4", "e3", "street", {"bend": (-3, 2)}),
    ("e3", "e2", "street", {"bend": (3, -3)}), ("e2", "e1", "street", {"bend": (-2, 2)}),
    ("e1", "e0", "street", {"bend": (3, -2)}), ("e0", "ez", "street", {"bend": (-3, 2)}),
    ("Q1", "Q2", "avenue", {"bend": (-2, -3), "quay": True}), ("Q2", "Q3", "avenue", {"bend": (-3, -1), "quay": True}),
    ("Q3", "Q4", "avenue", {"bend": (-4, -2), "quay": True}), ("Q4", "Q5", "avenue", {"bend": (-3, -1), "quay": True}),
    ("Q5", "Q6", "avenue", {"bend": (5, 3), "quay": True}), ("Q6", "Q7", "avenue", {"bend": (-2, 0), "quay": True}),
    ("Q7", "Q8", "avenue", {"bend": (-3, -3), "quay": True}), ("Q8", "Q9", "avenue", {"bend": (-3, -2), "quay": True}),
    ("e5", "Q1", "street", {"bend": (2, -1)}), ("e4", "Q2", "street", {}), ("e3", "Q3", "street", {"bend": (1, -2)}),
    ("e2", "Q5", "avenue", {}),  # hub -> RE -> e2 -> Q5: the ferry avenue, sea at its end
    ("e1", "Q6", "street", {"bend": (-2, 1)}), ("e0", "Q7", "street", {}), ("ez", "Q9", "street", {"bend": (2, 1)}),
    ("RE", "e2", "avenue", {}),
    ("RNE", "e3", "street", {"bend": (2, -1)}),
]

# Trap candidates: (a, b, t, (kind0, kind1), ftue). kinds[0] is used by the FTUE layout.
TRAPS = [
    # mahalle: stairs on the hill, walls, murals, the mosque courtyard, tea gardens
    ("b4", "c4", 0.5, ("stairs", "wall"), True),  # the FTUE lie: stair alley straight up to the mosque
    ("a1", "a2", 0.5, ("stairs", "mural"), False),
    ("a2", "b3", 0.55, ("stairs", "teagarden"), True),
    ("b2", "c3", 0.5, ("stairs", "mosque"), True),
    ("a3", "a4", 0.5, ("teagarden", "mural"), False),
    ("a1", "b1", 0.5, ("mural", "stairs"), False),
    ("c4", "c5", 0.5, ("mosque", "stairs"), False),
    ("b3", "c3", 0.5, ("stairs", "mural"), False),
    ("a0", "b1", 0.5, ("stairs", "wall"), False),
    ("b1", "b2", 0.5, ("mural", "wall"), False),
    # carsi: market stalls, bollards
    ("j1", "j2", 0.5, ("market", "bollards"), True),
    ("k1", "j1", 0.5, ("bollards", "market"), False),
    ("k2", "k3", 0.5, ("mosque", "market"), False),
    ("j3", "j5", 0.5, ("mural", "market"), True),  # the FTUE shift shows the painted street
    ("j5", "k4", 0.5, ("market", "mural"), False),
    ("j5", "j6", 0.5, ("bollards", "market"), False),
    ("k4", "k10", 0.5, ("market", "parking"), True),
    ("a0", "j1", 0.5, ("mural", "market"), False),
    # meydan
    ("H", "RNW", 0.6, ("bollards", "teagarden"), True),
    ("RN", "RNE", 0.5, ("teagarden", "bollards"), False),
    ("RSW", "RW", 0.5, ("parking", "mosque"), True),
    ("RE", "RSE", 0.5, ("bollards", "parking"), False),
    ("H", "RSE", 0.6, ("parking", "wall"), False),
    # sahil: the quay, bollards
    ("e4", "Q2", 0.5, ("quay", "bollards"), True),
    ("e3", "Q3", 0.5, ("quay", "teagarden"), False),
    ("e1", "Q6", 0.5, ("quay", "parking"), True),
    ("e0", "Q7", 0.5, ("bollards", "quay"), True),
    ("e5", "e4", 0.5, ("teagarden", "bollards"), False),
    ("e3", "e2", 0.5, ("parking", "bollards"), False),
    ("e5", "Q1", 0.5, ("quay", "bollards"), False),
    # sanayi: pits, parking
    ("s5", "s6", 0.5, ("pit", "parking"), True),
    ("s3", "s4", 0.5, ("parking", "pit"), True),
    ("RSE", "s3", 0.5, ("parking", "bollards"), False),
    ("s7", "s4", 0.5, ("pit", "parking"), False),
    ("s3", "e0", 0.5, ("wall", "pit"), False),
    ("s1", "s7", 0.5, ("parking", "pit"), False),
    ("s5", "s2", 0.5, ("pit", "wall"), False),
]

# Places: (a, b, t, side, kind, shop, en, tr). side +1 = left of a->b travel. Index = Place id: 0..29 are the old
# district's places in their old order (0 is the FTUE pickup, 10 the FTUE dropoff), new ones are appended.
PLACES = [
    ("a3", "b4", 0.5, -1, "shop", "kebab", "Usta Kebap", "Usta Kebap"),
    ("j2", "j3", 0.3, 1, "shop", "lahmacun", "Lahmacun Palace", "Lahmacun Sarayı"),
    ("H", "RN", 0.62, -1, "shop", "bakery", "Sweet Corner Bakery", "Köşe Pastanesi"),
    ("a0", "a1", 0.55, 1, "shop", "grocer", "Bakkal Remzi", "Bakkal Remzi"),
    ("Q4", "Q5", 0.55, 1, "shop", "icecream", "Maraş Ice Cream", "Maraş Dondurma"),
    ("H", "RW", 0.65, 1, "shop", "pharmacy", "Night Pharmacy", "Nöbetçi Eczane"),
    ("b2", "b3", 0.55, 1, "home", None, "Lale Apt.", "Lale Apt."),
    ("a2", "a3", 0.3, -1, "home", None, "Çınar Apt.", "Çınar Apt."),
    ("e4", "e3", 0.5, -1, "home", None, "Student Flat", "Öğrenci Evi"),
    ("RSW", "RS", 0.5, 1, "home", None, "Clinic Apt.", "Klinik Apt."),
    ("c3", "c4", 0.6, -1, "home", None, "Hayriye Apt.", "Hayriye Apt."),
    ("H", "RE", 0.7, -1, "home", None, "Plaza Residence", "Plaza Rezidans"),
    ("a4", "b5", 0.5, 1, "home", None, "Kardeşler Apt.", "Kardeşler Apt."),
    ("c2", "b2", 0.5, -1, "home", None, "Muhtar's Office", "Muhtarlık"),
    ("c2", "b2", 0.55, 1, "home", None, "Kediler Apt.", "Kediler Apt."),
    ("e1", "e0", 0.5, 1, "home", None, "Hospital Housing", "Hastane Lojmanı"),
    ("RNW", "RW", 0.5, 1, "shop", "florist", "Nergis Florist", "Çiçekçi Nergis"),
    ("k1", "k2", 0.3, 1, "shop", "electronics", "Ferhat Electronics", "Elektronik Ferhat"),
    ("RNE", "e3", 0.25, -1, "shop", "petshop", "Pati Pet Shop", "Pati Petshop"),
    ("k3", "k4", 0.55, -1, "shop", "stationery", "Pencil Stationery", "Kalem Kırtasiye"),
    ("w1", "j2", 0.5, 1, "shop", "grocer", "Greengrocer Hasan", "Manav Hasan"),
    ("e2", "Q5", 0.5, 1, "shop", "bakery", "Golden Simit Bakery", "Altın Simit Fırını"),
    ("s4", "ez", 0.5, 1, "mechanic", None, "Cemal's Garage", "Oto Tamir Cemal"),
    ("RSW", "s5", 0.55, -1, "mechanic", None, "Master Rıza Repairs", "Sanayi Usta Rıza"),
    ("b4", "c5", 0.55, 1, "home", None, "Paşa Apt.", "Paşa Apt."),
    ("Q2", "Q3", 0.5, -1, "home", None, "Loft Residence", "Loft Rezidans"),
    ("b1", "c2", 0.3, 1, "home", None, "Huzur Apt.", "Huzur Apt."),
    ("c5", "Q1", 0.6, -1, "home", None, "Moon Residence", "Ay Rezidans"),
    ("b1", "c2", 0.7, 1, "home", None, "Sessiz Apt.", "Sessiz Apt."),
    ("RN", "RNW", 0.5, -1, "home", None, "Wedding Hall", "Düğün Salonu"),
    # new
    ("s1", "s2", 0.55, 1, "garage", None, "Kaya Garage", "Kaya Garaj"),
    ("s6", "s2", 0.5, 1, "dealer", None, "Bereket Motors", "Bereket Oto Galeri"),
    ("Q5", "Q6", 0.55, -1, "shop", "kebab", "Pier Kebab", "İskele Kebap"),
    ("j2", "j3", 0.7, -1, "shop", "lahmacun", "Uncle's Lahmacun", "Dayı Lahmacun"),
    ("c3", "c4", 0.3, 1, "shop", "grocer", "Bakkal Şükrü", "Bakkal Şükrü"),
    ("k4", "s5", 0.5, 1, "shop", "pharmacy", "Hilal Pharmacy", "Hilal Eczanesi"),
    ("Q7", "Q8", 0.5, 1, "shop", "icecream", "Ali's Ice Cream", "Dondurmacı Ali"),
    ("a1", "k1", 0.25, -1, "shop", "florist", "Lale Florist", "Çiçekçi Lale"),
    ("j4", "w3", 0.5, -1, "shop", "electronics", "Teknik Electronics", "Teknik Elektronik"),
    ("a1", "k1", 0.6, 1, "shop", "petshop", "Patiler Pet Shop", "Patiler Petshop"),
    ("a2", "a3", 0.7, 1, "shop", "stationery", "Okul Stationery", "Okul Kırtasiye"),
    ("b4", "b5", 0.5, 1, "shop", "bakery", "Hill Bakery", "Tepe Fırını"),
    ("Q3", "Q4", 0.5, -1, "home", None, "Deniz Apt.", "Deniz Apt."),
    ("e2", "e1", 0.5, 1, "home", None, "Martı Apt.", "Martı Apt."),
    ("a0", "a1", 0.25, -1, "home", None, "Yokuş Apt.", "Yokuş Apt."),
    ("RNW", "a2", 0.5, -1, "home", None, "Asma Apt.", "Asma Apt."),
    ("a0", "w1", 0.5, 1, "home", None, "Köşk Apt.", "Köşk Apt."),
    ("ez", "Q9", 0.5, 1, "home", None, "Vapur Apt.", "Vapur Apt."),
    ("RNE", "e3", 0.6, 1, "home", None, "İskele Residence", "İskele Rezidans"),
    ("j6", "k10", 0.5, 1, "home", None, "Bahar Apt.", "Bahar Apt."),
    ("RSE", "RS", 0.5, 1, "shop", "grocer", "Nur Market", "Nur Market"),
    ("a4", "e4", 0.5, 1, "home", None, "Çeşme Apt.", "Çeşme Apt."),
    ("RS", "s1", 0.5, 1, "shop", "kebab", "Sanayi Döner", "Sanayi Dönercisi"),
    ("a2", "a3", 0.7, -1, "mechanic", None, "Hüseyin Auto Repair", "Oto Tamir Hüseyin"),  # the northern repair stop
]

# Spawns: travel from -> to, at fraction t of the way, in the right lane (lane offset m right of the centreline).
SPAWN = {"from": "RS", "to": "H", "t": 0.4, "lane": 3.0}  # south avenue, heading north to the roundabout
FTUE = {
    "spawn": {"from": "RN", "to": "a3", "t": 0.3, "lane": 2.5},  # up the hill from the hub, mosque ahead
    "pickup": 0,  # Usta Kebap, next street (a3 -> b4)
    "dropoff": 10,  # Hayriye Apt. on the crest (c3 - c4); true route b4 -> c5 -> c4 around the mosque
    "lieNode": "b4",
    "lieExit": ("b4", "c4"),  # the stair alley straight up: blocked
}

# Coast (quay wall line), north to south: a cove (y 150..60), the cape with the ferry pier (y ~0), a south bay.
COAST = [(240, 330), (236, 270), (226, 226), (214, 186), (206, 146), (204, 104), (214, 72), (238, 50), (272, 34),
         (294, 14), (298, -6), (284, -26), (256, -42), (236, -66), (222, -104), (216, -146), (222, -190),
         (236, -236), (248, -270), (256, -300)]
LAND_N, LAND_S, LAND_W = 330, -300, -330  # outer edge of the built land (beyond: open ground)
FERRY_PIER = [(292, 0), (342, -10)]  # centreline; 14 m wide
FISH_PIER = [(219, -128), (276, -124)]  # centreline; 4 m wide with a T head
# Railway on an embankment behind sanayi, ending at a buffer stop near the south quay.
RAIL = [(-340, -246), (-220, -250), (-100, -254), (20, -254), (120, -248), (196, -238)]
RAIL_W, RAIL_H = 14.0, 4.0


def terrain(x, y):
    # Ground height of the land beyond the streets: the mahalle hill keeps rising to the north and falls to the sea.
    def ss(a, b, v):
        t = min(max((v - a) / (b - a), 0.0), 1.0)
        return t * t * (3 - 2 * t)
    return 15.0 * ss(70, 300, y) * ss(230, 60, x)


# District outlines (Blender XY); edges take the district of their midpoint.
DISTRICTS = {
    "meydan": ("Square", "Meydan", [(-64, 66), (-86, -4), (-67, -66), (-4, -86), (66, -64), (122, -50), (122, 60),
                                      (75, 64), (5, 84)]),
    "mahalle": ("Old Quarter", "Mahalle", [(-340, 84), (-125, 78), (-64, 66), (5, 84), (75, 64), (122, 60),
                                             (122, 340), (-340, 340)]),
    "carsi": ("Bazaar", "Çarşı", [(-340, 84), (-340, -340), (-118, -340), (-118, -105), (-67, -66), (-86, -4),
                                   (-64, 66), (-125, 78)]),
    "sanayi": ("Industrial", "Sanayi", [(-118, -340), (122, -340), (122, -50), (66, -64), (-4, -86), (-67, -66),
                                         (-118, -105)]),
    "sahil": ("Waterfront", "Sahil", [(122, -340), (340, -340), (340, 340), (122, 340)]),
}

# Open blocks (no buildings, paved plaza): a point inside the block.
SQUARES = [
    (40, 35),  # the meydan square with the clock tower
    (-25, 100),  # Çınaraltı: the plane-tree park above the hub
    (24, 226),  # the mosque precinct on the crest
]
# Pocket gaps in the street wall: (x, y, radius); lots whose centre is inside are left out.
GAPS = [
    (-12, 212, 9),  # mahalle tea-garden terrace
    (-100, 120, 8),  # mahalle stair landing
    (110, -100, 12),  # sanayi yard
    (-150, -95, 5),  # carsi pasaj
    (-160, 26, 15),  # the bazaar market square, open to j2-j3 and k1-k2
    (160, 30, 7),  # sahil passage to the ferry square
]

# Orientation landmarks (blockout volumes; E dresses them). kind, x, y.
LANDMARKS = [
    ("mosque", 24, 228),
    ("clocktower", 30, 26),
    ("planetree", -24, 100),
    ("monument", 0, 0),  # on the roundabout island
    ("ferry_terminal", 282, 4),
]
ISLAND_R = 6.5  # roundabout island radius (colliding curb)

# Building lots per district: lot width range, depth, height range (m).
LOTS = {
    "mahalle": ((7, 10), 11, (9, 15)),
    "carsi": ((5, 8), 10, (8, 13)),
    "sahil": ((9, 13), 12, (12, 20)),
    "meydan": ((10, 15), 14, (14, 24)),
    "sanayi": ((14, 24), 18, (6, 10)),
}
OUTER_ROWS = {"mahalle": 3, "carsi": 3, "sahil": 2, "meydan": 2, "sanayi": 2}  # rows of buildings past the edge
OUTER_ROW_DEPTH = 14
PASSAGE = {"carsi": 0.2, "mahalle": 0.14}  # chance an edge lot opens a pasaj (carsi) / stair lane (mahalle)
