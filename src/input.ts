export const inputParams = {
  keySteerSpeed: 5,
  keySteerReturn: 9,
  keyThrottleRise: 0.2, // seconds from 0 to full; lets taps give partial throttle
  padDeadzone: 0.12,
};

// steer: +1 = full left. throttle/brake: 0..1.
export type DriveInput = {
  steer: number;
  throttle: number;
  brake: number;
  handbrake: boolean;
  reset: boolean;
};

const BLOCKED_KEYS = new Set(['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Space']);
const keys = new Set<string>();
let resetQueued = false;
let keySteer = 0;
let keyThrottle = 0;
let padResetHeld = false;
let padLast = false; // the pad, not the keyboard, was the last thing driven with (prompts name its buttons)

// Written by the on-screen buttons (ui/touch.ts); readInput treats each like holding its key.
export const touchInput = { left: false, right: false, gas: false, brake: false, handbrake: false };
// Dev autopilot (debug.ts __s6.autodrive): when set, its values replace the keyboard's for the frame.
export const inputOverride: { fn: ((dt: number) => Partial<DriveInput>) | null } = { fn: null };
export function queueReset() {
  resetQueued = true;
}

addEventListener('keydown', (e) => {
  if (BLOCKED_KEYS.has(e.code)) e.preventDefault();
  keys.add(e.code);
  padLast = false;
  if (e.code === 'KeyR' && !e.repeat) resetQueued = true;
});
addEventListener('keyup', (e) => keys.delete(e.code));
addEventListener('blur', () => keys.clear());

const down = (...codes: string[]) => codes.some((c) => keys.has(c));

function moveTowards(from: number, to: number, maxDelta: number): number {
  return Math.abs(to - from) <= maxDelta ? to : from + Math.sign(to - from) * maxDelta;
}

export function readInput(dt: number): DriveInput {
  const p = inputParams;
  const t = touchInput;
  const target = (down('KeyA', 'ArrowLeft') || t.left ? 1 : 0) - (down('KeyD', 'ArrowRight') || t.right ? 1 : 0);
  // Releasing or reversing the key recentres faster than turning in.
  const returning = target === 0 || Math.sign(target) !== Math.sign(keySteer);
  keySteer = moveTowards(keySteer, target, (returning ? p.keySteerReturn : p.keySteerSpeed) * dt);

  // Release drops instantly; only the rise is ramped.
  keyThrottle = down('KeyW', 'ArrowUp') || t.gas ? Math.min(keyThrottle + dt / Math.max(p.keyThrottleRise, 1e-3), 1) : 0;

  const input: DriveInput = {
    steer: keySteer,
    throttle: keyThrottle,
    brake: down('KeyS', 'ArrowDown') || t.brake ? 1 : 0,
    handbrake: down('Space') || t.handbrake,
    reset: resetQueued,
  };
  resetQueued = false;

  const pad = navigator.getGamepads().find((g) => g?.connected);
  if (pad) {
    const x = pad.axes[0] ?? 0;
    const stick = Math.abs(x) < p.padDeadzone ? 0 : (Math.sign(x) * (Math.abs(x) - p.padDeadzone)) / (1 - p.padDeadzone);
    if (Math.abs(stick) > Math.abs(input.steer)) input.steer = -stick;
    input.throttle = Math.max(input.throttle, pad.buttons[7]?.value ?? 0);
    input.brake = Math.max(input.brake, pad.buttons[6]?.value ?? 0);
    input.handbrake ||= !!pad.buttons[0]?.pressed;
    const resetHeld = !!pad.buttons[3]?.pressed;
    if (resetHeld && !padResetHeld) input.reset = true;
    padResetHeld = resetHeld;
    if (stick !== 0 || pad.buttons.some((b) => b.pressed)) padLast = true;
  }
  if (inputOverride.fn) Object.assign(input, inputOverride.fn(dt));
  return input;
}

export const usingPad = () => padLast;

// Free look (chaseCamera): mouse drag on the game canvas, orbit-viewer style, and the pad's right stick.
const LOOK_DRAG = 0.005; // rad per pixel
const LOOK_STICK_YAW = 2.8; // rad/s at full deflection
const LOOK_STICK_PITCH = 1.2; // rad/s
const LOOK_DEADZONE = 0.2; // wider than the steering one: a worn right stick must not hold the camera off-centre
let dragId: number | null = null;
let dragX = 0;
let dragY = 0;
const look = { yaw: 0, pitch: 0, held: false };

// Only drags that start on the game canvas (the body's own canvas): HUD buttons and menus sit above it, the garage
// preview is another canvas, so their clicks are never taken.
addEventListener('pointerdown', (e) => {
  const c = e.target;
  if (e.pointerType !== 'mouse' || e.button !== 0 || !(c instanceof HTMLCanvasElement) || c.parentElement !== document.body) return;
  dragId = e.pointerId;
  try {
    c.setPointerCapture(e.pointerId); // keeps the drag (and its release) when the cursor leaves the window
  } catch {
    // Already-ended pointers can't be captured; the drag still works inside the window.
  }
});
addEventListener('pointermove', (e) => {
  if (e.pointerId !== dragId) return;
  dragX += e.movementX;
  dragY += e.movementY;
});
const endDrag = (e: PointerEvent) => {
  if (e.pointerId === dragId) dragId = null;
};
addEventListener('pointerup', endDrag);
addEventListener('pointercancel', endDrag);
addEventListener('blur', () => (dragId = null));

const lookAxis = (v: number) => (Math.abs(v) < LOOK_DEADZONE ? 0 : (Math.sign(v) * (Math.abs(v) - LOOK_DEADZONE)) / (1 - LOOK_DEADZONE));

// Look input since the last call: yaw + = view turns left, pitch + = camera rises (looks down); held while a drag
// or the stick is on, even without movement.
export function readLook(dt: number): { yaw: number; pitch: number; held: boolean } {
  look.yaw = -dragX * LOOK_DRAG;
  look.pitch = -dragY * LOOK_DRAG;
  look.held = dragId !== null;
  dragX = dragY = 0;
  const pad = navigator.getGamepads().find((g) => g?.connected);
  if (pad) {
    const x = lookAxis(pad.axes[2] ?? 0);
    const y = lookAxis(pad.axes[3] ?? 0);
    if (x !== 0 || y !== 0) {
      look.yaw -= x * LOOK_STICK_YAW * dt;
      look.pitch += y * LOOK_STICK_PITCH * dt; // stick up looks up: the camera drops
      look.held = true;
      padLast = true;
    }
  }
  return look;
}
