import { track } from '../game/telemetry';
import { readRecord, removeKey, writeJSON } from '../storage';
import { BUILD } from './build';

// A browser that kills the page (iOS: "a problem repeatedly occurred", Android: "Aw, Snap") runs none of our code. So a
// note of where the game is stays in the save while the page is in front, and leaving or hiding the page takes it
// away: one still there at the next load is a crash.
const KEY = 'mfh.alive';
interface Note {
  stage: string;
  graphics: string;
  build: string;
  at: number; // ms, when that stage began
}

const note = readRecord<Note>(KEY, { stage: '', graphics: '', build: '', at: 0 });
export const lastCrash = note.at > 0 ? note : null;

let stage = '';
export const currentStage = (): string => stage;

/** Reports the last crash, if any. Call the result with the current stage; only a change is written. */
export function watchCrashes(graphics: string): (stage: string) => void {
  removeKey(KEY);
  if (lastCrash) {
    track('page_crashed', {
      stage: lastCrash.stage, crashed_graphics: lastCrash.graphics, crashed_build: lastCrash.build,
      seconds_ago: Math.round((Date.now() - lastCrash.at) / 1000),
    });
  }
  let left = false;
  const write = () => {
    if (stage && !left && !document.hidden) writeJSON(KEY, { stage, graphics, build: BUILD, at: Date.now() } satisfies Note);
  };
  addEventListener('pagehide', () => {
    left = true;
    removeKey(KEY);
  });
  addEventListener('pageshow', () => {
    left = false;
    write();
  });
  document.addEventListener('visibilitychange', () => (document.hidden ? removeKey(KEY) : write()));
  return (now) => {
    if (now === stage) return;
    stage = now;
    write();
  };
}
