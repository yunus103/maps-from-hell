import type { L10n } from './types';

export type CityId = 'istanbul' | 'izmir' | 'ankara';
export interface CityDef { id: CityId; name: L10n; blurb: L10n; open: boolean }

const SOON: L10n = { tr: 'Yakında', en: 'Coming soon' };

export const CITIES: CityDef[] = [
  { id: 'istanbul', name: { tr: 'İstanbul', en: 'Istanbul' }, blurb: { tr: 'Beşiktaş ve civarı', en: 'Beşiktaş and around' }, open: true },
  { id: 'izmir', name: { tr: 'İzmir', en: 'Izmir' }, blurb: SOON, open: false },
  { id: 'ankara', name: { tr: 'Ankara', en: 'Ankara' }, blurb: SOON, open: false },
];

export const cityById = (id: CityId): CityDef => CITIES.find((c) => c.id === id) ?? CITIES[0];

/** With one city open there is nothing to pick: a shift starts there. Null once there is a choice. */
export const soleCity = (): CityId | null => {
  const open = CITIES.filter((c) => c.open);
  return open.length === 1 ? open[0].id : null;
};
export const comingCities = (): CityDef[] => CITIES.filter((c) => !c.open);
