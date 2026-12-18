"""Pavement pieces for the shared kit. Coordinates are Blender metres, Z up.

Keep these in the existing colour and contact-shadow batches. The loose
seats have their own placements and pedestrian anchors in the city layout.
"""
from math import cos, sin, pi

from kit_lib import G


def tea_table(g):
    # Pedestal with a turned foot, dark apron and an enamel top.
    g.ground_shadow(0, 0, .47, .43, strength=.78)
    g.cyl(0, 0, -.045, .035, .19, 8, 'metal', r1=.165)
    g.cyl(0, 0, .035, .105, .132, 8, 'metal', r1=.04, caps=False)
    g.cyl(0, 0, .105, .543, .04, 6, 'metal', caps=False)
    g.cyl(0, 0, .532, .577, .317, 12, 'wood_mid', r1=.344)
    g.cyl(0, 0, .577, .603, .344, 12, 'awn_white', r1=.329)
    # Two tulip-shaped glasses with contrasting saucers and a lit rim.
    for s in (-1, 1):
        x, y = .154*s, .018*s
        g.cyl(x, y, .604, .619, .056, 7, 'red', r1=.078)
        g.cyl(x, y, .619, .666, .042, 6, 'oxblood', r1=.027, caps=False)
        g.cyl(x, y, .666, .718, .027, 6, 'red', r1=.04)
        g.cyl(x, y, .718, .728, .04, 6, 'metal_light', r1=.042, caps=False)


def stool(g):
    # Splayed legs continue just below grade. No hovering perch on a slope.
    g.ground_shadow(0, 0, .26, .26)
    for k in range(3):
        a = 2*pi*k/3
        g.beam((.128*cos(a), .128*sin(a), -.038),
               (.082*cos(a), .082*sin(a), .38), .043, .043, 'wood_mid')
    g.cyl(0, 0, .344, .383, .141, 7, 'wood_dark', r1=.153)
    g.cyl(0, 0, .383, .43, .184, 9, 'red', r1=.165)


def lemon(g):
    # Fired clay foot, flared rim and soil. Offset masses let the branching
    # trunk and some sky show through the canopy at driving height.
    g.ground_shadow(0, 0, .49, .48, strength=.66)
    g.cyl(0, 0, -.064, .083, .21, 9, 'pot', r1=.235)
    g.cyl(0, 0, .083, .539, .235, 9, 'pot', r1=.315, caps=False)
    g.cyl(0, 0, .539, .625, .338, 9, 'pot', r1=.345)
    g.cyl(0, 0, .624, .63, .288, 9, 'wood_dark')
    g.beam((0, 0, .628), (-.054, .02, 1.45), .069, .069, 'wood_mid')
    for k in range(4):
        a = .7 + k * 1.64
        x, y = cos(a), sin(a)
        z = 1.305 + .1 * k
        g.beam((-.025, 0, z-.32), (.245*x, .245*y, z), .036, .036, 'wood_mid')
        g.sphere((.242*x, .242*y, z), .274, 6, 3,
                 'plant_dark' if k < 2 else 'plant', sz=.87)
        for j in (-1, 1):
            g.sphere((.45*x - .087*j*y, .45*y + .087*j*x, z-.095+j*.052),
                     .052, 4, 2, 'yellow', sz=1.32)
    g.sphere((-.045, .038, 1.697), .298, 6, 3, 'plant', sz=.96)


def simit_cart(g):
    # Same footprint as the source, with a framed counter and a folded valance.
    g.ground_shadow(0, 0, .95, .60)
    g.box(-.65, .65, -.35, .35, .552, .97, 'oxblood')
    g.box(-.674, .674, -.375, .375, .955, 1.01, 'wood_light')
    g.box(-.633, .633, -.323, .323, 1.008, 1.298, 'glass')
    g.box(-.671, .671, -.375, .375, 1.289, 1.353, 'red')
    for s in (-1, 1):
        for x in (-.619, .619):
            g.beam((x, .324*s, .985), (x, .324*s, 2.13), .042, .042, 'red')
        for x in (-.221, .221):
            g.beam((x, .326*s, 1.008), (x, .326*s, 1.297), .028, .029, 'awn_white')
        for lo, hi in ((-.602, -.038), (.038, .602)):
            g.box(lo, hi, .358*s-.012, .358*s+.012, .613, .908, 'red',
                  skip=('top', 'bottom'))
        for z in (.577, .918, 1.304):
            g.box(-.65, .65, .371*s-.009, .371*s+.009, z, z+.022,
                  'awn_white', skip=('bottom',))
        g.beam((.64, s*.238, .854), (1.085, s*.238, .96), .049, .052, 'wood_mid')
        g.wheel((.103, s*.414, .359), .323, .036, 12, 'metal', axis='y')
        for k in range(4):
            a = k*pi/4
            dx, dz = .32*cos(a), .32*sin(a)
            g.beam((.103-dx, s*.414, .359-dz), (.103+dx, s*.414, .359+dz),
                   .026, .026, 'awn_white')
        g.beam((.103, s*.374, .359), (.103, s*.465, .359), .095, .095, 'red')
    g.beam((.103, -.44, .359), (.103, .44, .359), .055, .055, 'metal')
    g.beam((-.535, 0, .57), (-.58, 0, -.038), .068, .061, 'metal')
    for x, n in ((-.414, 2), (0, 4), (.414, 3)):
        for j in range(n):
            g.torus((x+.021*(j%2), -.104+.033*j, 1.397+.07*j),
                    .135, .043, 9, 4, 'simit' if j % 2 == 0 else 'wood_light')
    for k in range(7):
        x0, x1 = -.77 + .22*k, -.77 + .22*(k+1)
        sw = 'red' if k % 2 == 0 else 'awn_white'
        for s in (-1, 1):
            roof = [(x0, 0, 2.318), (x1, 0, 2.318),
                    (x1, s*.496, 2.087), (x0, s*.496, 2.087)]
            skirt = [(x0, s*.496, 2.087), (x1, s*.496, 2.087),
                     (x1, s*.496, 1.97), (x1-.044, s*.496, 1.918),
                     (x0+.044, s*.496, 1.918), (x0, s*.496, 1.97)]
            for side, shade in ((1, 1.), (-1, .74)):
                g.face(roof, sw, (0, s*side*.22, side*.496), shade=shade)
                g.face(skirt, sw, (0, s*side, 0), shade=shade)
    for s in (-1, 1):
        g.face([(.77*s, -.496, 2.087), (.77*s, .496, 2.087), (.77*s, 0, 2.318)],
               'oxblood', (s, 0, 0))


BUILDERS = {'K_tea_table': tea_table, 'K_stool': stool, 'K_simit_cart': simit_cart,
            'K_pot_lemon': lemon}


def pavement_piece(name):
    g = G(ao=True)
    BUILDERS[name](g)
    return g
