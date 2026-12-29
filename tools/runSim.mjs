// Runs tools/driftSim.ts or loadSim.ts through Vite's SSR loader so it can import the game's TS modules as-is.
// Usage: node tools/runSim.mjs ['{"carParamOverride": 1}'], or `node tools/runSim.mjs parts` for every vehicle, stock
// and upgraded, or `node tools/runSim.mjs loads` for what careful, normal and wild driving does to every load,
// or `node tools/runSim.mjs walls` for invisible walls on the live map (tools/map/wallCheck.ts), `turnDrive` for where
// a car can turn round in the street (tools/map/turnDrive.ts).
import { createServer } from 'vite';

// The car's model module loads files through net/files.ts, which expects a page; nothing of it is used here.
const nothing = () => {};
globalThis.window = globalThis.self = globalThis;
globalThis.addEventListener = nothing;
globalThis.document = {
  addEventListener: nothing, getElementById: () => null, querySelectorAll: () => [], createElement: () => ({ getContext: () => null, style: {} }),
};
globalThis.location = new URL('http://localhost/');
globalThis.Request = class {};
globalThis.fetch = () => new Promise(nothing);

const MAP_CHECKS = { walls: '/tools/map/wallCheck.ts', wallDrive: '/tools/map/wallDrive.ts', turnDrive: '/tools/map/turnDrive.ts' };
const server = await createServer({ cacheDir: process.env.VITE_CACHE, server: { middlewareMode: true, hmr: false }, appType: 'custom', logLevel: 'error' });
try {
  const check = MAP_CHECKS[process.argv[2]];
  const sim = await server.ssrLoadModule(check ?? (process.argv[2] === 'loads' ? '/tools/loadSim.ts' : '/tools/driftSim.ts'));
  if (check) await sim.run(process.argv[3] ? JSON.parse(process.argv[3]) : {});
  else if (process.argv[2] === 'loads') await sim.run();
  else if (process.argv[2] === 'parts') await sim.runParts();
  else await sim.run(process.argv[2] ? JSON.parse(process.argv[2]) : {});
} finally {
  await server.close();
}
if (process.argv[2] in MAP_CHECKS) process.exit(); // the city's modules keep a timer going
