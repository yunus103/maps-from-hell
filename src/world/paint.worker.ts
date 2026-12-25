import { replay, type Sheet } from './signPaint';

self.onmessage = async ({ data }: MessageEvent<Sheet>) => {
  const canvas = new OffscreenCanvas(data.w, data.h);
  for (const _ of replay(canvas.getContext('2d', { willReadFrequently: true })!, data));
  // Upside down, as a canvas is uploaded: a bitmap can't be flipped on the way any more.
  const bitmap = await createImageBitmap(canvas, { imageOrientation: 'flipY' });
  (self as unknown as { postMessage(m: ImageBitmap, t: Transferable[]): void }).postMessage(bitmap, [bitmap]);
};
