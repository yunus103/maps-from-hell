"""Upper storeys: P_up_w{4,6,8}_f{2,3,4}_{a..}, from GF up, front only (P_body has the sides)."""
from houses import B, C, F, ST, TRIMS, W, facade, juts, place
from lib import FH, GF, module


def front(g, w, st, wall, trim=TRIMS['L'][0], wood='wood_mid', roof='flat'):
    s, z = [], GF
    for i, q in enumerate(st, 1):
        s.append(dict(q, i=i, z0=z, z1=z + q['h'], items=place(q['items'], z, q['h'], q['y'])))
        z += q['h']
    c = dict(col=wall, roof=roof, trim=trim, wood=wood, plinth=None)
    facade(g, s, w, lambda x: GF + .4, c)
    juts(g, s, w, c)


@module('P_up_w6_f3_a', 'up')
def _(g, wall): front(g, 6, [ST(FH, 0, C(1.0, 3.0), W(4.6)), ST(FH, 0, W(1.2), B(2.6, 5.0, .7), F(3.8)), ST(FH, 0, W(1.5), W(4.5))], wall)
@module('P_up_w4_f3_a', 'up')
def _(g, wall): front(g, 4, [ST(FH, 0, C(.95, 2.92)), ST(FH, 0, W(1.2), W(2.8)), ST(FH, 0, W(1.2), W(2.8))], wall)
@module('P_up_w8_f4_a', 'up')
def _(g, wall): front(g, 8, [ST(FH, 0, W(1.2), C(2.8, 4.8), W(6.6)), ST(FH, 0, W(1.2), B(2.6, 5.4, .7), F(4), W(6.6)), ST(FH, 0, W(1.2), W(4), W(6.6)), ST(FH, 0, W(1.2), W(4), W(6.6))], wall)
