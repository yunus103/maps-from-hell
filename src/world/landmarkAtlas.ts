import * as THREE from 'three';
import { fill, mapPicture, textureSoon, type Picture } from '../bootAssets';
import { freeImage, joinLater, loadBitmap } from '../net/files';

// Signature-landmark atlas (tools/map/lm_lib.py, packed by tools/map/lm_atlas.py): logos, signage and lettering of
// the landmarks, sixteen square slots in a 4 x 4 grid, bound to the city meshes' M_lm material. Slot 0 is the
// Beşiktaş JK crest; it lives in its own file and is drawn over slot 0 here, so the crest can be swapped by
// replacing one image without touching the map files. (The copy packed for phones has the crest in it: rerun
// tools/map/pack_astc.py.)
const PER_ROW = 4;

// The atlas also holds the landmarks' stone and carvings, so it cannot be its own glow map: `glow` (grey, same UVs) says
// how bright each part shines at night. A missing file means no glow. Both are empty until their files arrive.
export function loadLandmarkAtlas(base: string, anisotropy: number): { map: THREE.Texture; glow: THREE.Texture } {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.flipY = false; // glTF UVs
  tex.anisotropy = anisotropy;
  const url = `${base}map/lm_atlas.webp`;
  joinLater(fill(tex, () => mapPicture(url, () => draw(url, `${base}map/lm_crest.png`))), 'the landmark atlas');
  return { map: tex, glow: textureSoon(`${base}map/lm_glow.png`, '#000') };
}

async function draw(atlasUrl: string, crestUrl: string): Promise<Picture> {
  const [atlas, crest] = await Promise.all([loadBitmap(atlasUrl), loadBitmap(crestUrl).catch(() => null)]);
  const canvas = document.createElement('canvas');
  canvas.width = atlas.width;
  canvas.height = atlas.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!; // in memory: the GPU would hold a second copy
  ctx.drawImage(atlas, 0, 0);
  if (crest) {
    const s = atlas.width / PER_ROW;
    ctx.clearRect(0, 0, s, s);
    ctx.drawImage(crest, 0, 0, s, s);
  }
  for (const img of [atlas, crest]) freeImage(img);
  return { image: canvas };
}

// Night glow in the atlas's own colours: glow mask x map.
export function landmarkMaterial(lm: { map: THREE.Texture; glow: THREE.Texture }) {
  const m = new THREE.MeshStandardMaterial({
    map: lm.map, emissiveMap: lm.glow, emissive: 0xffffff, emissiveIntensity: 0, vertexColors: true, roughness: 0.75, alphaTest: 0.5,
  });
  m.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <emissivemap_fragment>',
      '#include <emissivemap_fragment>\ntotalEmissiveRadiance *= sampledDiffuseColor.rgb;',
    );
  };
  m.customProgramCacheKey = () => 'city-lm';
  return m;
}
