"""Pavement pieces for the shared kit. Coordinates are Blender metres, Z up.

Keep these in the existing colour and contact-shadow batches. The loose
seats have their own placements and pedestrian anchors in the city layout.
"""
from math import cos, sin, pi

from kit_lib import G
from kit_modules2 import p_fisherman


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


def fig(g):
    # Coopers' staves, two iron hoops and a recessed soil disk. The dark
    # foot continues under sloping paving without tilting the trunk.
    g.ground_shadow(0, 0, .59, .59, strength=.71)
    profile = [(-.067, .413), (.09, .437), (.132, .45), (.369, .458),
               (.414, .473), (.474, .461), (.474, .41), (.428, .405)]
    def stave(i):
        a = i*pi/5
        return [(r*cos(a), r*sin(a), h) for h, r in profile]
    for i in range(10):
        a, b = stave(i), stave(i+1)
        wood = ('wood_mid', 'wood_light', 'wood_mid')[i%3]
        for k, sw in enumerate((wood, 'metal', wood, 'metal', wood, 'wood_light', 'wood_dark')):
            g.face([a[k], b[k], b[k+1], a[k+1]], sw, zr=(-.1, .6), shade=.94 if i%2 else 1.)
    g.face([stave(i)[-1] for i in range(10)], 'wood_dark', (0, 0, 1), shade=.61)
    g.beam((0, 0, .417), (.046, -.039, 1.42), .099, .085, 'wood_dark')
    for i, (a, z) in enumerate(((.2, 1.43), (2.15, 1.37), (4.4, 1.54), (5.61, 1.69))):
        x, y = .28*cos(a), .28*sin(a)
        g.beam((.018, -.024, .88+i*.096), (x, y, z), .049, .046, 'wood_mid')
        g.sphere((x, y, z), .319, 6, 3, 'plant_dark' if i < 2 else 'plant', sz=.86+i*.064)
    g.sphere((-.086, .027, 1.778), .312, 7, 3, 'plant')


def flower_box(g):
    # Loose pavement boxes can be seen end-on. Solid leaves replace the
    # single billboard while staying inside the existing metre-wide shoe.
    g.box(-.497, .497, -.235, 0, -.052, .017, 'metal', skip=('bottom',))
    g.box(-.452, .452, -.214, -.017, .016, .186, 'pot', skip=('bottom', 'top'))
    g.box(-.476, .476, -.234, -.004, .169, .219, 'wood_light', skip=('bottom',))
    g.face([(-.446, -.214, .222), (.446, -.214, .222), (.446, -.024, .222),
            (-.446, -.024, .222)], 'wood_dark', (0, 0, 1))
    for i in range(5):
        x = (i-2)*.17
        y = -.106-.036*(i%2)
        g.sphere((x, y, .29), .122, 5, 2, 'plant_dark' if i%2 else 'plant', sz=1.18)
        for side in (-1, 1):
            g.sphere((x+.047*side, y+.047*side, .396+.051*(i%2)+.022*side), .054, 4, 2,
                     ('flower_red', 'flower_pink', 'flower_yel')[i%3], sz=.95)


def snake_plant(g):
    g.ground_shadow(0, 0, .253, .253, strength=.73)
    g.cyl(0, 0, -.031, .496, .147, 8, 'teal_dark', r1=.19, caps=False)
    g.cyl(0, 0, .496, .553, .205, 8, 'teal_dark', r1=.192)
    g.face([(.161*cos(i*pi/4), .161*sin(i*pi/4), .557) for i in range(8)],
           'wood_dark', (0, 0, 1))
    for i in range(9):
        a = 2.39*i
        def leaf(r, dx, z):
            return (r*cos(a)-dx*sin(a), r*sin(a)+dx*cos(a), z)
        top = 1.302-.053*i
        r = .106+.019*i
        blade = [leaf(.07, -.027, .546), leaf(.07, .027, .546),
                 leaf(.74*r, .049, top-.195), leaf(r, 0, top), leaf(.74*r, -.049, top-.195)]
        for sign in (-1, 1):
            g.face(blade, 'plant' if i%3 else 'plant_dark', (sign*cos(a), sign*sin(a), 0),
                   zr=(.48, 1.3), shade=.89 if sign < 0 else 1.)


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


def angler(g):
    # This layout already has a separate bucket and tackle box per angler.
    g.merge(p_fisherman(bucket=False), lambda v: v)
    # A roll collar, quilted jacket hem, pockets and the cap's cream piping.
    g.cyl(0, .55, 1.345, 1.445, .182, 8, 'teal_dark', r1=.142)
    g.cyl(0, .55, .83, .89, .205, 8, 'teal_dark', r1=.203, caps=False)
    g.cyl(0, .55, 1.675, 1.696, .135, 8, 'cream', caps=False)
    g.cyl(0, .588, 1.582, 1.67, .1, 8, 'wood_dark', caps=False)
    for s in (-1, 1):
        g.box(s*.108-.045, s*.108+.045, .37, .427, .958, 1.066, 'teal_dark',
              skip=('back', 'bottom'))
        g.box(s*.05-.013, s*.05+.013, .436, .457, 1.609, 1.634, 'black', skip=('back',))
    g.box(-.026, .026, .405, .453, 1.568, 1.608, 'skin_dark', skip=('back',))


def tackle(g):
    g.cyl(0, 0, -.018, .298, .125, 8, 'metal_light', r1=.146, caps=False)
    g.cyl(0, 0, .277, .313, .151, 8, 'teal_dark')
    g.cyl(0, 0, .314, .318, .125, 8, 'sea')
    g.polyline([(-.145, 0, .285), (-.08, 0, .415), (.08, 0, .415), (.145, 0, .285)], .016, 'metal')
    g.box(.18, .46, -.12, .12, -.014, .14, 'fabric_blue', skip=('bottom', 'top'))
    g.box(.17, .47, -.13, .13, .14, .18, 'cream', skip=('bottom',))
    g.box(.295, .345, -.145, -.119, .09, .175, 'oxblood', skip=('back',))
    g.ground_shadow(.12, 0, .42, .255)


BUILDERS = {'K_tea_table': tea_table, 'K_stool': stool, 'K_simit_cart': simit_cart,
            'K_pot_fig': fig, 'K_pot_box': flower_box, 'K_pot_snake': snake_plant,
            'K_pot_lemon': lemon, 'K_fisherman': angler, 'K_bait_bucket': tackle}


def pavement_piece(name):
    g = G(ao=True)
    BUILDERS[name](g)
    return g
