# Renders the blockout review images into assets/raw/map/review/blockout/ (nothing is saved to the .blend).
# Run headless: blender --background ..\city.blend --python render_blockout.py
# overview_legend: buildings tinted per district with a legend. overview: the same plus the street graph
# (white street, red trap candidate, yellow FTUE candidate, orange ramp) and place pins (shop blue, home green,
# mechanic/garage/dealer purple; spawn white, FTUE spawn yellow).
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.normpath(os.path.join(HERE, "..", "review"))
sys.path.insert(0, REVIEW)
sys.path.insert(0, HERE)
import cameras  # noqa: E402
import layout as L  # noqa: E402

OUT = os.path.join(REVIEW, "blockout")
TINT = {"mahalle": (0.85, 0.45, 0.35), "carsi": (0.9, 0.75, 0.3), "sahil": (0.35, 0.65, 0.85),
        "sanayi": (0.55, 0.5, 0.6), "meydan": (0.5, 0.8, 0.45)}


def flat(name, rgb, emit=False, strength=2.0):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    if emit:
        sh = nt.nodes.new("ShaderNodeEmission")
        sh.inputs["Color"].default_value = (*rgb, 1)
        sh.inputs["Strength"].default_value = strength
    else:
        sh = nt.nodes.new("ShaderNodeBsdfPrincipled")
        sh.inputs["Base Color"].default_value = (*rgb, 1)
        sh.inputs["Roughness"].default_value = 0.9
    nt.links.new(sh.outputs[0], out.inputs[0])
    return m


sc = bpy.context.scene
cameras._setup(sc)

# Street views first, with the plain grey blockout.
cameras.render_all(OUT, [c[0] for c in cameras.CAMERAS if c[3] is None])

# District tints + legend (in the sea, top right of the frame).
for d, rgb in TINT.items():
    ob = bpy.data.objects.get(f"BLD_{d}")
    if ob:
        ob.data.materials.clear()
        ob.data.materials.append(flat(f"tint_{d}", rgb))
legend = []
m_text = flat("lg_text", (1, 1, 1), True)


def text(body, x, y, size):
    cu = bpy.data.curves.new("lg", "FONT")
    cu.body = body
    cu.size = size
    o = bpy.data.objects.new("lg", cu)
    o.location = (x, y, 60)
    o.data.materials.append(m_text)
    sc.collection.objects.link(o)
    legend.append(o)


x0, y0 = 232.0, 330.0
text("DISTRICTS", x0, y0, 8)
for k, d in enumerate(("meydan", "mahalle", "carsi", "sahil", "sanayi")):
    y = y0 - 16 - k * 15
    bpy.ops.mesh.primitive_plane_add(size=9, location=(x0 + 4.5, y + 3.5, 60))
    sq = bpy.context.active_object
    sq.data.materials.append(flat(f"lg_{d}", TINT[d], True, 0.8))
    legend.append(sq)
    text(L.DISTRICTS[d][1], x0 + 12, y, 7)
text("mosque, clock tower,", x0, y0 - 100, 4.5)
text("plane tree, ferry pier", x0, y0 - 106, 4.5)
cameras.render_all(OUT, ["overview_legend"])
for o in legend:
    bpy.data.objects.remove(o, do_unlink=True)

# Graph overlay.
traps = {}
for o in bpy.data.objects:
    if o.name.startswith("T_"):
        traps[o["edge"]] = bool(o["ftue"])
m_street = flat("ov_street", (1, 1, 1), True)
m_trap = flat("ov_trap", (1, 0.1, 0.05), True)
m_ftue = flat("ov_ftue", (1, 0.9, 0.1), True)
m_ramp = flat("ov_ramp", (1, 0.45, 0.0), True)
for o in bpy.data.objects:
    if o.name.startswith("E_"):
        eid = int(o.name[2:])
        o.data.bevel_depth = 1.0
        o.data.materials.clear()
        m = m_ramp if o["ramp"] else m_ftue if traps.get(eid) else m_trap if eid in traps else m_street
        o.data.materials.append(m)

pin = {"shop": flat("ov_shop", (0.1, 0.35, 1), True), "home": flat("ov_home", (0.1, 0.9, 0.3), True)}
pin_other = flat("ov_other", (0.7, 0.2, 1), True)
for o in list(bpy.data.objects):
    if o.name.startswith("P_") or o.name in ("SPAWN", "FTUE_SPAWN"):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=3.5 if o.name[0] == "P" else 5, location=o.location)
        s = bpy.context.active_object
        m = pin.get(o.get("kind"), pin_other) if o.name[0] == "P" else m_ftue if o.name == "FTUE_SPAWN" else m_street
        s.data.materials.append(m)

cameras.render_all(OUT, ["overview"])
print("RENDER_OK", OUT)
