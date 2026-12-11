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
#   mahalle     Abbasağa (UZ / MY / BD / AD / YC / IY, traced from the OSM streets), Akaretler (SS = Süleyman Seba Cd
#               climbing diagonally, AK / BE / VT stair alleys), the Maçka-side slope (CC, HG, NZ, X*), the Serencebey
#               side east of Barbaros (SE / S = Serencebey Yokuşu up to the Yıldız hairpin SW, AS = Asariye, MZ / MV1 =
#               Müvezzi along the park wall, SR / SC = Saray Cd)
#   sanayi      only a pocket: the Dizi Sk / Nüzhetiye / Türkali block off Ihlamurdere with the mechanic, garage and
#               dealer; the exporter needs a sanayi district holding those three places
# Edges of the network: Yıldız Parkı wall (north-east), the stadium (west of the gate road G*), Dolmabahçe Sarayı
# grounds (south of C0..C4), the sea, and three road-works seams (SEAMS: Kabataş, Ortaköy, the Levent tunnel).
# Rules (from layout.py): every node >= 2 streets (dead ends visual only); only KM has >= 5; junctions are flat at
# their z; edge grade <= 12.5 % (exporter), avenues <= ~8 %.
import math

SIDEWALK = 2.5
CURB_H = 0.15
CURB_R = 5.0
JUNCTION_PAD = 0.5  # tighter junction discs than the original (1.5): less dead cobble at the squares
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
# West of the çarşı and north of y ~ 130 the streets follow the OSM lines (osm/ref_game.png), re-spaced so
# Ihlamurdere -> Barbaros spans the wider game band: real street names in the comments.
XY = {
    # coast road, west (Kabataş works) to east (Ortaköy works)
    "C0": (-295, -212), "C1": (-235, -189), "C2": (-170, -163), "C3": (-112, -141),
    "C4": (-55, -118), "C5": (5, -95), "C6": (62, -73), "C7": (122, -50), "Cm": (152, -38), "C8": (182, -27),
    "C9": (245, -2), "C10": (318, 27),
    # iskele square and the quay promenade
    "IS": (32, -136), "Q1": (110, -106), "Qm": (148, -92), "Q2": (185, -78), "Q3": (252, -50),
    # stadium gate road (stadium to the west) and Spor Cd (Bayıldım Cd)
    "G1": (-292, -128), "G2": (-288, -52), "SP1": (-232, -118), "SP2": (-234, -8),
    # Akaretler: Süleyman Seba Cd (SS) is the diagonal climb from Beşiktaş Cd to Maçka; stepped stair alleys and the
    # Vişneli Tekke / Baba Efendi fork come up to it from Dolmabahçe Cd
    "SS1": (-90, -84), "SS2": (-128, -72), "SS3": (-166, -58), "SS4": (-204, -30),
    "AK1": (-120, -108), "BE": (-152, -104), "VT1": (-164, -134), "VT2": (-186, -90),
    "BC1": (-40, -60),
    # Şair Nedim Cd (N1 -> SN3), Enis Akaygen (EA), Çatlakçeşme (CC), Maçka Meydanı (MM), Silahhane (SL)
    "N1": (-102, -14), "SN2": (-132, 30), "SN3": (-140, 86), "EA": (-148, -20),
    "CC1": (-166, 28), "CC2": (-186, 52), "CC3": (-196, 82), "MM": (-204, 8), "SL": (-230, 38),
    # Hüsrev Gerede (HG), Nüzhetiye Cd (NZ), Kalıpçı / Ömer Rüstü Paşa (ORP1, X1, X3), Muradiye / Deryadil (DY)
    "HG1": (-166, 130), "HG2": (-226, 166), "NZ1": (-142, 148), "NZ2": (-145, 198), "NZ3": (-136, 254),
    "NZ4": (-136, 318), "ORP1": (-204, 204), "X1": (-196, 240), "X3": (-184, 294), "DY": (-228, 272),
    # meydan
    "KM": (10, -40),
    # carsi web
    "O1": (-28, 8), "K1": (8, 14), "J2": (32, 18), "JA": (62, 24),
    "O2": (-62, 42), "J1": (-22, 40), "K2": (2, 52), "J3": (40, 48), "JB": (60, 62),
    "I1": (-70, 78), "J4": (-36, 76), "K4": (10, 86), "J8": (36, 92),
    "J9": (-44, 118), "K3": (4, 120), "J5": (48, 112),
    # Barbaros Bulvarı, iskele -> crest (Levent tunnel works north of B6)
    "B1": (82, -14), "B2": (90, 60), "B3": (98, 136), "B4": (104, 210), "B5": (110, 278), "B6": (114, 338),
    # Ihlamurdere Cd up the valley
    "I2": (-84, 112), "I3": (-99, 146), "I4": (-103, 206), "I5": (-103, 246), "I6": (-102, 322),
    # Abbasağa: Uzuncaova Cd (UZ), Abbasağa Kuyu / Tabakçı (AK2), Maşuklar Yokuşu (MY), Gazino / Bostanüstü Dere
    # (BD), Akdoğan (AD), Hüsnü Savman (HS1), Yıldız Cd (YC), Bekçi (BK), Ihlamur Yıldız Cd (IY) along the crest
    "UZ1": (-62, 150), "UZ2": (-68, 192), "UZ3": (-66, 250), "AK2": (-26, 160), "MY1": (12, 150), "MY2": (22, 198),
    "BD1": (-34, 180), "BD3": (-30, 262), "AD1": (54, 146), "AD2": (72, 180), "HS1": (76, 262),
    "YC1": (40, 270), "YC2": (48, 342), "BK": (4, 284), "IY1": (-46, 300), "IY2": (-8, 326),
    # Serencebey side, traced: Serencebey Yokuşu (SE1, SE2, S2..S6) climbs NNE from Çırağan Cd and winds up to the
    # Yıldız hairpin (SW); Çitlenbik (CT), Asariye Cd (AS), Hasırcı Veli (HV), Saray Cd (SR, SC), Müvezzi Cd (MZ, MV1)
    "SE1": (130, 8), "CT": (178, 8), "AS1": (226, 22), "SE2": (148, 62), "HV": (190, 50), "AS2": (232, 62),
    "MZ1": (262, 46), "E3": (312, 88), "S2": (168, 108), "AS3": (220, 128), "MZ2": (254, 102), "E6": (305, 150),
    "SR1": (120, 72), "SR2": (126, 118),
    "SC1": (150, 166), "SC2": (156, 230), "S3": (208, 162), "MV1": (248, 176), "S4": (200, 208), "S5": (176, 236),
    "SW": (204, 262), "S6": (164, 292),
}
Z = {  # name: z override
    "B2": 2.9, "B3": 6.7, "B4": 10.1, "B5": 13.0, "B6": 15.0,  # Barbaros: an even ~8 % climb to the crest
    # Akaretler steps up from the palace wall to Süleyman Seba Cd and Spor Cd
    "G1": 1.0, "SP1": 1.0, "G2": 4.5, "AK1": 0.75, "VT1": 0.25, "BE": 1.5, "VT2": 2.5,
    "SS1": 0.5, "SS2": 1.5, "SS3": 3.0, "SS4": 4.5, "SP2": 4.75, "I1": 5.0, "I2": 6.25,
    # Serencebey Yokuşu winding up to the Yıldız hairpin, Müvezzi along the park wall
    "SE2": 2.5, "S2": 4.5, "HV": 2.5, "AS1": 1.0, "AS2": 2.75, "AS3": 5.5, "MZ1": 3.0, "MZ2": 5.0,
    "SR1": 3.0, "SR2": 5.5, "SC1": 8.5, "SC2": 12.0, "CT": 0.75, "S3": 7.0, "S4": 9.0, "S5": 10.5, "SW": 12.0, "S6": 13.5, "MV1": 6.5, "E6": 4.75,
}
NODES = {k: (x, y, Z.get(k, round(terrain(x, y) * 4) / 4)) for k, (x, y) in XY.items()}
NODE_RADIUS = {"KM": 17.0}  # Kartal Meydanı roundabout

Q = {"quay": True}
EDGES = [
    # coast road (avenue); the palace side (C0..C4) keeps no buildings: quay flag
    ("C0", "C1", "avenue", Q), ("C1", "C2", "avenue", Q), ("C2", "C3", "avenue", Q),
    ("C3", "C4", "avenue", Q), ("C4", "C5", "avenue", {}), ("C5", "C6", "avenue", {}), ("C6", "C7", "avenue", {}),
    ("C7", "Cm", "avenue", {}), ("Cm", "C8", "avenue", {}), ("C8", "C9", "avenue", {}),
    ("C9", "C10", "avenue", {"bend": (2, 3)}),
    # iskele and the quay promenade
    ("C5", "IS", "street", {}), ("C6", "IS", "street", {}),
    ("IS", "Q1", "street", {"bend": (-3, -2), "quay": True}), ("Q1", "Qm", "street", {"quay": True}),
    ("Qm", "Q2", "street", {"quay": True}), ("Qm", "Cm", "alley", {}),
    ("Q2", "Q3", "street", {"bend": (-2, -1), "quay": True}), ("Q1", "C7", "street", {}), ("Q2", "C8", "alley", {}),
    ("Q3", "C9", "alley", {}),
    # stadium gate road and Spor Cd
    ("C0", "G1", "street", {"bend": (3, -2)}), ("G1", "G2", "street", {"bend": (2, 1)}),
    ("G1", "SP1", "street", {}), ("G2", "SP2", "street", {"bend": (-4, 3)}),
    ("C1", "SP1", "street", {"bend": (2, -1)}), ("SP1", "SP2", "street", {"bend": (-6, 4)}),
    # Akaretler
    ("C4", "SS1", "street", {"bend": (-2, 3)}), ("SS1", "SS2", "street", {"bend": (-2, -1)}),
    ("SS2", "SS3", "street", {}), ("SS3", "SS4", "street", {"bend": (-3, -2)}),
    ("SS4", "SP2", "street", {"bend": (-2, 1)}),
    ("C3", "AK1", "alley", {}), ("AK1", "SS2", "alley", {}), ("AK1", "BE", "alley", {"bend": (2, 1)}),
    ("C2", "VT1", "alley", {}), ("VT1", "BE", "alley", {"bend": (-2, 1)}), ("BE", "SS3", "alley", {"bend": (2, -1)}),
    ("VT1", "VT2", "alley", {"bend": (3, -2)}), ("VT2", "SS4", "alley", {"bend": (-2, 3)}),
    ("VT2", "SP1", "alley", {"bend": (-4, -2)}),
    ("C4", "BC1", "street", {}), ("BC1", "KM", "avenue", {}),
    # Şair Nedim, Çatlakçeşme, Maçka side
    ("SS1", "N1", "street", {"bend": (4, -3)}), ("N1", "O2", "street", {}), ("N1", "SN2", "street", {"bend": (-2, 3)}),
    ("SN2", "SN3", "street", {"bend": (-4, 2)}),
    ("SS3", "EA", "street", {"bend": (3, -2)}), ("EA", "N1", "alley", {"bend": (-2, -2)}),
    ("EA", "CC1", "alley", {"bend": (-3, 2)}), ("SN2", "CC1", "alley", {}), ("CC1", "CC2", "alley", {"bend": (-2, 1)}),
    ("CC2", "CC3", "alley", {}), ("SS4", "MM", "alley", {"bend": (2, -2)}), ("MM", "CC2", "alley", {"bend": (-3, 2)}),
    ("SP2", "SL", "street", {"bend": (2, -3)}), ("SL", "CC3", "street", {"bend": (-4, 3)}),
    ("I1", "SN3", "street", {"bend": (2, 2)}),  # Yeniyol
    ("HG1", "NZ1", "alley", {"bend": (2, -1)}), ("CC3", "HG1", "street", {"bend": (4, -3)}),
    ("HG1", "HG2", "street", {"bend": (-5, -3)}), ("HG2", "ORP1", "street", {"bend": (3, -1)}),
    ("SN3", "NZ1", "street", {"bend": (2, -1)}), ("NZ1", "NZ2", "street", {"bend": (-2, 2)}),
    ("NZ2", "NZ3", "street", {"bend": (-3, -2)}), ("NZ3", "NZ4", "street", {"bend": (2, 3)}),
    ("ORP1", "X1", "alley", {"bend": (2, -1)}), ("X1", "X3", "street", {"bend": (-3, 2)}),
    ("NZ2", "X1", "alley", {"bend": (5, 2)}),  # Muradiye Bayırı
    ("NZ3", "X3", "alley", {"bend": (-3, -4)}),  # Deryadil
    ("X1", "DY", "alley", {"bend": (-2, 2)}), ("X3", "DY", "alley", {"bend": (3, -1)}),
    # meydan
    ("KM", "C5", "avenue", {}), ("KM", "B1", "avenue", {"bend": (-2, -2)}), ("KM", "O1", "street", {}),
    ("KM", "K1", "street", {}),
    ("C6", "B1", "avenue", {}),
    # carsi web
    ("O1", "K1", "alley", {"bend": (2, -1)}), ("K1", "J2", "alley", {"bend": (-2, 1)}), ("J2", "JA", "alley", {}),
    ("O1", "O2", "street", {"bend": (2, -1)}), ("O2", "J1", "alley", {"oneWay": True}), ("J1", "K2", "alley", {"bend": (2, 1)}),
    ("K2", "J3", "alley", {"covered": True}), ("J3", "JB", "alley", {}), ("JB", "B2", "street", {}),
    ("O1", "J1", "alley", {}), ("K1", "K2", "alley", {"bend": (-2, 2)}), ("J2", "J3", "alley", {"oneWay": True}),
    ("JA", "JB", "alley", {"oneWay": True}),
    ("O2", "I1", "street", {"bend": (-3, 3)}), ("I1", "J4", "alley", {"bend": (-2, 2)}), ("J4", "K4", "alley", {"bend": (3, -1)}),
    ("K4", "J8", "alley", {"bend": (-2, -2)}), ("J1", "J4", "alley", {"oneWay": True}), ("K2", "K4", "alley", {"bend": (-1, 2)}),
    ("J3", "J8", "alley", {"bend": (2, -2)}),
    ("I1", "I2", "street", {"bend": (3, -1)}), ("I2", "J9", "alley", {}), ("J9", "K3", "alley", {"bend": (-2, 1)}),
    ("K3", "J5", "alley", {"bend": (2, 2)}), ("J4", "J9", "alley", {}), ("K4", "K3", "alley", {}), ("J8", "J5", "alley", {}),
    # Barbaros Bulvarı: a slight lean east as it climbs
    ("B1", "B2", "avenue", {"bend": (2, 1)}), ("B2", "B3", "avenue", {"bend": (1, -1)}),
    ("B3", "B4", "avenue", {"bend": (2, 1)}), ("B4", "B5", "avenue", {"bend": (1, 2)}),
    ("B5", "B6", "avenue", {"bend": (-1, 1)}),
    # Ihlamurdere Cd: gently curving up the valley
    ("I2", "I3", "street", {"bend": (-2, -3)}), ("I3", "I4", "street", {"bend": (3, 1)}),
    ("I4", "I5", "street", {"bend": (-2, -1)}), ("I5", "I6", "street", {"bend": (4, -3)}),
    ("I3", "NZ1", "street", {"bend": (-1, 2)}),  # Dizi Sk
    ("I4", "NZ2", "street", {"bend": (2, 1)}),  # Türkali
    ("I5", "NZ3", "alley", {"bend": (-2, 2)}),  # Kemal Türel
    ("NZ4", "I6", "street", {"bend": (-2, 3)}),
    # Abbasağa
    ("J9", "UZ1", "street", {"bend": (-3, 2)}), ("UZ1", "UZ2", "street", {"bend": (2, -2)}),
    ("UZ2", "UZ3", "street", {"bend": (-3, 2)}), ("UZ3", "IY1", "street", {"bend": (4, -3)}),
    ("I3", "UZ1", "alley", {"bend": (2, 1)}),  # Meddah İsmet
    ("I4", "UZ2", "alley", {"bend": (-2, 2)}),  # Selaltı
    ("UZ1", "AK2", "alley", {"bend": (-3, -2)}), ("AK2", "MY1", "alley", {"bend": (2, 3)}),
    ("K3", "MY1", "street", {"bend": (-2, 1)}), ("MY1", "MY2", "street", {"bend": (-3, 2)}),  # Maşuklar Yokuşu
    ("UZ2", "BD1", "alley", {"bend": (2, 2)}), ("BD1", "MY2", "alley", {"bend": (-3, -2)}),
    ("BD1", "BD3", "alley", {"bend": (7, -5)}), ("UZ3", "BD3", "alley", {"bend": (2, -2)}),
    ("BD3", "IY1", "alley", {"bend": (-2, 2)}), ("BD3", "BK", "alley", {"bend": (-2, -3)}),
    ("J5", "AD1", "alley", {"bend": (2, -1)}), ("MY1", "AD1", "alley", {"bend": (2, 2)}),
    ("AD1", "B3", "street", {"bend": (-1, 2)}), ("AD1", "AD2", "street", {"bend": (-2, 1)}),
    ("MY2", "AD2", "alley", {"bend": (3, 2)}),
    ("AD2", "HS1", "street", {"bend": (-4, 3)}), ("HS1", "B5", "street", {"bend": (-1, 2)}),
    ("MY2", "YC1", "street", {"bend": (-4, 3)}), ("YC1", "HS1", "alley", {"bend": (2, 2)}),
    ("YC1", "YC2", "street", {"bend": (5, -3)}), ("BK", "YC1", "alley", {"bend": (-1, 2)}),
    ("I6", "IY1", "street", {"bend": (-3, 2)}), ("IY1", "IY2", "street", {"bend": (-4, 3)}),
    ("IY2", "BK", "alley", {"bend": (2, -2)}), ("IY2", "YC2", "street", {"bend": (3, -2)}),
    ("YC2", "B6", "street", {"bend": (4, 6)}),
    # Serencebey side
    ("C7", "SE1", "street", {"bend": (-2, 2)}), ("SE1", "SE2", "street", {"bend": (3, -2)}),
    ("SE2", "S2", "street", {"bend": (-2, 2)}),  # Serencebey Yokuşu, lower half
    ("SE1", "CT", "alley", {"bend": (3, 2)}), ("C8", "CT", "alley", {}),
    ("CT", "AS1", "alley", {"bend": (2, -3)}),  # Çitlenbik
    ("C9", "AS1", "street", {"bend": (2, -2)}), ("AS1", "AS2", "street", {"bend": (-2, 2)}),
    ("AS2", "AS3", "street", {"bend": (4, -2)}),  # Asariye Cd
    ("SE2", "HV", "alley", {"bend": (2, 2)}), ("HV", "AS2", "alley", {"bend": (-2, 3)}),  # Hasırcı Veli
    ("CT", "HV", "alley", {"bend": (2, -2)}),
    ("MZ1", "MZ2", "street", {"bend": (3, -2)}),  # Müvezzi Cd
    ("AS2", "MZ1", "alley", {}), ("MZ1", "E3", "street", {"bend": (-3, 2)}), ("C10", "E3", "street", {"bend": (2, -2)}),
    ("E3", "E6", "street", {"bend": (-2, 3)}), ("MZ2", "AS3", "alley", {"bend": (2, 2)}),
    ("MZ2", "E6", "street", {"bend": (-3, 2)}), ("S2", "AS3", "alley", {"bend": (3, -3)}),
    ("B2", "SR1", "street", {"bend": (-1, 2)}), ("SR1", "SE2", "street", {"bend": (2, -1)}),
    ("SR1", "SR2", "street", {"bend": (-3, 2)}), ("SR2", "SC1", "street", {"bend": (2, 3)}),  # Saray Cd
    ("SC1", "SC2", "street", {"bend": (-3, 2)}),
    ("SC2", "B4", "street", {"bend": (-2, -2)}), ("SC1", "S3", "alley", {"bend": (3, 2)}),
    ("S2", "S3", "street", {"bend": (4, -3)}), ("S3", "S4", "street", {"bend": (-3, -2)}),  # Serencebey Yokuşu
    ("MZ2", "MV1", "street", {"bend": (2, -2)}), ("E6", "MV1", "street", {"bend": (2, 4)}),  # park wall
    ("MV1", "SW", "street", {"bend": (-4, 6)}),
    ("S4", "S5", "street", {"bend": (2, -1)}), ("S5", "SW", "street", {"bend": (-3, 2)}),  # the Yıldız hairpin
    ("SW", "S6", "street", {"bend": (-4, -3)}), ("SC2", "S6", "alley", {"bend": (2, -2)}),
    ("S6", "B6", "street", {"bend": (-3, 2)}),
]

# Trap candidates: (a, b, t, (kind0, kind1), ftue). kinds[0] is used by the FTUE layout.
TRAPS = [
    # carsi: the balık pazarı lane, stalls, parking (short grid: its longest lanes)
    ("K1", "K2", 0.5, ("market", "bollards"), True),  # the FTUE lie: the fish-market lane straight up from Köyiçi
    ("N1", "O2", 0.5, ("parking", "mural"), False),
    ("J9", "K3", 0.5, ("market", "mural"), False),
    ("KM", "O1", 0.5, ("market", "bollards"), True),  # FTUE: off Kartal Meydanı, next to the spawn
    # Akaretler: stairs between the stepped row houses
    ("VT2", "SP1", 0.5, ("stairs", "wall"), False),
    ("SS1", "N1", 0.5, ("stairs", "parking"), True),  # FTUE: up from the meydan
    ("VT2", "SS4", 0.5, ("stairs", "wall"), False),
    # stadium gate road
    ("G1", "SP1", 0.5, ("bollards", "wall"), True),
    ("SP1", "SP2", 0.5, ("bollards", "parking"), False),
    # iskele / quay
    ("IS", "Q1", 0.5, ("quay", "bollards"), True),
    ("Q1", "C7", 0.5, ("bollards", "parking"), False),
    ("Qm", "Cm", 0.5, ("bollards", "parking"), False),
    # Sinanpaşa Camii courtyard
    ("C7", "SE1", 0.5, ("mosque", "bollards"), False),
    # Abbasağa: the park tea garden, stairs, the construction pit on the crest
    ("BD1", "MY2", 0.5, ("mural", "stairs"), False),
    ("MY2", "YC1", 0.5, ("pit", "parking"), False),
    ("YC1", "YC2", 0.5, ("parking", "mural"), False),
    ("IY2", "YC2", 0.5, ("wall", "parking"), False),
    ("I6", "IY1", 0.5, ("parking", "pit"), False),
    ("I3", "I4", 0.5, ("pit", "mural"), False),
    ("I1", "SN3", 0.5, ("parking", "mural"), False),
    ("UZ2", "UZ3", 0.5, ("stairs", "wall"), False),
    ("UZ3", "IY1", 0.5, ("stairs", "mural"), False),
    # west slope (Çatlakçeşme, Nüzhetiye, Muradiye)
    ("NZ2", "X1", 0.5, ("stairs", "mural"), False),
    ("X1", "X3", 0.5, ("wall", "parking"), False),
    ("NZ3", "X3", 0.5, ("mural", "stairs"), False),
    ("NZ2", "NZ3", 0.5, ("parking", "stairs"), False),
    ("SN3", "NZ1", 0.5, ("mural", "parking"), False),
    ("SN2", "SN3", 0.5, ("mural", "stairs"), False),
    ("N1", "SN2", 0.5, ("parking", "mural"), False),
    # Serencebey side: Yıldız Parkı gate and wall, steep stair alleys
    ("E6", "MV1", 0.5, ("wall", "teagarden"), True),  # Yıldız Parkı gate
    ("MZ2", "E6", 0.5, ("wall", "mural"), False),
    ("MZ2", "MV1", 0.5, ("wall", "teagarden"), False),
    ("MZ1", "MZ2", 0.5, ("teagarden", "parking"), False),
    ("MZ1", "E3", 0.5, ("teagarden", "parking"), False),
    ("S6", "B6", 0.5, ("wall", "stairs"), False),
    ("S2", "S3", 0.5, ("stairs", "wall"), False),
    ("S2", "AS3", 0.5, ("stairs", "mural"), False),
    ("AS2", "AS3", 0.5, ("stairs", "mural"), False),
    ("SC1", "S3", 0.5, ("stairs", "wall"), False),
    ("SC2", "S6", 0.5, ("stairs", "mural"), False),
    ("SC2", "B4", 0.5, ("parking", "wall"), False),
]

# Places: (a, b, t, side, kind, shop, en, tr[, props]). side +1 = left of a->b travel. props: extra custom props on
# the P_ empty (tucked: hidden-away shop, balcony: basket delivery from the top floor, kapici: doorman), read by the
# anchor exporter.
T, B, K = {"tucked": True}, {"balcony": True}, {"kapici": True}
PLACES = [
    # shops
    ("KM", "K1", 0.6, -1, "shop", "kebab", "Usta Kebap", "Usta Kebap"),  # 0: FTUE pickup, next to the spawn
    ("K2", "K4", 0.55, 1, "shop", "kebab", "Kose Durum", "Köşe Dürüm", T),  # balık pazarı lane
    ("VT1", "VT2", 0.6, -1, "shop", "lahmacun", "Dayi Lahmacun", "Dayı Lahmacun", T),  # Akaretler stair alley
    ("C8", "C9", 0.6, 1, "shop", "lahmacun", "Lahmacun Palace", "Lahmacun Sarayı"),
    ("O1", "K1", 0.55, 1, "shop", "bakery", "Koyici Bakery", "Köyiçi Fırını"),
    ("SW", "S6", 0.6, 1, "shop", "bakery", "Hill Bakery", "Tepe Fırını", T),  # past the Yıldız hairpin
    ("K2", "J3", 0.55, -1, "shop", "grocer", "Greengrocer Hasan", "Manav Hasan"),  # under the covered bit
    ("BD1", "BD3", 0.6, 1, "shop", "grocer", "Bakkal Remzi", "Bakkal Remzi", T),  # Abbasağa back street
    ("C6", "IS", 0.55, -1, "shop", "icecream", "Ali's Ice Cream", "Dondurmacı Ali"),  # iskele
    ("B2", "B3", 0.6, -1, "shop", "pharmacy", "Night Pharmacy", "Nöbetçi Eczane"),  # Barbaros
    ("KM", "B1", 0.6, 1, "shop", "florist", "Nergis Florist", "Çiçekçi Nergis"),  # meydan
    ("I2", "I3", 0.6, -1, "shop", "electronics", "Teknik Electronics", "Teknik Elektronik"),  # Ihlamurdere
    ("I4", "I5", 0.55, 1, "shop", "petshop", "Patiler Pet Shop", "Patiler Petshop"),  # Ihlamurdere
    ("MY2", "AD2", 0.55, 1, "shop", "stationery", "Okul Stationery", "Okul Kırtasiye"),  # hill
    # homes
    ("K3", "J5", 0.6, 1, "home", None, "Muhtar's Office", "Muhtarlık"),  # 14: FTUE dropoff
    ("HG2", "ORP1", 0.5, -1, "home", None, "Lale Apt.", "Lale Apt.", B),
    ("AK2", "MY1", 0.55, 1, "home", None, "Cinar Apt.", "Çınar Apt.", B),
    ("Q1", "Qm", 0.6, 1, "home", None, "Marti Apt.", "Martı Apt.", K),
    ("C9", "C10", 0.6, -1, "home", None, "Vapur Apt.", "Vapur Apt."),
    ("Q2", "Q3", 0.55, 1, "home", None, "Deniz Apt.", "Deniz Apt.", K),
    ("MV1", "SW", 0.55, -1, "home", None, "Yildiz Apt.", "Yıldız Apt."),
    ("I5", "I6", 0.6, 1, "home", None, "Ihlamur Apt.", "Ihlamur Apt.", B),
    ("SE1", "SE2", 0.6, -1, "home", None, "Serencebey Apt.", "Serencebey Apt.", K),
    ("AD2", "HS1", 0.6, -1, "home", None, "Abbasaga Apt.", "Abbasağa Apt.", B),
    ("CC3", "HG1", 0.6, 1, "home", None, "Basak Apt.", "Başak Apt."),
    ("E3", "E6", 0.55, 1, "home", None, "Gul Apt.", "Gül Apt.", K),
    ("YC2", "B6", 0.5, -1, "home", None, "Hayriye Apt.", "Hayriye Apt.", B),
    ("SC1", "SC2", 0.55, 1, "home", None, "Kardesler Apt.", "Kardeşler Apt."),
    ("B3", "B4", 0.55, 1, "home", None, "Barbaros Apt.", "Barbaros Apt.", K),
    ("IY1", "IY2", 0.6, -1, "home", None, "Student Flat", "Öğrenci Evi"),
    ("SS1", "SS2", 0.55, 1, "home", None, "Row Houses No 3", "Sıra Evler No 3"),  # Akaretler, Süleyman Seba Cd
    ("SS3", "SS4", 0.55, 1, "home", None, "Row Houses No 7", "Sıra Evler No 7"),
    ("SS2", "SS3", 0.55, -1, "home", None, "Row Houses No 11", "Sıra Evler No 11"),
    ("C1", "SP1", 0.55, -1, "home", None, "Pensioners' Club", "Emekli Lokali"),
    ("X3", "DY", 0.5, 1, "home", None, "Kosk Apt.", "Köşk Apt.", B),
    ("NZ4", "I6", 0.55, -1, "home", None, "Bostan Apt.", "Bostan Apt."),
    # the sanayi pocket off Ihlamurdere (Dizi Sk, Nüzhetiye, Türkali)
    ("NZ1", "NZ2", 0.5, 1, "mechanic", None, "Cemal's Garage", "Oto Tamir Cemal"),
    ("NZ2", "I4", 0.62, -1, "garage", None, "Kaya Garage", "Kaya Garaj"),
    ("I3", "NZ1", 0.55, 1, "dealer", None, "Bereket Motors", "Bereket Oto Galeri"),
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

# District outlines (Blender XY), non-overlapping; edges take the district of their midpoint. The mahalle outline
# reaches the sanayi pocket through a zero-width slit along y = 140 and runs round it.
# The ids are reused as character tags (src/game/types.ts DistrictId); the names say what they are here.
SANAYI = [(-152, 140), (-108, 140), (-108, 214), (-152, 214)]  # Dizi Sk / Nüzhetiye / Türkali block
DISTRICTS = {
    "sanayi": ("Ihlamurdere Workshops", "Ihlamurdere Sanayi", SANAYI),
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
        (720, 200), (720, 620), (-460, 620), (-460, 140), SANAYI[0], SANAYI[3], SANAYI[2], SANAYI[1], SANAYI[0],
        (-460, 140)]),
}

# Open blocks (paved plaza, no buildings): a point inside the block.
SQUARES = [
    (-4, -10),  # Kartal Meydanı: the square between the roundabout, Ortabahçe and Köyiçi
    (33, -108),  # the iskele square (Barbaros statue, ferry terminal)
    (40, 172),  # Abbasağa Parkı (tea garden), between Maşuklar Yokuşu and Akdoğan
]
# Pocket gaps in the street wall: (x, y, radius).
GAPS = [
    (105, -22, 20),  # Sinanpaşa Camii courtyard
]
# Orientation landmarks: LM_<kind> anchors for the dressing pass; only mosque and ferry_terminal get blockout masses.
LANDMARKS = [
    ("mosque", 105, -22),  # Sinanpaşa Camii
    ("ferry_terminal", 46, -160),  # Beşiktaş iskelesi
    ("statue", 54, -118),  # Barbaros Hayrettin Paşa statue on the iskele square
    ("kartal", 10, -40),  # the eagle on the Kartal Meydanı roundabout island
    ("balik_pazari", 8, 30),  # fish market lane (K1-K2)
    ("akaretler", -110, -80),  # stepped row houses along Süleyman Seba Cd
    ("stadium", -372, -122),  # stadium block west of the gate road (no logos)
    ("palace", -180, -215),  # Dolmabahçe Sarayı grounds: wall along the coast road, silhouette later
    ("yildiz_park", 300, 230),  # Yıldız Parkı behind its wall
    ("abbasaga_park", 40, 172),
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
