// Draws kasket.svg and kral.svg as 960 px pictures for bake.py. Playwright has to be found (local or via NODE_PATH).
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch({ channel: 'chrome', args: ['--mute-audio'] });
try {
  const page = await browser.newPage({ viewport: { width: 960, height: 960 } });
  for (const name of ['kasket', 'kral']) {
    const svg = readFileSync(new URL(name + '.svg', import.meta.url), 'utf8').replace('<svg ', '<svg width="960" height="960" ');
    await page.setContent('<body style="margin:0;background:transparent">' + svg);
    await page.screenshot({ path: fileURLToPath(new URL(name + '.png', import.meta.url)), omitBackground: true });
  }
} finally {
  await browser.close();
}
