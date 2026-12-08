// A mid-range phone GPU is roughly 10-20x slower than a desktop one and its fill cost grows with DPR², so
// touch (coarse-pointer) devices get a lighter tier; desktop keeps the full one. ?mobile forces it for testing.
// Guarded so node tools (voice pipeline, sims) can import modules that read QUALITY.
export const MOBILE =
  typeof matchMedia !== 'undefined' &&
  (matchMedia('(pointer: coarse)').matches || new URLSearchParams(location.search).has('mobile'));

export const QUALITY = MOBILE
  ? // Measured at 844×390: 16 lamp lights and N8AO were the two big per-pixel costs after resolution.
    { pixelRatios: [1.5, 1.25, 1], lampLights: 4, shadowMapSize: 1024, ao: false, traffic: 6, peds: 10, parked: 12, birds: 6, agentShadows: false, detailRange: 0.55, lodDistance: 35, midDistance: 100, anisotropy: 8, shadowExtent: 34, msaa: 0 }
  : { pixelRatios: [2, 1.5, 1.25, 1], lampLights: 16, shadowMapSize: 2048, ao: true, traffic: 14, peds: 28, parked: 26, birds: 18, agentShadows: true, detailRange: 1, lodDistance: 60, midDistance: 240, anisotropy: 16, shadowExtent: 42, msaa: 2 };

// Runtime quality steps, best first. Each step changes one thing; the cheap toggles (AO, MSAA) sit between the
// resolution steps because a resolution change reallocates every post target (a 55-90 ms hitch).
export type QualityLevel = { pixelRatio: number; ao: boolean; msaa: number };
// One more resolution step under the tier's list, so a weak phone or iGPU still holds 30 fps.
const FLOOR_RATIO = 0.75;
// Render pixels the first frame may use: a 1080p screen at DPR 2 was ~17 ms GPU on an RTX 4060 laptop. Higher
// resolutions stay on the ladder above the start, for the probes to reach on hardware that has the room.
const START_PIXELS = MOBILE ? 1.3e6 : 4.2e6;

// AO goes right after the start resolution, MSAA after the next one, both before the floor step.
export function qualityLadder(dpr: number, cssPixels: number): { levels: QualityLevel[]; start: number } {
  const ratios = [...new Set([...QUALITY.pixelRatios, FLOOR_RATIO].map((r) => Math.min(dpr, r)))];
  let first = ratios.findIndex((r) => cssPixels * r * r <= START_PIXELS);
  if (first < 0) first = ratios.length - 1;
  const msaaAt = Math.max(first, Math.min(first + 1, ratios.length - 2));
  const levels: QualityLevel[] = [];
  let start = 0;
  let ao = QUALITY.ao;
  let msaa = QUALITY.msaa;
  ratios.forEach((pixelRatio, i) => {
    if (i === first) start = levels.length;
    levels.push({ pixelRatio, ao, msaa });
    if (i === first && ao) levels.push({ pixelRatio, ao: (ao = false), msaa });
    if (i === msaaAt && msaa > 0) levels.push({ pixelRatio, ao, msaa: (msaa = 0) });
  });
  return { levels, start };
}

// Frame-time driven level picker. The target is 60 fps: on 120/144 Hz screens anything at or above 60 is fine (no
// chasing the refresh rate, which is what made the old switcher oscillate there). A 60 Hz screen caps frame time at
// 16.7 ms, so headroom can't be seen there: going back up is a probe, and a probe that fails doubles that level's
// wait, so a machine near a threshold settles instead of hitching back and forth. Fails fade out over time.
//
// A display or browser that can't reach 60 at all (50 Hz screen, battery saver locking rAF to 30) shows up as
// frames locked to one interval that dropping levels doesn't change: after LOCK_DROPS such drops that interval
// becomes the target and the probes win the levels back. Learned while driving, not measured at startup, where
// loading still owns the main thread.
const TARGET_60 = 1 / 60; // s
const WINDOW = 2; // s of driving frames per verdict
const SLOW = 1.12; // mean frame time over target × this (< ~54 fps) drops a level
const OK = 1.05; // at or under this a window counts as holding the target
const HEADROOM = 0.8; // under this (> 75 fps, only visible on fast displays) the probe comes sooner
const CLIP = 0.05; // s; one hitch (shader compile, GC, the resize itself) must not decide a window alone
const STALL = 0.25; // s; tab switches and loads aren't a slow GPU
const PROBE_WAIT = 30; // s of good windows before trying a level up on a 60 Hz screen
const PROBE_WAIT_FAST = 8; // s, with measured headroom
const PROBE_WINDOWS = 2; // windows a probe has to survive
const HITCHES = 3; // clipped frames that make a failed probe window "disturbed" (GC, tile build): no fail counted
const FAIL_DECAY = 120; // s of driving that forgive one fail per level
const LOCKED = 0.04; // mean within this fraction of the window's fastest frame: frames locked to one interval
const LOCK_SAME = 0.05; // two locked windows this close count as the same interval
const LOCK_DROPS = 2; // drops that didn't move a locked interval before it's taken as the display's

export function createAdaptiveQuality(levels: QualityLevel[], start: number, apply: (l: QualityLevel, index: number) => void) {
  let target = TARGET_60;
  let level = start;
  let sum = 0;
  let frames = 0;
  let fastest = Infinity;
  let hitches = 0;
  let good = 0; // s of consecutive good windows at this level
  let probing = 0; // windows left in the current probe
  let settle = false; // the window right after a change carries the change's own hitch
  let decay = 0;
  let lockedAt = 0; // interval (s) the last slow window was locked to, 0 = not locked
  let lockDrops = 0;
  const fails = levels.map(() => 0);

  function set(i: number) {
    level = i;
    good = 0;
    settle = true;
    apply(levels[i], i);
  }

  // Locked slow windows that keep the same interval across drops: that's the display's (or the browser's) cap.
  function trackLock(mean: number) {
    const locked = mean - fastest < fastest * LOCKED ? fastest : 0;
    if (!locked) {
      lockedAt = 0;
      lockDrops = 0;
      return false;
    }
    if (lockedAt && Math.abs(locked - lockedAt) < lockedAt * LOCK_SAME) lockDrops++;
    else lockDrops = 0;
    lockedAt = locked;
    if (lockDrops < LOCK_DROPS) return false;
    target = locked;
    lockDrops = 0;
    return true;
  }

  function verdict(mean: number) {
    decay += WINDOW;
    if (decay >= FAIL_DECAY) {
      decay = 0;
      for (let i = 0; i < fails.length; i++) fails[i] = Math.max(0, fails[i] - 1);
    }
    if (settle) {
      settle = false;
      return;
    }
    if (mean > target * SLOW) {
      if (trackLock(mean)) {
        good = 0;
        return;
      }
      if (probing > 0 && hitches < HITCHES) fails[level]++;
      probing = 0;
      if (level < levels.length - 1) set(level + 1);
      return;
    }
    lockedAt = 0;
    lockDrops = 0;
    if (probing > 0) probing--;
    if (mean > target * OK || level === 0) {
      good = 0;
      return;
    }
    good += WINDOW;
    const wait = (mean < target * HEADROOM ? PROBE_WAIT_FAST : PROBE_WAIT) * 2 ** fails[level - 1];
    if (good >= wait) {
      set(level - 1);
      probing = PROBE_WINDOWS;
    }
  }

  return {
    get level() {
      return level;
    },
    get target() {
      return target;
    },
    // Every driving frame's interval.
    sample(dt: number) {
      if (dt > STALL || dt <= 0) return;
      if (dt >= CLIP) hitches++;
      sum += Math.min(dt, CLIP);
      fastest = Math.min(fastest, dt);
      frames++;
      if (sum < WINDOW) return;
      verdict(sum / frames);
      sum = 0;
      frames = 0;
      fastest = Infinity;
      hitches = 0;
    },
  };
}
