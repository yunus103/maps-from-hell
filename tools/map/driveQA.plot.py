"""Top-down plot of a driveQA.ts run: edges green (driven clean) / red (problem) / grey (not driven), drive issues as
red crosses, carriageway sweep hits as orange rings (hollow = junction strip, low confidence), fake-street blocker
spots as blue (ok) / magenta (failed) squares.
python tools/map/driveQA.plot.py [map_dir=public/map/besiktas] [review_dir=assets/raw/map/review/besiktas]
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

map_dir = Path(sys.argv[1] if len(sys.argv) > 1 else 'public/map/besiktas')
out_dir = Path(sys.argv[2] if len(sys.argv) > 2 else 'assets/raw/map/review/besiktas')
city = json.loads((map_dir / 'city.json').read_text(encoding='utf-8'))
qa = json.loads((out_dir / 'driveqa.json').read_text(encoding='utf-8'))

xs = [p[0] for e in city['edges'] for p in e['pts']]
zs = [p[2] for e in city['edges'] for p in e['pts']]
pad, scale = 30, 3.0
x0, z0 = min(xs) - pad, min(zs) - pad
W, H = int((max(xs) + pad - x0) * scale), int((max(zs) + pad - z0) * scale)
img = Image.new('RGB', (W, H + 60), (24, 26, 30))
d = ImageDraw.Draw(img)


def px(x, z):
    return ((x - x0) * scale, (z - z0) * scale)


for poly in city.get('water', []):
    d.polygon([px(x, z) for x, z in poly['poly']], fill=(30, 50, 80))

results = {r['id']: r for r in qa['edges']}
for i, e in enumerate(city['edges']):
    r = results.get(i, {'driven': 0, 'issues': 0})
    col = (90, 90, 90) if r['driven'] == 0 else (220, 60, 50) if r['issues'] else (70, 190, 90)
    d.line([px(p[0], p[2]) for p in e['pts']], fill=col, width=max(2, int(e['width'] * scale * 0.5)))
for i, n in enumerate(city['nodes']):
    x, y = px(n['x'], n['z'])
    d.text((x + 3, y + 3), str(i), fill=(150, 150, 160))

for f in qa.get('carriageway', []):
    x, y = px(f['x'], f['z'])
    r = 7
    if 'edge' in f:
        d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 160, 0), width=3)
    else:
        d.ellipse([x - r, y - r, x + r, y + r], outline=(150, 110, 40), width=1)

for f in qa.get('fakes', []):
    e = city['edges'][f['edge']]
    # Blocker spot: arc length blockerS from the approach node.
    pts = e['pts'] if f['from'] == e['a'] else e['pts'][::-1]
    s, acc = f['blockerS'], 0.0
    bx, bz = pts[0][0], pts[0][2]
    for p, q in zip(pts, pts[1:]):
        seg = ((q[0] - p[0]) ** 2 + (q[2] - p[2]) ** 2) ** 0.5
        if acc + seg >= s:
            k = (s - acc) / seg if seg else 0
            bx, bz = p[0] + (q[0] - p[0]) * k, p[2] + (q[2] - p[2]) * k
            break
        acc += seg
    x, y = px(bx, bz)
    d.rectangle([x - 4, y - 4, x + 4, y + 4], fill=(60, 140, 255) if f['ok'] else (255, 0, 255))

issues = qa.get('issues', []) + qa.get('traffic', {}).get('issues', [])
for it in issues:
    x, y = px(it['x'], it['z'])
    d.line([x - 8, y - 8, x + 8, y + 8], fill=(255, 40, 40), width=3)
    d.line([x - 8, y + 8, x + 8, y - 8], fill=(255, 40, 40), width=3)
    d.text((x + 9, y - 6), f"{it['type']} e{it['edge']}", fill=(255, 200, 200))

c = qa['coverage']
legend = (f"driveQA {qa['when'][:16]}  edges driven {c['driven']}/{c['total']}  drive issues {len(issues)}  "
          f"carriageway hits {len(qa.get('carriageway', []))}  fakes ok {sum(f['ok'] for f in qa.get('fakes', []))}/{len(qa.get('fakes', []))}   "
          "green=clean red=issue grey=not driven | X issue | orange ring=solid in carriageway (hollow: junction, low conf.) | square=fake blocker")
d.text((10, H + 20), legend, fill=(230, 230, 230))
img.save(out_dir / 'driveqa.png')
print('wrote', out_dir / 'driveqa.png', img.size)
