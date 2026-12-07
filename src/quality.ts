// A mid-range phone GPU is roughly 10-20x slower than a desktop one and its fill cost grows with DPR², so
// touch (coarse-pointer) devices get a lighter tier; desktop keeps the full one. ?mobile forces it for testing.
// Guarded so node tools (voice pipeline, sims) can import modules that read QUALITY.
export const MOBILE =
  typeof matchMedia !== 'undefined' &&
  (matchMedia('(pointer: coarse)').matches || new URLSearchParams(location.search).has('mobile'));

export const QUALITY = MOBILE
  ? // Measured at 844×390: 16 lamp lights and N8AO were the two big per-pixel costs after resolution.
    { pixelRatios: [1.5, 1.25, 1], lampLights: 4, shadowMapSize: 1024, ao: false, traffic: 6, peds: 10, parked: 12, birds: 6, agentShadows: false, detailRange: 0.55, lodDistance: 35, midDistance: 100, anisotropy: 8, shadowExtent: 34, msaa: 0 }
  : { pixelRatios: [2, 1.5, 1.25, 1], lampLights: 16, shadowMapSize: 2048, ao: true, traffic: 14, peds: 28, parked: 26, birds: 18, agentShadows: true, detailRange: 1, lodDistance: 45, midDistance: 140, anisotropy: 16, shadowExtent: 42, msaa: 2 };
