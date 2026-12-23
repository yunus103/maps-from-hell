import * as THREE from 'three';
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
  const tex = new THREE.Texture<HTMLCanvasElement | ImageBitmap>(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = anisotropy;
  tex.needsUpdate = true;
  const job = titled.then(() => byWorker(sheet));
  later(async () => {
    const bitmap = await job;
    if (bitmap) {
      tex.image = bitmap;
      tex.flipY = false;
    } else {
      canvas.width = sheet.w;
      canvas.height = sheet.h;
      for (const _ of replay(canvas.getContext('2d')!, sheet)) await pause();
    }
    tex.dispose(); // it has another size now
    tex.needsUpdate = true;
  });
  return tex;
}
