"""Look touch-ups on the shipped Beşiktaş/Karaköy map: deterministic, safe to run again on its own output or on a newer map.

python tools/map/touch_city.py [--source DIR] [--dest DIR] [--only pass,...]     (default: public/map/besiktas in place)
python tools/map/touch_city.py --kit                                             (public/map/kit.glb)

Each pass is a module touch_<pass>.py with run(city, stats), kit(glb) or both. The map run reads the shipped files, drops
what an earlier run added (touch_ meshes, placements marked `touch`) and applies the passes in order; only changed files
are written. Nothing is added inside the landmark groups' footprints (assets/raw/map/landmarks/*/patch.json) and their
lmx_ geometry stays as it is, but for faces that roads lifts or trims where they lie too close to another, and the old shop
windows that windows cuts out; squares needs
landmarks/footprint/patch.json (tools/map/lm_footprint.py). Road graph and anchors are never written; collision only by
roads, which takes out the stairs it turns into slopes, and barriers, which fits it to what is drawn. The kit run always starts from the Blender export in KIT_BASE, so
running it again changes nothing.
"""
import argparse
import importlib
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from touch_lib import ROOT, City, Glb  # noqa: E402

PASSES = ['coplanar', 'stairs', 'squares', 'signs', 'walls', 'roads', 'windows', 'thin', 'barriers']  # thin marks what those before it made
KIT_BASE = '5b9560f:public/map/kit.glb'


def base_kit():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / 'kit.glb'
        base.write_bytes(subprocess.run(['git', 'show', KIT_BASE], cwd=ROOT, check=True, capture_output=True).stdout)
        return Glb(base)


def kit(modules):
    glb = base_kit()
    before = glb.tris()
    for m in modules:
        if hasattr(m, 'kit'):
            m.kit(glb)
    glb.save(ROOT / 'public/map/kit.glb')
    print('kit', before, '->', glb.tris(), 'triangles')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source', type=Path, default=ROOT / 'public/map/besiktas')
    ap.add_argument('--dest', type=Path)
    ap.add_argument('--only', help='some passes, for trying one out: the result lacks what the others add, so --dest is needed')
    ap.add_argument('--kit', action='store_true')
    o = ap.parse_args()
    if o.only and not (o.dest or o.kit):
        ap.error('--only needs --dest')
    names = o.only.split(',') if o.only else PASSES
    modules = [importlib.import_module('touch_' + name) for name in names]
    if o.kit:
        return kit(modules)
    city = City(o.source)
    city.drop_own()
    for name, m in zip(names, modules):
        if hasattr(m, 'run'):
            stats = Counter()
            m.run(city, stats)
            print(name, dict(stats), flush=True)
    city.save(o.dest or o.source)


if __name__ == '__main__':
    main()
