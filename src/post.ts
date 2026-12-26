import * as THREE from 'three';
import {
  BlendFunction,
  BloomEffect,
  BrightnessContrastEffect,
  Effect,
  EffectComposer,
  EffectPass,
  HueSaturationEffect,
  RenderPass,
  SMAAEffect,
  SMAAPreset,
  ToneMappingEffect,
  ToneMappingMode,
  VignetteEffect,
} from 'postprocessing';
import { N8AOPostPass } from 'n8ao';
import { setupDirect } from './direct';
import { MOBILE, QUALITY } from './quality';

export const postParams = {
  enabled: true,
  aoIntensity: 2.25,
  aoRadius: 2.5, // metres
  bloomIntensity: 0.4,
  bloomThreshold: 0.9, // only near-white highlights bloom
  saturation: 0.01, // -1..1
  contrast: 0.018,
  vignette: 0.17,
  splitTone: 0.7, // 0..1: warm highlights, cool shadows
};

// Without AO (mobile, non-High tiers, or adaptive quality dropping it) the frame loses N8AO's contact darkening and
// reads flat next to desktop High. A small push on the grade the effect pass already runs makes up for it at no cost.
const NO_AO_SATURATION = 0.015;
const NO_AO_CONTRAST = 0.012;

// Warm/cool split grade after tone mapping: a nudge, merged into the same pass as the other effects.
class SplitToneEffect extends Effect {
  constructor() {
    super(
      'SplitTone',
      /* glsl */ `
      uniform float amount;
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        float l = dot(inputColor.rgb, vec3(0.2126, 0.7152, 0.0722));
        vec3 tint = mix(vec3(0.004, 0.003, 0.012), vec3(0.025, 0.008, -0.02), smoothstep(0.15, 0.75, l));
        outputColor = vec4(inputColor.rgb + tint * amount, inputColor.a);
      }`,
      { uniforms: new Map([['amount', new THREE.Uniform(1)]]) },
    );
  }
}

// One NaN or Inf pixel in the half-float scene buffer (a shader blowing past 65504 turns into Inf on NVIDIA) is spread
// by the bloom's mip chain over the whole frame (its filter weights turn Inf into NaN), and tone mapping turns NaN
// into black: the full 3D view went black for as long as the pixel stayed in view. So both readers of the scene
// buffer, the bloom's luminance pass and the effect chain, first zero NaN and cap the rest at HDR_MAX. Normal frames
// stay far below it (scene maxima ~3, night lenses and glints well under 100), so they are unchanged.
// max/min, not isnan(): they return the non-NaN operand (D3D11 rule, also what NVIDIA, AMD and Metal do), so NaN -> 0
// and Inf -> HDR_MAX. isnan() on the mediump input misfired on the AMD iGPU (ANGLE) and zeroed valid pixels.
// The same spot also undoes the R11F_G11F_B10F buffers' rounding bias (see createPost): r11Gain per channel.
const HDR_MAX = '256.0';
// Measured on the 780M (mean RGBA16F / R11F ratio over two day frames): one write, and two with AO on.
const R11_GAIN_ONCE = new THREE.Vector3(1.007, 1.007, 1.013);
const R11_GAIN_TWICE = new THREE.Vector3(1.0113, 1.011, 1.0196);
const SANITIZE = `min(max(c * r11Gain, vec3(0.0)), vec3(${HDR_MAX}))`;

class SanitizeEffect extends Effect {
  constructor(gain: THREE.Uniform<THREE.Vector3>) {
    // SRC: the default NORMAL blend mixes with the unsanitized input, and NaN * 0 is still NaN.
    super('Sanitize', /* glsl */ `
      uniform vec3 r11Gain;
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        vec3 c = inputColor.rgb;
        outputColor = vec4(${SANITIZE}, inputColor.a);
      }`, { blendFunction: BlendFunction.SRC, uniforms: new Map([['r11Gain', gain]]) });
  }
}

function sanitizeBloomInput(bloom: BloomEffect, gain: THREE.Uniform<THREE.Vector3>) {
  const m = bloom.luminanceMaterial;
  const read = 'vec4 texel=texture2D(inputBuffer,vUv);';
  m.fragmentShader = `uniform vec3 r11Gain;
${m.fragmentShader.replace(read, `${read}{vec3 c=texel.rgb;texel.rgb=${SANITIZE};}`)}`;
  m.uniforms.r11Gain = gain;
  m.needsUpdate = true;
}

// n8ao 2.0.1 composites into a full-res target of its own and then copies that into the composer's buffer: a
// full-res float read and write that only moves pixels. Composite straight into the composer's buffer instead
// (bit-identical output). The pass is never the last one, so its copy to the screen is never needed.
type AoInternals = { outputTargetInternal: THREE.WebGLRenderTarget; copyQuad: { render(renderer: THREE.WebGLRenderer): void } };
function compositeInPlace(ao: N8AOPostPass) {
  const pass = ao as unknown as AoInternals;
  pass.outputTargetInternal.dispose();
  pass.copyQuad.render = () => {};
  const render = ao.render.bind(ao);
  ao.render = (renderer, inputBuffer, outputBuffer, deltaTime, stencilTest) => {
    pass.outputTargetInternal = outputBuffer!;
    render(renderer, inputBuffer, outputBuffer, deltaTime, stencilTest);
  };
}

// The dev view without post (lil-gui toggle): scene, tone mapping, sRGB, nothing else. It renders through a target
// because the canvas has no depth buffer (the post chain never depth-tests on it); built on first use.
function createPlain(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera) {
  const plain = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType });
  plain.addPass(new RenderPass(scene, camera));
  plain.addPass(new EffectPass(camera, new ToneMappingEffect({ mode: ToneMappingMode.ACES_FILMIC })));
  return plain;
}

type Post = {
  composer: EffectComposer; // ?perf per-pass GPU timing
  apply(): void;
  render(dt: number): void;
  setSize(w: number, h: number): void;
  setAo(on: boolean): void;
  setMsaa(samples: number): void;
};

// Low phones: no passes, the grade is part of every material (direct.ts).
function createDirect(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera): Post {
  const direct = setupDirect(renderer);
  const pass = {
    name: 'Scene',
    render() {
      direct.frame();
      renderer.setRenderTarget(null);
      renderer.render(scene, camera);
    },
  };
  const composer = { passes: [pass], render: () => pass.render() } as unknown as EffectComposer;
  function apply() {
    const p = postParams;
    const on = p.enabled ? 1 : 0;
    direct.setGrade((p.saturation + NO_AO_SATURATION) * on, (p.contrast + NO_AO_CONTRAST) * on, p.splitTone * on, p.vignette);
  }
  apply();
  return { composer, apply, render: () => composer.render(), setSize() {}, setAo() {}, setMsaa() {} };
}

export function createPost(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera): Post {
  if (QUALITY.direct) return createDirect(renderer, scene, camera);
  // MSAA on the scene render: SMAA alone can't hold thin wires, railings and the roof rack together.
  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, multisampling: QUALITY.msaa });
  // Only the scene render needs MSAA. The composer gives its second ping-pong buffer the same samples, so AO's full-res
  // output went into a multisampled target and was resolved (colour and depth) every frame: ~1 ms at 2560x1600.
  const singleSampleOutput = () => {
    if (composer.outputBuffer.samples === 0) return;
    composer.outputBuffer.samples = 0;
    composer.outputBuffer.dispose();
  };
  singleSampleOutput();
  // Both scene buffers as R11F_G11F_B10F: a quarter of RGBA16F's bytes per MSAA sample and half per pixel read, still
  // float (HDR up to 65k, so bloom keeps its highlights); alpha is never used (opaque canvas). HalfFloat stays the
  // type, so the passes' own targets (bloom mips, AO) keep RGBA16F. D3D11 truncates on the way in (red/green ~-0.7 %,
  // blue ~-1.3 % per write: a slight warm, dark shift), so the readers scale it back; with AO on the colour is written
  // twice (scene, then AO's composite). Same-frame A/B then differs by rounding and SMAA edge picks only, with no
  // banding in the sky gradient; ~2.5 ms less GPU on the 780M at 1440p.
  const r11 = renderer.extensions.has('EXT_color_buffer_float');
  if (r11) {
    for (const t of [composer.inputBuffer.texture, composer.outputBuffer.texture]) {
      t.format = THREE.RGBFormat;
      t.internalFormat = 'R11F_G11F_B10F';
    }
  }
  const gain = new THREE.Uniform(new THREE.Vector3(1, 1, 1));
  const setGain = (aoOn: boolean) => {
    if (r11) gain.value.copy(aoOn ? R11_GAIN_TWICE : R11_GAIN_ONCE);
  };
  // Mobile: even half-res AO was ~1/3 of the GPU frame at phone resolution; the sun shadows keep enough depth.
  const ao = QUALITY.ao ? new N8AOPostPass(scene, camera, window.innerWidth, window.innerHeight) : null;
  if (ao) {
    // Half resolution: ~4x cheaper, the soft AO hides the difference.
    ao.configuration.halfRes = true;
    ao.configuration.depthAwareUpsampling = true;
    ao.setQualityMode('Medium');
    // Auto-detect turns this on for the lamp-glow sprites, which costs two extra full scene renders per frame
    // (and block.ts's facade-tile hook re-shows facades inside them). The sprites don't need AO handling.
    ao.autoDetectTransparency = false;
    compositeInPlace(ao);
  }

  setGain(!!ao);
  composer.inputBuffer.resolveDepthBuffer = !!ao; // see setAo

  // Low phones skip bloom: its mip chain is several extra passes at phone resolution.
  const bloom = QUALITY.bloom ? new BloomEffect({ mipmapBlur: true }) : null;
  if (bloom) sanitizeBloomInput(bloom, gain);
  const saturation = new HueSaturationEffect();
  const contrast = new BrightnessContrastEffect();
  const vignette = new VignetteEffect({ offset: 0.35 });
  const splitTone = new SplitToneEffect();
  const renderPass = new RenderPass(scene, camera);
  composer.addPass(renderPass);
  if (ao) composer.addPass(ao);
  composer.addPass(
    new EffectPass(
      camera,
      new SanitizeEffect(gain),
      ...(bloom ? [bloom] : []),
      // ACES keeps the black level and saturation; AgX lifted the darks into a grey haze.
      new ToneMappingEffect({ mode: ToneMappingMode.ACES_FILMIC }),
      saturation,
      contrast,
      splitTone,
      vignette,
      // MEDIUM, not HIGH: on top of MSAA the two differ by ~0.05/255 on average, invisible in 1:1 crops of wires,
      // railings and the roof rack; HIGH's longer edge searches cost ~0.4 ms more on an iGPU at 1440p.
      new SMAAEffect({ preset: MOBILE ? SMAAPreset.LOW : SMAAPreset.MEDIUM }),
    ),
  );
  // The composer copies the scene depth into a texture of its own every frame (against feedback loops) and hands that
  // to the passes. AO is the only reader (SMAA declares depth but only samples it for predication, which is off), and
  // it only writes to other targets, so it reads the scene buffer's depth texture directly and the copy goes:
  // bit-identical, ~0.5-1 ms GPU on an iGPU at 1440p.
  ao?.setDepthTexture(composer.inputBuffer.depthTexture!);
  renderPass.needsDepthBlit = false;

  function apply() {
    const p = postParams;
    if (ao) {
      ao.configuration.intensity = p.aoIntensity;
      ao.configuration.aoRadius = p.aoRadius;
      ao.configuration.distanceFalloff = p.aoRadius * 0.4;
    }
    if (bloom) {
      bloom.intensity = p.bloomIntensity;
      bloom.luminanceMaterial.threshold = p.bloomThreshold;
    }
    const noAo = !ao?.enabled;
    saturation.saturation = p.saturation + (noAo ? NO_AO_SATURATION : 0);
    contrast.contrast = p.contrast + (noAo ? NO_AO_CONTRAST : 0);
    vignette.darkness = p.vignette;
    splitTone.uniforms.get('amount')!.value = p.splitTone;
  }

  apply();
  let plain: EffectComposer | null = null;
  return {
    composer,
    apply,
    render(dt: number) {
      if (postParams.enabled) composer.render(dt);
      else (plain ??= createPlain(renderer, scene, camera)).render(dt);
    },
    setSize(w: number, h: number) {
      composer.setSize(w, h);
      plain?.setSize(w, h);
    },
    // Adaptive quality: switching AO off skips the pass, no reallocation. Nothing else reads the scene depth, so its
    // MSAA resolve stops too (~1-2 ms GPU on an iGPU at 1440p); the stale texture stays bound, unsampled.
    setAo(on: boolean) {
      if (!ao || ao.enabled === on) return;
      ao.enabled = on;
      setGain(on);
      apply();
      composer.inputBuffer.resolveDepthBuffer = on;
    },
    // Reallocates the two scene buffers on the next frame (cheaper than a resize, which also redoes AO and bloom).
    setMsaa(samples: number) {
      composer.multisampling = samples;
      singleSampleOutput();
    },
  };
}
