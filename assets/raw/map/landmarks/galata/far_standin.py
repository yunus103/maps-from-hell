# Refits the skyline's distant Galata Tower (mesh galata_far in skyline_mid.glb, always drawn) to the tower built here.
# It still has the old tower's levels and the game lowers it by 1.2 m, so its rings come out through the new arcade,
# deck and drum and its shaft covers the door and the recessed windows. Each ring of vertices moves to a level and radius inside build_galata.py's tower; nothing else in the
# file changes. Running it again on a refitted file does nothing.
#   python assets/raw/map/landmarks/galata/far_standin.py <skyline_mid.glb> [out.glb]
import json
import math
import struct
import sys

SCALE, BASE, FOOT = 0.97, 22.24 - 1.2, 21.12      # the node's scale and height, less the skyline group's drop; the square
# old ring (local height, radius) -> height above the square, radius in metres
RINGS = {(-1.5, 6.62): (-1.5, 5.85), (27.9, 6.26): (28.0, 5.85), (28.14, 6.26): (28.2, 5.85), (28.6, 6.25): (28.6, 5.85),
         (30.0, 6.22): (30.0, 6.0), (30.0, 6.72): (30.15, 6.5), (30.85, 6.95): (30.8, 6.7), (31.6, 6.55): (31.7, 5.2),
         (35.2, 6.55): (35.0, 5.2), (37.0, 6.55): (36.9, 5.2), (37.4, 7.02): (37.42, 6.75), (38.1, 6.97): (37.55, 6.75),
         (38.1, 5.3): (37.56, 4.75), (41.0, 5.3): (40.95, 4.75), (41.3, 5.82): (41.12, 5.5), (41.95, 3.12): (42.0, 3.9),
         (44.417, 1.93): (45.6, 2.55), (46.885, 0.81): (49.2, 1.35), (48.5, 0.0): (53.9, 0.0)}
FINIAL_UP, FINIAL_SLIM = 7.44, 0.7                # everything above the cone's tip: its ball goes inside the new gilded one


def main(src, dst):
    data = bytearray(open(src, 'rb').read())
    n = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + n])
    mesh = next(m for m in doc['meshes'] if m['name'].startswith('galata_far'))
    acc = doc['accessors'][mesh['primitives'][0]['attributes']['POSITION']]
    at = 20 + n + 8 + doc['bufferViews'][acc['bufferView']].get('byteOffset', 0) + acc.get('byteOffset', 0)
    if abs(acc['max'][1] - 52.0) > 0.01:
        print('galata_far is already refitted')
        return
    lo, hi = [1e9] * 3, [-1e9] * 3
    for i in range(acc['count']):
        x, y, z = struct.unpack_from('<3f', data, at + 12 * i)
        r = math.hypot(x, z)
        ring = min(RINGS, key=lambda k: abs(k[0] - y) + abs(k[1] - r))
        if abs(ring[0] - y) + abs(ring[1] - r) < 0.03:
            h, r1 = RINGS[ring]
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
