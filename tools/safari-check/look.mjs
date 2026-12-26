// node look.mjs <dir with dist-commit and dist-reference> <out> mac | chrome <playwright dir>
// The same drive with the same stops for a picture, once per build and switch: holes, missing pieces, flicker.
import fs from 'node:fs';
import path from 'node:path';
import { openDesk } from './desk.mjs';
import { sleep, startLab } from './lab.mjs';

const [, , builds, out, kind, playwright] = process.argv;
const EVERY = 60; // m between two pictures
const RUNS = [['new', 'commit', ''], ['new-occl0', 'commit', '&occl=0'], ['new-staged0', 'commit', '&staged=0'], ['old', 'reference', '']];

const lab = startLab({ port: 8125, out });
const desk = await openDesk(lab, kind, playwright);

// In the page: a picture each time the car has come another EVERY metres, and a second one two frames later (flicker).
const LOOK = `(async () => {
  const T = __perf.routes.tour, c = document.querySelector('.game-canvas'), copy = document.createElement('canvas');
  [copy.width, copy.height] = [c.width, c.height];
  const at = [], sent = [];
  let gone = 0, last = null, next = 0, done = false, again = 0;
  const take = (name) => {
    copy.getContext('2d').drawImage(c, 0, 0);
    sent.push(fetch('/__shot?' + name, { method: 'POST', body: copy.toDataURL('image/jpeg', 0.8) }));
  };
  const render = __mfh.post.render;
  __mfh.post.render = (dt) => { // right after the game drew: the picture is only there until the browser takes it
    render(dt);
    const p = __mfh.car.body.translation(), step = last ? Math.hypot(p.x - last.x, p.z - last.z) : 0;
    last = { x: p.x, z: p.z };
    if (step < 20) gone += step;
    if (again && !--again) return take(NAME + '-' + String(next - 1).padStart(2, '0') + 'b.jpg');
    if (done || gone < next * ${EVERY} || at.length === 0 && Math.hypot(p.x - __start.x, p.z - __start.z) > 30) return;
    at.push([Math.round(p.x), Math.round(p.z)]);
    take(NAME + '-' + String(next++).padStart(2, '0') + 'a.jpg');
    again = 2;
  };
  await __perf.route(T, 20);
  done = true;
  await Promise.all(sent);
  return at;
})()`;

for (const [name, build, query] of RUNS) {
  try {
    lab.use(path.join(builds, `dist-${build}`));
    await desk.freeDrive(name, `tier=medium&pr=1.5&noclip${query}`);
    const node = await lab.run(`(() => { const n = __mfh.graph.nodes[__perf.routes.tour[0]]; window.__start = { x: n.x, z: n.z }; return [n.x, n.z]; })()`);
    const at = await lab.run(LOOK.replaceAll('NAME', JSON.stringify(name)), 110000);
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
