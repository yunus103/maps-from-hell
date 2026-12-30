// The garage's pictures of what only the daily track gives: public/ui/garage/<pic>.webp, and the small ones of its car from
// the scrapyard: public/ui/build/. Paints, rims, charms, roof items and props are photographed from the game's own models, the horns and the gilded sticker are drawings (reward_pics/*.svg),
// YOLDAŞ's looks come from tools/yoldas_looks. All get the brown and white edge of the other pictures.
// Playwright has to be available (local or via NODE_PATH): node tools/models/bake_reward_pics.mjs [only this pic]
import { createRequire } from 'node:module';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'vite';
const { chromium } = createRequire(import.meta.url)('playwright');

const root = new URL('../../', import.meta.url);
const PAINT = { v: 'hatch', theta: 0.72, elev: 0.34, dist: 9 };
const RIM = { v: 'sedan', wheel: 0, theta: 1.05, elev: 0.12, dist: 2 };
const SHOTS = {
  paint_erguvan: PAINT, paint_kilim: PAINT, paint_cini: PAINT, paint_damali: PAINT,
  rim_tea: RIM, rim_nazar: RIM, rim_simit: RIM, rim_baklava: RIM,
  mirror_galata: { v: 'sedan', part: 'cosmetic-mirror', theta: 0.35, elev: 0.15, dist: 1, cut: 0.17 },
  mirror_terlik: { v: 'sedan', part: 'cosmetic-mirror', theta: 0.5, elev: 0.1, dist: 1, roll: -0.35, cut: 0.1 },
  roof_cat: { v: 'sedan', part: 'cosmetic-roof', theta: 2.95, elev: 0.55, dist: 3 },
  roof_tea: { v: 'sedan', part: 'cosmetic-roof', theta: 2.9, elev: 0.4, dist: 3 },
  front_kocbasi: { prop: 'kocbasi', theta: 0.35, elev: 0.12, dist: 2, sides: [0.17, 0.27] },
  key: { dir: 'build', prop: 'key', theta: 0.35, elev: 0.1, dist: 0.36, roll: -0.3 },
  shell: { dir: 'build', v: 'super', build: { vehicle: 'super', done: 1, color: '#c4161c' }, theta: 0.72, elev: 0.3, dist: 11.5 },
};
const DRAWN = {
  horn_vapur: 'tools/models/reward_pics/horn_vapur.svg', horn_davul: 'tools/models/reward_pics/horn_davul.svg',
  horn_elise: 'tools/models/reward_pics/horn_elise.svg', sticker_gold: 'tools/models/reward_pics/sticker_gold.svg',
  look_kasket: 'public/ui/yoldas/kasket/neutral.webp', look_kral: 'public/ui/yoldas/kral/neutral.webp',
};
const only = process.argv[2];

const server = await createServer({ root: root.pathname.slice(1), cacheDir: process.env.VITE_CACHE, logLevel: 'error', server: { port: 0, host: '127.0.0.1', hmr: false, watch: null } });
await server.listen();
const url = `http://127.0.0.1:${server.httpServer.address().port}`;
const browser = await chromium.launch({ channel: 'chrome', args: ['--mute-audio'] });
try {
  const page = await browser.newPage();
  await page.route('**/*', (r) => (r.request().url().startsWith(url) || /^(data|blob):/.test(r.request().url()) ? r.continue() : r.abort()));
  await page.addInitScript(() => {
    localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'low', muteAll: true }));
    localStorage.setItem('mfh.ftue.v1', '1');
    if (window.speechSynthesis) speechSynthesis.speak = () => {};
  });
  await page.goto(`${url}/?dev&tier=low&noclip`);
  await page.waitForFunction(() => window.__mfh, null, { timeout: 90000 });
  await page.evaluate(async () => {
    // Three as the game's own modules import it: a second copy would not know their classes.
    const from = async (file, what) => import((await (await fetch(file)).text()).match(what)[1]);
    const THREE = await from('/src/carModel.ts', /from "([^"]*\/three\.js[^"]*)"/);
    const { RoomEnvironment } = await from('/src/ui/garageStage.ts', /from "([^"]*RoomEnvironment[^"]*)"/);
    const [cm, look, vehicles, props, build] = await Promise.all(['/src/carModel.ts', '/src/game/garageLook.ts', '/src/game/vehicles.ts', '/src/buildProps.ts', '/src/buildLook.ts'].map((f) => import(f)));
    const S = 768;
    const rd = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    rd.setSize(S, S);
    rd.setClearColor(0, 0);
    rd.toneMapping = THREE.ACESFilmicToneMapping;
    rd.toneMappingExposure = 1.25;
    const scene = new THREE.Scene();
    scene.environment = new THREE.PMREMGenerator(rd).fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.55;
    const light = (color, power, ...at) => {
      const l = new THREE.DirectionalLight(color, power);
      l.position.set(...at);
      scene.add(l);
    };
    scene.add(new THREE.HemisphereLight(0xfff0dc, 0x6a4a34, 1));
    light(0xffe2ba, 2.8, 4, 7, 5);
    light(0xffe2ba, 1.6, 2, 5, -6);
    light(0xbcd8ff, 1, -5, 4, -6);
    const camera = new THREE.PerspectiveCamera(24, 1, 0.02, 60);
    const model = cm.createCarModel(true);
    scene.add(model.group);

    // The bare picture, cropped to what is on it.
    const crop = (src) => {
      const c = new OffscreenCanvas(src.width, src.height);
      const g = c.getContext('2d', { willReadFrequently: true });
      g.drawImage(src, 0, 0);
      const { data } = g.getImageData(0, 0, c.width, c.height);
      let [x0, x1, y0, y1] = [c.width, -1, c.height, -1];
      for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
        if (data[(y * c.width + x) * 4 + 3] < 100) continue;
        [x0, x1, y0, y1] = [Math.min(x0, x), Math.max(x1, x), Math.min(y0, y), Math.max(y1, y)];
      }
      return { c, x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
    };
    const shootProp = async (shot) => {
      await props.loadProps();
      const prop = props.propMesh(shot.prop);
      scene.add(prop);
      model.group.visible = false;
      const out = snap(new THREE.Box3().setFromObject(prop), shot);
      const [left, right] = (shot.sides ?? [0, 0]).map((k) => k * out.w); // the ends of its tubes
      prop.removeFromParent();
      model.group.visible = true;
      return { ...out, x: out.x + left, w: out.w - left - right };
    };
    const snap = (box, shot) => {
      const at = box.getCenter(new THREE.Vector3());
      const flat = Math.cos(shot.elev) * shot.dist;
      camera.position.set(at.x + Math.sin(shot.theta) * flat, at.y + Math.sin(shot.elev) * shot.dist, at.z + Math.cos(shot.theta) * flat);
      camera.up.set(Math.sin(shot.roll ?? 0), Math.cos(shot.roll ?? 0), 0);
      camera.lookAt(at);
      for (let i = 0; i < 2; i++) rd.render(scene, camera); // the second one has the textures
      return crop(rd.domElement);
    };
    window.shoot = async (id, shot) => {
      if (shot.prop) return shootProp(shot);
      const slot = id.split('_')[0];
      const def = vehicles.VEHICLES[shot.v];
      await cm.loadVehicleModel(def.model);
      if (shot.build) await build.loadBuildLook(shot.build);
      look.dressModel(model, def, shot.build ? { build: shot.build } : { [slot]: id });
      model.group.rotation.z = 0;
      model.group.updateMatrixWorld(true);
      const keep = shot.part ? model.body.getObjectByName(shot.part) : shot.wheel === undefined ? null : model.wheels[shot.wheel].pivot;
      const hidden = [];
      if (keep) model.group.traverse((o) => {
        let up = o;
        while (up && up !== keep) up = up.parent;
        if (o.isMesh && !up && o.visible) hidden.push(o);
      });
      for (const o of hidden) o.visible = false;
      const out = snap(keep ? new THREE.Box3().setFromObject(keep) : model.dims.bounds, shot);
      for (const o of hidden) o.visible = true;
      const cut = out.h * (shot.cut ?? 0); // most of the cord
      return { ...out, y: out.y + cut, h: out.h - cut };
    };
    window.drawn = async (data) => {
      const img = new Image();
      img.src = data;
      await img.decode();
      const c = new OffscreenCanvas(640, 640);
      c.getContext('2d').drawImage(img, 0, 0, 640, 640);
      return crop(c);
    };
    window.finish = async ({ c, x, y, w, h }, brown) => {
      const [OUT, BIG] = [128, 1024];
      const k = (BIG * 0.93) / Math.max(w, h);
      const at = (g, dx = 0, dy = 0) => g.drawImage(c, x, y, w, h, (BIG - w * k) / 2 + dx, (BIG - h * k) / 2 + dy, w * k, h * k);
      const edge = (color, r) => {
        const e = new OffscreenCanvas(BIG, BIG);
        const g = e.getContext('2d');
        for (let a = 0; a < 48; a++) at(g, Math.cos((a / 24) * Math.PI) * r, Math.sin((a / 24) * Math.PI) * r);
        g.globalCompositeOperation = 'source-in';
        g.fillStyle = color;
        g.fillRect(0, 0, BIG, BIG);
        return e;
      };
      const big = new OffscreenCanvas(BIG, BIG);
      const g = big.getContext('2d');
      g.drawImage(edge('#fffdf8', brown ? 32 : 14), 0, 0);
      if (brown) g.drawImage(edge('#33190f', 20), 0, 0);
      g.save();
      if (brown) g.filter = 'saturate(1.18) contrast(1.06)';
      at(g);
      g.restore();
      const small = new OffscreenCanvas(OUT, OUT);
      const s = small.getContext('2d');
      s.imageSmoothingQuality = 'high';
      s.drawImage(big, 0, 0, OUT, OUT);
      const blob = await small.convertToBlob({ type: 'image/webp', quality: 0.92 });
      return [...new Uint8Array(await blob.arrayBuffer())];
    };
  });
  const save = (id, bytes, dir = 'garage') => {
    mkdirSync(new URL(`public/ui/${dir}/`, root), { recursive: true });
    writeFileSync(new URL(`public/ui/${dir}/${id}.webp`, root), Buffer.from(bytes));
    console.log(id, bytes.length);
  };
  for (const [id, shot] of Object.entries(SHOTS)) {
    if (!only || only === id) save(id, await page.evaluate(async ([id, shot]) => window.finish(await window.shoot(id, shot), true), [id, shot]), shot.dir);
  }
  for (const [id, file] of Object.entries(DRAWN)) {
    if (only && only !== id) continue;
    const data = `data:image/${file.endsWith('svg') ? 'svg+xml' : 'webp'};base64,${readFileSync(new URL(file, root)).toString('base64')}`;
    save(id, await page.evaluate(async (data) => window.finish(await window.drawn(data), false), data));
  }
} finally {
  await browser.close();
  await server.close();
}
