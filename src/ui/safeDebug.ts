// Debug flags for the phone layout, never on without a URL flag.
// ?safe  — a small readout of what the device reports: safe-area insets, window / visual viewport / screen sizes,
//          pixel ratio, display mode and the game canvas's box. For checking the notch side on a real iPhone, in
//          Safari and from the home screen. Re-measured on resize / rotation only.
// ?notch — fakes an iPhone's safe areas on desktop (ui.css reads --safe-*), for layout work without the device.
const params = new URLSearchParams(location.search);

if (params.has('notch')) document.documentElement.classList.add('notch-sim');

if (params.has('safe')) {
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
    const standalone = matchMedia('(display-mode: standalone)').matches || (navigator as { standalone?: boolean }).standalone === true;
    box.textContent = [
      `safe  t ${cs.paddingTop}  r ${cs.paddingRight}  b ${cs.paddingBottom}  l ${cs.paddingLeft}`,
      `inner ${innerWidth}×${innerHeight}   dpr ${devicePixelRatio}`,
      `vv    ${vv ? `${r(vv.width)}×${r(vv.height)} @${r(vv.offsetLeft)},${r(vv.offsetTop)} ×${r(vv.scale)}` : '—'}`,
      `screen ${screen.width}×${screen.height}  ${screen.orientation?.type ?? (matchMedia('(orientation: portrait)').matches ? 'portrait' : 'landscape')}`,
      `html  ${document.documentElement.clientWidth}×${document.documentElement.clientHeight}`,
      `canvas ${c ? `${r(c.left)},${r(c.top)} ${r(c.width)}×${r(c.height)}` : '—'}  buf ${canvas instanceof HTMLCanvasElement ? `${canvas.width}×${canvas.height}` : '—'}`,
      `mode  ${standalone ? 'home screen' : 'browser'}${document.fullscreenElement ? ' fullscreen' : ''}`,
    ].join('\n');
  };
  // The canvas appears and the browser bars settle after load: measure again a moment later.
  for (const ev of ['resize', 'orientationchange', 'fullscreenchange', 'load'] as const) addEventListener(ev, () => setTimeout(measure, 120));
  window.visualViewport?.addEventListener('resize', () => setTimeout(measure, 120));
  setTimeout(measure, 0);
  setTimeout(measure, 1500);
}
