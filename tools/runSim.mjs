// Runs tools/driftSim.ts through Vite's SSR loader so it can import the game's TS modules as-is.
// Usage: node tools/runSim.mjs ['{"carParamOverride": 1}'], or `node tools/runSim.mjs parts` for every vehicle, stock
// and upgraded.
import { createServer } from 'vite';

// The car's model module loads files through net/files.ts, which expects a page; nothing of it is used here.
const nothing = () => {};
globalThis.window = globalThis;
globalThis.addEventListener = nothing;
globalThis.document = {
  addEventListener: nothing, getElementById: () => null, querySelectorAll: () => [], createElement: () => ({ getContext: () => null, style: {} }),
};
globalThis.location = new URL('http://localhost/');
globalThis.Request = class {};
globalThis.fetch = () => new Promise(nothing);

const server = await createServer({ server: { middlewareMode: true, hmr: false }, appType: 'custom', logLevel: 'error' });
try {
  const sim = await server.ssrLoadModule('/tools/driftSim.ts');
  if (process.argv[2] === 'parts') await sim.runParts();
  else await sim.run(process.argv[2] ? JSON.parse(process.argv[2]) : {});
} finally {
  await server.close();
}
