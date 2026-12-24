import * as THREE from 'three';
import { MOBILE, QUALITY } from './quality';

// The sun's shadow map in two layers. The static casters (the city batches, see isStatic) render only when lighting.ts
// asks for it or a tile enters/leaves the cached volume, a strip of the map per frame (STRIPS) into `back`, which then
// takes the place of `cache` together with the light's new box. Every frame
// the cache is copied back into the light's map and only the moving casters (car, traffic, people, props) render on
// top, so their shadows stay current at a fraction of the cost. Both steps touch only the part of the map those casters
// cover now or covered last frame. Both layers use the same shadow camera.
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
// Rendered in one go, the static casters are half a frame's triangles on top of a frame, and near sunset, when shadows
// move fastest, that came five times a second.
const STRIPS = MOBILE ? 4 : 1;
// The batches cull their shadow list against the light's box grown by this (batchPool.ts SHADOW_SLACK), to keep the list
// while the box moves. Here every pass culls anew, so the box they see is that much smaller.
const CULL_SLACK = 12; // m
const TILE_REFRESH_MS = 100; // coalesce bursts after a respawn, never delay camera or sun changes

type ShadowRender = THREE.WebGLShadowMap['render'];

// A stationary camera can outlast a tile request (e.g. after a respawn).
// Only a change inside the last shadow camera can invalidate its depth.
const tileListeners = new WeakMap<THREE.Object3D, (bounds: THREE.Box3) => void>();
export function staticCastersChanged(scene: THREE.Scene, bounds: THREE.Box3) {
  if (!bounds.isEmpty()) tileListeners.get(scene)?.(bounds);
}

export function createShadowCache(sun: THREE.DirectionalLight, isStatic: (o: THREE.Object3D) => boolean) {
  const shadow = sun.shadow;
  let dynamicDirty = true;
  let cache: THREE.WebGLRenderTarget | null = null;
  let back: THREE.WebGLRenderTarget | null = null;
  // The light's box as the scene uses it, and the one being rendered (busy) into `back`.
  const box = { position: new THREE.Vector3(0, 1, 0), target: new THREE.Vector3() };
  const nextBox = { position: new THREE.Vector3(0, 1, 0), target: new THREE.Vector3() };
  let busy = true;
  let strip = 0; // the next one to render; STRIPS = done, swap
  let now = true; // no waiting for the strips' turns
  let statics: THREE.Object3D[] = [];
  const root = new THREE.Object3D(); // stands in for the scene in the static pass: just the static casters
  root.layers.enableAll();
  // One each: three uploads a camera's projection again only when the camera (or the program) is another one.
  const stripCameras = Array.from({ length: STRIPS }, () => shadow.camera.clone());
  const cover = new THREE.PerspectiveCamera(COVER_FOV, 1, 1, COVER_HEIGHT * 4);
  const cachedVolume = new THREE.Frustum();
  const projectionView = new THREE.Matrix4();
  const scratch = new THREE.Matrix4();
  let tilesDirty = false;
  let nextTileRefresh = 0;
  const onTile = (bounds: THREE.Box3) => {
    if (!now && !tilesDirty && cachedVolume.intersectsBox(bounds)) tilesDirty = true;
  };
  cover.up.set(0, 0, -1);
  let parity = 0;
  // ?perf: refresh counts for the probe.
  const stats = { statics: 0, dynamics: 0, area: 0 };
  if (new URLSearchParams(location.search).has('perf')) Object.assign(window, { __shadowCache: stats });

  // Where the moving casters are on the map, in clip space: this frame, and in what the map still holds from the last one.
  const moving = new THREE.Box2();
  const drawn = new THREE.Box2();
  const touched = new THREE.Box2();
  const EVERYWHERE = new THREE.Box2(new THREE.Vector2(-1, -1), new THREE.Vector2(1, 1));
  const sphere = new THREE.Sphere();
  function addMoving(o: THREE.Object3D) {
    if (!o.visible) return;
    if (o instanceof THREE.Mesh && o.castShadow) {
      if (!o.frustumCulled || o instanceof THREE.InstancedMesh || o instanceof THREE.BatchedMesh || o instanceof THREE.SkinnedMesh) {
        moving.copy(EVERYWHERE); // no bounds to trust
      } else {
        if (!o.geometry.boundingSphere) o.geometry.computeBoundingSphere();
        sphere.copy(o.geometry.boundingSphere!).applyMatrix4(o.matrixWorld);
        const r = sphere.radius * sun.shadow.camera.projectionMatrix.elements[0];
        const { x, y } = sphere.center.applyMatrix4(projectionView);
        if (Math.abs(x) - r < 1 && Math.abs(y) - r < 1) {
          moving.min.set(Math.min(moving.min.x, x - r), Math.min(moving.min.y, y - r));
          moving.max.set(Math.max(moving.max.x, x + r), Math.max(moving.max.y, y + r));
        }
      }
    }
    for (const c of o.children) addMoving(c);
  }

  function depthTarget(renderer: THREE.WebGLRenderer, size: number) {
    // A render target always has a colour attachment; one byte a texel keeps the unused one small.
    const depth = new THREE.DepthTexture(size, size, THREE.UnsignedIntType);
    depth.format = THREE.DepthFormat;
    const target = new THREE.WebGLRenderTarget(size, size, { format: THREE.RedFormat, depthTexture: depth });
    renderer.initRenderTarget(target);
    return target;
  }

  function place(at: typeof box) {
    sun.position.copy(at.position);
    sun.target.position.copy(at.target);
    sun.updateMatrixWorld();
    sun.target.updateMatrixWorld();
    shadow.updateMatrices(sun);
  }

  function renderStrip(renderer: THREE.WebGLRenderer, render: ShadowRender, scene: THREE.Object3D, camera: THREE.Camera) {
    statics = scene.children.filter(isStatic);
    const t = nextBox.target;
    cover.position.set(t.x, t.y + COVER_HEIGHT + (parity ^= 1) * COVER_STEP, t.z);
    cover.lookAt(t);
    cover.updateMatrixWorld();
    cover.layers.mask = camera.layers.mask;
    const whole = shadow.camera;
    const { left, right } = whole;
    const cam = (shadow.camera = stripCameras[strip].copy(whole));
    const map = shadow.map;
    const clear = renderer.clear;
    place(nextBox);
    if (strip === 0) {
      cachedVolume.setFromProjectionMatrix(scratch.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
      tileListeners.set(scene, onTile);
    } else renderer.clear = () => {};
    // On a cut all strips would render in this frame anyway. One full pass avoids
    // repeating both the cull and the geometry straddling the strip boundaries.
    const slices = now && QUALITY.direct ? 1 : STRIPS;
    const width = (right - left) / slices;
    cam.left = left + strip * width;
    cam.right = cam.left + width;
    cam.updateProjectionMatrix();
    // For the batches' own culling only: what is drawn goes by the matrix.
    cam.left += CULL_SLACK;
    cam.right -= CULL_SLACK;
    cam.bottom += CULL_SLACK;
    cam.top -= CULL_SLACK;
    shadow.getViewport(0).set(strip / slices, 0, 1 / slices, 1);
    shadow.map = back;
    root.children = statics; // read-only use: three only walks .children, the parents stay as they are
    shadow.needsUpdate = true;
    try {
      render([sun], root as THREE.Scene, cover);
    } finally {
      root.children = [];
      shadow.map = map;
      shadow.getViewport(0).set(0, 0, 1, 1);
      shadow.camera = whole;
      renderer.clear = clear;
      place(box);
    }
    strip += STRIPS / slices;
  }

  // One step a frame: a strip, or the swap once all are there.
  function refresh(renderer: THREE.WebGLRenderer, render: ShadowRender, scene: THREE.Object3D, camera: THREE.Camera) {
    if (!shadow.map) {
      shadow.needsUpdate = true;
      render([sun], root as THREE.Scene, camera); // three makes the map
    }
    const size = shadow.map!.width;
    if (cache?.width !== size) {
      cache?.dispose();
      back?.dispose();
      cache = depthTarget(renderer, size);
      back = depthTarget(renderer, size);
      now = true;
    }
    if (now) strip = 0;
    do {
      if (strip < STRIPS) renderStrip(renderer, render, scene, camera);
      else {
        [cache, back] = [back!, cache!];
        box.position.copy(nextBox.position);
        box.target.copy(nextBox.target);
        place(box);
        projectionView.multiplyMatrices(shadow.camera.projectionMatrix, shadow.camera.matrixWorldInverse);
        drawn.copy(EVERYWHERE); // the light's map still holds the old box
        busy = now = false;
        stats.statics++;
      }
    } while (now);
  }

  function renderDynamic(renderer: THREE.WebGLRenderer, render: ShadowRender, scene: THREE.Object3D, camera: THREE.Camera) {
    const map = sun.shadow.map as THREE.WebGLRenderTarget;
    const shown = statics.filter((o) => o.visible);
    for (const o of shown) o.visible = false;
    moving.makeEmpty();
    addMoving(scene);
    touched.copy(moving).union(drawn).intersect(EVERYWHERE);
    drawn.copy(moving);
    if (touched.isEmpty()) {
      for (const o of shown) o.visible = true;
      return;
    }
    const texel = (v: number) => (v * 0.5 + 0.5) * map.width;
    const { min, max } = touched;
    map.scissor.set(Math.floor(texel(min.x)), Math.floor(texel(min.y)), Math.ceil(texel(max.x) - texel(min.x)) + 1, Math.ceil(texel(max.y) - texel(min.y)) + 1);
    map.scissorTest = true; // three sets it with the target; it holds for the copy too
    stats.area = (map.scissor.z * map.scissor.w) / map.width ** 2;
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
      map.scissorTest = false;
      for (const o of shown) o.visible = true;
    }
  }

  function start(at: typeof box, instantly: boolean) {
    nextBox.position.copy(at.position);
    nextBox.target.copy(at.target);
    busy = true;
    strip = 0;
    now ||= instantly;
  }

  function attach(renderer: THREE.WebGLRenderer) {
    hook(renderer);
    // A restored context comes back with empty maps, and three makes a new renderer.shadowMap for it.
    renderer.domElement.addEventListener('webglcontextrestored', () => {
      hook(renderer);
      start(busy ? nextBox : box, true);
    });
  }

  function hook(renderer: THREE.WebGLRenderer) {
    const sm = renderer.shadowMap;
    const render: ShadowRender = sm.render.bind(sm);
    sun.shadow.autoUpdate = false;
    sm.render =(lights, scene, camera) => {
      if (!sm.enabled || !lights.includes(sun) || (!sm.autoUpdate && !sm.needsUpdate)) return render(lights, scene, camera);
      const needs = sm.needsUpdate;
      const target = renderer.getRenderTarget();
      const face = renderer.getActiveCubeFace();
      const level = renderer.getActiveMipmapLevel();
      if (dynamicDirty) {
        if (!busy && tilesDirty && performance.now() >= nextTileRefresh) {
          nextTileRefresh = performance.now() + TILE_REFRESH_MS;
          tilesDirty = false;
          start(box, false);
        }
        if (busy) refresh(renderer, render, scene, camera);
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
    /** The light's new place. Its static casters render over the next frames, then it moves; `instantly`: before the next one. */
    move(position: THREE.Vector3, target: THREE.Vector3, instantly: boolean) {
      start({ position, target }, instantly);
    },
    get busy() {
      return busy;
    },
    /** Re-render the static casters before the next frame: what they show changed. */
    invalidate() {
      start(busy ? nextBox : box, true);
    },
    /** A new frame: the moving casters render once, however many passes post makes of the scene. */
    frame() {
      dynamicDirty = true;
    },
  };
}
