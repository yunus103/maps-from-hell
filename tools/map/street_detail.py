"""Street-facing additions in kit coordinates. All details reuse the four kit materials."""
import math
import re
import bmesh
import bpy
from kit_lib import G, F0, Fr, to_mesh, word_rect
from kit_modules import hsh, awning, hang_sign, leaf_cards, GROUND_LAYOUT, GF, FH, SHOPS, WX, WXC
from kit_modules2 import LAY2

SHADES = ("oxblood", "teal_dark", "blue", "roof", "green_dark", "orange")
TRADES = (("FIRIN", "bread"), ("TERZİ", "scissors"), ("ÇAY OCAĞI", "tea"),
          ("BAKKAL", "coffee"), ("KUAFÖR", "scissors"), ("BÜFE", "simit"))


def foliage(g, x, y, z, size, flower):
    # Broad opaque tufts hold their silhouette as the leaf cards mip away.
    for i in range(5):
        a = i * 2.4
        g.sphere((x + .19*size*math.cos(a), y + .15*size*math.sin(a), z + size*(.09+i*.055)),
                 .195*size, 5, 2, "plant" if i % 2 else "plant_dark", sz=1.26)
    leaf_cards(g, (x,y,z), .91*size, .76*size, "bush", 3, yaw=x)
    if flower:
        for i in range(4):
            g.sphere((x + (i-1.5)*.12*size, y-.13*size, z+size*(.43+.12*(i%2))),
                     .07*size, 4, 2, flower)


def orchard(g, x, seed):
    y = -.44
    g.ground_shadow(x, y, .6, .54, strength=.85)
    g.cyl(x,y,-.19,.49,.19,9,"pot",r1=.295)
    g.cyl(x,y,.435,.515,.305,9,"roof_pale")
    g.cyl(x,y,.516,.52,.26,9,"wood_dark")
    if seed % 3:
        g.cyl(x,y,.51,1.46,.047,6,"wood_mid",r1=.027)
        for d in (-1,1):
            g.beam((x,y,.97),(x+.27*d,y,1.52),.04,.04,"wood_mid")
        foliage(g,x,y,1.16,1.36,None)
        foliage(g,x-.16,y,1.62,.83,None)
        for i in range(4):
            a = i*2.4
            g.sphere((x+.38*math.cos(a),y-.33*abs(math.sin(a)),1.36+.13*(i%4)),.056,5,2,"yellow")
    else:
        foliage(g,x,y,.51,1.17,"flower_pink")


def lantern(g, x, z):
    g.beam((x,0,z+.17),(x,-.42,z+.17),.045,.045,"metal")
    g.beam((x,0,z-.09),(x,-.32,z+.17),.03,.03,"metal")
    g.cyl(x,-.38,z-.22,z+.04,.085,6,"lamp",r1=.135,smooth_=False)
    g.cyl(x,-.38,z+.04,z+.16,.18,6,"metal",r1=.03)
    g.cyl(x,-.38,z-.265,z-.21,.05,6,"metal",r1=.125)


def vine(g, x, z, seed, length):
    # Irregular taper and broken edges prevent the creeper reading as a flat rectangle.
    for i in range(5):
        u = x + (i-2)*.175
        h = length*(.38 + .62*(1-abs(i-2)/3))*(.78+.22*math.sin(i*4+seed))
        leaf_cards(g,(u,-.28-.035*(i%3),z-h),.54,h+.15,"ivy",1,yaw=.16*math.sin(i))
        g.sphere((u,-.24,z-.08),.19,4,2,"plant" if i%2 else "plant_dark",sz=1.34)


def portico(g, x, seed):
    # A shallow tiled hood with a dark soffit and projecting timber knee braces.
    shade = SHADES[seed % len(SHADES)]
    g.box(x-.90,x+.90,-.74,.01,2.80,2.92,"wood_dark")
    g.box(x-.95,x+.95,-.79,.01,2.92,3.02,shade)
    g.box(x-.94,x+.94,-.795,-.745,2.86,2.92,"wood_light")
    for a in (x-.71,x+.71):
        g.beam((a,-.06,2.38),(a,-.61,2.80),.084,.084,"wood_mid")
        g.box(a-.056,a+.056,-.125,.01,.13,2.8,"wood_dark",skip=("back",))
        g.box(a-.095,a+.095,-.18,.01,-.14,.43,"stone_light",skip=("back",))
    lantern(g,x,2.62)
    g.wall_shadow(x,2.68,1.31,.67,.66)
    g.ground_shadow(x,-.25,1.14,.73,strength=.65)


def garden_window(g,x,z,seed):
    # Curved iron basket just outside the frame, lined with terracotta.
    g.box(x-.48,x+.48,-.34,-.015,z-.21,z,"pot",skip=("back",))
    g.box(x-.51,x+.51,-.36,-.02,z-.046,z+.012,"roof_pale",skip=("back",))
    for h,depth in ((-.2,.37),(.12,.45)):
        g.box(x-.59,x+.59,-depth,-depth+.035,z+h,z+h+.038,"metal")
    for dx in (-.54,0,.54):
        g.beam((x+dx,-.35,z-.2),(x+dx,-.445,z+.12),.024,.024,"metal")
    for dx in (-.29,0,.29):
        leaf_cards(g,(x+dx,-.22,z),.56,.45,"bush",2,yaw=dx)
        g.sphere((x+dx,-.29,z+.21+dx*.17),.09,5,2,"flower_red" if seed%2 else "flower_pink")
    g.wall_shadow(x,z-.24,.8,.48,.54)


def side_bays(g,w,n,corner,seed):
    # Blue panels with timber jambs, striped shutters and a projecting sill.
    # Keep the returns shallow: neighbouring lots can share the same party wall.
    for side in (-1,1):
        if corner and side < 0:
            continue
        frame = Fr((w if side>0 else 0,2.12,0),(0,side,0))
        for i in range(n):
            z = GF+i*FH+.83
            # Flush plaster surround and inset painted panel. The ledge alone
            # breaks silhouette. Ground entrances have a separate lot layout.
            for half,low,high,d,material in (
                    (.57,-.07,1.75,.018,"trim"),
                    (.45,.06,1.62,.032,"shutter_green" if (i+seed)%3==1 else "glass"),
                    (.026,.06,1.62,.039,"wood_dark")):
                g.face([frame.p(x,z+h,d) for x,h in ((-half,low),(half,low),(half,high),(-half,high))],
                       material,tuple(frame.n),zr=(z,z+1.65),glob=False)
            g.fbox(frame,-.66,.66,z-.12,z-.02,0,.18,"stone_light",skip=("back",))


def produce(g,x):
    # Two slatted crates, different heights, nestled against the display.
    for i in range(2):
        a = x+i*.68
        h = .36+.20*i
        g.box(a,a+.63,-.63,-.14,-.06,h,"wood_dark")
        for j in range(3):
            g.box(a,a+.63,-.665,-.62,h-.31+.11*j,h-.22+.11*j,"wood_light")
        for k in range(6):
            g.sphere((a+.12+.19*(k%3),-.28-.2*(k//3),h+.063),.106,5,2,"orange" if i else "green")
    g.ground_shadow(x+.67,-.4,1.06,.62,strength=.82)


def shop(g, a, b, name, seed, opened):
    colour = SHADES[seed % 6]
    word, icon = TRADES[(seed//7) % len(TRADES)]
    mid = (a+b)/2
    width = min(b-a-.16,4.6)
    g.sign((mid,-.115,2.935),(1,0,0),width,width/10.67,word_rect(word))
    if not opened or not hsh(name, "aw") % 2:
        awning(g,F0,a-.1,b+.1,2.64,1.27,colour,"awn_white",drop=.39,val=.19)
    for x in (a-.08,b+.08):
        g.box(x-.082,x+.082,-.19,0,-.1,2.65,colour,skip=("back",))
        g.box(x-.11,x+.11,-.225,.01,.02,.35,"wood_mid",skip=("back",))
        g.beam((x,-.14,1.93),(x,-.90,2.29),.03,.03,"metal")
    if seed%3:
        hang_sign(g,F0,a+.03,3.56,icon,arm=1.13,tilt=3 if seed%2 else -4)
    if opened:
        g.box(a+.08,b-1.12,-.26,0,.44,.54,"wood_mid")
        orchard(g,a+.32,seed)
        if b-a>3.5 and word in ("BAKKAL","BÜFE"):
            produce(g,a+1)
    else:
        g.box(a+.08,b-.08,-.23,-.12,.03,.135,"metal")
    g.ground_shadow(mid,-.26,(b-a)*.64,1.06,strength=.65)


def street_detail(name):
    seed = hsh("strait", name)
    g = G()
    m = re.fullmatch(r"K_ground_(?:corner_)?w(\d+)_(\w+?)(?:_([bcdef]))?",name)
    if m:
        w, _, var = m.groups()
        w = int(w)
        layout = LAY2[var][w] if var in LAY2 else GROUND_LAYOUT[w]
        door = next(it[1] for it in layout if it[0]=="door")
        if var in ("e","f"):
            _,a,b = layout[0]
            shop(g,a,b,name,seed,var=="e")
            lantern(g,door,2.91)
        elif var=="c":
            lantern(g,door,2.94)
        else:
            if seed%5 != 0:
                portico(g,door,seed)
            else:
                lantern(g,door,2.95)
            if seed%4 != 0:
                orchard(g,.48 if door>2 else w-.48,seed)
            if seed%3==0:
                vine(g,w-.52,3.38,seed,2.9)
            if seed%3==1:
                garden_window(g,next(a for k,a in layout if k=="win"),1.08,seed)
        # Stone string course and stepped plinth at pavement level.
        for x0,x1 in ((.02,door-.86),(door+.86,w-.02)):
            if x1-x0>.22 and var not in ("c","e","f"):
                g.box(x0,x1,-.12,.01,.48,.56,"stone_light",skip=("back","bottom"))
        # Wide half-ellipse at the base of the wall. Reuses the existing
        # transparent contact layer and needs no scene-depth sampling.
        g.ground_shadow(w*.5,-.03,w*.69,.81,strength=.47)
    elif name.startswith("K_shop_w"):
        tag = name.split("_",3)[-1].removesuffix("_n")
        if tag not in SHOPS:
            return None
        spec = SHOPS[tag]
        w = spec["w"]
        if not spec["awning"]:
            awning(g,F0,.28,w-1.6,2.65,1.36,SHADES[seed%6],"awn_white",drop=.41,val=.2)
        for x in (.175,w-.18):
            g.box(x-.095,x+.095,-.22,0,-.14,2.74,"wood_mid",skip=("back",))
            g.box(x-.15,x+.15,-.255,0,2.58,2.73,"trim")
        lantern(g,w-.22,2.36)
        g.ground_shadow(w*.5,-.03,w*.66,1.03,strength=.53)
        if seed%2:
            vine(g,.55,3.65,seed,1.4)
    elif name.startswith(("K_facade_w","K_corner_w")):
        w,n = map(int,re.search(r"w(\d+)_f(\d+)",name).groups())
        side_bays(g,w,n,name.startswith("K_corner"),seed)
        if seed%5!=0:
            xs = (WXC if name.endswith("_c") else WX)[w]
            garden_window(g,xs[(seed//5)%len(xs)],GF+FH*((seed//17)%n)+.82,seed)
        # Deep return at the roofline. Bracket shadows break the flat parapet.
        top = GF+n*FH
        g.box(-.06,w+.06,-.46,.03,top-.045,top+.075,"roof_dark",skip=("back",))
        g.box(-.075,w+.075,-.49,.02,top+.075,top+.145,"roof",skip=("back",))
        if seed%3:
            x = .52 if seed%2 else w-.52
            vine(g,x,GF+FH*(seed%n),seed,2.65)
        if seed%4==1:
            g.cyl(w-.15,-.19,GF,top-.1,.057,6,"steel")
            for i in range(n):
                z = GF+i*FH+.38
                g.cyl(w-.15,-.19,z,z+.08,.075,6,"metal")
    elif name=="K_tree":
        # Raised stone surround, low leaf fans and a painted trunk base.
        for sign in (-1,1):
            c = sign*.56
            g.box(-.6,.6,c-.045,c+.045,0,.125,"stone",skip=("bottom",))
            g.box(c-.045,c+.045,-.51,.51,0,.125,"stone",skip=("bottom",))
            leaf_cards(g,(sign*.31,-.17,.03),.53,.44,"bush",3)
        g.ground_shadow(0,0,1.18,1.18,strength=.8)
    elif name.startswith("K_cumba_"):
        dp = {"a":.85,"b":.9,"c":.9,"d":.75}[name[-1]]
        half = {"a":1.4,"b":1.12,"c":1.12,"d":.95}[name[-1]]
        for i in range(2 if name.endswith("_c") else 1):
            for j in range(5):
                z = i*FH+.12+j*.133
                g.box(-half,half,-dp-.045,-dp,z,z+.112,"wood_mid" if j%2 else "wood_light",skip=("back","bottom"))
            for x in (-half+.065,half-.065):
                g.box(x-.062,x+.062,-dp-.092,-dp,i*FH,i*FH+2.83,"wood_mid")
    else:
        return None
    return g


def dress(ob, name):
    extra = street_detail(name)
    if not extra:
        return
    mesh = to_mesh(extra, name+"_detail")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.from_mesh(mesh)
    bm.to_mesh(ob.data)
    bm.free()
    bpy.data.meshes.remove(mesh)
    ob.data.update()
