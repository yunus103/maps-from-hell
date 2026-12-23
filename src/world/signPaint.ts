// Sign faces draw on a notepad that looks like a 2D context but only writes down what to do. Doing it is the slow part,
// and a worker can (signTexture.ts).
export type Sheet = { w: number; h: number; notes: [what: string, ...args: unknown[]][] };

export function notepad(w: number, h: number): { ctx: CanvasRenderingContext2D; sheet: Sheet } {
  const sheet: Sheet = { w, h, notes: [] };
  const ctx = new Proxy({} as CanvasRenderingContext2D, {
    get: (_, what: string) => (...args: unknown[]) => void sheet.notes.push([what, ...args]),
    set: (_, what: string, value) => !!sheet.notes.push([what, value]),
  });
  return { ctx, sheet };
}

type Canvas2D = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;
const MEASURE = 40; // px
// What needs an answer from the context, so can't be noted down call by call.
const OWN = {
  // Measured once, at one size, as measuring is slow: widths grow as the size does, and fillText takes the last px off.
  fit(ctx: Canvas2D, text: string, maxW: number, size: number, min: number, font: string) {
    ctx.font = `bold ${MEASURE}px ${font}`;
    const over = size - (maxW / ctx.measureText(text).width) * MEASURE;
    ctx.font = `bold ${over > 0 ? size - Math.min(Math.ceil(over), Math.max(Math.ceil(size - min), 0)) : size}px ${font}`;
  },
  shade(ctx: Canvas2D, y0: number, y1: number, top: string, bottom: string) {
    const g = ctx.createLinearGradient(0, y0, 0, y1);
    g.addColorStop(0, top);
    g.addColorStop(1, bottom);
    ctx.fillStyle = g;
  },
};
type Own = { [K in keyof typeof OWN]: (typeof OWN)[K] extends (ctx: Canvas2D, ...args: infer A) => void ? (...args: A) => void : never };
// Sets the size, as many whole px below `size` as it takes for the text to be no wider than maxW (min at worst).
export const fit = (ctx: CanvasRenderingContext2D, ...args: Parameters<Own['fit']>) => (ctx as unknown as Own).fit(...args);
// Fills with a vertical gradient from now on.
export const shade = (ctx: CanvasRenderingContext2D, ...args: Parameters<Own['shade']>) => (ctx as unknown as Own).shade(...args);

export function* replay(ctx: Canvas2D, { notes }: Sheet): Generator<void> {
  const on = ctx as unknown as Record<string, unknown>;
  for (const [what, ...args] of notes) {
    if (what in OWN) (OWN as unknown as Record<string, (...a: unknown[]) => void>)[what](ctx, ...args);
    else if (typeof on[what] === 'function') (on[what] as (...a: unknown[]) => void).apply(ctx, args);
    else on[what] = args[0];
    if (what === 'fillText') yield;
  }
}
