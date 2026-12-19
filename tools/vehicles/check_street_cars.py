"""Check the shipped player vehicle contract without loading Blender."""
from pathlib import Path
import json
import struct

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "public/models/vehicles"


def check(vid):
    data = (MODELS / (vid + ".glb")).read_bytes()
    magic, version, length, n, kind = struct.unpack_from("<4sIII4s", data)
    assert (magic, version, length, kind) == (b"glTF", 2, len(data), b"JSON")
    doc = json.loads(data[20:20+n])
    binary = data[28+n:]
    assert data[24+n:28+n] == b"BIN\0"
    for view in doc["bufferViews"]:
        assert view.get("byteOffset", 0) + view["byteLength"] <= len(binary)
    nodes = {node["name"]: node for node in doc["nodes"]}
    assert len(nodes) == len(doc["nodes"])
    for socket in ("horn", "roof", "mirror", "rear"):
        assert len(nodes["socket_" + socket]["translation"]) == 3
    if vid == "sedan":
        assert {"courier_box", "roof_rack", "passenger", "liners"} <= nodes.keys()
        assert abs(nodes["body"].get("translation", [0, 0, 0])[1]) < .001
        assert abs(nodes["socket_roof"]["translation"][1] - 1.562) < .005
    if vid == "taxi":
        assert "roof_sign" in nodes
    wheels = ("F", "R") if vid == "moto" else ("FL", "FR", "RL", "RR")
    for suffix in wheels:
        node = nodes["wheel_" + suffix]
        x, y, z = node["translation"]
        assert "mesh" in node and .18 < y < .48 and (z > 0) == suffix.startswith("F")
        if len(suffix) > 1:
            assert (x > 0) == suffix.endswith("L")
        if vid == "sedan":
            wheel, = doc["meshes"][node["mesh"]]["primitives"]
            bounds = doc["accessors"][wheel["attributes"]["POSITION"]]
            assert abs(y + bounds["min"][1]) < .001, "wheel moved off the ground"
    body = doc["meshes"][nodes["body"]["mesh"]]
    p, = body["primitives"]
    assert {"NORMAL", "TEXCOORD_0", "COLOR_0"} <= p["attributes"].keys()
    paint = doc["materials"][p["material"]]
    assert paint["name"] == "paint" and paint.get("alphaMode", "OPAQUE") == "OPAQUE"
    texture = doc["textures"][paint["pbrMetallicRoughness"]["baseColorTexture"]["index"]]
    image = doc["images"][texture["extensions"]["EXT_texture_webp"]["source"]]
    assert image["name"] == ("coat_sedan" if vid == "sedan" else "coat_v4")
    view = doc["bufferViews"][image["bufferView"]]
    offset = view.get("byteOffset", 0)
    atlas = binary[offset:offset+view["byteLength"]]
    assert atlas[8:16] == b"WEBPVP8X" and atlas[20] & 16, "missing paint mask"
    size = 4096 if vid == "sedan" else 2048
    assert all(int.from_bytes(atlas[i:i+3], "little")+1 == size for i in (24, 27))
    tris = sum(doc["accessors"][p["indices"]]["count"] // 3 for m in doc["meshes"] for p in m["primitives"])
    assert tris < 65000
    print(f"{vid:8} {tris:6} triangles {len(data):8} bytes")
    return tris


if __name__ == "__main__":
    print("Total", sum(check(v) for v in "sedan hatch taxi minivan esuv van muscle moto".split()))
