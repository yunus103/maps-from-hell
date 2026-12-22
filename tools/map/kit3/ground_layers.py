"""python tools/map/kit3/ground_layers.py: public/map/ground_layers.webp, the city ground's texture layers
(src/world/groundLook.ts), 1024 px each, stacked: cobble (4 m), brick (2 m), slab (2 m), kerb (8 rows of 8 stones)."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'tools/map/pilot'))
from textures import S, Canvas, cobble as pilot_cobble, small, to_image, vary  # noqa: E402

N = 1024 * S


def cobble():
    a = np.clip(pilot_cobble(), 0, 1)
    lin = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4) ** 1.28   # deeper joints (pilotStreet.ts road)
    return np.where(lin <= .0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - .055)


def courses(c, nx, ny, cols, gap, jit, r, shift=.5, var=.03):
    g = c.g
    cum = np.cumsum([w for _, w in cols]) / sum(w for _, w in cols)
    bw, bh = N / nx, N / ny
    for q in range(ny):
        for p in range(nx):
            x, y = (p + (q % 2) * shift) * bw, q * bh
            j = lambda k=1.: g.normal(0, jit) * k
            pts = [(x + gap + j(), y + gap + j(.7)), (x + bw / 2, y + gap + j(.8)), (x + bw - gap + j(), y + gap + j(.7)),
                   (x + bw - gap + j(), y + bh - gap + j(.7)), (x + bw / 2, y + bh - gap + j(.8)), (x + gap + j(), y + bh - gap + j(.7))]
            col = vary(cols[int(np.searchsorted(cum, g.uniform()))][0], g, var, .016)
            clip = c.form(pts, col, r, .10, .20, soft=.9, e=4, eh=.38, el=.32)
            c.wash(4, bw * .9, bh * .36, 0, .12, .032, .014, .5, clip, (x, y, x + bw, y + bh))


def brick():
    c = Canvas(N, N, (.655, .455, .42), True, 'ground-brick')
    courses(c, 8, 16, [((.835, .610, .525), 44), ((.810, .575, .500), 26), ((.855, .680, .580), 13), ((.770, .580, .555), 12),
                       ((.795, .625, .560), 12)], 6, 3.4, 12)
    c.wash(120, 480, 100, 0, .25, .025, .02, .28, soft=.9)
    return small(c.a)


def slab():
    c = Canvas(N, N, (.60, .545, .55), True, 'ground-slab')
    courses(c, 4, 6, [((.815, .765, .715), 40), ((.785, .745, .735), 26), ((.845, .790, .715), 18), ((.755, .720, .730), 16)],
            6, 3, 14, var=.024)
    c.wash(90, 620, 150, 0, .4, .02, .02, .25, soft=.9)
    return small(c.a)


def kerb():
    """Unwrapped stones: per 128 px row the top (inner edge first), the worn edge, then the face down to the gutter."""
    c = Canvas(N, N, (.40, .35, .385), True, 'ground-kerb')
    g = c.g
    base = np.array((.745, .705, .715))
    for q in range(8):
        for p in range(8):
            x0, y0, w, h = p * 128 * S, q * 128 * S, 128 * S, 128 * S
            a, b = x0 + 5 + g.normal(0, 1), x0 + w - 5 + g.normal(0, 1)
            col = vary(base * (.62 + .38 * np.array(((.80, .75, .72), (.70, .675, .735), (.77, .72, .67))[g.integers(3)]) / base), g, .06, .012)
            top = [(a, y0 - 4), (b, y0 - 4), (b, y0 + 70 * S), (a, y0 + 70 * S)]
            clip = c.form(top, col * 1.03, 8, .10, .16, soft=.8)
            c.wash(5, w * .8, h * .22, 0, .15, .04, .012, .5, clip, (x0, y0, x0 + w, y0 + 70 * S))
            face = [(a, y0 + 70 * S), (b, y0 + 70 * S), (b, y0 + h + 4), (a, y0 + h + 4)]
            clip = c.form(face, col * .80, 6, .06, .14, soft=.8, grad=.34, gang=90)
            c.wash(4, w * .8, h * .16, 0, .15, .035, .012, .45, clip, (x0, y0 + 70 * S, x0 + w, y0 + h))
            c.line([(a + 8, y0 + 68 * S), (x0 + w / 2, y0 + 68.6 * S), (b - 8, y0 + 68 * S)], [9, 14, 9], np.minimum(col * 1.22, 1), .85)
    return small(c.a)



LAYERS = ('cobble', 'brick', 'slab', 'kerb')


def run(name): return globals()[name]()


if __name__ == '__main__':
    with ProcessPoolExecutor(4) as pool:
        layers = [to_image(a.astype('f4')) for a in pool.map(run, LAYERS)]
    out = Image.new('RGB', (1024, 4096))
    for i, im in enumerate(layers):
        out.paste(im, (0, i * 1024))
    path = REPO / 'public/map/ground_layers.webp'
    out.save(path, quality=88, method=6)
    print(path, path.stat().st_size // 1024, 'KB')
