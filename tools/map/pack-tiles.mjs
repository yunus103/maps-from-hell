// Packs a build's tile JSON (far.json + one <key>.json per 128 m cell, all read at startup) into one tiles/pack.json
// per tile set, so startup fetches one file instead of ~135 (world/tiles/tileData.ts reads it). Runs after
// `vite build` (npm run build); the dev server has no pack and reads the single files.
//   node tools/map/pack-tiles.mjs [--out dist]
import { existsSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const i = process.argv.indexOf('--out');
const MAP = resolve(ROOT, i < 0 ? 'dist' : process.argv[i + 1], 'map');
if (MAP.startsWith(resolve(ROOT, 'public'))) throw new Error('pack-tiles works on a build (--out dist), never on public/');

const tileDirs = (dir) =>
  readdirSync(dir).flatMap((f) => {
    const p = resolve(dir, f);
    if (!statSync(p).isDirectory()) return [];
    return f === 'tiles' && existsSync(resolve(p, 'manifest.json')) ? [p] : tileDirs(p);
  });

for (const dir of tileDirs(MAP)) {
  const manifest = JSON.parse(readFileSync(resolve(dir, 'manifest.json'), 'utf8'));
  const files = ['far.json', ...manifest.tiles.map((t) => `${t.key}.json`)];
  if (files.some((f) => !existsSync(resolve(dir, f)))) {
    console.log(`[pack-tiles] ${dir}: already packed or incomplete, skipped`);
    continue;
  }
  const [far, ...tiles] = files.map((f) => JSON.parse(readFileSync(resolve(dir, f), 'utf8')));
  writeFileSync(resolve(dir, 'pack.json'), JSON.stringify({ far, tiles }));
  for (const f of files) rmSync(resolve(dir, f));
  console.log(`[pack-tiles] ${dir}: ${files.length} files -> pack.json`);
}
