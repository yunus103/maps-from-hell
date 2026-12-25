import * as THREE from 'three';
import { fill, mapPicture, type Picture } from '../bootAssets';
import { freeImage, joinLater, loadBitmap } from '../net/files';
import { MOBILE, QUALITY } from '../quality';
import { SHADE, paintedLight } from './paintKit';
import { LAYERS, LAYER_CODE } from './tiles/groundSplit';

// The painted ground: cobbles, brick pavement, stone slabs and kerb stones in the style bible's look. The tiles' ground
// meshes still carry atlas UVs (cells of the kit palette); cityMap.ts hands their triangles over at load, and they get
// world-true repeating UVs here. One texture array and one draw batch for all of it. Asphalt, paint, drains and manhole
// covers stay in the kit atlas.

// Sun and shade per layer (paintKit.ts has the walls').
const SUN = ['1.42, 1.12, .7', '1.14, 1.03, .88', '1.2, 1.07, .86', '1.24, 1.1, .86'];
const SHADES = ['1.3, 1.36, 1.72', SHADE, SHADE, SHADE];

// The layers' pixels, or one of their average colours each while the file isn't there.
const FLAT = [0x8d8479, 0xa5695a, 0xb5aa99, 0xb9b2a6];
async function pixels(url: string): Promise<Picture> {
  const img = await loadBitmap(url);
  const size = MOBILE ? img.width / 2 : img.width;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size * LAYERS;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  const data = new Uint8Array(ctx.getImageData(0, 0, canvas.width, canvas.height).data.buffer);
  for (const used of [img, canvas]) freeImage(used);
  return { image: { data, width: size, height: size, depth: LAYERS } };
}

export function groundMaterial(base: string): THREE.MeshStandardMaterial {
  const tex = new THREE.DataArrayTexture(new Uint8Array(FLAT.flatMap((c) => [c >> 16, (c >> 8) & 255, c & 255, 255])), 1, 1, LAYERS);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = true;
  tex.anisotropy = QUALITY.anisotropy;
  tex.needsUpdate = true;
  const url = `${base}map/ground_layers.webp`;
  joinLater(fill(tex, () => mapPicture(url, () => pixels(url))), 'the ground textures');

  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.93 });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.ground = { value: tex };
    // Only tileParts() emits ground. Those vertices are already in world space
    // (cityMap.bespoke inserts them with IDENTITY). Keep the per-tile fade but
    // skip the four matrix texel reads and normal transform on Low phones.
    if (QUALITY.direct) sh.vertexShader = sh.vertexShader.replace('#include <batching_vertex>',
      '#ifdef USE_BATCHING\nmat4 batchingMatrix = mat4(1.0);\n#endif');
    sh.vertexShader = sh.vertexShader
      .replace('#include <uv_pars_vertex>', '#include <uv_pars_vertex>\nvarying vec2 vGround;\nflat varying int vLayer;')
      .replace('#include <uv_vertex>', `#include <uv_vertex>
        vGround = uv;
        #ifdef USE_COLOR_ALPHA // an empty batch has no colours yet
        vLayer = int(color.a * ${LAYER_CODE.toFixed(1)});
        #else
        vLayer = 0;
        #endif`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <uv_pars_fragment>', `#include <uv_pars_fragment>
        uniform sampler2DArray ground;
        varying vec2 vGround;
        flat varying int vLayer;
        const vec3 GROUND_SUN[${LAYERS}] = vec3[${LAYERS}](${SUN.map((c) => `vec3(${c})`).join(', ')});
        const vec3 GROUND_SHADE[${LAYERS}] = vec3[${LAYERS}](${SHADES.map((c) => `vec3(${c})`).join(', ')});`)
      .replace('#include <map_fragment>', 'diffuseColor.rgb *= texture(ground, vec3(vGround, float(vLayer))).rgb;');
  };
  m.customProgramCacheKey = () => 'city-ground';
  paintedLight(m, 'GROUND_SUN[vLayer]', 'GROUND_SHADE[vLayer]');
  return m;
}
