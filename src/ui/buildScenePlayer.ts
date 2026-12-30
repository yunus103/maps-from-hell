// Plays a cutscene of the scrap car (buildScene.ts is the door to it, buildSceneShell.ts the layer it plays in): the lines, the
// colours to pick from, and the loop that runs the script (buildSceneShots.ts). It draws with the garage stage's renderer.
import * as THREE from 'three';
import { buildOf } from '../game/builds';
import { getLang, tx } from '../game/lang';
import { VEHICLES } from '../game/vehicles';
import { within } from '../net/files';
import type { BuildSceneRequest, SceneSession } from './buildScene';
import { SCENE_TEXT, linesOf, type SceneLine } from './buildSceneLines';
import { SCRIPTS, type Director, type Key, type Run, type Shot } from './buildSceneShots';
import { clipsOf, sceneSound } from './buildSceneSound';
import { buildWorld, type World } from './buildSceneStage';
import { borrowRenderer, type RendererLoan } from './garageStage';
import { el, pic } from './hud';
import { stagePace, type Pace } from './stagePace';
import { yoldasPic } from './yoldasLook';

const STAMP_MS = 1500; // the stamp can be read
const READ_RATE = 18; // characters a second
const MAX_DT = 0.1; // s

export function play(req: BuildSceneRequest, session: SceneSession) {
  const script = SCRIPTS[req.step];
  const colors = req.onColor ? buildOf(req.vehicle)?.colors ?? [] : [];
  const lines = linesOf(req.step, colors.length > 0);
  const { shell, over, end } = session;
  const { layer, view } = shell;

  const black = el('i', 'bs-black', view);
  const phone = el('div', 'bs-phone', view);
  pic(yoldasPic('impressed.png', 'look_kasket'), 'Y', '', phone);
  const caption = el('div', 'bs-say');
  shell.foot.prepend(caption);
  const face = el('div', 'bs-face', caption);
  const words = el('div', 'bs-words', caption);
  for (const l of lines) if (l.face) new Image().src = yoldasPic(l.face, lookOf(req.step));

  // ---------- state ----------
  let loan: RendererLoan | null = null;
  let renderer: THREE.WebGLRenderer | null = null;
  let world: World | null = null;
  let run: Run | null = null;
  let age = 0; // s since the picture came
  let t = 0; // s, the script's clock
  let cue = 0;
  let line = 0;
  let quietAt = 0; // `age` at which the running line is through
  let last = 0;
  let tried: string | null = null; // the colour under the mouse, on the car for as long as it is there
  let picked = !colors.length;
  let jolt = 0;
  let ratioWas = 1;
  let pace: Pace | null = null;
  let resized = false; // measured with the next frame, a new size leaves the canvas empty
  let clips = new Map<SceneLine, AudioBuffer>();
  const sound = sceneSound();

  over.addEventListener('abort', () => sound.cut());
  session.tidy = () => {
    if (world) {
      renderer!.setPixelRatio(ratioWas);
      world.dispose();
      world = null;
    }
    loan?.giveBack();
  };

  // ---------- the colours ----------
  let palette: HTMLElement | null = null;
  function showColors() {
    palette = el('div', 'bs-pick', layer);
    palette.onclick = (e) => e.stopPropagation();
    el('strong', '', palette, tx(SCENE_TEXT.pick));
    const row = el('div', 'bs-colors', palette);
    row.setAttribute('role', 'radiogroup');
    for (const c of colors) {
      const b = el('button', 'bs-color', row);
      b.type = 'button';
      b.dataset.color = c.color;
      b.setAttribute('role', 'radio');
      el('i', '', b).style.background = c.color;
      el('span', '', b, tx(c.name));
      b.onclick = () => choose(c.color);
      b.onpointerenter = (e) => void (e.pointerType === 'mouse' && (tried = c.color));
      b.onpointerleave = () => void (tried === c.color && (tried = null));
    }
    const go = el('button', 'bs-go', palette, tx(SCENE_TEXT.spray));
    go.type = 'button';
    go.onclick = confirm;
    mark();
    shell.question = {
      confirm,
      key(e) {
        const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
        if (step) {
          choose(colors[(colors.findIndex((c) => c.color === session.color) + step + colors.length) % colors.length].color);
          row.querySelector<HTMLElement>('.on')?.focus();
        } else if (e.key === 'Enter' || e.key === ' ') confirm();
        else return false;
        return true;
      },
    };
  }
  function choose(hex: string) {
    tried = null;
    if (hex === session.color) return;
    session.color = hex;
    sound.tick();
    mark();
  }
  function mark() {
    palette?.querySelectorAll<HTMLElement>('.bs-color').forEach((b) => {
      const on = b.dataset.color === session.color;
      b.classList.toggle('on', on);
      b.setAttribute('aria-checked', String(on));
      b.tabIndex = on ? 0 : -1;
    });
  }
  function confirm() {
    if (picked) return;
    picked = true;
    tried = null;
    shell.question = null;
    session.pick();
    palette!.inert = true;
    palette!.classList.add('is-out');
  }

  // ---------- the lines ----------
  function speak(l: SceneLine) {
    const clip = clips.get(l);
    const text = tx(l.text);
    quietAt = age + (clip ? clip.duration + 0.25 : Math.max(1.9, 0.6 + text.length / READ_RATE));
    if (clip) sound.say(clip);
    face.replaceChildren();
    face.hidden = !l.face;
    if (l.face) pic(yoldasPic(l.face, lookOf(req.step)), 'Y', '', face);
    words.replaceChildren();
    el('b', `is-${l.who}`, words, l.who === 'yoldas' ? 'YOLDAŞ' : tx(SCENE_TEXT.usta));
    el('p', '', words, text);
    words.lang = getLang();
    caption.classList.remove('on');
    void caption.offsetWidth;
    caption.classList.add('on');
  }
  function talk() {
    if (line < lines.length && t >= lines[line].at && age >= quietAt) speak(lines[line++]);
    else if (age >= quietAt) caption.classList.remove('on');
  }

  // ---------- the camera ----------
  const aim = new THREE.Vector3();
  function measure() {
    if (!world || !renderer) return;
    const [w, h] = [view.clientWidth, view.clientHeight];
    if (!w || !h) return;
    resized = false;
    renderer.setSize(w, h, false);
    world.camera.aspect = w / h;
  }
  function look(shots: Shot[]) {
    const { camera } = world!;
    const shot = shots.reduce((a, b) => (b.from <= t ? b : a));
    const k = pose(shot.keys, t);
    // A hand holds it: a little, always; more after a jolt.
    const j = jolt * 0.055;
    camera.position.set(
      k[0] + Math.sin(age * 0.9) * 0.008 + Math.sin(age * 47) * j,
      k[1] + Math.sin(age * 1.3 + 1) * 0.006 + Math.sin(age * 59 + 2) * j,
      k[2] + Math.sin(age * 41 + 4) * j * 0.6,
    );
    aim.set(k[3] + Math.sin(age * 0.7 + 2) * 0.010, k[4] + Math.sin(age * 1.1) * 0.008 + Math.sin(age * 53) * j * 0.8, k[5]);
    camera.lookAt(aim);
    camera.fov = k[6];
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
  }

  // ---------- running ----------
  const director: Director = {
    sound: sound.cue, horn: sound.horn, engine: () => sound.engine(VEHICLES[req.vehicle].sound),
    jolt: (k) => void (jolt = Math.max(jolt, k)),
    color: () => tried ?? session.color, picked: () => picked,
    phone: (on) => void phone.classList.toggle('on', on),
    black: (k) => void (black.style.opacity = String(k)),
  };
  function draw(dt: number) {
    const w = world!;
    look(view.clientWidth < view.clientHeight ? script.tall : script.shots);
    if (dt > 0 || !age) {
      w.fx.update(dt, w.camera);
      w.shadow.update(renderer!, w.cast, w.car.group.position);
    }
    w.set.time.value = age;
    renderer!.render(w.scene, w.camera);
  }
  function tick(now: number) {
    if (over.aborted) return;
    requestAnimationFrame(tick);
    const dt = Math.min((now - last) / 1000, MAX_DT); // a hidden page stands still
    last = now;
    if (document.hidden) return;
    age += dt;
    try {
      pace!(dt); // before the drawing: a new size empties the canvas
      if (resized) measure();
      jolt *= Math.exp(-dt * 6.5);
      const held = run!.hold !== undefined && !picked && t + dt >= run!.hold;
      if (held) {
        t = run!.hold!;
        if (!palette) showColors();
        run!.idle?.(dt);
      } else {
        t += dt;
        while (cue < run!.cues.length && run!.cues[cue][0] <= t) run!.cues[cue++][1]();
        look(view.clientWidth < view.clientHeight ? script.tall : script.shots); // what hangs before the lens needs it
        run!.frame(t, dt);
      }
      talk();
      draw(dt);
    } catch (err) {
      return end('failed', err);
    }
    if (t >= script.length && age >= quietAt) end('seen');
  }

  async function open() {
    const readable = new Promise((r) => setTimeout(r, STAMP_MS - shell.age()));
    const voices = clipsOf(lines).catch(() => clips);
    loan = borrowRenderer(VEHICLES[req.vehicle].model!, () => end('failed', 'context lost'));
    const lent = await loan.ready;
    over.throwIfAborted();
    const w = await buildWorld(lent.renderer, lent.environment, script.set, script.before(req.car), over);
    renderer = lent.renderer;
    world = w;
    ratioWas = renderer.getPixelRatio();
    pace = stagePace(ratioWas, (ratio) => lent.renderer.setPixelRatio(ratio));
    view.prepend(renderer.domElement);
    measure();
    const size = new ResizeObserver(() => (resized = true));
    size.observe(view);
    over.addEventListener('abort', () => size.disconnect());
    run = script.run(w, director);
    run.cues.sort((a, b) => a[0] - b[0]);
    w.mirror();
    look(view.clientWidth < view.clientHeight ? script.tall : script.shots);
    run.frame(0, 0);
    // Not compileAsync(): it stumbles over materials that go meanwhile, and a skip takes them.
    renderer.compile(w.scene, w.camera);
    const programs = renderer.info.programs as unknown as { isReady(): boolean }[];
    while (!over.aborted && programs.some((p) => !p.isReady())) await new Promise((r) => setTimeout(r, 10));
    if (over.aborted) return;
    draw(0);
    clips = (await within(voices, 1500)) ?? clips;
    await readable;
    if (over.aborted) return;
    session.shown();
    shell.lift();
    requestAnimationFrame((now) => {
      last = now;
      tick(now);
    });
  }
  open().catch((err) => end('failed', err));
}

const lookOf = (step: BuildSceneRequest['step']) => (step === 'extras' ? 'look_kasket' : undefined);

// Through the keys without a stop, easing off a little towards either end of the shot.
const EASE = 0.6;
const at: number[] = [];
function pose(keys: Key[], t: number): number[] {
  let i = 0;
  while (i < keys.length - 2 && keys[i + 1][0] <= t) i++;
  const [a, b] = [keys[i], keys[Math.min(i + 1, keys.length - 1)]];
  const len = b[0] - a[0] || 1;
  const k = Math.min(1, Math.max(0, (t - a[0]) / len));
  const end = keys.length - 1;
  const slope = (n: number, c: number) => {
    const [p, q] = [keys[Math.max(n - 1, 0)], keys[Math.min(n + 1, end)]];
    return ((q[c] - p[c]) / (q[0] - p[0])) * (n === 0 || n === end ? EASE : 1);
  };
  const [k2, k3] = [k * k, k * k * k];
  for (let c = 1; c < 8; c++) {
    at[c - 1] = (2 * k3 - 3 * k2 + 1) * a[c] + (k3 - 2 * k2 + k) * len * slope(i, c) + (3 * k2 - 2 * k3) * b[c] + (k3 - k2) * len * slope(i + 1, c);
  }
  return at;
}
