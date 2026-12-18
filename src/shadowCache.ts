import * as THREE from 'three';

// The sun's shadow map in two layers. The static casters (the city batches, see isStatic) render only when lighting.ts
// asks for it or a tile enters/leaves the cached volume. Their depth is kept in `cache`. Every frame
// the cache is copied back into the light's map and only the moving casters (car, traffic, people, props) render on
// top, so their shadows stay current at a fraction of the cost. Both layers use the same shadow camera, which lighting.ts
// moves only on a refresh.
//
// Hooked into renderer.shadowMap.render (main.ts owns the renderer; createLighting gets it on the first frame), so
// three's own depth materials, BatchedMesh shadow lists and onBeforeShadow hooks all still apply.

// The city batches cull their shadow list against the camera of the pass "so only casters whose shadow can fall into
// the view" render (batchPool.ts). A cached map must hold every caster in the box whichever way the camera looks
// later, so the static pass hands them a camera high above the box looking straight down with a very wide view.
const COVER_FOV = 160; // degrees
const COVER_HEIGHT = 300; // m above the box centre
// The cover camera alternates between two heights, so the batches see it as moved and re-cull their shadow list on
// every refresh (a refresh can be for cells that turned visible without the box moving).
const COVER_STEP = 4; // m (more than batchPool's VIEW_PAD)
const TILE_REFRESH_MS = 100; // coalesce bursts after a respawn, never delay camera or sun changes

type ShadowRender = THREE.WebGLShadowMap['render'];

// A stationary camera can outlast a tile request (e.g. after a respawn).
// Only a change inside the last shadow camera can invalidate its depth.
const tileListeners = new WeakMap<THREE.Object3D, (bounds: THREE.Box3) => void>();
export function staticCastersChanged(scene: THREE.Scene, bounds: THREE.Box3) {
  if (!bounds.isEmpty()) tileListeners.get(scene)?.(bounds);
}

export function createShadowCache(sun: THREE.DirectionalLight, isStatic: (o: THREE.Object3D) => boolean) {
  let staticDirty = true;
  let dynamicDirty = true;
  let cache: THREE.WebGLRenderTarget | null = null;
  let statics: THREE.Object3D[] = [];
  const root = new THREE.Object3D(); // stands in for the scene in the static pass: just the static casters
  root.layers.enableAll();
  const cover = new THREE.PerspectiveCamera(COVER_FOV, 1, 1, COVER_HEIGHT * 4);
  const cachedVolume = new THREE.Frustum();
  const projectionView = new THREE.Matrix4();
  let tilesDirty = false;
  let nextTileRefresh = 0;
  const onTile = (bounds: THREE.Box3) => {
    if (!staticDirty && !tilesDirty && cachedVolume.intersectsBox(bounds)) tilesDirty = true;
  };
  cover.up.set(0, 0, -1);
  let parity = 0;
  // ?perf: refresh counts for the probe.
  const stats = { statics: 0, dynamics: 0 };
  if (new URLSearchParams(location.search).has('perf')) Object.assign(window, { __shadowCache: stats });

  function ensureCache(renderer: THREE.WebGLRenderer, map: THREE.WebGLRenderTarget) {
    if (cache && cache.width === map.width && cache.height === map.height) return cache;
    cache?.dispose();
    // A render target always has a colour attachment; one byte a texel keeps the unused one small.
    const depth = new THREE.DepthTexture(map.width, map.height, THREE.UnsignedIntType);
    depth.format = THREE.DepthFormat;
    cache = new THREE.WebGLRenderTarget(map.width, map.height, { format: THREE.RedFormat, depthTexture: depth });
    renderer.initRenderTarget(cache);
    return cache;
  }

  function renderStatic(renderer: THREE.WebGLRenderer, render: ShadowRender, scene: THREE.Object3D, camera: THREE.Camera) {
    statics = scene.children.filter(isStatic);
    const t = sun.target.position;
    cover.position.set(t.x, t.y + COVER_HEIGHT + (parity ^= 1) * COVER_STEP, t.z);
    cover.lookAt(t);
    cover.updateMatrixWorld();
    cover.layers.mask = camera.layers.mask;
    root.children = statics; // read-only use: three only walks .children, the parents stay as they are
    sun.shadow.needsUpdate = true;
    render([sun], root as THREE.Scene, cover);
    root.children = [];
    const light = sun.shadow.camera;
    cachedVolume.setFromProjectionMatrix(projectionView.multiplyMatrices(light.projectionMatrix, light.matrixWorldInverse));
    tileListeners.set(scene, onTile);
    const map = sun.shadow.map as THREE.WebGLRenderTarget;
    renderer.copyTextureToTexture(map.depthTexture!, ensureCache(renderer, map).depthTexture!);
  }

  function renderDynamic(renderer: THREE.WebGLRenderer, render: ShadowRender, scene: THREE.Object3D, camera: THREE.Camera) {
    const map = sun.shadow.map as THREE.WebGLRenderTarget;
    const shown = statics.filter((o) => o.visible);
    for (const o of shown) o.visible = false;
    // three clears the map before drawing into it; here "clear" means: start from the cached static depth.
    const clear = renderer.clear;
    renderer.clear = () => {
      renderer.copyTextureToTexture(cache!.depthTexture!, map.depthTexture!);
      renderer.setRenderTarget(map);
    };
    try {
      sun.shadow.needsUpdate = true;
      render([sun], scene as THREE.Scene, camera);
    } finally {
      renderer.clear = clear;
      for (const o of shown) o.visible = true;
    }
  }

  function attach(renderer: THREE.WebGLRenderer) {
    const sm = renderer.shadowMap;
    const render: ShadowRender = sm.render.bind(sm);
    sun.shadow.autoUpdate = false;
    // A restored context comes back with an empty static depth copy.
    renderer.domElement.addEventListener('webglcontextrestored', () => (staticDirty = true));
    sm.render =(lights, scene, camera) => {
      if (!sm.enabled || !lights.includes(sun) || (!sm.autoUpdate && !sm.needsUpdate)) return render(lights, scene, camera);
      const needs = sm.needsUpdate;
      const target = renderer.getRenderTarget();
      const face = renderer.getActiveCubeFace();
      const level = renderer.getActiveMipmapLevel();
      if (staticDirty || !cache || !sun.shadow.map || (tilesDirty && performance.now() >= nextTileRefresh)) {
        renderStatic(renderer, render, scene, camera);
        nextTileRefresh = performance.now() + TILE_REFRESH_MS;
        tilesDirty = false;
        staticDirty = false;
        stats.statics++;
        dynamicDirty = true;
      }
      if (dynamicDirty) {
        sm.needsUpdate = needs;
        renderDynamic(renderer, render, scene, camera);
        dynamicDirty = false;
        stats.dynamics++;
      }
      const others = lights.filter((l) => l !== sun);
      sm.needsUpdate = needs;
      if (others.length) render(others, scene, camera);
      sm.needsUpdate = false;
      // The copies leave the framebuffer binding behind three's back.
      renderer.setRenderTarget(target, face, level);
    };
  }

  return {
    attach,
    /** Re-render the static casters before the next frame (the shadow camera moved, or what they show changed). */
    invalidate() {
      staticDirty = true;
    },
    /** A new frame: the moving casters render once, however many passes post makes of the scene. */
    frame() {
      dynamicDirty = true;
    },
  };
}
