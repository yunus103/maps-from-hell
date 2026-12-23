// Long work behind the loading screen or a menu awaits this between its steps: once a slice of time has been spent, the page
// gets to paint and answer taps. A message, not a frame or a timer: those stop, or slow to one a second, in a hidden tab.
const SLICE_MS = 10;
const COVERED_MS = 40; // with nothing on screen but a bar
let slice = SLICE_MS;
export const coverUp = (on: boolean) => void (slice = on ? COVERED_MS : SLICE_MS);
const { port1, port2 } = new MessageChannel();
const waiting: (() => void)[] = [];
port1.onmessage = () => waiting.shift()!();
let start = 0;

export async function pause() {
  if (performance.now() - start < slice) return;
  await new Promise<void>((resolve) => {
    waiting.push(resolve);
    port2.postMessage(0);
  });
  start = performance.now();
}

// What no frame behind the title needs: these jobs wait until it is up, then run one after the other, in slices. A
// drive waits for them all (cityStream.placeAt).
let open = 0;
let total = 0;
let titleUp!: () => void;
export const titled = new Promise<void>((resolve) => (titleUp = resolve));
export const startLater = () => titleUp();
let line = titled;
export function later(job: () => Promise<void>) {
  open++;
  total++;
  line = line.then(job).catch((err) => console.warn('left out:', err)).finally(() => void open--);
}
export const laterDone = () => open === 0;
export const laterShare = () => (total ? 1 - open / total : 1); // done of them, 0..1
export const allLater = () => line;
