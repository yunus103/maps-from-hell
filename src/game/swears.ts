// Real swear words. Argo (lan, mal, salak, şerefsiz…) is not on it and stays, the owner's line. While the swear filter is
// on, and it is for everybody without the code (codes.ts), a clip with one of these plays its bleeped copy (<hash>.b.mp3,
// made by tools/audio/import-clips.mjs) and texts show signs instead. Also read by the voicing tools, so keep it plain
// data + regex.
export const SWEAR_WORDS = [
  'amına (?:koy|kod)\\p{L}*', // one bleep over all of it: the second word gives the first away
  'siktir\\p{L}*', 'hassiktir\\p{L}*', 'sik\\p{L}*', 'amına', 'amını', 'amk', 'amcık\\p{L}*', 'amı', 'orospu\\p{L}*', 'piç\\p{L}*',
  'yarrak\\p{L}*', 'yavşa[kğ]\\p{L}*', 'pezevenk\\p{L}*', 'göt', 'götü', 'götünü', 'götüne', 'götün', 'anan(?:ı|ın|a)', 'ebeni', 'ebenin',
  'sokayım', 'ibne\\p{L}*', 'puşt\\p{L}*',
  // English line texts have no clips; these only mask subtitles and the browser-voice fallback.
  'fuck\\p{L}*', 'motherfuck\\p{L}*', 'shit\\p{L}*', 'bullshit', 'bitch\\p{L}*', 'asshole\\p{L}*', 'bastard\\p{L}*',
  'cunt\\p{L}*', 'prick\\p{L}*', 'goddamn', 'dumbass\\p{L}*', 'piss\\p{L}*',
];
const WORD = `(^|[^\\p{L}])(${SWEAR_WORDS.join('|')})(?!\\p{L})`; // no lookbehind: Safari before 16.4 has none
const ONE = new RegExp(WORD, 'iu');
const ALL = new RegExp(WORD, 'giu');

export const hasSwear = (text: string) => ONE.test(text);

// "siktir" -> "#$@%#!": the signs of a comic book, always the same ones for the same word. A letter sign and a money or
// percent sign take turns with "!" last, because a line may not break between those; "*", "{", "&" and "<" mean
// something to the HUD, to fill() or to HTML.
function grawlix(word: string): string {
  let h = 0;
  for (let i = 0; i < word.length; i++) h = (h * 31 + word.charCodeAt(i)) >>> 0;
  const [a, b] = h & 1 ? '#@' : '@#';
  const [c, d] = h & 2 ? '$%' : '%$';
  return [a, c, b, d, a, c].slice(0, Math.min(7, Math.max(3, word.length)) - 1).join('') + '!';
}
export const maskSwears = (text: string) =>
  text.replace(ALL, (_m, before: string, swear: string) => before + swear.replace(/\p{L}+/gu, grawlix));

const MASK = /[#@][%$][#@%$]*!/g;
export const isMasked = (text: string) => text.search(MASK) >= 0;
export const dropMasks = (text: string) => text.replace(MASK, ''); // for a browser voice, which would read the signs out

// Character ranges of the swear words in a text (for the bleep tool).
export const swearRanges = (text: string): [number, number][] => [...text.matchAll(ALL)].map((m) => [m.index + m[1].length, m.index + m[0].length]);

// Manifest list of clips that have a bleeped copy: lang -> speaker -> hashes.
export type BleepList = Partial<Record<string, Record<string, string[]>>>;

/** The file a clip plays from; null when only the uncensored one exists and the filter is on. */
export function clipName(hash: string, lang: string, speaker: string, text: string, bleep: BleepList | undefined, filter: boolean): string | null {
  if (!filter) return hash;
  if (bleep?.[lang]?.[speaker]?.includes(hash)) return `${hash}.b`;
  return hasSwear(text) ? null : hash;
}
