"""Blender -b -t 6 --factory-startup -P tools/map/luleci.py -- output.glb
Build only street-specific overrides for segment 117-118. Reuse the game kit for glass,
signs, metalwork and plants. The pilot has a separate plaster and joinery atlas.
"""
import json
import math
from pathlib import Path
import re
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'assets/raw/map/kit'), str(Path(__file__).parent)]
import kit_lib as lib
from kit_modules import (GF, FH, D, F0, WX, WXC, wall_holes, glass, lit_glass, shop_window_cards,
                         reveal, sash, railing, ground, shop, hang_sign, p_simit_cart, cumba)
from kit_modules2 import ground2, LAY2
from kit_modules import GROUND_LAYOUT
from street_detail import garden_window, orchard, vine, lantern, stone_arch, produce

# House number in the tiled layout -> limewash, joinery. Keep a quieter return
# between the projecting timber houses. Each bay stays aligned to its balcony.
HOUSES = {
    2203: ('ochre','walnut'), 2204: ('terra','walnut'), 2205: ('clay','petrol'),
    2206: ('saffron','walnut'), 2207: ('jade','walnut'), 2208: ('peach','petrol'),
    2209: ('ochre','walnut'), 2210: ('bone','cherry'), 2211: ('jade','walnut'),
    2212: ('clay','walnut'), 2213: ('bone','petrol'), 2214: ('saffron','walnut'),
    2215: ('peach','cherry'), 2216: ('jade','walnut'),
    1784: ('saffron','walnut'), 1783: ('bone','petrol'), 1782: ('jade','walnut'),
    1781: ('terra','cherry'), 1780: ('ochre','walnut'), 1779: ('bone','petrol'),
    1778: ('peach','walnut'), 1777: ('jade','cherry'), 1776: ('saffron','walnut'),
    1775: ('terra','walnut'), 1774: ('bone','cherry')
}
SW = dict(terra=0xe87954, clay=0xef956c, saffron=0xedac43, ochre=0xf4c16a,
          jade=0x4db6b0, bone=0xffe6be, peach=0xf3a282, ashlar=0xd9b894,
          walnut=0x784128, petrol=0x225255, cherry=0x8d3d2a, honey=0xb97443,
          chalk=0xffedcc, deep=0x452620, brass=0xe4ac56, olive=0x527053)


def atlas(path):
    rng = np.random.default_rng(117)
    n = 256
    sheet = np.empty((4*n,4*n,3))
    y,x = np.mgrid[:n,:n]/n
    for i,(key,colour) in enumerate(SW.items()):
        base = lib.hex3(colour)
        cloud = lib.pnoise(n,19,rng)
        scratch = lib.pnoise(n,2,rng)
        if 8 <= i < 12 or key == 'deep':
            grain = y*88 + 1.1*np.sin(x*9+y*11) + .35*cloud + .08*scratch
            value = .96+.098*np.sin(grain)+.06*np.sin(grain*3)+.09*cloud+.04*scratch
        else:
            wash = np.round((cloud+.21*scratch)*6)/6
            value = .96+.07*wash+.023*scratch+.012*rng.normal(size=x.shape)
            value += .045*y
        r,c=divmod(i,4)
        sheet[r*n:(r+1)*n,c*n:(c+1)*n]=np.clip(value[...,None]*base,0,1)
    lib.save_png(sheet,str(path))
    mat=bpy.data.materials.new('M_Luleci')
    mat.use_nodes=True
    tree=mat.node_tree
    tex=tree.nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(path))
    tex.image.pack()
    bsdf=tree.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value=.89
    tree.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
    return mat


WASH = {'mintwash': (.32,.70,.72), 'skywash': (.30,.57,.98), 'mauve': (.64,.49,.79)}


class House(lib.G):
    def face(self, pts, sw, nrm=None, zr=None, shade=1., smooth_=False, glob=None):
        # Reuse the ivory plaster grain for secondary washes without expanding
        # the atlas. Per-corner tints are in linear colour space.
        wash = WASH.get(sw)
        if wash:
            sw = 'chalk'
        if sw not in SW:
            return super().face(pts,sw,nrm,zr,shade,smooth_,glob)
        pts=list(map(tuple,pts))
        if nrm is not None and lib.dot(lib.newell(pts),nrm)<0:
            pts.reverse()
        normal=Vector(lib.newell(pts))
        u,v=[a for a in range(3) if a!=max(range(3),key=lambda a:abs(normal[a]))]
        spans=[max(p[a] for p in pts)-min(p[a] for p in pts) for a in (u,v)]
        i=list(SW).index(sw)
        if i>=8 and spans[1]>spans[0]:
            u,v=v,u
        lo=min(p[u] for p in pts),min(p[v] for p in pts)
        du,dv=max(.6,max(p[u] for p in pts)-lo[0]),max(.22,max(p[v] for p in pts)-lo[1])
        uv=[((i%4+.03+.94*(p[u]-lo[0])/du)/4,(i//4+.03+.94*(p[v]-lo[1])/dv)/4) for p in pts]
        colors=[self._col(p,shade) for p in pts]
        if wash:
            colors=[(r*wash[0],g*wash[1],b*wash[2],a) for r,g,b,a in colors]
        self._push(pts,uv,colors,4,False)

    def mould(self,x0,x1,z0,z1,depth,sw):
        # Chamfered reveal and catching edge, open at the hidden wall face.
        edge=min(.037,(z1-z0)*.28,(x1-x0)*.28)
        def ring(d,b):
            return [(x0+b,-d,z0+b),(x1-b,-d,z0+b),(x1-b,-d,z1-b),(x0+b,-d,z1-b)]
        a,b,c=ring(0,0),ring(depth-edge,0),ring(depth,edge)
        for first,last in ((a,b),(b,c)):
            for j in range(4):
                k=(j+1)%4
                self.face([first[j],first[k],last[k],last[j]],sw)
        self.face(c,sw)


def upper(g,w,n,b,wall,wood,dense):
    xs=(WXC if dense else WX)[w]
    top=GF+n*FH
    half=.49 if dense else (.76 if w==4 else .64)
    holes=[]
    for floor in range(n):
        f=GF+floor*FH
        for x in xs:
            holes.append((x-half,x+half,f+(.46 if b in (2204,1781,1775) else .75),f+2.57))
    wall_holes(g,F0,0,w,GF,top,holes,wall)
    for x in (0,w):
        g.face([(x,0,GF),(x,D,GF),(x,D,top),(x,0,top)],wall,(x-w/2,0,0),shade=.87)
    g.face([(0,D,GF),(w,D,GF),(w,D,top),(0,D,top)],wall,(0,1,0))
    g.face([(0,0,top),(w,0,top),(w,D,top),(0,D,top)],'stone')
    for j,(l,r,z,t) in enumerate(holes):
        x=(l+r)/2
        reveal(g,F0,l,r,z,t,.29,wall)
        glass(g,F0,l,r,z,t,-.29,lit_glass(b,j))
        sash(g,F0,l,r,z,t,-.245,wood,split=.73,vbars=1 if not dense else 0)
        trim=wood if b in (2208,1777) else 'chalk'
        for a in (l-.12,r):
            g.mould(a,a+.12,z,t+.11,.095,trim)
        g.mould(l,r,t,t+.11,.095,trim)
        g.mould(l-.19,r+.19,z-.13,z,.26,'chalk')
        if b in (2205,1783,1779,2211) and j%3!=2:
            railing(g,F0,l-.08,r+.08,z,.02,.36,h=.61,step=.18)
        if b in (2205,2208,1782,1779,1775,2212) and (j+b)%3==0:
            garden_window(g,x,z+.04,j)
        if b in (2205,2206,1781,2210,1776) and not dense:
            for a in (l-.49,r+.14):
                g.box(a,a+.35,-.075,0,z,t,'shutter_green' if b==2205 else 'shutter_wood',skip=('back',))
                for h in (z+.19,t-.22):
                    g.box(a,a+.35,-.10,-.075,h,h+.055,wood)
    g.mould(0,w,GF-.09,GF+.12,.23,'chalk')
    g.mould(-.05,w+.05,top-.24,top-.04,.41,wood)
    g.mould(-.08,w+.08,top-.04,top+.1,.46,'roof')
    if b in (2205,1783,1776,2211):
        for i in range(n*4):
            h=GF+.17+i*FH/4
            for a in (0,w-.29):
                g.box(a,a+.29,-.075,0,h,h+.74,'chalk',skip=('back',))
    if b in (2205,1780,2209):
        vine(g,.32,GF+FH*1.85,b,3.48)


def storefront(g,w,wood):
    # A florist with a recessed door, panelled stall riser and clerestory.
    left,right=.34,w-2.78
    for x in (left,right):
        g.mould(x-.15,x+.15,.02,2.83,.22,wood)
    for j in range(4):
        x=left+(right-left)*j/4
        dx=(right-left)/4
        shop_window_cards(g,F0,x,x+dx,.57,2.61,.023,'int_shop',1,j)
        sash(g,F0,x,x+dx,.57,2.61,.045,wood,split=.78,vbars=0)
        g.mould(x+.03,x+dx-.03,.06,.55,.14,wood)
        g.mould(x+.11,x+dx-.11,.15,.46,.16,'petrol')
    for h in (.58,1.18):
        g.box(right-1.18,right,-.28,-.06,h,h+.06,'honey')
        for j in range(3):
            x=right-1+j*.33
            g.cyl(x,-.165,h+.06,h+.23,.078,7,'pot',r1=.11)
            g.sphere((x,-.18,h+.31),.14,6,3,'plant',sz=1.27)
    g.mould(w-2.06,w-.62,-.16,.13,.36,'ashlar')
    g.mould(left-.19,right+.19,2.65,3.29,.23,wood)
    g.mould(left-.24,right+.24,3.28,3.39,.32,'honey')
    g.sign(((left+right)/2,-.235,2.97),(1,0,0),3.8,.36,lib.word_rect('ÇİÇEKÇİ'))
    hang_sign(g,F0,right-.2,3.35,'flower',arm=1.36)
    for i in range(5):
        x=left+.45+i*.54
        z=.31+(i%3)*.13
        g.cyl(x,-.36,-.16,z,.14,8,'pot',r1=.22)
        g.cyl(x,-.36,z-.07,z,.237,8,'roof_pale')
        for j in range(7):
            a=j*2.4
            p=(x+.22*math.cos(a),-.36+.19*math.sin(a),z+.28+.084*(j%3))
            g.beam((x,-.36,z),p,.019,.019,'plant_dark')
            g.sphere(p,.105,5,2,('flower_pink','flower_yel','flower_red')[i%3])
        g.ground_shadow(x,-.36,.41,.38)
    # A small retractable canvas only over the flowers.
    from kit_modules import awning
    awning(g,F0,left-.12,left+2.97,2.65,1.02,'teal_dark','awn_white',drop=.35,val=.14)
def append(g,part,offset=(0,0,0),replace=None):
    for face,slot,sm in zip(part.f,part.slot,part.sm):
        uv=[part.uv[j] for j in face]
        col=[part.col[j] for j in face]
        pts=[tuple(Vector(part.v[j])+Vector(offset)) for j in face]
        if slot==0 and replace:
            u,v=uv[0]
            idx=int(u*lib.AW/lib.CW)+16*int(v*lib.AH/lib.CH)
            if idx in replace:
                g.face(pts,replace[idx])
                continue
        g._push(pts,uv,col,slot,sm)


def build(b,name):
    wall,wood=HOUSES[b]
    g=House(ao=True)
    if name.startswith('K_cumba'):
        width,depth,floors={'a':(2.8,.85,1),'b':(3,.9,1),'c':(3,.9,2),'d':(2,.75,1)}[name[-1]]
        append(g,cumba(width,depth,.25,floors,3),replace={
            lib.SW['wood_mid'][0]:wood,lib.SW['wood_dark'][0]:'deep',lib.SW['wood_light'][0]:'honey'})
        for j in range(floors):
            z=j*FH
            g.mould(-width/2,width/2,z+.02,z+.17,depth+.09,wood)
            for x in (-width*.41,width*.41):
                g.beam((x,-.05,z-.72),(x,-depth+.08,z),.14,.16,'wood_dark')
        return g
    w=int(re.search(r'_w(\d+)',name)[1])
    if name.startswith('K_facade'):
        upper(g,w,int(re.search(r'_f(\d+)',name)[1]),b,wall,wood,name.endswith('_c'))
    elif name.startswith('K_ground'):
        parts=name.split('_')
        colour=parts[3]
        var=parts[4] if len(parts)>4 else 'a'
        base=ground(w,colour,name=name,var=var) if var in ('a','b') else ground2(w,colour,var,name)
        append(g,base,replace={lib.SW[colour][0]:wall,lib.SW['wood_mid'][0]:wood})
        layout=LAY2[var][w] if var in LAY2 else GROUND_LAYOUT[w]
        door=next(item[1] for item in layout if item[0]=='door')
        # Recessed paired panels, transom bars and a brass pull.
        for side in (-1,1):
            x=door+.244*side
            for low,high in ((.32,1.02),(1.18,2.04)):
                g.box(x-.206,x+.206,.18,.217,low,high,wood,skip=('back',))
                g.box(x-.164,x+.164,.162,.18,low+.05,high-.05,wood,shade=1.27,skip=('back',))
            g.box(x-.018,x+.018,.191,.245,2.2,2.65,wood,skip=('back',))
        g.box(door-.023,door+.023,.148,.22,.16,2.15,wood)
        g.box(door+.333,door+.384,.102,.161,.96,1.24,'brass')
        if b==1782:
            storefront(g,w,wood)
        elif b in (2203,2209,2215,1777):
            from street_detail import shop as dress_shop
            _,l,r=LAY2[var][w][0]
            dress_shop(g,l,r,b,var=='e')
        elif b in (2204,2205,2206,2208,1780,1775,2211,2212):
            if b in (2205,2208,1775):
                stone_arch(g,door)
            else:
                lantern(g,door,2.96)
            for j in range(2):
                g.mould(door-.92+.09*j,door+.92-.09*j,-.32,.02+j*.12,.58-.26*j,'ashlar')
            x=w-.53 if door<2 else .56
            orchard(g,x,b)
            if b in (2204,2206,1780,2211):
                vine(g,w-.27,3.47,b,2.8)
        elif b==1783:
            # Pair of deeply panelled carriage doors in the existing garage reveal.
            for i in range(2):
                a=1.91+i*1.29
                g.mould(a,a+1.275,.02,2.55,.045,'petrol')
                for j in range(3):
                    x=a+.095+j*.367
                    g.mould(x,x+.325,.19,1.79,.077,'olive')
                    glass(g,F0,x,x+.325,1.91,2.4,.061,'glass')
                g.box(a+.06,a+1.21,-.11,-.05,1.8,1.875,'petrol')
                g.sphere((a+1.12-i*.96,-.13,1.03),.052,7,3,'yellow')
            g.mould(1.72,4.68,2.59,2.77,.17,'chalk')
            orchard(g,1.24,b)
            garden_window(g,1.2,1.05,b)
            lantern(g,5.35,2.95)
        g.ground_shadow(w/2,-.05,w*.66,.87,strength=.55)
    else:
        tag=name.split('_')[3]
        append(g,shop(tag,name=tag,canvas=tag=='bufe'))
        if tag in ('lokanta','cayocagi'):
            # Keep the furniture level on the sloping pavement. The lower
            # edge of this masonry apron disappears into the downhill end.
            end=w-1.62
            g.mould(.22,end,-1.2,-.075,1.52,'ashlar')
            g.mould(.18,end+.035,-.115,.006,1.57,'chalk')
            for j in range(2):
                g.mould(end+.06,w-.22,-1.12,-.22+j*.21,1.13-j*.48,'ashlar')
            for i in range(1,round(end)):
                g.box(i-.02,i+.02,-1.54,-1.51,-1.01,-.115,'stone')
        if b==1781:
            append(g,p_simit_cart(),(w-2.58,-1.02,.02))
        if b==2207:
            produce(g,.32)
    return g


def bake(mesh, samples=16):
    # Bake short-range ambient occlusion to corner colours. A separate sample
    # per face normal prevents the front of a sill sharing its dark underside.
    coords=[v.co.copy() for v in mesh.vertices]
    tree=BVHTree.FromPolygons(coords,[tuple(f.vertices) for f in mesh.polygons if f.material_index!=2])
    colors=mesh.color_attributes['Col'].data
    rays=[]
    for j in range(samples):
        t=(j+.5)/samples
        a=j*2.399963
        rays.append(Vector((math.sqrt(t)*math.cos(a),math.sqrt(t)*math.sin(a),math.sqrt(1-t))))
    cache={}
    for f in mesh.polygons:
        if f.material_index in (1,2) or f.center.y>1:
            continue
        n=f.normal
        if n.length<.9:
            continue
        rot=n.to_track_quat('Z','Y')
        for li in f.loop_indices:
            vi=mesh.loops[li].vertex_index
            k=vi,tuple(round(c,2) for c in n)
            if k not in cache:
                origin=coords[vi].lerp(f.center,.028)+n*.013
                blocked=0
                for ray in rays:
                    dist=tree.ray_cast(origin,rot@ray,1.05)[3]
                    if dist is not None:
                        blocked+=1-dist/1.05
                cache[k]=blocked/len(rays)
            v=cache[k]
            r,g,b,a=colors[li].color
            colors[li].color=(r*(1-.47*v),g*(1-.44*v),b*(1-.33*v),a)


def main(out):
    folder=ROOT/'public/map/besiktas/tiles'
    names=json.loads((folder/'manifest.json').read_text())['modules']
    lots={}
    for file in sorted(folder.glob('*_*.json')):
        for p in json.loads(file.read_text())['placements']:
            b=p.get('b')
            name=names[p['m']]
            if b in HOUSES and name.startswith(('K_ground_','K_facade_','K_cumba_','K_shop_')):
                if p.get('s',[1]*3)[2]>.1:
                    lots.setdefault(b,[]).append((name,p))
    assert set(lots)==set(HOUSES)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for key in ('M_kit','M_signs','M_shadow','M_kit2'):
        lib.MAT[key]=bpy.data.materials.new(key)
    with tempfile.TemporaryDirectory() as tmp:
        paint=atlas(Path(tmp)/'limewash.png')
    for b,parts in sorted(lots.items()):
        assert sum(n.startswith('K_facade_') for n,p in parts)==1
        for name,p in parts:
            title=f'B{b}_{name}'
            g=build(b,name)
            me=lib.to_mesh(g,title,extra_material=paint)
            bake(me)
            ob=bpy.data.objects.new(title,me)
            bpy.context.scene.collection.objects.link(ob)
            ob['lot']=b
            # The loader instantiates modules with the original transform.
            # Store real positions for the editable Blender street scene.
            x,y,z=p['p']
            ob.location=(x+978,676-z,y-17.5)
            ob.rotation_euler.z=2*math.atan2(p['r'][1],p['r'][3])
            ob.scale=tuple(p.get('s',(1,1,1))[i] for i in (0,2,1))
    bpy.ops.wm.save_as_mainfile(filepath=str(out.with_suffix('.blend')))
    for ob in bpy.context.scene.objects:
        ob.location=(0,0,0)
        ob.rotation_euler.z=0
        ob.scale=(1,1,1)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',export_vertex_color='ACTIVE',
        export_texcoords=True,export_image_format='WEBP',export_image_quality=94,
        export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,export_draco_texcoord_quantization=14,
        export_draco_color_quantization=8)
    print('Pilot complete',len(lots),len(bpy.context.scene.objects))


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]).resolve())
