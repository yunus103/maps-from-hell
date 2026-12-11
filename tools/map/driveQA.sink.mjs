// Tiny local file sink for driveQA.ts: the page POSTs results and canvas screenshots here, since the Vite dev server
// has no write endpoint. Only writes plain file names into the review folder.
// node tools/map/driveQA.sink.mjs [port=5199] [dir=assets/raw/map/review/besiktas]
import { createServer } from 'node:http';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const port = Number(process.argv[2] ?? 5199);
const dir = resolve(process.argv[3] ?? 'assets/raw/map/review/besiktas');
mkdirSync(dir, { recursive: true });

createServer((req, res) => {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Headers', '*');
  if (req.method === 'OPTIONS') return res.end();
  const name = new URL(req.url ?? '/', 'http://x').searchParams.get('name') ?? '';
  if (req.method !== 'POST' || !/^[\w.-]+\.(json|png|jpg)$/.test(name)) {
    res.statusCode = 400;
    return res.end('bad request');
  }
  const chunks = [];
  req.on('data', (c) => chunks.push(c));
  req.on('end', () => {
    let body = Buffer.concat(chunks);
    // Images arrive as data URLs (canvas.toDataURL).
    if (!name.endsWith('.json')) body = Buffer.from(body.toString().replace(/^data:image\/\w+;base64,/, ''), 'base64');
    writeFileSync(join(dir, name), body);
    console.log(`wrote ${name} (${body.length} B)`);
    res.end('ok');
  });
}).listen(port, () => console.log(`driveQA sink on :${port} -> ${dir}`));
