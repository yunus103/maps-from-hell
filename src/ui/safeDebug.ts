// ?safe — a small readout of what the device reports, for checking a real iPhone in Safari, landscape with the bars,
// and from the home screen: the raw env() safe areas, window / visual viewport / screen sizes, pixel ratio, display
// mode, the game canvas's box, what the layout system (viewport.ts) made of it, and where the last visit crashed, if it did. Re-measured on resize / rotation
// only. ?notch (fake insets on desktop) lives in viewport.ts.
import { lastCrash } from '../net/crashMark';
import { onViewportChange, viewport } from './viewport';

if (new URLSearchParams(location.search).has('safe')) {
  const box = document.createElement('pre');
  box.style.cssText =
    'position:fixed;z-index:1000;left:50%;top:50%;transform:translate(-50%,-50%);margin:0;padding:8px 10px;' +
    'font:11px/1.35 ui-monospace,Consolas,monospace;color:#f4ecd9;background:rgba(38,34,31,0.88);' +
    'border:2px solid #d9702e;border-radius:8px;pointer-events:none;white-space:pre';
  // env() can only be read through a styled element.
  const probe = document.createElement('div');
  probe.style.cssText =
    'position:fixed;visibility:hidden;pointer-events:none;padding:env(safe-area-inset-top,0px) ' +
    'env(safe-area-inset-right,0px) env(safe-area-inset-bottom,0px) env(safe-area-inset-left,0px)';
  document.body.append(probe, box);

  const r = (n: number) => Math.round(n * 10) / 10;
  const measure = () => {
    const cs = getComputedStyle(probe);
    const vv = window.visualViewport;
    const canvas = document.querySelector('canvas.game-canvas');
    const c = canvas?.getBoundingClientRect();
    const ui = document.getElementById('ui')?.getBoundingClientRect();
    const v = viewport;
    box.textContent = [
      `env   t ${cs.paddingTop}  r ${cs.paddingRight}  b ${cs.paddingBottom}  l ${cs.paddingLeft}`,
      `inner ${innerWidth}×${innerHeight}   dpr ${devicePixelRatio}`,
      `vv    ${vv ? `${r(vv.width)}×${r(vv.height)} @${r(vv.offsetLeft)},${r(vv.offsetTop)} ×${r(vv.scale)}` : '—'}`,
      `screen ${screen.width}×${screen.height}  ${screen.orientation?.type ?? (v.portrait ? 'portrait' : 'landscape')}`,
      `html  ${document.documentElement.clientWidth}×${document.documentElement.clientHeight}`,
      `canvas ${c ? `${r(c.left)},${r(c.top)} ${r(c.width)}×${r(c.height)}` : '—'}  buf ${canvas instanceof HTMLCanvasElement ? `${canvas.width}×${canvas.height}` : '—'}`,
      `app   ${v.x},${v.y} ${v.w}×${v.h}  safe ${v.safe.t}/${v.safe.r}/${v.safe.b}/${v.safe.l}${v.keyboard ? `  kb ${v.keyboard}` : ''}`,
      `#ui   ${ui ? `${r(ui.left)},${r(ui.top)} ${r(ui.width)}×${r(ui.height)}` : '—'}  font ${getComputedStyle(document.getElementById('ui') ?? document.body).fontSize}`,
      `mode  ${v.standalone ? 'home screen' : 'browser'}${v.fullscreen ? ' fullscreen' : ''}  ${v.portrait ? 'portrait' : 'landscape'}`,
      `crash ${lastCrash ? `${lastCrash.stage}  ${lastCrash.graphics}  ${lastCrash.build}  ${new Date(lastCrash.at).toLocaleTimeString()}` : '—'}`,
    ].join('\n');
  };
  onViewportChange(() => setTimeout(measure, 0));
  addEventListener('load', () => setTimeout(measure, 120));
  setTimeout(measure, 0);
  setTimeout(measure, 1500);
}
