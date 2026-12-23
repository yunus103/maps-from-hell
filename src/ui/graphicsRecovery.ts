import { tx } from '../game/lang';

// Leave the document and its game state intact while the browser tries to restore WebGL.
// The restore event can still arrive after the button appears, even during a network check.
const WAIT_MS = 4000;

export function watchGraphics(canvas: HTMLCanvasElement, pause: () => void, resume: () => void) {
  let panel: HTMLDialogElement | null = null;
  let timer = 0;
  function wait() {
    clearTimeout(timer);
    const current = panel;
    if (!current || document.hidden || current.querySelector('button')) return;
    timer = window.setTimeout(() => {
      if (current !== panel || document.hidden) return;
      const message = current.querySelector('p')!;
      message.textContent = tx({
        tr: 'Grafikler henüz geri gelmedi. Bekleyebilir veya oyunu yeniden açabilirsin. Yeniden açarsan devam eden sürüş sona erer.',
        en: 'Graphics are still unavailable. You can wait or restart the game. Restarting ends the current drive.',
      });
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.textContent = tx({ tr: 'Oyunu yeniden aç', en: 'Restart game' });
      retry.onclick = () => {
        retry.disabled = true;
        window.__checkGamePage((ok) => {
          if (current !== panel) return;
          if (ok && !document.hidden) return location.reload();
          retry.disabled = false;
          if (!ok) message.textContent = tx({
            tr: 'Oyun sunucusuna ulaşılamadı. Bağlantını kontrol edip tekrar dene. Yeniden açarsan devam eden sürüş sona erer.',
            en: 'Could not reach the game. Check your connection and retry. Restarting ends the current drive.',
          });
        });
      };
      current.appendChild(retry);
      retry.focus();
    }, WAIT_MS);
  }
  canvas.addEventListener('webglcontextlost', (event) => {
    event.preventDefault();
    if (panel) return;
    panel = document.createElement('dialog');
    panel.id = 'graphics-recovery';
    panel.oncancel = (e) => e.preventDefault();
    const message = document.createElement('p');
    message.setAttribute('role', 'status');
    message.textContent = tx({ tr: 'Grafiklerin geri gelmesi bekleniyor…', en: 'Waiting for graphics to recover…' });
    panel.appendChild(message);
    document.body.appendChild(panel);
    if (panel.showModal) panel.showModal();
    else panel.open = true;
    pause();
    wait();
  });
  document.addEventListener('visibilitychange', wait);
  canvas.addEventListener('webglcontextrestored', () => {
    if (!panel) return;
    clearTimeout(timer);
    panel.close?.();
    panel.remove();
    panel = null;
    resume();
  });
  return () => panel !== null;
}
