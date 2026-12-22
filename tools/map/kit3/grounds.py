"""Ground floors of homes: P_gr_w{4,6,8}_{a..}, z = SKIRT..GF."""
from houses import D, ST, TRIMS, W, facade, storeys
from lib import GF, module


@module('P_gr_w6_a', 'ground')
def _(g, wall):
    c = dict(col=wall, roof='flat', trim=TRIMS['L'][0], wood='wood_mid', plinth=.5)
    facade(g, storeys(dict(st=[ST(GF, 0, D(1.3, .1), W(3.2, .9, 1.45, 1.0, grille='bulge'), W(4.9, .9, 1.45, 1.0))])), 6, lambda x: 0, c)
