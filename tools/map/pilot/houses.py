"""The 25 houses of the pilot street: data (SPECS), what the props need (front_items), parts, assembly (build).

A house is a list of storeys ST(height, y, *items); y is the wall plane of that storey (negative = juts over the
pavement on corbels). Items are placed by x along the frontage. Every part (window, door, cumba, balcony, shopfront,
steps, roof, ...) is a free function of plain numbers that draws in the current frame of a core.G, so the same parts
work on side walls, corner facades and later as kit modules.
"""
import math
import random
from contextlib import contextmanager

from core import CELLS, G, add, cross, dot, mix, norm, srgb, sub

RISE, TREAD = .16, .29
GREY, DARK = 0xB2B3A8, 0x6E675A                  # what party walls are greyed with; shade of trims and plinths. Neither leans to red:
SAND = 0xEADFC8, 0xD9CBB0                        # the evening light and the brick pavement add plenty of that
SAGE = mix(mix('olive', 'turquoise', .3), 'cream', .25)
SKY = mix('sky', 'turquoise', .12)
JOIN = 'metal'            # atlas cell of all joinery: soft vertical brush strokes ('wood' has painted board joints)
SURROUND = .105         # width of a window surround
BULGE, FLAT = .27, .10  # how far grille bars stand before the wall plane


# ---- spec vocabulary -------------------------------------------------------------------------------------------------
def ST(h, y, *items, **o): return dict(h=h, y=y, items=items, **o)   # terrace=1: set back behind an open terrace;
                                                                         # jw l|r: a narrow window in that return of a jut


def W(x, w=.92, h=1.7, sill=.74, **o):
    """Window, sill above the storey floor. o: grille flat|bulge, shut colour, arch, french, pane sash|pair|triple,
    hood, sur 0 = no surround, blind = walled up, room: the glass cell behind it (2 and 3 only by hand: they show)."""
    return dict(t='w', x=x, w=w, h=h, sill=sill, o=o)


def D(x, z, w=1.0, h=2.25, **o):
    """House door, threshold at z. o: door cell, col, step front|left|right (flight direction), rail wall|edge, double."""
    return dict(t='d', x=x, w=w, h=h, z=z, o=o)


def S(x0, x1, z, top, fascia, **o):
    """Shopfront. o: col, door l|m|r, goods panes, bw width of the name board, awn height of the props' awning at the wall:
    the board then sits just above it and `top` follows."""
    return dict(t='s', x0=x0, x1=x1, z0=z, z1=top, fascia=fascia, o=o)


def V(x0, x1, z, top, **o): return dict(t='v', x0=x0, x1=x1, z0=z, z1=top, o=o)                            # roller shutter
def C(x0, x1, proj=.92, **o):
    """Timber cumba. o: wood, cant, low / up: how far it reaches below / above its storey, br height of the brackets."""
    return dict(t='c', x0=x0, x1=x1, proj=proj, o=o)


def B(x0, x1, proj=.85, **o): return dict(t='b', x0=x0, x1=x1, proj=proj, o=o)                             # balcony
def Y(x0, x1, proj, *items, **o): return dict(t='y', x0=x0, x1=x1, proj=proj, items=items, o=o)            # plaster bay


def F(x, w=.9, h=2.15, **o): return W(x, w, h, .04, french=1, **o)


# Besides storeys a spec may hold: tip / side: the other facades of a corner house, l / r: items of an open end
# by depth from the building line, fl_ground / fr_ground: steps of the ground beside it if it is not the pavement,
# fl / fr: what the left / right flank shows above lower neighbours, by depth u from the building line:
#   ('peel', u, z, w, h) fallen plaster round (u, z), only at the foot of a wall, ('blot', u, z, w, h, strength) washed-out
#   (< 0) or fresher, darker paint, ('lean', u, z_eave, w, out) lean-to roof over a side door, ('stain', u, z_top, w, length, strength), ('win', u, z_sill, w, h),
#   ('flue', u, z0, z1), ('ac', u, z), ('pipe', u) rainwater pipe, ('ad', u, z, w, h, motif) painted advert
SPECS = {
    'L0': dict(col='coral', roof='flat', pipes=[5.84],
        extras=[('cable', [(.17, 12.1), (.21, 11.2), (.16, 10.1), (.2, 8.2), (.15, 7.3), (.19, 6.5), (.16, 5.4), (.22, 4.3), (.17, 3.5), (.32, 2.6), (.29, 1.4), (.31, .1)])],
        tip_extras=[('cable', [(0, 5.75), (.12, 5.72), (.17, 5.6), (.14, 4.6), (.16, 3.9), (.13, 3.0), (.2, 2.84), (1.24, 2.8)]), ('box', .15, 4.1)],
        side_extras=[('cable', [(3.4, 5.9), (5.9, 5.85), (6.1, 5.76), (8.32, 5.76)])], st=[
        ST(3.3, 0, D(1.3, .2, h=2.3, door=3, cheek=1, steps='trim_shade'), W(2.62, .62, .5, -.1, vent=1), W(3.6, .95, 1.5, .95, grille='flat'),
           W(5.05, .8, 1.4, 1.05, grille='bulge')),
        ST(3.05, 0, W(.8, .82, 1.6, .8, room=2), C(1.6, 3.32, .945, up=.2), C(3.88, 5.54, .87, low=.1, up=.2)),
        ST(3.0, 0, W(.85, .88), W(3.2, .88), W(4.6, .88)),
        ST(3.0, 0, W(.85, .95, 1.6), W(3.9, 1.5, 1.6, pane='triple'))],
        tip=[[W(.865, .9, 1.5, .95, grille='flat')], [W(.865, .9, 1.6, .8)], [W(.865, .9)], [W(.865, .9, 1.6)]],
        side=[[D(2.0, -.35, door=2), W(4.3, .95, 1.5, .9, grille='flat'), W(6.7, .95, 1.5, .95, grille='flat')],
              [W(1.5, 1.0), W(5.2, 1.0), W(6.75, 1.0)], [W(1.5, 1.0), W(5.95, 1.5, pane='triple')], [W(1.5, 1.0), W(5.2, 1.0), W(6.75, 1.0)]],
        fr=[('blot', 1.7, 11.5, 2.4, 1.7, .1), ('blot', 4.4, 9.7, 1.7, 1.4, -.1), ('win', 3.2, 10.5, .62, .95), ('flue', 5.3, 9.4, 13.7), ('stain', 1.7, 12.9, .5, 2.6, .3)]),
    'L1': dict(col='mustard', roof='flat', pipes=[3.82], st=[
        ST(3.15, .15, W(.72, .66, 1.45, .9), W(1.72, .66, 1.45, .9), D(3.02, .0, .95, 2.45, door=1, steps='terracotta', deep=.45)),
        ST(3.0, .15, C(.95, 2.92, 1.09, cant=.24, wood='wood_mid')),
        ST(2.9, .15, W(.78, .66, 1.65, .7), W(1.97, .66, 1.65, .7), W(3.16, .66, 1.65, .7))],
        fr=[('blot', 1.2, 8.3, 1.8, 1.4, -.13), ('win', 2.6, 8.2, .55, .8), ('stain', 1.2, 9.5, .45, 2.4, .3), ('stain', 3.4, 9.5, .5, 2.0, .24)]),
    'L2': dict(col=mix('cream', 'yellow', .5), roof='tile', pipes=[4.0], st=[
        ST(3.35, .3, D(.85, .02, .95, 2.2, door=2, col='teal'), W(2.75, 1.5, 1.35, 1.0, pane='triple', grille='bulge')),
        ST(2.85, .3, W(.72, .7), B(1.42, 3.95, 1.05), F(2.1), W(3.3, .75, 1.45, .75))]),
    'L3': dict(col='turquoise', roof='flat', pipes=[7.85], st=[
        ST(3.25, 0, S(.3, 3.45, -.12, 3.0, 0, col='teal', door='l', goods=(0, 1)), D(4.2, -.2, .95, door=3), S(4.95, 7.7, -.62, 0, 5, col='wood_warm', goods=(1, 0), door='r', awn=2.42)),
        ST(3.0, -.6, W(1.0, .82), W(2.1, .82, room=3), W(3.95, .82), W(5.8, .82), W(6.95, .82), jw='l'),
        ST(2.85, .6, F(1.9), W(3.9, .85, 1.45), F(6.0), terrace=1)],
        fl=[('blot', 1.75, 8.75, 2.0, 1.4, .1), ('flue', 2.9, 8.2, 10.6), ('stain', 1.6, 9.6, .5, 2.4, .32), ('blot', .5, 7.0, 1.4, 1.2, -.1), ('stain', 5.2, 9.6, .7, 1.6, .25)]),
    'L4': dict(col='peach', roof='tile', st=[
        ST(3.4, .1, W(1.05, .95, 1.5, .9, grille='bulge'), D(3.0, .05, 1.35, 2.4, hood=1, door=1, double=1, tr=1, col='green'), W(4.95, .95, 1.5, .8, grille='bulge')),
        ST(3.05, -.25, W(1.0, .82, 1.6, .75, hood=1), B(2.1, 3.9, .72), F(3.0, 1.15, 2.2), W(5.0, .82, 1.6, .75, hood=1)),
        ST(2.85, .9, W(1.2, .85, 1.45, .75), F(3.0), W(4.8, .85, 1.45, .75), terrace=1),
        ST(2.5, .9, W(1.3, .9, 1.3, .7), W(4.3, 1.5, 1.3, .7, pane='triple'))],
        fl=[('blot', 2.3, 11.3, 1.8, 1.2, -.13), ('flue', 3.3, 10.8, 14.3), ('stain', 2.0, 11.9, .5, 1.4, .3)],
        fr=[('blot', 1.9, 10.6, 1.8, 1.5, .1), ('win', 3.4, 10.7, .55, .8), ('stain', 1.9, 11.9, .5, 2.6, .3)]),
    'L5': dict(col=mix('cream', 'yellow', .12), roof='tile', plinth=.5, pipes=[5.86], st=[
        ST(3.2, 0, W(1.08, .9, 1.45, 1.0, grille='bulge'), D(3.0, .08, 1.05, door=0, tr=1), W(4.92, .9, 1.45, 1.0, grille='bulge')),
        ST(3.05, 0, W(.97, .74, 1.6, .75, shut='green', room=2), C(2.08, 3.92, .945), W(5.03, .74, 1.6, .75, shut='green')),
        ST(2.95, 0, W(.97, .74, shut='green'), W(3.0), W(5.03, .74, shut='green'))],
        fr=[('blot', 1.5, 7.9, 2.1, 1.7, -.1), ('win', 3.3, 7.3, .6, .9), ('ac', 2.6, 6.4), ('stain', 1.4, 9.2, .5, 2.8, .3), ('blot', 4.7, 9.0, 1.7, 1.4, -.13)]),
    'L6': dict(col=SAGE, roof='gable', extras=[('meter', 1.86, 1.75)], pipes=[4.52], st=[
        ST(3.5, .3, W(.95, .85, 1.45, 1.2, grille='flat'), D(3.4, .5, h=2.35, door=3, step='left', rail='edge')),
        ST(3.0, -.2, W(1.2, .78, 1.75, .7, arch=1), W(2.22, .78, 1.75, .7, arch=1), W(3.72, .78, 1.6, .75))]),
    'L7': dict(col=mix('mustard', 'ochre', .2), roof='flat', plinth=.42, pipes=[3.5, 8.6], st=[
        ST(3.75, 0, D(.95, .02, h=2.4, door=0, hood=1), W(2.5, .95, 1.55, 1.0, grille='flat'), S(3.9, 8.35, -.5, 0, 12, col='green', door='m', awn=2.72, bw=2.9)),
        ST(3.0, 0, C(.85, 2.65, .945), W(4.25), C(5.78, 7.68, .945, low=-.2, up=.2, wood='wood_mid', br=.3)),
        ST(2.9, 0, W(1.3, 1.0), B(3.55, 4.95, .55), F(4.25), W(6.75, 1.5, pane='triple')),
        ST(2.55, 1.5, W(2.0, 1.5, 1.3, .75, pane='triple'), F(4.6), W(7.1, .9, 1.3, .75), terrace=1)],
        fl=[('blot', 1.1, 8.7, 1.8, 1.5, .1), ('win', 2.7, 8.3, .6, .9), ('blot', 3.0, 11.6, 1.8, 1.4, -.1), ('flue', 4.3, 7.6, 13.6), ('stain', 1.0, 9.6, .5, 2.2, .3), ('stain', 3.0, 12.7, .6, 2.0, .3)],
        fr=[('blot', 1.3, 8.3, 2.2, 1.9, -.13), ('win', 3.0, 8.4, .6, .9), ('ac', 1.0, 6.5), ('blot', 2.8, 11.5, 2.0, 1.4, .1), ('stain', 1.2, 9.6, .5, 2.6, .3), ('stain', 4.6, 12.7, .7, 3.0, .28)]),
    'L8': dict(col=SKY, roof='tile', st=[
        ST(3.3, .3, W(1.4, 1.5, 1.4, .95, pane='triple', grille='flat'), D(3.7, .0, door=1, col='blue')),
        ST(3.0, -.55, W(1.0, .85, 1.6, .75, hood=1), W(3.25, 1.5, 1.6, .75, pane='triple', hood=1), jw='l')]),
    'L9': dict(col=mix('coral', 'peach', .25), roof='flat', pil=1, pipes=[.13, 7.9], st=[
        ST(3.6, 0, S(.35, 3.4, -.12, 2.88, 3, col='wood_warm', goods=(0, 1), door='r'), D(4.0, -.1, .9, h=2.4, door=2), S(4.6, 7.65, -.6, 0, 4, col='blue', door='l', awn=2.55)),
        ST(3.0, -.4, W(1.1, .95), B(2.1, 4.85, .65), F(2.8), F(4.15), W(6.55, 1.5, pane='triple')),
        ST(2.9, -.4, C(.6, 2.5, .545), W(3.85, .95), W(6.5, 1.5, pane='triple')),
        ST(2.8, -.4, W(1.55, .95, 1.5), W(3.85, .95, 1.5, blind=1), W(6.5, .95, 1.5))],
        fl=[('blot', 1.4, 9.4, 2.2, 1.7, -.1), ('win', 3.1, 10.4, .62, .95), ('ac', 1.7, 7.9), ('flue', 4.6, 8.8, 13.6), ('blot', 2.4, 12.0, 1.8, 1.2, -.13), ('stain', 1.6, 12.8, .5, 3.4, .32), ('stain', 5.6, 12.8, .8, 2.4, .25)],
        fr=[('ad', 2.55, 10.3, 2.6, 2.1, 'bottle'), ('blot', 1.0, 7.5, 2.0, 1.7, .1), ('win', 5.0, 10.4, .62, .95), ('blot', 6.3, 12.0, 2.1, 1.4, -.1), ('stain', 1.0, 12.8, .5, 3.6, .3), ('stain', 4.3, 12.8, .4, 3.0, .28)]),
    'L10': dict(col=mix('cream', 'sand', .35), roof='tile', plinth=.55, extras=[('meter', 1.93, 1.25)], pipes=[7.02], st=[
        ST(3.45, .25, D(1.15, .05, 1.1, 2.45, door=3, tr=1, hood=1), W(3.0, .9, 1.45, 1.0, grille='flat'), W(4.6, .9, 1.45, 1.0, grille='flat'), W(6.15, .9, 1.45, 1.0)),
        ST(3.0, .25, W(1.15), Y(2.35, 6.45, .82, W(.9, .95, 1.5, .62, room=3), W(2.85, 1.5, 1.5, .62, pane='triple')))]),
    'L11': dict(col=mix('olive', 'ochre', .28), roof='flat', pipes=[4.2], st=[
        ST(3.15, 0, W(1.2, .9, 1.45, .95, shut='teal'), D(3.4, .0, .95, 2.2, door=0)),
        ST(2.95, 0, C(1.05, 2.88, .945, wood='wood_mid'), W(3.72, .58)),
        ST(2.85, 0, W(.95, .85), W(3.0, 1.4, pane='triple'))],
        fl=[('blot', .95, 8.7, 1.5, 1.2, -.13), ('stain', .9, 9.4, .5, 1.6, .3)],
        fr=[('blot', 1.4, 8.2, 2.0, 1.5, .1), ('win', 2.9, 7.85, .55, .8), ('stain', 1.3, 9.4, .5, 2.4, .3), ('ac', .75, 6.7)]),
    'L12': dict(col=mix('turquoise', 'sky', .25), roof='tile', plinth=.4, st=[
        ST(3.4, .25, W(1.05, .95, 1.5, .9, grille='bulge'), W(2.45, .8, 1.5, .9), D(3.8, .1, door=2, tr=1, col='green')),
        ST(3.05, .25, W(.85, .78), B(1.55, 4.3, 1.05), F(2.3), W(3.55, .78))],
        r=[[W(4.3, .95, 1.5, .85, grille='flat')], [W(1.75, .9), W(5.6, .7, 1.2, 1.0)]],
        fr=[('pipe', .5), ('ac', 6.7, 2.6), ('peel', 7.0, .75, 1.8, 1.5), ('stain', 1.75, 4.1, .5, 2.6, .26), ('stain', 5.6, 4.3, .45, 1.6, .24), ('blot', 3.4, 5.2, 2.2, 1.6, .1), ('blot', 6.6, 5.4, 1.8, 1.8, -.12)]),
    'R0': dict(col=mix('cream', 'yellow', .2), roof='flat', pipes=[.14], st=[
        ST(4.15, 0, V(.4, 1.72, -.06, 1.3), W(2.72, .95, 1.5, 1.72, grille='bulge'), D(4.6, .9, 1.1, 2.5, door=1, step='left', rail='wall')),
        ST(3.1, -.5, W(1.2, .85, 1.65, .8), W(2.95, .85, 1.65, .8), W(4.75, .85, 1.65, .8)),
        ST(3.0, -.5, W(1.2, .95), W(4.05, 1.5, pane='triple')),
        ST(2.9, -.5, W(1.2, .95, 1.5, blind=1), B(2.75, 5.35, .55), F(3.4), F(4.7))],
        side=[[W(1.35, .95, 1.5, 1.72, grille='flat'), W(3.3, .95, 1.5, 1.72, grille='flat'), V(4.7, 7.4, -.06, 2.3)],
              [W(1.4, 1.0), W(5.0, 1.0), W(6.55, 1.0)], [W(1.4, 1.0), W(5.8, 1.5, pane='triple')], [W(1.4, 1.0, blind=1), W(5.0, 1.0), W(6.55, 1.0)]],
        fl=[('blot', 1.5, 10.2, 2.2, 1.9, -.1), ('win', 3.2, 11.0, .62, .95), ('ac', 1.7, 8.5), ('flue', 4.7, 8.4, 14.5), ('blot', 2.3, 12.8, 1.8, 1.2, -.13), ('stain', 1.5, 13.6, .5, 3.4, .3), ('stain', 5.8, 13.6, .8, 3.0, .25)]),
    'R1': dict(col=mix('turquoise', 'green', .3), roof='flat', st=[
        ST(4.0, 0, S(.3, 3.4, -.1, 0, 1, col='blue', door='r', awn=3.0), D(4.05, .05, .95, 2.35, door=0), S(4.7, 7.65, .02, 3.05, 8, col='wood_warm', goods=(0, 1), door='l')),
        ST(3.3, 0, W(.85, .68, 1.95, .58), W(2.05, .68, 1.95, .58), C(3.24, 5.04, .945, up=0), W(5.69, .68, 1.95, .58), W(6.95, .68, 1.95, .58, room=2))]),
    'R2': dict(col=mix('mustard', 'yellow', .25), roof='tile', plinth=.5, pipes=[4.25], st=[
        ST(3.2, .3, W(1.35, 1.0, 1.45, 1.0, grille='bulge'), D(3.4, .1, door=3, tr=1)),
        ST(3.0, .3, B(.35, 4.0, 1.1), F(1.25), F(2.95)),
        ST(2.95, .3, W(.72, .62), B(1.35, 3.05, .95), F(2.2), W(3.68, .62)),
        ST(2.8, .3, W(1.0, .85, 1.5, .7), W(3.0, 1.4, 1.5, .7, pane='triple'))],
        fl=[('blot', 1.6, 10.9, 2.0, 1.4, .1), ('flue', 2.8, 9.8, 13.9), ('stain', 1.5, 11.9, .5, 2.2, .3)],
        fr=[('blot', 1.35, 10.6, 2.2, 1.7, -.1), ('win', 2.9, 9.9, .62, .95), ('blot', 4.6, 11.8, 2.4, 1.7, -.13), ('ac', 1.3, 8.7), ('stain', 1.2, 12.0, .5, 2.8, .32), ('stain', 5.6, 12.4, .8, 3.0, .28)]),
    'R3': dict(col=SAGE, roof='flat', pil=1, extras=[('meter', 4.96, 1.35)], pipes=[.14], st=[
        ST(3.3, .25, V(.5, 2.95, -.58, 1.9), W(4.2, .9, 1.4, .95, grille='flat'), D(6.25, .2, 1.05, 2.3, door=2)),
        ST(3.0, .25, W(1.15), C(2.45, 4.27, 1.19), W(5.3), W(6.65)),
        ST(2.9, .25, W(1.15), W(2.95, .82), W(4.03, .82), W(6.1))],
        fl=[('blot', 1.5, 8.3, 2.1, 1.5, .1), ('win', 3.0, 8.0, .6, .9), ('stain', 1.4, 9.6, .5, 2.6, .3), ('ac', 1.0, 6.6), ('stain', 5.0, 9.6, .8, 2.0, .25)]),
    'R4': dict(col=mix('cream', 'sand', .15), roof='tile', st=[
        ST(3.6, 0, S(.35, 3.5, -.4, 0, 7, col='red', goods=(0, 1), door='l', awn=2.78, bw=2.6), D(4.5, .1, door=1, col='wood_warm')),
        ST(3.0, -.54, W(1.4, .74, 1.6, .75, shut='teal'), W(3.95, .74, 1.6, .75, shut='teal'), jw='r')]),
    'R5': dict(col=mix(SKY, 'white', .08), roof='flat', plinth=.35, pipes=[.14, 8.62], st=[
        ST(3.85, 0, S(.35, 3.6, -.72, 3.15, 6, col='wood_warm', goods=(7, 0), door='m'), D(4.45, -.25, h=2.5, door=0, hood=1), S(5.3, 8.4, -.15, 0, 9, col='teal', goods=(5, 0), door='r', awn=2.96)),
        ST(3.0, -.35, W(1.2, hood=1), W(2.75, hood=1, room=3), W(5.15, 1.5, hood=1, pane='triple'), W(7.7, hood=1)),
        ST(2.9, -.35, W(1.95, 1.5, pane='triple'), B(3.4, 5.4, .7), F(4.4), C(6.12, 8.05, .595)),
        ST(2.75, -.35, W(1.2, .95, 1.45), W(4.4, 1.5, 1.45, pane='triple'), W(7.15, .95, 1.45, blind=1))],
        fl=[('blot', 1.4, 9.6, 2.2, 1.7, -.1), ('win', 3.0, 10.2, .62, .95), ('ac', 1.2, 7.6), ('flue', 4.4, 8.2, 13.9), ('stain', 1.4, 13.0, .5, 3.6, .3), ('blot', 2.6, 12.2, 1.8, 1.2, -.13)],
        fr=[('ad', 2.35, 10.9, 2.6, 2.1, 'tea'), ('blot', .9, 8.4, 1.8, 1.5, .1), ('win', 4.8, 11.0, .62, .95), ('flue', 6.0, 9.4, 13.9), ('stain', .6, 13.0, .4, 3.4, .3), ('stain', 4.1, 13.0, .4, 3.0, .28)]),
    'R6': dict(col=mix('mustard', 'ochre', .3), roof='tile', plinth=.5, st=[
        ST(3.6, .25, W(1.15, .9, 1.45, 1.2, grille='bulge'), D(3.1, .5, 1.1, 2.4, door=3, step='right', rail='edge'), W(5.2, .85, 1.4, 1.3, grille='flat')),
        ST(3.05, .25, W(.72, .6), Y(1.45, 4.65, .8, W(.85, .95, 1.5, .62), W(2.35, .95, 1.5, .62)), W(5.4, .6))]),
    'R7': dict(col='coral', roof='flat', pipes=[4.53], st=[
        ST(3.1, .1, D(.95, -.15, door=0, col='teal'), W(2.9, 1.4, 1.4, 1.0, pane='triple', grille='flat')),
        ST(2.95, -.5, W(1.1, .85), W(3.3, 1.4, pane='triple'), jw='r'),
        ST(2.85, -.5, B(.45, 4.2, .53), F(1.35), F(3.3))],
        fl=[('blot', 1.2, 8.3, 2.0, 1.5, -.1), ('win', 2.8, 7.8, .6, .85), ('stain', 1.2, 9.4, .5, 2.4, .3), ('blot', 5.0, 8.8, 1.8, 1.2, -.13)],
        fr=[('blot', .7, 8.7, 1.5, 1.2, .1), ('stain', .8, 9.4, .5, 1.6, .3)]),
    'R8': dict(col=mix('turquoise', 'cream', .15), roof='tile', plinth=.45, st=[
        ST(3.5, .25, W(1.1, .9, 1.45, 1.0, grille='bulge'), W(2.8, .9, 1.45, 1.0, grille='bulge'), D(4.65, .05, 1.1, 2.45, hood=1, door=1, tr=1, col='wood_warm'), W(6.3, .9, 1.45, 1.1, grille='bulge')),
        ST(3.05, -.3, W(1.15, .9), W(3.7, 1.5, pane='triple'), W(6.25, .9), jw='r')]),
    'R9': dict(col=mix('cream', 'yellow', .1), roof='flat', pipes=[5.92], st=[
        ST(3.25, .2, W(1.2, .9, 1.45, .9, grille='flat'), W(3.0, .9, 1.45, .9, grille='flat'), D(4.95, .05, door=2, tr=1)),
        ST(3.0, -.3, W(.75, .7), B(1.55, 4.5, .75), F(2.35), F(3.7), W(5.3, .7)),
        ST(2.9, -.3, W(1.15, .95), W(4.1, 1.5, pane='triple'))],
        l=[[W(3.0, .95, 1.45, .9, grille='flat', room=0)], [W(1.7, .7, 1.2, 1.0), W(5.2, .95, room=0)], [W(3.6, 1.5, pane='triple')]],
        fr=[('blot', .9, 8.6, 1.5, 1.2, -.12), ('flue', 2.3, 8.6, 10.6), ('stain', .9, 9.6, .5, 1.8, .3)],
        fl=[('pipe', .45), ('ac', 6.7, 1.7), ('stain', 5.2, 3.9, .5, 2.4, .26), ('stain', 1.7, 4.1, .4, 1.6, .22), ('stain', 6.6, 9.6, .7, 3.4, .28), ('blot', 3.2, 4.7, 2.4, 1.8, .1), ('blot', 6.3, 7.4, 2.0, 1.7, -.12), ('blot', 1.2, 7.6, 1.6, 2.2, -.1)]),
    'S0': dict(col=mix('mustard', 'ochre', .15), roof='tile', st=[
        ST(3.4, .2, D(1.1, -.25, door=3, col='green'), W(2.95, .9, 1.45, .95, grille='bulge'), W(4.55, .9, 1.45, 1.05, grille='bulge')),
        ST(3.0, -.5, W(1.1, .9), W(3.55, 1.5, pane='triple'))],
        r=[[W(1.75, .75, .95, 1.45, grille='flat', room=0), D(4.45, .8, .95, 2.1, door=2, col='teal')], [W(2.1, .95, room=0), W(6.2, .62, 1.0, 1.0)]],
        fr_ground=[(0, .54), (2.96, .77), (5.96, 1.0)],           # broad stairs climb along it
        fr=[('pipe', .5), ('lean', 4.45, 3.12, 2.1, .85), ('win', 4.05, 6.95, .6, .75), ('ac', 6.8, 2.5), ('stain', 2.1, 4.05, .5, 1.5, .24), ('stain', 6.2, 4.3, .4, 1.2, .24), ('stain', 7.2, 6.5, .6, 2.4, .26), ('blot', 4.2, 5.2, 2.0, 1.8, .1), ('blot', 6.4, 5.8, 1.8, 1.4, -.12), ('blot', 2.9, 1.6, 1.6, 1.4, -.12)]),
    'S1': dict(col=mix(SKY, 'white', .15), roof='flat', pil=1, plinth=.4, pipes=[6.48], st=[
        ST(3.2, 0, W(1.1, .9, 1.45, .95, grille='flat'), D(3.3, .05, 1.1, 2.3, door=0, tr=1, col='green'), W(5.5, .9, 1.45, 1.05, grille='flat')),
        ST(3.0, 0, W(1.05), C(2.36, 4.24, .945), W(5.55)),
        ST(2.9, 0, W(1.05, .95), W(3.3, 1.5, pane='triple'), W(5.55, .95))],
        fr=[('blot', 1.0, 8.6, 1.7, 1.4, -.1), ('flue', 2.2, 8.4, 10.6), ('stain', .9, 9.6, .5, 1.8, .3)],
        fl=[('blot', 1.5, 8.0, 2.2, 1.9, -.13), ('win', 3.2, 7.6, .62, .95), ('ac', 1.4, 6.3), ('stain', 1.4, 9.6, .5, 2.6, .3), ('blot', 5.2, 8.6, 2.1, 1.4, .1), ('stain', 4.4, 9.6, .4, 2.4, .28)]),
    'S2': dict(col='coral', roof='gable', pipes=[3.82], st=[
        ST(3.3, .25, W(1.15, .9, 1.45, .95, grille='bulge'), D(2.95, .0, door=1)),
        ST(2.95, -.25, W(1.15, .8, 1.65, .75), W(2.8, .8, 1.65, .75))],
        l=[[W(1.9, .95, 1.45, .95, blind=1), W(5.9, .62, .7, 1.7, grille='flat')], [W(1.7, .85, 1.5, .8, room=2), B(3.45, 5.15, .65), F(4.3, room=0)]],
        fl=[('pipe', .4), ('flue', 6.9, 1.6, 5.75), ('peel', 7.1, .25, 1.9, 1.6), ('stain', 5.9, 1.65, .5, 1.6, .26), ('stain', 1.7, 4.05, .45, 1.0, .24), ('stain', 5.6, 6.2, .6, 2.0, .24), ('blot', 3.4, 1.5, 1.8, 2.0, .1), ('blot', 6.0, 4.0, 1.6, 1.6, -.12), ('blot', 2.7, 5.6, 1.4, 1.0, -.1)]),
}


# ---- resolving a spec -------------------------------------------------------------------------------------------------
def place(items, z, h, y):
    """Items of one storey (floor z, height h, wall plane y) with absolute x0 x1 z0 z1 y."""
    out = []
    for it in items:
        q = dict(it, y=y)
        if q['t'] == 'w':
            q.update(x0=q['x'] - q['w'] / 2, x1=q['x'] + q['w'] / 2, z0=z + q['sill'], z1=z + q['sill'] + q['h'])
        elif q['t'] == 'd':
            q.update(x0=q['x'] - q['w'] / 2, x1=q['x'] + q['w'] / 2, z0=q['z'], z1=q['z'] + q['h'])
        elif q['t'] == 'c':
            low, up = q['o'].get('low', 0), q['o'].get('up', .4)
            q.update(z0=z - .16 - low, z1=z + h - .16 - CAP - low + up)      # hides the string course; the cap rises CAP above z1
        elif q['t'] == 's' and 'awn' in q['o']:
            q.update(z1=board(q)[3] + .07)
        elif q['t'] == 'b':
            q.update(z0=z)
        elif q['t'] == 'y':
            q.update(z0=z, z1=z + h - .62, inner=place(q['items'], z, h, 0))
        out.append(q)
    return out


CAP = .48


def board(q):
    """Name board of a shopfront: x0, x1, z0, z1."""
    x0, x1, o = q['x0'], q['x1'], q['o']
    w = o.get('bw', min(x1 - x0 - .3, 3.3))
    h, x = w * 3 / 16, (x0 + x1 - w) / 2                 # 16:3
    z = o['awn'] + .15 if 'awn' in o else q['z1'] - .1 - h
    return x, x + w, z, z + h


def storeys(spec, key='st'):
    out, z = [], 0
    for i, s in enumerate(spec['st']):
        items = s['items'] if key == 'st' else spec[key][i]
        out.append(dict(s, i=i, z0=z, z1=z + s['h'], items=place(items, z, s['h'], s['y'] if key in ('st', 'side') else 0)))
        z += s['h']
    return out


def ground_line(gz, w, n=8):
    """Pavement height just before the facade as a function of x."""
    v = [gz(min(max(w * i / n, .05), w - .05), -.15) for i in range(n + 1)]

    def at_x(x):
        t = min(max(x / w, 0), .9999) * n
        i = int(t)
        return v[i] + (v[i + 1] - v[i]) * (t - i)
    return at_x


def flight(d, gl):
    """Steps of a house door as boxes (x0, x1, y0, y1, z_top), highest first; the first of a side flight is the landing."""
    x0, x1, z, o, y = d['x0'] - .12, d['x1'] + .12, d['z0'], d['o'], d['y']
    way = o.get('step', 'front')
    out = []
    if way == 'front':
        h = z - min(gl(x0), gl(x1))
        n = max(1, math.ceil(h / .175))
        for i in range(1, n):
            out.append((x0, x1, y - TREAD * i, y - TREAD * (i - 1), z - h * i / n))
        return out
    s = -1 if way == 'left' else 1
    x, top = (x0 - .1, z - .02) if s < 0 else (x1 + .1, z - .02)
    out.append((x0 - .1, x1 + .1, -1.08, y, top))
    while True:
        top -= RISE
        if top - gl(x + s * TREAD) < .05:
            return out
        out.append((min(x, x + s * TREAD), max(x, x + s * TREAD), -1.08, y, top))
        x += s * TREAD


def front_items(lot):
    """What the props may use, in lot-local coordinates (no mesh is built).
    doors: (x, z_sill, width, 'house' | 'shop'); shop: first shopfront (x0, x1, z_top) or None, shops: all of them, fascias: their boards.
    steps: keep-out boxes on the pavement (x0, x1, y_front); treads: every step top (x0, x1, y0, y1, z).
    sills: windows free for flower pots (x0, x1, z, y): z top of the sill, y its front edge, .35 m of depth behind it.
    grilles: (x0, x1, z_sill, y): y the bars; a planter fits between y + .03 and the wall plane.
    wall: free plaster on the first floor (x0, x1, z0, z1), below the sills first, then between the windows;
    wall_y: the wall plane of each of them.
    balconies: (x0, x1, z_floor, y_front); cumbas: (x0, x1, z0, z1, y_front), cap included.
    top: eave height; storeys; planes: wall plane of each storey (z0, z1, y)."""
    spec = SPECS[lot.id]
    st, gl = storeys(spec), ground_line(lot.gz, lot.w)
    out = {k: [] for k in ('doors', 'shops', 'steps', 'treads', 'sills', 'grilles', 'wall', 'wall_y', 'balconies', 'cumbas')}
    for s in st:
        taken = [(-1, .06), (lot.w - .06, 99)] + [(x - .1, x + .1) for x in spec.get('pipes', [])]
        for q in s['items']:
            x0, x1, o = q['x0'], q['x1'], q['o']
            taken.append((x0 - .2, x1 + .2))
            if q['t'] == 'd':
                out['doors'].append((q['x'], q['z0'], q['w'], 'house'))
                f = flight(q, gl)
                out['treads'] += f
                if f:
                    out['steps'].append((min(b[0] for b in f), max(b[1] for b in f), min(b[2] for b in f)))
            elif q['t'] == 's':
                out['shops'].append((x0, x1, q['z1']))
                a, b = shop_door(q)
                out['doors'].append(((a + b) / 2, q['z0'], b - a, 'shop'))
                n = shop_steps(q, gl)
                if n:
                    out['steps'].append((a - .1, b + .1, -TREAD * n))
            elif q['t'] == 'c':
                out['cumbas'].append((x0, x1, q['z0'], q['z1'] + CAP, q['y'] - q['proj']))
            elif q['t'] == 'b':
                out['balconies'].append((x0, x1, q['z0'], q['y'] - q['proj']))
            elif q['t'] == 'w' and not (o.get('french') or o.get('vent') or o.get('blind')):
                if o.get('grille'):
                    out['grilles'].append((x0, x1, q['z0'], q['y'] - (BULGE if o['grille'] == 'bulge' else FLAT)))
                elif not any(b['t'] == 'b' and b['x0'] < x1 and b['x1'] > x0 for b in s['items']):
                    out['sills'].append((x0, x1, q['z0'], q['y'] - .17))
            elif q['t'] == 'y':
                for r in q['inner']:
                    out['sills'].append((x0 + r['x0'], x0 + r['x1'], r['z0'], q['y'] - q['proj'] - .17))
        if s.get('terrace'):
            out['balconies'].append((.08, lot.w - .08, s['z0'], st[s['i'] - 1]['y'] + .08))
        if s['i'] == 1:
            taken.sort()
            end = 0
            for q in s['items']:      # below the sills there is room for a compressor, as everywhere in the city
                if q['t'] == 'w' and q['sill'] > .7:
                    out['wall'].append((q['x0'] - .1, q['x1'] + .1, s['z0'] + .12, q['z0'] - .13))
                    out['wall_y'].append(s['y'])
            for a, b in taken:
                if a - end > .5:
                    out['wall'].append((end, a, s['z0'] + .25, s['z1'] - .25))
                    out['wall_y'].append(s['y'])
                end = max(end, b)
    out['shop'] = out['shops'][0] if out['shops'] else None
    out['fascias'] = [q['fascia'] for q in st[0]['items'] if q['t'] == 's']
    out['planes'] = [(s['z0'], s['z1'], s['y']) for s in st]
    out['top'], out['storeys'] = st[-1]['z1'], len(st)
    return out


def shop_door(q):
    """x range of a shopfront's door."""
    x0, x1, w = q['x0'] + .22, q['x1'] - .22, .92
    side = q['o'].get('door', 'l')
    a = x0 if side == 'l' else x1 - w if side == 'r' else (x0 + x1 - w) / 2
    return a, a + w


def shop_steps(q, gl):
    a, b = shop_door(q)
    return max(0, math.ceil((q['z0'] - min(gl(a), gl(b)) - .04) / .175) - 1)


# ---- drawing helpers --------------------------------------------------------------------------------------------------
@contextmanager
def at(g, x=0.0, y=0.0, z=0.0, yaw=0.0):
    f = g.f
    g.f = f.sub(x, y, z, yaw)
    try:
        yield
    finally:
        g.f = f


def seams(a, b, m, most=None):
    """Cuts of [a, b] at the multiples of m (a texture cell's size), and at most `most` apart."""
    out = [a]
    i = math.floor(a / m + 1e-6) + 1
    while i * m < b - 1e-4:
        out.append(i * m)
        i += 1
    out.append(b)
    if most:
        out = [p + (q - p) * j / n for p, q in zip(out, out[1:]) for n in [math.ceil((q - p) / most - 1e-6)] for j in range(n)] + [b]
    return out


def span(p, q, m):
    """Texture coordinates of p and q inside one mirrored repeat of m metres."""
    s = math.floor(min(p, q) / m + 1e-5)
    a, b = p / m - s, q / m - s
    return (1 - a, 1 - b) if s % 2 else (a, b)


def sheet(g, P, u0, u1, v0, v1, cell, col, nrm, k=None, most=None):
    """Surface P(u, v) over a rectangle in metres, cut where the texture repeats. k: function (u, v)."""
    m = CELLS[cell][4]
    mv = m * CELLS[cell][3] / CELLS[cell][2]
    if not g.detail:
        most = None
    us, vs = seams(u0, u1, m, most), seams(v0, v1, mv, most)
    for a, b in zip(us, us[1:]):
        ua, ub = span(a, b, m)
        for c, d in zip(vs, vs[1:]):
            va, vb = span(c, d, mv)
            q = [(a, c), (b, c), (b, d), (a, d)]
            g.face([P(*p) for p in q], cell, col, uv=[(ua, va), (ub, va), (ub, vb), (ua, vb)], nrm=nrm,
                   k=[k(*p) for p in q] if k else None)


# painted light on sloping skins that look up, down, sideways: worn edge, strongly worn edge, depth of a recess
TONES = dict(e=(1.24, .92, 1.14), E=(1.5, 1.05, 1.36), r=(1.05, .5, .72))


def loft(g, loops, col, ks, cell='plain', skip=()):
    """Skins between closed loops of the same length, each ordered counter-clockwise seen from the street and running
    from the outside to the inside / back. ks per skin: brightness, (from, to), or a key of TONES."""
    n = len(loops[0])
    for s, (A, B) in enumerate(zip(loops, loops[1:])):
        for i in range(n):
            if i in skip:
                continue
            j = (i + 1) % n
            pts = [A[i], A[j], B[j], B[i]]
            nz = cross(sub(A[j], A[i]), sub(B[j], A[i]))
            l = math.sqrt(dot(nz, nz))
            if l < 1e-7:
                continue
            k = ks[s]
            if isinstance(k, str):
                k = TONES[k][0 if nz[2] / l > .3 else 1 if nz[2] / l < -.3 else 2]
            elif isinstance(k, tuple):
                k = [k[0], k[0], k[1], k[1]]
            uv = None
            if cell == 'wood':          # grain along the edge, within one board
                b, u = g.rng.randrange(14), min(math.dist(A[i], A[j]) / 2, 1)
                uv = [(0, (b + .15) / 14), (u, (b + .15) / 14), (u, (b + .85) / 14), (0, (b + .85) / 14)]
            g.face(pts, cell, col, uv=uv, k=k)


def rect(x0, x1, z0, z1, y): return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]


def arch(x0, x1, z0, z1, y, off=0.0, n=8):
    """Loop of a round-headed opening whose crown is at z1, grown outwards by off (not at the sill)."""
    r, xc = (x1 - x0) / 2 + off, (x0 + x1) / 2
    zs = z1 - (x1 - x0) / 2
    return [(xc - r, y, z0), (xc + r, y, z0)] + [(xc + r * math.cos(math.pi * i / n), y, zs + r * math.sin(math.pi * i / n)) for i in range(n + 1)]


def box(g, x0, x1, y0, y1, z0, z1, col='trim', ch=.02, skip='b', cell='plain', k=1.0):
    """core box with two gaps closed: it insets every face by the chamfer, also next to a skipped side, and leaves a
    pin-hole at each chamfered corner. Sides in `skip` run on to the full extent here; the front corners get a face."""
    c = min(ch, abs(x1 - x0) * .4, abs(y1 - y0) * .4, abs(z1 - z0) * .4) if g.detail else 0
    if c:
        x0, x1 = x0 - c * ('l' in skip), x1 + c * ('r' in skip)
        z0, z1 = z0 - c * ('d' in skip), z1 + c * ('t' in skip)
        y0, y1 = y0 - c * ('f' in skip), y1 + c * ('b' in skip)
    g.box(x0, x1, y0, y1, z0, z1, cell, col, ch=c, skip=skip, k=k)
    if not c or 'f' in skip:
        return
    for x, sx, a in ((x0, 1, 'l'), (x1, -1, 'r')):
        for z, sz, b in ((z0, 1, 'd'), (z1, -1, 't')):
            if a not in skip and b not in skip:
                g.face([(x + sx * c, y0, z + sz * c), (x, y0 + c, z + sz * c), (x + sx * c, y0 + c, z)], cell, col,
                       nrm=(-sx, -1, -sz), k=k * (1.2 if b == 't' else .9))


def sweep(g, path, prof, col, cell='plain', caps=True, closed=False, k=1.0):
    """Moulding: profile [(out, z), ...] from bottom to top, swept along a plan path that runs left to right seen from
    outside, mitred at its corners."""
    n = len(path)
    E = n if closed else n - 1
    U = [norm((path[(i + 1) % n][0] - path[i][0], path[(i + 1) % n][1] - path[i][1], 0)) for i in range(E)]
    if not g.detail:
        o = max(p[0] for p in prof)
        prof = [(o, min(p[1] for p in prof)), (o, max(p[1] for p in prof)), prof[-1]]

    def off(i, o):
        b = U[i % E] if closed or i < n - 1 else U[-1]
        a = U[i - 1] if closed or i else U[0]
        na, nb = (a[1], -a[0]), (b[1], -b[0])
        d = 1 + na[0] * nb[0] + na[1] * nb[1]
        return path[i][0] + (na[0] + nb[0]) / d * o, path[i][1] + (na[1] + nb[1]) / d * o
    m = CELLS[cell][4]
    for e in range(E):
        i, j = e, (e + 1) % n
        L = math.dist(path[i], path[j])
        ts = seams(0, L, m) if g.detail else [0, L]
        run = 0
        for p, q in zip(prof, prof[1:]):
            dz, do = q[1] - p[1], q[0] - p[0]
            l = math.hypot(dz, do)
            if l < 1e-5:
                continue
            up = -do / l
            kk = k * (1.24 if .2 < up < .97 else 1.12 if up >= .97 else .93 if up < -.2 else 1.0)
            v0 = min(run / m, .9)
            v1, run = min((run + l) / m, 1), run + l
            a0, b0, b1, a1 = off(i, p[0]), off(j, p[0]), off(j, q[0]), off(i, q[0])
            for s, t in zip(ts, ts[1:]):
                f = [(a[0] + (b[0] - a[0]) * r / L, a[1] + (b[1] - a[1]) * r / L, z)
                     for a, b, r, z in ((a0, b0, s, p[1]), (a0, b0, t, p[1]), (a1, b1, t, q[1]), (a1, b1, s, q[1]))]
                us, ut = span(s, t, m) if g.detail else (0, 1)
                g.face(f, cell, col, uv=[(us, v0), (ut, v0), (ut, v1), (us, v1)], k=kk)
    if caps and not closed and g.detail:
        for i, u, s in ((0, U[0], -1), (n - 1, U[-1], 1)):
            for p, q in zip(prof, prof[1:]):
                if abs(q[1] - p[1]) > 1e-4 and p[0] + q[0] > 1e-4:
                    a, b, w = off(i, p[0]), off(i, q[0]), path[i]
                    g.face([(*w, p[1]), (*a, p[1]), (*b, q[1]), (*w, q[1])][0 if p[0] > 1e-4 else 1:4 if q[0] > 1e-4 else 3], cell, col, nrm=mul2(u, s), k=k)


def mul2(u, s): return u[0] * s, u[1] * s, 0


def bracket(g, x, y, out, z, h, w, col, cell='plain', k=1.0):
    """Scroll console, w thick from x: top against a soffit at z, back against the wall plane y, projecting `out`:
    a cover plate, a volute, a scoop and a rolled foot."""
    if not g.detail:
        return
    r = min(.085, h * .16, out * .22)
    cx, cz, f = out - .02 - r, -.065 - r, min(.055, out * .3)
    cur = [(out, 0), (out, -.05), (out - .02, -.065)] + [(cx + r * math.cos(t), cz - r * math.sin(t)) for t in (0, .8, 1.57, 2.36)]
    a, b = cur[-1]
    cur += [(a + (f - a) * t, b + (.05 - h - b) * t ** 1.7) for t in (.3, .55, .78, 1)] + [(f, .02 - h), (f - .02, -h), (0, -h)]
    for p, q in zip(cur, cur[1:]):
        n = norm((0, q[1] - p[1], q[0] - p[0]))          # outwards: the profile runs down and back
        g.face([(x, y - p[0], z + p[1]), (x, y - q[0], z + q[1]), (x + w, y - q[0], z + q[1]), (x + w, y - p[0], z + p[1])], cell, col, nrm=n, k=k * (1.12 if n[2] > -.3 else .95))
        if abs(p[0] - q[0]) < 1e-4:
            continue
        for xx, s in ((x, -1), (x + w, 1)):
            g.face([(xx, y - o, z + v) for o, v in ((p[0], 0), p, q, (q[0], 0))][0 if p[1] else 1:], cell, col, nrm=(s, 0, 0), k=k * .84)
    g.tube([(x - .012, y - cx, z + cz), (x + w + .012, y - cx, z + cz)], r * .55, 6, cell, col, caps=True, k=k * 1.1)


def tint(g, i0, f):
    """Multiply the colours of all vertices since i0 by f(x, y, z) -> rgb, in the current local frame."""
    ox, oy, oz = g.f.o
    ux, uy = g.f.u
    for i in range(i0, len(g.v)):
        x, y, z = g.v[i][0] - ox, g.v[i][1] - oy, g.v[i][2] - oz
        r = f(x * ux + y * uy, -x * uy + y * ux, z)
        g.c[i] = tuple(a * b for a, b in zip(g.c[i], r))


def smooth(t):
    t = min(max(t, 0), 1)
    return t * t * (3 - 2 * t)


def cloud(x, z):
    """Smooth noise in -1..1, one blot per unit."""
    i, j = math.floor(x), math.floor(z)
    u, v = smooth(x - i), smooth(z - j)

    def h(a, b): return math.modf(abs(math.sin(a * 127.1 + b * 311.7) * 43758.5))[0] * 2 - 1
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def bead(g, x, y, z0, z1, col, k=1.12):
    """Rounded outer corner: catches the light where two walls meet."""
    if g.detail:
        g.tube([(x, y, z0), (x, y, z1)], .03, 6, 'plaster', col, k=k)


def brush(g, i0, gl=None, dirt=()):
    """Brushwork on the wall faces since i0: soft blots of lighter / darker and of warmer / cooler paint, so that no wall is
    one flat tone. dirt: streaks (x, z_top, w, length, strength) running down from a coping or a sill, and blots
    (x, z, w, h, strength, 1) of older (< 0) or fresher paint."""
    blots, dirt = [d for d in dirt if len(d) > 5], [d for d in dirt if len(d) == 5]
    seed = g.f.o[0] * 3.7 + g.f.o[1]

    def paint(x, _, z):
        a, b = cloud((x + seed) / 1.7, z / 1.3) * .055 + cloud((x + seed) / .7, z / .9 + 7) * .03, cloud((x - seed) / 2.1, z / 1.9 + 31) * .035
        t = (1 - smooth((z - gl(x)) / 1.5)) * (1.5 + cloud(x / .8, 3)) if gl else 0
        for xb, zb, w, h, s, _ in blots:
            a -= s * (1 - smooth(math.hypot((x - xb) / w, (z - zb) / h) * 2)) * (1.2 + cloud(x * 1.9, z * 1.7) * .5)
        d = max((s * max(0, 1 - abs(x - xs) * 2 / w) * min(max((z - zt + l) / l, 0), 1) for xs, zt, w, l, s in dirt if z < zt + .01), default=0)
        return (1 + a + b * .4 - .05 * t) * (1 - d), (1 + a - b * .5 - .10 * t) * (1 - d * .95), (1 + a - b - .13 * t) * (1 - d * .85)
    tint(g, i0, paint)


def streaks(dirt):
    """Grid lines a wall needs to show the dirt, as holes far outside it."""
    out = []
    for x, z, w, l, _, *blot in dirt:
        if blot:
            out += [(x + w * a, x + w * (a + .25), z + l * a, z + l * (a + .25)) for a in (-.5, 0)]
        else:
            out += [(x - w / 2, x, 9e5, 9e6), (x, x + w / 2, 9e5, 9e6), (9e5, 9e6, z - l, z - l / 2)]
    return [h for a, b, c, d in out for h in ((a, b, 9e5, 9e6), (9e5, 9e6, c, d))]


def wall(g, x0, x1, z0, z1, y, col, holes=(), occ=(), gl=None, top=0.0, step=.6, dirt=()):
    """Plastered wall with hand-painted shading: warmer and darker towards the pavement line gl(x), darker below the
    overhangs occ = [(x0, x1, z_underside, strength)], a sun-caught band of `top` metres at the upper edge."""
    def k(x, z):
        v = 1.0
        for a, b, zz, s in occ:
            if z <= zz + .01:
                v *= 1 - s * (1 - smooth((zz - z) / (.6 if s > .15 else .35))) * (1 - smooth((max(a - x, x - b, 0)) / .5))
        if top and z > z1 - .01:
            v *= 1 + top
        return v
    if not g.detail:
        ts = seams(x0, x1, 99, 4.5)
        for a, b in zip(ts, ts[1:]):
            u, v = min((b - a) / 4, 1), min((z1 - z0) / 4, 1)
            g.face(rect(a, b, z0, z1, y), 'plaster', col, uv=[(0, 0), (u, 0), (u, v), (0, v)], k=.97)
        return
    cuts = [(9e5, 9e6, zz - d, zz - d) for a, b, zz, s in occ for d in ((0, .3, .6) if s > .15 else (0, .35))] + streaks(dirt)
    i0 = len(g.v)
    g.grid(x0, x1, z0, z1, y, 'plaster', col, holes=[*holes, *cuts], step=step, k=k)
    brush(g, i0, gl, dirt)


def gable(g, line, z0, col, holes=(), dirt=(), cuts=()):
    """Wall from z0 up to the roof line [(x, z), ...] in the plane y = 0; col(x) is its paint."""
    i0, step = len(g.v), 1 if g.detail else 4
    dirt = dirt if g.detail else ()
    marks = [*holes, *streaks(dirt)]

    def lines(a, b, more): return sorted({round(v, 4) for v in (a, b, *more, *(step * i for i in range(math.ceil(a / step), math.ceil(b / step)))) if a <= v <= b})
    xs = lines(line[0][0], line[-1][0], [p[0] for p in line] + [v for h in marks for v in h[:2]] + [*cuts])
    for a, b in zip(xs, xs[1:]):
        if b - a < 5e-4:
            continue
        (xa, za), (xb, zb) = next((p, q) for p, q in zip(line, line[1:]) if p[0] - 1e-3 <= (a + b) / 2 <= q[0] + 1e-3)

        def under(x, z): return za + (zb - za) * (x - xa) / (xb - xa) - z
        zs = lines(z0, max(under(a, 0), under(b, 0)), [v for h in marks for v in h[2:]])
        for c, d in zip(zs, zs[1:]):
            if any(h[0] < (a + b) / 2 < h[1] and h[2] < (c + d) / 2 < h[3] for h in holes):
                continue
            q, p = [(a, c), (b, c), (b, d), (a, d)], []
            for v, n in zip(q, q[1:] + q[:1]):
                f, e = under(*v), under(*n)
                if f > -1e-4:                    # the grid lines are rounded to that
                    p.append(v)
                if min(f, e) < -1e-4 and max(f, e) > 1e-4:
                    p.append((v[0] + (n[0] - v[0]) * f / (f - e), v[1] + (n[1] - v[1]) * f / (f - e)))
            if len(p) > 2:
                g.face([(x, 0, z) for x, z in p], 'plaster', col((a + b) / 2))
    brush(g, i0, None, dirt)


# ---- windows and doors ------------------------------------------------------------------------------------------------
LIT, DIM = (0, 2, 3), {1: .44, 4: .34, 5: .22}     # panes with a glow at night (see GLASS CELLS in textures.py), shares of those without
FAR_GLASS = mix((.62, .62, .62), 'wood_mid', .3)     # pane and dark frame seen as one


def home(g, x, y, z, lit=None, cell=None):
    """The room behind the window centred at (x, y, z) as (cell, mirrored, part of its height). The share g.lit of a
    house's windows glows at night; about 70 % are plain glass, blinds and plants keep away from their like. It hangs on
    the place only, so near and far version agree."""
    p = g.f((x, y, z))
    h = abs(math.sin(p[0] * 12.9898 + p[1] * 78.233 + p[2] * 37.719) * 43758.5453) % 1
    seen = g.__dict__.setdefault('rooms', [])
    if lit is None:
        lit = h * .6 + .2 < g.lit * (1 + len(seen)) - sum(c in LIT for _, c in seen)
    dim = [d for _, d in seen if d in DIM]

    def want(c):
        near = c > 1 and min([math.dist(p, q) for q, d in seen if d == c] + [9]) < 2.7
        return DIM[c] * (len(dim) + 1) - dim.count(c) - 2 * near + h * (c * 37 + 11) % 1 * .5
    c = cell if cell is not None else 0 if lit else max(DIM, key=want)
    seen.append((p, c))
    return c, h * 91 % 1 < .5, ((0, 1), (.24, 1), (0, .78))[int(h * 53 % 1 * 3)] if c == 4 else (0, 1)


def pane(g, x0, x1, z0, z1, y, cell=0, v=(0, 1), k=1.0, u=(0, 1), col='white'):
    """Glass with the slice (u, v) of a painted pane, so that one curtain or blind can run behind several sashes.
    cell: number of the atlas cell or a room from home()."""
    if isinstance(cell, tuple):
        cell, flip, (a, b) = cell
        v = a + (b - a) * v[0], a + (b - a) * v[1]
        u = (1 - u[0], 1 - u[1]) if flip else u
    g.face(rect(x0, x1, z0, z1, y), f'glass{cell}', col, uv=[(u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1])], k=[k, k, k * .85, k * .85])


def sash(g, x0, x1, z0, z1, y, col, bar=.07, cell=0, v=(0, 1), u=(0, 1)):
    """One framed pane, frame front at y; cell None = no glass."""
    c = .012
    loft(g, [rect(x0, x1, z0, z1, y), rect(x0 + bar - c, x1 - bar + c, z0 + bar - c, z1 - bar + c, y),
             rect(x0 + bar, x1 - bar, z0 + bar, z1 - bar, y + c), rect(x0 + bar, x1 - bar, z0 + bar, z1 - bar, y + .04)],
         col, [1, 'e', .7], JOIN)
    if cell is not None:
        pane(g, x0 + bar, x1 - bar, z0 + bar, z1 - bar, y + .038, cell, v, u=u)


def hung(g, x0, x1, z0, z1, y, col, cell, split=.5, bar=.07, u=(0, 1)):
    """Sash window: the lower sash sits behind the upper one."""
    zm = z0 + (z1 - z0) * split
    plant = cell[0] == 5                                 # fills the lower sash, the upper one is plain
    sash(g, x0, x1, zm - .025, z1, y, col, bar, 1 if plant else cell, (.35, 1) if plant else (split, 1), u)
    sash(g, x0, x1, z0, zm + .025, y + .035, col, bar, cell, (0, 1) if plant else (0, split), u)
    g.face([(x0, y, zm - .025), (x1, y, zm - .025), (x1, y + .035, zm - .025), (x0, y + .035, zm - .025)], JOIN, col, nrm=(0, 0, -1), k=.6)


def surround(g, x0, x1, z0, z1, y, col, w=SURROUND, head=.03, proj=.07, d=.24, shape=rect, skip=(0,)):
    """Moulded frame round an opening plus its darker plastered reveal, d deep. Side 0 (the sill) is left out by default."""
    c = .02

    def L(o, yy, h=0.0):
        if shape is arch:
            return arch(x0, x1, z0, z1, yy, o)
        return rect(x0 - o, x1 + o, z0, z1 + o + h, yy)
    loft(g, [L(w, y, head), L(w, y - proj + c, head), L(w - c, y - proj, head), L(c, y - proj), L(0, y - proj + c), L(0, y + .02)], col, [.96, 'e', 1, 'e', .97], skip=skip)
    loft(g, [L(0, y + .02), L(0, y + d)], mix(col, DARK, .3), [(.95, .72)], skip=skip)


def shutter_leaf(g, x0, x1, z0, z1, y, col):
    """Open louvred shutter folded back against the wall."""
    t = .045
    box(g, x0, x1, y - t, y - .005, z0, z1, col, ch=.01, skip='bf', cell=JOIN)
    b = .055
    loft(g, [rect(x0, x1, z0, z1, y - t), rect(x0 + b, x1 - b, z0 + b, z1 - b, y - t), rect(x0 + b, x1 - b, z0 + b, z1 - b, y - .015)], col, [1.06, .75], JOIN)
    n = 9
    h = (z1 - z0 - 2 * b) / n
    for i in range(n):
        a = z0 + b + h * i
        g.face([(x0 + b, y - t + .004, a), (x1 - b, y - t + .004, a), (x1 - b, y - .015, a + h), (x0 + b, y - .015, a + h)], JOIN, col, k=[1.08, 1.08, .62, .62])


def grille(g, x0, x1, z0, z1, y, kind):
    """Wrought iron before a ground-floor window: flat bars running past the frame, or the bulging pot-belly type."""
    if not g.detail:
        return
    a, b = x0 - .05, x1 + .05
    n = max(4, round((b - a) / .16))
    if kind == 'flat':
        yy = y - FLAT
        for i in range(n + 1):
            x = a + (b - a) * i / n
            g.tube([(x, yy, z0 - .06), (x, yy, z1 + .08)], .016, 4, col='iron')
        for z in (z0 + .02, z0 + (z1 - z0) * .36, z1 - .1):
            g.tube([(a - .1, y + .01, z), (a - .09, yy - .018, z), (b + .09, yy - .018, z), (b + .1, y + .01, z)], .017, 4, col='iron')
        return
    H = z1 - z0
    prof = [(.07, z1 + .12), (.085, z1 - .02), (.09, z0 + H * .52), (.17, z0 + H * .33), (BULGE, z0 + H * .15), (BULGE - .01, z0 + .0), (.17, z0 - .1), (.06, z0 - .12)]
    for i in range(n + 1):
        x = a + (b - a) * i / n
        g.tube([(x, y - o, z) for o, z in prof], .017, 4, col='iron')
    for o, z in ((.088, z1 - .12), (.09, z0 + H * .52)):
        g.tube([(a - .08, y + .01, z), (a - .07, y - o - .018, z), (b + .07, y - o - .018, z), (b + .08, y + .01, z)], .017, 4, col='iron')
    g.tube([(a, y - BULGE - .018, z0 + H * .15), (b, y - BULGE - .018, z0 + H * .15)], .017, 4, col='iron')
    g.tube([(a - .06, y - .06, z0 - .12), (b + .06, y - .06, z0 - .12)], .016, 4, col='iron')


def window(g, q, c):
    """c: the house's colours (trim, wood)."""
    x0, x1, z0, z1, y, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['o']
    trim, wood = c['trim'], o.get('wood', c['wood'])
    w = o.get('sur', SURROUND if x1 - x0 > .7 else .08)
    if not g.detail:
        g.face(rect(x0 - w, x1 + w, z0 - .1, z1 + w, y - .025), 'plain', trim)
        if o.get('blind'):
            g.face(rect(x0, x1, z0, z1, y - .05), 'plaster', mix(c['col'], GREY, .3), k=.85)
            return
        pane(g, x0 + .06, x1 - .06, z0 + .05, z1 - .06, y - .05, 1 if o.get('vent') else home(g, (x0 + x1) / 2, y, z0, cell=o.get('room')), col=FAR_GLASS)
        if o.get('shut'):
            for a in (x0 - w - .4, x1 + w):
                g.face(rect(a, a + .4, z0, z1, y - .04), JOIN, o['shut'], k=.9)
        return
    if o.get('vent'):
        surround(g, x0, x1, z0, z1, y, trim, w=.09, head=0, proj=.04, d=.2, skip=())
        pane(g, x0, x1, z0, z1, y + .19, 1, k=.5)
        for i in range(1, 5):
            x = x0 + (x1 - x0) * i / 5
            g.tube([(x, y + .03, z0), (x, y + .03, z1)], .012, 4, col='iron')
        return
    if o.get('blind'):
        surround(g, x0, x1, z0, z1, y, trim, w=w, d=.1)
        g.face(rect(x0, x1, z0, z1, y + .09), 'plaster', mix(c['col'], GREY, .3), k=[.98, .98, .8, .8])
        box(g, x0 - w - .06, x1 + w + .06, y - .13, y + .1, z0 - .12, z0, trim, .028, k=1.03)
        return
    room = home(g, (x0 + x1) / 2, y, z0, cell=o.get('room'))
    d = .24
    shape = arch if o.get('arch') else rect
    surround(g, x0, x1, z0, z1, y, trim, w=w, head=.05 if o.get('hood') else .02, d=d, shape=shape)
    if o.get('hood'):
        zt = z1 + w + .05
        sweep(g, [(x0 - w - .02, y), (x1 + w + .02, y)], [(0, zt), (.06, zt), (.1, zt + .05), (.14, zt + .06), (.14, zt + .1), (.12, zt + .12), (0, zt + .16)], trim)
    if o.get('french'):
        box(g, x0 - .02, x1 + .02, y - .05, y + d, z0 - .06, z0, 'step', .012)
    else:
        box(g, x0 - w - .06, x1 + w + .06, y - .17, y + d, z0 - .13, z0, trim, .028, k=1.03)
    ys = y + d - .06
    kind = o.get('pane', 'french' if o.get('french') else 'sash')
    if shape is arch:
        zm = z0 + (z1 - z0) * .42
        L = [arch(x0, x1, zm, z1, ys), arch(x0 + .05, x1 - .05, zm + .05, z1 - .05, ys), arch(x0 + .055, x1 - .055, zm + .055, z1 - .055, ys + .035)]
        loft(g, L, wood, [1, 'e'], JOIN)
        # the round pane: its bounding box covers the cell, the corners fall outside the polygon
        r = L[-1]
        g.face(r, f'glass{room[0]}', 'white', uv=[((p[0] - r[0][0]) / (r[1][0] - r[0][0]), .42 + .58 * (p[2] - zm - .055) / (z1 - zm - .11)) for p in r], k=.95)
        sash(g, x0, x1, z0, zm + .03, ys + .03, wood, cell=room[0], v=(0, .42))
    elif kind == 'sash':
        hung(g, x0, x1, z0, z1, ys, wood, room)
    elif kind == 'french':
        zt = z1 - .5
        xm = (x0 + x1) / 2
        sash(g, x0, x1, zt - .02, z1, ys, wood, cell=room, v=(.76, 1))
        for a, b, u in ((x0, xm, (0, .5)), (xm, x1, (.5, 1))):
            sash(g, a, b, z0 + .5, zt + .01, ys + .012, wood, cell=room, v=(0, .76), u=u)
            panel(g, a, b, z0, z0 + .5, ys + .012, wood, .05)
    else:       # triple: a wide fixed light between two sashes
        a, b = x0 + (x1 - x0) * .29, x1 - (x1 - x0) * .29
        for p, r, u in ((x0, a, (0, .29)), (b, x1, (.71, 1))):
            hung(g, p, r, z0, z1, ys, wood, room, .5, .05, u)
        for p in (a, b):
            box(g, p - .035, p + .035, ys - .025, ys + .07, z0, z1, wood, .01, skip='btd', cell=JOIN)
        v = 1 - .42 / (z1 - z0)
        sash(g, a, b, z1 - .42, z1, ys, wood, cell=room, v=(v, 1), u=(.29, .71))
        sash(g, a, b, z0, z1 - .42, ys, wood, cell=room, v=(0, v), u=(.29, .71))
    if o.get('shut'):
        sw = min(.42, (x1 - x0) * .54)
        shutter_leaf(g, x0 - w - .02 - sw, x0 - w - .02, z0 - .02, z1 + .02, y, o['shut'])
        shutter_leaf(g, x1 + w + .02, x1 + w + .02 + sw, z0 - .02, z1 + .02, y, o['shut'])
    if o.get('grille'):
        grille(g, x0, x1, z0, z1, y, o['grille'])


def panel(g, x0, x1, z0, z1, y, col, stile=.07, rec=.03, cell=JOIN, field=True):
    """Frame-and-panel joinery: recessed bed with a raised field."""
    c = min(rec * .8, .03)
    L = [rect(x0, x1, z0, z1, y), rect(x0 + stile, x1 - stile, z0 + stile, z1 - stile, y), rect(x0 + stile + c, x1 - stile - c, z0 + stile + c, z1 - stile - c, y + rec)]
    ks = [1, 'p']
    if field and min(x1 - x0, z1 - z0) > .3:
        s = stile + c + .05
        L += [rect(x0 + s, x1 - s, z0 + s, z1 - s, y + rec), rect(x0 + s + .02, x1 - s - .02, z0 + s + .02, z1 - s - .02, y + rec - .018)]
        ks += [.88, 'e']
    # the upper bevel of a recess lies in shade, the lower one catches the sun
    loft(g, L, col, [k if k != 'p' else .62 for k in ks], cell)
    g.face(L[-1], cell, col, k=1.05)


def door(g, q, c):
    x0, x1, z0, z1, y, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['o']
    col = SHOP.get(o.get('col'), 'wood_mid')
    trim = c['trim']
    if not g.detail:
        g.face(rect(x0 - .16, x1 + .16, z0 - .1, z1 + .18, y - .025), 'plain', trim)
        g.face(rect(x0, x1, z0, z1, y - .05), f"door{o.get('door', 0)}", col, uv=[(0, 0), (1, 0), (1, 1), (0, 1)], k=.8)
        return
    d = o.get('deep', .32)
    surround(g, x0, x1, z0, z1, y, trim, w=.13, head=.04, proj=.08, d=d)
    if o.get('hood'):
        zt = z1 + .23
        sweep(g, [(x0 - .3, y), (x1 + .3, y)], [(0, zt), (.24, zt), (.27, zt + .04), (.36, zt + .07), (.36, zt + .13), (.335, zt + .155), (0, zt + .25)], trim)
        for x in (x0 - .2, x1 + .06):
            bracket(g, x, y, .25, zt, .42, .14, trim)
    box(g, x0 - .02, x1 + .02, y - .05, y + d, z0 - .17, z0, 'step', .02)
    yd = y + d - .05
    zt = z1
    if o.get('tr'):
        zt = z1 - .45
        sash(g, x0, x1, zt, z1, yd, col, .06)
    f = .06
    loft(g, [rect(x0, x1, z0, zt, yd), rect(x0 + f, x1 - f, z0, zt - f, yd), rect(x0 + f, x1 - f, z0, zt - f, yd + .045)], col, [1.05, .65], JOIN, skip=(0,))
    xs = [x0 + f, x1 - f] if not o.get('double') else [x0 + f, (x0 + x1) / 2, x1 - f]
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        u = [(0, 0), (1, 0), (1, 1), (0, 1)] if i == 0 else [(1, 0), (0, 0), (0, 1), (1, 1)]
        leaf = o.get('door', 0)
        g.face(rect(a, b, z0, zt - f, yd + .04), f'door{leaf}', col, uv=u, k=[1.0, 1.0, .82, .82])
        # the painted panes would take the colour of the timber: real glass goes over them
        for ua, ub, va, vb in {1: [(.12, .49, .552, .938), (.515, .885, .552, .938)], 3: [(.172, .432, .465, .922), (.578, .833, .465, .922)]}.get(leaf, ()):
            if i:
                ua, ub = 1 - ub, 1 - ua
            H = zt - f - z0
            pane(g, a + (b - a) * ua, a + (b - a) * ub, z0 + H * va, z0 + H * vb, yd + .03, 1, (.2, .9), .9)


def steps(g, q, gl, col='step'):
    """Stone steps of a house door down to the sloping pavement."""
    f = flight(q, gl)
    o = q['o']
    if not g.detail:
        if len(f) > 1:
            g.box(min(b[0] for b in f), max(b[1] for b in f), min(b[2] for b in f), q['y'], q['z0'] - 1.4, f[len(f) // 2][4], 'stone', col, skip='bd')
        return
    col = o.get('steps', col)
    for x0, x1, y0, y1, z in f:
        n = .02
        zg = min(gl(x0), gl(x1))
        if z - zg > .7:
            g.box(x0 + .015, x1 - .015, y0 + .015, y1, zg - .3, z - .055, 'stone', col, skip='bdt', k=.55)
            rows = round((z - .055 - zg) / .28)
            h = (z - .055 - zg) / rows
            for r in range(rows):
                a, m = zg + h * r - (.3 if r == 0 else 0), x0 + (x1 - x0) * (.36 if r % 2 else .62)
                for p, q2 in ((x0, m), (m, x1)):
                    box(g, p, q2, y0, y1, a, zg + h * (r + 1), col, .018, skip='bt' + ('r' if p == x0 else 'l'), cell='stone', k=.88 + .05 * g.rng.random())
        else:
            g.box(x0, x1, y0, y1, zg - .3, z - .055, 'stone', col, skip='bdt', k=.9)
        box(g, x0 - n, x1 + n, y0 - n, y1, z - .055, z, col, .016, skip='b', cell='stone', k=1.06)
    if o.get('cheek') and f:     # the sloping block beside the steps
        a, b, y = f[0][1] + .02, f[0][1] + .3, q['y']
        y1, z1, zb = f[-1][2] - .1, q['z0'], gl(b) - .3
        zf = z1 - .24
        for pts, n, k in (([(b, y, zb), (b, y1, zb), (b, y1, zf), (b, y, z1)], (1, 0, 0), .95), ([(a, y1, zb), (b, y1, zb), (b, y1, zf), (a, y1, zf)], (0, -1, 0), 1),
                          ([(a, y1, zf), (b, y1, zf), (b, y, z1), (a, y, z1)], (0, -.3, 1), 1.12), ([(a, y, zb), (a, y1, zb), (a, y1, zf), (a, y, z1)], (-1, 0, 0), .9)):
            g.face(pts, 'stone', col, nrm=n, k=k)
    if o.get('step') in ('left', 'right') and len(f) > 1:
        s = -1 if o['step'] == 'left' else 1
        yy = q['y'] - .09 if o.get('rail') == 'wall' else -1.0
        land, last = f[0], f[-1]
        xa = land[1] - .1 if s < 0 else land[0] + .1        # far end of the landing
        xb = land[0] if s < 0 else land[1]
        xe = last[0] + .1 if s < 0 else last[1] - .1
        up = .92
        top = [(xb, yy, land[4] + up), (xe, yy, last[4] + up)]
        if yy < -.5:
            top = [(xa, q['y'] - .02, land[4] + up), (xa, yy, land[4] + up)] + top
        else:
            top = [(xb - s * .25, yy + .1, land[4] + up + .02), (xb - s * .12, yy, land[4] + up + .02)] + top
        end = [(xe + s * .12, yy, last[4] + up - .04), (xe + s * .16, yy, last[4] + up - .14), (xe + s * .15, yy, last[4] - .1)]
        g.tube(top + end, .024, 6, col='iron')
        posts = [((b[0] + b[1]) / 2, b[4]) for b in f[1:]]
        for i, (x, z) in enumerate(posts):
            t = (x - xb) / (xe - xb)
            zt = land[4] + up + (last[4] - land[4]) * t
            g.tube([(x, yy, z - .02), (x, yy, zt)], .015, 4, col='iron')
        if yy < -.5:
            n = 5
            for i in range(n + 1):
                x = xa + (xb - xa) * i / n
                g.tube([(x, yy, land[4] - .02), (x, yy, land[4] + up)], .015, 4, col='iron')
            g.tube([(xa, yy / 2, land[4] - .02), (xa, yy / 2, land[4] + up)], .015, 4, col='iron')
            g.tube([(xa, yy, land[4] + .45), (xb, yy, land[4] + .45), (xe, yy, last[4] + .45)], .012, 4, col='iron')




# ---- cumba, balcony -----------------------------------------------------------------------------------------------------
def timber(g, x0, x1, z0, z1, y, col, k=1.0, boards=1, up=None):
    """Planks in the plane y, their grain along the longer side unless `up` says so (the 'wood' cell has 14 lying boards)."""
    w, h = x1 - x0, z1 - z0
    up = h > w if up is None else up
    l = min((h if up else w) / 2, 1)
    i, s = g.rng.randrange(15 - boards), g.rng.random() * (1 - l)
    a, b = (i + .1) / 14, (i + boards - .1) / 14
    g.face(rect(x0, x1, z0, z1, y), 'wood', col, uv=[(s, b), (s, a), (s + l, a), (s + l, b)] if up else [(s, a), (s + l, a), (s + l, b), (s, b)], k=k)


def coffer(g, x0, x1, z0, z1, col, stile=.09, rec=.06):
    """Deep framed panel in the plane y = 0: planed stiles and rails, worn edges, an upright boarded field."""
    a, b, c, d = x0 + stile, x1 - stile, z0 + stile, z1 - stile
    for r in ((x0, a, z0, z1), (b, x1, z0, z1), (a, b, z0, c), (a, b, d, z1)):
        timber(g, *r, 0, col)

    def L(o, y): return rect(a + o, b - o, c + o, d - o, y)
    loft(g, [L(0, 0), L(.018, .012), L(.018, rec)], col, ['E', 'r'], 'wood')
    f = .06
    if min(b - a, d - c) < .3:
        timber(g, a + .018, b - .018, c + .018, d - .018, rec, col, .82)
        return
    loft(g, [L(.018, rec), L(f, rec), L(f + .025, rec - .03)], col, [.68, 'E'], 'wood')
    f += .025
    timber(g, a + f, b - f, c + f, d - f, rec - .03, col, 1.04, max(2, round((b - a) / .14)), up=True)


def cumba(g, q):
    """Timber bay: moulded base on brackets, panelled apron, sash windows on all sides, frieze, cornice, hipped cap."""
    x0, x1, z0, z1, y, p, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['proj'], q['o']
    col, cap = o.get('wood', 'wood'), o.get('cap', mix(o.get('wood', 'wood'), 'wood_warm', .45))
    a = o.get('cant', 0)
    path = [(x0, y), (x0 + a, y - p), (x1 - a, y - p), (x1, y)]
    H = z1 - z0
    zp, zw, zh, zc = z0 + .16, z0 + .16 + H * .27, z1 - .5, z1 - .24     # apron, windows, frieze, cornice
    zl, zt = zw + .07, zh
    g.face([(*v, z0) for v in path], JOIN, col, nrm=(0, 0, -1), k=.55)
    if g.detail:
        sweep(g, path, [(0, z0), (.03, z0), (.07, z0 + .04), (.07, z0 + .1), (.03, z0 + .13), (0, zp)], col, 'wood', caps=False)
        sweep(g, path, [(0, zw - .02), (.06, zw), (.075, zw + .015), (.075, zw + .05), (.05, zw + .065), (0, zw + .07)], col, 'wood', caps=False, k=1.16)
        sweep(g, path, [(0, zh), (.045, zh + .01), (.05, zh + .05), (0, zh + .06)], col, 'wood', caps=False, k=1.12)
        sweep(g, path, [(0, zc), (.035, zc), (.045, zc + .06), (.1, zc + .11), (.1, zc + .15), (.15, zc + .19), (.16, zc + .205), (.16, z1 - .015), (.145, z1)], col, 'wood', caps=False, k=1.12)
    lit = None
    for i, (s, e) in enumerate(zip(path, path[1:])):
        w, t = math.dist(s, e), .12
        n = max(1, round((w - .1) / .82)) if i == 1 else 1
        xs = [t + (w - 2 * t + .1) * j / n for j in range(n + 1)]
        holes = [(b, d - .1) for b, d in zip(xs, xs[1:])]
        with at(g, s[0], s[1], 0, math.atan2(e[1] - s[1], e[0] - s[0])):
            i0 = len(g.v)
            if not g.detail:
                g.face(rect(0, w, z0, z1, 0), JOIN, col, uv=[(0, 0), (.9, 0), (.9, 1), (0, 1)], k=1.3)
            else:
                for j in range(n):
                    coffer(g, w * j / n, w * (j + 1) / n, zp, zw - .02, col)
                    coffer(g, w * j / n, w * (j + 1) / n, zh + .06, zc, col, .05, .035)
                edge = [0] + [v for h in holes for v in h] + [w]
                for b, d in zip(edge[::2], edge[1::2]):          # posts and mullions
                    timber(g, b, d, zl, zt, 0, col)
                for b, d in ((0, .085), (w - .085, w)):          # battens at the corners
                    loft(g, [rect(b, d, zp, zc, 0), rect(b, d, zp, zc, -.022), rect(b + .014, d - .014, zp, zc, -.034)], col, [.85, 'E'], 'wood', skip=(0, 2))
                    timber(g, b + .014, d - .014, zp, zc, -.034, col, 1.06)
            for b, d in holes:
                room = home(g, (b + d) / 2, 0, zl, lit)
                lit = room[0] in LIT                             # one room behind all of them
                if not g.detail:
                    pane(g, b, d, zl, zt, -.03, room, k=.85)
                    continue
                m = .032
                loft(g, [rect(b - m, d + m, zl, zt, 0), rect(b - m + .01, d + m - .01, zl, zt, -.02), rect(b, d, zl, zt, -.02)], col, ['E', 1.12], 'wood', skip=(0, 2))
                loft(g, [rect(b, d, zl, zt, -.02), rect(b, d, zl, zt, .09)], col, ['r'], 'wood')
                hung(g, b, d, zl, zt, .05, mix(col, 'wood_mid', .6), room, .5, .045)
            # the front is the lit side of the box, so that it keeps its form in the shade of the street
            tint(g, i0, lambda *_, f=1.08 if i == 1 else .9: (f, f, f))
    if g.detail:
        for v in path[1:3]:
            g.tube([(v[0], v[1] - .018, zp), (v[0], v[1] - .018, zc)], .026, 5, JOIN, col, k=1.45)
    # cap: low hip against the wall, with a thin lip
    ov = .155
    e = [(x0 - ov, y), (x0 + a - (ov if not a else ov * .55), y - p - ov), (x1 - a + (ov if not a else ov * .55), y - p - ov), (x1 + ov, y)]
    r0, r1 = (x0 + (x1 - x0) * .27, y), (x1 - (x1 - x0) * .27, y)
    zl = z1 + (.035 if g.detail else 0)
    if g.detail:
        for b, d in zip(e, e[1:]):
            g.face([(*b, z1 - .01), (*d, z1 - .01), (*d, zl), (*b, zl)], JOIN, cap, k=1.42)
    zr = z1 + CAP
    for f in ([(*e[0], zl), (*e[1], zl), (*r0, zr)], [(*e[1], zl), (*e[2], zl), (*r1, zr), (*r0, zr)], [(*e[2], zl), (*e[3], zl), (*r1, zr)]):
        g.face(f, JOIN, cap, nrm=(0, -.1, 1), k=[1.05, 1.05, .92, .92][:len(f)])
    if g.detail:
        for b, d in ((e[1], r0), (e[2], r1)):
            g.tube([(*b, zl + .005), (*d, zr)], .024, 4, JOIN, cap, k=1.35)
        n = 2 if x1 - x0 < 2.3 else 3
        for i in range(n):
            x = x0 + a * .6 + .12 + (x1 - x0 - a * 1.2 - .24 - .15) * i / (n - 1)
            bracket(g, x, y, p * .82, z0, o.get('br', .62), .15, col, 'wood', 1.08)


def railing(g, path, z, h=.95, gap=.13):
    """Thin iron balustrade along a plan path."""
    if not g.detail:
        for a, b in zip(path, path[1:]):
            g.tube([(*a, z + h), (*b, z + h)], .03, col='iron')
        return
    g.tube([(*p, z + h) for p in path], .024, 5, col='iron')
    g.tube([(*p, z + .1) for p in path], .017, 4, col='iron')
    g.tube([(*p, z + h - .13) for p in path], .012, 4, col='iron')
    for a, b in zip(path, path[1:]):
        L = math.dist(a, b)
        n = max(1, round(L / gap))
        for i in range(n):
            x, yy = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
            g.tube([(x, yy, z), (x, yy, z + h)], .02 if i == 0 else .0095, 4, col='iron')


def balcony(g, q, c):
    x0, x1, z, y, p = q['x0'], q['x1'], q['z0'], q['y'], q['proj']
    path = [(x0, y), (x0, y - p), (x1, y - p), (x1, y)]
    t = .2
    sweep(g, path, [(0, z - t), (.02, z - t + .02), (.02, z - .1), (.06, z - .06), (.06, z - .015), (.045, z)], c['trim'], caps=False)
    g.face([(v[0] + .045 * s, v[1] - (.045 if i in (1, 2) else 0), z) for i, (v, s) in enumerate(zip(path, (-1, -1, 1, 1)))], 'plain', 'step', nrm=(0, 0, 1))
    g.face([(*v, z - t) for v in path], 'plain', c['col'], nrm=(0, 0, -1), k=.8)
    n = 2 if x1 - x0 < 2.6 else 3
    for i in range(n):
        bracket(g, x0 + .15 + (x1 - x0 - .3 - .18) * i / (n - 1), y, p * .75, z - t, .42, .14, c['trim'])
    i = .03
    railing(g, [(x0 + i, y), (x0 + i, y - p + i), (x1 - i, y - p + i), (x1 - i, y)], z)


# ---- shops ----------------------------------------------------------------------------------------------------------------
def shopfront(g, q, gl):
    """Timber shopfront: pilasters, panelled stall riser, big panes with a transom row, recessed door, name board."""
    x0, x1, z0, z1, y, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['o']
    col = SHOP.get(o.get('col'), o.get('col', 'wood_warm'))
    xb, xe, za, zd = board(q)
    zb = za - (.07 if 'awn' in o else .1)            # underside of the board zone
    fascia = f"fascia{q['fascia']}"
    da, db = shop_door(q)
    goods = o.get('goods', (6, 7))
    if not g.detail:
        g.face(rect(x0, x1, min(gl(x0), gl(x1)) - .1, z1, y - .03), JOIN, col, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        g.face(rect(xb, xe, za, zd, y - .14), fascia, 'white', uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        for i, (a, b) in enumerate(((x0 + .2, (x0 + x1) / 2 - .05), ((x0 + x1) / 2 + .05, x1 - .2))):
            g.face(rect(a, b, z0 + .5, zb - .1, y - .05), f'glass{goods[i % len(goods)]}', 'white', uv=[(0, 0), (1, 0), (1, 1), (0, 1)], k=.9)
        return
    # reveal of the wall opening and the stone plinth under the shop
    zg = min(gl(x0), gl(x1)) - .4
    box(g, x0 - .03, x1 + .03, y - .05, y + .55, zg, z0, 'step', .02, skip='bd', cell='stone')
    zr = z0 + .5                                     # stall riser
    zt = zb - .48                                    # transom rail
    ys = y + .06                                     # glazing plane
    for x, s in ((x0, 1), (x1 - .2, -1)):            # pilasters with base and capital
        box(g, x, x + .2, y - .05, y + .2, z0, zb, col, .014, skip='btd', cell=JOIN)
        box(g, x - .02, x + .22, y - .075, y + .1, z0, z0 + .26, col, .014, skip='bd', cell=JOIN, k=.96)
        box(g, x - .025, x + .225, y - .085, y + .1, zb - .16, zb, col, .014, skip='bt', cell=JOIN, k=1.05)
    bays = [(a, b) for a, b in ((x0 + .2, da - .02), (db + .02, x1 - .2)) if b - a > .3]
    for a, b in bays:
        panels = max(1, round((b - a) / .8))
        for i in range(panels):
            p, r = a + (b - a) * i / panels, a + (b - a) * (i + 1) / panels
            panel(g, p, r, z0, zr, ys, col, .07, .03)
        box(g, a - .02, b + .02, ys - .09, ys + .06, zr, zr + .07, col, .014, skip='b', cell=JOIN, k=1.08)
        m = max(1, round((b - a) / 1.15))
        for i in range(m):
            p, r = a + (b - a) * i / m, a + (b - a) * (i + 1) / m
            sash(g, p, r, zr + .07, zt, ys, col, .06, goods[i % len(goods)])
            lights = max(1, round((r - p) / .5))
            for j in range(lights):
                s, t = p + (r - p) * j / lights, p + (r - p) * (j + 1) / lights
                sash(g, s, t, zt, zb, ys, col, .045, 0, (.4, 1), (j % 2, 1 - j % 2))
    # door in its recess
    yd = y + .42
    for x, s in ((da - .02, 1), (db + .02, -1)):
        g.face([(x, ys, z0), (x, yd, z0), (x, yd, zb), (x, ys, zb)], JOIN, col, nrm=(s, 0, 0), k=[.95, .6, .55, .8])
    g.face([(da - .02, ys, zb), (db + .02, ys, zb), (db + .02, yd, zb), (da - .02, yd, zb)], JOIN, col, nrm=(0, 0, -1), k=.5)
    sash(g, da - .02, db + .02, zt, zb, yd, col, .06)
    sash(g, da - .02, db + .02, z0 + .62, zt, yd, col, .1)
    panel(g, da - .02, db + .02, z0, z0 + .62, yd, col, .1, .03)
    g.tube([(da + .1, yd - .05, z0 + .85), (da + .1, yd - .05, z0 + 1.3)], .016, 5, col='mustard', k=.8)
    # board zone: frieze box, framed board, cornice
    box(g, x0 - .04, x1 + .04, y - .1, y + .1, zb, z1, col, .015, skip='bt', cell=JOIN)
    f = .05
    loft(g, [rect(xb - f, xe + f, za - f, zd + f, y - .1), rect(xb - f, xe + f, za - f, zd + f, y - .145),
             rect(xb, xe, za, zd, y - .15), rect(xb, xe, za, zd, y - .128)], mix(col, 'wood_warm', .5), [.9, 1.15, .8], JOIN)
    g.face(rect(xb, xe, za, zd, y - .13), fascia, 'white', uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    prof = [(.1, z1 - .03), (.16, z1), (.2, z1 + .015), (.2, z1 + .05), (.185, z1 + .06), (0, z1 + .1)] if 'awn' in o else \
        [(.1, z1 - .05), (.17, z1 + .0), (.24, z1 + .03), (.25, z1 + .045), (.25, z1 + .08), (.235, z1 + .095), (0, z1 + .16)]
    sweep(g, [(x0 - .04, y), (x1 + .04, y)], prof, col, JOIN, k=1.05)
    for i in range(1, shop_steps(q, gl) + 1):
        box(g, da - .1, db + .1, y - TREAD * i, y - TREAD * (i - 1), zg, z0 - (z0 - min(gl(da), gl(db))) * i / (shop_steps(q, gl) + 1), 'step', .02, skip='bd', cell='stone')


SHOP = dict(green=mix('green', 'wood', .35), blue=mix(mix('blue', 'teal', .55), 'wood', .2), teal='teal', red=mix('red', 'wood', .5), wood_warm='wood_warm')


def roller(g, q, c, gl):
    """Closed roller shutter under its box."""
    x0, x1, z0, z1, y = q['x0'], q['x1'], q['z0'], q['z1'], q['y']
    col, hood = mix('pipe', 'iron', .25), mix('iron', 'rose', .22)
    if not g.detail:
        g.face(rect(x0, x1, z0 - .3, z1, y - .03), 'shutter', col, uv=[(0, 0), (1, 0), (1, 1), (0, 1)], k=.9)
        return
    zg = min(gl(x0), gl(x1)) - .3
    surround(g, x0, x1, zg, z1, y, c['trim'], w=.12, head=0, proj=.05, d=.2)
    n = round((z1 - z0) / .1)
    h = (z1 - z0) / n
    for i in range(n):
        z = z0 + h * i
        va, vb = span(z - z0, z - z0 + h, 2.0)
        L = [(y + .15, z), (y + .125, z + h * .35), (y + .125, z + h * .75), (y + .15, z + h)]
        for (ya, za), (yb, zb), k in zip(L, L[1:], (.72, 1.02, 1.18)):
            g.face([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], 'shutter', col, uv=[(0, va), (min(1, (x1 - x0) / 2), va), (min(1, (x1 - x0) / 2), vb), (0, vb)], k=k)
    box(g, x0, x1, y + .05, y + .17, zg, z0, 'step', .01, skip='bd', cell='stone')
    box(g, x0 - .08, x1 + .08, y - .3, y, z1 - .1, z1 + .28, hood, .03, cell='metal')


# ---- roofs ------------------------------------------------------------------------------------------------------------------
def tiles(g, x0, x1, ye, ze, yr, zr, col='roof'):
    """Barrel-tiled slope from the eave (ye, ze) up to the ridge (yr, zr)."""
    L = math.hypot(yr - ye, zr - ze)
    c, s = (yr - ye) / L, (zr - ze) / L

    def P(x, t, h=0.0): return x, ye + c * t - s * h, ze + s * t + c * h
    if not g.detail:
        sheet(g, P, x0, x1, 0, L, 'roof', col, (0, -s, c))
        return
    n = round((x1 - x0) / .3)      # one rib per painted tile column (8 in a cell)
    w = (x1 - x0) / n
    r = w * .37
    arcs = [(math.cos(a) * r, math.sin(a) * r) for a in (math.pi * (1 - i / 4) for i in range(5))]
    ts = seams(0, L, 2.4)
    for i in range(n):
        xc = x0 + w * (i + .5)
        tone = 1 + .09 * (g.rng.random() - .5) * 2
        for a, b in zip(ts, ts[1:]):
            va, vb = span(a, b, 2.4)
            ua, ub = i % 8 / 8, (i % 8 + 1) / 8

            def u(x): return ua + (ub - ua) * (x - xc + w / 2) / w
            for p, q in zip(arcs, arcs[1:]):
                ns = [norm((v[0], -s * v[1], c * v[1])) for v in (p, q)]
                f = [P(xc + p[0], a, p[1]), P(xc + q[0], a, q[1]), P(xc + q[0], b, q[1]), P(xc + p[0], b, p[1])]
                g.face(f, 'roof', col, uv=[(u(xc + p[0]), va), (u(xc + q[0]), va), (u(xc + q[0]), vb), (u(xc + p[0]), vb)], k=tone, normals=[ns[0], ns[1], ns[1], ns[0]])
            for p, q in ((xc - w / 2, xc - r), (xc + r, xc + w / 2)):
                g.face([P(p, a), P(q, a), P(q, b), P(p, b)], 'roof', col, uv=[(u(p), va), (u(q), va), (u(q), vb), (u(p), vb)], k=.72)
        # tile mouths at the eave: a lit rim round a dark hollow
        g.face([P(xc + p[0], 0, p[1]) for p in arcs], 'plain', col, nrm=(0, -1, 0), k=.62)


OVER, PITCH = .42, .42                                  # eave overhang and slope of the tiled roofs


def roof_line(yf, yb, z):
    """Top edge (y, z) of the flank under a tiled roof whose eaves lie at z."""
    yr = (yf + yb) / 2
    zr = z + (yr - yf + OVER) * PITCH
    return [(yf, z + OVER * PITCH - .02), (yr, zr), (yb, zr - (yb - yr) * PITCH)]


def tile_roof(g, w, yf, yb, z, x0=0.0, wood='wood_mid', gutter=True):
    """Double-pitched roof with the ridge along the street."""
    over, pitch = OVER, PITCH
    _, (yr, zr), _ = roof_line(yf, yb, z)
    ye, ze = yf - over, z - .02
    tiles(g, x0, x0 + w, ye, ze, yr, zr)
    L = math.hypot(yb + .2 - yr, (yb + .2 - yr) * pitch)
    cb, sb = (yb + .2 - yr) / L, (yb + .2 - yr) * pitch / L
    sheet(g, lambda x, t: (x, yr + cb * t, zr - sb * t), x0, x0 + w, 0, L, 'roof', 'roof', (0, sb, cb))
    if g.detail:
        g.tube([(x0 + w * i / 3, yr, zr - .01) for i in range(4)], .11, 6, 'roof', 'roof', caps=True, k=.95)
    for x, s in ((x0, -1), (x0 + w, 1)):
        g.face([(x, yf, z - .09), (x, yf, z + over * pitch - .02), (x, ye, ze), (x, ye, ze - .09)], 'wood', wood, nrm=(s, 0, 0))
    # boarded soffit on rafter tails, gutter
    g.face([(x0, ye + .02, ze - .07), (x0 + w, ye + .02, ze - .07), (x0 + w, yf, z - .09), (x0, yf, z - .09)], 'wood', wood, nrm=(0, 0, -1), k=.75)
    g.face([(x0, ye, ze - .09), (x0 + w, ye, ze - .09), (x0 + w, ye, ze), (x0, ye, ze)], 'wood', wood, nrm=(0, -1, 0))
    if not g.detail:
        return
    n = round(w / .55)
    for i in range(n + 1):
        x = x0 + .04 + (w - .15) * i / n
        box(g, x, x + .07, ye + .05, yf, z - .19, z - .085, wood, .008, skip='bt', cell='wood', k=.95)
    if gutter:
        r, yg, zg = .075, ye - .045, ze - .02
        ring = [(yg + r * math.cos(a), zg - r * math.sin(a)) for a in (math.pi * i / 5 for i in range(6))]
        for (ya, za), (yc, zc) in zip(ring, ring[1:]):
            n0, n1 = norm((0, ya - yg, za - zg)), norm((0, yc - yg, zc - zg))
            for a, b in zip(seams(x0, x0 + w, 2), seams(x0, x0 + w, 2)[1:]):
                g.face([(a, ya, za), (b, ya, za), (b, yc, zc), (a, yc, zc)], 'metal', 'pipe', normals=[n0, n0, n1, n1], nrm=add(n0, n1), k=1.05)
        for x, s in ((x0, -1), (x0 + w, 1)):
            g.face([(x, a, b) for a, b in ring], 'metal', 'pipe', nrm=(s, 0, 0))
        g.tube([(x0, yg - r, zg), (x0 + w, yg - r, zg)], .014, 4, col='pipe', k=1.2)


def gable_roof(g, w, yf, yb, z, rise, col, c, over=.3):
    """Ridge at right angles to the street: a triangular front with a raking cornice and tiled verges."""
    m = w / 2
    s = rise / m

    def zz(x): return z + rise - abs(x - m) * s
    a, b = m - .32, m + .32
    z0, z1 = z + .25, z + .25 + .85
    if g.detail:
        wall_poly = [[(0, z), (a, z), (a, zz(a)), (0, zz(0))], [(b, z), (w, z), (w, zz(w)), (b, zz(b))], [(a, z), (b, z), (b, z0), (a, z0)],
                     [(a, z1), (m, z1), (m, zz(m)), (a, zz(a))], [(m, z1), (b, z1), (b, zz(b)), (m, zz(m))]]
        for f in wall_poly:
            f = [v for i, v in enumerate(f) if v != f[i - 1]]
            g.face([(x, yf, h) for x, h in f], 'plaster', col, nrm=(0, -1, 0))
        window(g, dict(x0=a, x1=b, z0=z0, z1=z1, y=yf, o=dict(sur=.1)), c)
    else:
        g.face([(0, yf, z), (w, yf, z), (m, yf, z + rise)], 'plaster', col, nrm=(0, -1, 0))
        pane(g, a, b, z0, z1, yf - .04, home(g, m, yf, z0), col=FAR_GLASS)
    L = math.hypot(m, rise)
    e = .12
    for sx in (-1, 1):
        # slope: u from front to back, t from the ridge down
        def P(u, t): return m + sx * t * m / L, yf - over + u, z + rise + .1 - t * rise / L
        sheet(g, P, 0, yb - yf + over, 0, L + e, 'roof', 'roof', (sx * rise, 0, m))
        x1, zt = m + sx * (m + e * m / L), z + .1 - e * rise / L
        # verge: soffit, raking board and a row of cover tiles
        g.face([(m, yf - over, z + rise), (x1, yf - over, zt - .1), (x1, yf, zt - .1), (m, yf, z + rise)], 'plain', c['trim'], nrm=(-sx * rise, 0, -m), k=.85)
        g.face([(m, yf - over, z + rise - .02), (x1, yf - over, zt - .12), (x1, yf - over, zt), (m, yf - over, z + rise + .1)], 'plain', c['trim'], nrm=(0, -1, 0))
        if g.detail:
            n = round(L / .3)
            for i in range(n):
                p, r = P(.06, (L + e) * i / n), P(.06, (L + e) * (i + 1) / n + .03)
                g.tube([add(p, (0, 0, .03)), add(r, (0, 0, .05))], [.075, .095], 6, 'roof', 'roof', caps=True, k=.92 + .16 * g.rng.random())
            g.tube([(x1 - sx * .02, yf - over, zt - .02), (x1 - sx * .02, yb, zt - .02)], .07, 6, col='pipe', caps=True)


def flat_roof(g, poly, z, hp, trim, cornice=.16, front=None):
    """Roof deck behind a parapet. poly: plan, counter-clockwise from above; front: the path that gets the cornice.
    z: top of the coping."""
    o = .07
    sweep(g, poly, [(0, z - .13), (o - .02, z - .13), (o, z - .11), (o, z - .02), (o - .02, z), (-.24, z), (-.24, z - hp)], trim, closed=True)
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    W, Dp = max(xs) - min(xs), max(ys) - min(ys)
    g.face([(p[0], p[1], z - hp + .01) for p in poly], 'plain', mix('stone', 'rose', .25), nrm=(0, 0, 1), k=.85,
           uv=[((p[0] - min(xs)) / W, (p[1] - min(ys)) / Dp) for p in poly])
    if front and cornice:
        zc = z - hp - .05
        c = cornice
        sweep(g, front, [(0, zc - .2), (.04, zc - .2), (.05, zc - .12), (c * .7, zc - .05), (c * .7, zc - .02), (c, zc + .02), (c, zc + .07), (c - .02, zc + .09), (0, zc + .12)], trim)


def chimney(g, x, y, z, h=1.2, w=.5, col='sand'):
    g.box(x, x + w, y, y + w * .8, z - 1.2, z + h, 'plaster', col, skip='d')
    if not g.detail:
        return
    box(g, x - .06, x + w + .06, y - .06, y + w * .8 + .06, z + h, z + h + .1, 'trim_shade', .02, skip='')
    for d in (.14, w - .14):
        g.lathe(x + d, y + w * .4, z + h + .1, [(.09, 0), (.075, .22), (.1, .25), (.1, .3), (0, .3)], 8, 'plain', 'terracotta')


# ---- pipes -------------------------------------------------------------------------------------------------------------------
def pipe(g, x, st, gl, start, off=.075):
    """Rainwater pipe down the facade: from (y, z) `start`, round every overhang, with a shoe at the pavement."""
    if not g.detail:
        return
    r = .05
    pts = [start]
    for s in reversed(st):
        yy = s['y'] - off
        if abs(pts[-1][0] - yy) > .02:
            z = min(pts[-1][1] - .05, s['z1'] - .16)
            pts += [(pts[-1][0], z), (yy, z - max(.12, abs(pts[-1][0] - yy) * .7))]
    zg = gl(x)
    pts += [(pts[-1][0], zg + .2), (pts[-1][0] - .12, zg + .08)]
    g.tube([(x, a, b) for a, b in pts], r, 7, col='pipe')
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        if ya == yb and za - zb > .8:
            for z in seams(zb + .3, za - .2, 9, 1.6):
                g.tube([(x, ya, z), (x, ya, z + .055)], .064, 7, col='pipe', caps=True, k=1.12)


def extra(g, e, st):
    """Small fixtures of a facade: ('meter', x, z), ('box', x, z) and ('cable', [(x, z), ...]) conduits on the wall."""
    if not g.detail:
        return
    kind, *a = e

    def y(z): return next((s['y'] for s in st if z < s['z1']), st[-1]['y'])
    if kind == 'meter':
        x, z = a
        box(g, x, x + .42, y(z) - .2, y(z), z, z + .5, 'offwhite', .03, k=.93)
        g.face(rect(x + .09, x + .3, z + .2, z + .4, y(z) - .205), 'glass1', 'white', uv=[(0, 0), (1, 0), (1, 1), (0, 1)], k=.8)
        g.tube([(x + .33, y(z) - .1, z + .02), (x + .33, y(z) - .1, z - .3), (x + .27, y(z) - .1, z - .42), (x + .12, y(z) - .08, z - .46), (x + .02, y(z) - .05, z - .4), (x - .02, y(z) - .03, z - .25)], .026, 6, col='iron')
    elif kind == 'box':
        x, z = a
        box(g, x - .09, x + .09, y(z) - .08, y(z), z - .1, z + .1, 'pipe', .02)
    else:
        pts = [(x, y(z) - .035, z) for x, z in a[0]]
        g.tube(pts, .021, 4, col=mix('pipe', 'trim', .3))
        for (x, yy, z), (x2, _, z2) in zip(pts[1:], pts[2:]):
            if math.dist((x, z), (x2, z2)) > .5:
                g.tube([(x, yy, z - .02), (x, yy, z + .02)], .033, 4, col='iron', caps=True)


# ---- facades and houses --------------------------------------------------------------------------------------------------------
def plinth(g, items, w, gl, y, h, col, a=0.0):
    """Painted base that follows the slope, interrupted at doors and shops."""
    gaps = sorted((q['x0'] - m, q['x1'] + m) for q in items for m in [dict(d=.13, s=.03, v=.12).get(q['t'])] if m)
    o = .045
    for b, nxt in [*gaps, (w, w)]:
        if b - a > .05:
            for p, q in zip(seams(a, b, 2, 1), seams(a, b, 2, 1)[1:]):
                zp, zq = gl(p), gl(q)
                g.face([(p, y - o, zp - .35), (q, y - o, zq - .35), (q, y - o, zq + h), (p, y - o, zp + h)], 'plaster', col, k=[.86, .86, 1, 1])
                g.face([(p, y - o, zp + h), (q, y - o, zq + h), (q, y, zq + h + .04), (p, y, zp + h + .04)], 'plaster', col, k=1.08)
            for x, s in ((a, -1), (b, 1)):
                g.face([(x, y - o, gl(x) - .35), (x, y, gl(x) - .35), (x, y, gl(x) + h + .04), (x, y - o, gl(x) + h)], 'plaster', col, nrm=(s, 0, 0))
        a = nxt


def pilaster(g, x, y, z0, z1, col, w=.3, o=.06):
    """Flat corner strip with base and capital."""
    box(g, x, x + w, y - o, y, z0, z1, col, .015, skip='btd', cell='plaster')
    for a, b, e in ((z0, z0 + .55, .03), (z1 - .42, z1 - .36, .03), (z1 - .3, z1, .035)):
        box(g, x - .01, x + w + .01, y - o - e, y, a, b, col, .015, skip='b')


def facade(g, st, w, gl, c, ext=(0.0, 0.0), step=.6):
    """All storeys of one frontage 0..w. ext: how far juts run past the ends (mitred corners of the corner houses);
    step: mesh of the walls."""
    col = c['col']
    for i, s in enumerate(st):
        y, z0, z1 = s['y'], s['z0'], s['z1']
        jut = y / -.5 if y < 0 else 0
        xa, xb = -ext[0] * jut, w + ext[1] * jut
        up = st[i + 1] if i + 1 < len(st) else None
        occ, holes = [], []
        if up and up['y'] < y - .05:
            occ.append((xa, xb, z1, .3))
        elif up:
            occ.append((xa, xb, z1 - .1, .1))
            occ += [(q['x0'], q['x1'], z1 - (0 if q['t'] != 'b' else .2), .3) for q in up['items'] if q['t'] in 'cby']
        else:
            occ.append((xa, xb, z1 - (.1 if c['roof'] == 'tile' else .55), .26 if c['roof'] == 'tile' else .12))
        occ += [(q['x0'], q['x1'], q['z0'], .16) for q in s['items'] if q['t'] == 'c']
        occ += [(q['x0'] - .1, q['x1'] + .1, q['z0'] - .13, .13) for q in s['items'] if q['t'] == 'w' and q['z0'] > z0 + .4]
        for q in s['items']:
            if q['t'] == 'w':
                holes.append((q['x0'], q['x1'], q['z0'], q['z1']))
            elif q['t'] == 'd':
                holes.append((q['x0'], q['x1'], q['z0'] - .15, q['z1']))
            elif q['t'] == 's':
                holes.append((q['x0'], q['x1'], -9, q['z1']))
            elif q['t'] == 'v':
                holes.append((q['x0'], q['x1'], -9, q['z1']))
            elif q['t'] == 'y':
                holes.append((q['x0'], q['x1'], z0 - .5, q['z1']))
            elif q['t'] == 'c':
                holes.append((q['x0'] + .12, q['x1'] - .12, q['z0'] + .1, q['z1'] - .1))
        bottom = min(gl(0), gl(w), gl(w / 2)) - .4 if i == 0 else z0
        wall(g, xa, xb, bottom, z1, y, col, holes if g.detail else [], occ, gl if i == 0 else None, top=0 if up else .04, step=step)
        for q in s['items']:
            draw(g, q, s, c, gl)
    if g.detail and c.get('plinth'):
        plinth(g, st[0]['items'], w, gl, st[0]['y'], c['plinth'], mix(col, DARK, .35))


def draw(g, q, s, c, gl):
    t = q['t']
    if t == 'w':
        window(g, q, c)
        if q['o'].get('arch') and g.detail:      # spandrels between the square hole and the round head
            r, xc = q['w'] / 2, q['x']
            zs = q['z1'] - r
            for sx in (-1, 1):
                p = [(xc + sx * r * math.cos(math.pi / 2 * i / 4), q['y'], zs + r * math.sin(math.pi / 2 * i / 4)) for i in range(5)]
                for a, b in zip(p, p[1:]):
                    g.face([(xc + sx * r, q['y'], q['z1']), a, b], 'plaster', c['col'], nrm=(0, -1, 0))
    elif t == 'd':
        door(g, q, c)
        steps(g, q, gl)
    elif t == 's':
        shopfront(g, q, gl)
    elif t == 'v':
        roller(g, q, c, gl)
    elif t == 'c':
        cumba(g, q)
    elif t == 'b':
        balcony(g, q, c)
    elif t == 'y':
        bay(g, q, c)


def bay(g, q, c):
    """Plastered bay (a stretch of the storey standing forward on corbels)."""
    x0, x1, z0, z1, p, y = q['x0'], q['x1'], q['z0'], q['z1'], q['proj'], q['y']
    w = x1 - x0
    inner = [dict(r, y=0) for r in q['inner']]
    for x, yaw, sg in ((x0, -math.pi / 2, 0), (x1, math.pi / 2, 1)):
        with at(g, x, y - (p if sg else 0), 0, yaw):
            wall(g, 0, p, z0, z1, 0, c['col'], occ=[(0, p, z1 - .1, .25)])
    with at(g, x0, y - p, 0):
        wall(g, 0, w, z0, z1, 0, c['col'], [(r['x0'], r['x1'], r['z0'], r['z1']) for r in inner] if g.detail else [], [(0, w, z1 - .1, .26)])
        for r in inner:
            window(g, r, c)
    path = [(x0, y), (x0, y - p), (x1, y - p), (x1, y)]
    for x in (x0 + .012, x1 - .012):
        bead(g, x, y - p + .012, z0, z1, c['col'])
    g.face([(*v, z0) for v in path], 'plain', c['col'], nrm=(0, 0, -1), k=.75)
    sweep(g, path, [(0, z0), (.05, z0), (.08, z0 + .03), (.08, z0 + .15), (.05, z0 + .18), (0, z0 + .2)], c['trim'], caps=False)
    sweep(g, path, [(0, z1 - .16), (.05, z1 - .14), (.1, z1 - .06), (.1, z1 - .02), (.08, z1), (0, z1)], c['trim'], caps=False)
    e, r = .16, .42
    tiles(g, x0 - e, x1 + e, y - p - e, z1, y, z1 + r)
    for x, sg in ((x0 - e, -1), (x1 + e, 1)):
        g.face([(x, y - p - e, z1), (x, y, z1), (x, y, z1 + r)], 'plain', c['trim'], nrm=(sg, 0, 0))
    n = max(2, round(w / 1.3) + 1)
    for i in range(n):
        bracket(g, x0 + .1 + (w - .35) * i / (n - 1), y, p * .9, z0, .66, .15, c['trim'])


def band(g, path, z, c, o=.09, h=.25, k=1.0):
    """String course."""
    sweep(g, path, [(0, z - h / 2), (o - .02, z - h / 2), (o, z - h / 2 + .02), (o, z + h / 2 - .025), (o - .025, z + h / 2), (0, z + h / 2 + .02)], c['trim'], k=k)


def side_wall(g, x, y0, y1, z0, z1, right, col, own, items=(), c=None, slit=None, wins=(), dirt=(), roof=None, gl=None, base=0):
    """Wall across the plot at local x, facing right or left. The stretch next to the street carries the front's paint;
    a side with items (an open end) is painted all over. slit: sill height of a narrow window in the return.
    wins, dirt: windows and stains of a flank by depth; roof: line (y, z) that closes the wall under a tiled roof;
    gl: ground beside an open end by depth, base: height of its plinth."""
    t = 1 if right else -1
    x0, x1 = (y0, y1) if right else (-y1, -y0)           # local x = t * depth, so that paint runs on from storey to storey
    dirt = [(t * u, *d) for u, *d in dirt]
    with at(g, x, 0, 0, t * math.pi / 2):
        edge = (x1 if right else x0) if items else t * max(.5, y0)
        items = [dict(q, y=0, x0=m - h, x1=m + h, x=m) for q in items for m, h in [(t * (q['x0'] + q['x1']) / 2, (q['x1'] - q['x0']) / 2)]]
        if slit:
            m = t * (y0 + .42)
            items = [dict(t='w', x0=m - .2, x1=m + .2, z0=slit, z1=slit + 1.5, y=0, o=dict(sur=.09))]
        items += [dict(t='w', x0=t * u - ww / 2, x1=t * u + ww / 2, z0=z, z1=z + h, y=0, o=dict(sur=.08)) for _, u, z, ww, h in wins]
        holes = [(q['x0'], q['x1'], q['z0'] - (.15 if q['t'] == 'd' else 0), q['z1']) for q in items if q['t'] in 'wd'] if g.detail else []
        ground = gl and (lambda v: gl(t * v))
        for a, b, cc in ((x0, edge, own if right else col), (edge, x1, col if right else own)):
            if b - a > .01:
                wall(g, a, b, z0, z1, 0, cc, [h for h in holes if a < h[0] < b], gl=ground, step=.6 if cc is own else 1.0 if dirt else 2.0, dirt=dirt)
        if roof:
            gable(g, sorted((t * v, z) for v, z in roof), z1, lambda v: own if (v < edge) == right else col, holes, dirt, [edge])
        for q in items:
            draw(g, q, None, c, ground or (lambda v: 0))
        if base and g.detail:
            plinth(g, items, x1, ground, 0, base, mix(own, DARK, .4), x0)


def peel(g, x, z, w, h, col):
    """Fallen plaster at the foot of a wall: a ragged edge, thinner towards the bricks, in the plane y = 0 round (x, z)."""
    rnd = random.Random(f'{x:.2f} {z:.2f}')
    n = 22 if g.detail else 8
    P = [(x + math.cos(t) * w / 2 * r, z + math.sin(t) * h / 2 * r) for i in range(n) for t in [math.tau * i / n]
         for r in [(.8 + .22 * math.sin(2 * t + x) + .13 * math.sin(5 * t + z * 3)) * rnd.uniform(.86, 1.12)]]
    tone = mix('terracotta', 'sand', .3)
    if not g.detail:
        for a, b in zip(P, P[1:] + P[:1]):
            g.face([(x, -.05, z), (a[0], -.05, a[1]), (b[0], -.05, b[1])], 'plain', mix(tone, GREY, .4), nrm=(0, -1, 0), k=.8)
        return
    e = .012
    I = [(x + (a - x) * .95, z + (b - z) * .94) for a, b in P]
    for i in range(n):
        j = (i + 1) % n
        s = math.sin(math.tau * (i + .5) / n)
        g.face([(P[i][0], 0, P[i][1]), (P[j][0], 0, P[j][1]), (I[j][0], -e, I[j][1]), (I[i][0], -e, I[i][1])], 'plaster', col, k=.86 - .16 * s, normals=[(0, -1, 0)] * 4)
        g.face([(x, -e, z), (I[i][0], -e, I[i][1]), (I[j][0], -e, I[j][1])], 'plain', mix(GREY, tone, .35), k=[.72, .72 - .16 * s, .72 - .16 * s])

    def ext(zz):
        c = [a[0] + (b[0] - a[0]) * (zz - a[1]) / (b[1] - a[1]) for a, b in zip(I, I[1:] + I[:1]) if (a[1] <= zz) != (b[1] <= zz)]
        return (min(c), max(c)) if c else (0, 0)
    bh, bw = .082, .24
    zz, row = min(b for _, b in I) + .02, 0
    while zz + bh < max(b for _, b in I) - .02:
        (a, b), (c, d) = ext(zz), ext(zz + bh)
        a, b = max(a, c) + .02, min(b, d) - .02
        u = a - bw * (.5 if row % 2 else rnd.uniform(.05, .2))
        while u < b:
            s, t = max(u, a), min(u + bw - .018, b)
            if t - s > .05 and rnd.random() < .8:
                g.face(rect(s, t, zz, zz + bh - .016, -e - .008), 'plain', mix(tone, rnd.choice(('sand', 'wood_warm', 'stone')), rnd.uniform(0, .45)), k=rnd.uniform(.74, 1.0))
            u += bw
        zz, row = zz + bh, row + 1


def advert(g, x, z, w, h, motif, col):
    """Faded painted advert on a party wall: plain shapes, no lettering."""
    i0, layer = len(g.v), [0]

    def put(pts, paint, fade=.3):
        layer[0] += 1
        g.face([(x + a * w, -.008 - .004 * layer[0], z + b * h) for a, b in pts], 'plain', mix(paint, col, fade), nrm=(0, -1, 0))

    def quad(a, b, c, d, paint, fade=.3): put([(a, c), (b, c), (b, d), (a, d)], paint, fade)

    def disc(a, b, r, paint, n=14, t0=0.0, t1=math.tau): put([(a + r * math.cos(t0 + (t1 - t0) * i / n), b + r * w / h * math.sin(t0 + (t1 - t0) * i / n)) for i in range(n + (t1 - t0 < 6))], paint)
    base, frame = ('teal', 'cream') if motif == 'bottle' else ('mustard', 'red')
    quad(-.5, .5, -.5, .5, frame, .4)
    quad(-.465, .465, -.455, .455, base, .35)
    if g.detail:
        if motif == 'bottle':
            disc(-.17, .04, .23, 'mustard')
            put([(-.25, -.4), (-.09, -.4), (-.09, .06), (-.14, .2), (-.2, .2), (-.25, .06)], 'red', .15)
            quad(-.196, -.144, .2, .34, 'red', .15)
            quad(-.25, -.09, -.22, -.04, 'cream')
            for i, b in enumerate((.3, .22, -.22, -.3)):
                quad(.13, .43 - .06 * (i % 2), b - .025, b + .025, 'cream')
            disc(.28, -.01, .1, 'coral')
        else:
            disc(.0, -.3, .3, 'cream')
            put([(-.12, -.27), (.12, -.27), (.15, -.1), (.09, .06), (-.09, .06), (-.15, -.1)], 'cream', .1)
            put([(-.09, .06), (.09, .06), (.13, .2), (-.13, .2)], 'cream', .1)
            put([(-.1, -.25), (.1, -.25), (.125, -.1), (.07, .06), (-.07, .06), (-.125, -.1)], 'red', .15)
            put([(-.07, .06), (.07, .06), (.095, .13), (-.095, .13)], 'coral', .1)
            for a in (-.07, .0, .07):
                put([(a, .25), (a + .025, .25), (a + .045, .31), (a + .02, .31)], 'cream')
                put([(a + .02, .31), (a + .045, .31), (a + .02, .38), (a, .38)], 'cream')
            for a in (-.35, .35):
                put([(a - .07, -.02), (a, -.12), (a + .07, -.02), (a, .08)], 'red', .3)
    # weathering: the paint has washed out in blots
    tint(g, i0, lambda a, _, b: (1 + cloud(a * 1.6, b * 1.3) * .1,) * 3)


def paint(marks):
    """The stains and blots of a flank as the `dirt` of wall()."""
    return [m[1:] if m[0] == 'stain' else (*m[1:], 1) for m in marks if m[0] in ('stain', 'blot')]


def dress(g, marks, s, col, eave=None, gl=None):
    """What stands or shows on a flank whose wall is the plane y = 0; s = +-1: direction of the depth along local x.
    eave: (depth, height) where its rainwater pipe starts."""
    for kind, u, *m in marks:
        x = s * u
        if kind == 'peel':
            peel(g, x, *m, col)
        elif kind == 'ad':
            advert(g, x, *m, col)
        elif not g.detail or kind in ('stain', 'blot', 'win'):
            continue
        elif kind == 'flue':
            z0, z1 = m
            g.tube([(x, 0, z0), (x, -.12, z0), (x, -.17, z0 + .08), (x, -.17, z1)], .075, 8, col='pipe', k=.88)
            g.lathe(x, -.17, z1, [(.0, .02), (.13, .05), (.14, .08), (0, .2)], 8, 'metal', 'pipe', k=.8)
            for z in seams(z0 + .5, z1 - .1, 99, 1.5)[:-1]:
                g.tube([(x, -.17, z), (x, -.17, z + .05)], .09, 8, col='pipe', caps=True)
                box(g, x - .02, x + .02, -.12, 0, z, z + .05, 'iron', 0)
        elif kind == 'ac':
            z, w, h = m[0], .8, .64
            box(g, x - w / 2, x + w / 2, -.4, -.09, z, z + h, 'offwhite', .03, k=.92)
            g.face(rect(x - w / 2 + .04, x + w / 2 - .04, z + .04, z + h - .04, -.405), 'ac', 'offwhite', uv=[(.03, .07), (.97, .07), (.97, .93), (.03, .93)], k=.95)
            for a in (-.27, .27):                       # L-shaped irons: one leg on the wall, one under the box
                box(g, x + a - .022, x + a + .022, -.42, 0, z - .04, z, 'iron', 0, k=1.5)
                box(g, x + a - .022, x + a + .022, -.035, 0, z - .34, z - .04, 'iron', 0, skip='bt', k=1.5)
            g.tube([(x + s * .39, -.24, z + .16), (x + s * .48, -.23, z + .15), (x + s * .53, -.16, z + .12), (x + s * .54, .02, z + .1)], .028, 6, col='offwhite', k=.8)
            g.lathe(x + s * .54, -.012, z + .1 - .05, [(0, 0), (.055, 0), (.055, .1), (0, .1)], 8, 'plain', 'pipe', k=.8)
        elif kind == 'lean':
            z, w, out = m
            a, b, zr = x - w / 2, x + w / 2, z + out * .5
            tiles(g, a, b, -out, z, 0, zr)
            g.face([(a, -out, z - .02), (b, -out, z - .02), (b, 0, zr - .02), (a, 0, zr - .02)], 'wood', 'wood_mid', nrm=(0, 1, -2), k=.8)
            for p in (a, b - .07):
                box(g, p, p + .07, -out + .04, 0, z - .14, z - .04, 'wood_mid', .01, skip='b', cell='wood')
                g.tube([(p + .035, -out + .14, z - .12), (p + .035, -.02, z - .72)], .032, 5, 'wood', 'wood_mid')
            box(g, a, b, -out, -out + .07, z - .12, z - .01, 'wood_mid', .012, skip='', cell='wood')
        elif kind == 'pipe':
            (ue, ze), y = eave, -.085
            zg = gl(u)
            pts = [(s * ue, -.03, ze), (s * (ue + .04), y, ze - .16), (x, y, ze - .2 - abs(u - ue) * .55), (x, y, zg + .2), (x + s * .1, y - .02, zg + .08)]
            g.tube(pts, .05, 7, col='pipe')
            for z in seams(zg + .5, pts[2][2] - .2, 99, 1.6):
                g.tube([(x, y, z), (x, y, z + .055)], .064, 7, col='pipe', caps=True, k=1.12)


def juts(g, st, w, c, ext=(0.0, 0.0)):
    """Corbelled undersides of the storeys that jut out; no corbel hangs before the name board of a shop."""
    boards = [board(q) for q in st[0]['items'] if q['t'] == 's']
    for lo, up in zip(st, st[1:]):
        z = up['z0']
        if up['y'] < lo['y'] - .05:
            j = lo['y'] - up['y']
            e0, e1 = ext[0] * j / .5, ext[1] * j / .5
            g.face([(0, lo['y'], z), (-e0, up['y'], z), (w + e1, up['y'], z), (w, lo['y'], z)], 'plaster', c['col'], nrm=(0, 0, -1), k=[.62, .82, .82, .62])
            n = max(3, round(w / 1.75) + 1)
            for i in range(n):
                x = .12 + (w - .24 - .16) * i / (n - 1)
                if not any(b[0] - .3 < x < b[1] + .04 and b[3] > z - .72 for b in boards):
                    bracket(g, x, lo['y'], j * .95, z, .72, .16, c['trim'])


def house(g, lot, spec):
    """An ordinary plot: rectangular plan between party walls."""
    st, gl, w, dp = storeys(spec), ground_line(lot.gz, lot.w), lot.w, lot.depth
    c = dict(col=spec['col'], roof=spec['roof'], trim=spec['trim'], wood=spec['wood'], plinth=spec.get('plinth'))
    plain = mix(spec['col'], GREY, .42)
    facade(g, st, w, gl, c)
    juts(g, st, w, c)
    ends = {e: storeys(spec, e) for e in 'lr' if e in spec}
    low = min(gl(0), gl(w)) - .4
    hp = .55 if spec['roof'] == 'flat' else 0
    tiled = spec['roof'] == 'tile'
    zt, yt = st[-1]['z1'], st[-1]['y']
    for right, e, x in ((False, 'l', 0), (True, 'r', w)):
        marks, t = spec.get('f' + e, []), 1 if right else -1
        broad = spec.get(f'f{e}_ground')

        def ground(u): return max(z for v, z in broad if v <= max(u, 0)) if broad else lot.gz(x + t * .15, u)
        for i, s in enumerate(st):
            last = i == len(st) - 1
            items = ends[e][i]['items'] if e in ends else []
            above = s['z1'] + (hp if not last else 9)
            wins = [m for m in marks if m[0] == 'win' and s['z0'] <= m[2] < above]
            side_wall(g, x, s['y'], dp, low if i == 0 else s['z0'], s['z1'] + (hp if last else 0), right, plain, c['col'], items, c, s['z0'] + .8 if s.get('jw') == e else None,
                      wins, paint(marks), roof_line(yt, dp, zt) if tiled and last else None, ground if e in ends and i == 0 else None, .55 if e in ends and i == 0 else 0)
        if marks:
            with at(g, x, 0, 0, t * math.pi / 2):
                eave = (yt - OVER - .045, zt - .06) if tiled else (.4, zt - .02)
                dress(g, marks, t, c['col'] if e in ends else plain, eave, ground)
    # string courses at the floors, or a heavier moulding along the foot of a jut
    for i, s in enumerate(st):
        for x, e in ((.012, 'l'), (w - .012, 'r')):
            if s['y'] < -.1 or e in ends or e in lot.open:
                bead(g, x, s['y'] + .012, low if i == 0 else s['z0'], s['z1'] + (hp if i == len(st) - 1 else 0), c['col'])
    for lo, up in zip(st, st[1:]):
        if up['y'] < lo['y'] - .05:
            band(g, [(0, .3), (0, up['y']), (w, up['y']), (w, .3)], up['z0'] + .1, c, .08, .22)
        elif up['y'] <= lo['y'] + .05:
            band(g, [(0, up['y']), (w, up['y'])], up['z0'] - .02, c)
        if up.get('terrace'):
            yy, z = lo['y'], up['z0']
            g.face([(0, yy, z), (w, yy, z), (w, up['y'], z), (0, up['y'], z)], 'plain', 'step', nrm=(0, 0, 1), k=.95)
            sweep(g, [(0, up['y']), (0, yy), (w, yy), (w, up['y'])], [(0, z - .16), (.05, z - .16), (.09, z - .12), (.09, z + .06), (.07, z + .08), (-.1, z + .08), (-.1, z)], c['trim'])
            railing(g, [(.03, up['y']), (.03, yy + .05), (w - .03, yy + .05), (w - .03, up['y'])], z + .06, .9)
    if st[0]['y'] > 0 and g.detail:      # the pavement ends at y = 0: a stone strip up to the wall that stands back
        for a, b in zip(seams(0, w, 2, 1.1), seams(0, w, 2, 1.1)[1:]):
            za, zb = gl(a) + .03, gl(b) + .03
            g.face([(a, -.03, za), (b, -.03, zb), (b, st[0]['y'], zb), (a, st[0]['y'], za)], 'stone', 'step', nrm=(0, 0, 1), k=.95)
            g.face([(a, -.03, za - .15), (b, -.03, zb - .15), (b, -.03, zb), (a, -.03, za)], 'stone', 'step', nrm=(0, -1, 0), k=1.1)
    for e in spec.get('extras', []):
        extra(g, e, st)
    if spec.get('pil') and g.detail:
        for x in (-.03, w - .27):        # a little into the next plot, or its edge would leave a dark groove there
            for y in sorted({s['y'] for s in st}):
                own = [s for s in st if s['y'] == y]
                pilaster(g, x, y, own[0]['z0'] + .1 if own[0]['i'] else gl(x + .13) - .2, own[-1]['z1'] - .3, c['trim'])
    if spec['roof'] == 'tile':
        tile_roof(g, w, yt, dp, zt)
        start = (yt - .42 - .045, zt - .1)
        chimney(g, w * .22, (yt + dp) / 2 - .9, zt + 1.4, .9, col=plain)
    elif spec['roof'] == 'gable':
        gable_roof(g, w, yt, dp, zt, 1.75, c['col'], c)
        band(g, [(0, yt), (w, yt)], zt - .02, c)
        start = (yt - .075, zt - .15)
    else:
        z = zt + hp
        wall(g, 0, w, zt, z, yt, c['col'], top=.05)
        flat_roof(g, [(0, yt), (w, yt), (w, dp), (0, dp)], z, .5, c['trim'], front=[(0, yt), (w, yt)])
        chimney(g, w * .62, dp * .5, zt, 1.35, col=plain)
        start = (yt - .075, zt - .22)
    for x in spec.get('pipes', []):
        pipe(g, x, st, gl, start, .13 if spec.get('pil') else .075)


def corner(g, lot, spec):
    """A corner house: two full facades (three with the cut tip of L0) on a polygonal plan."""
    w, dp = lot.w, lot.depth
    st = storeys(spec)
    c = dict(col=spec['col'], roof=spec['roof'], trim=spec['trim'], wood=spec['wood'])
    plain = mix(spec['col'], GREY, .42)
    fr, ow = lot.other

    def local(p):
        ux, uy = lot.frame.u
        x, y = p[0] - lot.frame.o[0], p[1] - lot.frame.o[1]
        return x * ux + y * uy, -x * uy + y * ux
    a, b = local(fr((0, 0, 0))), local(fr((ow, 0, 0)))
    if 'tip' in spec:
        path, keys = [a, b, (0, 0), (w, 0)], ['side', 'tip', 'st']
        back = []
    else:
        path, keys = [(0, 0), (w, 0), b], ['st', 'side']
        u = norm((b[0] - w, b[1], 0))
        back = [(b[0] - u[1] * 6, b[1] + u[0] * 6), (0, dp)]
    n = len(path)
    U = [norm((q[0] - p[0], q[1] - p[1], 0)) for p, q in zip(path, path[1:])]

    def grown(o):
        """The facade path moved out by o, corners mitred."""
        out = []
        for i, p in enumerate(path):
            s, t = U[max(i - 1, 0)], U[min(i, n - 2)]
            d = 1 + s[0] * t[0] + s[1] * t[1]
            out.append((p[0] + (s[1] + t[1]) / d * o, p[1] - (s[0] + t[0]) / d * o))
        return out

    def turn(i):
        """Extra length per .5 m of jut at inner path corner i."""
        s, t = U[i - 1], U[i]
        return .5 * math.tan(math.atan2(s[0] * t[1] - s[1] * t[0], s[0] * t[0] + s[1] * t[1]) / 2)
    for i, key in enumerate(keys):
        p, q = path[i], path[i + 1]
        L = math.dist(p, q)
        yaw = math.atan2(q[1] - p[1], q[0] - p[0])
        cs, sn = math.cos(yaw), math.sin(yaw)
        gl = ground_line(lambda x, y: lot.gz(p[0] + cs * x - sn * y, p[1] + sn * x + cs * y), L)
        ext = (turn(i) if i else 0, turn(i + 1) if i < n - 2 else 0)
        with at(g, *p, 0, yaw):
            s = storeys(spec, key)
            facade(g, s, L, gl, c, ext, 1.6 if key == 'side' else .6)
            juts(g, s, L, c, ext)
            top = s[-1]
            j = -top['y'] / .5
            wall(g, -ext[0] * j, L + ext[1] * j, top['z1'], top['z1'] + .55, top['y'], c['col'], top=.05)
            for e in spec.get('extras' if key == 'st' else key + '_extras', []):
                extra(g, e, s)
            if key == 'st':
                for x in spec.get('pipes', []):
                    pipe(g, x, s, gl, (top['y'] - .075, top['z1'] - .22))
    zt, jt = st[-1]['z1'], -st[-1]['y']
    # party and back walls
    ring = path + back
    walls = list(zip(ring[n - 1:], ring[n:] + ring[:1]))
    for i, (p, q) in enumerate(walls):
        L = math.dist(p, q)
        yaw = math.atan2(q[1] - p[1], q[0] - p[0])
        # the flank towards the next house: the first of these walls has the street at its left end, the last at its right
        right = i == 0 and 'fr' in spec
        marks = spec['fr'] if right else spec.get('fl', []) if i == len(walls) - 1 else []
        dirt = [(u if right else L - u, *d) for u, *d in paint(marks)]
        wins = [dict(x0=m - ww / 2, x1=m + ww / 2, z0=z, z1=z + h, y=0, o=dict(sur=.08)) for m, z, ww, h in ((u if right else L - u, *d) for k, u, *d in marks if k == 'win')]
        with at(g, *p, 0, yaw):
            wall(g, 0, L, -1.4, zt + .55, 0, plain, [(m['x0'], m['x1'], m['z0'], m['z1']) for m in wins] if g.detail else [], step=1.0 if dirt else 2.0, dirt=dirt)
            for m in wins:
                window(g, m, c)
        with at(g, *(p if right else q), 0, yaw):
            dress(g, marks, 1 if right else -1, plain)
    if jt > 0:
        z0 = next(s['z0'] for s in st if s['y'] < 0)
        for p, o, u, right in ((path[0], grown(jt)[0], U[0], False), (path[-1], grown(jt)[-1], U[-1], True)):
            with at(g, *(o if right else p), 0, math.atan2(u[1], u[0]) + (math.pi / 2 if right else -math.pi / 2)):
                wall(g, 0, jt, z0, zt + .55, 0, c['col'])
    for lo, up in zip(st, st[1:]):
        o = -up['y']
        if up['y'] < lo['y'] - .05:
            e = grown(o)
            i0, i1 = [(p[0] + s * U[k][1] * .3, p[1] - s * U[k][0] * .3) for p, k, s in ((path[0], 0, -1), (path[-1], -1, -1))]
            band(g, [i0, *e, i1], up['z0'] + .13, c, .11, .3)
        else:
            band(g, grown(o), up['z0'] - .02, c)
    for s in st:
        for x, y in grown(-s['y'] - .012)[1:-1]:
            bead(g, x, y, -1.2 if s['i'] == 0 else s['z0'], s['z1'] + (.55 if s is st[-1] else 0), c['col'])
    top = grown(jt)
    flat_roof(g, top + back, zt + .55, .5, c['trim'], cornice=.2, front=top)


def build(lot, site, detail):
    """The whole house of a plot; detail 0 is the far version (same silhouette, colours, windows, cumbas)."""
    g = G(lot.id if detail else lot.id + '_far', lot.frame, detail)
    spec = dict(dict(trim=TRIMS[lot.side][sum(map(ord, lot.id)) % 3], wood='wood_mid' if lot.side == 'L' else mix('wood', 'wood_mid', .5)), **SPECS[lot.id])
    g.lit = spec.get('lit', .62 if lot.id in ('R6', 'R7', 'R8', 'R9', 'S0', 'S1', 'S2') else .5)
    (corner if 'side' in spec else house)(g, lot, spec)
    if detail:
        lift(g, spec['trim'], lot.frame.dir((0, -1, 0)))
    return g


def lift(g, trim, out):
    """Undersides of the trims look outwards for the light and are painted cooler: straight down they would catch the red
    of the brick pavement and turn orange."""
    a = srgb(trim)
    for i, (n, c) in enumerate(zip(g.n, g.c)):
        k = c[0] / a[0]
        if n[2] < -.25 and all(abs(v - k * w) < 1e-3 for v, w in zip(c, a)):
            h = (n[0], n[1], 0) if math.hypot(n[0], n[1]) > .2 else out
            g.n[i] = norm(add(norm(h), (0, 0, -.25)))
            g.c[i] = c[0] * .92, c[1] * 1.02, c[2] * 1.12


TRIMS = {'L': [mix(*SAND, t) for t in (.15, .45, .75)], 'R': [mix(*SAND, t) for t in (0, .2, .4)]}
