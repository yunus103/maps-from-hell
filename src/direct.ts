import * as THREE from 'three';
import { QUALITY } from './quality';

// Low phones (QUALITY.direct): the scene is drawn straight to the canvas, with post.ts's tone mapping and grade at the
// end of every material's fragment shader and a shorter version of three's standard lighting. No float targets and no
// full-screen passes: on a tile GPU each of those writes the whole frame out to memory and reads it back.
//
// Only the game's own GL context gets this (setupDirect): its shader sources are finished in a gl.shaderSource hook,
// which also covers custom shaders and `toneMapped: false`. The garage has a renderer of its own and shares three's
// ShaderChunk, so the chunks patched here keep three's code unless DIRECT is defined, which only the hook does.

// The frame's values for every program, in one uniform buffer: three never binds one itself, so binding 0 (every
// block's default) stays ours. From dfProjection on they are three's own camera, fog and light uniforms: the same for
// every program, yet three compares and sends them at each of the ~30 program changes of a frame (shareUniforms).
const FRAME_BLOCK = /* glsl */ `
layout(std140) uniform DirectFrame {
  highp vec4 dfScreen; // 1 / drawing buffer size, usual brightness behind a blended surface
  highp vec4 dfGrade; // saturation, contrast, split tone, vignette
  highp vec4 dfFillPos; // light above the car: view space, 1 / range²
  highp vec4 dfFillColor; // black = off
  highp mat4 dfProjection;
  highp mat4 dfView;
  highp mat4 dfShadowMatrix;
  highp vec4 dfShadow; // intensity, bias, normal bias, radius
  highp vec2 dfShadowSize;
  highp vec3 dfEye;
  highp float dfFogNear;
  highp vec3 dfFogColor;
  highp float dfFogFar;
  highp vec3 dfAmbient; // no such light in the game: 0
  highp vec3 dfSunDir;
  highp vec3 dfSunColor;
  highp vec3 dfHemiDir;
  highp vec3 dfHemiSky;
  highp vec3 dfHemiGround;
};`;
const FRAME_FLOATS = 104;
const AT = { projection: 16, view: 32, shadowMatrix: 48, shadow: 64, shadowSize: 68, eye: 72, fogNear: 75, fogColor: 76, fogFar: 79, sunDir: 84, sunColor: 88, hemiDir: 92, hemiSky: 96, hemiGround: 100 };

// three's declaration → its uses → what they read instead. A material with lights has exactly the sun and the sky here.
const CAMERA_UNIFORMS: [string, RegExp, string][] = [
  ['uniform mat4 projectionMatrix;', /\bprojectionMatrix\b/g, 'dfProjection'],
  ['uniform vec3 cameraPosition;', /\bcameraPosition\b/g, 'dfEye'],
  ['uniform bool isOrthographic;', /\bisOrthographic\b/g, 'false'],
];
const SCENE_UNIFORMS: typeof CAMERA_UNIFORMS = [
  ['uniform vec3 fogColor;', /\bfogColor\b/g, 'dfFogColor'],
  ['uniform float fogNear;', /\bfogNear\b/g, 'dfFogNear'],
  ['uniform float fogFar;', /\bfogFar\b/g, 'dfFogFar'],
  ['uniform vec3 ambientLightColor;', /\bambientLightColor\b/g, 'dfAmbient'],
  ['uniform DirectionalLight directionalLights[ 1 ];', /\bdirectionalLights\[\s*0\s*\]/g, 'DirectionalLight( dfSunDir, dfSunColor )'],
  ['uniform HemisphereLight hemisphereLights[ 1 ];', /\bhemisphereLights\[\s*0\s*\]/g, 'HemisphereLight( dfHemiDir, dfHemiSky, dfHemiGround )'],
  ['uniform mat4 directionalShadowMatrix[ 1 ];', /\bdirectionalShadowMatrix\[\s*0\s*\]/g, 'dfShadowMatrix'],
  ['uniform DirectionalLightShadow directionalLightShadows[ 1 ];', /\bdirectionalLightShadows\[\s*0\s*\]/g,
    'DirectionalLightShadow( dfShadow.x, dfShadow.y, dfShadow.z, dfShadow.w, dfShadowSize )'],
];
const VIEW_UNIFORM = 'uniform mat4 viewMatrix;';

function shareUniforms(src: string): string {
  const type = /^#define SHADER_TYPE (\w+)/m.exec(src)?.[1];
  // The shadow pass has cameras of its own.
  if (!type || /^Mesh(Depth|Distance)Material$/.test(type) || !src.includes(VIEW_UNIFORM)) return src;
  src = src.replace(VIEW_UNIFORM, '//DF').replace(/\bviewMatrix\b/g, 'dfView');
  // A custom shader's fog or lights may be its own.
  for (const [declared, uses, shared] of type === 'ShaderMaterial' ? CAMERA_UNIFORMS : [...CAMERA_UNIFORMS, ...SCENE_UNIFORMS]) {
    if (!src.includes(declared)) continue;
    const without = src.replace(declared, '').replace(uses, shared);
    const name = /(\w+)(\[.*\])?;$/.exec(declared)![1];
    if (!new RegExp(`\\b${name}\\b`).test(without)) src = without; // else read in a way not foreseen here: stays three's
  }
  return src.replace('//DF', FRAME_BLOCK);
}

// post.ts's effect chain in one function, same constants: ACES (three's fit), saturation, contrast, split tone,
// vignette, sRGB. Contrast works on sRGB values there; CONTRAST is its effect on linear ones, fitted over the root
// (within 0.6/255 at the default setting), which saves two pow() per channel.
// The cap keeps mediump squares finite.
const GRADE = /* glsl */ `
mediump float directVignette() {
  highp vec2 p = gl_FragCoord.xy * dfScreen.xy - 0.5;
  return smoothstep(0.8, 0.35 * 0.799, length(p) * (dfGrade.w + 0.35));
}
mediump vec3 directGrade(highp vec3 hdr, mediump float vignette) {
  mediump vec3 c = min(max(hdr, vec3(0.0)), vec3(64.0));
  c = mat3(0.99532, 0.12667, 0.04733, 0.59097, 1.51390, 0.22305, 0.08038, 0.02610, 1.39628) * c;
  c = (c * (c + 0.0245786) - 0.000090537) / (c * (0.983729 * c + 0.4329510) + 0.238081);
  c = clamp(mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602) * c, 0.0, 1.0);
  c = min(c + (c - (c.r + c.g + c.b) * 0.3333333) * dfGrade.x, 1.0);
  mediump vec3 lit = step(0.0, c); // a channel the saturation takes below zero is black there (pow of a negative)
  mediump vec3 q = sqrt(max(c, 0.0));
  c += dfGrade.y * (((2.4909 * q - 1.0014) * q - 0.1079) * q - 0.0333);
  mediump float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c += mix(vec3(0.004, 0.003, 0.012), vec3(0.025, 0.008, -0.02), smoothstep(0.15, 0.75, l)) * dfGrade.z;
  c = max(c * vignette, 0.0) * lit;
  return mix(1.055 * pow(c, vec3(0.41666)) - 0.055, c * 12.92, vec3(lessThanEqual(c, vec3(0.0031308))));
}`;

// Blending now happens on graded colours. A blended surface turns what is behind it, D, into D * keep + S before the
// grade; the closest a blend stage gets to that afterwards is y * k + A, a straight line through the graded results
// for two backgrounds around the scene's usual brightness. gl.blendFunc* below is set to match.
const FINISH = /* glsl */ `
  {
    mediump float vignette = directVignette();
    #ifdef OPAQUE
      gl_FragColor.rgb = directGrade(gl_FragColor.rgb, vignette);
    #else
      highp vec3 over = gl_FragColor.rgb * gl_FragColor.a;
      #ifdef ADDS_LIGHT
        highp float keep = 1.0;
      #else
        highp float keep = 1.0 - gl_FragColor.a;
      #endif
      highp float dark = dfScreen.z * 0.5, bright = dfScreen.z * 2.0;
      mediump vec3 y1 = directGrade(vec3(dark), vignette), y2 = directGrade(vec3(bright), vignette);
      mediump vec3 r1 = directGrade(dark * keep + over, vignette), r2 = directGrade(bright * keep + over, vignette);
      // What a blend adds can't be negative: something dark and thin (skid marks, exhaust) is a plain multiply instead.
      mediump float k = min(dot(r2 - r1, vec3(1.0)) / dot(y2 - y1, vec3(1.0)), dot(r1 + r2, vec3(1.0)) / dot(y1 + y2, vec3(1.0)));
      k = clamp(k, 0.0, 1.0);
      gl_FragColor = vec4(0.5 * (r1 + r2 - k * (y1 + y2)), k);
    #endif
  }
`;

// Three's standard lighting for what the city is made of: dielectrics without an environment map. One specular lobe with
// a visibility term without square roots; the energy the lobe takes from the diffuse light is a fit of three's lookup
// texture (within 1 %), and the environment terms, which are zero here, are gone. Physical materials (the car's paint)
// keep three's code.
const FAST_BRDF = /* glsl */ `
void RE_Direct_Physical( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
#ifdef ULTRA_CITY
	reflectedLight.directDiffuse += irradiance * ( RECIPROCAL_PI * 0.98 ) * material.diffuseContribution;
#else
	vec3 halfDir = normalize( directLight.direction + geometryViewDir );
	float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
	float x = 1.0 - saturate( dot( geometryViewDir, halfDir ) );
	float x2 = x * x;
	float schlick = x2 * x2 * x;
	float alpha = pow2( material.roughness );
	float D = D_GGX( alpha, saturate( dot( geometryNormal, halfDir ) ) );
	float V = 0.5 / max( mix( 2.0 * dotNL * dotNV, dotNL + dotNV, alpha ), EPSILON );
	reflectedLight.directSpecular += irradiance * ( D * V * 1.03 ) * ( material.specularColorBlended * ( 1.0 - schlick ) + schlick );
	reflectedLight.directDiffuse += irradiance * ( RECIPROCAL_PI * 0.96 * ( 1.0 - schlick ) ) * material.diffuseContribution;
#endif
}
void RE_IndirectDiffuse_Physical( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
#ifdef ULTRA_CITY
	reflectedLight.indirectDiffuse += irradiance * ( RECIPROCAL_PI * 0.97 ) * material.diffuseContribution;
#else
	float u = 1.0 - saturate( dot( geometryNormal, geometryViewDir ) );
	float smooth1 = 1.0 - material.roughness;
	float kept = 0.952 + 0.03 * material.roughness - u * u * u * ( 0.065 + 0.97 * smooth1 * smooth1 * smooth1 );
	reflectedLight.indirectDiffuse += irradiance * ( RECIPROCAL_PI * kept ) * material.diffuseContribution;
#endif
}
#define RE_IndirectSpecular_Physical( a, b, c, d, e, f, g, h, i )
`;

// The soft light above the car at night (lighting.ts), as a point light of three's would light: in here it needs no
// second light setup, so no second set of programs, and by day it costs one test of a uniform.
const FILL_LIGHT = /* glsl */ `
#if defined( DIRECT ) && defined( RE_Direct )
	if ( dfFillColor.g > 0.0 ) {
		vec3 fillVector = dfFillPos.xyz - geometryPosition;
		float fillD2 = dot( fillVector, fillVector );
		float fillRange = fillD2 * dfFillPos.w;
		if ( fillRange < 1.0 ) {
			directLight.direction = fillVector * inversesqrt( fillD2 );
			directLight.color = dfFillColor.rgb * ( pow2( 1.0 - fillRange * fillRange ) / max( fillD2, 0.01 ) );
			directLight.visible = true;
			RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
		}
	}
#endif
`;

function patchChunks() {
  const c = THREE.ShaderChunk;
  const swap = (name: keyof typeof THREE.ShaderChunk, from: string, to: string) => {
    if (!c[name].includes(from)) console.warn(`direct: ${name} changed in three`);
    c[name] = c[name].replace(from, () => to);
  };
  const lit = c.lights_physical_pars_fragment;
  const [start, end] = [lit.indexOf('void RE_Direct_Physical('), lit.indexOf('#define RE_Direct\t')];
  c.lights_physical_pars_fragment = `${lit.slice(0, start)}#ifdef FAST_BRDF\n${FAST_BRDF}\n#else\n${lit.slice(start, end)}\n#endif\n${lit.slice(end)}`;
  swap('lights_fragment_begin', '#ifdef STANDARD', '#if defined( STANDARD ) && ! defined( FAST_BRDF )');
  // Hard shadows with one filtered read: a texel's staircase comes out soft without post's SMAA, at the cost of one tap.
  swap('shadowmap_pars_fragment', 'vec2 texelSize = vec2( 1.0 ) / shadowMapSize;', `#ifdef DIRECT
				shadow = texture( shadowMap, shadowCoord.xyz );
				#else
				vec2 texelSize = vec2( 1.0 ) / shadowMapSize;`);
  swap('shadowmap_pars_fragment', ') * 0.2;', ') * 0.2;\n\t\t\t\t#endif');
  swap('lights_fragment_begin', '#if ( NUM_RECT_AREA_LIGHTS > 0 )', `${FILL_LIGHT}\n#if ( NUM_RECT_AREA_LIGHTS > 0 )`);
  // Dark windows and lamps: no texture read by day.
  const emissive = c.emissivemap_fragment;
  c.emissivemap_fragment = `#if defined( DIRECT ) && defined( USE_EMISSIVEMAP )
	if ( emissive.r + emissive.g + emissive.b > 0.0 ) totalEmissiveRadiance *= texture2D( emissiveMap, vEmissiveMapUv ).rgb;
#else
${emissive}
#endif`;
}
if (QUALITY.direct) patchChunks();

// Put into a material's `defines` when it blends additively.
export const ADDS_LIGHT: Record<string, string> = QUALITY.direct ? { ADDS_LIGHT: '' } : {};

function finishFragment(src: string): string {
  if (!src.includes('pc_fragColor') || !src.includes('gl_FragColor = linearToOutputTexel')) return src; // depth passes
  const main = src.search(/void main\s*\(\s*\)/);
  const end = src.lastIndexOf('}');
  const defines = `#define DIRECT\n${/^#define PHYSICAL/m.test(src) ? '' : '#define FAST_BRDF\n'}`;
  const [version] = src.split('\n', 1);
  const block = src.includes(FRAME_BLOCK) ? '' : FRAME_BLOCK;
  return `${version}\n${defines}${src.slice(version.length + 1, main)}${block}\n${GRADE}\n${src.slice(main, end)}${FINISH}}`;
}

// Set by lighting.ts: the scene's lights, the one above the car, and the usual linear brightness of the street, where
// blended surfaces have to come out right.
export const directScene = { sun: null as THREE.DirectionalLight | null, hemi: null as THREE.HemisphereLight | null, fillAt: new THREE.Object3D(), fill: new THREE.Color(0), fillRange: 1, backdrop: 0.3 };

export function setupDirect(renderer: THREE.WebGLRenderer) {
  const gl = renderer.getContext() as WebGL2RenderingContext;
  // three then hands over linear colours, fog colour included, and leaves the sRGB step to the grade.
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.shadowMap.type = THREE.PCFShadowMap; // for its filtered compare; the five taps are down to one (patchChunks)

  const shaderSource = gl.shaderSource.bind(gl);
  gl.shaderSource = (shader, src) => shaderSource(shader, finishFragment(shareUniforms(src)));
  const blendFuncSeparate = gl.blendFuncSeparate.bind(gl);
  gl.blendFuncSeparate = (src, dst, srcA, dstA) =>
    src === gl.SRC_ALPHA ? blendFuncSeparate(gl.ONE, gl.SRC_ALPHA, gl.ZERO, gl.ONE) : blendFuncSeparate(src, dst, srcA, dstA);

  const data = new Float32Array(FRAME_FLOATS);
  let buffer: WebGLBuffer | null = null;
  const bind = () => {
    buffer = gl.createBuffer();
    gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, buffer);
    gl.bufferData(gl.UNIFORM_BUFFER, data.byteLength, gl.DYNAMIC_DRAW);
  };
  bind();
  renderer.domElement.addEventListener('webglcontextrestored', bind);
  const pos = new THREE.Vector3();
  const target = new THREE.Vector3();
  const color = new THREE.Color();

  function write(scene: THREE.Scene, camera: THREE.Camera) {
    const { sun, hemi, fillAt, fill, fillRange, backdrop } = directScene;
    const view = camera.matrixWorldInverse;
    data[0] = 1 / gl.drawingBufferWidth;
    data[1] = 1 / gl.drawingBufferHeight;
    data[2] = backdrop;
    fillAt.updateWorldMatrix(true, false);
    pos.setFromMatrixPosition(fillAt.matrixWorld).applyMatrix4(view).toArray(data, 8);
    data[11] = 1 / fillRange ** 2;
    fill.toArray(data, 12);
    camera.projectionMatrix.toArray(data, AT.projection);
    view.toArray(data, AT.view);
    pos.setFromMatrixPosition(camera.matrixWorld).toArray(data, AT.eye);
    if (scene.fog instanceof THREE.Fog) {
      scene.fog.color.toArray(data, AT.fogColor);
      data[AT.fogNear] = scene.fog.near;
      data[AT.fogFar] = scene.fog.far;
    }
    if (sun) {
      const { matrix, intensity, bias, normalBias, radius, mapSize } = sun.shadow;
      matrix.toArray(data, AT.shadowMatrix);
      data.set([intensity, bias, normalBias, radius], AT.shadow);
      mapSize.toArray(data, AT.shadowSize);
      pos.setFromMatrixPosition(sun.matrixWorld).sub(target.setFromMatrixPosition(sun.target.matrixWorld)).transformDirection(view).toArray(data, AT.sunDir);
      color.copy(sun.color).multiplyScalar(sun.intensity).toArray(data, AT.sunColor);
    }
    if (hemi) {
      pos.setFromMatrixPosition(hemi.matrixWorld).transformDirection(view).toArray(data, AT.hemiDir);
      color.copy(hemi.color).multiplyScalar(hemi.intensity).toArray(data, AT.hemiSky);
      color.copy(hemi.groundColor).multiplyScalar(hemi.intensity).toArray(data, AT.hemiGround);
    }
    gl.bindBuffer(gl.UNIFORM_BUFFER, buffer);
    gl.bufferSubData(gl.UNIFORM_BUFFER, 0, data);
  }

  // Filled in the one place between the scene's matrices and its draws that three lets us in: after the shadow pass,
  // which may still move the sun's box (shadowCache.ts, whose own hook this has to go around).
  let outer: THREE.WebGLShadowMap['render'] | null = null;
  function hook() {
    const sm = renderer.shadowMap;
    if (sm.render === outer) return;
    const render = sm.render;
    const mine: typeof render = (lights, scene, camera) => {
      render.call(sm, lights, scene, camera);
      if (mine === outer) write(scene, camera);
    };
    sm.render = outer = mine;
  }
  hook();

  return {
    setGrade(saturation: number, contrast: number, splitTone: number, vignette: number) {
      data.set([saturation > 0 ? 1 / (1.001 - saturation) - 1 : saturation, contrast > 0 ? contrast / (1 - contrast) : contrast, splitTone, vignette], 4);
    },
    /** Before every render: others hook the shadow pass too, and a restored context has a new one. */
    frame: hook,
  };
}
