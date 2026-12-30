// Won paints: a second colour below a line, a painted band along the flanks and a sheen that turns with the light, on
// top of the coat's own shader. One program for all of them, the patterns are small canvases: trying one on costs no compile
// but the first. Everything is placed in the vehicle's own space, so it needs no texture coordinates.
import * as THREE from 'three';
import type { DecoId } from './game/cosmetics';

interface Deco {
  low: string; // colour below the band
  sheen: string; // seen at a grazing angle
  gloss: number; // how much of it, 0..1
  repeat: number; // m of car per picture
  tall: number; // m, the band's height
  runner: number; // × that: its width over bonnet, roof and boot
  draw(g: CanvasRenderingContext2D, w: number, h: number): void;
}
const PX = 256; // per picture height

function blossom(g: CanvasRenderingContext2D, x: number, y: number, r: number, fill: string) {
  g.fillStyle = fill;
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2 - Math.PI / 2;
    g.beginPath();
    g.ellipse(x + Math.cos(a) * r * 0.6, y + Math.sin(a) * r * 0.6, r * 0.55, r * 0.4, a, 0, Math.PI * 2);
    g.fill();
  }
  g.fillStyle = '#7d1b52';
  g.beginPath();
  g.arc(x, y, r * 0.2, 0, Math.PI * 2);
  g.fill();
}

const DECO: Record<DecoId, Deco> = {
  // Judas trees along the Bosphorus: a dark bough with pink blossom, over violet.
  erguvan: {
    low: '#4b2168', sheen: '#ff9ad6', gloss: 0.75, repeat: 1.5, tall: 0.44, runner: 1.8,
    draw(g, w, h) {
      const bough = (t: number) => h * (0.5 + 0.17 * Math.sin(t * Math.PI * 2));
      g.lineCap = 'round';
      g.strokeStyle = '#2e1420';
      for (let i = -1; i < 41; i++) {
        g.lineWidth = h * (0.035 + 0.014 * Math.sin(i * 1.3));
        g.beginPath();
        g.moveTo((i / 40) * w, bough(i / 40));
        g.lineTo(((i + 1) / 40) * w, bough((i + 1) / 40));
        g.stroke();
      }
      const tones = ['#ffd3ee', '#ff9fd4', '#f56fb8', '#ffe9f6'];
      let seed = 7;
      const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
      for (let i = 0; i < 64; i++) {
        const t = i / 64;
        const spread = (rnd() - 0.5) * (0.4 + 0.25 * Math.sin(t * Math.PI * 6));
        const x = t * w, y = bough(t) + spread * h;
        if (Math.abs(spread) > 0.13 && i % 3 === 0) {
          g.lineWidth = h * 0.014;
          g.beginPath();
          g.moveTo(x - h * 0.05, bough(t));
          g.lineTo(x, y);
          g.stroke();
        }
        const r = h * (0.05 + rnd() * 0.055);
        for (const dx of [-w, 0, w]) blossom(g, x + dx, y, r, tones[i % 4]);
      }
    },
  },
  // A runner from Uşak: border, stepped lozenges with a hooked heart, border.
  kilim: {
    low: '#7d1a22', sheen: '#ff8a5c', gloss: 0.12, repeat: 0.62, tall: 0.42, runner: 1.3,
    draw(g, w, h) {
      const [navy, cream, ochre, red, teal] = ['#1c2440', '#f0e2c0', '#dd9a2b', '#a5262b', '#1f6b66'];
      const u = h / 32; // stepped like a weave: everything sits on this grid
      const cell = (x: number, y: number, cw: number, ch: number, c: string) => {
        g.fillStyle = c;
        g.fillRect(Math.round(x * u), Math.round(y * u), Math.ceil(cw * u), Math.ceil(ch * u));
      };
      const cols = Math.round(w / u);
      cell(0, 0, cols, 32, red);
      for (const y of [0, 27]) {
        cell(0, y, cols, 5, navy);
        for (let x = 0; x < cols; x += 4) {
          cell(x, y + (y ? 1 : 2), 2, 2, cream);
          cell(x + 1, y + (y ? 2 : 1), 2, 2, ochre);
        }
      }
      for (const y of [5, 26]) cell(0, y, cols, 1, cream);
      const rhomb = (cx: number, half: number, c: string) => {
        for (let r = -half; r <= half; r++) {
          const wide = half - Math.abs(r);
          cell(cx - wide * 1.6 - 0.8, 16 + r - 0.5, wide * 3.2 + 1.6, 1.05, c);
        }
      };
      const mid = cols / 2;
      rhomb(mid, 10, cream); rhomb(mid, 9, navy); rhomb(mid, 7, ochre); rhomb(mid, 5.5, red); rhomb(mid, 3, cream); rhomb(mid, 1.6, teal);
      for (const edge of [0, cols]) {
        rhomb(edge, 6, cream); rhomb(edge, 5, teal); rhomb(edge, 3, ochre); rhomb(edge, 1.4, navy);
      }
      // hooks at the lozenge's waist
      for (const s of [-1, 1]) for (const d of [-1, 1]) {
        cell(mid + s * 11.5 - 0.5, 16 + d * 8 - 0.5, 1, 3 * 1, cream);
        cell(mid + s * 11.5 - (s > 0 ? 0.5 : 2.5), 16 + d * 8 + (d > 0 ? 2 : -0.5), 3, 1, cream);
      }
    },
  },
  // Cobalt and coral on white, between two lines.
  cini: {
    low: '#1b3f8f', sheen: '#9fd6ff', gloss: 0.5, repeat: 0.92, tall: 0.42, runner: 1.5,
    draw(g, w, h) {
      const [cobalt, turquoise, coral, white] = ['#15398c', '#1b9aa8', '#c8372d', '#f3f6f7'];
      g.fillStyle = white;
      g.fillRect(0, 0, w, h);
      g.fillStyle = cobalt;
      for (const y of [0, h * 0.94]) g.fillRect(0, y, w, h * 0.06);
      g.fillStyle = turquoise;
      for (const y of [h * 0.085, h * 0.89]) g.fillRect(0, y, w, h * 0.025);
      const petal = (x: number, y: number, a: number, len: number, wide: number, c: string) => {
        g.save();
        g.translate(x, y);
        g.rotate(a);
        g.fillStyle = c;
        g.beginPath();
        g.moveTo(0, 0);
        g.bezierCurveTo(wide, -len * 0.35, wide * 0.7, -len * 0.8, 0, -len);
        g.bezierCurveTo(-wide * 0.7, -len * 0.8, -wide, -len * 0.35, 0, 0);
        g.fill();
        g.restore();
      };
      // A wandering stem with saz leaves; a tulip and a carnation take turns in its bends.
      const stem = (t: number) => h * (0.5 + 0.25 * Math.sin(t * Math.PI * 2));
      g.strokeStyle = cobalt;
      g.lineWidth = h * 0.035;
      g.beginPath();
      for (let i = -2; i <= 62; i++) g.lineTo((i / 60) * w, stem(i / 60));
      g.stroke();
      for (let i = 0; i < 8; i++) {
        const t = (i + 0.5) / 8;
        const up = i % 2 ? 1 : -1;
        for (const dx of [-w, 0, w]) petal(t * w + dx, stem(t), up * 1.1 + (up > 0 ? 0 : Math.PI), h * 0.25, h * 0.09, i % 4 < 2 ? turquoise : cobalt);
      }
      const carnation = (x: number, y: number) => {
        for (let i = 0; i < 10; i++) petal(x, y, (i / 10) * Math.PI * 2, h * 0.29, h * 0.11, i % 2 ? cobalt : '#2f63c4');
        for (let i = 0; i < 6; i++) petal(x, y, (i / 6) * Math.PI * 2, h * 0.16, h * 0.065, white);
        g.fillStyle = coral;
        g.beginPath();
        g.arc(x, y, h * 0.07, 0, Math.PI * 2);
        g.fill();
      };
      const tulip = (x: number, y: number) => {
        for (const a of [-1.25, 1.25]) petal(x, y, a, h * 0.3, h * 0.07, turquoise);
        for (const a of [-0.5, 0.5, 0]) petal(x, y, a, h * 0.5, h * (a ? 0.13 : 0.16), a ? '#a3241d' : coral);
        petal(x, y - h * 0.08, 0, h * 0.26, h * 0.05, white);
      };
      carnation(w * 0.25, h * 0.34);
      tulip(w * 0.75, h * 0.83);
    },
  },
  // The old taxis' belt, on black.
  damali: {
    low: '#17171b', sheen: '#7f8aa8', gloss: 0.3, repeat: 0.36, tall: 0.27, runner: 1.5,
    draw(g, w, h) {
      const [yellow, black] = ['#f6bf1e', '#121214'];
      g.fillStyle = yellow;
      g.fillRect(0, 0, w, h);
      g.fillStyle = black;
      const [top, size] = [h * 0.13, (h * 0.74) / 3];
      const n = Math.round(w / size);
      for (let r = 0; r < 3; r++) for (let c = 0; c < n; c++) if ((r + c) % 2) g.fillRect((c * w) / n, top + r * size, w / n + 1, size + 0.5);
      for (const y of [h * 0.1, h * 0.87]) g.fillRect(0, y, w, h * 0.03);
    },
  },
};

const textures = new Map<DecoId, THREE.CanvasTexture>();
function pattern(id: DecoId): THREE.CanvasTexture {
  let t = textures.get(id);
  if (!t) {
    const { draw, repeat, tall } = DECO[id];
    const c = document.createElement('canvas');
    c.height = PX;
    c.width = Math.round((PX * repeat) / tall);
    draw(c.getContext('2d')!, c.width, c.height);
    t = new THREE.CanvasTexture(c);
    t.wrapS = THREE.RepeatWrapping;
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4;
    textures.set(id, t);
  }
  return t;
}

// Where the band's middle runs on each vehicle (m above the ground): over the wheels' centres, under the glass.
const BELT: Record<string, number> = {
  'sedan.glb': 0.66, 'moto.glb': 0.62, 'van.glb': 0.82, 'minivan.glb': 0.76, 'taxi.glb': 0.58, 'hatch.glb': 0.66, 'esuv.glb': 0.74, 'muscle.glb': 0.64, 'super.glb': 0.56,
};

export type DecoUniforms = {
  decoMap: { value: THREE.Texture | null };
  decoLow: { value: THREE.Color };
  decoSheen: { value: THREE.Vector4 }; // rgb, amount
  decoBand: { value: THREE.Vector4 }; // bottom, top, 1 / repeat, runner
};
export const decoUniforms = (): DecoUniforms =>
  ({ decoMap: { value: null }, decoLow: { value: new THREE.Color() }, decoSheen: { value: new THREE.Vector4() }, decoBand: { value: new THREE.Vector4() } });

export function setDeco(u: DecoUniforms, id: DecoId, file: string) {
  const d = DECO[id];
  const mid = BELT[file] ?? 0.66;
  u.decoMap.value = pattern(id);
  u.decoLow.value.set(d.low);
  const s = new THREE.Color(d.sheen);
  u.decoSheen.value.set(s.r, s.g, s.b, d.gloss);
  u.decoBand.value.set(mid - d.tall / 2, mid + d.tall / 2, 1 / d.repeat, d.runner);
}

/** Before the coat's own changes (coat.ts, carModel.ts): they tint the panel with diffuseColor, here it gets its pattern. */
export function shadeDeco(sh: { uniforms: Record<string, THREE.IUniform>; vertexShader: string; fragmentShader: string }, u: DecoUniforms) {
  Object.assign(sh.uniforms, u);
  sh.vertexShader = 'varying vec3 vDecoAt;\nvarying vec3 vDecoFace;\n' + sh.vertexShader
    .replace('#include <begin_vertex>', '#include <begin_vertex>\nvDecoAt = position;\nvDecoFace = normal;');
  sh.fragmentShader = 'varying vec3 vDecoAt;\nvarying vec3 vDecoFace;\nuniform sampler2D decoMap;\nuniform vec3 decoLow;\nuniform vec4 decoSheen;\nuniform vec4 decoBand;\n' + sh.fragmentShader
    .replace('#include <map_fragment>', `
      vec3 decoN = normalize(vDecoFace);
      float decoSide = smoothstep(.5, .62, abs(decoN.x));
      float decoUp = (vDecoAt.y - decoBand.x) / (decoBand.y - decoBand.x);
      // Off the flanks the band is a runner down the middle: bonnet, roof, boot and, going down, the tail.
      float decoAcross = vDecoAt.x / (decoBand.y - decoBand.x) / decoBand.w + .5;
      float decoEnd = step(.72, abs(decoN.z));
      vec2 decoUv = mix(vec2(mix(vDecoAt.z, vDecoAt.y, decoEnd), decoAcross), vec2(vDecoAt.z, decoUp), step(.56, abs(decoN.x)));
      vec4 decoInk = texture2D(decoMap, vec2(decoUv.x * decoBand.z, clamp(decoUv.y, .004, .996)));
      float decoIn = step(0., decoUv.y) * step(decoUv.y, 1.);
      diffuseColor.rgb = mix(diffuseColor.rgb, decoLow, 1. - step(decoSide > .5 ? 0. : .5, decoUp));
      float decoEdge = 1. - saturate(dot(normalize(vNormal), normalize(vViewPosition)));
      diffuseColor.rgb = mix(diffuseColor.rgb, decoSheen.rgb, decoSheen.a * decoEdge * decoEdge);
      diffuseColor.rgb = mix(diffuseColor.rgb, decoInk.rgb, decoInk.a * decoIn);
      #include <map_fragment>`);
}
