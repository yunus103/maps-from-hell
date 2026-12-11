import './nav.css';
import type { NavView } from '../game/types';
import { getLang } from '../game/lang';
import { el } from './hud';

const ANGLE_STEP_DEG = 1;

// "850 m" under 1 km (rounded to 10 m), "1,2 km" (tr) / "1.2 km" above.
function formatDistance(m: number): string {
  if (m < 1000) return `${Math.round(m / 10) * 10} m`;
  const km = (m / 1000).toFixed(1);
  return `${getLang() === 'tr' ? km.replace('.', ',') : km} km`;
}

// Crow-flies arrow to the real destination, screen-up = car forward.
export function createDestPointer(parent: HTMLElement) {
  const root = el('div', 'hud-part dest-pointer', parent);
  const arrow = el('div', 'dp-arrow', root);
  arrow.innerHTML = '<svg viewBox="0 0 24 24"><path d="M12 2 21 21 12 16.5 3 21Z"/></svg>';
  const text = el('span', 'dp-dist num', root);

  let angle = NaN;
  let shown = '';
  let lastKind: string | null = null;
  let visible = false;

  function update(nav: NavView, show: boolean) {
    const on = show && nav.dest !== null;
    if (on !== visible) {
      visible = on;
      root.classList.toggle('show', on);
    }
    if (!on || !nav.dest) return;

    const dx = nav.dest.x - nav.car.x;
    const dz = nav.dest.z - nav.car.z;
    const h = nav.car.heading;
    const fwd = dx * Math.sin(h) + dz * Math.cos(h);
    const right = -dx * Math.cos(h) + dz * Math.sin(h);
    const deg = (Math.atan2(right, fwd) * 180) / Math.PI;
    let diff = Math.abs(deg - angle) % 360;
    if (diff > 180) diff = 360 - diff;
    if (Number.isNaN(angle) || diff > ANGLE_STEP_DEG) {
      angle = deg;
      arrow.style.transform = `rotate(${deg.toFixed(1)}deg)`;
    }

    const t = formatDistance(Math.hypot(dx, dz));
    if (t !== shown) {
      shown = t;
      text.textContent = t;
    }
    if (nav.target !== lastKind) {
      lastKind = nav.target;
      root.classList.toggle('is-pickup', nav.target === 'pickup');
    }
  }

  return { update };
}
