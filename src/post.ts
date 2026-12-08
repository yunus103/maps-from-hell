import * as THREE from 'three';
import {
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
import { MOBILE, QUALITY } from './quality';

export const postParams = {
  enabled: true,
  aoIntensity: 3,
  aoRadius: 2.5, // metres
  bloomIntensity: 0.4,
  bloomThreshold: 0.9, // only near-white highlights bloom
  saturation: 0.1, // -1..1
  contrast: 0.1,
  vignette: 0.3,
  splitTone: 1, // 0..1: warm highlights, cool shadows
};

// Warm/cool split grade after tone mapping: a nudge, merged into the same pass as the other effects.
class SplitToneEffect extends Effect {
  constructor() {
    super(
      'SplitTone',
      /* glsl */ `
      uniform float amount;
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        float l = dot(inputColor.rgb, vec3(0.2126, 0.7152, 0.0722));
        vec3 tint = mix(vec3(-0.006, 0.0, 0.016), vec3(0.025, 0.008, -0.02), smoothstep(0.15, 0.75, l));
        outputColor = vec4(inputColor.rgb + tint * amount, inputColor.a);
      }`,
      { uniforms: new Map([['amount', new THREE.Uniform(1)]]) },
    );
  }
}

export function createPost(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.PerspectiveCamera) {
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
  }

  const bloom = new BloomEffect({ mipmapBlur: true });
  const saturation = new HueSaturationEffect();
  const contrast = new BrightnessContrastEffect();
  const vignette = new VignetteEffect({ offset: 0.35 });
  const splitTone = new SplitToneEffect();
  composer.addPass(new RenderPass(scene, camera));
  if (ao) composer.addPass(ao);
  composer.addPass(
    new EffectPass(
      camera,
      bloom,
      // ACES keeps the black level and saturation; AgX lifted the darks into a grey haze.
      new ToneMappingEffect({ mode: ToneMappingMode.ACES_FILMIC }),
      saturation,
      contrast,
      splitTone,
      vignette,
      new SMAAEffect({ preset: MOBILE ? SMAAPreset.LOW : SMAAPreset.HIGH }),
    ),
  );

  function apply() {
    const p = postParams;
    if (ao) {
      ao.configuration.intensity = p.aoIntensity;
      ao.configuration.aoRadius = p.aoRadius;
      ao.configuration.distanceFalloff = p.aoRadius * 0.4;
    }
    bloom.intensity = p.bloomIntensity;
    bloom.luminanceMaterial.threshold = p.bloomThreshold;
    saturation.saturation = p.saturation;
    contrast.contrast = p.contrast;
    vignette.darkness = p.vignette;
    splitTone.uniforms.get('amount')!.value = p.splitTone;
  }

  apply();
  return {
    composer, // ?perf per-pass GPU timing
    apply,
    // Without post the renderer tone-maps on its own; render targets skip that, so the two never double up.
    render(dt: number) {
      if (postParams.enabled) composer.render(dt);
      else renderer.render(scene, camera);
    },
    setSize(w: number, h: number) {
      composer.setSize(w, h);
    },
    // Adaptive quality: switching AO off skips the pass, no reallocation.
    setAo(on: boolean) {
      if (!ao || ao.enabled === on) return;
      ao.enabled = on;
    },
    // Reallocates the two scene buffers on the next frame (cheaper than a resize, which also redoes AO and bloom).
    setMsaa(samples: number) {
      composer.multisampling = samples;
      singleSampleOutput();
    },
  };
}
