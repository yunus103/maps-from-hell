# Karaköy–Galata (+ the Kabataş–Fındıklı link) as data (pure Python, no bpy), same format as
# besiktas/layout_besiktas.py, which imports this module and appends it (same map, same frame, MAP_ID 'besiktas';
# everything here is appended AFTER the Beşiktaş lists so Beşiktaş indices, edge order and random draws stay put).
# Blender coordinates: X east, Y north, Z up, metres (game = Blender with z -> -y).
#
# Traced over osm/ref_shift.png + osm/streets.txt (osm_ref_karakoy.py): the OSM projection of besiktas/osm_ref.py
# (uniform x 0.5) with the whole Karaköy–Galata–Tophane block moved by SHIFT toward Beşiktaş, so the coastal
# boulevard from Beşiktaş's Kabataş seam (D0) to Tophane is short (D0 -> Nusretiye ~400 m of road, D0 -> the
# Tophane junction ~520 m). The district keeps its real angles; streets are simplified (one where OSM has three) and
# widened to the width rule; the Karaköy–Tophane strip is a slightly regularised grid along the shore (uv()).
#   link     Meclis-i Mebusan Cd from D0: Kabataş (pier, tram stop), Fındıklı (park, the MSGSÜ facade), Salıpazarı /
#            Nusretiye -> Tophane. The only connection: no traps, no side streets.
#   strip    Kemeraltı Cd (avenue), Necatibey Cd, Mumhane Cd (one-way NE), Kemankeş Cd (one-way SW, Galataport on
#            the sea side), cross streets every ~74 m; Tophane İskele Cd closes it at Tophane.
#   karakoy  Karaköy Meydanı at the bridge foot, Rıhtım Cd (the iskele), Bankalar Cd, Tersane Cd (works to
#            Azapkapı), Perşembe Pazarı (hardware market), Fermeneciler Cd (the fish quay by the bridge).
#   galata   the hill: Okçu Musa Cd -> Büyük Hendek Cd up to the tower ring (z 21), Lüleci Hendek Cd down to
#            Boğazkesen Cd, Serdar-ı Ekrem Cd (works to Tünel), Kumbaracı Yokuşu, Boğazkesen (works to
#            Cihangir), Hoca Ali Sk up from Kemeraltı, Yanıkkapı Sk down to Tersane. Yüksek Kaldırım and the Kamondo
#            stairs are pedestrian stairs = scenery (landmarks), not streets.
#   bridge   Galata Köprüsü: approach KQ -> BR0, two one-way carriageways (9.5 m, tram median between) to a U-turn
#            around the island at the Eminönü end (the road on is closed: barriers, the deck continues as scenery).
# Heights: quay / strip / link flat (0..1.5), Bankalar 2.5..3.5, the tower ring 21 m (the climb from Karaköy is
# ~20 m), the Tünel side 24, Boğazkesen 6 -> 12. Z holds every node's height (no terrain sampling here); citygen's
# grade fit only ever pulls nodes down.
import math

SHIFT = (200.0, 200.0)   # real (osm_ref TO_GAME) -> this layout, for the district block (not the link)

# Karaköy–Tophane strip frame: u along the shore (41 deg, Karaköy -> Tophane), v inland; origin on Rıhtım Cd.
_O, _U, _V = (-948.0, -872.0), (0.755, 0.656), (-0.656, 0.755)


def uv(u, v):
    return (round(_O[0] + u * _U[0] + v * _V[0], 1), round(_O[1] + u * _U[1] + v * _V[1], 1))


# tower ring (Galata Kulesi Meydanı): centre, centreline radius; nodes at 150 / 30 / 300 deg
TOWER = (-1043.0, -667.0)
RING_R = 22.0


def ring(deg, r=RING_R):
    a = math.radians(deg)
    return (round(TOWER[0] + r * math.cos(a), 2), round(TOWER[1] + r * math.sin(a), 2))


def ring_arc(d0, d1, n):
    """Via points on the ring between angles d0 -> d1 (exclusive)."""
    return [ring(d0 + (d1 - d0) * k / n) for k in range(1, n)]


def radial(deg, r):
    return ring(deg, RING_R + r)


# Galata Köprüsü: axis from the abutment BR0 toward Eminönü
BR0 = (-1036.0, -880.0)
BR_D = (-0.483, -0.875)          # along the bridge, toward Eminönü
BR_P = (-BR_D[1], BR_D[0])        # = (0.875, -0.483): the east side
BR_HALF = 8.5                     # carriageway centre offset (two 9.5 m carriageways, 7.5 m tram median)
BR_LEN = 178.0                    # abutment -> U-turn centre


def br(s, lat):
    return (round(BR0[0] + BR_D[0] * s + BR_P[0] * lat, 2), round(BR0[1] + BR_D[1] * s + BR_P[1] * lat, 2))


XY = {
    # link: Meclis-i Mebusan Cd from Beşiktaş's D0 (in layout_besiktas) to Tophane
    "LK1": (-425, -382), "LK2": (-510, -484), "LK3": (-650, -551),
    # Tophane: the junction (Kemeraltı / link / Boğazkesen / Tophane İskele Cd) and Tophane İskele Cd down to the sea
    "TP": uv(318, 100), "TQ": uv(305, 66), "TM": uv(298, 34), "TK": uv(292, 2),
    # strip: Kemeraltı (v 108), Necatibey (v 68), Mumhane (v 34), Kemankeş (v 2); cross streets at u 88 / 162 / 236
    "KE1": uv(88, 108), "KE2": uv(162, 108), "KE3": uv(236, 106),
    "NB1": uv(88, 68), "NB2": uv(162, 68), "NB3": uv(236, 66),
    "MH1": uv(88, 34), "MH2": uv(162, 34), "MH3": uv(236, 34),
    "KM1": uv(88, 2), "KM2": uv(162, 2), "KM3": uv(236, 2),
    # Karaköy: the square at the bridge foot, Kemeraltı / Necatibey / Bankalar fork, Rıhtım Cd past the iskele
    "KQ": (-1018, -848), "KK": (-1000, -804), "RH1": (-962, -873), "RH2": uv(30, -2),
    # Bankalar Cd, Tersane Cd, Fermeneciler Cd (fish quay)
    "BK1": (-1052, -772), "BK3": (-1145, -712),
    "TS1": (-1088, -828), "TS2": (-1165, -810), "TS3": (-1232, -716),
    "FM1": (-1092, -864), "FM2": (-1178, -850),
    # Galata hill
    "OM1": (-1155, -628), "TW1": ring(150), "TW2": ring(30), "TW3": ring(300),
    "LH1": (-978, -676), "LH2": (-905, -636), "SE1": (-955, -563),
    "BG1": (-800, -522), "BG2": (-828, -447),
    # Galata Köprüsü: abutment, the two carriageway ends (S = southbound / west side, N = northbound / east side)
    "BR0": BR0, "BS": br(BR_LEN, -BR_HALF), "BN": br(BR_LEN, BR_HALF),
}



def fillet(prev, corner, nxt, r, n=4):
    """layout_besiktas.fillet (copied: this module is imported from there): the arc of radius r tangent to
    prev -> corner and corner -> nxt; returns its via points (first tangent point included) and the end tangent point."""
    ux, uy = corner[0] - prev[0], corner[1] - prev[1]
    vx, vy = nxt[0] - corner[0], nxt[1] - corner[1]
    lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
    ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
    turn = math.acos(max(-1.0, min(1.0, ux * vx + uy * vy)))
    t = r * math.tan(turn / 2)
    s = 1 if ux * vy - uy * vx > 0 else -1
    t1 = (corner[0] - ux * t, corner[1] - uy * t)
    t2 = (corner[0] + vx * t, corner[1] + vy * t)
    c = (t1[0] - uy * s * r, t1[1] + ux * s * r)
    a0 = math.atan2(t1[1] - c[1], t1[0] - c[0])
    arc = [(round(c[0] + r * math.cos(a0 + s * turn * k / n), 2), round(c[1] + r * math.sin(a0 + s * turn * k / n), 2))
           for k in range(n)]
    return arc, (round(t2[0], 2), round(t2[1], 2))


def toward(p, q, d):
    k = d / math.hypot(q[0] - p[0], q[1] - p[1])
    return round(p[0] + (q[0] - p[0]) * k, 2), round(p[1] + (q[1] - p[1]) * k, 2)


# Sharp two-street bends, filleted as in layout_besiktas (citygen closes the outside of a bent two-street node with a
# chord that cuts the carriageway): the arc goes in the arriving street, the node 3 m along the leaving one's straight.
# Radius >= half width + sidewalk + 3 m: a tighter arc folds the inner kerb offset over itself and lots stand in the road.
# TK (Tophane İskele -> Kemankeş), RH1 (Rıhtım past the iskele), FM1 / FM2 (the fish-quay loop), TS3 (Tersane ->
# Yanıkkapı: the Azapkapı works stub leaves the straight there), BG2 (Boğazkesen -> Kumbaracı, Cihangir stub).
def _bend(arrive, corner, leave, r):
    arc, t2 = fillet(arrive, corner, leave, r)
    return arc + [t2], toward(t2, leave, 3.0)


ARC_TK, XY["TK"] = _bend(XY["TM"], XY["TK"], XY["KM3"], 14.0)
ARC_RH1, XY["RH1"] = _bend(XY["KQ"], XY["RH1"], XY["RH2"], 12.0)
ARC_FM1, XY["FM1"] = _bend(XY["TS1"], XY["FM1"], XY["FM2"], 12.0)
ARC_FM2, XY["FM2"] = _bend(XY["FM1"], XY["FM2"], XY["TS2"], 12.0)
ARC_TS3, XY["TS3"] = _bend((-1205, -768), XY["TS3"], (-1216, -690), 13.0)
ARC_BG2, XY["BG2"] = _bend((-812, -486), (-824, -452), (-870, -462), 12.0)

Z = {
    "LK1": 0.0, "LK2": 0.0, "LK3": 0.25, "TP": 1.0, "TQ": 0.75, "TM": 0.5, "TK": 0.25,
    "KE1": 1.5, "KE2": 1.5, "KE3": 1.5, "NB1": 1.0, "NB2": 1.0, "NB3": 1.0,
    "MH1": 0.75, "MH2": 0.75, "MH3": 0.75, "KM1": 0.5, "KM2": 0.5, "KM3": 0.5,
    "KQ": 0.5, "KK": 1.0, "RH1": 0.25, "RH2": 0.25,
    "BK1": 2.5, "BK3": 3.5, "TS1": 0.5, "TS2": 0.5, "TS3": 1.0, "FM1": 0.25, "FM2": 0.25,
    "OM1": 10.5, "TW1": 21.0, "TW2": 21.0, "TW3": 21.0, "LH1": 17.5, "LH2": 11.0, "SE1": 24.0,
    "BG1": 6.0, "BG2": 12.0,
    "BR0": 1.0, "BS": 3.0, "BN": 3.0,
}

FIXED = ("TW1", "TW2", "TW3", "KQ", "BR0", "BS", "BN", "TP")   # the flat tower plaza, the bridge, Tophane

SH = {"w": 16.0}
ONE = {"oneWay": True}


def nm(name, **kw):
    return dict(name=name, **kw)


# Bridge carriageways: they fan out of BR0 at ~22 deg (no acute junction), reach the full offset at 28 m.
_BR_W = [br(10, -4.0), br(28, -BR_HALF)]
_BR_E = [br(28, BR_HALF), br(10, 4.0)]
_M = br(BR_LEN, 0.0)
_UTURN = [(round(_M[0] + BR_HALF * (-BR_P[0] * math.cos(a) + BR_D[0] * math.sin(a)), 2),
           round(_M[1] + BR_HALF * (-BR_P[1] * math.cos(a) + BR_D[1] * math.sin(a)), 2))
          for a in (math.radians(45), math.radians(90), math.radians(135))]
BRIDGE = dict(name="Galata Köprüsü", w=9.5, quay=True)

EDGES = [
    # link (no traps here: the only road between the districts)
    ("D0", "LK1", "avenue", nm("Meclis-i Mebusan Caddesi", via=[(-408, -330)], **SH)),
    ("LK1", "LK2", "avenue", nm("Meclis-i Mebusan Caddesi", via=[(-458, -440)], **SH)),
    ("LK2", "LK3", "avenue", nm("Meclis-i Mebusan Caddesi", via=[(-578, -524)], **SH)),
    ("LK3", "TP", "avenue", nm("Meclis-i Mebusan Caddesi", via=[(-712, -571)], **SH)),
    # Tophane İskele Cd
    ("TP", "TQ", "street", nm("Tophane İskele Caddesi")),
    ("TQ", "TM", "street", nm("Tophane İskele Caddesi")),
    ("TM", "TK", "street", nm("Tophane İskele Caddesi", via=ARC_TK)),
    # Kemeraltı Cd (KQ -> KK -> Tophane)
    ("KQ", "KK", "avenue", nm("Kemeraltı Caddesi")),
    ("KK", "KE1", "avenue", nm("Kemeraltı Caddesi")),
    ("KE1", "KE2", "avenue", nm("Kemeraltı Caddesi")),
    ("KE2", "KE3", "avenue", nm("Kemeraltı Caddesi")),
    ("KE3", "TP", "avenue", nm("Kemeraltı Caddesi")),
    # Necatibey Cd (leaves KK flat east of Kemeraltı)
    ("KK", "NB1", "street", nm("Necatibey Caddesi", via=[(-978, -800), (-950, -785)])),
    ("NB1", "NB2", "street", nm("Necatibey Caddesi")),
    ("NB2", "NB3", "street", nm("Necatibey Caddesi")),
    ("NB3", "TQ", "street", nm("Necatibey Caddesi")),
    # Mumhane Cd (one-way toward Tophane)
    ("MH1", "MH2", "street", nm("Mumhane Caddesi", **ONE)),
    ("MH2", "MH3", "street", nm("Mumhane Caddesi", **ONE)),
    ("MH3", "TM", "street", nm("Mumhane Caddesi", **ONE)),
    # Kemankeş Cd (one-way toward Karaköy), Galataport on its sea side
    ("TK", "KM3", "street", nm("Kemankeş Caddesi", quay=True, **ONE)),
    ("KM3", "KM2", "street", nm("Kemankeş Caddesi", quay=True, **ONE)),
    ("KM2", "KM1", "street", nm("Kemankeş Caddesi", quay=True, **ONE)),
    ("KM1", "RH2", "street", nm("Kemankeş Caddesi", quay=True, **ONE)),
    # Rıhtım Cd past the Karaköy iskele
    ("KQ", "RH1", "street", nm("Rıhtım Caddesi", w=12.0, quay=True, via=ARC_RH1)),
    ("RH1", "RH2", "street", nm("Rıhtım Caddesi", w=12.0, quay=True)),
    # cross streets
    ("KE1", "NB1", "street", nm("Maliye Caddesi")),
    ("NB1", "MH1", "street", nm("Maliye Caddesi")),
    ("MH1", "KM1", "street", nm("Maliye Caddesi")),
    ("KE2", "NB2", "street", nm("Vekilharç Sokağı")),
    ("NB2", "MH2", "street", nm("Hoca Tahsin Sokağı")),
    ("MH2", "KM2", "street", nm("Galata Şarap İskelesi Sokağı")),
    ("KE3", "NB3", "street", nm("Kanarya Sokağı")),
    ("NB3", "MH3", "street", nm("Ali Paşa Değirmeni Sokağı")),
    ("MH3", "KM3", "street", nm("Kılıç Ali Paşa Mescidi Sokağı")),
    # Karaköy / Tersane / Bankalar
    ("KQ", "TS1", "avenue", nm("Tersane Caddesi")),
    ("TS1", "TS2", "avenue", nm("Tersane Caddesi")),
    ("TS2", "TS3", "avenue", nm("Tersane Caddesi", via=[(-1205, -768)] + ARC_TS3)),
    ("KK", "BK1", "street", nm("Bankalar Caddesi", w=11.0)),
    ("BK1", "BK3", "street", nm("Bankalar Caddesi", w=11.0, via=[(-1105, -744)])),
    ("TS1", "BK1", "street", nm("Perşembe Pazarı Caddesi")),
    ("TS2", "BK3", "street", nm("Galata Mahkemesi Sokağı", via=[(-1150, -760)])),
    ("TS1", "FM1", "street", nm("Fermeneciler Caddesi", via=ARC_FM1)),
    ("FM1", "FM2", "street", nm("Fermeneciler Caddesi", quay=True, w=11.0, via=ARC_FM2)),
    ("FM2", "TS2", "street", nm("Fermeneciler Caddesi")),
    # Galata hill
    ("BK3", "OM1", "street", nm("Okçu Musa Caddesi", via=[(-1160, -670)])),
    ("OM1", "TW1", "street", nm("Büyük Hendek Caddesi",
                                via=[(-1146, -600), (-1120, -604), (-1098, -626), radial(150, 12)])),
    ("OM1", "TS3", "street", nm("Yanıkkapı Sokağı", via=[(-1190, -655), (-1216, -690)])),
    ("TW2", "TW1", "street", nm("Galata Kulesi Meydanı", via=ring_arc(30, 150, 4))),
    ("TW1", "TW3", "street", nm("Galata Kulesi Meydanı", via=ring_arc(150, 300, 5))),
    ("TW3", "TW2", "street", nm("Galata Kulesi Meydanı", via=ring_arc(300, 390, 3))),
    ("TW2", "SE1", "street", nm("Serdar-ı Ekrem Caddesi", via=[radial(30, 12), (-990, -624), (-965, -590)])),
    ("TW3", "LH1", "street", nm("Lüleci Hendek Caddesi", via=[radial(300, 11), (-1000, -694)])),
    ("LH1", "LH2", "street", nm("Lüleci Hendek Caddesi", via=[(-945, -655)])),
    ("LH2", "BG1", "street", nm("Lüleci Hendek Caddesi", via=[(-860, -600), (-825, -552)])),
    ("SE1", "BG2", "street", nm("Kumbaracı Yokuşu", via=[(-930, -528), (-895, -490), (-870, -462)])),
    ("TP", "BG1", "street", nm("Boğazkesen Caddesi", via=[(-786, -556)])),
    ("BG1", "BG2", "street", nm("Boğazkesen Caddesi", via=[(-812, -486)] + ARC_BG2)),
    ("KE1", "LH2", "street", nm("Hoca Ali Sokağı", via=[(-958, -708), (-945, -690), (-915, -668)])),
    # Galata Köprüsü: approach, the two one-way carriageways, the U-turn at the Eminönü end
    ("KQ", "BR0", "avenue", dict(name="Galata Köprüsü", w=20.0, quay=True)),
    ("BR0", "BS", "street", dict(BRIDGE, oneWay=True, via=_BR_W)),
    ("BS", "BN", "street", dict(BRIDGE, oneWay=True, via=_UTURN)),
    ("BN", "BR0", "street", dict(BRIDGE, oneWay=True, via=_BR_E)),
]

# Trap candidates (a, b, t, kinds, ftue): none on the link, the bridge or the tower ring; both ends of every trap
# edge have >= 3 streets; blocking any one leaves every place reachable.
TRAPS = [
    ("MH1", "MH2", 0.5, ("market", "teagarden"), False),   # Mumhane: café tables out on the street
    ("KM2", "KM3", 0.5, ("van", "bollards"), False),       # Kemankeş delivery van
    ("TS1", "BK1", 0.5, ("market", "van"), False),         # Perşembe Pazarı hardware stalls
    ("TS2", "BK3", 0.5, ("parking", "mural"), False),      # Galata Mahkemesi
    ("BK3", "OM1", 0.5, ("pit", "parking"), False),        # Okçu Musa
    ("LH2", "BG1", 0.5, ("parking", "pit"), False),        # Lüleci Hendek lower
    ("KE2", "NB2", 0.5, ("parking", "van"), False),        # Vekilharç
    ("KE1", "LH2", 0.5, ("stairs", "mural"), False),       # Hoca Ali
    ("NB2", "MH2", 0.5, ("van", "mural"), False),          # Hoca Tahsin
    ("MH3", "KM3", 0.5, ("wall", "parking"), False),       # Kılıç Ali Paşa Mescidi
    ("KE3", "NB3", 0.5, ("parking", "wedding"), False),    # Kanarya
]

# Places: (a, b, t, side, kind, shop, en, tr[, props]). side +1 = left of a -> b travel. Appended after Beşiktaş's;
# anchors_karakoy.py finds them by name (KPLACE).
T, B, K = {"tucked": True}, {"balcony": True}, {"kapici": True}
PLACES = [
    # shops
    ("TS1", "TS2", 0.55, -1, "shop", "electronics", "Kemal Hardware", "Kemal Hırdavat"),     # Perşembe Pazarı side
    ("TW2", "TW1", 0.5, -1, "shop", "florist", "Kuledibi Florist", "Kuledibi Çiçekçisi"),     # faces the tower
    ("MH2", "MH3", 0.55, 1, "shop", "grocer", "Mumhane Grocer", "Mumhane Bakkal"),
    ("KK", "NB1", 0.62, 1, "shop", "bakery", "Karakoy Bakery", "Karaköy Fırını"),
    ("TP", "BG1", 0.6, -1, "shop", "kebab", "Tophane Kebab", "Tophane Kebap"),
    ("OM1", "TW1", 0.5, 1, "shop", "pharmacy", "Galata Pharmacy", "Galata Eczanesi"),
    ("KM2", "KM1", 0.5, -1, "shop", "electronics", "Kemankes Phones", "Kemankeş Telefoncu"),
    ("TS2", "TS3", 0.5, -1, "shop", "stationery", "Tersane Stationery", "Tersane Kırtasiye"),
    ("RH1", "RH2", 0.33, -1, "shop", "icecream", "Quay Ice Cream", "Rıhtım Dondurma"),   # A_cut_karakoy_iskele
    ("BG1", "BG2", 0.55, 1, "shop", "petshop", "Bogazkesen Pet Shop", "Boğazkesen Petshop"),
    ("NB1", "NB2", 0.55, 1, "shop", "lahmacun", "Necatibey Lahmacun", "Necatibey Lahmacun Salonu"),
    ("KE2", "KE3", 0.55, -1, "shop", "grocer", "Kemeralti Kiosk", "Kemeraltı Büfe"),
    ("SE1", "BG2", 0.5, 1, "shop", "bakery", "Kumbaraci Simit", "Kumbaracı Simitçisi"),
    ("KQ", "BR0", 0.52, -1, "shop", "kebab", "Bridgehead Fish Bread", "Köprübaşı Balık Ekmek"),   # A_cut_kopru
    # homes
    ("TW3", "TW1", 0.5, 1, "home", None, "Tower View Apt.", "Kule Manzara Apt.", B),         # Madam Eleni
    ("BK1", "BK3", 0.55, -1, "home", None, "Bankalar Apt.", "Bankalar Apt.", K),
    ("LK2", "LK3", 0.5, -1, "home", None, "Findikli Apt.", "Fındıklı Apt.", K),
    ("LK1", "LK2", 0.5, -1, "home", None, "Kabatas Apt.", "Kabataş Apt."),
    ("TW2", "SE1", 0.55, 1, "home", None, "Serdar Apt.", "Serdar-ı Ekrem Apt.", B),
    ("OM1", "TS3", 0.5, 1, "home", None, "Yanikkapi House", "Yanıkkapı Evi"),
    ("NB2", "NB3", 0.55, 1, "home", None, "Necatibey Apt.", "Necatibey Apt.", K),
    ("SE1", "BG2", 0.72, -1, "home", None, "Kumbaraci Apt.", "Kumbaracı Apt.", B),
    ("KE1", "KE2", 0.55, 1, "home", None, "Kemeralti Apt.", "Kemeraltı Apt."),
    ("MH3", "TM", 0.5, 1, "home", None, "Tophane Apt.", "Tophane Apt.", K),
]

# Authored signs (same contract as layout_besiktas.SIGNS).
DIR, LMK, DST = "direction", "landmark", "district"
SIGNS = [
    dict(kind=DST, at=("D0", "LK1", 0.3), lines=["Beyoğlu Belediyesi", "Hoş Geldiniz"]),
    dict(kind=LMK, at=("D0", "LK1", 0.62), lines=["Kabataş İskelesi"]),
    dict(kind=DIR, at=("LK1", "LK2", 0.5), lines=["Karaköy", "Galata Kulesi", "Eminönü (kapalı)"],
         arrows=["up", "up", "up"]),
    dict(kind=LMK, at=("LK2", "LK3", 0.62), lines=["Nusretiye Camii", "Tophane Çeşmesi"]),
    dict(kind=DIR, at=("LK3", "TP", 0.55), lines=["Karaköy - Eminönü (kapalı)", "Galata Kulesi", "Cihangir"],
         arrows=["up", "right", "right"]),
    dict(kind=DIR, at=("KE3", "TP", 0.4), lines=["Beşiktaş", "Kabataş", "Cihangir"], arrows=["up", "up", "left"]),
    dict(kind=DIR, at=("KK", "KQ", 0.3), lines=["Eminönü (kapalı)", "Azapkapı", "Karaköy İskelesi"],
         arrows=["up", "right", "left"]),
    dict(kind=DIR, at=("RH1", "KQ", 0.35), lines=["Galata Köprüsü", "Beşiktaş", "Azapkapı"],
         arrows=["left", "right", "up"]),
    dict(kind=DIR, at=("TS1", "KQ", 0.45), lines=["Beşiktaş", "Galata Köprüsü"], arrows=["left", "right"]),
    dict(kind=LMK, at=("KQ", "RH1", 0.3), lines=["Karaköy İskelesi"]),
    dict(kind=LMK, at=("KM3", "KM2", 0.4), lines=["Galataport"]),
    dict(kind=LMK, at=("BK1", "BK3", 0.3), lines=["Galata Kulesi"]),
    dict(kind=LMK, at=("LH2", "LH1", 0.3), lines=["Galata Kulesi"]),
    dict(kind=LMK, at=("KE1", "LH2", 0.2), lines=["Galata Kulesi"]),
    dict(kind=LMK, at=("TP", "BG1", 0.3), lines=["Galata Kulesi", "Cihangir"]),
    dict(kind=LMK, at=("KQ", "BR0", 0.4), lines=["Galata Köprüsü"]),
    dict(kind=LMK, at=("KE2", "KE3", 0.25), lines=["Kılıç Ali Paşa Camii"]),
]

# Shoreline (quay wall) appended to Beşiktaş's after its (-372, -336); north-east -> south-west, sea on the left.
# It wraps the bridge (the deck is "land" to citygen, 0.75 m outside its sidewalks) and runs up the Golden Horn's
# north shore. citygen smooths COAST with Catmull-Rom, which loops at sharp corners between unevenly spaced points
# (the land plate ngon then breaks): corners are filleted here and every run is resampled to <= 6 m.
_BRO = BR_HALF + 4.75 + 2.5 + 0.75   # bridge axis -> coast


def _fillet_run(pts, r):
    out = [pts[0]]
    for a, c, b in zip(pts, pts[1:], pts[2:]):
        ux, uy = c[0] - a[0], c[1] - a[1]
        vx, vy = b[0] - c[0], b[1] - c[1]
        lu, lv = math.hypot(ux, uy), math.hypot(vx, vy)
        ux, uy, vx, vy = ux / lu, uy / lu, vx / lv, vy / lv
        turn = math.acos(max(-1.0, min(1.0, ux * vx + uy * vy)))
        if turn < math.radians(8):
            out.append(c)
            continue
        t = min(r * math.tan(turn / 2), 0.45 * lu, 0.45 * lv)
        rr = t / math.tan(turn / 2)
        sg = 1 if ux * vy - uy * vx > 0 else -1
        t1 = (c[0] - ux * t, c[1] - uy * t)
        cc = (t1[0] - uy * sg * rr, t1[1] + ux * sg * rr)
        a0 = math.atan2(t1[1] - cc[1], t1[0] - cc[0])
        n = max(2, int(turn / math.radians(15)) + 1)
        out += [(cc[0] + rr * math.cos(a0 + sg * turn * k / n), cc[1] + rr * math.sin(a0 + sg * turn * k / n))
                for k in range(n + 1)]
    out.append(pts[-1])
    return out


def _resample(pts, step):
    """Even arc-length spacing (<= step) along the polyline, both ends kept."""
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    n = max(1, math.ceil(cum[-1] / step))
    out, i = [], 0
    for k in range(n + 1):
        s = cum[-1] * k / n
        while i < len(cum) - 2 and cum[i + 1] < s:
            i += 1
        f = (s - cum[i]) / max(cum[i + 1] - cum[i], 1e-9)
        out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f))
    return out


_EAST = [(-392, -392), (-412, -440), (-448, -500), (-500, -548), (-560, -590), (-625, -632), (-690, -690),
         uv(300, -40), uv(240, -40), uv(170, -40), uv(100, -40), uv(55, -36), (-922, -886), (-940, -898),
         (-975, -902), (-1000, -901), br(13.7, _BRO), br(BR_LEN, _BRO)]
_TIP = [(round(_M0[0] + _BRO * (BR_P[0] * math.cos(a) + BR_D[0] * math.sin(a)), 2),
         round(_M0[1] + _BRO * (BR_P[1] * math.cos(a) + BR_D[1] * math.sin(a)), 2))
        for a in (math.radians(k) for k in range(15, 180, 15))] if (_M0 := br(BR_LEN, 0.0)) else []
_WEST = [br(BR_LEN, -_BRO), br(9.1, -_BRO), (-1100, -888), (-1140, -880), (-1180, -876), (-1215, -862),
         (-1250, -830), (-1290, -780), (-1325, -730), (-1345, -690), (-1360, -640), (-1372, -590), (-1385, -540)]
COAST_TAIL = [(round(x, 2), round(y, 2)) for x, y in
              _resample(_fillet_run(_EAST, 7.0), 5.0)[:-1] + _resample([br(BR_LEN, _BRO)] + _TIP + [br(BR_LEN, -_BRO)], 4.0)
              + _resample(_fillet_run(_WEST, 7.0), 5.0)[1:]]
LAND_S, LAND_W = -540, -1440   # land plate corner past the Golden Horn's end of COAST
SEA_TAIL = [(-1500.0, -541.0), (-1500.0, -1500.0)]   # the sea past it: west under the plate's corner, then south
# Piers (centrelines): Karaköy iskelesi (Kadıköy ferries, vapur berth), Kabataş iskelesi
KARAKOY_PIER = [(-958, -899), (-950, -936)]
KABATAS_PIER = [(-404, -420), (-372, -446)]

# Kept free of planner buildings (appended to KEEP_OUT; index K0 + i): [0] the whole sea side of the link
# (Kabataş, Fındıklı park, the MSGSÜ facade, Salıpazarı, Nusretiye, Tophane square), [1] Galataport strip,
# [2] the tower plaza (the ring's inside), [3] Kılıç Ali Paşa Camii's avlu, [4] the fish quay.
KEEP_OUT = [
    [(-392, -300), (-418, -380), (-470, -455), (-520, -500), (-590, -535), (-660, -565), (-735, -582),
     (-762, -610), (-746, -640), (-725, -690), (-690, -700), (-560, -600), (-410, -450), (-372, -340)],
    [uv(300, -8), uv(300, -40), uv(40, -40), uv(40, -8)],
    [ring(a, RING_R - 7) for a in range(0, 360, 30)],
    [uv(244, 95), uv(300, 95), uv(300, 74), uv(244, 74)],
    [(-1085, -872), (-1188, -858), (-1185, -872), (-1088, -884)],
]
# the Yüksek Kaldırım / Kamondo stairs (landmarks_karakoy): 10 m corridors, open to the streets at both ends
for (_a, _b) in (SPOTS_STAIRS := (((-992.0, -782.0), (-1012.0, -712.0)), ((-1080.0, -757.0), (-1086.0, -733.0)))):
    _l = math.hypot(_b[0] - _a[0], _b[1] - _a[1])
    _u = ((_b[0] - _a[0]) / _l, (_b[1] - _a[1]) / _l)
    _n = (-_u[1], _u[0])
    KEEP_OUT.append([(_a[0] + _u[0] * f + _n[0] * w, _a[1] + _u[1] * f + _n[1] * w)
                     for f, w in ((-6, -5.5), (_l + 6, -5.5), (_l + 6, 5.5), (-6, 5.5))])
SQUARES = [TOWER, br(BR_LEN * 0.5, 0.0)]   # the tower plaza; the bridge's tram median (no lots on it)

# Signature spots (Blender x, y, yaw deg; front = local -Y as in layout_besiktas.SPOTS).
SPOTS = {
    "galata_kulesi": (TOWER[0], TOWER[1], 180.0),     # +Y entrance faces south-west down to Karaköy (yaw 180 -> -Y)
    "galata_koprusu": (*br(BR_LEN * 0.5, 0.0), math.degrees(math.atan2(BR_D[1], BR_D[0])) + 90.0),
    "karakoy_iskele": (-954.0, -918.0, 192.0),
    "kabatas_iskele": (-388.0, -433.0, 145.0),
    "nusretiye": (-668.0, -594.0, 0.0),               # faces the link (landmarks_karakoy turns it), the sea behind
    "tophane_cesmesi": (-748.0, -600.0, 30.0),        # free-standing kiosk at the Tophane junction's sea corner
    "tophane_saat": (-700.0, -612.0, 0.0),
    "kilic_ali_pasa": (*uv(275, 86), 221.0),          # avlu on Kemeraltı, between KE3 and Tophane; front to it
    "galataport": (*uv(170, -22), 41.0),              # long low terminal + promenade along Kemankeş
    "findikli_park": (-470.0, -495.0, 0.0),
    "msgsu": (-545.0, -560.0, 28.0),                  # the long university facade by the water
    "yuksek_kaldirim": SPOTS_STAIRS[0],     # stairs: foot on Kemeraltı, top on Lüleci Hendek
    "kamondo": SPOTS_STAIRS[1],             # stairs up from Bankalar Cd
}

LANDMARKS = [
    ("kilic_ali_pasa", *uv(275, 86)),  # generic mosque kit (landmarks_karakoy)
    ("ferry_karakoy", -954, -890),
    ("ferry_kabatas", -400, -405),
    ("galata_kulesi", *TOWER),
    ("galata_koprusu", *br(BR_LEN * 0.5, 0.0)),
    ("nusretiye", -668, -594),
    ("works_azapkapi", -1250, -695),
    ("works_cihangir", -834, -422),
    ("works_tunel", -963, -538),
    ("works_eminonu", *br(BR_LEN + 22, 0.0)),
]
SEAMS = {"azapkapi": ("TS3", (-0.62, 0.78)), "cihangir": ("BG2", (-0.2, 0.98)), "tunel": ("SE1", (-0.33, 0.94))}
# the works stubs (landmarks_besiktas.road_works: ~45 m from the node) stay clear of lots
for _n, _d in SEAMS.values():
    _x, _y = XY[_n]
    _p = (-_d[1], _d[0])
    KEEP_OUT.append([(_x + _d[0] * a + _p[0] * b, _y + _d[1] * a + _p[1] * b) for a, b in ((4, -11), (52, -11), (52, 11), (4, 11))])

# District polygons (lot / style classes; same five ids as Beşiktaş, checked BEFORE Beşiktaş's DISTRICTS).
DISTRICT_POLYS = [
    ("sahil", "Karaköy Waterfront", "Karaköy Rıhtım",
     [(-300, -620), (-418, -330), (-470, -380), (-640, -520), (-770, -560), (-790, -600), (-760, -640),
      uv(250, 20), uv(40, 20), (-990, -836), (-1060, -846), (-1240, -840), (-1260, -1000), (-1000, -1000)]),
    ("carsi", "Karaköy Market Streets", "Karaköy Çarşı",
     [uv(240, 20), uv(250, 90), uv(80, 90), (-990, -820), (-1000, -838), (-1060, -846), (-1240, -840),
      (-1250, -720), (-1150, -705), (-1052, -760), (-990, -790), (-940, -780)]),
    ("mahalle", "Galata Hill", "Galata Yokuşu",
     [(-1500, -500), (-1250, -720), (-1150, -705), (-1052, -760), (-990, -790), (-940, -770), uv(80, 90),
      uv(250, 90), (-790, -600), (-770, -560), (-640, -520), (-470, -380), (-418, -330), (-560, -150),
      (-1500, -150)]),
]

# İstanbul district outlines (areas[] in city.json, game: districtMap.ts). The link from Kabataş on is Karaköy's.
AREAS = {
    "karakoy": ("Karaköy–Galata", "Karaköy–Galata",
                [(-300, -560), (-418, -330), (-500, -250), (-600, -330), (-780, -390), (-880, -400), (-1000, -500),
                 (-1180, -540), (-1300, -680), (-1290, -880), (-1170, -1090), (-1070, -1090), (-960, -940),
                 (-700, -760), (-470, -600)]),
    "besiktas": ("Beşiktaş", "Beşiktaş",
                 [(-300, -560), (800, -560), (800, 700), (-560, 700), (-560, -150), (-500, -250), (-418, -330)]),
}

# Mahalle line for the street plates (approximate real boundaries).
def mahalle_at(p):
    x, y = p[0], p[1]
    if x > -470:
        return "Ömer Avni Mah."
    if x > -700 and y > -600:
        return "Tomtom Mah." if y > -520 or x > -640 else "Kılıçali Paşa Mah."
    if y > -600:
        return "Müeyyetzade Mah." if x < -930 else "Hacımimi Mah."
    if x > -870:
        return "Kılıçali Paşa Mah."
    if y > -700 and x > -1090:
        return "Bereketzade Mah."
    if x < -1100:
        return "Arap Camii Mah."
    if y > -790:
        return "Müeyyetzade Mah."
    return "Kemankeş Karamustafa Paşa Mah."


def in_area(p, area):
    poly = AREAS[area][2]
    x, y = p[0], p[1]
    inside = False
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


# Ground height of the land beyond the streets on the Karaköy side: inverse-distance blend of the street nodes'
# heights plus hill controls (Galata, Tünel / Şişhane, Cihangir, the slope above Fındıklı), 0 at the shore.
HILL = [(-1043, -667, 22.0), (-1000, -600, 24.0), (-1060, -540, 30.0), (-960, -480, 30.0), (-1150, -540, 24.0),
        (-1230, -620, 12.0), (-880, -420, 22.0), (-780, -430, 20.0), (-700, -470, 14.0), (-620, -440, 16.0),
        (-560, -380, 12.0), (-500, -320, 8.0), (-1100, -700, 12.0), (-1300, -560, 18.0), (-1080, -480, 34.0)]


def _shore_pts():
    pts = []
    for (ax, ay), (bx, by) in zip(COAST_TAIL, COAST_TAIL[1:]):
        n = max(1, int(math.hypot(bx - ax, by - ay) / 25))
        pts += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n, 0.0) for k in range(n)]
    return pts


_CTRL = None


def terrain_k(x, y):
    global _CTRL
    if _CTRL is None:
        _CTRL = [(XY[k][0], XY[k][1], Z[k]) for k in XY] + HILL + _shore_pts()
    num = den = 0.0
    for cx, cy, h in _CTRL:
        d2 = (x - cx) ** 2 + (y - cy) ** 2
        if d2 < 1.0:
            return h
        w = 1.0 / (d2 * d2 ** 0.5)   # power 3: local
        num += w * h
        den += w
    return num / den


# The Karaköy side of the dividing line D0 .. north-west (Beşiktaş's nodes all sit on the other side, so their
# terrain heights never change); karakoy_weight eases 0 -> 1 over KW metres past it.
_KP1, _KP2 = (-418.0, -330.0), (-600.0, -200.0)
KW = 120.0


def karakoy_weight(x, y):
    dx, dy = _KP2[0] - _KP1[0], _KP2[1] - _KP1[1]
    s = (dx * (y - _KP1[1]) - dy * (x - _KP1[0])) / math.hypot(dx, dy)
    return max(0.0, min(1.0, s / KW))


def merge(ns):
    """Append Karaköy to layout_besiktas's namespace (called at the end of layout_besiktas.py)."""
    bt = ns["terrain"]
    ns["NODES"].update({k: (x, y, Z[k]) for k, (x, y) in XY.items()})
    ns["Z"].update({k: Z[k] for k in FIXED})   # citygen's grade fit never moves these
    ns["EDGES"] += EDGES
    ns["TRAPS"] += TRAPS
    ns["PLACES"] += PLACES
    ns["SIGNS"] += SIGNS
    coast = ns["COAST"]
    ns["COAST"] = coast[:coast.index((-372, -336)) + 1] + COAST_TAIL
    ns["LAND_S"], ns["LAND_W"] = LAND_S, LAND_W
    ns["SEA_TAIL"] = SEA_TAIL
    ns["K_KEEP_OUT0"] = len(ns["KEEP_OUT"])
    ns["KEEP_OUT"] += KEEP_OUT
    ns["K_SQ0"] = len(ns["SQUARES"])
    ns["SQUARES"] += SQUARES
    ns["SPOTS"].update(SPOTS)
    ns["LANDMARKS"] = [lm for lm in ns["LANDMARKS"] if lm[0] != "works_kabatas"] + LANDMARKS
    ns["SEAMS"] = {k: v for k, v in ns["SEAMS"].items() if k != "kabatas"}
    ns["SEAMS"].update(SEAMS)
    ns["DISTRICT_POLYS"] = DISTRICT_POLYS
    ns["AREAS"] = AREAS
    ns["FILLER_CELLS"] = (-60, 20, -45, 18)   # citygen filler grid i, j ranges (pitch 25 m) covering both districts
    bm = ns["mahalle_at"]
    ns["mahalle_at"] = lambda p: mahalle_at(p) if karakoy_weight(p[0], p[1]) > 0 or in_area(p, "karakoy") else bm(p)

    def terrain(x, y):
        w = karakoy_weight(x, y)
        if w <= 0.0:
            return bt(x, y)
        tk = terrain_k(x, y)
        return tk if w >= 1.0 else bt(x, y) * (1 - w) + tk * w
    ns["terrain"] = terrain
    ns["in_karakoy"] = lambda p: in_area(p, "karakoy")
