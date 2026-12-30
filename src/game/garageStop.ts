// Garage and dealer places on the map: drive into the ring and stop, and the garage screen opens (main pauses the
// shift). Like the mechanic, but the interaction is a menu. Works for any map that has 'garage'/'dealer' places.
import * as THREE from 'three';
import { ADDS_LIGHT } from '../direct';
import { splitTwoSided, twoSidedPair } from '../twoSided';
import { loanedVehicle } from './economy';
import type { CarSample, HudFx, L10n, Place, RoadGraph, ShiftState } from './types';

export type GarageTab = 'vehicles' | 'parts' | 'cosmetics';

const ZONE_RADIUS = 6; // m, same as the mechanic and order zones
const STOP_SPEED = 1; // m/s
const STOP_HOLD = 0.6; // s
const RING_INNER = 4.9;
const RING_OUTER = 5.5;
const BEAM_HEIGHT = 10;
const COLOR: Record<'garage' | 'dealer', number> = { garage: 0xf0b43c, dealer: 0x2f9d5f };
const TAB: Record<'garage' | 'dealer', GarageTab> = { garage: 'cosmetics', dealer: 'vehicles' };
const HINT: Record<'garage' | 'dealer', L10n> = {
  garage: { en: 'Stop in the ring to shop for bling', tr: 'Süs almak için halkada dur' },
  dealer: { en: 'Stop in the ring to see the dealer', tr: 'Galeri için halkada dur' },
};

const ON_LOAN: L10n = { en: 'This one is on loan. Come back after the shift.', tr: 'Bu araç emanet, mesaiden sonra gel.' };

type StopPlace = Place & { kind: 'garage' | 'dealer' };

export function createGarageStop(scene: THREE.Scene, graph: RoadGraph) {
  const places = graph.places.filter((p): p is StopPlace => p.kind === 'garage' || p.kind === 'dealer');
  const markers = places.map((p) => buildMarker(scene, p));
  let time = 0;
  let at: StopPlace | null = null;
  let hold = 0;
  let used = false; // opened this visit: leave the zone to re-arm
  const fx: HudFx[] = [];

  function update(dt: number, car: CarSample, s: ShiftState): { open: GarageTab | null; fx: HudFx[] } {
    fx.length = 0;
    if (places.length === 0) return { open: null, fx };
    time += dt;
    const live = s.phase === 'driving' || s.phase === 'free';
    const shown = live || s.pausedFrom === 'driving' || s.pausedFrom === 'free';
    const pulse = 1 + 0.25 * Math.sin(time * 2.5);
    for (const m of markers) {
      m.group.visible = shown;
      for (const b of m.beam) b.opacity = 0.22 * pulse;
    }
    if (!live) return { open: null, fx };

    const p = places.find((q) => Math.hypot(car.x - q.x, car.z - q.z) < ZONE_RADIUS) ?? null;
    // Here for an order: stopping hands it over, it doesn't open the shop.
    const onJob = [s.order, s.second].some((o) => o && p && (o.offer.pickup.id === p.id || o.offer.dropoff.id === p.id));
    if (p !== at) {
      at = p;
      hold = 0;
      used = false;
      if (p && !onJob) fx.push({ type: 'toast', text: p.name, sub: loanedVehicle() ? ON_LOAN : HINT[p.kind], icon: p.kind === 'garage' ? 'ui/items/tools.webp' : 'ui/garage/vehicles/hatch.webp', tone: 'info' });
    }
    if (onJob || loanedVehicle()) used = true;
    if (!p || used) return { open: null, fx };
    hold = car.speed < STOP_SPEED ? hold + dt : 0;
    if (hold < STOP_HOLD) return { open: null, fx };
    used = true;
    return { open: TAB[p.kind], fx };
  }

  return { update };
}

function buildMarker(scene: THREE.Scene, p: StopPlace) {
  const color = COLOR[p.kind];
  const common = { color, transparent: true, depthWrite: false, fog: false, side: THREE.DoubleSide };
  const beamMat = new THREE.MeshBasicMaterial({ ...common, opacity: 0.22, blending: THREE.AdditiveBlending });
  beamMat.defines = ADDS_LIGHT;
  const group = new THREE.Group();
  group.position.set(p.x, p.y, p.z);
  group.visible = false;
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, BEAM_HEIGHT, 20, 1, true), beamMat);
  beam.position.y = BEAM_HEIGHT / 2;
  const ring = new THREE.Mesh(new THREE.RingGeometry(RING_INNER, RING_OUTER, 48), new THREE.MeshBasicMaterial({ ...common, opacity: 0.7 }));
  const fill = new THREE.Mesh(new THREE.CircleGeometry(RING_INNER, 48), new THREE.MeshBasicMaterial({ ...common, opacity: 0.12 }));
  const beamPair = twoSidedPair(beamMat);
  splitTwoSided(beam, beamPair);
  splitTwoSided(ring, twoSidedPair(ring.material));
  splitTwoSided(fill, twoSidedPair(fill.material));
  ring.rotation.x = fill.rotation.x = -Math.PI / 2;
  ring.position.y = fill.position.y = 0.07;
  for (const m of [beam, ring, fill]) {
    m.renderOrder = 3;
    group.add(m);
  }
  scene.add(group);
  return { group, beam: beamPair };
}
