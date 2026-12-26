// Hands for the phone: the iOS simulator through a running XCUITest (ui/Hands.swift), or Chrome for a dry run.
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { promisify } from 'node:util';
import { sleep } from './lab.mjs';

const sh = promisify(execFile);
const DIR = '/tmp/mfh-hands'; // Hands.swift reads its orders here

export async function simulatorPhone(udid, note) {
  let seq = 0;
  const hands = fs.existsSync(`${DIR}/ready`);
  note({ hands });

  async function order(text, ms = 12000) {
    const n = ++seq, done = `${DIR}/done-${n}`, t0 = Date.now();
    fs.writeFileSync(`${DIR}/tmp`, text);
    fs.renameSync(`${DIR}/tmp`, `${DIR}/order-${n}`);
    while (!fs.existsSync(done)) {
      if (Date.now() - t0 > ms) {
        note({ order: text, answer: 'none', ms: Date.now() - t0 });
        return null;
      }
      await sleep(25);
    }
    await sleep(10);
    const answer = fs.readFileSync(done, 'utf8');
    note({ order: text, answer: answer.slice(0, 200), ms: Date.now() - t0 });
    return answer;
  }
  let facing = 'portrait';
  return {
    name: 'simulator',
    hands,
    async open(url) { await sh('xcrun', ['simctl', 'openurl', udid, url]); },
    async turn(to) {
      await order(`turn ${to}`);
      facing = to;
    },
    home: () => order('home'),
    back: () => order('back'),
    order,
    async shot(file) {
      await sh('xcrun', ['simctl', 'io', udid, 'screenshot', '--type=jpeg', file]);
      await sh('sips', ['-Z', '1400', file]).catch(() => {});
      const { stdout } = await sh('sips', ['-g', 'pixelWidth', '-g', 'pixelHeight', file]);
      const [w, h] = [...stdout.matchAll(/: (\d+)/g)].map((m) => +m[1]);
      if (facing !== 'portrait' && w < h) await sh('sips', ['-r', facing === 'left' ? '270' : '90', file]);
    },
  };
}

// The same timeline in desktop Chrome posing as a phone: proves the scripts, not Safari.
export async function chromePhone(playwright, size) {
  const { chromium } = (await import(`file:///${path.resolve(playwright)}/index.mjs`));
  const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--enable-gpu'] });
  const context = await browser.newContext({ viewport: { width: size[0], height: size[1] }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.2 Mobile/15E148 Safari/604.1' });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  const insets = (i) => cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: i }).catch(() => {});
  return {
    name: 'chrome',
    hands: false,
    open: (url) => page.goto(url, { waitUntil: 'commit' }),
    async turn(to) {
      await insets(to === 'portrait' ? {} : { left: 62, right: 62, bottom: 21 });
      await page.setViewportSize(to === 'portrait' ? { width: size[0], height: size[1] } : { width: size[1], height: size[0] });
    },
    async home() {},
    async back() {},
    order: () => null,
    shot: (file) => page.screenshot({ path: file, type: 'jpeg', quality: 80 }),
    close: () => browser.close(),
  };
}
