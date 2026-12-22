"""The painted-street trap's murals (world/traps.ts 'mural'): at each authored spot in src/world/muralSpots.json the wall
carries the real view of that same street beyond it, rendered by the game itself (render_mural.js) so that it matches the
street around it, exact from the chase camera of a car approaching in its lane. One render per face, side by side in one
image: left = the face a car driving a->b sees (looking towards b), right = b->a. To be run again when the map changes.
  python tools/map/render_mural.py [origin of the running dev server]   -> public/map/besiktas/murals/<id>.webp
The spot geometry and GAIN must match traps.ts."""
import base64
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'public/map/besiktas/murals'
gain = re.search(r'^const GAIN = ([\d.]+);', (ROOT / 'src/world/traps.ts').read_text('utf8'), re.M)[1]

with tempfile.TemporaryDirectory() as d:
    page, views = Path(d, 'page.js'), Path(d, 'views.json')
    page.write_text((ROOT / 'tools/map/render_mural.js').read_text('utf8').replace('__MURAL_GAIN__', gain), 'utf8')
    views.write_text('[{"name": "start", "cam": [-120, 5, -58], "look": [-110, 5, -58]}]', 'utf8')
    log = subprocess.run(['node', str(ROOT / 'tools/map/pilot/shots.mjs'), str(views), d, 'mural', f'--eval={page}', f'--origin={(sys.argv[1:] or ["http://localhost:5173"])[0]}'],
                         capture_output=True, text=True, encoding='utf8', check=True).stdout
faces = json.loads(next(line for line in log.splitlines() if line.startswith('eval '))[5:])
for ab, ba in zip(faces[::2], faces[1::2]):
    assert (ab['id'], ab['face'], ba['face']) == (ba['id'], 'ab', 'ba')
    img = np.concatenate([np.frombuffer(base64.b64decode(f['data']), np.uint8).reshape(f['h'], f['w'], 4) for f in (ab, ba)], 1)
    # the cut-out sky takes the colour of the nearest roof, so that no dark line shows along the edge
    near = ndimage.distance_transform_edt(img[:, :, 3] == 0, return_distances=False, return_indices=True)
    Image.fromarray(np.dstack([img[:, :, :3][tuple(near)], img[:, :, 3]])).save(OUT / f"{ab['id']}.webp", quality=88, exact=True)
    print(ab['id'], img.shape, ab['light'], ba['light'])
