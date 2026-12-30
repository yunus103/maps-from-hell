// The seven cutscenes of the car from the scrapyard, one for every day of the track. This is the door to them: the scenes
// themselves (buildScenePlayer.ts and what it needs) are a chunk of their own, nobody downloads them before the first reward.
import { setBuildSceneAudio } from '../audio';
import { BUILDS, buildOf, type BuildState, type BuildStep } from '../game/builds';
import { VEHICLES, type VehicleId } from '../game/vehicles';
import { fetchVehicleModel } from '../carModel';
import { PROPS_FILE, propsLoaded } from '../buildProps';
import { scrapUrl } from '../buildLook';
import { chunk, prefetch } from '../net/files';
import { setOf, setUrl } from './buildSceneFiles';
import { openShell, type SceneShell } from './buildSceneShell';

const LOAD_MS = 15000; // longer than this and the day goes on without its scene

export interface BuildSceneRequest {
  vehicle: VehicleId;
  step: BuildStep;
  day: number; // 1..7
  car: BuildState; // as it stands with this step
  onColor?: (colorId: string) => void; // the day of the paint: what the player has picked, asked for once; without it the car's colour is taken
}
/** 'failed': it could not be shown (took too long, a missing file, a lost context). It has not been seen then. */
export type SceneEnd = 'seen' | 'skipped' | 'failed';

/** A scene under way, as its player has it. */
export interface SceneSession {
  shell: SceneShell;
  over: AbortSignal; // ended, whoever did it: nothing of it may come up any more
  color: string; // hex, the selected one
  pick(): void; // that is the one: the game hears of it, once
  shown(): void; // the picture is there, no time limit any more
  end(how: SceneEnd, why?: unknown): void; // the first one counts
  tidy: (() => void) | null; // what is left to put away once the layer is gone, before the day goes on
}

const load = () => chunk(() => import('./buildScenePlayer'));

/** Starts the downloads of a day's scene. Cheap: nothing is unpacked before it plays. */
export function prepareBuildScene(step: BuildStep): void {
  load().catch(() => {});
  const file = VEHICLES[BUILDS[0].vehicle].model!;
  fetchVehicleModel(file).catch(() => {});
  prefetch([setUrl(setOf(step)), ...(propsLoaded() ? [] : [PROPS_FILE]), ...(step === 'extras' || step === 'key' ? [] : [scrapUrl(file)])]);
}

let open = false;
/** From the call of playBuildScene() until its onDone: nothing else on the page may be pressed or drawn. */
export const buildSceneOpen = () => open;

let starts = () => {};
export const onBuildScene = (cb: () => void) => void (starts = cb);

// Counts while the page is looked at: a hidden one draws nothing, so nothing gets ready either.
function patience(ms: number, out: () => void): () => void {
  let left = ms;
  let last = performance.now();
  const id = setInterval(() => {
    const now = performance.now();
    if (!document.hidden) left -= Math.min(now - last, 1000);
    last = now;
    if (left <= 0) out();
  }, 250);
  return () => clearInterval(id);
}

/** Full screen over `root` from now on, until the scene is over, skipped or could not be shown. */
export function playBuildScene(root: HTMLElement, req: BuildSceneRequest, onDone: (end: SceneEnd) => void): void {
  if (open) return onDone('failed');
  open = true;
  starts();
  setBuildSceneAudio(true);
  const over = new AbortController();
  let told = false;
  const session: SceneSession = {
    shell: openShell(root, req.step, req.day, () => session.end('skipped')),
    over: over.signal, color: req.car.color, tidy: null,
    pick() {
      if (told) return;
      told = true;
      const colors = buildOf(req.vehicle)?.colors ?? [];
      const id = (colors.find((c) => c.color === session.color) ?? colors[0])?.id;
      if (id) req.onColor?.(id);
    },
    shown: patience(LOAD_MS, () => session.end('failed', 'took too long')),
    end(how, why) {
      if (over.signal.aborted) return;
      if (how === 'failed') console.warn('build scene', req.step, why);
      if (how === 'skipped') session.pick();
      session.shown();
      over.abort();
      setBuildSceneAudio(false);
      session.shell.close(() => {
        try {
          session.tidy?.();
        } catch (err) {
          console.warn('build scene', req.step, err);
        }
        open = false;
        onDone(how);
      });
    },
  };
  load().then((m) => void (over.signal.aborted || m.play(req, session))).catch((err) => session.end('failed', err));
}
