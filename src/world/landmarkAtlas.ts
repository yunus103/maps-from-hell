import * as THREE from 'three';
import { joinLater, loadBitmap } from '../net/files';

// Signature-landmark atlas (tools/map/lm_lib.py, packed by tools/map/lm_atlas.py): logos, signage and lettering of
// the landmarks, sixteen square slots in a 4 x 4 grid, bound to the city meshes' M_lm material. Slot 0 is the
// Beşiktaş JK crest; it lives in its own file and is drawn over slot 0 here, so the crest can be swapped by
// replacing one image without touching the map files.
const PER_ROW = 4;

const image = (url: string) => loadBitmap(url).catch(() => null);

// The atlas also holds the landmarks' stone and carvings, so it cannot be its own glow map: `glow` (grey, same UVs) says
// how bright each part shines at night. A missing file means no glow. Both are empty until their files arrive.
export function loadLandmarkAtlas(base: string, anisotropy: number): { map: THREE.Texture; glow: THREE.Texture } {
  const canvas = document.createElement('canvas');
  const glowCanvas = document.createElement('canvas');
  canvas.width = canvas.height = glowCanvas.width = glowCanvas.height = 1;
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.flipY = false; // glTF UVs
  tex.anisotropy = anisotropy;
  const glow = new THREE.CanvasTexture(glowCanvas);
  glow.flipY = false;
  joinLater(Promise.all(['lm_atlas.webp', 'lm_crest.png', 'lm_glow.png'].map((f) => image(`${base}map/${f}`))).then(([atlas, crest, mask]) => {
    draw(canvas, glowCanvas, atlas, crest, mask);
    for (const t of [tex, glow]) {
      t.dispose(); // the canvas has another size now
      t.needsUpdate = true;
    }
  }), 'the landmark atlas');
  return { map: tex, glow };
}

type Img = HTMLImageElement | ImageBitmap | null;
function draw(canvas: HTMLCanvasElement, glowCanvas: HTMLCanvasElement, atlas: Img, crest: Img, mask: Img) {
  canvas.width = atlas?.width ?? 1;
  canvas.height = atlas?.height ?? 1;
  const ctx = canvas.getContext('2d')!;
  if (atlas) {
    ctx.drawImage(atlas, 0, 0);
    if (crest) {
      const s = atlas.width / PER_ROW;
      ctx.clearRect(0, 0, s, s);
      ctx.drawImage(crest, 0, 0, s, s);
    }
  }
  glowCanvas.width = mask?.width ?? 1;
  glowCanvas.height = mask?.height ?? 1;
  if (mask) glowCanvas.getContext('2d')!.drawImage(mask, 0, 0);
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
