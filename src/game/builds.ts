// Cars the daily track rebuilds from scrap: one entry a car, seven days each. What a day brings to the car, its money and
// what comes on top. rewards.ts walks through the list, the look of every stage is buildLook.ts. Data only, plain TS.
import type { L10n } from './types';
import type { VehicleId } from './vehicles';

// In this order, one a day. The car as it stands after `n` days has the first n of them.
export const BUILD_STEPS = ['shell', 'wheels', 'engine', 'paint', 'bumper', 'extras', 'key'] as const;
export type BuildStep = (typeof BUILD_STEPS)[number];

export interface BuildColor { id: string; name: L10n; color: string }

export interface BuildDay {
  cash: number; // ₺ into the wallet, the same at every rank
  items?: string[]; // cosmetics given on top (cosmetics.ts ids)
}

export interface Build {
  vehicle: VehicleId; // yours with the key, never for sale
  days: Record<BuildStep, BuildDay>;
  colors: BuildColor[]; // to pick from on the day of the paint; the first one if the player does not choose
}

/** A car on its way: what the screens and the 3D stage draw. */
export interface BuildState {
  vehicle: VehicleId;
  done: number; // days collected, 0..7
  color: string; // hex; the build's first colour until one is picked
}

const t = (en: string, tr: string): L10n => ({ en, tr });

export const BUILDS: Build[] = [
  {
    vehicle: 'super',
    days: {
      shell: { cash: 80 },
      wheels: { cash: 100 },
      engine: { cash: 120 },
      paint: { cash: 140 },
      bumper: { cash: 150, items: ['front_kocbasi'] },
      extras: { cash: 160, items: ['horn_vapur', 'look_kasket'] },
      key: { cash: 250 },
    },
    colors: [
      { id: 'red', name: t('Tulip red', 'Lale kırmızısı'), color: '#c4161c' },
      { id: 'yellow', name: t('Quince yellow', 'Ayva sarısı'), color: '#f0b414' },
      { id: 'blue', name: t('Bosphorus blue', 'Boğaz mavisi'), color: '#1666b0' },
      { id: 'green', name: t('Tea green', 'Çay yeşili'), color: '#1f6b45' },
      { id: 'white', name: t('Ayran white', 'Ayran beyazı'), color: '#eceae3' },
      { id: 'black', name: t('Bitter tea', 'Demli siyah'), color: '#17181c' },
    ],
  },
];

export const buildOf = (vehicle: string): Build | undefined => BUILDS.find((b) => b.vehicle === vehicle);

const has = (s: BuildState, step: BuildStep) => s.done > BUILD_STEPS.indexOf(step);
/** What is on the car. Before the paint it is rust, before the bumper the nose stays rusty. */
export const buildParts = (s: BuildState) =>
  ({ wheels: has(s, 'wheels'), engine: has(s, 'engine'), paint: has(s, 'paint'), bumper: has(s, 'bumper'), extras: has(s, 'extras'), key: has(s, 'key') });
