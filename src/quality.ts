import { settings, type FpsCap, type GraphicsTier } from './settings';

// A mid-range phone GPU is roughly 10-20x slower than a desktop one and its fill cost grows with DPR², so
// touch (coarse-pointer) devices get their own tier table. ?mobile forces it for testing.
// Guarded so node tools (voice pipeline, sims) can import modules that read QUALITY.
const URL_PARAMS = typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
export const MOBILE =
  typeof matchMedia !== 'undefined' && (matchMedia('(pointer: coarse)').matches || URL_PARAMS.has('mobile'));

// GPU families overlap across devices. Only use this as a first-run suggestion.
const WEAK_GPU = /Mali-(4|T|G3|G5[127]|G68)|Adreno \(TM\) ([345]\d\d|6[01]\d)|PowerVR|SwiftShader|llvmpipe|Basic Render/i;

function gpuName(): string {
  const gl = document.createElement('canvas').getContext('webgl2');
  if (!gl) return '';
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  const name = String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  gl.getExtension('WEBGL_lose_context')?.loseContext(); // phones allow few live contexts
  return name;
}

// The player's graphics tier: the saved choice, else a device guess (also what the first-launch screen preselects).
let recommendation: GraphicsTier | undefined;
export function guessTier(): GraphicsTier {
  if (recommendation) return recommendation;
  if (typeof document === 'undefined') return 'high';
  const weak = WEAK_GPU.test(gpuName());
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory;
  recommendation = weak ? (MOBILE && memory && memory <= 4 ? 'ultra' : 'low') : MOBILE ? 'medium' : 'high';
  return recommendation;
}
// Ultra Performance is a phone profile. Switching input devices can turn a
// touch laptop into a desktop on reload. Keep its original saved preference.
export const GRAPHICS_TIERS: readonly GraphicsTier[] = MOBILE ? ['ultra', 'low', 'medium', 'high'] : ['low', 'medium', 'high'];
const URL_TIER = URL_PARAMS.get('tier');
const saved = !MOBILE && settings.graphics === 'ultra' ? 'low' : settings.graphics;
export const TIER = GRAPHICS_TIERS.find(t => t === URL_TIER)
  ?? (saved && GRAPHICS_TIERS.includes(saved) ? saved : guessTier());
export const ULTRA = TIER === 'ultra';
export const ULTRA_FOG = 150;

// iPhone/iPad WebKit (iPadOS reports a Mac UA, hence the touch check). iOS context-loses or reloads a page under
// memory pressure well below the device's RAM, and every post target grows with the pixel ratio; past 2x a phone
// screen shows no difference, so no tier goes higher there (High: 2/1.75/1.5).
const IPHONE = typeof navigator !== 'undefined' && /iPhone|iPod/.test(navigator.userAgent);
const IOS =
  IPHONE ||
  (typeof navigator !== 'undefined' &&
    (/iPad/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1)));
const IOS_MAX_PR = 2;

// pixelRatios: the tier's resolution and the steps adaptive quality may take under it (each capped at the
// screen's DPR). ao/msaa: the tier's start; adaptive quality may turn them off, never on past the tier.
// Desktop never shortens a draw distance between tiers: lower tiers save on resolution, AO, MSAA, lights and NPCs.
// direct: the scene goes straight to the canvas (MSAA if the browser provides it) with tone mapping and
// grade in the materials, instead of through post's float targets and passes (post.ts).
// Phones: measured at 844×390, 16 lamp lights and N8AO were the two big per-pixel costs after resolution.
const DESKTOP_BASE = { direct: false, lampLights: 16, shadowMapSize: 2048, softShadows: true, ao: false, msaa: 2, bloom: true, traffic: 14, peds: 28, parked: 26, birds: 18, agentShadows: true, detailRange: 1, lodDistance: 60, midDistance: 240, anisotropy: 16, shadowExtent: 42 };
const MOBILE_BASE = { direct: false, lampLights: 4, shadowMapSize: 1024, softShadows: true, ao: false, msaa: 0, bloom: true, traffic: 6, peds: 10, parked: 12, birds: 6, agentShadows: false, detailRange: 0.55, lodDistance: 45, midDistance: 100, anisotropy: 8, shadowExtent: 34 };
const TABLE = {
  desktop: {
    low: { ...DESKTOP_BASE, pixelRatios: [1.25, 1], lampLights: 4, shadowMapSize: 1024, msaa: 0, traffic: 12, peds: 22, parked: 22, birds: 14, agentShadows: false },
    medium: { ...DESKTOP_BASE, pixelRatios: [1.5, 1.25], lampLights: 8 },
    high: { ...DESKTOP_BASE, pixelRatios: [2, 1.5], ao: true },
  },
  mobile: {
    ultra: { ...MOBILE_BASE, direct: true, pixelRatios: [1.25, 1.125, 1.0625], lampLights: 0, softShadows: false,
      bloom: false, traffic: 2, peds: 3, parked: 4, birds: 0, detailRange: 0.27, lodDistance: 17, midDistance: 45, anisotropy: 4 },
    // One filtered shadow read in direct.ts. Lamp pools stay, only the real spot lights go.
    low: { ...MOBILE_BASE, direct: true, pixelRatios: [1.5, 1.25], lampLights: 0, softShadows: false, bloom: false, traffic: 5, peds: 8, parked: 10, birds: 5 },
    medium: { ...MOBILE_BASE, pixelRatios: [1.75, 1.5, 1.25], lampLights: 2 },
    // For recent phones. The distances only choose what is shown of the tiles that are loaded anyway, so they fit the
    // batches' phone sizes (cityMap.ts MOBILE_ROOM). MSAA only where the resolution stops at 2x: four samples (two hardly
    // help) keep rails, rods and lane marks whole, for 45 MB at 874x402; an iPad's screen would take 120.
    high: { ...MOBILE_BASE, pixelRatios: [2.5, 2, 1.75, 1.5], msaa: IPHONE ? 4 : 0, traffic: 8, peds: 13, parked: 16, birds: 12,
      agentShadows: true, detailRange: 0.8, lodDistance: 60, midDistance: 140, anisotropy: 16 },
  },
};

export const QUALITY = TIER === 'ultra' ? TABLE.mobile.ultra : TABLE[MOBILE ? 'mobile' : 'desktop'][TIER];

// Independent, unsaved phone A/B tests. Keep both effects on in the normal Low preset.
export const CANVAS_AA = QUALITY.direct && URL_PARAMS.get('aa') !== '0';
export const SUN_SHADOW = !ULTRA && (!QUALITY.direct || URL_PARAMS.get('sunshadow') !== '0');

// Runtime quality steps, best first. Each step changes one thing: AO off, then MSAA off, then the tier's
// resolution steps last (it reallocates every post target, a 55-90 ms hitch, and resolution is what players see).
export type QualityLevel = { pixelRatio: number; ao: boolean; msaa: number };

export function qualityLadder(dpr: number): QualityLevel[] {
  const most = IOS ? Math.min(dpr, IOS_MAX_PR) : dpr;
  const [top, ...steps] = [...new Set(QUALITY.pixelRatios.map((r) => Math.min(most, r)))];
  const levels: QualityLevel[] = [{ pixelRatio: top, ao: QUALITY.ao, msaa: QUALITY.msaa }];
  if (QUALITY.ao) levels.push({ pixelRatio: top, ao: false, msaa: QUALITY.msaa });
  if (QUALITY.msaa > 0) levels.push({ pixelRatio: top, ao: false, msaa: 0 });
  for (const step of steps) levels.push({ pixelRatio: step, ao: false, msaa: 0 });
  return levels;
}

// Frame-time driven level picker. The target is 60 fps (30 under a 30 fps cap): on 120/144 Hz screens anything at or above 60 is fine (no
// chasing the refresh rate, which is what made the old switcher oscillate there). A 60 Hz screen caps frame time at
// 16.7 ms, so headroom can't be seen there: going back up is a probe, and a probe that fails doubles that level's
// wait, so a machine near a threshold settles instead of hitching back and forth. Fails fade out over time.
//
// A display or browser that can't reach 60 at all (50 Hz screen, battery saver locking rAF to 30) shows up as
// frames locked to one interval that dropping levels doesn't change: after LOCK_DROPS such drops that interval
// becomes the target and the levels dropped for it come back. Learned while driving, not measured at startup, where
// loading still owns the main thread.
// Keep Ultra crisp if it sustains 30 FPS. The user's FPS cap still controls pacing.
const capTarget = (fpsCap: FpsCap) => (ULTRA || fpsCap === 30 ? 1 / 30 : 1 / 60);
const WINDOW = 2; // s of driving frames per verdict
const SLOW = 1.12; // mean frame time over target × this (< ~54 fps) drops a level
const OK = 1.05; // at or under this a window counts as holding the target
const HEADROOM = 0.8; // under this (> 75 fps, only visible on fast displays) the probe comes sooner
const CLIP = 0.05; // s; one hitch (shader compile, GC, the resize itself) must not decide a window alone
const STALL = 0.25; // s; tab switches and loads aren't a slow GPU
const PROBE_WAIT = 30; // s of good windows before trying a level up on a 60 Hz screen
const PROBE_WAIT_FAST = 8; // s, with measured headroom
const PROBE_FAIL_SPAN = MOBILE ? 180 : 60; // s after a probe in which a drop back still counts as that probe failing (heat takes minutes)
const HITCHES = 3; // clipped frames that make a window "disturbed" (GC, tile build, browser stall)
const FAIL_DECAY = 300; // s of driving that forgive one fail per level
// A resolution or MSAA step reallocates post targets (a visible hitch), so it needs more evidence than switching AO,
// two slow windows in a row and a doubled probe wait, and then waits for a moment nobody sees it: a menu or
// the car standing. Only a device that is far too slow gets a step down in the middle of a drive, one per RUSH_WAIT;
// never a step up.
const RES_SLOW_WINDOWS = 2;
const VERY_SLOW = 1.4;
const RUSH_WAIT = 60; // s of driving
const STAND = 0.5; // s of standing still; less is a turn on the spot
// Phones wait longer: one that heated up and clocked down doesn't recover, so an early probe back up only bounces.
// FAIL_DECAY stretches along, or it would forgive each failed probe before the next.
const RES_WAIT_SCALE = MOBILE ? 4 : 2;
// Where frame times aren't capped by the display, a probe only goes up when the current frame time times that
// step's cost would still hold the target. The cost is measured at every switch (the clean windows on both sides);
// until then a resolution step is guessed by its pixel count and a toggle by this.
const TOGGLE_COST = 1.1;
const PREDICT_OK = 0.95; // the predicted time must clear the target by this margin, well away from SLOW
const LOCKED = 0.04; // mean within this fraction of the window's fastest frame: frames locked to one interval
const LOCK_SAME = 0.05; // two locked windows this close count as the same interval
// Drops that didn't move a locked interval before it's taken as the display's. A phone's drop is MSAA or a whole
// resolution step, and an iPhone saving power (locked to 30) should not turn blurry for longer than it takes to find out.
const LOCK_DROPS = MOBILE ? 1 : 2;

export function createAdaptiveQuality(levels: QualityLevel[], start: number, fpsCap: FpsCap, apply: (l: QualityLevel, index: number) => void) {
  let target = capTarget(fpsCap);
  let level = start;
  let sum = 0;
  let elapsed = 0;
  let frames = 0;
  let fastest = Infinity;
  let hitches = 0;
  let steadySum = 0; // the window without its clipped frames
  let steadyFrames = 0;
  let good = 0; // s of consecutive good windows at this level
  let slowRun = 0; // consecutive slow windows at this level
  let sinceProbe = Infinity; // s at this level since a probe brought it here
  let uncapped = false; // a window showed frames well under the target: headroom is measurable here
  // Only without a cap: paced frames on a fast display land unevenly (60 on 165 Hz: 18.2 and 12.1 ms), so a short
  // one doesn't mean headroom, and the prediction gate below would then block every probe back up.
  let capped = fpsCap !== 0;
  let before: { level: number; mean: number } | null = null; // the last clean window before a switch
  let clean = { level: -1, mean: 0 }; // the last window without hitches
  let settle = false; // the window right after a change carries the change's own hitch
  let decay = 0;
  let lockedAt = 0; // interval (s) the last slow window was locked to, 0 = not locked
  let lockedFrom = 0; // the level that interval was first seen at
  let hold = 0; // s of frames still ignored
  let waiting: number | null = null; // the level a resolution step goes to at the next rest
  let rushWait = 0; // s until a step may come in the middle of a drive
  let stood = 0; // s the car has been standing
  const fails = levels.map(() => 0);
  // cost[i]: frame time at level i over the time at level i + 1.
  const guess = levels.map((l, i) => (i + 1 < levels.length && l.pixelRatio !== levels[i + 1].pixelRatio ? (l.pixelRatio / levels[i + 1].pixelRatio) ** 2 : TOGGLE_COST));
  const cost = [...guess];

  const reallocates = (from: number, to: number) =>
    levels[from].pixelRatio !== levels[to].pixelRatio || levels[from].msaa !== levels[to].msaa;

  function set(i: number) {
    before = clean.level === level && Math.abs(i - level) === 1 ? { ...clean } : null;
    sinceProbe = i < level ? 0 : Infinity;
    level = i;
    good = 0;
    slowRun = 0;
    settle = true;
    waiting = null;
    apply(levels[i], i);
  }

  function request(i: number, now = false) {
    if (now || !reallocates(level, i)) set(i);
    else waiting = i;
  }

  function rest() {
    rushWait = 0;
    if (waiting !== null) set(waiting);
  }

  // Locked slow windows that keep the same interval across drops: that's the display's (or the browser's) cap.
  function trackLock(mean: number) {
    // Past CLIP the mean is clipped, so frames that slow only look even.
    const locked = fastest < CLIP && mean - fastest < fastest * LOCKED ? fastest : 0;
    if (!locked || Math.abs(locked - lockedAt) >= lockedAt * LOCK_SAME) {
      lockedAt = locked;
      lockedFrom = level;
      return false;
    }
    lockedAt = locked;
    if (level < Math.min(lockedFrom + LOCK_DROPS, levels.length - 1)) return false;
    target = locked;
    if (lockedFrom < level) request(lockedFrom);
    return true;
  }

  function clearWindow() {
    sum = 0;
    elapsed = 0;
    frames = 0;
    fastest = Infinity;
    hitches = 0;
    steadySum = 0;
    steadyFrames = 0;
  }

  function verdict(mean: number) {
    decay += WINDOW;
    if (decay >= FAIL_DECAY * RES_WAIT_SCALE) {
      decay = 0;
      for (let i = 0; i < fails.length; i++) {
        fails[i] = Math.max(0, fails[i] - 1);
        // A cost measured across a scene change can be off: let it drift back to the guess so it gets re-measured.
        cost[i] += (guess[i] - cost[i]) * 0.5;
      }
    }
    sinceProbe += WINDOW;
    rushWait -= WINDOW;
    if (settle) {
      settle = false;
      return;
    }
    // Sporadic hitches (GC, tile builds, a browser stall) with steady frames otherwise say nothing about the GPU's
    // pace: no verdict either way, so nothing switches next to a hitch.
    const steady = steadyFrames >= frames * 0.75 ? steadySum / steadyFrames : mean;
    if (hitches >= HITCHES && steady <= target * SLOW) return;
    if (hitches === 0) clean = { level, mean };
    if (!capped && fastest < target * HEADROOM) uncapped = true;
    if (before && hitches === 0) {
      const hi = Math.min(before.level, level);
      cost[hi] = Math.min(Math.max(hi === level ? mean / before.mean : before.mean / mean, 1), 4);
    }
    before = null;
    // The frames since then speak against the step that still waits.
    if (waiting !== null && (mean > target * OK ? waiting < level : waiting > level)) waiting = null;
    if (mean > target * SLOW) {
      good = 0;
      if (trackLock(mean)) return;
      slowRun++;
      if (level === levels.length - 1) return;
      const heavy = reallocates(level, level + 1);
      const fromProbe = sinceProbe < PROBE_FAIL_SPAN;
      if (!fromProbe && heavy && slowRun < RES_SLOW_WINDOWS) return;
      if (fromProbe) fails[level]++;
      sinceProbe = Infinity;
      // Frames locked to one interval are even, and a drop is likely to change nothing: that can wait.
      const now = heavy && rushWait <= 0 && !lockedAt && slowRun >= RES_SLOW_WINDOWS && mean > target * VERY_SLOW;
      if (now) rushWait = RUSH_WAIT;
      request(level + 1, now);
      return;
    }
    slowRun = 0;
    lockedAt = 0;
    if (mean > target * OK || level === 0) {
      good = 0;
      return;
    }
    good += WINDOW;
    if (uncapped && mean * cost[level - 1] > target * PREDICT_OK) return;
    const wait = (uncapped ? PROBE_WAIT_FAST : PROBE_WAIT) * (reallocates(level, level - 1) ? RES_WAIT_SCALE : 1) * 2 ** fails[level - 1];
    if (good >= wait) request(level - 1);
  }

  return {
    get level() {
      return level;
    },
    get target() {
      return target;
    },
    // The player's fps cap changed: a new target, and any interval learned as the display's is relearned.
    setCap(cap: FpsCap) {
      target = capTarget(cap);
      capped = cap !== 0;
      uncapped = false;
      lockedAt = 0;
      waiting = null;
      good = 0;
      slowRun = 0;
      clearWindow();
    },
    // Drops the window in progress and ignores the next s of driving frames. Called after a tab switch, focus
    // change, resize or a menu: the first frames after those are stalls or throttled, not the GPU's pace.
    hold(s: number) {
      hold = Math.max(hold, s);
      clearWindow();
    },
    // Nobody is driving (a menu is up): the moment for a resolution step that waits for one.
    rest,
    // Every driving frame's interval. standing: the car is, and the player looks at a still picture.
    sample(dt: number, standing: boolean) {
      stood = standing ? stood + dt : 0;
      if (stood >= STAND) rest();
      if (dt > STALL || dt <= 0) return;
      if (hold > 0) {
        hold -= dt;
        return;
      }
      if (dt >= CLIP) hitches++;
      else {
        steadySum += dt;
        steadyFrames++;
      }
      sum += Math.min(dt, CLIP);
      // At 10 FPS the clipped sum needs four seconds for one verdict. On
      // Ultra keep the hitch filter for the mean but count actual driving time.
      elapsed += dt;
      fastest = Math.min(fastest, dt);
      frames++;
      if ((ULTRA ? elapsed : sum) < WINDOW) return;
      verdict(sum / frames);
      clearWindow();
    },
  };
}
