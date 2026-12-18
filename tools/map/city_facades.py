"""Upper storeys for the shared street kit. Coordinates follow kit_modules (metres, Z up)."""
import re

from kit_lib import F0, Fr
from kit_modules import (D, FH, GF, WX, WXC, glass, hsh, lit_glass, plain,
                         railing, reveal, wall_holes)
from street_detail import garden_window, vine


def _course(g, frame, left, right, z, height, depth, material):
    """Projected masonry with a chamfer on the two long front edges."""
    bevel = min(height * .26, depth * .42, .045)
    profile = [(0, z), (depth-bevel, z), (depth, z+bevel),
               (depth, z+height-bevel), (depth-bevel, z+height), (0, z+height)]
    a, b = [[frame.p(x, h, d) for d, h in profile] for x in (left, right)]
    for i in range(5):
        g.face([a[i], b[i], b[i+1], a[i+1]], material)
    g.face(a, material, tuple(-frame.u))
    g.face(b, material, tuple(frame.u))


def _return(g, frame, length, floors, wall, seed):
    # The block layout exposes some party walls at stair streets. Small,
    # flush, painted windows keep these readable without deep side details.
    plain(g, frame, 0, length, GF, GF + floors*FH, wall, .89)
    for j in range(floors):
        low = GF + j*FH + 1.08
        for x in (length*.25, length*.68):
            for width, margin, depth, sw in (
                (.51, .095, .022, 'chalk'),
                (.42, 0, .037, lit_glass(seed, x, j)),
                (.024, 0, .052, 'wood_dark'),
            ):
                glass(g, frame, x-width, x+width, low-margin, low+1.39+margin, depth, sw)
            g.fbox(frame, x-.58, x+.58, low-.12, low-.04, 0, .15, 'ashlar',
                   skip=('back', 'left', 'right'))


def _window(g, frame, bounds, wall, wood, style, seed, planter):
    left, right, z, top = bounds
    x = (left+right)*.5
    trim = wood if style == 'timber' else 'chalk'
    reveal(g, frame, left, right, z, top, .275, wall)
    glass(g, frame, left, right, z, top, -.275, lit_glass(seed))
    # Recess the sash. Omit the end caps where the rail meets the surround.
    for a in (left, right-.058, x-.029):
        g.fbox(frame, a, a+.058, z, top, -.27, -.186, wood,
               skip=('top', 'bottom', 'back'))
    for h in (z, z+(top-z)*.708, top-.06):
        g.fbox(frame, left, right, h, h+.058, -.185, -.147, wood,
               skip=('left', 'right', 'back'))
    for a in (left-.12, right):
        g.fbox(frame, a, a+.12, z, top, 0, .103, trim,
               skip=('bottom', 'top', 'back'))
    g.fbox(frame, left-.12, right+.12, top, top+.115, 0, .103, trim,
           skip=('back',))
    _course(g, frame, left-.18, right+.18, z-.132, .132, .247, trim)

    if style == 'shutters':
        # Slots on the wider grids allow a pair of projecting louvres.
        louvre = 'shutter_green' if seed % 4 else 'shutter_wood'
        closed = seed % 7 == 2
        spans = ((left, x-.01), (x+.01, right)) if closed else (
            (left-.47, left-.135), (right+.135, right+.47))
        for a, b in spans:
            g.fbox(frame, a, b, z+.035, top-.015, 0, .087, louvre,
                   skip=('back', 'bottom'))
            for h in (z+.145, top-.21):
                glass(g, frame, a, b, h, h+.066, .103, wood)
    elif style == 'stone':
        _course(g, frame, left-.22, right+.22, top+.115, .105, .224, 'chalk')
        g.fbox(frame, x-.102, x+.102, top-.055, top+.142, .105, .178,
               'ashlar', skip=('back', 'top'))
    elif style == 'timber':
        # Shallow timber hoods with paired supporting knees.
        _course(g, frame, left-.18, right+.18, top+.115, .105, .345, wood)
        for a in (left-.055, right+.055):
            g.beam(frame.p(a, top-.14, .1), frame.p(a, top+.12, .292),
                   .058, .06, wood)
    if planter:
        garden_window(g, x, z+.025, seed)
    elif style == 'french' or (style == 'stone' and seed % 4 == 1):
        railing(g, frame, left-.098, right+.098, z, .018, .354,
                h=.79 if style == 'french' else .59, step=.175)


def _front(g, frame, length, xs, floors, wall, wood, style, seed):
    narrow = len(xs) >= 2 and xs[1]-xs[0] < 2.25
    half = .478 if narrow else (.749 if len(xs) == 1 else .625)
    bottom = .32 if style == 'french' else .77
    top = GF + floors * FH
    holes = []
    for j in range(floors):
        z = GF + j*FH
        for x in xs:
            holes.append((x-half, x+half, z+bottom, z+2.515))
    wall_holes(g, frame, 0, length, GF, top, holes, wall)
    # Reserve a single flower box on selected walls and leave breathing room
    # for the independently placed balconies, shop signs and hanging pots.
    box = -1
    if frame is F0 and style != 'french' and seed % 5 in (0, 2):
        box = (seed // 5) % len(holes)
    for j, bounds in enumerate(holes):
        _window(g, frame, bounds, wall, wood, style, hsh(seed,j), j == box)

    _course(g, frame, 0, length, GF-.076, .18, .188, 'chalk')
    if style in ('stone', 'french'):
        for j in range(1, floors):
            z = GF + j*FH
            g.fbox(frame, 0, length, z-.061, z+.052, 0, .082, 'chalk',
                   skip=('left','right','back'))
    if style == 'stone':
        for j in range(floors*4):
            z = GF+.13+j*FH/4
            width = .24 if j%2 or narrow else .39
            for a in (0, length-width):
                g.fbox(frame, a, a+width, z, z+.706, 0, .08, 'chalk',
                       skip=('back','top','bottom'))
    elif style == 'timber':
        for a in (.06, length-.19):
            g.fbox(frame, a, a+.13, GF+.104, top-.22, 0, .075, wood,
                   skip=('back','top','bottom'))
    if style in ('shutters', 'timber'):
        _course(g, frame, -.045, length+.045, top-.215, .16, .395, wood)
        _course(g, frame, -.068, length+.068, top-.055, .098, .464, 'roof')
    else:
        _course(g, frame, 0, length, top-.271, .119, .129, 'ashlar')
        _course(g, frame, -.055, length+.055, top-.152, .169, .336, 'chalk')


def facade(name, g, wall, wood):
    """Populate a fresh House. Keep the footprint and facade sockets unchanged."""
    kind, w, n, colour, var = re.fullmatch(
        r'K_(facade|corner)_w(\d+)_f(\d+)_([a-z]+)(?:_([abcd]))?', name).groups()
    width, floors = int(w), int(n)
    seed = hsh('bosporus', name)
    # Keep the four variants visually distinct even at identical paint colours.
    families = {
        'a': 'stone' if colour in ('mustard', 'cream', 'sky') else 'classic',
        'b': 'shutters',
        'c': 'french' if colour in ('coral', 'pink', 'lilac', 'mint') else 'classic',
        'd': 'timber',
    }
    style = families[var or 'a']
    xs = (WXC if var == 'c' else WX)[width]
    _front(g, F0, width, xs, floors, wall, wood, style, seed)
    side = Fr((0, D, 0), (0, -1, 0))
    if kind == 'corner':
        _front(g, side, D, [D-6.9, D-4.2, D-1.5], floors, wall, wood, style, seed+1)
    else:
        _return(g, side, D, floors, wall, seed)
    _return(g, Fr((width, 0, 0), (0, 1, 0)), D, floors, wall, seed+1)
    _return(g, Fr((width, D, 0), (-1, 0, 0)), width, floors, wall, seed+2)
    top = GF + floors * FH
    g.face([(0,0,top), (width,0,top), (width,D,top), (0,D,top)], 'stone', (0,0,1))
    if seed % 8 == 1 and var != 'c' and style not in ('shutters','stone'):
        vine(g, .355, GF+FH*(floors-1), seed, 2.68)
    if seed % 3 == 1:
        g.cyl(width-.164, -.16, GF, top-.17, .053, 6, 'steel')
