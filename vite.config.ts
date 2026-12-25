import { execSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { gzipSync } from 'node:zlib';
import { defineConfig, type Plugin } from 'vite';
import { hashedNames, type Copy } from './src/net/hashedNames.ts'; // the extension: Vite's native config loader wants it

// Short commit id of the build, sent with feedback and analytics. CI clones may lack .git (Vercel), so the hosts'
// commit variables come first.
function buildId(): string {
  const sha = process.env.WORKERS_CI_COMMIT_SHA ?? process.env.VERCEL_GIT_COMMIT_SHA;
  if (sha) return sha.slice(0, 7);
  try {
    return execSync('git rev-parse --short HEAD', { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim();
  } catch {
    return 'unknown';
  }
}

// rapier3d-compat carries its wasm as base64 inside the JS (4 MB to download, parse and decode on the main thread).
// The same file ships next to it: import that as a hashed asset and let the browser compile it while it downloads.
function rapierWasm(): Plugin {
  return {
    name: 'rapier-wasm',
    transform(code, id) {
      if (!/rapier3d-compat[\\/]dist[\\/]rapier\.mjs(\?|$)/.test(id)) return;
      const out = code.replace(/\w+\.toByteArray\("AGFzbQ[^"]*"\)\.buffer/, 'rapierWasmUrl');
      if (out === code) this.error('rapier-wasm: the inlined wasm was not found (rapier3d-compat changed?)');
      return { code: `import rapierWasmUrl from './rapier_wasm3d_bg.wasm?url';\n${out}`, map: null };
    },
  };
}

// Map, model and decoder files get a copy under assets/ with a content hash in its name, which the hosts cache for good
// (public/_headers); src/net/files.ts sends every fetch there. The plain files stay for everything else.
const PUBLIC = resolve(import.meta.dirname, 'public');
const HASHED_DIRS = ['map', 'models', 'draco'];
const HASHED_TYPES = /\.(glb|astc|webp|png|jpg|ktx2|wasm|js)$/;
const PART = 1e6; // bytes: what a line that keeps dropping has to get through in one go
type Hashed = Map<string, { copy: Copy; data: Buffer }>;
function hashedFiles(): Hashed {
  const out: Hashed = new Map();
  for (const dir of HASHED_DIRS)
    for (const f of readdirSync(resolve(PUBLIC, dir), { recursive: true, encoding: 'utf8' })) {
      if (!HASHED_TYPES.test(f)) continue;
      const file = `${dir}/${f.replaceAll('\\', '/')}`;
      const raw = readFileSync(resolve(PUBLIC, file));
      const zip = /\.(glb|astc)$/.test(file);
      const data = zip ? gzipSync(raw, { level: 9 }) : raw;
      const hash = createHash('sha256').update(data).digest('hex').slice(0, 10);
      out.set(file, { copy: [hash, zip ? Math.ceil(data.length / PART) : 0], data });
    }
  return out;
}

function hashedAssets(files: Hashed): Plugin {
  let outDir = '';
  return {
    name: 'hashed-assets',
    apply: 'build',
    configResolved(c) {
      outDir = resolve(c.root, c.build.outDir);
    },
    // index.html's preloads: point at the hashed copies, and add the two files only a build has: rapier's wasm (its
    // name) and the packed tile data (tools/map/pack-tiles.mjs).
    transformIndexHtml: {
      order: 'post',
      handler(html, { bundle }) {
        const wasm = Object.keys(bundle ?? {}).find((f) => /rapier.*\.wasm$/.test(f));
        const preload = (href: string, more = {}) => ({ tag: 'link', attrs: { rel: 'preload', as: 'fetch', crossorigin: '', href, ...more }, injectTo: 'head' as const });
        return {
          html: html.replace(/(<link rel="preload"[^>]* href=")\/?([^"]+)("[^>]*>)/g, (_m, tag: string, file: string, end: string) => {
            if (!existsSync(resolve(PUBLIC, file))) throw new Error(`index.html preloads ${file}, which is not in public/`);
            const made = files.get(file);
            if (!made) return `${tag}/${file}${end}`;
            return hashedNames(file, made.copy).map((name) => `${tag}/${name}" data-file="/${file}${end}`).join('\n    '); // data-file: what the game calls it (net/files.ts)
          }),
          tags: [preload(`/${wasm}`), preload('/map/besiktas/tiles/pack.json', { fetchpriority: 'low' })],
        };
      },
    },
    closeBundle() {
      for (const [file, { copy, data }] of files) {
        const names = hashedNames(file, copy);
        const size = Math.ceil(data.length / names.length);
        mkdirSync(dirname(resolve(outDir, names[0])), { recursive: true });
        names.forEach((name, i) => writeFileSync(resolve(outDir, name), data.subarray(i * size, (i + 1) * size)));
      }
    },
  };
}

export default defineConfig(({ command }) => {
  const hashed: Hashed = command === 'build' ? hashedFiles() : new Map();
  const copies = Object.fromEntries([...hashed].map(([file, { copy }]) => [file, copy]));
  return {
    plugins: [rapierWasm(), hashedAssets(hashed)],
    define: { __BUILD__: JSON.stringify(buildId()), __HASHED__: JSON.stringify(copies) },
    // The game and ?viewer use the same entry. Nested worktrees and offline
    // review pages also contain HTML, but aren't entries for this server.
    // rapier is served as is, through rapierWasm() above.
    optimizeDeps: { entries: ['index.html'], exclude: ['@dimforge/rapier3d-compat'] },
    build: {
      license: { fileName: 'licenses.txt' }, // the bundled libraries' licence texts; public/privacy.html links it
      // Vite's defaults, but Safari 16.4: iPhones that stay on iOS 15 or 16.0 can't parse three's static blocks.
      target: ['chrome111', 'edge111', 'firefox114', 'safari15.4', 'ios15.4'],
      // Its own chunk, so that it runs before the shared chunks that load models as they are imported.
      rolldownOptions: { output: { codeSplitting: { groups: [{ name: 'net', test: /src[\\/](net[\\/](files|hashedNames)|ui[\\/]boot)\.ts/ }] } } },
    },
    server: {
      watch: { ignored: ['**/.claude/worktrees/**', '**/assets/raw/**'] },
      warmup: { clientFiles: ['./src/main.ts'] },
    },
  };
});
