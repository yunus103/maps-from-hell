# Atlas slot 4 layout (galata group), mirrored from make_atlas.py RECTS: pixel rects inside the 512 px slot, y from the
# slot's top. uv(name) gives the quad UVs (bl, br, tr, tl) for lm_lib's M_lm atlas.
import lm_lib

SLOT = 4
RECTS = {
    "inscr": (4, 4, 200, 108), "frieze": (4, 118, 200, 26), "rail": (212, 4, 128, 80), "stele": (412, 4, 96, 140),
    "kam_rail": (212, 90, 128, 54), "blade0": (346, 4, 29, 140), "blade1": (379, 4, 29, 140),
    "sign0": (4, 150, 248, 38), "sign1": (260, 150, 248, 38), "sign2": (4, 194, 248, 38), "sign3": (260, 194, 248, 38),
    "sign4": (4, 238, 248, 38), "sign5": (260, 238, 248, 38), "sign6": (4, 282, 248, 38), "sign7": (260, 282, 248, 38),
    "sign8": (4, 326, 248, 38), "plate": (260, 326, 84, 38), "goods": (4, 370, 76, 38), "kam_plaque": (84, 370, 40, 25), "bufe": (130, 370, 122, 38), "sign11": (260, 370, 248, 38),
    "disp0": (4, 414, 164, 94), "disp1": (174, 414, 164, 94), "disp2": (344, 414, 164, 94),
}
SIGN = {"galata_muzik": 0, "saz_evi": 1, "gitar": 2, "davul": 3, "ney": 4, "plak": 5, "kahve": 6, "hediyelik": 7,
        "yuksek_plate": 8, "akustik": 11}


def uv(name, inset=0.6, sub=None):
    """UVs (bl, br, tr, tl) of a rect, pulled in by `inset` px so mip bleed stays inside the picture. sub = (u0, v0,
    u1, v1) fractions of the rect (v from the bottom) for a part of it."""
    x, y, w, h = RECTS[name]
    x0, y0, x1, y1 = x + inset, y + inset, x + w - inset, y + h - inset
    if sub:
        u0, v0, u1, v1 = sub
        x0, x1 = x + inset + (w - 2 * inset) * u0, x + inset + (w - 2 * inset) * u1
        y0, y1 = y + inset + (h - 2 * inset) * (1 - v1), y + inset + (h - 2 * inset) * (1 - v0)
    return [lm_lib.lm_uv(SLOT, x0, y1), lm_lib.lm_uv(SLOT, x1, y1), lm_lib.lm_uv(SLOT, x1, y0), lm_lib.lm_uv(SLOT, x0, y0)]


def sign_uv(key):
    return uv(f"sign{SIGN[key]}")
