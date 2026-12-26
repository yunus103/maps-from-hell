// Runs before the game: skips the first-visit screens, reports to the lab server and runs the commands it sends.
(() => {
  const q = new URLSearchParams(location.search);
  if (navigator.standalone && !q.has('dev')) { // the home-screen app starts at the manifest's bare start_url
    history.replaceState(null, '', '?dev&case=standalone');
    q.set('case', 'standalone');
  }
  const page = Math.random().toString(36).slice(2, 8), t0 = performance.now();
  const post = (path, m) => fetch(path, { method: 'POST', body: JSON.stringify({ page, t: Math.round(performance.now() - t0), ...m }) }).catch(() => {});
  const log = (m) => post('/__log', m);

  localStorage.setItem('mfh.lang', 'tr');
  localStorage.setItem('mfh.settings', JSON.stringify({ graphics: q.get('tier') ?? 'medium', muteAll: true }));
  localStorage.setItem('mfh.intro.v1', '1');
  localStorage.setItem('mfh.ftue.v1', '1');
  // What the game gives iPhones only (quality.ts: pixel ratios, Kalite's MSAA) on a Mac: it reads this property.
  if (q.has('asiphone')) Object.defineProperty(navigator, 'userAgent', { value: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.2 Mobile/15E148 Safari/604.1' });

  const problems = [];
  const problem = (kind, text) => {
    problems.push(`${kind}: ${text}`.slice(0, 400));
    log({ problem: kind, text: String(text).slice(0, 1000) });
  };
  addEventListener('error', (e) => problem('error', e.message || `did not load: ${e.target?.src ?? e.target?.href}`), true);
  addEventListener('unhandledrejection', (e) => problem('rejection', e.reason?.stack ?? e.reason));
  for (const k of ['error', 'warn', 'log', 'info']) {
    const real = console[k];
    console[k] = (...a) => {
      real.apply(console, a);
      const text = a.map((x) => x?.stack ?? (typeof x === 'object' ? JSON.stringify(x) : String(x))).join(' ');
      if (k === 'error') problem('console.error', text);
      else log({ console: k, text: text.slice(0, 500) });
    };
  }
  // Doesn't bubble, but the capture phase passes the window for every canvas that is in the document.
  addEventListener('webglcontextlost', (e) => problem('context lost', e.target.className), true);
  for (const ev of ['resize', 'orientationchange', 'pagehide', 'pageshow']) addEventListener(ev, () => log({ event: ev, inner: `${innerWidth}x${innerHeight}` }));
  document.addEventListener('visibilitychange', () => log({ event: document.hidden ? 'hidden' : 'visible' }));

  // KB of city geometry written per moment: new street tiles on their way to the GPU. Their indices are the sign that a
  // tile came in; the matrices and lists of every frame are textures and small buffers.
  if (q.has('perf')) {
    const P = WebGL2RenderingContext.prototype, writes = (window.__writes = []);
    for (const k of ['bufferSubData', 'copyBufferSubData']) {
      const real = P[k];
      P[k] = function (...a) {
        const bytes = k === 'copyBufferSubData' ? a[4] : a[0] === 0x8893 && a[4] ? a[4] * a[2].BYTES_PER_ELEMENT : 0;
        if (bytes) writes.push([performance.now(), bytes / 1024]);
        return real.apply(this, a);
      };
    }
  }

  let safeProbe;
  const r1 = (n) => Math.round(n * 10) / 10;
  const box = (r) => [r1(r.left), r1(r.top), r1(r.right), r1(r.bottom)];
  // What the player reads or presses: buttons, pictures and text of the UI, cut to what their scrollers let through.
  function parts() {
    const out = [], full = innerWidth * innerHeight * 0.85;
    const card = document.querySelector('.rotate')?.checkVisibility() ? '.rotate ' : ''; // the rotate card covers the rest
    for (const el of document.querySelectorAll(`#ui ${card}*`)) {
      const text = [...el.childNodes].some((n) => n.nodeType === 3 && n.data.trim());
      if (!text && !el.matches('button, [role=button], img, canvas, .hud-part, .touch-steer')) continue;
      if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
      let { left, top, right, bottom } = el.getBoundingClientRect();
      if (right - left < 2 || bottom - top < 2 || (right - left) * (bottom - top) > full) continue;
      let name = el.id || String(el.className?.baseVal ?? el.className).trim().replace(/\s+/g, '.') || el.tagName.toLowerCase();
      let clipped = false;
      for (let p = el.parentElement; p && p.id !== 'ui'; p = p.parentElement) {
        if (name.length < 60 && p.className && el.className === '') name = `${String(p.className).split(' ')[0]} ${name}`;
        if (getComputedStyle(p).overflow === 'visible') continue;
        const b = p.getBoundingClientRect();
        [left, top, right, bottom] = [Math.max(left, b.left), Math.max(top, b.top), Math.min(right, b.right), Math.min(bottom, b.bottom)];
        clipped = true;
      }
      if (right - left < 2 || bottom - top < 2) continue;
      out.push({ name, box: box({ left, top, right, bottom }), ...(clipped && { clipped }), ...(el.closest('.hud.is-paused') && { behind: true }) });
    }
    return out;
  }

  window.__lab = {
    problems,
    // Call it right after a draw: the picture is only there until the browser takes it. Read with readPixels and encoded
    // in the page: a 2D canvas that reads the WebGL one gives an empty picture on the runner and costs the context.
    picture(name) {
      const gl = window.__mfh.renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      const bound = gl.getParameter(gl.FRAMEBUFFER_BINDING), data = new Uint8Array(w * h * 4), copy = document.createElement('canvas');
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, data);
      gl.bindFramebuffer(gl.FRAMEBUFFER, bound);
      [copy.width, copy.height] = [w, h];
      const g = copy.getContext('2d', { willReadFrequently: true }), image = g.createImageData(w, h);
      for (let y = 0; y < h; y++) image.data.set(data.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4);
      for (let i = 3; i < image.data.length; i += 4) image.data[i] = 255;
      g.putImageData(image, 0, 0);
      return new Promise((done) => copy.toBlob(done, 'image/jpeg', 0.8)).then((body) => fetch(`/__shot?${name}.jpg`, { method: 'POST', body }));
    },
    snapshot() {
      if (!safeProbe) {
        safeProbe = document.createElement('div');
        safeProbe.style.cssText = 'position:fixed;visibility:hidden;pointer-events:none;padding:env(safe-area-inset-top,0px) env(safe-area-inset-right,0px) env(safe-area-inset-bottom,0px) env(safe-area-inset-left,0px)';
        document.body.append(safeProbe);
      }
      const cs = getComputedStyle(safeProbe), m = window.__mfh, c = document.querySelector('.game-canvas'), vv = visualViewport;
      const ui = document.getElementById('ui'), target = m?.post.composer.inputBuffer, gl = m?.renderer.getContext();
      return {
        phase: m?.game?.shift.state.phase, hidden: document.hidden, booting: !!document.getElementById('boot'), url: location.search,
        inner: [innerWidth, innerHeight], visual: [r1(vv.width), r1(vv.height), r1(vv.offsetLeft), r1(vv.offsetTop), r1(vv.scale)],
        scroll: [scrollX, scrollY], screen: [screen.width, screen.height, window.orientation], dpr: devicePixelRatio,
        safe: [cs.paddingTop, cs.paddingRight, cs.paddingBottom, cs.paddingLeft].map(parseFloat),
        canvas: c && { client: [c.clientWidth, c.clientHeight], buffer: [c.width, c.height], box: box(c.getBoundingClientRect()) },
        pixelRatio: m?.renderer.getPixelRatio(), msaa: m?.post.composer.multisampling, cameraAspect: m?.camera.aspect, target: target && [target.width, target.height],
        html: document.documentElement.className, app: ['x', 'y', 'w', 'h'].map((k) => parseFloat(document.documentElement.style.getPropertyValue(`--app-${k}`))),
        ui: ui && box(ui.getBoundingClientRect()), parts: parts(), glError: gl?.getError(), lost: gl?.isContextLost(), problems: problems.length,
      };
    },
  };

  log({ hello: q.get('case') ?? location.pathname, url: location.href, ua: navigator.userAgent, screen: `${screen.width}x${screen.height}@${devicePixelRatio}` });
  // The lab's commands, one at a time: JavaScript, whose value goes back.
  (async () => {
    for (;;) {
      try {
        const res = await fetch(`/__cmd?page=${page}`, { cache: 'no-store' });
        if (res.status !== 200) continue;
        const { id, js } = await res.json();
        let value, error;
        try {
          value = await (0, eval)(js);
        } catch (e) {
          error = String(e?.stack ?? e);
        }
        await post('/__result', { id, value, error });
      } catch {
        await new Promise((r) => setTimeout(r, 300)); // in the background, or the server is gone
      }
    }
  })();
})();
