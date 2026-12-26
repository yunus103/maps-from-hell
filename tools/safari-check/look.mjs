// node look.mjs <dir with dist-commit and dist-reference> <out> mac | chrome <playwright dir>
// The same drive with the same stops for a picture, once per build and switch: holes, missing pieces, flicker.
import fs from 'node:fs';
import path from 'node:path';
import { openDesk } from './desk.mjs';
import { sleep, startLab } from './lab.mjs';

const [, , builds, out, kind, playwright] = process.argv;
const EVERY = 60; // m between two pictures
const COUNT = process.env.FEW ? 5 : 24;
const RUNS = process.env.FEW ? [['new', 'commit', ''], ['old', 'reference', '']] : [['new', 'commit', ''], ['new-occl0', 'commit', '&occl=0'], ['new-staged0', 'commit', '&staged=0'], ['old', 'reference', '']];

const lab = startLab({ port: 8125, out });
const desk = await openDesk(lab, kind, playwright);

// In the page: a picture each time the car has come another EVERY metres, and a second one two frames later (flicker).
const LOOK = `(async () => {
  const T = __perf.routes.tour, at = [], sent = [];
  let gone = -1, last = null, next = 0, done = false, again = 0, nearest = Infinity; // gone: m from the start, -1 until the car is there
  const take = (name) => sent.push(__lab.picture(name));
  const render = __mfh.post.render;
  __mfh.post.render = (dt) => { // right after the game drew: the picture is only there until the browser takes it
    render(dt);
    const p = __mfh.car.body.translation(), step = last ? Math.hypot(p.x - last.x, p.z - last.z) : 0;
    last = { x: p.x, z: p.z };
    if (gone >= 0) gone += Math.min(step, 5);
    else if (Math.hypot(p.x - __start.x, p.z - __start.z) < 12) gone = 0;
    if (again && !--again) return take(NAME + '-' + String(next - 1).padStart(2, '0') + 'b');
    if (done) return;
    if (AT) { // the places of the first run, as the car passes them
      if (next >= AT.length) return;
      const d = Math.hypot(p.x - AT[next][0], p.z - AT[next][1]), passed = nearest < 10 && d > nearest + 1;
      nearest = Math.min(nearest, d);
      if (!passed) return;
      nearest = Infinity;
    } else if (gone < (next + 1) * ${EVERY}) return;
    at.push([Math.round(p.x), Math.round(p.z)]);
    take(NAME + '-' + String(next++).padStart(2, '0') + 'a');
    again = 2;
  };
  const over = __perf.route(T, 24), gl = __mfh.renderer.getContext();
  while (!gl.isContextLost() && at.length < ${COUNT} && !(await Promise.race([over.then(() => true), new Promise((r) => setTimeout(r, 200))])));
  done = true;
  __perf.stopRoute();
  await Promise.all(sent);
  return at;
})()`;

let places = null;
for (const [name, build, query] of RUNS) {
  try {
    lab.use(path.join(builds, `dist-${build}`));
    await desk.freeDrive(name, `tier=medium&pr=1.5&noclip${query}`);
    const node = await lab.run(`(() => { const n = __mfh.graph.nodes[__perf.routes.tour[0]]; window.__start = { x: n.x, z: n.z }; return [n.x, n.z]; })()`);
    const at = await lab.run(LOOK.replaceAll('NAME', JSON.stringify(name)).replaceAll('AT', JSON.stringify(places)), 110000);
    places ??= at;
    const state = await lab.run(`({ glError: __mfh.renderer.getContext().getError(), lost: __mfh.renderer.getContext().isContextLost(), stream: window.__stream && { occlusion: __stream.occlusion } })`);
    fs.appendFileSync(path.join(out, 'look.txt'), `${name}: from ${node}, pictures at ${JSON.stringify(at)}, ${JSON.stringify(state)}, errors ${JSON.stringify(lab.problems.filter((p) => p.case === name))}\n`);
    console.log(name, at.length, JSON.stringify(state));
  } catch (e) {
    console.log(`${name} broke off: ${e.stack}`);
    fs.appendFileSync(path.join(out, 'look.txt'), `${name} broke off: ${e.message}\n`);
  }
  await sleep(500);
}
await desk.close();
lab.close();
process.exit(0);
