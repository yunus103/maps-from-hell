// The boot screen from index.html: a bar that fills by load stage, gone once the first frame is on screen.
const boot = document.getElementById('boot');
const fill = boot?.querySelector<HTMLElement>('.fill');

// 0..1 of the loading done.
export function bootProgress(f: number) {
  if (fill) fill.style.width = `${Math.round(6 + 94 * Math.min(Math.max(f, 0), 1))}%`;
}

export function bootDone() {
  if (!boot) return;
  bootProgress(1);
  boot.classList.add('done');
  boot.addEventListener('transitionend', () => boot.remove(), { once: true });
  setTimeout(() => boot.remove(), 1000); // no transition (hidden tab, reduced motion settings)
}
