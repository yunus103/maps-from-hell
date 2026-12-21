import * as THREE from 'three';

// Signature-landmark atlas (tools/map/lm_lib.py, packed by tools/map/lm_atlas.py): logos, signage and lettering of
// the landmarks, sixteen square slots in a 4 x 4 grid, bound to the city meshes' M_lm material. Slot 0 is the
// Beşiktaş JK crest; it lives in its own file and is drawn over slot 0 here, so the crest can be swapped by
// replacing one image without touching the map files.
const PER_ROW = 4;

function image(url: string) {
  return new Promise<HTMLImageElement | null>((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

export async function loadLandmarkAtlas(base: string, anisotropy: number): Promise<THREE.Texture> {
  const [atlas, crest] = await Promise.all([image(`${base}map/lm_atlas.webp`), image(`${base}map/lm_crest.png`)]);
  const canvas = document.createElement('canvas');
  canvas.width = atlas?.naturalWidth ?? 1;
  canvas.height = atlas?.naturalHeight ?? 1;
  const ctx = canvas.getContext('2d')!;
  if (atlas) {
    ctx.drawImage(atlas, 0, 0);
    if (crest) {
      const s = atlas.naturalWidth / PER_ROW;
      ctx.clearRect(0, 0, s, s);
      ctx.drawImage(crest, 0, 0, s, s);
    }
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.flipY = false; // glTF UVs
  tex.anisotropy = anisotropy;
  return tex;
}
