// The nine courier vehicles: physics, cargo rules, toughness and pay, all as data. Pure (no three.js), so the
// order logic and tools/orderSim.ts can read it.
import type { VehicleSpec } from '../car';
import type { ItemDef, L10n, PackageKind } from './types';
import { PARTS, activeParts, activeVehicleId, onEconomyChange, ownsVehicle, wonColor, type PartId, type PartLevels } from './economy';

export type VehicleId = 'sedan' | 'moto' | 'minivan' | 'van' | 'taxi' | 'hatch' | 'esuv' | 'muscle' | 'super';

// Engine voice, read by audio.ts every frame. Frequencies follow rpm / 30; sub and rough are mix levels of the
// half-frequency square and the 2.02x triangle; the lowpass cutoff is lpBase + rev * lpRev + throttle * lpThr.
export interface EngineSound {
  idle: number; // rpm at rest
  span: number; // rpm added across the rev range
  sub: number;
  rough: number;
  lpBase: number;
  lpRev: number;
  lpThr: number;
  vol: number; // × the engine gain
  electric: boolean; // sine whine instead of the saw / square / triangle combustion stack
}

export interface VehicleDef {
  id: VehicleId;
  name: L10n;
  blurb: L10n;
  emoji: string;
  price: number; // ₺, and what its parts cost goes by it
  won?: true; // never for sale: the daily track builds it (builds.ts). Not to be offered anywhere until it is owned
  // GLB under public/models/vehicles/ (true size: spec.scale only sizes the physics box); null = the hero sedan
  // scaled by spec.scale and tinted `paint` as a placeholder.
  model: string | null;
  paint: string; // stock colour; read it with factoryPaint()
  camScale: number; // × chase-camera distance, so small and big vehicles fill the frame alike
  spec: VehicleSpec;
  damageMul: number; // × health lost per hit
  heavyLoad: number; // × the heavy-package drag and brake push (load.ts)
  noHeavy: boolean; // refuses heavy and bulky orders
  heavyFirst: boolean; // the board's slot B offers heavy before fragile
  fareMul: Partial<Record<PackageKind | 'bulky', number>>;
  tipMul: number;
  fragileCare: number; // × condition lost by fragile packages (orders.updatePackage)
  sound: EngineSound;
  bars: { speed: number; grip: number; toughness: number; cargo: number }; // 1..5.5, garage display only
  turnCircle: number; // m across a full-lock U-turn at 20-30 km/h, measured with the real car: which streets fit one (route.ts)
  // What fits, for vehicle-specific orders: 0 small parcels only, 1 car boot, 2 big jobs (minivan, SUV), 3 biggest (panel van).
  cargoTier: 0 | 1 | 2 | 3;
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
    fragileCare: 1,
    sound: { idle: 850, span: 5200, sub: 1, rough: 0.25, lpBase: 260, lpRev: 900, lpThr: 500, vol: 1, electric: false },
    bars: { speed: 3, grip: 4, toughness: 3, cargo: 3 },
    turnCircle: 9.5,
    cargoTier: 1,
    perks: [t('All-rounder: every order fits', 'Her işe yarar: her sipariş sığar')],
  },
  moto: {
    id: 'moto',
    name: t('Courier Moto', 'Kurye Motoru'),
    blurb: t('Zips through traffic. Folds like paper.', 'Trafiğin arasından süzülür. Kâğıt gibi katlanır.'),
    emoji: '🛵',
    price: 2000,
    model: 'moto.glb',
    paint: '#d9452e',
    camScale: 0.8,
    spec: {
      massScale: 0.55,
      // Box and wheelbase match moto.glb (0.72 m wide, ~1.95 m long); the yaw inertia and steer multipliers make up
      // for the short box so it turns like the earlier, sedan-sized tune (headless sim: same radii within ~20%).
      tune: {
        engineForce: 1.35, maxSpeed: 1.12, maxSteerDeg: 0.8, highSpeedSteer: 1.25, yawInertia: 1.6, frontGrip: 1.08,
        comHeight: 0.85, rollReduce: 1.8,
        // A planted rear: with ESP off the short box otherwise spun out at 60 km/h on part throttle.
        rearGrip: 1.15, powerOversteer: 0.4,
      },
      scale: { x: 0.39, y: 1, z: 0.465 },
    },
    damageMul: 1.6,
    heavyLoad: 1,
    noHeavy: true,
    heavyFirst: false,
    fareMul: { urgent: 1.25, normal: 1.15 },
    tipMul: 1,
    fragileCare: 1,
    sound: { idle: 1300, span: 6200, sub: 0.35, rough: 0.45, lpBase: 500, lpRev: 1500, lpThr: 700, vol: 0.8, electric: false },
    bars: { speed: 5, grip: 5, toughness: 1, cargo: 1 },
    turnCircle: 6,
    cargoTier: 0,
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
    price: 6000,
    model: 'van.glb',
    paint: '#f0dcb0',
    camScale: 1.1,
    spec: {
      massScale: 1.6,
      tune: {
        engineForce: 0.78, maxSpeed: 0.78, yawInertia: 1.35, rearGrip: 1.15, handbrakeGrip: 1.2, driftAssist: 0.4,
        powerOversteer: 0.3, highSpeedStability: 2, comHeight: 1.25, maxSteerDeg: 0.92,
      },
      scale: { x: 1.1, y: 1.35, z: 1.08 }, // van.glb body 2.04 × 4.9 m, wheelbase 3.0 m
    },
    damageMul: 0.65,
    heavyLoad: 0.25,
    noHeavy: false,
    heavyFirst: true,
    fareMul: { heavy: 1.5, bulky: 1.5 },
    tipMul: 1,
    fragileCare: 1,
    sound: { idle: 680, span: 3600, sub: 1.1, rough: 0.7, lpBase: 230, lpRev: 700, lpThr: 450, vol: 1.05, electric: false },
    bars: { speed: 2, grip: 2, toughness: 4, cargo: 5 },
    turnCircle: 11,
    cargoTier: 3,
    perks: [
      t('+50% fare on heavy and bulky loads', 'Ağır ve büyük yükte +%50 ücret'),
      t('More heavy orders on the board', 'Panoda daha çok ağır iş'),
      t('Heavy loads barely slow it down', 'Ağır yük onu pek yavaşlatmaz'),
    ],
  },
  minivan: {
    id: 'minivan',
    name: t('Uncle-in-law Minivan', 'Enişte Minivan'),
    blurb: t('Family-size, pillow-soft, eats bulky stuff and never spills your cake.', 'Eniştenin gözbebeği. Yumuşacık gider, pastayı dökmez.'),
    emoji: '🚙',
    price: 4500,
    model: 'minivan.glb',
    paint: '#c9c4b8',
    camScale: 1.05,
    spec: {
      massScale: 1.25,
      tune: {
        engineForce: 0.95, maxSpeed: 0.92, comHeight: 1.15, rollReduce: 0.8, driftAssist: 0.7, yawInertia: 1.15, springK: 0.8,
        damperC: 0.85,
      },
      scale: { x: 1.02, y: 1.15, z: 0.96 },
    },
    damageMul: 1,
    heavyLoad: 1,
    noHeavy: false,
    heavyFirst: false,
    fareMul: { bulky: 1.2 },
    tipMul: 1,
    fragileCare: 0.6,
    sound: { idle: 700, span: 3800, sub: 1.1, rough: 0.3, lpBase: 200, lpRev: 600, lpThr: 350, vol: 1, electric: false },
    bars: { speed: 3, grip: 3, toughness: 3, cargo: 4 },
    turnCircle: 9.3,
    cargoTier: 2,
    perks: [
      t('+20% fare on bulky loads', 'Büyük yükte +%20 ücret'),
      t('Fragile packages lose 40% less condition', 'Kırılacak paketler %40 az hasar görür'),
      t('Soft suspension: leans in corners', 'Yumuşak süspansiyon: virajda yatar'),
    ],
  },
  taxi: {
    id: 'taxi',
    name: t('Taxi', 'Taksi'),
    blurb: t('Yellow, quick, always honking. Passengers love the show.', 'Korna onun dili. Yolcu bulmakta üstüne yok.'),
    emoji: '🚕',
    price: 7500,
    model: 'taxi.glb',
    paint: '#e2b231',
    camScale: 1,
    spec: {
      massScale: 1,
      tune: { engineForce: 1.1, maxSpeed: 1.05, maxSteerDeg: 1.05, yawInertia: 0.9, frontGrip: 1.05 },
      scale: { x: 1, y: 1, z: 1 },
    },
    damageMul: 1,
    heavyLoad: 1,
    noHeavy: false,
    heavyFirst: false,
    fareMul: { passenger: 1.4 },
    tipMul: 1.1,
    fragileCare: 1,
    sound: { idle: 900, span: 5400, sub: 0.8, rough: 0.3, lpBase: 340, lpRev: 1100, lpThr: 600, vol: 1, electric: false },
    bars: { speed: 4, grip: 4, toughness: 3, cargo: 2 },
    turnCircle: 9,
    cargoTier: 1,
    perks: [
      t('+40% fare on passenger rides', 'Yolcu işinde +%40 ücret'),
      t('Tips +10%', 'Bahşiş +%10'),
      t('Quick and sharp steering', 'Hızlı kalkar, keskin döner'),
    ],
  },
  hatch: {
    id: 'hatch',
    name: t('Pocket Rocket', 'Cep Roketi'),
    blurb: t('Small, angry, grippy. Parks anywhere, leaves everyone behind.', 'Küçük ama öfkeli. Yola yapışır, herkesi geride bırakır.'),
    emoji: '🏎️',
    price: 9000,
    model: 'hatch.glb',
    paint: '#d23b3b',
    camScale: 0.9,
    spec: {
      massScale: 0.85,
      tune: {
        engineForce: 1.3, maxSpeed: 1.12, frontGrip: 1.15, rearGrip: 1.1, yawInertia: 0.9, driftAssist: 1, driftGripLift: 1.2,
      },
      scale: { x: 0.93, y: 0.83, z: 0.84 },
    },
    damageMul: 1,
    heavyLoad: 1,
    noHeavy: false,
    heavyFirst: false,
    fareMul: { urgent: 1.2 },
    tipMul: 1,
    fragileCare: 1,
    sound: { idle: 1000, span: 6600, sub: 0.6, rough: 0.35, lpBase: 420, lpRev: 1500, lpThr: 700, vol: 1, electric: false },
    bars: { speed: 4, grip: 5, toughness: 2, cargo: 2 },
    turnCircle: 8,
    cargoTier: 1,
    perks: [
      t('+20% fare on urgent orders', 'Acil siparişte +%20 ücret'),
      t('Punchy launch', 'Seri kalkış'),
      t('Grippy and darty', 'Yola yapışır, çevik döner'),
    ],
  },
  esuv: {
    id: 'esuv',
    name: t('Spark', 'Kıvılcım'),
    blurb: t('Domestic, electric, silent. YOLDAŞ\'s cousin, so she goes easy on your money.', 'Yerli, elektrikli, sessiz. YOLDAŞ\'ın kuzeni, paranı biraz esirger.'),
    emoji: '🔌',
    price: 12000,
    model: 'esuv.glb',
    paint: '#2f6e8f',
    camScale: 1,
    spec: {
      massScale: 1.4,
      tune: { engineForce: 1.35, maxSpeed: 1.08, highSpeedStability: 1.6, rearGrip: 1.1, comHeight: 1.15, driftAssist: 0.8 },
      scale: { x: 1.05, y: 1, z: 1.02 },
      singleSpeed: true, // launch surge, no gears: car.ts updateGearbox
    },
    damageMul: 0.8,
    heavyLoad: 1,
    noHeavy: false,
    heavyFirst: false,
    fareMul: {},
    tipMul: 1,
    fragileCare: 1,
    // A soft motor whine: low at rest, rising with speed (audio.ts electric path), well under the combustion engines.
    sound: { idle: 1800, span: 16000, sub: 0.15, rough: 0.3, lpBase: 700, lpRev: 2200, lpThr: 300, vol: 0.9, electric: true },
    bars: { speed: 4, grip: 4, toughness: 4, cargo: 3 },
    turnCircle: 9.7,
    cargoTier: 2,
    perks: [
      t('Cousin discount: YOLDAŞ takes only half of her cut', 'Kuzen indirimi: YOLDAŞ komisyonunun yarısını alır'),
      t('Hits hurt 20% less', 'Darbeler %20 az acıtır'),
      t('Instant torque, very stable at speed', 'Anında tork, yüksek hızda bile sapasağlam'),
    ],
  },
  muscle: {
    id: 'muscle',
    name: t('Brawny', 'Kaslı'),
    blurb: t('V8, no manners. The tail wants to dance and you let it.', 'V8, terbiye yok. Arkası kaymak ister, sen de bırakırsın.'),
    emoji: '💪',
    price: 16000,
    model: 'muscle.glb',
    paint: '#c8471f', // burnt orange: black hid every body line
    camScale: 1,
    spec: {
      massScale: 1.2,
      tune: { engineForce: 1.55, maxSpeed: 1.3, rearGrip: 0.92, powerOversteer: 1.3, driftAssist: 1.1, yawInertia: 1.05 },
      scale: { x: 1, y: 0.85, z: 1.07 },
    },
    damageMul: 1,
    heavyLoad: 1,
    noHeavy: false,
    heavyFirst: false,
    fareMul: {},
    tipMul: 1.25,
    fragileCare: 1,
    sound: { idle: 520, span: 4200, sub: 1.7, rough: 0.8, lpBase: 220, lpRev: 800, lpThr: 600, vol: 1.2, electric: false },
    bars: { speed: 5, grip: 3, toughness: 3, cargo: 2 },
    turnCircle: 10,
    cargoTier: 1,
    perks: [
      t('Customers tip 25% more for the show', 'Müşteri gösteriye %25 fazla bahşiş verir'),
      t('Very fast, with a huge launch', 'Çok hızlı, kalkışı da sert'),
      t('Loose tail that is easy to hold in a drift', 'Arkası kolay kayar, drifti tutmak kolay'),
    ],
  },
  super: {
    id: 'super',
    name: t('Stallion', 'Aygır'),
    blurb: t('Pulled out of a scrapyard, and nobody has caught it since. Hates walls and speed bumps alike.', 'Hurdadan çıktı, o gün bugündür tutan yok. Duvarı da sevmez, kasisi de.'),
    emoji: '🐎',
    price: 16000,
    won: true,
    model: 'super.glb',
    paint: '#c4161c',
    camScale: 1,
    spec: {
      massScale: 1.1,
      tune: {
        engineForce: 1.9, maxSpeed: 1.45, frontGrip: 1.2, rearGrip: 1.24, powerOversteer: 0.7, yawInertia: 0.92, comHeight: 0.8, brakeForce: 1.2,
        highSpeedStability: 1.5,
      },
      scale: { x: 1.05, y: 0.8, z: 1.015 },
    },
    damageMul: 1.25,
    heavyLoad: 1,
    noHeavy: true,
    heavyFirst: false,
    fareMul: {},
    tipMul: 1,
    fragileCare: 1,
    // A flat-plane V8: next to no rumble, a hard edge, and it goes on revving where Kaslı has long changed gear.
    sound: { idle: 1150, span: 7600, sub: 0.25, rough: 0.6, lpBase: 520, lpRev: 2300, lpThr: 900, vol: 1.05, electric: false },
    bars: { speed: 5.5, grip: 5.5, toughness: 2, cargo: 1 },
    turnCircle: 9.5,
    cargoTier: 0,
    perks: [
      t('The fastest thing in the city, and it sticks to the road', 'Şehrin en hızlısı, yola da yapışır'),
      t('Every hit hurts 25% more', 'Her darbe %25 daha çok acıtır'),
      t('No heavy or bulky parcels', 'Ağır ve büyük paket almaz'),
    ],
  },
};

export const VEHICLE_ORDER: VehicleId[] = ['sedan', 'moto', 'minivan', 'van', 'taxi', 'hatch', 'esuv', 'muscle', 'super'];

/** To be bought: neither the player's already nor one that can only be won. */
export const forSale = (v: VehicleDef): boolean => !v.won && !ownsVehicle(v.id);
/** What the dealer shows. */
export const dealerVehicles = (): VehicleId[] => VEHICLE_ORDER.filter((id) => ownsVehicle(id) || forSale(VEHICLES[id]));
/** The stock colour; for a car that was won the one it was painted in. */
export const factoryPaint = (v: VehicleDef): string => wonColor(v.id) ?? v.paint;

// ---------- parts: three levels of engine, tyres and body per vehicle ----------
// Per level, on top of the vehicle's own tune. Tyres raise both axles alike and leave the handbrake's hold on the rear
// as it was, so a car keeps its balance and still breaks loose the same way.
const ENGINE = { force: 0.1, top: 0.04, vol: 0.1, sub: 0.15, rough: 0.12, open: 0.12 };
const TYRES = { grip: 0.07, brake: 0.08 };
const BODY = 0.15; // less damage per hit
const PAY_PER_LEVEL = 0.02;
const PART_BASE = [400, 500, 650]; // ₺ per level on the starter; dearer vehicles pay more

export const partPrice = (v: VehicleDef, level: number): number => Math.round((PART_BASE[level - 1] * (1 + v.price / 10000)) / 10) * 10;

function tuned(v: VehicleDef, { engine, tyres, body }: PartLevels): VehicleDef {
  const { tune } = v.spec;
  const grip = 1 + TYRES.grip * tyres;
  const open = 1 + ENGINE.open * engine;
  return {
    ...v,
    damageMul: v.damageMul * (1 - BODY * body),
    sound: {
      ...v.sound,
      vol: v.sound.vol * (1 + ENGINE.vol * engine), sub: v.sound.sub * (1 + ENGINE.sub * engine), rough: v.sound.rough * (1 + ENGINE.rough * engine),
      lpBase: v.sound.lpBase * open, lpRev: v.sound.lpRev * open, lpThr: v.sound.lpThr * open,
    },
    spec: {
      ...v.spec,
      tune: {
        ...tune,
        engineForce: (tune.engineForce ?? 1) * (1 + ENGINE.force * engine),
        maxSpeed: (tune.maxSpeed ?? 1) * (1 + ENGINE.top * engine),
        frontGrip: (tune.frontGrip ?? 1) * grip,
        rearGrip: (tune.rearGrip ?? 1) * grip,
        handbrakeGrip: (tune.handbrakeGrip ?? 1) / grip,
        brakeForce: (tune.brakeForce ?? 1) * (1 + TYRES.brake * tyres),
      },
    },
  };
}

// The vehicle with these part levels on. The same object for the same levels: car, look and sound rebuild on a new one.
const built = new Map<string, VehicleDef>();
export function withParts(v: VehicleDef, levels: PartLevels): VehicleDef {
  const key = [v.id, ...PARTS.map((p) => levels[p])].join();
  let out = built.get(key);
  if (!out) built.set(key, (out = tuned(VEHICLES[v.id], levels)));
  return out;
}

const resolve = () => withParts(VEHICLES[activeVehicleId() as VehicleId] ?? VEHICLES.sedan, activeParts());
let active = resolve();
onEconomyChange(() => (active = resolve()));
export const activeVehicle = (): VehicleDef => active; // parts included

// × every fare of the active vehicle: 1 stock, 1.18 with every part at its top.
export const partsPay = (): number => payOf(activeParts());
export const payOf = (l: PartLevels): number => 1 + PAY_PER_LEVEL * PARTS.reduce((n, p) => n + l[p], 0);
// × what a believed lie moves into YOLDAŞ's safe: the electric SUV is her cousin.
export const safeCutMul = (): number => (active.id === 'esuv' ? 0.5 : 1);

// Garage bars, 0..1: the vehicle's own 1..5.5 plus half a step per part level.
const BAR_PART: Partial<Record<keyof VehicleDef['bars'], PartId>> = { speed: 'engine', grip: 'tyres', toughness: 'body' };
export function barOf(v: VehicleDef, bar: keyof VehicleDef['bars'], levels: PartLevels): number {
  const part = BAR_PART[bar];
  return (v.bars[bar] + (part ? levels[part] * 0.5 : 0)) / 7;
}

export const carries = (v: VehicleDef, item: ItemDef): boolean => !(v.noHeavy && isBulky(item));

export function fareMulFor(v: VehicleDef, item: ItemDef): number {
  const bulky = isBulky(item) ? v.fareMul.bulky ?? 1 : 1;
  return Math.max(bulky, v.fareMul[item.package] ?? 1);
}
