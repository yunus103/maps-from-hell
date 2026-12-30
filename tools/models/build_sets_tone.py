"""Light to picture for the cutscene sets: numpy only, used by Blender (previews) and by build_sets.py (the texture)."""
import math

import numpy as np

SUN_YARD = (-0.955, -0.295, math.tan(math.radians(19)))  # towards the sun, Blender space


def lin(h):
    """sRGB hex to linear rgba."""
    c = [((h >> k) & 255) / 255 for k in (16, 8, 0)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)



def fbm(x, y, seed=0, octaves=6, rough=.55, period=256):
    """Value noise on numpy arrays, 0..1."""
    rng = np.random.default_rng(seed)
    t = rng.random((period, period)).astype(np.float32)
    out, amp, total = 0, 1.0, 0.0
    for k in range(octaves):
        xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = x - xi, y - yi
        fx, fy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
        a, b = t[yi % period, xi % period], t[yi % period, (xi + 1) % period]
        c, d = t[(yi + 1) % period, xi % period], t[(yi + 1) % period, (xi + 1) % period]
        out = out + amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)
        total += amp
        amp *= rough
        x, y = x * 2.03 + 17.1, y * 2.03 + 5.7
    return out / total


def tone(c, exposure=1.0, white=6.0, sat=1.08, lift=0.0, gamma=1.0):
    """Scene light to display sRGB 0..1: a filmic shoulder on the brightest channel mixed with one per channel, so warm light
    stays warm instead of turning yellow, and nothing reaches 1."""
    c = np.maximum(c * exposure, 0)

    def curve(x):
        return x * (1 + x / (white * white)) / (1 + x * .82) * 0.985

    peak = c.max(-1, keepdims=True) + 1e-6
    a, b = c / peak * curve(peak), curve(c)
    out = a * .45 + b * .55
    g = (out * (.2126, .7152, .0722)).sum(-1, keepdims=True)
    out = np.clip(g + (out - g) * sat + lift, 0, 1) ** gamma
    out = np.minimum(out, 1.0)
    return np.where(out <= .0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - .055)


def grade_yard(c, d=None):
    """d: (h, w, 3) texel positions for the haze that lies over the distance."""
    if d is not None:
        r = np.sqrt((d ** 2).sum(-1))
        k = (1 - np.exp(-np.maximum(r - 13, 0) / 62)) * np.exp(-np.maximum(d[..., 2], 0) / 60)
        a = np.maximum(np.hypot(d[..., 0], d[..., 1]), .1)
        side = ((d[..., 0] * SUN_YARD[0] + d[..., 1] * SUN_YARD[1]) / a * .5 + .5)[..., None]
        haze = np.array(lin(0xe7a593)[:3]) * (1 - side) + np.array(lin(0xffbe82)[:3]) * 1.15 * side
        k = np.clip(k, 0, .8)[..., None]
        c = c * (1 - k) + haze * k
    return tone(c, exposure=1.42, white=7.5, sat=1.12)


def grain(px, floor, amount, seed=11):
    """Puts back on the floor what denoising and the end of the texture's resolution take away: sand and pinholes, a texel or two
    wide. In the atlas' own grid, on the finished picture."""
    rng = np.random.default_rng(seed)
    n = rng.standard_normal(floor.shape).astype(np.float32)
    n = (n + np.roll(n, 1, 0) + np.roll(n, 1, 1) + np.roll(n, (1, 1), (0, 1))) / 2
    fine = rng.standard_normal(floor.shape).astype(np.float32)
    k = 1 + amount * (.6 * n + .5 * fine - .9 * (n < -2.1) + .5 * (n > 2.5))
    return np.where(floor[..., None], np.clip(px * k[..., None], 0, 1), px)


def grade_shop(c, d=None):
    return tone(c, exposure=2.35, white=9, sat=1.14)


# glTF extras of the nodes: where moving parts rest
NODES = {
    'shop': {'door': {'translation': [0, 0, 6.07]}},
    'yard': {'magnet': {'translation': [0, 5.0, 0]}, 'cable': {'translation': [0, 5.98, 0], 'scale': [1, 2.62, 1]}},
}
