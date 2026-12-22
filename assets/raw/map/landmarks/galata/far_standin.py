# Refits the skyline's distant Galata Tower (mesh galata_far in skyline_mid.glb, always drawn) to the tower built here.
# It still has the old tower's levels and colours and the game lowers it by 1.2 m, so its rings come out through the new
# arcade, deck and drum and its shaft covers the door and the recessed windows. Each ring of vertices moves to a level and
# radius inside gl_tower.py's tower and takes its stone's colour (the arcade: pale piers, dark arches); nothing else in
# the file changes. Running it again on a refitted file does nothing.
#   python assets/raw/map/landmarks/galata/far_standin.py <skyline_mid.glb> [out.glb]
import json
import math
import struct
import sys

SCALE, BASE, FOOT = 0.97, 22.24 - 1.2, 21.12      # the node's scale and height, less the skyline group's drop; the square
STONE_LO, STONE, SHADE = (0.44, 0.405, 0.335), (0.52, 0.48, 0.39), (0.35, 0.315, 0.25)      # linear
PIER_R, ARCH = 5.68, (0.13, 0.1, 0.085)
# old ring (local height, radius) -> height above the square, radius in metres, stone colour (None = keep the old one)
RINGS = {(-1.5, 6.62): (-1.5, 5.85, STONE_LO), (27.9, 6.26): (28.0, 5.85, STONE), (28.14, 6.26): (28.3, 5.85, STONE), (28.6, 6.25): (28.6, 5.85, STONE),
         (30.0, 6.22): (29.4, 6.1, SHADE), (30.0, 6.72): (30.15, 6.6, None), (30.85, 6.95): (30.95, 6.75, None), (31.6, 6.55): (31.62, 5.3, "arcade"),
         (35.2, 6.55): (35.0, 5.3, "arcade"), (37.0, 6.55): (36.9, 5.3, None), (37.4, 7.02): (37.42, 6.75, None), (38.1, 6.97): (37.55, 6.75, None),
         (38.1, 5.3): (37.56, 4.75, None), (41.0, 5.3): (40.95, 4.75, None), (41.3, 5.82): (41.12, 5.5, None), (41.95, 3.12): (42.0, 3.9, None),
         (44.417, 1.93): (45.6, 2.55, None), (46.885, 0.81): (49.2, 1.35, None), (48.5, 0.0): (53.9, 0.0, None)}
FINIAL_UP, FINIAL_SLIM = 7.44, 0.7                # everything above the cone's tip: its ball goes inside the new gilded one


def main(src, dst):
    data = bytearray(open(src, 'rb').read())
    n = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + n])
    mesh = next(m for m in doc['meshes'] if m['name'].startswith('galata_far'))
    attr = mesh['primitives'][0]['attributes']
    acc, cacc = doc['accessors'][attr['POSITION']], doc['accessors'][attr['COLOR_0']]
    assert cacc['componentType'] == 5123 and cacc['type'] == 'VEC4'
    at, cat = (20 + n + 8 + doc['bufferViews'][a['bufferView']].get('byteOffset', 0) + a.get('byteOffset', 0) for a in (acc, cacc))
    if abs(acc['max'][1] - 52.0) > 0.01:
        print('galata_far is already refitted')
        return
    lo, hi = [1e9] * 3, [-1e9] * 3
    for i in range(acc['count']):
        x, y, z = struct.unpack_from('<3f', data, at + 12 * i)
        r = math.hypot(x, z)
        ring = min(RINGS, key=lambda k: abs(k[0] - y) + abs(k[1] - r))
        if abs(ring[0] - y) + abs(ring[1] - r) < 0.03:
            h, r1, col = RINGS[ring]
            if 31.0 < ring[0] < 37.1:                 # the arcade: a pier stands on every third vertex
                pier = round(math.degrees(math.atan2(x, -z)) / 7.5) % 3 == 1
                r1 = PIER_R if pier else r1
                col = col and (None if pier else ARCH)
            if col:
                struct.pack_into('<3H', data, cat + 8 * i, *(round(65535 * c) for c in col))
            k = r1 / SCALE / r if r > 1e-6 else 0.0
            p = (x * k, (h + FOOT - BASE) / SCALE, z * k)
        elif r < 0.01 and y < 0:
            p = (x, y, z)
        else:
            assert y > 48.0, (y, r)
            p = (x * FINIAL_SLIM, y + FINIAL_UP, z * FINIAL_SLIM)
        struct.pack_into('<3f', data, at + 12 * i, *p)
        q = struct.unpack_from('<3f', data, at + 12 * i)
        lo, hi = [min(a, b) for a, b in zip(lo, q)], [max(a, b) for a, b in zip(hi, q)]
    acc['min'], acc['max'] = lo, hi
    text = json.dumps(doc, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    body = bytes(data[20 + n:])
    out = bytes(data[:8]) + struct.pack('<I', 20 + len(text) + len(body)) + struct.pack('<I', len(text)) + b'JSON' + text + body
    open(dst, 'wb').write(out)
    print('galata_far refitted', acc['count'], 'vertices ->', dst)


main(sys.argv[1], sys.argv[-1])
