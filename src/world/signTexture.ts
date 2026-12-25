import * as THREE from 'three';
import { fill, type Picture } from '../bootAssets';
import { SAFARI } from '../net/files';
import { replay, type Sheet } from './signPaint';
import { later, pause, titled } from './tiles/pause';

const PATIENCE_MS = 6000; // for the worker, then the page paints it itself

function byWorker(sheet: Sheet): Promise<ImageBitmap | null> {
  if (SAFARI || typeof OffscreenCanvas === 'undefined') return Promise.resolve(null);
  return new Promise<ImageBitmap | null>((resolve) => {
    const worker = new Worker(new URL('./paint.worker.ts', import.meta.url), { type: 'module' });
    const end = (bitmap: ImageBitmap | null) => {
      clearTimeout(timer);
      worker.terminate();
      resolve(bitmap);
    };
    const timer = setTimeout(end, PATIENCE_MS, null);
    worker.onerror = (e) => {
      e.preventDefault();
      end(null);
    };
    worker.onmessage = (e: MessageEvent<ImageBitmap>) => end(e.data);
    worker.postMessage(sheet);
  }).catch(() => null);
}

// The sheet's texture, painted once the title is up.
export function signTexture(sheet: Sheet, anisotropy: number): THREE.Texture {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const tex = new THREE.Texture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = anisotropy;
  tex.needsUpdate = true;
  let job: Promise<ImageBitmap | null> | null = titled.then(() => byWorker(sheet));
  later(() => fill(tex, async () => {
    const bitmap = await (job ?? byWorker(sheet));
    job = null; // painted once more after a lost context
    return bitmap ? { image: bitmap, flipY: false } : paint(sheet);
  }));
  return tex;
}

async function paint(sheet: Sheet): Promise<Picture> {
  const canvas = document.createElement('canvas');
  canvas.width = sheet.w;
  canvas.height = sheet.h;
  // Painted in memory: Chrome's GPU process took 250 MB more for the two sheets when it did it.
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  for (const _ of replay(ctx, sheet)) await pause();
  return { image: canvas };
}
