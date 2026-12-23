// Textures over net/files.ts: three loads them through <img>, which knows no progress and no second try.
import { ImageLoader, Texture } from 'three';
import { joinLater, loadBitmap, loadImage } from './net/files';

const viaImg = ImageLoader.prototype.load;
ImageLoader.prototype.load = function (url, onLoad, onProgress, onError) {
  if (/^(blob|data):/.test(url)) return viaImg.call(this, url, onLoad, onProgress, onError);
  loadImage(this.manager.resolveURL((this.path || '') + url)).then(onLoad, onError);
  return new Image(); // callers use the one onLoad gets
};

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
  joinLater(loadBitmap(url).then((img) => {
    t.dispose(); // the picture has another size
    t.image = img;
    t.needsUpdate = true;
  }), url);
  return t;
}
