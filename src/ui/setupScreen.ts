import { getLang, onLangChange, setLang, tx } from '../game/lang';
import { saveSettings, settings } from '../settings';
import { applyDraft, buildGraphicsOptions, checkTierChange, currentDraft, GO } from './graphicsOptions';
import { el } from './hud';

// First launch (settings.graphics === null): a one-time overlay over whatever the game is doing. It swallows keys
// so the FTUE running underneath can't be driven blind.
let open = false;
/** While it is up nothing behind it needs drawing: its background is all but opaque. */
export const setupOpen = () => open;

export function createSetupScreen(root: HTMLElement) {
  if (settings.graphics !== null) return;
  open = true;
  const draft = currentDraft();
  const sc = el('div', 'setup-screen', root);
  // The boot loader sits above #ui: drop it under the setup so the choices can be made while the city loads.
  const boot = document.getElementById('boot');
  boot?.classList.add('under-setup');
  const swallow = (e: KeyboardEvent) => {
    e.stopImmediatePropagation(); // default actions (Tab focus, Enter/Space on a button) still run
  };
  addEventListener('keydown', swallow, true);
  addEventListener('keyup', swallow, true);

  const build = () => {
    sc.textContent = '';
    const panel = el('div', 'panel setup-panel', sc);
    el('h2', 'scr-title', panel, tx(GO.title));
    const note = el('p', 'scr-sub', panel, tx(GO.sub));
    buildGraphicsOptions(panel, draft, false, () => { note.textContent = tx(GO.sub); });
    const lang = el('div', 'lang setup-lang', panel);
    for (const l of ['tr', 'en'] as const) {
      const b = el('button', 'lang-btn', lang, l.toUpperCase());
      b.type = 'button';
      b.setAttribute('aria-pressed', String(getLang() === l));
      b.onclick = () => setLang(l);
    }
    const go = el('button', 'btn btn-primary setup-go', panel);
    go.type = 'button';
    el('span', 'btn-label', go, tx(GO.start));
    go.onclick = () => checkTierChange(draft, go, note, () => {
      const reload = applyDraft(draft);
      saveSettings();
      removeEventListener('keydown', swallow, true);
      removeEventListener('keyup', swallow, true);
      boot?.classList.remove('under-setup');
      if (reload) location.reload();
      else {
        sc.remove();
        open = false;
        // This tap serves as the start gate's as well. While the game still loads it would come too early.
        if (!document.getElementById('boot')) document.querySelector<HTMLElement>('.gate')?.click();
      }
    });
  };
  build();
  onLangChange(() => sc.isConnected && build());
}
