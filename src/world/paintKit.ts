import * as THREE from 'three';
import { textureSoon } from '../bootAssets';
import { lightHooks } from '../lighting';
import { QUALITY, ULTRA } from '../quality';

// The painted kit (public/map/kit3.glb, tools/map/kit3): the city's houses in the style bible's look. Three atlas
// materials plus the shops' own atlas; cityMap.ts batches them like the other kit classes.
//
// Vertex alpha holds one of two things: below THIN_MAX a thin part's width (cityMap.ts thinParts), from PAINT_MIN up the
// share of the building's wall paint, which the batch colour carries: colour = vertex + share * (paint - 1).
// An instance without paint has a white batch colour, which leaves the vertex colour as it is.
export type PaintCls = 'p' | 'pleaf' | 'pglass' | 'pshop';

const PAINT_MIN = 0.55;
const THIN_MAX = 0.45;
const GLASS_GLOW = 0.95; // × lighting glow (night = 3)
// Painted light: golden sun, and a luminous violet shade (the corners are already dark from the light bake).
export const SUN: Record<PaintCls, string> = { p: '1.24, 1.1, .86', pleaf: '1.12, 1.07, .84', pglass: '1., 1., 1.', pshop: '1., 1., 1.' };
export const SHADE = '1.56, 1.46, 1.56';
// Shaded walls keep their colour instead of greying under the blue sky light.
const VIVID = '\nreflectedLight.indirectDiffuse = max(mix(vec3(dot(reflectedLight.indirectDiffuse, vec3(.3, .59, .11))), reflectedLight.indirectDiffuse, 1.22), 0.0);';

// Puts the painted light on a material: sun and shade are GLSL vec3 factors. Everything that stands next to the painted
// houses gets it, or it would look lit by another sun.
export function paintedLight(m: THREE.Material, sun: string, shade: string, vivid = false) {
  // Match matte surfaces only. Glass, shop windows and vehicles keep highlights.
  const matte = ULTRA && m instanceof THREE.MeshStandardMaterial && m.roughness >= 0.8 && m.side === THREE.FrontSide;
  const prev = m.onBeforeCompile.bind(m);
  m.onBeforeCompile = (sh, renderer) => {
    prev(sh, renderer);
    if (matte) sh.fragmentShader = '#define ULTRA_CITY\n' + sh.fragmentShader;
    // lighting.ts skips lights behind the surface, unless the material wraps its light round (cityMap.ts leaves).
    if (!sh.fragmentShader.includes('directDiffuse += saturate(')) sh.fragmentShader = `#define ONE_SIDED_LIGHT\n${sh.fragmentShader}`;
    sh.fragmentShader = sh.fragmentShader.replace('#include <lights_fragment_end>',
      `#include <lights_fragment_end>\nreflectedLight.directDiffuse *= ${sun};\nreflectedLight.indirectDiffuse *= ${shade};${vivid ? VIVID : ''}`);
  };
  const key = m.customProgramCacheKey.bind(m);
  m.customProgramCacheKey = () => `${key()}|painted${matte ? '-matte' : ''}`;
}

export function paintMaterials(base: string): Record<PaintCls, THREE.MeshStandardMaterial> {
  const tex = (file: string) => {
    const t = textureSoon(base + file, file.includes('glow') ? '#000' : '#d8c8b4');
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = QUALITY.anisotropy;
    return t;
  };
  const [atlas, glow, shop, shopGlow] = ['map/pilot/atlas.webp', 'map/pilot/atlas_glow.webp', 'map/kit3_shop.webp', 'map/kit3_shop_glow.webp'].map(tex);
  const night = { emissive: 0xffd6a0, emissiveIntensity: 0 };
  const mats: Record<PaintCls, THREE.MeshStandardMaterial> = {
    // Houses are open at the back: both sides cast, or the sun shines through them.
    p: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, roughness: 0.9, shadowSide: THREE.DoubleSide }),
    pleaf: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, roughness: 0.85, alphaTest: 0.5, side: THREE.DoubleSide }),
    pglass: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, roughness: 0.55, emissiveMap: glow, ...night }),
    pshop: new THREE.MeshStandardMaterial({ map: shop, vertexColors: true, roughness: 0.6, emissiveMap: shopGlow, ...night }),
  };
  for (const [key, m] of Object.entries(mats)) {
    m.customProgramCacheKey = () => `paint-${key}`; // the patch below differs only in captured values
    m.onBeforeCompile = (sh) => {
      sh.vertexShader = sh.vertexShader.replace('#include <color_vertex>', `#include <color_vertex>
        #ifdef USE_COLOR_ALPHA // an empty batch has no colours yet
        vColor.rgb = max(color.rgb + max(color.a - ${PAINT_MIN}, 0.0) / ${(1 - PAINT_MIN).toFixed(2)} * (getBatchingColor(getIndirectIndex(gl_DrawID)).rgb - 1.0), 0.0);
        #endif`);
      sh.fragmentShader = sh.fragmentShader
        // Leaf cards carry the normal of their crown: the same light on both sides.
        .replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', '1.0'));
    };
    paintedLight(m, `vec3(${SUN[key as PaintCls]})`, `vec3(${SHADE})`, key === 'p');
  }
  lightHooks.push((p) => (mats.pglass.emissiveIntensity = mats.pshop.emissiveIntensity = GLASS_GLOW * p.glow));
  return mats;
}

// GLSL: a thin part's width share (1 = ordinary surface) from the vertex alpha.
export const PAINT_THIN = `(color.a < 0.5 ? color.a / ${THIN_MAX.toFixed(2)} : 1.0)`;
