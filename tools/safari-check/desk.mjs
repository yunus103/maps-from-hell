// The desktop browser the driven game runs in: Safari on the runner's Mac, or Chrome for a dry run.
import { execFile } from 'node:child_process';
import path from 'node:path';
import { promisify } from 'node:util';
import { sleep } from './lab.mjs';

const sh = promisify(execFile);
const VIEW = [874, 402]; // CSS px, an iPhone 17 Pro on its side

export async function openDesk(lab, kind, playwright) {
  let open, close = () => {};
  if (kind === 'mac') {
    open = async (url) => {
      await sh('osascript', ['-e', 'quit app "Safari"'], { timeout: 8000 }).catch(() => {});
      await sh('pkill', ['-x', 'Safari']).catch(() => {}); // still there
      await sleep(2500);
      await sh('open', ['-a', 'Safari', url]);
    };
  } else {
    const { chromium } = await import(`file:///${path.resolve(playwright)}/index.mjs`);
    const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--enable-gpu'] });
    const page = await browser.newPage({ viewport: { width: 1024, height: 622 } }); // the runner's Safari
    open = (url) => page.goto(url, { waitUntil: 'commit' });
    close = () => browser.close();
  }
  return {
    close,
    // A fresh browser with the game in free drive, the city behind it uploaded.
    async freeDrive(name, query) {
      const game = `dev&perf${/desktop/.test(query) ? '' : '&mobile&asiphone'}&case=${name}&${query}`;
      const loads = lab.loads.length;
      await open(`http://localhost:${lab.port}/__frame?w=${VIEW[0]}&h=${VIEW[1]}&game=${encodeURIComponent(game)}`);
      await lab.nextLoad(loads, 60000);
      await lab.until(`window.__mfh && !document.getElementById('boot') && __mfh.renderer.info.programs.length > 0`, 90000, 500);
      await lab.run(`dispatchEvent(new KeyboardEvent('keydown', { code: 'F3' }))`); // the developer panels go
      await lab.run(`document.querySelector('.gate')?.click()`);
      await lab.until(`!document.querySelector('.gate')`);
      await sleep(8000);
      await lab.run(`__mfh.game.shift.startFree()`);
      await lab.until(`__mfh.game.shift.state.phase === 'free'`);
      await sleep(4000);
    },
  };
}
