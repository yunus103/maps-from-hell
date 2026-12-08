import * as THREE from 'three';

// One BatchedMesh of the city whose capacity is reused as tiles stream in and out:
// - removed instances are only hidden and their ids kept on our own stack for the next add: BatchedMesh's own free
//   list sorts itself on every addInstance, which with thousands of freed ids cost ~0.1 ms per insert;
// - kit module geometry is added once and kept; a tile's own (bespoke) geometry goes into slots rounded up to a
//   power of two, rewritten in place with setGeometryAt when a later tile needs a slot of that size, so the
//   vertex buffers never need optimize() (a full copy + upload);
// - when there is no free id or slot the batch grows by GROW (setInstanceCount / setGeometrySize: a reallocation
//   and full upload of that buffer, so rare: the spawn ring sizes it, reserve() adds streaming headroom once);
// - instance matrices and colours upload only the texture rows touched this frame (flush()).
// Draw lists: the chunk culling in cityMap.ts already does the view work, so the main passes neither cull nor sort
// per instance: their list is kept in step with setVisibleAt (append on show, swap-remove on hide) instead of being
// rebuilt over every instance whenever anything changed (~0.5 ms/frame while driving, fades change something nearly
// every frame). Shadow casters cull per instance in the shadow pass only (its camera covers ~85 m, far less than what
// is shown), into a second list swapped in for that pass; it is redone only when visibility or its camera changed.
const GROW = 1.5;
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

const slotSize = (n: number) => 2 ** Math.ceil(Math.log2(Math.max(n, MIN_SLOT)));

export class CityBatch {
  readonly mesh: THREE.BatchedMesh;
  grows = 0;
  private readonly bm: Internals;
  private readonly kitIds = new Map<THREE.BufferGeometry, number>();
  private readonly free = new Map<string, number[]>(); // slot size key → bespoke geometry ids without an instance
  private readonly slotKey = new Map<number, string>();
  private readonly rows = new Set<number>(); // matrices texture rows written since the last flush
  private readonly colorRows = new Set<number>();
  private readonly freeIds: number[] = [];
  private main!: DrawList; // BatchedMesh's own arrays; count is ours (kept by show/hide)
  private shadow!: DrawList;
  private current!: DrawList;
  private slotOf = new Int32Array(0); // instance id → index in the main list, -1 = not in it
  private mainChanged = true;
  private shadowDirty = true;
  private readonly shadowPos = new THREE.Vector3(Infinity, 0, 0);
  private readonly shadowQuat = new THREE.Quaternion();
  private readonly shadowProj = new THREE.Matrix4();
  private shadowAge = 0; // shadow passes since the shadow list was built
  private readonly sortedAt = new THREE.Vector3(Infinity, 0, 0);

  // tints: per-instance colours apply (else every instance stays white). round: bespoke geometry into reusable
  // power-of-two slots (streaming); false = exact sizes (one-shot build).
  constructor(material: THREE.Material, private readonly tints: boolean, private readonly round: boolean, instances = 1024, verts = 4096, indices = 8192) {
    const mesh = (this.mesh = new THREE.BatchedMesh(instances, verts, indices, material));
    this.bm = mesh as unknown as Internals;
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
    mesh.onBeforeRender = (_renderer, _scene, camera) => {
      this.use(this.main);
      const e = camera.matrixWorld.elements;
      if (!material.transparent && this.sortedAt.distanceToSquared(scratchV.set(e[12], e[13], e[14])) >= SORT_MOVE ** 2) this.sortNearFirst(e[12], e[13], e[14]);
      if (!this.mainChanged) return;
      this.main.indirect.needsUpdate = true;
      this.mainChanged = false;
    };
    mesh.onBeforeShadow = (renderer, _object, _camera, shadowCamera, geometry, depthMaterial, group) => {
      this.use(this.shadow);
      this.shadowAge++;
      const cam = shadowCamera as THREE.OrthographicCamera;
      const moved =
        cam.position.distanceToSquared(this.shadowPos) > (SHADOW_SLACK / 2) ** 2 ||
        cam.quaternion.angleTo(this.shadowQuat) > 0.002 ||
        !cam.projectionMatrix.equals(this.shadowProj);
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
      mesh.perObjectFrustumCulled = true;
      bm._visibilityChanged = true;
      proto.onBeforeRender.call(mesh, renderer, null as unknown as THREE.Scene, cullCam, geometry, depthMaterial, group);
      mesh.perObjectFrustumCulled = false;
      this.shadowDirty = false;
    };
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
    this.mainChanged = true;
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
  }

  // From the instances' visibility: after the arrays were reallocated or the index type may have changed.
  private rebuildMain() {
    const info = this.bm._instanceInfo;
    if (this.slotOf.length < this.mesh.maxInstanceCount) this.slotOf = new Int32Array(this.mesh.maxInstanceCount);
    this.slotOf.fill(-1);
    this.main.count = 0;
    for (let i = 0; i < info.length; i++) if (info[i].active && info[i].visible) this.listAdd(i);
    this.sortedAt.set(Infinity, 0, 0);
  }

  // The main list is BatchedMesh's own; the shadow list a second set of the same size (new after a regrow).
  private lists() {
    const bm = this.bm;
    this.main = { starts: bm._multiDrawStarts, counts: bm._multiDrawCounts, count: bm._multiDrawCount, indirect: bm._indirectTexture };
    this.shadow?.indirect.dispose();
    bm._initIndirectTexture();
    const n = this.main.starts.length;
    this.shadow = { starts: new Int32Array(n), counts: new Int32Array(n), count: 0, indirect: bm._indirectTexture };
    bm._indirectTexture = this.main.indirect;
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
      this.kitIds.set(geo, (id = this.mesh.addGeometry(geo)));
    }
    return id;
  }

  // A bespoke geometry id: a free slot of its size, else a new one.
  bespoke(geo: THREE.BufferGeometry): number {
    const v = this.round ? slotSize(geo.attributes.position.count) : geo.attributes.position.count;
    const i = this.round ? slotSize(geo.index!.count) : geo.index!.count;
    const key = `${v}:${i}`;
    const id = this.free.get(key)?.pop();
    if (id !== undefined) return this.mesh.setGeometryAt(id, geo);
    this.fit(v, i);
    const nid = this.mesh.addGeometry(geo, v, i);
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

  add(geometryId: number, matrix: THREE.Matrix4, color: THREE.Color | null): number {
    const mesh = this.mesh;
    let id = this.freeIds.pop();
    if (id === undefined) {
      if (mesh.instanceCount >= mesh.maxInstanceCount) this.growInstances(Math.ceil(mesh.maxInstanceCount * GROW));
      id = mesh.addInstance(geometryId);
      this.listAdd(id); // addInstance shows it without going through setVisibleAt
    } else {
      mesh.setGeometryIdAt(id, geometryId);
      mesh.setVisibleAt(id, true);
      if (!color || !this.tints) color = WHITE; // the old tint is still there
    }
    mesh.setMatrixAt(id, matrix);
    this.rows.add(Math.floor((id * 4) / this.bm._matricesTexture.image.width));
    if (color && this.tints) mesh.setColorAt(id, color); // else a fresh id: addInstance wrote white
    this.setFade(id, 1); // a reused id may still hold a fade
    return id;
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

  // Headroom for streaming after the spawn ring is in: what is used now × GROW, once.
  reserve() {
    const m = this.mesh;
    if (m.instanceCount * GROW > m.maxInstanceCount) this.growInstances(Math.ceil(m.instanceCount * GROW));
    const usedV = this.bm._nextVertexStart;
    const usedI = this.bm._nextIndexStart;
    if (usedV * GROW > usedV + m.unusedVertexCount || usedI * GROW > usedI + m.unusedIndexCount) {
      m.setGeometrySize(Math.ceil(Math.max(usedV * GROW, usedV + m.unusedVertexCount)), Math.ceil(Math.max(usedI * GROW, usedI + m.unusedIndexCount)));
      this.grows++;
      this.rebuildMain(); // the index may have switched to 32 bit
    }
  }

  // Uploads only the touched texture rows; a texture the GPU hasn't seen yet (new, or regrown) goes up whole.
  flush(renderer: THREE.WebGLRenderer) {
    upload(renderer, this.bm._matricesTexture, this.rows, 4);
    upload(renderer, this.bm._colorsTexture!, this.colorRows, 4);
  }

  private fit(v: number, i: number) {
    const m = this.mesh;
    if (m.unusedVertexCount >= v && m.unusedIndexCount >= i) return;
    const maxV = this.bm._nextVertexStart + m.unusedVertexCount;
    const maxI = this.bm._nextIndexStart + m.unusedIndexCount;
    m.setGeometrySize(Math.ceil(Math.max(maxV * GROW, this.bm._nextVertexStart + v)), Math.ceil(Math.max(maxI * GROW, this.bm._nextIndexStart + i)));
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
