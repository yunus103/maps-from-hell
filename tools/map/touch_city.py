"""Look touch-ups on the shipped Beşiktaş/Karaköy map: deterministic, safe to run again on its own output or on a newer map.

python tools/map/touch_city.py [--source DIR] [--dest DIR] [--only pass,...]     (default: public/map/besiktas in place)

Reads the shipped files, drops what an earlier run added (touch_ nodes, the passes' own kit modules) and applies the
passes in order; only changed files are written. Placements and meshes inside the landmark groups' footprints
(assets/raw/map/landmarks/*/patch.json) and their lmx_ geometry stay as they are. Road graph, anchors and collision
files are never written.
"""
import argparse
import importlib
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from touch_lib import MARK, ROOT, City  # noqa: E402

PASSES = ['coplanar']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source', type=Path, default=ROOT / 'public/map/besiktas')
    ap.add_argument('--dest', type=Path)
    ap.add_argument('--only')
    o = ap.parse_args()
    city = City(o.source)
    for name in o.only.split(',') if o.only else PASSES:
        stats = Counter()
        importlib.import_module('touch_' + name).run(city, stats)
        print(name, dict(stats), flush=True)
    city.save(o.dest or o.source)


if __name__ == '__main__':
    main()
