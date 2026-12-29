// Everything there is to find, counted in one place: spots of the city, YOLDAŞ's updates, her kinds of lies, stories.
import { landmarks } from '../world/districtMap';
import { foundSpots } from './discovery';
import { MALFUNCTIONS, STORIES, isFound } from './progression';

export type CollectionKey = 'spots' | 'updates' | 'lies' | 'stories';
export const COLLECTION_KEYS: CollectionKey[] = ['spots', 'updates', 'lies', 'stories'];
export type Collections = Record<CollectionKey, { found: number; total: number }>;

export function collections(): Collections {
  const count = (list: { id: string }[], has: (id: string) => boolean) => ({ found: list.filter((e) => has(e.id)).length, total: list.length });
  const met = (id: string) => isFound('malfunction', id);
  const spots = foundSpots();
  return {
    spots: count(landmarks(), (id) => spots.includes(id)),
    updates: count(MALFUNCTIONS.filter((m) => m.id.startsWith('card_')), met),
    lies: count(MALFUNCTIONS.filter((m) => !m.id.startsWith('card_')), met),
    stories: count(STORIES, (id) => isFound('story', id)),
  };
}
