// The day's lie in one sentence, for the slip and the share card. Plain text, no DOM.
import { getLang, tx } from './lang';
import type { LieTold } from './shiftLog';
import type { BlockerKind, L10n } from './types';

const T = {
  somewhere: { tr: 'Bir ara sokakta', en: 'In a side street' },
  on: { tr: '{street}’{suffix}', en: 'On {street}' },
  sent: { tr: '{at} seni {into} yolladı', en: '{at} she sent you into {into}' },
  closed: { tr: '{at} seni kapalı yola yolladı', en: '{at} she sent you down a closed road' },
  detour: { tr: '{at} seni boşuna dolaştırdı', en: '{at} she sent you the long way round' },
  spite: { tr: '{at} seni inadına ters yola soktu', en: '{at} she sent you the wrong way out of spite' },
  door: { tr: 'Seni yanlış kapıya yolladı', en: 'She sent you to the wrong door' },
  no_closed: { tr: '{at} kapalı yola yollayacaktı, yemedin', en: '{at} there was a closed road waiting. You passed' },
  no_detour: { tr: '{at} seni dolaştıracaktı, yemedin', en: '{at} she wanted the long way round. You didn’t' },
  no_spite: { tr: '{at} ters yola sokacaktı, yemedin', en: '{at} she wanted you to go wrong. You didn’t' },
  no_door: { tr: 'Yanlış kapıyı söyledi, sen doğrusunu buldun', en: 'She named the wrong door, you found the right one' },
} satisfies Record<string, L10n>;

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

export function lieText(lie: LieTold): string {
  const at = lie.street ? tx(T.on, { street: lie.street, suffix: locative(lie.street) }) : tx(T.somewhere);
  if (lie.caught) return tx(lie.kind === 'fake' ? T.no_closed : T[`no_${lie.kind}`], { at });
  if (lie.kind !== 'fake') return tx(T[lie.kind], { at });
  return lie.blocker ? tx(T.sent, { at, into: INTO[lie.blocker][getLang()] }) : tx(T.closed, { at });
}
