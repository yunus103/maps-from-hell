// Which cards the player has already been shown on a pick screen (drives the "NEW" badge).
import { readJSON, writeJSON } from '../storage';
import type { UpdateId } from './types';

const KEY = 'mfh.cardsSeen.v1';
let seen: UpdateId[] | null = null;
const load = (): UpdateId[] => (seen ??= readJSON<UpdateId[]>(KEY, []));

export const isSeen = (id: UpdateId): boolean => load().includes(id);

export function markSeen(ids: UpdateId[]): void {
  const have = load();
  const fresh = ids.filter((id) => !have.includes(id));
  if (fresh.length === 0) return;
  seen = [...have, ...fresh];
  writeJSON(KEY, seen);
}
