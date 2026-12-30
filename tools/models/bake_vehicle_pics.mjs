// The garage's vehicle pictures, taken from its own 3D view: run after npm run build, with playwright available
// (local or via NODE_PATH). Writes public/ui/garage/vehicles/<id>.webp, transparent and cropped to the car.
// node tools/models/bake_vehicle_pics.mjs [only these ids]
import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import { preview } from 'vite';
const { chromium } = createRequire(import.meta.url)('playwright');
const VEHICLES = ['sedan', 'moto', 'van', 'minivan', 'taxi', 'hatch', 'esuv', 'muscle', 'super'];
const only = process.argv.slice(2);
const WIDTH = 256; // px
const SOLID = 225; // alpha: the floor and its shadow are thinner than this and go, the car is not
const out = new URL('../../public/ui/garage/vehicles/', import.meta.url);
const browser = await chromium.launch({ channel: 'chrome', args: ['--mute-audio'] });
try {
  const server = await preview({ preview: { host: '127.0.0.1', port: 0, open: false } });
  try {
    const url = 'http://127.0.0.1:' + server.httpServer.address().port;
    const page = await browser.newPage({ viewport: { width: 896, height: 700 }, deviceScaleFactor: 2 });
    await page.route('**/*', (r) => (r.request().url().startsWith(url + '/') ? r.continue() : r.abort()));
    await page.addInitScript(() => {
      localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'low', muteAll: true }));
      localStorage.setItem('mfh.ftue.v1', '1');
      if (window.speechSynthesis) speechSynthesis.speak = () => {};
      // The dealer only shows a car that cannot be bought to its owner.
      localStorage.setItem('mfh.garage.v1', JSON.stringify({ wallet: 0, vehicles: ['super'], won: { super: { color: '#c4161c' } } }));
      // The stage draws only when something moved: keep its last picture readable.
      const get = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, o) {
        return get.call(this, type, type === 'webgl2' ? { ...o, preserveDrawingBuffer: true } : o);
      };
    });
    await page.goto(url + '/?dev&mobile&tier=low&perf');
    await page.waitForFunction(() => window.__quality, null, { timeout: 90000 });
    await page.addStyleTag({ content: '.gar-hole { position:fixed!important; inset:0 0 188px!important; grid-area:auto!important }' });
    await mkdir(out, { recursive: true });
    for (const id of only.length ? only : VEHICLES) {
      const image = await page.evaluate(async ({ id, WIDTH, SOLID }) => {
        const garage = window.__mfh.game.garage;
        const frame = () => new Promise(requestAnimationFrame);
        const loaded = async () => {
          for (let i = 0; i < 12; i++) await frame(); // the page fills up over a few frames
          while (document.querySelector('.gar-hole').classList.contains('is-loading')) await frame();
        };
        garage.open('vehicles');
        await loaded();
        garage.show(id);
        await loaded();
        const start = performance.now(); // the view first settles on the new car
        while (performance.now() - start < 1000) await frame();
        const src = document.querySelector('.gar-canvas');
        const c = new OffscreenCanvas(src.width, src.height);
        const g = c.getContext('2d', { willReadFrequently: true });
        g.drawImage(src, 0, 0);
        const img = g.getImageData(0, 0, c.width, c.height);
        const { data } = img;
        for (let i = 3; i < data.length; i += 4) data[i] = Math.max(0, ((data[i] - SOLID) / (255 - SOLID)) * 255);
        g.putImageData(img, 0, 0);
        garage.close();
        let x0 = c.width, x1 = -1, y0 = c.height, y1 = -1;
        for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
          if (data[(y * c.width + x) * 4 + 3] < 128) continue;
          x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
        if (x1 < x0) return null;
        const [x, y, w, h] = [x0, y0, x1 - x0 + 1, y1 - y0 + 1];
        const small = new OffscreenCanvas(WIDTH, Math.round((WIDTH * h) / w));
        const s = small.getContext('2d');
        s.imageSmoothingQuality = 'high';
        s.drawImage(c, x, y, w, h, 0, 0, small.width, small.height);
        const blob = await small.convertToBlob({ type: 'image/webp', quality: 0.9 });
        return [...new Uint8Array(await blob.arrayBuffer())];
      }, { id, WIDTH, SOLID });
      if (!image) throw new Error('Empty render for ' + id);
      await writeFile(new URL(id + '.webp', out), Buffer.from(image));
      console.log(id, image.length);
    }
  } finally {
    await server.close();
  }
} finally {
  await browser.close();
}
