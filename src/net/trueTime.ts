// The time by our own server's Date header, for clock.ts. Asked for anew whenever the page comes back to the front: while
// a computer sleeps performance.now() may stand still.
import { setTrueTime } from '../game/clock';

let anchor: { ms: number; at: number } | null = null;
let asked = 0;

async function ask() {
  const mine = ++asked;
  anchor = null;
  try {
    const r = await fetch(`${import.meta.env.BASE_URL}robots.txt`, { method: 'HEAD', cache: 'no-store' });
    const ms = Date.parse(r.headers.get('date') ?? '');
    if (mine === asked && Number.isFinite(ms)) anchor = { ms, at: performance.now() };
  } catch {
    // offline: the device's clock has to do
  }
}

export function installTrueTime() {
  setTrueTime(() => anchor && anchor.ms + performance.now() - anchor.at);
  void ask();
  document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && void ask());
}
