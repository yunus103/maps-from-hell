// Textures over net/files.ts: three loads them through <img>, which knows no progress and no second try.
import { ImageLoader, RGBA_ASTC_4x4_Format, RGBA_ASTC_5x5_Format, RGBA_ASTC_6x6_Format, Texture, type Mesh, type MeshStandardMaterial, type WebGLRenderer } from 'three';
import { gltfLoader } from './gltf';
import { astcOf, decodeBitmap, freeImage, joinLater, loadBitmap, loadImage, takeAstc } from './net/files';
import { MOBILE } from './quality';

const viaImg = ImageLoader.prototype.load;
ImageLoader.prototype.load = function (url, onLoad, onProgress, onError) {
  if (/^(blob|data):/.test(url)) return viaImg.call(this, url, onLoad, onProgress, onError);
  loadImage(this.manager.resolveURL((this.path || '') + url)).then(onLoad, onError);
  return new Image(); // callers use the one onLoad gets
};

// Before the first texture is asked for.
let renderer: WebGLRenderer | null = null;
export function setupTextures(game: WebGLRenderer) {
  renderer = game;
  if (MOBILE && renderer.extensions.has('WEBGL_compressed_texture_astc')) takeAstc();
  const { domElement } = renderer;
  domElement.addEventListener('webglcontextlost', () => {
    for (const t of freed.keys()) t.dispose(); // while deleting is still a no-op: the next context doesn't know them
  });
  domElement.addEventListener('webglcontextrestored', () => {
    for (const refill of [...freed.values()]) joinLater(refill(), 'a texture after the lost context');
  });
}

// What a texture shows: an image, or mip levels as the GPU keeps them.
export type Picture = {
  image: unknown;
  mipmaps?: { data: Uint8Array; width: number; height: number }[];
  format?: number;
  generateMipmaps?: boolean;
  flipY?: boolean;
  isCompressedTexture?: boolean;
  isCompressedArrayTexture?: boolean;
};

// The GPU has its own copy of a picture, so ours goes as soon as that is made: together they are more than an iPhone
// lets a page have. Until a picture is there, and again after a lost context, the texture shows its `flat` stand-in.
// `load` must be able to bring the picture back. For textures of the game's renderer alone (the garage has another).
const freed = new Map<Texture, () => Promise<void>>();
function freeOnceUploaded(t: Texture, flat: Picture, load: () => Promise<Picture>) {
  const { image } = t;
  t.onUpdate = () => {
    t.onUpdate = null;
    Object.assign(t, flat);
    freeImage(image);
    freed.set(t, () => refill(t, flat, load));
  };
}

async function refill(t: Texture, flat: Picture, load: () => Promise<Picture>) {
  const picture = await load();
  freed.delete(t);
  t.dispose(); // it has another size now
  Object.assign(t, flat, picture);
  freeOnceUploaded(t, flat, load);
  t.needsUpdate = true;
  // Now, not when it is first drawn: whatever loads next needn't find this one still here.
  if (renderer && !renderer.getContext().isContextLost()) renderer.initTexture(t);
}

const asFlat = ({ image, format, generateMipmaps, flipY }: Texture): Picture =>
  ({ image, format, generateMipmaps, flipY, mipmaps: [], isCompressedTexture: false, isCompressedArrayTexture: false });

// Shows what `load` brings, in place of what the texture shows now. Call it with the texture's other settings made.
export const fill = (t: Texture, load: () => Promise<Picture>) => refill(t, asFlat(t), load);

// A model's own textures, likewise: what comes back is decoded from the file's bytes, which stay. They go with the
// first frame that draws them, so whoever wants to read their pixels does it before. Vehicles, which come as bytes
// without a path (carModel.ts), keep theirs: the garage's renderer uploads the same textures.
gltfLoader.register((parser) => ({
  name: 'free_images',
  async afterRoot({ scene }) {
    if (!parser.options.path) return;
    const { textures, images } = parser.json;
    const own = new Set<Texture>();
    scene.traverse((o) => {
      const m = (o as Mesh).material as MeshStandardMaterial | undefined;
      if (m?.map && m.emissiveMap?.source === m.map.source) m.emissiveMap = m.map; // the exporter writes one for each use
      for (const t of [m?.map, m?.emissiveMap]) if (t) own.add(t);
    });
    for (const t of own) {
      const def = textures[parser.associations.get(t)!.textures!];
      const { bufferView, mimeType } = images[def.extensions?.EXT_texture_webp?.source ?? def.source];
      const file = new Blob([await parser.getDependency('bufferView', bufferView)], { type: mimeType });
      const flat = document.createElement('canvas');
      flat.width = flat.height = 1;
      flat.getContext('2d')!.drawImage(t.image as CanvasImageSource, 0, 0, 1, 1);
      freeOnceUploaded(t, { ...asFlat(t), image: flat }, async () => ({ image: await decodeBitmap(file) }));
    }
  },
}));

// The packed copy of a map texture (tools/map/pack_astc.py: the encoder's header, then all mip levels, largest first),
// on devices that can read it. Without one, or when it won't come, `plain` does.
const ASTC: Record<string, number> = { '4,4': RGBA_ASTC_4x4_Format, '5,5': RGBA_ASTC_5x5_Format, '6,6': RGBA_ASTC_6x6_Format };
export async function mapPicture(url: string, plain: () => Promise<Picture>): Promise<Picture> {
  const packed = astcOf(url);
  if (!packed) return plain();
  try {
    const r = await fetch(packed);
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const file = new Uint8Array(await r.arrayBuffer());
    const [bw, bh] = file.subarray(4, 6);
    const [width, height, depth] = [7, 10, 13].map((i) => file[i] | (file[i + 1] << 8) | (file[i + 2] << 16));
    const format = ASTC[`${bw},${bh}`];
    if (!format) throw new Error('not a packed texture');
    const mipmaps = [];
    let at = 16;
    for (let w = width, h = height; at < file.length; w = Math.max(w >> 1, 1), h = Math.max(h >> 1, 1)) {
      const size = Math.ceil(w / bw) * Math.ceil(h / bh) * 16 * depth;
      mipmaps.push({ data: file.subarray(at, at + size), width: w, height: h });
      at += size;
    }
    if (at !== file.length) throw new Error('incomplete');
    return { image: { width, height, depth }, mipmaps, format, generateMipmaps: false, isCompressedTexture: true, isCompressedArrayTexture: depth > 1 };
  } catch (err) {
    console.warn(`[net] ${packed}: ${String(err)}, taking the picture`);
    return plain();
  }
}

// A texture (glTF UVs) that is one flat colour until its picture arrives: a missing file costs its looks, not the game.
export function textureSoon(url: string, color: string): Texture {
  const flat = document.createElement('canvas');
  flat.width = flat.height = 1;
  const g = flat.getContext('2d')!;
  g.fillStyle = color;
  g.fillRect(0, 0, 1, 1);
  const t: Texture = new Texture(flat);
  t.flipY = false;
  t.needsUpdate = true;
  joinLater(fill(t, () => mapPicture(url, async () => ({ image: await loadBitmap(url) }))), url);
  return t;
}
