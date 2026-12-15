import * as THREE from 'three';
import { splitTwoSided, twoSidedPair } from '../twoSided';
import type { Markers, Place, TargetKind } from './types';

// Order target: a painted ground decal with ripples (≈ the shift zone), a floating map pin wearing the HUD icon,
// and a soft light column that only shows from far away. Colours match the HUD's pickup/drop-off legs.
const DECAL_RADIUS = 6.2; // m, plane half-size; the painted ring sits at RING_R
const RING_R = 5.2; // ≈ shift ZONE_RADIUS
const DECAL_Y = 0.12; // clear of cobble bumps
const RIPPLE_PERIOD = 1.8; // s
const PIN_HEAD_R = 0.75; // m
const PIN_TIP_H = 1.9; // m from the tip to the head centre
const PIN_Y = 1.5; // m, tip height at scale 1: low enough to sit in the chase view right next to the zone
const PIN_BOB = 0.18; // m
// The pin grows with distance so it keeps a readable size on screen.
const PIN_SCALE_NEAR = 14; // m: the near size up to here
const PIN_SCALE_MIN = 1.2;
const PIN_SCALE_MAX = 4;
const ICON_SIZE = 1.05; // m, medallion diameter at scale 1
// Light column: hidden up close (it would fill the screen), fades in with distance.
const BEAM_FADE_NEAR = 35; // m
const BEAM_FADE_FAR = 80;
const BEAM_HEIGHT = 70;
const BEAM_WIDTH = 3.2;
const BEAM_OPACITY = 0.5;
const COLORS: Record<TargetKind, number> = { pickup: 0xd9702e, dropoff: 0x2f7d4f };
const ICONS: Record<TargetKind, string> = { pickup: 'ui/icons/pickup.svg', dropoff: 'ui/icons/destination.svg' };
const CREAM = 0xf4ecd9;

const DECAL_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv * 2.0 - 1.0;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;

// Soft wash inside, a hand-painted ring (its width wobbles around the circle), and ripples drifting outward.
const DECAL_FRAG = /* glsl */ `
uniform vec3 uColor;
uniform vec3 uCream;
uniform float uTime;
uniform float uRingR;
uniform float uRadius;
varying vec2 vUv;
void main() {
  float r = length(vUv) * uRadius;
  float ang = atan(vUv.y, vUv.x);
  float wob = 0.06 * sin(ang * 7.0 + 1.3) + 0.04 * sin(ang * 13.0 - 0.7) + 0.03 * sin(ang * 23.0);
  float w = 0.42 + wob;
  float ring = smoothstep(uRingR - w - 0.12, uRingR - w, r) * (1.0 - smoothstep(uRingR + w, uRingR + w + 0.18, r));
  float edge = smoothstep(uRingR - 0.06, uRingR + 0.02, r) * ring; // lighter outer lip, like a second brush pass
  float wash = (1.0 - smoothstep(uRingR - 1.2, uRingR - 0.2, r)) * (0.2 + 0.15 * smoothstep(uRingR - 2.5, uRingR - 0.5, r));
  float ripple = 0.0;
  for (int i = 0; i < 2; i++) {
    float ph = fract(uTime / ${RIPPLE_PERIOD.toFixed(2)} + float(i) * 0.5);
    float rr = mix(1.0, uRingR - 0.3, ph);
    ripple += (1.0 - smoothstep(0.0, 0.22, abs(r - rr))) * (1.0 - ph) * 0.55;
  }
  float halo = (1.0 - smoothstep(uRingR, uRingR + 0.9, r)) * smoothstep(uRingR - 0.2, uRingR + 0.3, r) * 0.3;
  // A cream inner line keeps the ring readable on dark asphalt as well as on warm cobbles.
  float inner = smoothstep(0.12, 0.0, abs(r - (uRingR - w - 0.2))) * 0.85;
  vec3 col = mix(uColor, uCream, max(max(edge * 0.55, ripple * 0.6), inner));
  float a = clamp(max(max(ring, wash), max(max(ripple, halo), inner)), 0.0, 1.0);
  if (a < 0.003) discard;
  gl_FragColor = vec4(col, a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const BEAM_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;

// Soft-edged column, brightest at the base, dissolving upward.
const BEAM_FRAG = /* glsl */ `
uniform vec3 uColor;
uniform vec3 uCream;
uniform float uOpacity;
varying vec2 vUv;
void main() {
  float x = abs(vUv.x * 2.0 - 1.0);
  float body = pow(1.0 - x, 2.0);
  float core = pow(1.0 - x, 8.0);
  float fall = pow(1.0 - vUv.y, 1.6);
  float a = (body * 0.6 + core * 0.4) * fall * uOpacity;
  if (a < 0.003) discard;
  gl_FragColor = vec4(mix(uColor, uCream, core * 0.5), a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// Teardrop: tip at the origin, head sphere of radius r centred h above it.
function pinGeometry(r: number, h: number): THREE.BufferGeometry {
  const pts: THREE.Vector2[] = [new THREE.Vector2(0, 0)];
  const start = -Math.PI / 2 + Math.acos(r / h); // where the tangent from the tip meets the head
  const steps = 14;
  for (let i = 0; i <= steps; i++) {
    const a = start + ((Math.PI / 2 - start) * i) / steps;
    pts.push(new THREE.Vector2(Math.max(Math.cos(a) * r, 0), h + Math.sin(a) * r));
  }
  const g = new THREE.LatheGeometry(pts, 28);
  g.computeVertexNormals();
  return g;
}

// The HUD icon on a cream medallion with a coloured rim, drawn once per kind.
function iconTexture(kind: TargetKind): THREE.CanvasTexture {
  const size = 256;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const draw = (img: HTMLImageElement | null) => {
    g.clearRect(0, 0, size, size);
    const col = `#${COLORS[kind].toString(16).padStart(6, '0')}`;
    g.fillStyle = col;
    g.beginPath();
    g.arc(size / 2, size / 2, size / 2 - 2, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = '#f4ecd9';
    g.beginPath();
    g.arc(size / 2, size / 2, size / 2 - 22, 0, Math.PI * 2);
    g.fill();
    if (img) g.drawImage(img, size * 0.2, size * 0.2, size * 0.6, size * 0.6);
    tex.needsUpdate = true;
  };
  draw(null);
  const img = new Image();
  img.onload = () => draw(img);
  img.src = ICONS[kind];
  return tex;
}

export function createMarkers(scene: THREE.Scene, camera: THREE.Camera): Markers {
  const group = new THREE.Group();
  group.visible = false;
  scene.add(group);

  const color = new THREE.Color();
  const cream = new THREE.Color(CREAM);

  const decalMat = new THREE.ShaderMaterial({
    vertexShader: DECAL_VERT,
    fragmentShader: DECAL_FRAG,
    uniforms: {
      uColor: { value: new THREE.Color() },
      uCream: { value: cream },
      uTime: { value: 0 },
      uRingR: { value: RING_R },
      uRadius: { value: DECAL_RADIUS },
    },
    transparent: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -4,
  });
  const decal = new THREE.Mesh(new THREE.PlaneGeometry(DECAL_RADIUS * 2, DECAL_RADIUS * 2), decalMat);
  decal.rotation.x = -Math.PI / 2;
  decal.position.y = DECAL_Y;

  const beamMat = new THREE.ShaderMaterial({
    vertexShader: BEAM_VERT,
    fragmentShader: BEAM_FRAG,
    uniforms: { uColor: { value: new THREE.Color() }, uCream: { value: cream }, uOpacity: { value: 0 } },
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const beamGeo = new THREE.PlaneGeometry(BEAM_WIDTH, BEAM_HEIGHT);
  beamGeo.translate(0, BEAM_HEIGHT / 2, 0);
  const beam = new THREE.Mesh(beamGeo, beamMat);
  splitTwoSided(beam, twoSidedPair(beamMat)); // the halves share beamMat's uniforms

  const pin = new THREE.Group();
  const pinMat = new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0, fog: false });
  const pinBody = new THREE.Mesh(pinGeometry(PIN_HEAD_R, PIN_TIP_H), pinMat);
  pin.add(pinBody);
  const iconTex: Record<TargetKind, THREE.CanvasTexture> = { pickup: iconTexture('pickup'), dropoff: iconTexture('dropoff') };
  // The badge ignores depth so the target never hides behind the car, a parked van or a corner.
  const iconMat = new THREE.SpriteMaterial({ map: iconTex.pickup, fog: false, depthTest: false });
  const icon = new THREE.Sprite(iconMat);
  icon.scale.setScalar(ICON_SIZE);
  pin.add(icon);

  for (const m of [decal, beam, pinBody, icon]) {
    m.renderOrder = 3;
    m.frustumCulled = false;
  }
  icon.renderOrder = 4;
  group.add(decal, beam, pin);
  let time = 0;
  const toCam = new THREE.Vector3();

  let active = false;

  function set(place: Place | null, kind: TargetKind | null) {
    active = !!place && !!kind;
    if (!place || !kind) {
      group.visible = false;
      return;
    }
    group.position.set(place.x, place.y, place.z);
    color.setHex(COLORS[kind]);
    decalMat.uniforms.uColor.value.copy(color);
    beamMat.uniforms.uColor.value.copy(color);
    pinMat.color.copy(color);
    // A little self-light so the pin keeps its colour at dusk and in shadow.
    pinMat.emissive.copy(color).multiplyScalar(0.35);
    iconMat.map = iconTex[kind];
    iconMat.needsUpdate = true;
    group.visible = true;
  }

  // hidden: a cutscene is framing the door the pin stands in front of.
  function update(dt: number, hidden = false) {
    group.visible = active && !hidden;
    if (!group.visible) return;
    time += dt;
    decalMat.uniforms.uTime.value = time;
    const dx = camera.position.x - group.position.x;
    const dz = camera.position.z - group.position.z;
    const d = Math.hypot(dx, dz);

    const s = Math.min(PIN_SCALE_MAX, Math.max(PIN_SCALE_MIN, d / PIN_SCALE_NEAR));
    pin.scale.setScalar(s);
    pin.position.y = (PIN_Y + PIN_BOB * Math.sin(time * 2.2)) * s;
    // The medallion sits on the camera side of the head so the body never hides it.
    toCam.set(dx, camera.position.y - group.position.y - pin.position.y, dz).normalize();
    icon.position.copy(toCam).multiplyScalar(PIN_HEAD_R * 1.02);
    icon.position.y += PIN_TIP_H;

    const far = Math.min(1, Math.max(0, (d - BEAM_FADE_NEAR) / (BEAM_FADE_FAR - BEAM_FADE_NEAR)));
    beam.visible = far > 0;
    beamMat.uniforms.uOpacity.value = BEAM_OPACITY * far * (0.85 + 0.15 * Math.sin(time * 2));
    beam.rotation.y = Math.atan2(dx, dz); // cylindrical billboard
    beam.scale.x = Math.min(3, Math.max(1, d / 60));
  }

  return { set, update };
}
