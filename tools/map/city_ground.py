"""Shared street-level kit. The footprint and all openings come from the original lot."""
import re

from kit_lib import SW, F0, word_rect
from kit_modules import GROUND_LAYOUT, SHOPS, ground, shop, hsh, hang_sign, glass
from kit_modules2 import ground2, LAY2
from luleci import append, storefront
from street_detail import lantern, stone_arch, vine, garden_window, TRADES


# Keep the body of a closed shutter (and its printed posters) visible. Selected
# closed bays instead reuse the open-bay mesh, only if it has no awning.
def _shopfront(g, name, lo, hi, opened, wood):
    seed = hsh('strait', name)
    trade = hsh('stall', name) % 7
    if opened and trade < 3:
        word, icon = ('ÇİÇEKÇİ', 'flower') if trade == 0 else ('BAKKAL', 'apple')
    else:
        word, icon = TRADES[(seed // 7) % len(TRADES)]
        if word == 'BAKKAL':
            icon = 'apple'
    mid = (lo + hi) / 2
    width = min(hi - lo - .18, 4.6)
    g.sign((mid, -.119, 2.935), (1, 0, 0), width, width / 10.67, word_rect(word))
    # Fascia edge and carved jambs stop short of both neighbouring doors.
    g.mould(lo - .11, hi + .11, 3.22, 3.33, .188, 'honey')
    for x in (lo - .066, hi + .066):
        g.mould(x - .069, x + .069, -.14, 2.65, .135, wood)
    if seed % 3:
        hang_sign(g, F0, lo + .03, 3.56, icon, arm=1.09, tilt=3 if seed % 2 else -4)
    if not opened:
        return
    end = hi - 1.03  # width of original shop door and mullion
    g.mould(lo, end, .42, .545, .207, wood)
    g.box(lo, end, -.084, .07, 2.09, 2.15, wood, skip=('back',))
    if word not in ('ÇİÇEKÇİ', 'BAKKAL'):
        return
    # Displays sit on the sill rather than the pavement (which slopes).
    n = min(5, int((end - lo) / .36))
    for i in range(n):
        x = lo + (i + .5) * (end - lo) / n
        if word == 'ÇİÇEKÇİ':
            g.cyl(x, -.09, .545, .78, .083, 6, 'pot', r1=.137)
            g.sphere((x, -.09, .862), .153, 5, 2, 'plant', sz=1.24)
            for j in (-1, 1):
                g.sphere((x + .065*j, -.165, .949 + .045*j), .075, 5, 2,
                         ('flower_yel', 'flower_red', 'flower_pink')[i % 3])
        else:
            g.box(x - .161, x + .161, -.187, .028, .545, .682, 'honey', skip=('back', 'bottom'))
            for j in (-1, 1):
                g.sphere((x + .078*j, -.082, .707), .084, 5, 2,
                         ('orange', 'green', 'red')[i % 3])


def _entrance(g, x, wood, seed):
    # Inset paired panels within the original 25 cm recess.
    for dx in (-.24, .24):
        for low, high in ((.34, 1.03), (1.25, 1.98)):
            g.box(x + dx - .2, x + dx + .2, .181, .226, low, high, wood, skip=('back',))
        g.box(x + dx - .018, x + dx + .018, .188, .246, 2.21, 2.65, wood, skip=('back',))
    g.box(x - .022, x + .022, .168, .25, .16, 2.15, wood, skip=('back',))
    g.box(x + .323, x + .378, .126, .192, .977, 1.244, 'brass', skip=('back',))
    if seed < 2:
        stone_arch(g, x)
    elif seed < 5:
        lantern(g, x, 2.94)
    elif seed < 7:
        g.mould(x - .81, x + .81, 2.76, 2.9, .213, 'chalk')
        g.mould(x - .74, x + .74, 2.9, 2.98, .138, 'ashlar')


def _carriage(g, lo, hi, wood):
    span = (hi - lo) / 2
    for i in range(2):
        x = lo + span*i
        g.mould(x + .012, x + span - .012, .03, 2.49, .05, wood)
        for j in range(3):
            a = x + .082 + j*(span - .164)/3
            b = a + (span - .164)/3 - .034
            g.box(a, b, -.076, -.047, .18, 1.74, 'olive', skip=('back',))
            glass(g, F0, a, b, 1.87, 2.37, .063, 'glass')
        g.box(x + .05, x + span - .05, -.11, -.042, 1.76, 1.84, wood, skip=('back',))
        g.sphere((x + (.146 if i else span - .146), -.106, 1.04), .047, 6, 3, 'yellow')
    g.mould(lo - .15, hi + .15, 2.55, 2.715, .17, 'chalk')


def _named_shop(g, name, wood):
    # Keep the game's own destination boards and the shop's existing lettering.
    tag = name.split('_', 3)[-1].removesuffix('_n')
    spec = SHOPS[tag]
    w = spec['w']
    cafe = tag in ('cayocagi', 'lokanta')
    # The layout supplies its own tables and seats for these two fronts.
    # The six-metre çay ocağı keeps its single built-in group.
    base = shop(tag, name=tag, named=name.endswith('_n'), canvas=not cafe,
                furnish=tag not in ('lokanta', 'tea'))
    append(g, base, replace={SW['wood_mid'][0]: wood, SW['wood_dark'][0]: 'deep'})
    for x in (.161, w - .158):
        g.mould(x - .101, x + .101, -.12, 2.73, .155, wood)
    if cafe:
        # A clerestory and chamfered sill, leaving the tea tables unobstructed.
        panes = round((w - 2.1) / 1.3)
        for i in range(panes + 1):
            x = .4 + i*(w - 2.1)/panes
            g.box(x - .042, x + .042, -.107, .15, .5, 2.6, wood, skip=('back',))
        g.box(.35, w - 1.65, -.124, .14, 2.09, 2.16, wood, skip=('back',))
        g.mould(.33, w - 1.63, .49, .57, .191, wood)
    if cafe or tag == 'tea':
        # A loose stool is centred 1.40 m out, the rightmost at x=6.40.
        # Keep all three feet on the landing even where the pavement falls.
        end = w - (1.33 if tag == 'lokanta' else 1.62)
        g.mould(.17, end, -1.2, -.075, 1.58, 'ashlar')
        g.mould(.13, end + .035, -.115, .006, 1.63, 'chalk')
        for i in range(1, round(end)):
            g.box(i-.014, i+.014, -1.585, -1.56, -1.02, -.115, 'stone',
                  skip=('back', 'bottom', 'top'))
        for j in range(2):
            g.mould(end + .06, w - .22, -1.12, -.22 + j*.21, 1.13 - j*.48, 'ashlar')
    elif not spec['awning'] and spec['out'] != 'pole':
        lantern(g, w - .17, 2.36)
    g.ground_shadow(w*.5, -.03, w*.66, 1.03, strength=.53)


def ground_floor(name, g, wall, wood):
    if name.startswith('K_shop_'):
        _named_shop(g, name, wood)
        return
    m = re.fullmatch(r'K_ground_(corner_)?w(\d+)_([a-z]+)(?:_([bcdef]))?', name)
    corner, width, colour, variant = m.groups()
    w = int(width)
    # Replace an existing canvas bay with the florist. Build over the blank
    # shutter backing so the display has a single awning and one sign.
    florist = name == 'K_ground_w8_turquoise_e'
    if florist:
        variant = 'f'
    if variant == 'f' and not hsh(name, 'aw') % 2 and not hsh(name, 'reopen') % 2:
        variant = 'e'
    if variant in LAY2:
        layout = LAY2[variant][w]
        base = ground2(w, colour, variant, name)
    else:
        layout = GROUND_LAYOUT[w]
        key = f"g{'c' if corner else ''}{w}{colour}{variant or ''}"
        base = ground(w, colour, corner=bool(corner), name=key, var=variant or 'a')
    append(g, base, replace={SW[colour][0]: wall, SW['wood_mid'][0]: wood, SW['stone'][0]: 'ashlar'})
    x = next(it[1] for it in layout if it[0] == 'door')
    entrance = hsh(name, 'entry') % 10
    _entrance(g, x, wood, entrance if variant not in ('c', 'e', 'f') else 3)
    if florist:
        storefront(g, w, 'walnut')
    elif variant in ('e', 'f'):
        _, lo, hi = layout[0]
        _shopfront(g, name, lo, hi, variant == 'e', wood)
    elif variant == 'c':
        if hsh(name, 'garage') % 3:
            _, lo, hi = next(it for it in layout if it[0] == 'garage')
            _carriage(g, lo, hi, wood)
    else:
        seed = hsh('strait', name)
        if seed % 4 == 0 and variant != 'd':
            garden_window(g, next(a for k, a in layout if k == 'win'), 1.075, seed)
        elif seed % 5 == 1:
            vine(g, w - .45, 3.39, seed, 2.16)
        if entrance < 5 and variant != 'd':
            g.mould(x - .84, x + .84, -.37, .046, .552, 'ashlar')
    g.ground_shadow(w*.5, -.03, w*.69, .81, strength=.47)
