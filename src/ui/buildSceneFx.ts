// What the cutscenes of the scrap car throw about: one cloud of camera-facing quads for smoke, dust, paint mist, sparks,
// flames and lamp glow, and the shadow the moving things leave on the baked ground.
import * as THREE from 'three';
import { MOBILE } from '../quality';

// ---------- particles ----------
const MAX = MOBILE ? 150 : 340;
export const SHARE = MOBILE ? 0.45 : 1; // of the particles a script asks for

type V3 = readonly [number, number, number];
export interface Puff {
  at: V3;
  vel?: V3;
  spread?: number; // m, around `at`
  jitter?: number; // m/s, on top of `vel`
  size: number; // m across, at birth
  grow?: number; // m/s
  life: number; // s
  color: number;
  alpha: number;
  glow?: number; // 0 covers what is behind it, 1 only adds light
  gravity?: number; // m/s²
  drag?: number; // 1/s
  streak?: number; // s of its flight it is drawn over: sparks
  flat?: boolean; // a scrap of paper, tumbling, instead of a puff
  floor?: boolean; // bounces off the ground
}

const puffTexture = () => {
  const S = 128;
  const c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d')!;
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 46; i++) {
    const a = rnd() * Math.PI * 2;
    const d = Math.sqrt(rnd()) * S * 0.24;
    const r = S * (0.10 + rnd() * 0.15);
    const [x, y] = [S / 2 + Math.cos(a) * d, S / 2 + Math.sin(a) * d];
    const grad = g.createRadialGradient(x, y, 0, x, y, r);
    grad.addColorStop(0, `rgba(255,255,255,${0.10 + rnd() * 0.12})`);
    grad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = grad;
    g.fillRect(0, 0, S, S);
  }
  return new THREE.CanvasTexture(c);
};

const VERTEX = `
attribute vec4 place; // xyz, size
attribute vec4 tint; // rgb, alpha
attribute vec4 way; // the streak's other end - place, additive share
attribute vec2 kind; // turn, 0 puff 1 streak 2 paper 3 glow
varying vec2 vAt;
varying vec4 vTint;
varying vec2 vKind;
void main() {
  vAt = uv * 2. - 1.;
  vTint = tint;
  vKind = vec2(way.w, kind.y);
  vec4 mid = viewMatrix * vec4(place.xyz, 1.);
  float c = cos(kind.x), s = sin(kind.x);
  vec2 q = mat2(c, s, -s, c) * vAt * place.w * .5;
  if (kind.y > .5 && kind.y < 1.5) {
    vec4 end = viewMatrix * vec4(place.xyz + way.xyz, 1.);
    vec2 along = end.xy - mid.xy;
    float len = max(length(along), .0001);
    vec2 dir = along / len;
    q = dir * vAt.x * (len + place.w) * .5 + vec2(-dir.y, dir.x) * vAt.y * place.w * .5;
  } else if (kind.y > 1.5 && kind.y < 2.5) q *= vec2(.74, abs(sin(kind.x * 1.7)) * .8 + .2);
  mid.xy += q;
  gl_Position = projectionMatrix * mid;
  // A puff that a panel cuts through shows a hard line: it is drawn as if half its size nearer.
  if (kind.y < .5 || kind.y > 2.5) {
    vec4 near = projectionMatrix * (mid + vec4(0., 0., place.w * .4, 0.));
    if (near.w > .1) gl_Position.z = near.z / near.w * gl_Position.w;
  }
}`;
const FRAGMENT = `
uniform sampler2D puff;
varying vec2 vAt;
varying vec4 vTint;
varying vec2 vKind;
// A typed page: rows of words, a short heading on top. Smooth however near it flies, plain grey from afar.
float writing(vec2 p) {
  vec2 wide = fwidth(p);
  float rows = (1. - p.y) * 6.;
  float row = floor(rows);
  float h = fract(sin(row * 12.9898) * 43758.5453);
  float to = row < 2. ? -.1 : h > .72 ? .15 : .76;
  float soft = wide.y * 6.;
  float line = smoothstep(.24, .24 - soft - .02, abs(fract(rows) - .5)) * smoothstep(0., wide.x + .01, p.x + .78) * smoothstep(0., wide.x + .01, to - p.x) * step(.5, row) * step(row, 10.5);
  float word = fract(p.x * (3. + 2. * h) + h * 9.);
  float gap = wide.x * 5. + .02;
  line *= smoothstep(.10 - gap, .10 + gap, word) * smoothstep(1.02, 1.02 - gap, word);
  return mix(line, .3 * step(abs(p.x), .78) * step(abs(p.y), .84), smoothstep(.3, .9, soft));
}
void main() {
  float a = vTint.a;
  vec3 c = vTint.rgb;
  if (vKind.y < .5) a *= texture2D(puff, vAt * .5 + .5).a;
  else if (vKind.y < 1.5) a *= pow(max(0., 1. - abs(vAt.y)), 1.5) * smoothstep(-1., .9, vAt.x) * smoothstep(1., .9, vAt.x);
  else if (vKind.y > 2.5) { float d = max(0., 1. - length(vAt)); a *= d * d * d + .5 * smoothstep(.82, 1., d); }
  else if (vKind.y > 1.5 && vKind.y < 2.5) {
    c *= 1. - .62 * writing(vAt);
    vec2 rim = clamp((1. - abs(vAt)) / fwidth(vAt), 0., 1.);
    a *= rim.x * rim.y;
  }
  if (a < .004) discard;
  gl_FragColor = vec4(c * a, a * (1. - vKind.x));
}`;

interface Live { p: Puff; x: number; y: number; z: number; vx: number; vy: number; vz: number; size: number; age: number; life: number; turn: number; spin: number; r: number; g: number; b: number }
export interface Glow { at: THREE.Vector3; size: number; color: number; alpha: number }

const rnd = (k: number) => (Math.random() * 2 - 1) * k;
const tmp = new THREE.Color();

export class Particles {
  readonly mesh: THREE.Mesh<THREE.InstancedBufferGeometry, THREE.ShaderMaterial>;
  /** Lamps and the like: drawn as long as their alpha is above 0. */
  readonly glows: Glow[] = [];
  private live: Live[] = [];
  private place = new THREE.InstancedBufferAttribute(new Float32Array(MAX * 4), 4);
  private tint = new THREE.InstancedBufferAttribute(new Float32Array(MAX * 4), 4);
  private way = new THREE.InstancedBufferAttribute(new Float32Array(MAX * 4), 4);
  private kind = new THREE.InstancedBufferAttribute(new Float32Array(MAX * 2), 2);

  constructor() {
    const quad = new THREE.PlaneGeometry(1, 1);
    const g = new THREE.InstancedBufferGeometry();
    g.index = quad.index;
    g.setAttribute('position', quad.attributes.position);
    g.setAttribute('uv', quad.attributes.uv);
    Object.entries({ place: this.place, tint: this.tint, way: this.way, kind: this.kind }).forEach(([name, a]) => {
      a.setUsage(THREE.DynamicDrawUsage);
      g.setAttribute(name, a);
    });
    g.instanceCount = 0;
    // Premultiplied, so that one draw holds what covers (smoke) and what only adds light (sparks).
    const m = new THREE.ShaderMaterial({
      vertexShader: VERTEX, fragmentShader: FRAGMENT, uniforms: { puff: { value: puffTexture() } }, transparent: true, depthWrite: false, toneMapped: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendEquation: THREE.AddEquation,
    });
    this.mesh = new THREE.Mesh(g, m);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 10;
  }

  emit(count: number, p: Puff) {
    const n = count * SHARE;
    const whole = Math.floor(n) + (Math.random() < n % 1 ? 1 : 0);
    tmp.set(p.color).convertLinearToSRGB(); // drawn straight to the screen
    for (let i = 0; i < whole && this.live.length < MAX - this.glows.length; i++) {
      const [vx, vy, vz] = p.vel ?? [0, 0, 0];
      const [s, j] = [p.spread ?? 0, p.jitter ?? 0];
      this.live.push({
        p, x: p.at[0] + rnd(s), y: p.at[1] + rnd(s), z: p.at[2] + rnd(s), vx: vx + rnd(j), vy: vy + rnd(j), vz: vz + rnd(j),
        size: p.size * (0.7 + Math.random() * 0.6), age: 0, life: p.life * (0.6 + Math.random() * 0.8), turn: Math.random() * 6.28, spin: rnd(p.flat ? 5 : 0.5),
        r: tmp.r, g: tmp.g, b: tmp.b,
      });
    }
  }

  clear() {
    this.live.length = 0;
  }

  update(dt: number, camera: THREE.Camera) {
    let n = 0;
    const put = (x: number, y: number, z: number, size: number, r: number, g: number, b: number, a: number, wx: number, wy: number, wz: number, glow: number, turn: number, kind: number) => {
      this.place.setXYZW(n, x, y, z, size);
      this.tint.setXYZW(n, r, g, b, a);
      this.way.setXYZW(n, wx, wy, wz, glow);
      this.kind.setXY(n++, turn, kind);
    };
    this.live = this.live.filter((q) => {
      const { p } = q;
      if ((q.age += dt) >= q.life) return false;
      const slow = Math.exp(-(p.drag ?? 0) * dt);
      q.vx *= slow;
      q.vy = q.vy * slow - (p.gravity ?? 0) * dt;
      q.vz *= slow;
      q.x += q.vx * dt;
      q.y += q.vy * dt;
      q.z += q.vz * dt;
      if (p.floor && q.y < 0.01) {
        q.y = 0.01;
        q.vy = Math.abs(q.vy) * 0.35;
        q.vx *= 0.6;
        q.vz *= 0.6;
      }
      q.size += (p.grow ?? 0) * dt;
      q.turn += q.spin * dt;
      return true;
    });
    const { x: cx, y: cy, z: cz } = camera.position;
    const far = (q: Live) => (q.x - cx) ** 2 + (q.y - cy) ** 2 + (q.z - cz) ** 2;
    this.live.sort((a, b) => far(b) - far(a));
    for (const q of this.live) {
      const k = q.age / q.life;
      const { flat } = q.p; // paper is never see-through: it comes and goes by its size, and darkens as it turns
      const a = flat ? q.p.alpha : q.p.alpha * Math.min(1, k * 8) * (1 - k) ** 1.2;
      const size = flat ? q.size * Math.min(1, k * 20, (1 - k) * 12) : q.size;
      const lit = flat ? 0.78 + 0.22 * Math.abs(Math.sin(q.turn * 1.7)) : 1;
      const st = q.p.streak ?? 0;
      put(q.x, q.y, q.z, size, q.r * lit, q.g * lit, q.b * lit, a, -q.vx * st, -q.vy * st, -q.vz * st, q.p.glow ?? 0, q.turn, st ? 1 : flat ? 2 : 0);
    }
    for (const g of this.glows) {
      if (g.alpha <= 0.004) continue;
      tmp.set(g.color).convertLinearToSRGB();
      put(g.at.x, g.at.y, g.at.z, g.size, tmp.r, tmp.g, tmp.b, g.alpha, 0, 0, 0, 1, 0, 3);
    }
    this.mesh.geometry.instanceCount = n;
    this.mesh.visible = n > 0;
    for (const a of [this.place, this.tint, this.way, this.kind]) {
      a.clearUpdateRanges();
      a.addUpdateRange(0, n * a.itemSize);
      a.needsUpdate = true;
    }
  }

  dispose() {
    this.mesh.geometry.dispose();
    (this.mesh.material.uniforms.puff.value as THREE.Texture).dispose();
    this.mesh.material.dispose();
  }
}

// ---------- shadow on the ground ----------
// The ground is a picture: what stands on it is looked at from below (how near each part comes to the floor) and, where a
// low sun shines, once more along its rays. Both are blurred and laid over the ground as one dark sheet.
const RES = MOBILE ? 128 : 256;
const FLAT = `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`;
const pass = (fragmentShader: string, uniforms: Record<string, THREE.IUniform>) => new THREE.ShaderMaterial({ vertexShader: FLAT, fragmentShader, uniforms, depthTest: false, depthWrite: false, toneMapped: false });

export interface GroundShadow {
  sheet: THREE.Mesh;
  update(renderer: THREE.WebGLRenderer, things: THREE.Object3D, middle: { x: number; z: number }): void; // where the sheet goes
  dispose(): void;
}
/** `half`: m from the middle to the edge of the sheet. `sun`: the way to it. */
export function groundShadow(half: number, strength: number, sun?: THREE.Vector3, sunStrength = 0): GroundShadow {
  const target = () => new THREE.WebGLRenderTarget(RES, RES, { depthBuffer: false, generateMipmaps: false });
  const [a, b] = [target(), target()];
  // r: the ambient light the thing takes from the ground, g: the sun's.
  const cast = new THREE.ShaderMaterial({
    uniforms: { slant: { value: new THREE.Vector2() }, middle: { value: new THREE.Vector2() }, half_: { value: half }, sunny: { value: 0 } },
    vertexShader: `uniform vec2 slant; uniform vec2 middle; uniform float half_; varying float high;
      void main() { vec4 w = modelMatrix * vec4(position, 1.); high = max(w.y, 0.); gl_Position = vec4((w.x - middle.x - slant.x * w.y) / half_, -(w.z - middle.y - slant.y * w.y) / half_, 0., 1.); }`,
    fragmentShader: `uniform float sunny; varying float high; void main() { gl_FragColor = vec4((1. - sunny) * exp(-high * 2.6), sunny, 0., 1.); }`,
    side: THREE.DoubleSide, depthTest: false, depthWrite: false, toneMapped: false,
    transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
  });
  const world = new THREE.Scene();
  world.overrideMaterial = cast;
  world.matrixWorldAutoUpdate = false;
  const eye = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const all = new THREE.OrthographicCamera(-50, 50, 50, -50, -50, 50); // the shader looks for itself, this is for three's culling
  const blur = pass(`uniform sampler2D map; uniform vec2 way; varying vec2 vUv;
    void main() { vec4 s = vec4(0.); float w = 0.; for (int i = -6; i <= 6; i++) { float k = exp(-float(i * i) / 14.); s += texture2D(map, vUv + way * float(i)) * k; w += k; } gl_FragColor = s / w; }`,
  { map: { value: null }, way: { value: new THREE.Vector2() } });
  const full = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), blur);
  full.frustumCulled = false;
  const screen = new THREE.Scene();
  screen.add(full);

  const sheet = new THREE.Mesh(
    new THREE.PlaneGeometry(half * 2, half * 2).rotateX(-Math.PI / 2),
    new THREE.ShaderMaterial({
      uniforms: { map: { value: a.texture }, dark: { value: new THREE.Vector2(strength, sunStrength) } },
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: `uniform sampler2D map; uniform vec2 dark; varying vec2 vUv;
        void main() { vec2 s = texture2D(map, vUv).rg; vec2 rim = smoothstep(vec2(0.), vec2(.08), min(vUv, 1. - vUv));
          float k = 1. - (1. - dark.x * smoothstep(0., .85, s.r)) * (1. - dark.y * s.g); gl_FragColor = vec4(.035, .022, .02, k * rim.x * rim.y); }`,
      transparent: true, depthWrite: false, toneMapped: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4,
    }),
  );
  sheet.position.y = 0.006;
  sheet.renderOrder = 2;
  const back = new THREE.Color();

  const smooth = (renderer: THREE.WebGLRenderer, metres: number) => {
    const step = metres / (half * 2) / 6;
    for (const [from, to, x, y] of [[a, b, step, 0], [b, a, 0, step]] as const) {
      blur.uniforms.map.value = from.texture;
      blur.uniforms.way.value.set(x, y);
      renderer.setRenderTarget(to);
      renderer.render(screen, eye);
    }
  };
  return {
    sheet,
    update(renderer, things, { x, z }) {
      sheet.position.set(x, sheet.position.y, z);
      cast.uniforms.middle.value.set(x, z);
      things.updateWorldMatrix(true, true);
      world.children[0] = things;
      renderer.getClearColor(back);
      const alpha = renderer.getClearAlpha();
      const { autoClear, shadowMap } = renderer;
      const auto = shadowMap.autoUpdate;
      shadowMap.autoUpdate = false;
      renderer.setClearColor(0, 0);
      renderer.setRenderTarget(a);
      renderer.clear();
      renderer.autoClear = false;
      cast.uniforms.sunny.value = 0;
      cast.uniforms.slant.value.set(0, 0);
      renderer.render(world, all);
      if (sun) {
        cast.uniforms.sunny.value = 1;
        cast.uniforms.slant.value.set(sun.x / sun.y, sun.z / sun.y);
        renderer.render(world, all);
      }
      smooth(renderer, 0.16);
      renderer.setRenderTarget(null);
      renderer.autoClear = autoClear;
      renderer.setClearColor(back, alpha);
      shadowMap.autoUpdate = auto;
      world.children.length = 0;
    },
    dispose() {
      for (const t of [a, b]) t.dispose();
      for (const m of [cast, blur, sheet.material as THREE.Material]) m.dispose();
      full.geometry.dispose();
      sheet.geometry.dispose();
    },
  };
}
