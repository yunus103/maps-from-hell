import type { UpdateId } from '../game/types';

// The icon (ui/icons/ file or emoji) and accent of a card drawn in code. YOLDAŞ's updates with painted art (UpdateDef.card)
// need none; the courier's cards are all drawn, in the family's green.
type Art = { icon: string; accent?: string };
const ART: Partial<Record<UpdateId, Art>> = {
  ad: { icon: 'watch_ad.svg', accent: 'var(--gold)' },
  traffic: { icon: 'traffic.svg', accent: 'var(--red)' },
  confessor: { icon: '😇', accent: '#e4b9a9' },
  scenic: { icon: '🌅', accent: 'var(--orange)' },
  convoy: { icon: '👰', accent: '#e4b9a9' },
  battery: { icon: '🪫', accent: 'var(--red)' },
  night: { icon: '🌙', accent: '#3f4f8a' },
  p_local: { icon: 'destination.svg' },
  p_ezber: { icon: 'destination.svg' },
  p_hunter: { icon: 'safe.svg' },
  p_credit: { icon: 'coin.svg' },
  p_fool: { icon: '🤡' },
  p_walls: { icon: '🧱' },
  p_buddy: { icon: '💐' },
  p_greedy: { icon: '🤑' },
  p_last: { icon: 'timer.svg' },
  p_haggle: { icon: '🤝' },
  p_sweet: { icon: 'passenger.svg' },
  p_box: { icon: 'fragile.svg' },
  p_kasko: { icon: 'health.svg' },
  p_sanayi: { icon: 'mechanic.svg' },
  p_sahin: { icon: 'drift.svg' },
  p_dede: { icon: 'drift.svg' },
  p_weaver: { icon: '✂️' },
};

export const cardArt = (id: UpdateId): Required<Art> => ({ icon: 'report.svg', accent: 'var(--orange)', ...ART[id] });
