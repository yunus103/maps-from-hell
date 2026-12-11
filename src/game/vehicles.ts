// The four courier vehicles: physics, cargo rules, toughness and pay, all as data. Pure (no three.js), so the
// order logic and tools/orderSim.ts can read it.
import type { VehicleSpec } from '../car';
import type { ItemDef, L10n, PackageKind } from './types';
import { activeVehicleId } from './economy';

export type VehicleId = 'sedan' | 'moto' | 'van' | 'patpat';

export interface VehicleDef {
  id: VehicleId;
  name: L10n;
  blurb: L10n;
  emoji: string;
  price: number;
  // GLB under public/models/vehicles/ (true size: spec.scale only sizes the physics box); null = the hero sedan
  // scaled by spec.scale and tinted `paint` as a placeholder.
  model: string | null;
  paint: string; // stock colour
  camScale: number; // × chase-camera distance, so small and big vehicles fill the frame alike
  spec: VehicleSpec;
  damageMul: number; // × health lost per hit
  heavyLoad: number; // × the heavy-package drag and brake push (load.ts)
  noHeavy: boolean; // refuses heavy and bulky orders
  heavyFirst: boolean; // the board's slot B offers heavy before fragile
  fareMul: Partial<Record<PackageKind | 'bulky', number>>;
  tipMul: number;
  bars: { speed: number; handling: number; toughness: number; cargo: number }; // 1..5, garage display only
  perks: L10n[];
}

const t = (en: string, tr: string): L10n => ({ en, tr });

// Big items: a moto can't take them, a van is paid extra for them.
const BULKY = new Set(['washing_machine', 'tv', 'printer', 'wedding_cake', 'ficus']);
const isBulky = (i: ItemDef) => i.package === 'heavy' || BULKY.has(i.id);

export const VEHICLES: Record<VehicleId, VehicleDef> = {
  sedan: {
    id: 'sedan',
    name: t('Trusty Sedan', 'Emektar Sedan'),
    blurb: t('Takes anything, drifts like a dream, complains like a sedan.', 'Her şeyi alır, rüya gibi drift atar, sedan gibi söylenir.'),
    emoji: '🚗',
    price: 0,
    model: 'sedan.glb',
    paint: '#5a9be8',
    camScale: 1,
    spec: { massScale: 1, tune: {}, scale: { x: 1, y: 1, z: 1 } },
    damageMul: 1,
    heavyLoad: 1,
    noHeavy: false,
    heavyFirst: false,
    fareMul: {},
    tipMul: 1,
    bars: { speed: 3, handling: 4, toughness: 3, cargo: 3 },
    perks: [t('All-rounder: every order fits', 'Her işe yarar: her sipariş sığar')],
  },
  moto: {
    id: 'moto',
    name: t('Courier Moto', 'Kurye Motoru'),
    blurb: t('Zips through traffic. Folds like paper.', 'Trafiğin arasından süzülür. Kâğıt gibi katlanır.'),
    emoji: '🛵',
    price: 1200,
    model: 'moto.glb',
    paint: '#d9452e',
    camScale: 0.8,
    spec: {
      massScale: 0.55,
      // Box and wheelbase match moto.glb (0.72 m wide, ~1.95 m long); the yaw inertia and steer multipliers make up
      // for the short box so it turns like the earlier, sedan-sized tune (headless sim: same radii within ~20%).
      tune: {
        engineForce: 1.35, maxSpeed: 1.12, maxSteerDeg: 0.8, highSpeedSteer: 1.25, yawInertia: 1.6, frontGrip: 1.08,
        comHeight: 0.85, rollReduce: 1.8, boostForce: 1.2,
      },
      scale: { x: 0.39, y: 1, z: 0.434 },
    },
    damageMul: 1.6,
    heavyLoad: 1,
    noHeavy: true,
    heavyFirst: false,
    fareMul: { urgent: 1.25, normal: 1.15 },
    tipMul: 1,
    bars: { speed: 5, handling: 5, toughness: 1, cargo: 1 },
    perks: [
      t('+25% fare on urgent, +15% on food', 'Acil siparişte +%25, yemekte +%15 ücret'),
      t('No heavy or bulky parcels', 'Ağır ve büyük paket almaz'),
      t('Every hit hurts 60% more', 'Her darbe %60 daha çok acıtır'),
    ],
  },
  van: {
    id: 'van',
    name: t('Panel Van', 'Panelvan'),
    blurb: t('Washing machines? Bring them. Drifting? No.', 'Çamaşır makinesi mi? Getir. Drift mi? Hayır.'),
    emoji: '🚐',
    price: 2200,
    model: 'van.glb',
    paint: '#f0dcb0',
    camScale: 1.12,
    spec: {
      massScale: 1.6,
      tune: {
        engineForce: 0.78, maxSpeed: 0.78, yawInertia: 1.35, rearGrip: 1.15, handbrakeGrip: 1.5, driftAssist: 0.4,
        powerOversteer: 0.3, highSpeedStability: 2, comHeight: 1.25, maxSteerDeg: 0.92,
      },
      scale: { x: 1.04, y: 1.3, z: 1.07 }, // van.glb body 1.92 × 4.8 m; same wheelbase as the sedan
    },
    damageMul: 0.65,
    heavyLoad: 0.25,
    noHeavy: false,
    heavyFirst: true,
    fareMul: { heavy: 1.5, bulky: 1.5 },
    tipMul: 1,
    bars: { speed: 2, handling: 2, toughness: 4, cargo: 5 },
    perks: [
      t('+50% fare on heavy and bulky loads', 'Ağır ve büyük yükte +%50 ücret'),
      t('More heavy orders on the board', 'Panoda daha çok ağır iş'),
      t('Heavy loads barely slow it down', 'Ağır yük onu pek yavaşlatmaz'),
    ],
  },
  patpat: {
    id: 'patpat',
    name: t('Pat-pat Tractor', 'Pat-pat'),
    blurb: t('65 km/h of pure respect. Traffic makes way.', 'Saatte 65 km saf saygı. Trafik ona yol verir.'),
    emoji: '🚜',
    price: 3200,
    model: 'patpat.glb',
    paint: '#7a8a2e',
    camScale: 1,
    spec: {
      massScale: 2.2,
      tune: {
        engineForce: 1.1, maxSpeed: 0.4, maxSteerDeg: 1.15, yawInertia: 1.2, driftAssist: 0.3, powerOversteer: 0,
        frontGrip: 1.1, rearGrip: 1.25,
      },
      scale: { x: 1.02, y: 1.35, z: 0.855 }, // patpat.glb tractor + trailer, 1.88 × 3.85 m
    },
    damageMul: 0.4,
    heavyLoad: 0,
    noHeavy: false,
    heavyFirst: false,
    fareMul: {},
    tipMul: 1.35,
    bars: { speed: 1, handling: 2, toughness: 5, cargo: 4 },
    perks: [
      t('Customers tip 35% more for the show', 'Müşteri gösteriye %35 fazla bahşiş verir'),
      t('Shrugs off crashes, shoves traffic', 'Kazaya aldırmaz, trafiği iter'),
      t('Top speed: a brisk jog', 'Azami hız: tempolu yürüyüş'),
    ],
  },
};

export const VEHICLE_ORDER: VehicleId[] = ['sedan', 'moto', 'van', 'patpat'];

export const activeVehicle = (): VehicleDef => VEHICLES[activeVehicleId() as VehicleId] ?? VEHICLES.sedan;

export const carries = (v: VehicleDef, item: ItemDef): boolean => !(v.noHeavy && isBulky(item));

export function fareMulFor(v: VehicleDef, item: ItemDef): number {
  const bulky = isBulky(item) ? v.fareMul.bulky ?? 1 : 1;
  return Math.max(bulky, v.fareMul[item.package] ?? 1);
}
