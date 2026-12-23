import * as THREE from 'three';

// Stylized Bosphorus water: one ShaderMaterial, no textures to load, no geometry detail needed.
//  - colour: turquoise at the shore to deep blue offshore (baked shore-distance texture), fading into the horizon haze
//  - surface: analytic scrolling sine normals, Fresnel sky reflection, sun glitter streak, thin foam line on the shore
//  - skirt: an optional big plane just below the sea polygons so the water reaches the far skyline
// Independent of the map layout: everything comes from the `water` polygons (XZ metres) and the options below.

export interface SeaPoly {
  y: number;
  poly: [number, number][];
}

export interface SeaOptions {
  water: SeaPoly[];
  // Polygon edges that are quay/coast (shallow colour, foam). Default: edges whose midpoint is within
  // `shoreRadius` of `anchor` (the city centre); everything else is treated as open water.
  isShoreEdge?: (a: [number, number], b: [number, number]) => boolean;
  anchor?: [number, number];
  shoreRadius?: number;
  shallowMeters?: number; // distance over which turquoise turns deep blue (default 140)
  skirtRadius?: number; // 0 disables the skirt (default 2600)
}

export interface Sea {
  group: THREE.Group;
  material: THREE.ShaderMaterial;
  // Call every frame. `sunDir` points from the scene towards the sun (same vector the lighting uses).
  update(time: number, sunDir?: THREE.Vector3): void;
  // Per-preset look; all optional. Colours are sRGB hex like everywhere else in the project.
  setLook(look: {
    shallow?: number;
    deep?: number;
    horizon?: number; // haze colour: match the sky horizon and the skyline haze
    sky?: number; // reflected at grazing angles
    sun?: number;
    glitter?: number; // 0..1 strength of the sun streak (0 at night)
    fogDistance?: number; // metres until water fully fades to horizon haze (default 1800)
  }): void;
  dispose(): void;
}

// One channel at 512² covers the extended coast at ~6 m per texel. The
// previous 128² RGBA field sampled every 23 m, blurring the narrow inlets.
const TEX = 512;

function shoreTexture(
  polys: SeaPoly[],
  isShore: (a: [number, number], b: [number, number]) => boolean,
  maxDist: number,
): { tex: THREE.DataTexture; min: THREE.Vector2; size: THREE.Vector2 } {
  const segs: [number, number, number, number][] = [];
  let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
  for (const { poly } of polys) {
    for (let i = 0; i < poly.length; i++) {
      const a = poly[i], b = poly[(i + 1) % poly.length];
      x0 = Math.min(x0, a[0]); x1 = Math.max(x1, a[0]);
      z0 = Math.min(z0, a[1]); z1 = Math.max(z1, a[1]);
      if (isShore(a, b)) segs.push([a[0], a[1], b[0], b[1]]);
    }
  }
  // Stamp only the strip that can be shallow. Keep squared distances until
  // quantization to avoid taking a square root for each segment / pixel pair.
  const data = new Uint8Array(TEX * TEX);
  const nearest = new Float32Array(data.length).fill(maxDist * maxDist);
  const sx = (x1 - x0) / TEX, sz = (z1 - z0) / TEX;
  for (const [ax, az, bx, bz] of segs) {
    const dx = bx - ax, dz = bz - az;
    const invLen2 = 1 / (dx * dx + dz * dz || 1);
    const left = Math.max(0, Math.floor((Math.min(ax, bx) - maxDist - x0) / sx));
    const right = Math.min(TEX, Math.ceil((Math.max(ax, bx) + maxDist - x0) / sx));
    const top = Math.max(0, Math.floor((Math.min(az, bz) - maxDist - z0) / sz));
    const bottom = Math.min(TEX, Math.ceil((Math.max(az, bz) + maxDist - z0) / sz));
    for (let j = top; j < bottom; j++) {
      const z = z0 + (j + 0.5) * sz - az;
      for (let i = left; i < right; i++) {
        const x = x0 + (i + 0.5) * sx - ax;
        const t = Math.max(0, Math.min(1, (x * dx + z * dz) * invLen2));
        const u = x - dx * t, v = z - dz * t;
        const k = j * TEX + i;
        nearest[k] = Math.min(nearest[k], u * u + v * v);
      }
    }
  }
  for (let i = 0; i < data.length; i++) data[i] = Math.round(Math.sqrt(nearest[i]) * 255 / maxDist);
  const tex = new THREE.DataTexture(data, TEX, TEX, THREE.RedFormat);
  tex.magFilter = tex.minFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return { tex, min: new THREE.Vector2(x0, z0), size: new THREE.Vector2(x1 - x0, z1 - z0) };
}

export function createSea(opts: SeaOptions): Sea {
  const anchor = opts.anchor ?? [0, 0];
  const shoreRadius = opts.shoreRadius ?? 600;
  const isShore =
    opts.isShoreEdge ??
    ((a: [number, number], b: [number, number]) =>
      Math.hypot((a[0] + b[0]) / 2 - anchor[0], (a[1] + b[1]) / 2 - anchor[1]) < shoreRadius);
  const maxDist = opts.shallowMeters ?? 140;
  const shore = shoreTexture(opts.water, isShore, maxDist);

  const uniforms = {
    time: { value: 0 },
    sunDir: { value: new THREE.Vector3(0.8, 0.35, 0.2).normalize() },
    shallow: { value: new THREE.Color(0x2fb8b0) },
    deep: { value: new THREE.Color(0x1a5fa6) },
    horizon: { value: new THREE.Color(0xd8e6ee) },
    skyCol: { value: new THREE.Color(0x9cc8e0) },
    sunCol: { value: new THREE.Color(0xffeccc) },
    glitter: { value: 1 },
    fogDist: { value: 1800 },
    shoreTex: { value: shore.tex },
    shoreMin: { value: shore.min },
    shoreSize: { value: shore.size },
    shoreMax: { value: maxDist },
  };

  const material = new THREE.ShaderMaterial({
    uniforms,
    fog: false,
    vertexShader: /* glsl */ `
      varying vec3 vWorld;
      void main() {
        vec4 w = modelMatrix * vec4(position, 1.0);
        vWorld = w.xyz;
        gl_Position = projectionMatrix * viewMatrix * w;
      }`,
    fragmentShader: /* glsl */ `
      uniform float time, glitter, fogDist, shoreMax;
      uniform vec3 sunDir, shallow, deep, horizon, skyCol, sunCol;
      uniform sampler2D shoreTex;
      uniform vec2 shoreMin, shoreSize;
      varying vec3 vWorld;

      // Slope of a few travelling sines: cheap normal without textures. 'sparkle' adds finer ripples for the glitter.
      vec2 slope(vec2 p, float t, float fine) {
        vec2 s = vec2(0.0);
        s += vec2(0.8, 0.3) * 0.045 * cos(dot(p, vec2(0.8, 0.3)) * 0.35 + t * 0.9);
        s += vec2(-0.4, 0.9) * 0.030 * cos(dot(p, vec2(-0.4, 0.9)) * 0.60 + t * 1.3);
        s += vec2(0.2, -0.7) * 0.020 * cos(dot(p, vec2(0.2, -0.7)) * 1.10 + t * 1.8);
        s += fine * vec2(0.9, 0.5) * 0.050 * cos(dot(p, vec2(0.9, 0.5)) * 2.70 + t * 2.6);
        s += fine * vec2(-0.6, 0.8) * 0.050 * cos(dot(p, vec2(-0.6, 0.8)) * 3.40 - t * 2.1);
        return s;
      }

      void main() {
        vec3 toCam = cameraPosition - vWorld;
        float dist = length(toCam);
        vec3 V = toCam / dist;

        vec2 uv = (vWorld.xz - shoreMin) / shoreSize;
        bool inside = uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0;
        float shoreM = inside ? texture2D(shoreTex, uv).r * shoreMax : shoreMax;
        float depthT = smoothstep(0.0, shoreMax, shoreM);

        // Waves calm down with distance so far water does not shimmer.
        float calm = 1.0 - smoothstep(60.0, 500.0, dist);
        // Suppress subpixel ripples sooner at shallow viewing angles and
        // reduced mobile resolutions. Keep broad wind bands on the far bank.
        calm *= 1.0 - smoothstep(.45, 2.2, length(fwidth(vWorld.xz)));
        vec2 sl = slope(vWorld.xz, time, calm) * (0.5 + 0.5 * calm);
        vec3 N = normalize(vec3(-sl.x, 1.0, -sl.y));

        vec3 base = mix(shallow, deep, pow(depthT, 0.8));
        // Darker troughs / lighter crests from the slope: gives the painterly banding.
        base *= 0.92 + 0.5 * (sl.x * 0.8 + sl.y * 0.6);

        float fres = pow(1.0 - clamp(dot(N, V), 0.0, 1.0), 4.0);
        // Preserve turquoise at the shallow viewing angle of the chase camera.
        // Broken crest strokes follow the same wave field as the sun glitter.
        vec3 col = mix(base, skyCol, .06 + fres * .39);
        float ridge = dot(sl, vec2(.87, .49));
        float crest = smoothstep(.034, .066, ridge);
        float fleck = smoothstep(.081, .106, ridge);
        col += (vec3(.11, .19, .21) * crest + vec3(.48, .51, .49) * fleck) * glitter * calm;

        vec3 R = reflect(-V, N);
        float s = max(dot(R, sunDir), 0.0);
        float streak = pow(s, 220.0) * 2.0 + pow(s, 18.0) * 0.18;
        col += sunCol * streak * glitter;

        float foam = (1.0 - smoothstep(0.0, 2.2, shoreM + 0.8 * sin(time * 1.4 + vWorld.x * 0.5 + vWorld.z * 0.4)))
                     * (inside ? 0.55 : 0.0);
        col = mix(col, mix(skyCol, vec3(1.0), glitter), foam * 0.6);

        float fog = 1.0 - exp(-pow(dist / fogDist, 1.6) * 2.2);
        col = mix(col, horizon, clamp(fog, 0.0, 1.0));

        gl_FragColor = vec4(col, 1.0);
        #include <colorspace_fragment>
      }`,
  });

  const group = new THREE.Group();
  group.name = 'sea';
  // Drawn after the city (renderOrder 0), just before the sky: the water runs on under the land, and drawn first its
  // shader ran for nearly every pixel below the horizon.
  const geos: THREE.BufferGeometry[] = [];
  let minY = Infinity;
  let cx = 0, cz = 0, n = 0;
  for (const { y, poly } of opts.water) {
    // ShapeGeometry lives in XY facing +Z; (x, -z) then rotateX(-90deg) lands on (x, 0, z) facing +Y.
    const shape = new THREE.Shape(poly.map(([x, z]) => new THREE.Vector2(x, -z)));
    const g = new THREE.ShapeGeometry(shape);
    g.rotateX(-Math.PI / 2);
    const m = new THREE.Mesh(g, material);
    m.position.y = y;
    m.renderOrder = 0.3;
    group.add(m);
    geos.push(g);
    minY = Math.min(minY, y);
    for (const [x, z] of poly) { cx += x; cz += z; n++; }
  }

  const skirtRadius = opts.skirtRadius ?? 2600;
  if (skirtRadius > 0 && n > 0) {
    const g = new THREE.CircleGeometry(skirtRadius, 48);
    g.rotateX(-Math.PI / 2);
    const m = new THREE.Mesh(g, material);
    m.position.set(cx / n, minY - 0.05, cz / n);
    m.renderOrder = 0.4;
    group.add(m);
    geos.push(g);
  }

  const col = (c: THREE.Color, hex: number) => c.setHex(hex);
  return {
    group,
    material,
    update(time, sunDir) {
      uniforms.time.value = time;
      if (sunDir) uniforms.sunDir.value.copy(sunDir).normalize();
    },
    setLook(l) {
      if (l.shallow !== undefined) col(uniforms.shallow.value, l.shallow);
      if (l.deep !== undefined) col(uniforms.deep.value, l.deep);
      if (l.horizon !== undefined) col(uniforms.horizon.value, l.horizon);
      if (l.sky !== undefined) col(uniforms.skyCol.value, l.sky);
      if (l.sun !== undefined) col(uniforms.sunCol.value, l.sun);
      if (l.glitter !== undefined) uniforms.glitter.value = l.glitter;
      if (l.fogDistance !== undefined) uniforms.fogDist.value = l.fogDistance;
    },
    dispose() {
      for (const g of geos) g.dispose();
      shore.tex.dispose();
      material.dispose();
    },
  };
}
