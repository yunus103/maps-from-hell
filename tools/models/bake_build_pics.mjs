// The car from the scrapyard after each of its days, for the title card, the slip and the garage: taken from the garage's own
// 3D view like bake_vehicle_pics.mjs, all from the same spot and with the same crop, so that it stands still from day to day.
// Run after npm run build, with playwright available (local or via NODE_PATH): node tools/models/bake_build_pics.mjs
// Writes public/ui/build/<vehicle>_<days>.webp, from the paint on one for each colour: <vehicle>_<days>_<colour>.webp, and
// one in stripes of all of them for as long as the colour is open: <vehicle>_<days>_open.webp (`mix` as argument: only these)
import { createRequire } from 'node:module';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { preview } from 'vite';
const { chromium } = createRequire(import.meta.url)('playwright');
const VEHICLE = 'super';
const PAINTED = 4; // days
const DAYS = 7;
const WIDTH = 448; // px
const SOLID = 250; // alpha: the car, not the shadow under it
const ROOM = 0.03; // of the width: for the shadow around the car, which fades out in it
const FLOOR = [72 * 3, 72 * 6]; // indices of the stage's floor disc and its stripe (garageStage.ts): not in the picture
const SLANT = 0.35; // of the stripes
const out = new URL('../../public/ui/build/', import.meta.url);

const builds = await readFile(new URL('../../src/game/builds.ts', import.meta.url), 'utf8');
const entry = builds.slice(builds.indexOf(`vehicle: '${VEHICLE}'`));
const colors = [...entry.slice(0, entry.indexOf('],\n')).matchAll(/id: '(\w+)'.*color: '(#\w+)'/g)].map(([, id, color]) => ({ id, color }));
const shots = Array.from({ length: DAYS - 1 }, (_, i) => i + 1).flatMap((done) =>
  done < PAINTED ? [{ name: `${VEHICLE}_${done}`, done, color: colors[0].color }] : colors.map((c) => ({ name: `${VEHICLE}_${done}_${c.id}`, done, color: c.color })));

async function mix(page, done) {
  const files = await Promise.all(colors.map(({ id }) => readFile(new URL(`${VEHICLE}_${done}_${id}.webp`, out), 'base64')));
  const image = await page.evaluate(async ([files, ROOM, SLANT]) => {
    const layers = [];
    let c, g;
    for (const file of files) {
      const bitmap = await createImageBitmap(await (await fetch('data:image/webp;base64,' + file)).blob());
      c = new OffscreenCanvas(bitmap.width, bitmap.height);
      g = c.getContext('2d');
      g.drawImage(bitmap, 0, 0);
      layers.push(g.getImageData(0, 0, c.width, c.height));
    }
    const px = g.createImageData(c.width, c.height);
    const stripe = (c.width * (1 - 2 * ROOM)) / files.length;
    for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
      const at = x - c.width * ROOM + SLANT * (y - c.height / 2);
      const k = Math.max(1, Math.min(files.length - 1, Math.round(at / stripe))); // the closest edge, a pixel wide
      const right = Math.max(0, Math.min(1, at - k * stripe + 0.5));
      for (let i = (y * c.width + x) * 4, end = i + 4; i < end; i++) px.data[i] = layers[k - 1].data[i] * (1 - right) + layers[k].data[i] * right;
    }
    g.putImageData(px, 0, 0);
    return [...new Uint8Array(await (await c.convertToBlob({ type: 'image/webp', quality: 0.88 })).arrayBuffer())];
  }, [files, ROOM, SLANT]);
  await writeFile(new URL(`${VEHICLE}_${done}_open.webp`, out), Buffer.from(image));
  console.log(done, 'open', image.length);
}

async function shoot(browser) {
  const server = await preview({ preview: { host: '127.0.0.1', port: 0, open: false } });
  try {
    const url = 'http://127.0.0.1:' + server.httpServer.address().port;
    const page = await browser.newPage({ viewport: { width: 896, height: 700 }, deviceScaleFactor: 2 });
    page.on('pageerror', (e) => console.error(e));
    await page.route('**/*', (r) => (r.request().url().startsWith(url + '/') || /^(data|blob):/.test(r.request().url()) ? r.continue() : r.abort()));
    await page.addInitScript((floor) => {
      localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'high', muteAll: true }));
      localStorage.setItem('mfh.ftue.v1', '1');
      if (window.speechSynthesis) speechSynthesis.speak = () => {};
      // The stage draws only when something moved: keep its last picture readable.
      const get = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, o) {
        return get.call(this, type, type === 'webgl2' ? { ...o, preserveDrawingBuffer: true } : o);
      };
      const draw = WebGL2RenderingContext.prototype.drawElements;
      WebGL2RenderingContext.prototype.drawElements = function (mode, n, ...rest) {
        if (!floor.includes(n)) draw.call(this, mode, n, ...rest);
      };
    }, FLOOR);
    // `won`: the finished car, bare, belongs to the player and has the colour from the save.
    const open = async (won) => {
      if (won) await page.evaluate((v) => localStorage.setItem('mfh.build.v1', JSON.stringify(v)), { built: { [VEHICLE]: DAYS }, scenes: { [VEHICLE]: DAYS }, colors: { [VEHICLE]: won } });
      await page.goto(url + '/?dev&perf&noclip');
      await page.waitForFunction(() => window.__quality, null, { timeout: 180000 });
      await page.addStyleTag({ content: '.gar-hole { position:fixed!important; inset:0 0 188px!important; grid-area:auto!important }' });
      await page.evaluate(prepare, { VEHICLE, SOLID });
    };
    const prepare = async ({ VEHICLE, SOLID }) => {
      const garage = window.__mfh.game.garage;
      const frame = () => new Promise(requestAnimationFrame);
      // The turntable rests for some seconds after a touch of the wheel: before it has turned at all.
      const rest = () => document.querySelector('.gar-canvas')?.dispatchEvent(new WheelEvent('wheel', { deltaY: 0, cancelable: true }));
      const settle = async (ms) => {
        const loading = () => document.querySelector('.gar-hole').classList.contains('is-loading');
        for (let i = 0; i < 12 || loading(); i++) {
          rest();
          await frame();
        }
        for (const start = performance.now(); performance.now() - start < ms; ) {
          rest();
          await frame();
        }
      };
      garage.open('vehicles');
      await settle(500);
      window.taken = new Map();
      window.take = async ({ name, done, color }) => {
        garage.show(VEHICLE, done && { vehicle: VEHICLE, done, color });
        await settle(1200);
        const src = document.querySelector('.gar-canvas');
        const c = new OffscreenCanvas(src.width, src.height);
        const g = c.getContext('2d', { willReadFrequently: true });
        g.drawImage(src, 0, 0);
        const { data } = g.getImageData(0, 0, c.width, c.height);
        const box = [c.width, c.height, -1, -1];
        for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
          if (data[(y * c.width + x) * 4 + 3] < SOLID) continue;
          box[0] = Math.min(box[0], x); box[1] = Math.min(box[1], y); box[2] = Math.max(box[2], x); box[3] = Math.max(box[3], y);
        }
        window.taken.set(name, c);
        return box;
      };
      window.finish = async (name, [x0, y0, x1, y1], WIDTH, fade) => {
        const [w, h] = [x1 - x0 + 1, y1 - y0 + 1];
        const small = new OffscreenCanvas(WIDTH, Math.round((WIDTH * h) / w));
        const s = small.getContext('2d');
        s.imageSmoothingQuality = 'high';
        s.drawImage(window.taken.get(name), x0, y0, w, h, 0, 0, small.width, small.height);
        const px = s.getImageData(0, 0, small.width, small.height);
        for (let y = 0; y < small.height; y++) for (let x = 0; x < small.width; x++) {
          const edge = Math.min(x, small.width - 1 - x, small.height - 1 - y);
          if (edge < fade) px.data[(y * small.width + x) * 4 + 3] *= edge / fade;
        }
        s.putImageData(px, 0, 0);
        const blob = await small.convertToBlob({ type: 'image/webp', quality: 0.88 });
        return [...new Uint8Array(await blob.arrayBuffer())];
      };
    };
    const take = async (shot) => {
      const box = await page.evaluate((s) => window.take(s), shot);
      if (box[2] < 0) throw new Error('Empty render for ' + shot.name);
      return box;
    };
    const save = async (name) => {
      const image = await page.evaluate(([name, crop, WIDTH, fade]) => window.finish(name, crop, WIDTH, fade), [name, crop, WIDTH, Math.floor((WIDTH * ROOM) / (1 + 2 * ROOM))]);
      await writeFile(new URL(name + '.webp', out), Buffer.from(image));
      console.log(name, image.length);
    };
    await open();
    const boxes = [];
    for (const shot of shots) boxes.push(await take(shot));
    const [x0, y0, x1, y1] = [Math.min, Math.min, Math.max, Math.max].map((f, i) => f(...boxes.map((b) => b[i])));
    const room = Math.round((x1 - x0) * ROOM);
    const crop = [x0 - room, y0, x1 + room, y1 + room];
    await mkdir(out, { recursive: true });
    for (const { name } of shots) await save(name);
    for (const { id } of colors) {
      const name = `${VEHICLE}_${DAYS}_${id}`;
      await open(id);
      await take({ name });
      await save(name);
    }
  } finally {
    await server.close();
  }
}

const browser = await chromium.launch({ channel: 'chrome', args: ['--mute-audio'] });
try {
  if (process.argv[2] !== 'mix') await shoot(browser);
  const page = await browser.newPage();
  for (let done = PAINTED; done < DAYS; done++) await mix(page, done);
} finally {
  await browser.close();
}
