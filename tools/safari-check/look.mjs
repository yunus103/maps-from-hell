// node look.mjs <dir with dist-commit and dist-reference> <out> mac | chrome <playwright dir>
// The same drive with the same stops for a picture, once per build and switch: holes, missing pieces, flicker.
import fs from 'node:fs';
import path from 'node:path';
import { openDesk } from './desk.mjs';
import { sleep, startLab } from './lab.mjs';

const [, , builds, out, kind, playwright] = process.argv;
const EVERY = 60; // m between two pictures
const COUNT = 10;
const RUNS = [['medium', 'commit', 'tier=medium&pr=1.5'], ['high', 'commit', 'tier=high&dpr=3&q=0'], ['desktop', 'commit', 'desktop&tier=medium&pr=1.5'], ['old', 'reference', 'tier=medium&pr=1.5']];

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

// One frame with the error state read after every draw, and what each program says about itself.
const DRAWS = `(() => {
  const r = __mfh.renderer, gl = r.getContext(), P = WebGL2RenderingContext.prototype, multi = gl.getExtension('WEBGL_multi_draw'), bad = {}, undo = [];
  let draws = 0;
  const names = new Map(r.info.programs.map((p) => [p.program, p.type + ' ' + (p.name || '') + ' #' + p.id]));
  for (const [o, keys] of [[gl, ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced']], [multi, ['multiDrawElementsWEBGL', 'multiDrawElementsInstancedWEBGL', 'multiDrawArraysWEBGL']]]) for (const k of keys) if (o?.[k]) {
    const own = Object.hasOwn(o, k), real = o[k];
    o[k] = function (...a) {
      real.apply(o, a);
      draws++;
      const e = gl.getError();
      if (e) { const n = names.get(gl.getParameter(gl.CURRENT_PROGRAM)) + ' ' + k + ' 0x' + e.toString(16); bad[n] = (bad[n] ?? 0) + 1; }
    };
    undo.push(() => own ? (o[k] = real) : delete o[k]);
  }
  gl.getError();
  __mfh.post.render(0);
  undo.forEach((f) => f());
  const logs = {};
  for (const p of r.info.programs) { const text = gl.getProgramInfoLog(p.program); if (text || !gl.getProgramParameter(p.program, gl.LINK_STATUS)) logs[names.get(p.program)] = String(text).slice(0, 300); }
  return { draws, bad, logs, limits: { textures: gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS), size: gl.getParameter(gl.MAX_TEXTURE_SIZE), varyings: gl.getParameter(gl.MAX_VARYING_VECTORS), uniforms: gl.getParameter(gl.MAX_FRAGMENT_UNIFORM_VECTORS) }, astc: !!gl.getExtension('WEBGL_compressed_texture_astc'), msaa: __mfh.post.composer.multisampling };
})()`;

let places = null;
for (const [name, build, query] of RUNS) {
  try {
    lab.use(path.join(builds, `dist-${build}`));
    await desk.freeDrive(name, `noclip&${query}`);
    const node = await lab.run(`(() => { const n = __mfh.graph.nodes[__perf.routes.tour[0]]; window.__start = { x: n.x, z: n.z }; return [n.x, n.z]; })()`);
    const at = await lab.run(LOOK.replaceAll('NAME', JSON.stringify(name)).replaceAll('AT', JSON.stringify(places)), 110000);
    places ??= at;
    const draws = await lab.run(DRAWS, 30000).catch((e) => e.message);
    const state = await lab.run(`({ glError: __mfh.renderer.getContext().getError(), lost: __mfh.renderer.getContext().isContextLost(), stream: window.__stream && { occlusion: __stream.occlusion } })`);
    fs.appendFileSync(path.join(out, 'look.txt'), `${name}: from ${node}, pictures at ${JSON.stringify(at)}, ${JSON.stringify(state)}, draws ${JSON.stringify(draws)}, errors ${JSON.stringify(lab.problems.filter((p) => p.case === name))}\n`);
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
