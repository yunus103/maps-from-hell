import * as THREE from 'three';
import { markerFade } from '../game/markers';
import type { Markers, Place, TargetKind } from '../game/types';

// Order target: a thin painted ring on the ground and a small floating pin wearing the HUD icon. Same size at any
// distance and only shown close by (game/markers.ts). Colours match the HUD's pickup/drop-off legs.
const DECAL_RADIUS = 3.4; // m, plane half-size; the painted ring sits at RING_R
const RING_R = 2.8; // m (the order zone itself is 6 m: stopping anywhere near counts)
const DECAL_Y = 0.12; // clear of cobble bumps
const RIPPLE_PERIOD = 2.6; // s
const PIN_HEAD_R = 0.4; // m
const PIN_TIP_H = 1.0; // m from the tip to the head centre
const PIN_Y = 1.7; // m, tip height: just over a car roof
const PIN_BOB = 0.12; // m
const ICON_SIZE = 0.56; // m, medallion diameter
const COLORS: Record<TargetKind, number> = { pickup: 0xd9702e, dropoff: 0x2f7d4f };
const ICONS: Record<TargetKind, string> = { pickup: 'ui/icons/pickup.svg', dropoff: 'ui/icons/destination.svg' };
const CREAM = 0xf4ecd9;

const DECAL_VERT = /* glsl */ `
varying vec2 vUv;
void main() {
  vUv = uv * 2.0 - 1.0;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;

// A thin hand-painted ring (its width wobbles around the circle) with a cream inner line and one slow ripple.
const DECAL_FRAG = /* glsl */ `
uniform vec3 uColor;
uniform vec3 uCream;
uniform float uTime;
uniform float uRingR;
uniform float uRadius;
uniform float uOpacity;
varying vec2 vUv;
void main() {
  float r = length(vUv) * uRadius;
  float ang = atan(vUv.y, vUv.x);
  float wob = 0.03 * sin(ang * 7.0 + 1.3) + 0.02 * sin(ang * 13.0 - 0.7) + 0.015 * sin(ang * 23.0);
  float w = 0.16 + wob;
  float ring = smoothstep(uRingR - w - 0.08, uRingR - w, r) * (1.0 - smoothstep(uRingR + w, uRingR + w + 0.1, r));
  float inner = smoothstep(0.07, 0.0, abs(r - (uRingR - w - 0.12))) * 0.8;
  float ph = fract(uTime / ${RIPPLE_PERIOD.toFixed(2)});
  float rr = mix(0.6, uRingR - 0.3, ph);
  float ripple = (1.0 - smoothstep(0.0, 0.14, abs(r - rr))) * (1.0 - ph) * 0.35;
  vec3 col = mix(uColor, uCream, max(ripple * 0.6, inner));
  float a = clamp(max(max(ring, inner), ripple), 0.0, 1.0) * uOpacity;
  if (a < 0.003) discard;
  gl_FragColor = vec4(col, a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

// Teardrop: tip at the origin, head sphere of radius r centred h above it.
function pinGeometry(r: number, h: number): THREE.BufferGeometry {
  const pts: THREE.Vector2[] = [new THREE.Vector2(0, 0)];
  const start = -Math.PI / 2 + Math.acos(r / h); // where the tangent from the tip meets the head
  const steps = 12;
  for (let i = 0; i <= steps; i++) {
    const a = start + ((Math.PI / 2 - start) * i) / steps;
    pts.push(new THREE.Vector2(Math.max(Math.cos(a) * r, 0), h + Math.sin(a) * r));
  }
  const g = new THREE.LatheGeometry(pts, 20);
  g.computeVertexNormals();
  return g;
}

// The HUD icon on a cream medallion with a coloured rim, drawn once per kind.
function iconTexture(kind: TargetKind): THREE.CanvasTexture {
  const size = 128;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d')!;
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const draw = (img: HTMLImageElement | null) => {
    g.clearRect(0, 0, size, size);
    g.fillStyle = `#${COLORS[kind].toString(16).padStart(6, '0')}`;
    g.beginPath();
    g.arc(size / 2, size / 2, size / 2 - 1, 0, Math.PI * 2);
    g.fill();
    g.fillStyle = '#f4ecd9';
    g.beginPath();
    g.arc(size / 2, size / 2, size / 2 - 11, 0, Math.PI * 2);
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
  const decalMat = new THREE.ShaderMaterial({
    vertexShader: DECAL_VERT,
    fragmentShader: DECAL_FRAG,
    uniforms: {
      uColor: { value: new THREE.Color() },
      uCream: { value: new THREE.Color(CREAM) },
      uTime: { value: 0 },
      uRingR: { value: RING_R },
      uRadius: { value: DECAL_RADIUS },
      uOpacity: { value: 1 },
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

  const pin = new THREE.Group();
  const pinMat = new THREE.MeshStandardMaterial({ roughness: 0.55, metalness: 0, transparent: true });
  const pinBody = new THREE.Mesh(pinGeometry(PIN_HEAD_R, PIN_TIP_H), pinMat);
  pin.add(pinBody);
  const iconTex: Record<TargetKind, THREE.CanvasTexture> = { pickup: iconTexture('pickup'), dropoff: iconTexture('dropoff') };
  // The badge ignores depth so the car or a parked van never hides it; the short show range keeps it off walls.
  const iconMat = new THREE.SpriteMaterial({ map: iconTex.pickup, depthTest: false });
  const icon = new THREE.Sprite(iconMat);
  icon.scale.setScalar(ICON_SIZE);
  pin.add(icon);

  for (const m of [decal, pinBody, icon]) m.renderOrder = 3;
  icon.renderOrder = 4;
  group.add(decal, pin);
  let time = 0;
  let active = false;
  const toCam = new THREE.Vector3();

  function set(place: Place | null, kind: TargetKind | null) {
    active = !!place && !!kind;
    if (!place || !kind) {
      group.visible = false;
      return;
    }
    group.position.set(place.x, place.y, place.z);
    color.setHex(COLORS[kind]);
    decalMat.uniforms.uColor.value.copy(color);
    pinMat.color.copy(color);
    // A little self-light so the pin keeps its colour at dusk and in shadow.
    pinMat.emissive.copy(color).multiplyScalar(0.35);
    iconMat.map = iconTex[kind];
    iconMat.needsUpdate = true;
  }

  // hidden: a cutscene is framing the door the pin stands in front of.
  function update(dt: number, hidden = false) {
    const dx = camera.position.x - group.position.x;
    const dz = camera.position.z - group.position.z;
    const fade = active && !hidden ? markerFade(Math.hypot(dx, dz)) : 0;
    group.visible = fade > 0;
    if (!group.visible) return;
    time += dt;
    decalMat.uniforms.uTime.value = time;
    decalMat.uniforms.uOpacity.value = fade;
    pinMat.opacity = fade;
    iconMat.opacity = fade;
    pin.position.y = PIN_Y + PIN_BOB * Math.sin(time * 2.2);
    // The medallion sits on the camera side of the head so the body never hides it.
    toCam.set(dx, camera.position.y - group.position.y - pin.position.y, dz).normalize();
    icon.position.copy(toCam).multiplyScalar(PIN_HEAD_R * 1.02);
    icon.position.y += PIN_TIP_H;
  }

  return { set, update };
}
