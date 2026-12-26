import * as THREE from 'three';

// One BatchedMesh of the city whose capacity is reused as tiles stream in and out:
// - removed instances are only hidden and their ids kept on our own stack for the next add: BatchedMesh's own free
//   list sorts itself on every addInstance, which with thousands of freed ids cost ~0.1 ms per insert;
// - kit module geometry is added once and kept; a tile's own (bespoke) geometry goes into reusable size classes,
//   rewritten in place with setGeometryAt when a later tile needs a slot of that size, so the
//   vertex buffers never need optimize() (a full copy + upload);
// - when there is no free id or slot the batch grows by GROW (setInstanceCount / setGeometrySize: a reallocation
//   and full upload of that buffer, so rare: the spawn ring sizes it, reserve() adds streaming headroom once; on
//   phones the batch is made at its final size instead (room), as the copies and uploads of growing cost more memory
//   than the city itself);
// - a buffer new to the GPU is allocated empty, then only its filled part uploads (fillUploads);
// - instance matrices and colours upload only the texture rows touched this frame (flush()).
// Draw lists: the main list (every shown instance) is kept in step with setVisibleAt (append on show, swap-remove on
// hide) instead of being rebuilt over every instance whenever anything changed (~0.5 ms/frame while driving, fades
// change something nearly every frame). The chunk culling in cityMap.ts works per 64 m cell and keeps everything within
// 40 m drawn whichever way the camera looks (for shadows), so about half of the main list is off screen: the main pass
// draws a view list instead, the main list filtered by each instance's cached world bounding sphere against the camera
// frustum (~1.5 M fewer triangles at the spawn view). It is culled with some slack (VIEW_ANGLE / VIEW_PAD), rebuilt
// only once the camera has turned or moved past it, and follows show / hide in between. Shadow casters cull per
// instance in the shadow pass only (its camera covers ~85 m, far less than what is shown), into a second list swapped in
// for that pass: inside the shadow box and, with view culling, only casters whose shadow can fall into the view. It is
// redone only when visibility, its camera or (past the slack) the view changed.
// The view and shadow lists are drawn as instanced runs: every instance of one geometry in a list is a single
// sub-draw (multiDrawElementsInstancedWEBGL) instead of one each. Chrome on Windows (ANGLE on D3D11) replays a
// multi-draw as one D3D11 draw per entry on the GPU process's main thread: ~5,700 per frame here kept that thread
// ~100 % busy on an RTX 4060 (5.1 ms/frame of WebGL commands, the renderer stalled waiting on it). Runs are ordered by
// their first instance in the near-first main list, so the nearest geometry still draws first.
const GROW = 1.5;
const RESERVE = 2.5;
const VIEW_MIN = 256; // instances (a square) the view list has room for at least
const MIN_SLOT = 64;
// The shadow list is culled against the shadow box grown by SHADOW_SLACK and kept until the box has moved half of
// that: the box follows the camera every frame (and its depth along the sun is not texel-snapped), and a per-instance
// cull of the whole kit batch was ~2 ms of CPU per frame.
const SHADOW_SLACK = 12; // m
// Visibility changes (LOD tiers, chunks, tiles) happen 60+ m out, past the shadow box, so they refresh the shadow list
// at most every this many shadow passes.
const SHADOW_VIS_FRAMES = 8;
const cullCam = new THREE.OrthographicCamera();
// Opaque main lists are ordered near to far in distance buckets, so the depth test rejects hidden city fragments
// before shading (unsorted, overdraw cost ~0.8 ms GPU at 2560x1600). Re-ordered after a rebuild or once the camera has
// moved SORT_MOVE; a counting sort over the existing list, no per-frame sort or garbage.
const SORT_STEP = 6; // m per bucket
const SORT_BUCKETS = 48; // the last one takes everything farther
const SORT_MOVE = 4; // m
const hist = new Int32Array(SORT_BUCKETS);
let sortKey = new Uint8Array(0);
let sortStarts = new Int32Array(0);
let sortCounts = new Int32Array(0);
let sortIds = new Uint32Array(0);

type Internals = {
  _visibilityChanged: boolean;
  _instanceInfo: { active: boolean; visible: boolean; geometryIndex: number }[];
  _geometryInfo: { start: number; count: number }[];
  _matricesTexture: THREE.DataTexture;
  _colorsTexture: THREE.DataTexture | null;
  _nextVertexStart: number;
  _nextIndexStart: number;
  _initColorsTexture(): void;
  _multiDrawStarts: Int32Array;
  _multiDrawCounts: Int32Array;
  _multiDrawCount: number;
  _indirectTexture: THREE.DataTexture;
  _initIndirectTexture(): void;
};
type DrawList = { starts: Int32Array; counts: Int32Array; count: number; indirect: THREE.DataTexture };
// Run list texture: twice as tall as three's square one (which tells the shader apart). Its first half holds, per
// sub-draw (run), the slot of the run's first instance id; the ids live from `half` on, each run's together.
type RunList = DrawList & { inst: Int32Array; half: number; idEnd: number };

// getIndirectIndex for run lists: the instance id is at the run's first slot + gl_InstanceID. Square textures (three's
// own lists, the agents' and peds' batches) read as before.
{
  const chunk = THREE.ShaderChunk.batching_pars_vertex;
  const from = 'int x = i % size;\n\t\tint y = i / size;\n\t\treturn float( texelFetch( batchingIdTexture, ivec2( x, y ), 0 ).r );';
  const patched = chunk.includes('gl_InstanceID'); // a hot reload runs this again
  if (!patched && !chunk.includes(from)) throw new Error('batchPool: three batching_pars_vertex changed');
  if (!patched)
    THREE.ShaderChunk.batching_pars_vertex = chunk.replace(
      from,
      `int k = i;
\t\tif ( textureSize( batchingIdTexture, 0 ).y != size ) k = int( texelFetch( batchingIdTexture, ivec2( i % size, i / size ), 0 ).r ) + gl_InstanceID;
\t\treturn float( texelFetch( batchingIdTexture, ivec2( k % size, k / size ), 0 ).r );`,
    );
}

function runList(maxInstances: number): RunList {
  const w = Math.ceil(Math.sqrt(maxInstances));
  const indirect = new THREE.DataTexture(new Uint32Array(2 * w * w), w, 2 * w, THREE.RedIntegerFormat, THREE.UnsignedIntType);
  const list = { starts: new Int32Array(maxInstances), counts: new Int32Array(maxInstances), inst: new Int32Array(maxInstances), count: 0, indirect, half: w * w, idEnd: w * w };
  instanceCounts.set(list.counts, list.inst);
  return list;
}

// three draws a BatchedMesh with multiDrawElementsWEBGL(counts, starts) only; a run list's counts array maps to its
// instance counts, and such draws go out instanced instead.
const instanceCounts = new WeakMap<Int32Array, Int32Array>();
// Without WEBGL_multi_draw Three sets a draw-id uniform and submits each
// entry separately. Its plain drawElements would render just the first
// copy in a run. Keep the same id texture and use WebGL 2 instancing here.
const fallbackRenderers = new WeakSet<THREE.WebGLRenderer>();
function installRunDraws(renderer: THREE.WebGLRenderer) {
  if (fallbackRenderers.has(renderer)) return;
  fallbackRenderers.add(renderer);
  const direct = renderer.renderBufferDirect.bind(renderer);
  renderer.renderBufferDirect = (camera, scene, geometry, material, object, group) => {
    const bm = object as unknown as Internals;
    const inst = instanceCounts.get(bm._multiDrawCounts);
    // Only the city's indexed view and shadow run lists use this path.
    // Context restoration can bring back the native extension.
    if (!inst || !bm._multiDrawCount || !CityBatch.instanced || renderer.extensions.has('WEBGL_multi_draw'))
      return direct(camera, scene, geometry, material, object, group);
    const n = bm._multiDrawCount;
    try {
      // Let Three set the active program, material, uniforms, textures and
      // VAO exactly as for its own loop. Supply our draw loop afterwards.
      bm._multiDrawCount = 0;
      direct(camera, scene, geometry, material, object, group);
    } finally {
      bm._multiDrawCount = n;
    }
    const gl = renderer.getContext() as WebGL2RenderingContext;
    const type = geometry.index!.array.BYTES_PER_ELEMENT === 4 ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT;
    const { currentProgram } = renderer.properties.get(material) as {
      currentProgram: { getUniforms(): { setValue(gl: WebGL2RenderingContext, name: string, value: number): void } };
    };
    const uniforms = currentProgram.getUniforms();
    for (let i = 0; i < n; i++) {
      const count = bm._multiDrawCounts[i];
      uniforms.setValue(gl, '_gl_DrawID', i);
      gl.drawElementsInstanced(gl.TRIANGLES, count, type, bm._multiDrawStarts[i], inst[i]);
      renderer.info.update(count, gl.TRIANGLES, inst[i]);
    }
  };
}

// three sets up program, uniforms and textures before it finds there is nothing to draw. Only for after the warm-up,
// which needs those empty draws to build their programs.
export function skipEmptyDraws(renderer: THREE.WebGLRenderer) {
  installRunDraws(renderer); // first: it draws by way of an emptied list itself
  const direct = renderer.renderBufferDirect;
  renderer.renderBufferDirect = (camera, scene, geometry, material, object, group) => {
    const o = object as THREE.InstancedMesh & THREE.BatchedMesh;
    const empty = o.isInstancedMesh ? o.count === 0 : o.isBatchedMesh && (object as unknown as Internals)._multiDrawCount === 0;
    if (empty && (renderer.properties.get(material) as { currentProgram?: unknown }).currentProgram) return;
    direct(camera, scene, geometry, material, object, group);
  };
}

// Patch per extension object, not per context. A restored context hands
// Three a fresh, unpatched one (renderer.extensions is rebuilt).
const patched = new WeakSet<object>();
const measureDraws = new URLSearchParams(location.search).has('perf');
function enableRunDraws(renderer: THREE.WebGLRenderer) {
  if (!renderer.extensions.has('WEBGL_multi_draw')) return installRunDraws(renderer);
  const ext = renderer.extensions.get('WEBGL_multi_draw') as WEBGL_multi_draw;
  if (patched.has(ext)) return;
  patched.add(ext);
  const draw = ext.multiDrawElementsWEBGL.bind(ext);
  ext.multiDrawElementsWEBGL = (mode, counts, countsOffset, type, offsets, offsetsOffset, n) => {
    const inst = instanceCounts.get(counts as Int32Array);
    if (!inst) return draw(mode, counts, countsOffset, type, offsets, offsetsOffset, n);
    ext.multiDrawElementsInstancedWEBGL(mode, counts, countsOffset, type, offsets, offsetsOffset, inst, 0, n);
    // Three accounts for one instance per run in renderMultiDraw. In the
    // profiler only, add the other copies without counting extra GL calls.
    if (measureDraws && mode === WebGL2RenderingContext.TRIANGLES) {
      let extra = 0;
      for (let i = 0; i < n; i++) extra += (counts as Int32Array)[countsOffset + i] * (inst[i] - 1);
      renderer.info.render.triangles += extra / 3;
    }
  };
}

// three uploads a new buffer whole. The batches' are mostly empty room, and what is in flight to the GPU exists twice or
// more until the driver is done with it: allocate the size (WebGL zeroes it), then send only what is filled.
const filled = new WeakMap<object, () => number>(); // a batch's buffer → its elements in use
const filling = new WeakSet<WebGL2RenderingContext>();
// Safari (ANGLE on Metal): a write into a buffer that a frame in flight reads has it copy the whole buffer first, for
// every piece of a new tile, and if that was the indices, the next draw waits for the GPU and reads all of them. There
// the vertices go up in a small buffer of their own, for the GPU to copy into place, and the indices into a second
// buffer that takes over once they are shown (CityBatch.turnIndex). ?staged=1 or 0 for A/B.
const STAGED = (new URLSearchParams(location.search).get('staged') ?? (/Apple/.test(navigator.vendor) ? '1' : '0')) === '1';
function fillUploads(renderer: THREE.WebGLRenderer) {
  const gl = renderer.getContext() as WebGL2RenderingContext;
  if (filling.has(gl)) return;
  filling.add(gl);
  const whole = gl.bufferData.bind(gl) as (target: number, data: number | AllowSharedBufferSource | null, usage: number, start?: number, count?: number) => void;
  const part = gl.bufferSubData.bind(gl);
  gl.bufferData = (target: number, data: number | AllowSharedBufferSource | null, usage: number) => {
    const used = typeof data === 'object' && data ? filled.get(data) : undefined;
    if (!used) return whole(target, data, usage);
    const array = data as Float32Array;
    whole(target, array.byteLength, usage);
    const n = used();
    if (n) part(target, 0, array, 0, n);
  };
  if (!STAGED) return;
  gl.bufferSubData = (target: number, offset: number, data: AllowSharedBufferSource, start?: number, count?: number) => {
    if (target !== gl.ARRAY_BUFFER || !count || !filled.has(data)) return part(target, offset, data as ArrayBufferView, start ?? 0, count);
    const staging = gl.createBuffer();
    gl.bindBuffer(gl.COPY_READ_BUFFER, staging);
    whole(gl.COPY_READ_BUFFER, data, gl.STREAM_COPY, start, count);
    gl.copyBufferSubData(gl.COPY_READ_BUFFER, target, 0, offset, count * (data as Float32Array).BYTES_PER_ELEMENT);
    gl.deleteBuffer(staging);
  };
}

// Scratch for building run lists: the list's instances in order (id, index start, index count), each one's run, and
// per geometry its run in the current build (valid where geoStamp is the build's epoch).
let visIds = new Uint32Array(0);
let visStart = new Int32Array(0);
let visCount = new Int32Array(0);
let visRun = new Int32Array(0);
let runFill = new Int32Array(0);
let geoRun = new Int32Array(0);
let geoStamp = new Int32Array(0);
let epoch = 0;
function visCapacity(n: number) {
  if (visIds.length >= n) return;
  visIds = new Uint32Array(n);
  visStart = new Int32Array(n);
  visCount = new Int32Array(n);
  visRun = new Int32Array(n);
  runFill = new Int32Array(n);
}

// Smaller slots mean less padding and fewer bytes to zero and upload on reuse. Each extra size also fragments
// the free list, so use intermediate sizes only for batches with a measured reserve for that distribution.
function slotSize(n: number, intermediate: boolean) {
  const size = 2 ** Math.ceil(Math.log2(Math.max(n, MIN_SLOT)));
  return intermediate && size > MIN_SLOT && n <= size * 0.75 ? size * 0.75 : size;
}

// `geo` with its normals in 4 bytes instead of 12 (off by up to 0.4 degrees).
function packed(geo: THREE.BufferGeometry): THREE.BufferGeometry {
  if (geo.attributes.normal.itemSize === 4) return geo; // came packed (tileGeometry.ts)
  if (!geo.boundingSphere) bound(geo);
  const from = geo.attributes.normal.array;
  const n = from.length / 3;
  const to = new Int8Array(n * 4);
  for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) to[i * 4 + k] = Math.round(from[i * 3 + k] * 127);
  const out = new THREE.BufferGeometry();
  for (const name of Object.keys(geo.attributes)) out.setAttribute(name, name === 'normal' ? new THREE.BufferAttribute(to, 4, true) : geo.attributes[name]);
  out.setIndex(geo.index);
  out.boundingBox = geo.boundingBox;
  out.boundingSphere = geo.boundingSphere;
  return out;
}

// Its box and sphere, as the batch would work them out one getX at a time.
function bound(geo: THREE.BufferGeometry) {
  const p = geo.attributes.position.array;
  let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
  for (let i = 0; i < p.length; i += 3) {
    const x = p[i], y = p[i + 1], z = p[i + 2];
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
    if (z < z0) z0 = z;
    if (z > z1) z1 = z;
  }
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, cz = (z0 + z1) / 2;
  let r = 0;
  for (let i = 0; i < p.length; i += 3) r = Math.max(r, (p[i] - cx) ** 2 + (p[i + 1] - cy) ** 2 + (p[i + 2] - cz) ** 2);
  geo.boundingBox = new THREE.Box3(new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y1, z1));
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(cx, cy, cz), Math.sqrt(r));
}

export class CityBatch {
  private static readonly byMesh = new WeakMap<THREE.Object3D, CityBatch>();

  // Three rebuilds its GPU cache on restore. Detach the previous cache's disposal handlers
  // while its context is lost, before a resize of the view list tries to delete stale textures.
  static releaseGpu(scene: THREE.Scene) {
    scene.traverse((object) => {
      const b = CityBatch.byMesh.get(object);
      if (!b) return;
      b.mesh.geometry.dispose();
      for (const tex of [b.main.indirect, b.view.indirect, b.shadow.indirect, b.bm._matricesTexture, b.bm._colorsTexture!]) {
        tex.dispose();
        tex.clearUpdateRanges();
        tex.needsUpdate = true;
      }
      b.viewStale = true;
      b.shadowPos.set(Infinity, 0, 0);
    });
  }

  static skipHidden = false; // hiddenIds holds for the camera drawn next (occlusion.ts lookBehind)
  private static culledIn = -1; // the last frame a batch culled in
  // ?viewcull=0 (or CityBatch.viewCull = false at runtime): the main pass draws the whole main list, for A/B.
  static viewCull = new URLSearchParams(location.search).get('viewcull') !== '0';
  // ?instdraw=0 (or CityBatch.instanced = false at runtime): one sub-draw per instance, in the same order, for A/B.
  static instanced = new URLSearchParams(location.search).get('instdraw') !== '0';
  readonly mesh: THREE.BatchedMesh;
  grows = 0;
  private readonly bm: Internals;
  private readonly kitIds = new Map<THREE.BufferGeometry, number>();
  private kitVertices = 0;
  private kitIndices = 0;
  private readonly free = new Map<string, number[]>(); // slot size key → bespoke geometry ids without an instance
  private readonly slotKey = new Map<number, string>();
  private readonly rows = new Set<number>(); // matrices texture rows written since the last flush
  private readonly colorRows = new Set<number>();
  private readonly freeIds: number[] = [];
  private main!: DrawList; // BatchedMesh's own arrays; count is ours (kept by show/hide)
  private shadow!: RunList;
  private view!: RunList; // the main list in the camera frustum, drawn by the main pass
  private grouped = false; // the run lists were built with runs of a geometry (else one run per instance)
  private current!: DrawList;
  private viewUploaded = false;
  private viewStale = true; // the view list needs a full cull (main list rebuilt or re-sorted, culling just turned on)
  private viewSlot = new Int32Array(0); // instance id → its id slot in the view list's texture, -1 = not in it
  private viewRun = new Int32Array(0); // instance id → its run in the view list
  private readonly viewPl = new Float64Array(24); // the planes the view list was culled with
  private culled = false; // the main pass drew the view list last frame (the main list's texture may be behind)
  hiddenIds = new Uint8Array(0); // instance id → 1 behind the houses (occlusion.ts): not for the view list
  private viewSkips = false; // the view list was culled without them
  private idle = 0; // hidden since then, still in it
  private noShadow = new Uint8Array(0); // instance id → 1 it casts none
  spheres = new Float32Array(0); // instance id → world bounding sphere (x, y, z, r)
  extents = new Float32Array(0); // half box around that centre, in world axes
  private singles = 0; // incremental additions that have not joined their geometry's run
  private regroupAfter = 0;
  private readonly viewMark = new ViewMark(); // camera when the view list was culled
  private readonly shadowViewMark = new ViewMark(); // and when the shadow list was
  private slotOf = new Int32Array(0); // instance id → index in the main list, -1 = not in it
  private mainChanged = true;
  private shadowDirty = true;
  private readonly shadowPos = new THREE.Vector3(Infinity, 0, 0);
  private readonly shadowQuat = new THREE.Quaternion();
  private readonly shadowProj = new THREE.Matrix4();
  private shadowAge = 0; // shadow passes since the shadow list was built
  private readonly sortedAt = new THREE.Vector3(Infinity, 0, 0);

  // tints: per-instance colours apply (else every instance stays white). round: bespoke geometry into reusable
  // slots (streaming); false = exact sizes (one-shot build). fineSlots: with intermediate sizes (slotSize).
  // room: the size it is made at for good (it still grows if that proves too small).
  constructor(material: THREE.Material, private readonly tints: boolean, private readonly round: boolean,
              private readonly capacity?: { vertices: number; indices: number },
              private readonly fineSlots = false,
              private readonly compactShadows = false,
              private readonly viewDepth = Infinity,
              private readonly room?: { instances: number; vertices: number; indices: number }) {
    const size = room ?? capacity;
    const mesh = (this.mesh = new THREE.BatchedMesh(room?.instances ?? 1024, size?.vertices ?? 4096, size?.indices ?? 8192, material));
    mesh.matrixAutoUpdate = false;
    this.bm = mesh as unknown as Internals;
    CityBatch.byMesh.set(mesh, this);
    // Every batch has a colours texture: its alpha carries the LOD fade (cityMap.ts fadeShader). It exists from the
    // start because it changes the program (USE_BATCHING_COLOR), so no later tile recompiles the shader.
    this.bm._initColorsTexture();
    mesh.perObjectFrustumCulled = false;
    mesh.sortObjects = false;
    mesh.frustumCulled = false; // its bounds change as tiles stream; the chunks cull
    this.lists();
    const proto = THREE.BatchedMesh.prototype;
    const bm = this.bm;
    const setVisibleAt = mesh.setVisibleAt.bind(mesh);
    mesh.setVisibleAt = (id, visible) => {
      if (mesh.getVisibleAt(id) !== visible) {
        setVisibleAt(id, visible);
        if (visible) this.listAdd(id);
        else this.listRemove(id);
      }
      return mesh;
    };
    mesh.onBeforeRender = (renderer, _scene, camera) => {
      this.regroup(renderer);
      this.use(this.main);
      const e = camera.matrixWorld.elements;
      if (!material.transparent && this.sortedAt.distanceToSquared(scratchV.set(e[12], e[13], e[14])) >= SORT_MOVE ** 2) this.sortNearFirst(e[12], e[13], e[14]);
      if (!CityBatch.viewCull) {
        if (this.mainChanged || this.culled) this.main.indirect.needsUpdate = true;
        this.mainChanged = this.culled = false;
        this.viewStale = true;
        return;
      }
      this.mainChanged = false;
      this.culled = true;
      // Loading into a stationary view (especially after a warp) can
      // leave thousands of single-instance runs until the next turn.
      // Amortise compaction over the burst, using the normal cull path.
      if (this.regroupAfter > 0) this.regroupAfter--;
      const fragmented = this.grouped && this.regroupAfter === 0 &&
        this.singles > Math.max(48, this.view.count * .12);
      const used = this.viewMark.used(camera);
      const frame = renderer.info.render.frame;
      const early = used > CULL_EARLY && CityBatch.culledIn !== frame;
      if (this.viewStale || fragmented || this.viewSkips !== CityBatch.skipHidden || (this.regroupAfter === 0 && this.idle > Math.max(16, this.view.count * .12)) || used > 1 || early) {
        CityBatch.culledIn = frame;
        this.viewMark.mark(camera);
        this.cullView(camera);
      }
      this.use(this.view);
    };
    mesh.onBeforeShadow = (renderer, _object, camera, shadowCamera, geometry, depthMaterial, group) => {
      this.regroup(renderer);
      this.use(this.shadow);
      this.shadowAge++;
      const cam = shadowCamera as THREE.OrthographicCamera;
      const viewCull = CityBatch.viewCull && (camera as THREE.PerspectiveCamera).isPerspectiveCamera === true;
      const moved =
        cam.position.distanceToSquared(this.shadowPos) > (SHADOW_SLACK / 2) ** 2 ||
        cam.quaternion.angleTo(this.shadowQuat) > 0.002 ||
        !cam.projectionMatrix.equals(this.shadowProj) ||
        (viewCull ? this.shadowViewMark.used(camera) > 1 : this.shadowViewMark.pos.x !== Infinity);
      if (!moved && !(this.shadowDirty && this.shadowAge >= SHADOW_VIS_FRAMES)) return;
      this.shadowPos.copy(cam.position);
      this.shadowQuat.copy(cam.quaternion);
      this.shadowProj.copy(cam.projectionMatrix);
      this.shadowAge = 0;
      cullCam.copy(cam, false);
      cullCam.left -= SHADOW_SLACK;
      cullCam.right += SHADOW_SLACK;
      cullCam.bottom -= SHADOW_SLACK;
      cullCam.top += SHADOW_SLACK;
      cullCam.updateProjectionMatrix();
      cullCam.updateMatrixWorld(true);
      if (viewCull) {
        this.shadowViewMark.mark(camera);
        this.cullShadow(cullCam, camera);
      } else {
        this.shadowViewMark.pos.set(Infinity, 0, 0);
        this.ensureShadowCapacity(mesh.maxInstanceCount);
        mesh.perObjectFrustumCulled = true;
        bm._visibilityChanged = true;
        proto.onBeforeRender.call(mesh, renderer, null as unknown as THREE.Scene, cullCam, geometry, depthMaterial, group);
        mesh.perObjectFrustumCulled = false;
        // three wrote one id per entry from slot 0: into run form, one instance each.
        const s = this.shadow;
        const d = s.indirect.image.data as Uint32Array;
        for (let i = bm._multiDrawCount - 1; i >= 0; i--) {
          d[s.half + i] = d[i];
          s.inst[i] = this.noShadow[d[i]] ? 0 : 1;
          d[i] = s.half + i;
        }
      }
      this.shadowDirty = false;
    };
  }

  // Pieces that stay for good, one draw for all of them.
  static fixed(material: THREE.Material, pieces: THREE.BufferGeometry[]): THREE.BatchedMesh {
    const sum = (n: (g: THREE.BufferGeometry) => number) => pieces.reduce((t, g) => t + n(g), 0);
    const b = new CityBatch(material, false, false, { vertices: sum((g) => g.attributes.position.count), indices: sum((g) => g.index!.count) });
    for (const g of pieces) b.add(b.bespoke(g), scratchM.identity(), null);
    b.bm._matricesTexture.needsUpdate = b.bm._colorsTexture!.needsUpdate = true;
    return b.mesh;
  }

  // view = the main list's instances whose sphere (+ VIEW_PAD) touches the camera's frustum widened by VIEW_ANGLE, in
  // runs ordered as the main list.
  private cullView(camera: THREE.Camera) {
    const pl = this.viewPl;
    viewPlanes(camera, pl);
    // Only the streamed city has a shortened fog range. Keep the main
    // camera's far plane for the horizon, sky and navigation markers.
    if ((camera as THREE.PerspectiveCamera).far > this.viewDepth) {
      const e = camera.matrixWorld.elements;
      pl[19] = this.viewDepth - (pl[16] * e[12] + pl[17] * e[13] + pl[18] * e[14]);
    }
    const ax = pl[0], ay = pl[1], az = pl[2], aw = pl[3], bx = pl[4], by = pl[5], bz = pl[6], bw = pl[7];
    const cx = pl[8], cy = pl[9], cz = pl[10], cw = pl[11], dx = pl[12], dy = pl[13], dz = pl[14], dw = pl[15];
    const ex = pl[16], ey = pl[17], ez = pl[18], ew = pl[19], fx = pl[20], fy = pl[21], fz = pl[22], fw = pl[23];
    const main = this.main;
    let view = this.view;
    const ids = main.indirect.image.data as Uint32Array;
    const vids = view.indirect.image.data as Uint32Array;
    const slot = this.viewSlot;
    for (let k = view.half; k < view.idEnd; k++) slot[vids[k]] = -1;
    const { starts, counts } = main;
    const sp = this.spheres;
    const gone = this.hiddenIds;
    const skip = (this.viewSkips = CityBatch.skipHidden);
    const count = main.count;
    visCapacity(count);
    let n = 0;
    for (let i = 0; i < count; i++) {
      const id = ids[i];
      if (skip && gone[id]) continue;
      const o = id * 4;
      const x = sp[o], y = sp[o + 1], z = sp[o + 2], r = -sp[o + 3] - VIEW_PAD;
      if (
        ax * x + ay * y + az * z + aw < r ||
        bx * x + by * y + bz * z + bw < r ||
        cx * x + cy * y + cz * z + cw < r ||
        dx * x + dy * y + dz * z + dw < r ||
        ex * x + ey * y + ez * z + ew < r ||
        fx * x + fy * y + fz * z + fw < r
      ) continue;
      if (this.boxOutside(id, x, y, z)) continue;
      visIds[n] = id;
      visStart[n] = starts[i];
      visCount[n++] = counts[i];
    }
    // Sized by what is in view, with room for viewAdd: its texture goes up whole at every change.
    if (n * 2 > view.half || (n * 16 < view.half && view.half > VIEW_MIN)) {
      view.indirect.dispose();
      this.view = view = runList(Math.max(VIEW_MIN, Math.ceil(Math.sqrt(n * 4)) ** 2));
      this.viewUploaded = false;
    }
    const changed = this.build(view, n, true);
    this.viewStale = false;
    this.singles = this.idle = 0;
    this.regroupAfter = 12;
    // Same instances in the same slots (maybe fewer runs): the texture is still right. Else the whole texture goes up:
    // it is small, and three's row-range path costs more (it reads GL state back per texture).
    if (!changed && this.viewUploaded) return;
    view.indirect.needsUpdate = true;
    this.viewUploaded = true;
  }

  // Thin walls, long strips of terrain and flattened return lots have
  // large spheres. Reject only when the whole box also misses a plane
  // of the widened frustum. The independent shadow volume is unchanged.
  private boxOutside(id: number, x: number, y: number, z: number) {
    const e = this.extents, k = id * 3;
    const a = e[k], b = e[k + 1], c = e[k + 2];
    const pl = this.viewPl;
    for (let j = 0; j < 24; j += 4) {
      const nx = pl[j], ny = pl[j + 1], nz = pl[j + 2];
      const d = nx * x + ny * y + nz * z + pl[j + 3] + VIEW_PAD;
      if (d < 0 && d + Math.abs(nx) * a + Math.abs(ny) * b + Math.abs(nz) * c < -.002) return true;
    }
    return false;
  }

  // Shown at all (its tile, tier and range), whatever hides it.
  listed(id: number) {
    return this.slotOf[id] >= 0;
  }

  // Behind the houses in front (occlusion.ts). It leaves the view list with the next cull; drawing it until then is
  // cheaper than a change to the list. Back in sight it returns at once.
  hide(id: number) {
    this.hiddenIds[id] = 1;
    if (this.viewSlot[id] >= 0) this.idle++;
  }

  reveal(id: number) {
    if (!this.hiddenIds[id]) return;
    this.hiddenIds[id] = 0;
    const at = this.slotOf[id];
    if (at >= 0 && !this.viewStale && this.viewSlot[id] < 0) this.viewAdd(id, this.main.starts[at], this.main.counts[at]);
  }

  // A main-list instance just shown: into the view list if it is in the frustum that list was culled with.
  private viewAdd(id: number, start: number, count: number) {
    const pl = this.viewPl;
    const sp = this.spheres;
    const o = id * 4;
    const r = -sp[o + 3] - VIEW_PAD;
    for (let k = 0; k < 24; k += 4) if (pl[k] * sp[o] + pl[k + 1] * sp[o + 1] + pl[k + 2] * sp[o + 2] + pl[k + 3] < r) return;
    if (this.boxOutside(id, sp[o], sp[o + 1], sp[o + 2])) return;
    const view = this.view;
    const at = view.idEnd;
    if (at >= 2 * view.half) {
      this.viewStale = true; // no id slot left before the next cull: cull now
      return;
    }
    // A run of its own, after the others.
    this.singles++;
    const run = view.count++;
    const ids = view.indirect.image.data as Uint32Array;
    view.starts[run] = start;
    view.counts[run] = count;
    view.inst[run] = 1;
    ids[run] = at;
    ids[at] = id;
    view.idEnd++;
    this.viewSlot[id] = at;
    this.viewRun[id] = run;
    view.indirect.needsUpdate = true;
  }

  // Out of its run (the run's last instance takes its slot); an emptied run is replaced by the last run.
  private viewRemove(id: number) {
    const view = this.view;
    const at = this.viewSlot[id];
    if (at < 0) return;
    const ids = view.indirect.image.data as Uint32Array;
    const slot = this.viewSlot;
    const runOf = this.viewRun;
    const r = runOf[id];
    const end = ids[r] + --view.inst[r];
    if (at !== end) slot[(ids[at] = ids[end])] = at;
    slot[id] = -1;
    if (view.inst[r] === 0) {
      const last = --view.count;
      if (r !== last) {
        view.starts[r] = view.starts[last];
        view.counts[r] = view.counts[last];
        view.inst[r] = view.inst[last];
        ids[r] = ids[last];
        for (let k = ids[r], e = k + view.inst[r]; k < e; k++) runOf[ids[k]] = r;
      }
    }
    view.indirect.needsUpdate = true;
  }

  // Fills `list` with the n instances in the vis* scratch: one run per geometry (one per instance when not grouped),
  // runs in the order of their first instance, each run's ids in list order. Returns whether the texture changed.
  private build(list: RunList, n: number, isView: boolean): boolean {
    const info = this.bm._instanceInfo;
    const grouped = this.grouped;
    const ids = list.indirect.image.data as Uint32Array;
    const { starts, counts, inst, half } = list;
    if (grouped && geoStamp.length < this.bm._geometryInfo.length) {
      const len = this.bm._geometryInfo.length * 2;
      geoRun = new Int32Array(len);
      geoStamp = new Int32Array(len);
    }
    epoch++;
    let runs = 0;
    for (let v = 0; v < n; v++) {
      let r: number;
      const g = grouped ? info[visIds[v]].geometryIndex : 0;
      if (grouped && geoStamp[g] === epoch) r = geoRun[g];
      else {
        r = runs++;
        starts[r] = visStart[v];
        counts[r] = visCount[v];
        inst[r] = 0;
        if (grouped) {
          geoStamp[g] = epoch;
          geoRun[g] = r;
        }
      }
      inst[r]++;
      visRun[v] = r;
    }
    let changed = false;
    let at = half;
    for (let r = 0; r < runs; r++) {
      if (ids[r] !== at) {
        ids[r] = at;
        changed = true;
      }
      runFill[r] = at;
      at += inst[r];
    }
    const slot = this.viewSlot;
    const runOf = this.viewRun;
    for (let v = 0; v < n; v++) {
      const r = visRun[v];
      const k = runFill[r]++;
      const id = visIds[v];
      if (ids[k] !== id) {
        ids[k] = id;
        changed = true;
      }
      if (isView) {
        slot[id] = k;
        runOf[id] = r;
      }
    }
    list.count = runs;
    list.idEnd = at;
    return changed;
  }

  // Run lists are rebuilt whole when grouping is switched (A/B).
  private regroup(renderer: THREE.WebGLRenderer) {
    const grouped = CityBatch.instanced;
    if (grouped) enableRunDraws(renderer);
    if (grouped === this.grouped) return;
    this.grouped = grouped;
    this.viewStale = true;
    this.shadowPos.set(Infinity, 0, 0);
  }

  // The ID texture uploads in full on a changed strip. On Low, grow it to
  // cover the actual casters, not every tile held for the next few streets.
  // Called with the old shadow list bound, before writing its replacement.
  private ensureShadowCapacity(n: number) {
    const prev = this.shadow;
    if (n <= prev.starts.length) return;
    const next = runList(Math.min(this.mesh.maxInstanceCount, Math.max(n * 2, prev.starts.length * 2)));
    this.use(next);
    this.shadow = next;
    prev.indirect.dispose();
  }

  // The shadow list: main-list instances inside the shadow box `box` whose shadow can land in view. A caster's sphere
  // swept along the light through the box's whole depth (+ VIEW_PAD) misses the camera's widened frustum if it starts
  // and ends outside the same plane; its shadow then falls only where the camera doesn't look.
  private cullShadow(box: THREE.OrthographicCamera, camera: THREE.Camera) {
    viewPlanes(camera, planes);
    framePlanes(scratchM.multiplyMatrices(box.projectionMatrix, box.matrixWorldInverse), boxPlanes);
    const me = box.matrixWorld.elements; // the shadow camera looks down its -z, along the light
    const len = Math.hypot(me[8], me[9], me[10]);
    const reach = box.far - box.near;
    for (let k = 0; k < 6; k++) sweep[k] = (-(planes[k * 4] * me[8] + planes[k * 4 + 1] * me[9] + planes[k * 4 + 2] * me[10]) / len) * reach;
    const main = this.main;
    const ids = main.indirect.image.data as Uint32Array;
    const sp = this.spheres;
    visCapacity(main.count);
    let n = 0;
    outer: for (let i = 0; i < main.count; i++) {
      const id = ids[i];
      if (this.noShadow[id]) continue;
      const o = id * 4;
      const x = sp[o], y = sp[o + 1], z = sp[o + 2], r = sp[o + 3];
      for (let k = 0; k < 24; k += 4) {
        const nx = boxPlanes[k], ny = boxPlanes[k + 1], nz = boxPlanes[k + 2];
        const d = nx * x + ny * y + nz * z + boxPlanes[k + 3];
        if (d < -r) continue outer;
        if (this.compactShadows && d < 0) {
          const e = this.extents, j = id * 3;
          if (d + Math.abs(nx) * e[j] + Math.abs(ny) * e[j + 1] + Math.abs(nz) * e[j + 2] < -.002) continue outer;
        }
      }
      const rv = -r - VIEW_PAD;
      for (let k = 0; k < 6; k++) {
        const d = planes[k * 4] * x + planes[k * 4 + 1] * y + planes[k * 4 + 2] * z + planes[k * 4 + 3];
        if (d < rv && d + sweep[k] < rv) continue outer;
      }
      visIds[n] = id;
      visStart[n] = main.starts[i];
      visCount[n++] = main.counts[i];
    }
    this.ensureShadowCapacity(n);
    const shadow = this.shadow;
    if (this.build(shadow, n, false)) shadow.indirect.needsUpdate = true;
    this.bm._multiDrawCount = shadow.count;
  }

  // Batches sit at the origin unmoved, so instance translations are world positions.
  private sortNearFirst(cx: number, cy: number, cz: number) {
    this.sortedAt.set(cx, cy, cz);
    const bm = this.bm;
    const list = this.main;
    const n = list.count;
    if (n < 2) return;
    if (sortKey.length < n) {
      sortKey = new Uint8Array(n * 2);
      sortStarts = new Int32Array(n * 2);
      sortCounts = new Int32Array(n * 2);
      sortIds = new Uint32Array(n * 2);
    }
    const { starts, counts } = list;
    const ids = list.indirect.image.data as Uint32Array;
    const m = bm._matricesTexture.image.data as Float32Array;
    hist.fill(0);
    for (let i = 0; i < n; i++) {
      const o = ids[i] * 16;
      const dx = m[o + 12] - cx, dy = m[o + 13] - cy, dz = m[o + 14] - cz;
      const b = Math.min(SORT_BUCKETS - 1, Math.floor(Math.sqrt(dx * dx + dy * dy + dz * dz) / SORT_STEP));
      sortKey[i] = b;
      hist[b]++;
    }
    for (let b = 0, at = 0; b < SORT_BUCKETS; b++) {
      const c = hist[b];
      hist[b] = at;
      at += c;
    }
    for (let i = 0; i < n; i++) {
      const p = hist[sortKey[i]]++;
      sortStarts[p] = starts[i];
      sortCounts[p] = counts[i];
      sortIds[p] = ids[i];
    }
    starts.set(sortStarts.subarray(0, n));
    counts.set(sortCounts.subarray(0, n));
    ids.set(sortIds.subarray(0, n));
    for (let p = 0; p < n; p++) this.slotOf[ids[p]] = p;
    this.mainChanged = this.viewStale = true;
  }

  private listAdd(id: number) {
    const list = this.main;
    const info = this.bm._geometryInfo[this.bm._instanceInfo[id].geometryIndex];
    const n = list.count++;
    list.starts[n] = info.start * this.mesh.geometry.index!.array.BYTES_PER_ELEMENT; // multi-draw starts are in bytes
    list.counts[n] = info.count;
    (list.indirect.image.data as Uint32Array)[n] = id;
    this.slotOf[id] = n;
    if (this.current === list) this.bm._multiDrawCount = list.count;
    this.mainChanged = this.shadowDirty = true;
    if (!this.viewStale && !(this.viewSkips && this.hiddenIds[id])) this.viewAdd(id, list.starts[n], list.counts[n]);
  }

  private listRemove(id: number) {
    const list = this.main;
    const at = this.slotOf[id];
    if (at < 0) return;
    const last = --list.count;
    const ids = list.indirect.image.data as Uint32Array;
    if (at !== last) {
      list.starts[at] = list.starts[last];
      list.counts[at] = list.counts[last];
      ids[at] = ids[last];
      this.slotOf[ids[at]] = at;
    }
    this.slotOf[id] = -1;
    if (this.current === list) this.bm._multiDrawCount = list.count;
    this.mainChanged = this.shadowDirty = true;
    if (!this.viewStale) this.viewRemove(id);
  }

  // From the instances' visibility: after the arrays were reallocated or the index type may have changed.
  private rebuildMain() {
    const info = this.bm._instanceInfo;
    if (this.slotOf.length < this.mesh.maxInstanceCount) this.slotOf = new Int32Array(this.mesh.maxInstanceCount);
    this.slotOf.fill(-1);
    this.main.count = 0;
    this.viewStale = true;
    // A resize can change byte offsets from 16 to 32 bit. Don't reuse an
    // old shadow list for SHADOW_VIS_FRAMES, even when the sun is static.
    this.shadowDirty = true;
    this.shadowAge = SHADOW_VIS_FRAMES;
    for (let i = 0; i < info.length; i++) if (info[i].active && info[i].visible) this.listAdd(i);
    this.sortedAt.set(Infinity, 0, 0);
  }

  // The main list is BatchedMesh's own. Run lists grow independently after a regrow.
  private lists() {
    const bm = this.bm;
    this.main = { starts: bm._multiDrawStarts, counts: bm._multiDrawCounts, count: bm._multiDrawCount, indirect: bm._indirectTexture };
    this.shadow?.indirect.dispose();
    this.shadow = runList(this.compactShadows ? VIEW_MIN : this.mesh.maxInstanceCount);
    this.view?.indirect.dispose();
    this.view = runList(VIEW_MIN);
    this.viewUploaded = false;
    this.viewSlot = new Int32Array(this.mesh.maxInstanceCount).fill(-1);
    this.viewRun = new Int32Array(this.mesh.maxInstanceCount);
    if (this.spheres.length < this.mesh.maxInstanceCount * 4) {
      const sp = new Float32Array(this.mesh.maxInstanceCount * 4);
      sp.set(this.spheres);
      this.spheres = sp;
      const box = new Float32Array(this.mesh.maxInstanceCount * 3);
      box.set(this.extents);
      this.extents = box;
      const gone = new Uint8Array(this.mesh.maxInstanceCount);
      gone.set(this.hiddenIds);
      this.hiddenIds = gone;
      const lit = new Uint8Array(this.mesh.maxInstanceCount);
      lit.set(this.noShadow);
      this.noShadow = lit;
    }
    this.current = this.main;
    this.shadowDirty = true;
    this.shadowPos.set(Infinity, 0, 0); // the new shadow list is empty: rebuild on the next shadow pass
    this.rebuildMain();
  }

  private use(list: DrawList) {
    if (list === this.current) return;
    const bm = this.bm;
    if (this.current === this.shadow) this.shadow.count = bm._multiDrawCount;
    bm._multiDrawStarts = list.starts;
    bm._multiDrawCounts = list.counts;
    bm._multiDrawCount = list.count;
    bm._indirectTexture = list.indirect;
    this.current = list;
  }

  // A kit module's geometry id, added on first use.
  kit(geo: THREE.BufferGeometry): number {
    let id = this.kitIds.get(geo);
    if (id === undefined) {
      this.fit(geo.attributes.position.count, geo.index!.count);
      this.kitIds.set(geo, (id = this.holdIndex(this.mesh.addGeometry(packed(geo)))));
      this.kitVertices += geo.attributes.position.count;
      this.kitIndices += geo.index!.count;
    }
    return id;
  }

  // A bespoke geometry id: a free slot of its size, else a new one.
  bespoke(geo: THREE.BufferGeometry): number {
    const v = this.round ? slotSize(geo.attributes.position.count, this.fineSlots) : geo.attributes.position.count;
    const i = this.round ? slotSize(geo.index!.count, this.fineSlots) : geo.index!.count;
    const key = `${v}:${i}`;
    const id = this.free.get(key)?.pop();
    if (id !== undefined) return this.holdIndex(this.mesh.setGeometryAt(id, packed(geo)));
    this.fit(v, i);
    const nid = this.holdIndex(this.mesh.addGeometry(packed(geo), v, i));
    this.slotKey.set(nid, key);
    return nid;
  }

  // The bespoke slot's instance is gone (removed first); the slot waits for the next geometry of its size.
  release(geometryId: number) {
    const key = this.slotKey.get(geometryId)!;
    let list = this.free.get(key);
    if (!list) this.free.set(key, (list = []));
    list.push(geometryId);
  }

  add(geometryId: number, matrix: THREE.Matrix4, color: THREE.Color | null, castsShadow = true): number {
    const mesh = this.mesh;
    mesh.getBoundingSphereAt(geometryId, scratchS)!.applyMatrix4(matrix); // before the view list sees the instance
    mesh.getBoundingBoxAt(geometryId, scratchBox)!.applyMatrix4(matrix);
    let id = this.freeIds.pop();
    if (id === undefined) {
      if (mesh.instanceCount >= mesh.maxInstanceCount) this.growInstances(Math.ceil(mesh.maxInstanceCount * GROW));
      id = mesh.addInstance(geometryId);
      this.setSphere(id);
      this.listAdd(id); // addInstance shows it without going through setVisibleAt
    } else {
      mesh.setGeometryIdAt(id, geometryId);
      this.setSphere(id);
      mesh.setVisibleAt(id, true);
      if (!color || !this.tints) color = WHITE; // the old tint is still there
    }
    mesh.setMatrixAt(id, matrix);
    this.rows.add(Math.floor((id * 4) / this.bm._matricesTexture.image.width));
    if (color && this.tints) mesh.setColorAt(id, color); // else a fresh id: addInstance wrote white
    this.setFade(id, 1); // a reused id may still hold a fade
    this.noShadow[id] = castsShadow ? 0 : 1;
    return id;
  }

  private setSphere(id: number) {
    this.hiddenIds[id] = 0; // drawn until found hidden
    const sp = this.spheres;
    sp[id * 4] = scratchS.center.x;
    sp[id * 4 + 1] = scratchS.center.y;
    sp[id * 4 + 2] = scratchS.center.z;
    sp[id * 4 + 3] = scratchS.radius;
    const { min, max } = scratchBox;
    const { x, y, z } = scratchS.center;
    this.extents[id * 3] = Math.max(x - min.x, max.x - x);
    this.extents[id * 3 + 1] = Math.max(y - min.y, max.y - y);
    this.extents[id * 3 + 2] = Math.max(z - min.z, max.z - z);
  }

  // The instance's LOD fade (colour alpha): 1 opaque; 0..1 fading in, -1..0 fading out (dithered complementarily).
  setFade(id: number, a: number) {
    const colors = this.bm._colorsTexture!;
    colors.image.data![id * 4 + 3] = a;
    this.colorRows.add(Math.floor(id / colors.image.width));
  }

  remove(id: number) {
    this.mesh.setVisibleAt(id, false);
    this.freeIds.push(id);
  }

  get live() {
    return this.mesh.instanceCount - this.freeIds.length;
  }

  // Keep streaming headroom for bespoke slots. Where the kit size is
  // known, those permanent parts only need space for the remaining modules. RESERVE: menus and driving fill up to twice
  // what the ring a drive starts from needs.
  reserve() {
    if (this.room) return;
    const m = this.mesh;
    if (m.instanceCount * GROW > m.maxInstanceCount) this.growInstances(Math.ceil(m.instanceCount * GROW));
    const usedV = this.bm._nextVertexStart;
    const usedI = this.bm._nextIndexStart;
    const target = (used: number, kit: number, current: number, all?: number) => {
      const wanted = all === undefined ? Math.max(current, used * RESERVE) : Math.max(all, kit) + (used - kit) * RESERVE;
      return Math.max(used, Math.ceil(wanted));
    };
    const maxV = usedV + m.unusedVertexCount;
    const maxI = usedI + m.unusedIndexCount;
    const v = target(usedV, this.kitVertices, maxV, this.capacity?.vertices);
    const i = target(usedI, this.kitIndices, maxI, this.capacity?.indices);
    if (v !== maxV || i !== maxI) {
      m.setGeometrySize(v, i);
      this.grows++;
      this.rebuildMain(); // the index may have switched to 32 bit
    }
  }

  // STAGED: the indices of a geometry just written, which the batch queued for the buffer in use, wait here.
  private held: { start: number; count: number }[] = [];
  private otherIndex: THREE.BufferAttribute | null = null; // over the same array; its updateRanges are what it lacks
  private holdIndex(geometryId: number): number {
    if (!STAGED) return geometryId;
    const index = this.mesh.geometry.index!;
    this.held.push(index.updateRanges.pop()!);
    index.version--;
    return geometryId;
  }

  private turnIndex() {
    const { geometry } = this.mesh;
    const last = geometry.index!;
    // Else the batch hasn't been drawn since the last turn.
    if (!this.otherIndex || !last.updateRanges.length) {
      geometry.index = this.otherIndex ?? new THREE.BufferAttribute(last.array, 1);
      this.otherIndex = last;
    }
    for (const index of [geometry.index!, this.otherIndex]) for (const { start, count } of this.held) index.addUpdateRange(start, count);
    geometry.index!.needsUpdate = true;
    this.held = [];
  }

  // Uploads only the touched texture rows; a texture the GPU hasn't seen yet (new, or regrown) goes up whole.
  // shown: geometry written since the last time may be drawn from now on.
  flush(renderer: THREE.WebGLRenderer, shown = true) {
    fillUploads(renderer);
    this.trackFill();
    if (shown && this.held.length) this.turnIndex();
    upload(renderer, this.bm._matricesTexture, this.rows, 4);
    upload(renderer, this.bm._colorsTexture!, this.colorRows, 4);
  }

  // The geometry's buffers, replaced by every resize.
  private tracked: THREE.BufferGeometry | null = null;
  private trackFill() {
    const { geometry } = this.mesh;
    if (this.tracked === geometry || !geometry.index) return;
    this.tracked = geometry;
    this.otherIndex = null;
    const { bm } = this;
    const track = (attr: () => THREE.BufferAttribute, used: () => number) => {
      filled.set(attr().array, () => {
        attr().clearUpdateRanges(); // they go with it
        return used();
      });
    };
    for (const attr of Object.values(geometry.attributes) as THREE.BufferAttribute[]) track(() => attr, () => bm._nextVertexStart * attr.itemSize);
    track(() => geometry.index!, () => bm._nextIndexStart);
  }

  private fit(v: number, i: number) {
    const m = this.mesh;
    if (m.unusedVertexCount >= v && m.unusedIndexCount >= i) return;
    const maxV = this.bm._nextVertexStart + m.unusedVertexCount;
    const maxI = this.bm._nextIndexStart + m.unusedIndexCount;
    m.setGeometrySize(
      Math.ceil(Math.max(maxV * GROW, this.bm._nextVertexStart + v)),
      Math.ceil(Math.max(maxI * GROW, this.bm._nextIndexStart + i)),
    );
    this.grows++;
    this.rebuildMain(); // the index may have switched to 32 bit
  }

  private growInstances(n: number) {
    this.use(this.main);
    this.mesh.setInstanceCount(n);
    this.lists();
    // The regrown textures start at version 0, which three never uploads until something writes to them.
    this.bm._matricesTexture.needsUpdate = true;
    this.bm._colorsTexture!.needsUpdate = true;
    this.rows.clear();
    this.colorRows.clear();
    this.grows++;
  }
}

function upload(renderer: THREE.WebGLRenderer, tex: THREE.DataTexture, rows: Set<number>, components: number) {
  if (!rows.size) return;
  // Ranges on a texture's first upload would leave the rest of it empty. Pending ranges of a frame the batch wasn't
  // drawn in stay queued.
  if ((renderer.properties.get(tex) as { __version?: number }).__version === undefined) tex.clearUpdateRanges();
  else {
    const width = tex.image.width * components;
    for (const r of rows) tex.addUpdateRange(r * width, width);
  }
  tex.needsUpdate = true;
  rows.clear();
}

const WHITE = new THREE.Color(1, 1, 1);
const scratchV = new THREE.Vector3();
const scratchM = new THREE.Matrix4();
const scratchS = new THREE.Sphere();
const scratchBox = new THREE.Box3();
const frustum = new THREE.Frustum();
const planes = new Float64Array(24);
const scratchQ = new THREE.Quaternion();
const boxPlanes = new Float64Array(24);
const sweep = new Float64Array(6);

// A frustum's planes (inward normal x, y, z, constant) into out.
function framePlanes(projView: THREE.Matrix4, out: Float64Array) {
  const pe = frustum.setFromProjectionMatrix(projView).planes;
  for (let k = 0; k < 6; k++) {
    out[k * 4] = pe[k].normal.x;
    out[k * 4 + 1] = pe[k].normal.y;
    out[k * 4 + 2] = pe[k].normal.z;
    out[k * 4 + 3] = pe[k].constant;
  }
}

// The camera's frustum planes, a symmetric perspective projection widened by VIEW_ANGLE on every side (anything else
// as it is).
function viewPlanes(camera: THREE.Camera, out: Float64Array) {
  scratchM.copy(camera.projectionMatrix);
  const pm = scratchM.elements;
  if (pm[11] === -1 && pm[8] === 0 && pm[9] === 0) {
    pm[0] = 1 / Math.tan(Math.atan(1 / pm[0]) + VIEW_ANGLE);
    pm[5] = 1 / Math.tan(Math.atan(1 / pm[5]) + VIEW_ANGLE);
  }
  framePlanes(scratchM.multiply(camera.matrixWorldInverse), out);
}

// Where a camera was when a list was culled against it with the VIEW_ANGLE / VIEW_PAD slack.
class ViewMark {
  readonly pos = new THREE.Vector3(Infinity, 0, 0);
  private readonly quat = new THREE.Quaternion();
  private readonly proj = new THREE.Matrix4();
  // The part of the slack the camera has used up since; past 1 the list no longer holds.
  used(camera: THREE.Camera) {
    const e = camera.matrixWorld.elements;
    const far = this.pos.distanceTo(scratchV.set(e[12], e[13], e[14])) / VIEW_PAD;
    if (far > 1) return far;
    // A wider field of view (the chase camera's speed zoom changes it every frame) uses up the angle like a turn.
    const p = camera.projectionMatrix.elements, q = this.proj.elements;
    let grow = 0;
    for (let k = 0; k < 16; k++) {
      if (p[k] === q[k]) continue;
      if ((k !== 0 && k !== 5) || p[11] !== -1) return Infinity;
      grow = Math.max(grow, Math.atan(1 / p[k]) - Math.atan(1 / q[k]));
    }
    return Math.max(far, (this.quat.angleTo(scratchQ.setFromRotationMatrix(camera.matrixWorld)) + grow) / (VIEW_ANGLE / 2));
  }
  mark(camera: THREE.Camera) {
    const e = camera.matrixWorld.elements;
    this.pos.set(e[12], e[13], e[14]);
    this.quat.setFromRotationMatrix(camera.matrixWorld);
    this.proj.copy(camera.projectionMatrix);
  }
}
// View / shadow list slack: culled against the camera's frustum widened by VIEW_ANGLE on each side, spheres grown by
// VIEW_PAD; redone once the camera has moved VIEW_PAD or turned (plus widened its fov) by half of VIEW_ANGLE (widening a
// side by an angle tilts its plane by a bit less than that at the frustum's top and bottom, ~cos(half the fov) of it).
const VIEW_ANGLE = (2.6 * Math.PI) / 180;
const VIEW_PAD = 2; // m
// Past this much of the slack a batch may cull early if no other has this frame: else they all come due in the same one.
const CULL_EARLY = 0.5;
