// After npm run build, run with playwright available (local or via NODE_PATH).
// Export the mobile garage's own transparent canvas, with a centred, UI-free camera frame.
import { createRequire } from 'node:module';
import { mkdir, writeFile } from 'node:fs/promises';
import { preview } from 'vite';
const { chromium } = createRequire(import.meta.url)('playwright');
const out = new URL('../../public/ui/garage/intro/', import.meta.url);
const browser = await chromium.launch({ channel: 'chrome' });
try {
  const server = await preview({ preview: { host: '127.0.0.1', port: 0, open: false } });
  try {
    const url = 'http://127.0.0.1:' + server.httpServer.address().port;
    const page = await browser.newPage({ viewport: { width: 896, height: 700 }, deviceScaleFactor: 2 });
    await page.route('**/*', r => r.request().url().startsWith(url + '/') ? r.continue() : r.abort());
    await page.addInitScript(() => {
      localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'low', muteAll: true }));
      localStorage.setItem('mfh.ftue.v1', '1');
    });
    await page.goto(url + '/?dev&mobile&tier=low&perf');
    await page.waitForFunction(() => window.__quality, null, { timeout: 90000 });
    // Leave the lower 188px outside the framing hole so the disc fades before the image edge.
    await page.addStyleTag({ content: '.gar-hole { position:fixed!important; inset:0 0 188px!important; grid-area:auto!important }' });
    await mkdir(out, { recursive: true });
    for (const id of ['sedan', 'minivan', 'taxi', 'moto']) {
      const image = await page.evaluate(async id => {
        const garage = window.__mfh.game.garage;
        garage.open('vehicles', { ahead: false });
        await garage.ready();
        garage.show(id);
        await garage.ready();
        const frame = () => new Promise(requestAnimationFrame);
        for (let i = 0; i < 6; i++) await frame();
        const canvas = document.querySelector('.gar-canvas');
        // Allow the fit animation to finish before capturing the turntable.
        const start = performance.now();
        while (performance.now() - start < 1000) await frame();
        let data;
        for (let i = 0; i < 12; i++) {
          await frame();
          data = canvas.toDataURL('image/webp', 0.96);
          if (data.length > 14000) break;
        }
        garage.close();
        return data;
      }, id);
      if (!image.startsWith('data:image/webp;base64,')) throw new Error('Missing WebP support');
      const bytes = Buffer.from(image.split(',')[1], 'base64');
      if (bytes.length < 10000) throw new Error('Empty render for ' + id);
      await writeFile(new URL(id + '.webp', out), bytes);
      console.log(id, bytes.length);
    }
  } finally {
    await server.close();
  }
} finally {
  await browser.close();
}
