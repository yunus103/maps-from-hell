// The resolution the garage's stage and the cutscenes start with is the best their graphics tier may ask for; a phone that
// does not keep up with it gets a coarser picture, in as few steps as possible.
const FRAMES = 40; // to a verdict
const SLOW_MS = 27; // a frame, on average
const AIM_MS = 20;
const FLOOR = 0.8;

// A display that runs at 30 (a phone saving its battery) looks like a slow phone, but a coarser picture does not help it.
let locked = false;

export type Pace = (dt: number) => void; // s since the frame before
export function stagePace(full: number, set: (ratio: number) => void): Pace {
  let [sum, n, ratio, first] = [0, 0, full, 0];
  return (dt) => {
    if (locked) return;
    sum += dt * 1000;
    if (++n < FRAMES) return;
    const mean = sum / n;
    sum = n = 0;
    if (mean <= SLOW_MS) return;
    first ||= mean;
    if (ratio > FLOOR) ratio = Math.max(FLOOR, ratio * Math.min(0.85, Math.max(0.6, Math.sqrt(AIM_MS / mean))));
    else if (mean > first * 0.9) {
      locked = true;
      ratio = full;
    } else return;
    set(ratio);
  };
}
