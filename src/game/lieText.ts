// The day's lie in one sentence, for the slip and the share card. Plain text, no DOM.
import { getLang, tx } from './lang';
import type { LieTold } from './shiftLog';
import type { BlockerKind, L10n } from './types';

// {me} … {Subj}: the player spoken to on the slip, or speaking on the card they share.
const T = {
  somewhere: { tr: 'Bir ara sokakta', en: 'In a side street' },
  on: { tr: '{street}’{suffix}', en: 'On {street}' },
  sent: { tr: '{at} {me} {into} yolladı', en: '{at} she sent {me} into {into}' },
  closed: { tr: '{at} {me} kapalı yola yolladı', en: '{at} she sent {me} down a closed road' },
  detour: { tr: '{at} {me} boşuna dolaştırdı', en: '{at} she sent {me} the long way round' },
  spite: { tr: '{at} {me} inadına ters yola soktu', en: '{at} she sent {me} the wrong way out of spite' },
  door: { tr: '{Me} yanlış kapıya yolladı', en: 'She sent {me} to the wrong door' },
  no_wall: { tr: '{at} yol duvar resmiydi, yutmadı{end}', en: '{at} the road was painted on a wall. {Subj} passed' },
  no_closed: { tr: '{at} kapalı yola yollayacaktı, yutmadı{end}', en: '{at} there was a closed road waiting. {Subj} passed' },
  no_detour: { tr: '{at} dolaştıracaktı, yutmadı{end}', en: '{at} she wanted the long way round. {Subj} didn’t' },
  no_spite: { tr: '{at} ters yola sokacaktı, yutmadı{end}', en: '{at} she wanted a wrong turn. {Subj} didn’t take it' },
  no_door: { tr: 'Yanlış kapıyı söyledi, doğrusunu buldu{end}', en: 'She named the wrong door. {Subj} found the right one' },
} satisfies Record<string, L10n>;
const YOU = { tr: { me: 'seni', Me: 'Seni', end: 'n', Subj: '' }, en: { me: 'you', Me: 'You', end: '', Subj: 'You' } };
const I = { tr: { me: 'beni', Me: 'Beni', end: 'm', Subj: '' }, en: { me: 'me', Me: 'Me', end: '', Subj: 'I' } };

const INTO: Record<BlockerKind, L10n> = {
  wall: { tr: 'duvara', en: 'a wall' },
  mural: { tr: 'üstüne yol çizilmiş duvara', en: 'a wall with a road painted on it' },
  stairs: { tr: 'merdivenlere', en: 'a flight of stairs' },
  bollards: { tr: 'dubalara', en: 'the bollards' },
  quay: { tr: 'denize', en: 'the sea' },
  mosque: { tr: 'cami duvarına', en: 'the wall of a mosque' },
  teagarden: { tr: 'çay bahçesine', en: 'a tea garden' },
  market: { tr: 'pazarın ortasına', en: 'the middle of a market' },
  pit: { tr: 'çukura', en: 'a pit' },
  parking: { tr: 'otoparka', en: 'a car park' },
  wedding: { tr: 'düğünün ortasına', en: 'the middle of a wedding' },
  van: { tr: 'yolu kapatan kamyonete', en: 'a van across the road' },
};

// Street names all end in a possessive ("Sokağı", "Caddesi"), so the locative is -nda or -nde by the last vowel.
const locative = (name: string): string => (/[aıou][^aıoueiöü]*$/i.test(name) ? 'nda' : 'nde');

export function lieText(lie: LieTold, mine = false): string {
  const at = lie.street ? tx(T.on, { street: lie.street, suffix: locative(lie.street) }) : tx(T.somewhere);
  const p = { at, ...(mine ? I : YOU)[getLang()], into: lie.blocker ? tx(INTO[lie.blocker]) : '' };
  if (lie.caught && lie.opening) return tx(T.no_wall, p);
  if (lie.caught) return tx(lie.kind === 'fake' ? T.no_closed : T[`no_${lie.kind}`], p);
  if (lie.kind !== 'fake') return tx(T[lie.kind], p);
  return tx(lie.blocker ? T.sent : T.closed, p);
}
