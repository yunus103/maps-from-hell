// Real swear words (owner-approved list, Dec 20 2026). Argo (lan, mal, salak, şerefsiz…) is not on it. With the
// Küfür filtresi setting on, a clip with one of these plays its bleeped copy (<hash>.b.mp3, made by
// tools/audio/bleep.mjs) and subtitles mask the word. Also read by the voicing tools, so keep it plain data + regex.
export const SWEAR_WORDS = [
  'siktir\\p{L}*', 'hassiktir\\p{L}*', 'sik\\p{L}*', 'amına', 'amk', 'amcık\\p{L}*', 'amı', 'orospu', 'piç\\p{L}*',
  'yarrak\\p{L}*', 'yavşa[kğ]\\p{L}*', 'pezevenk\\p{L}*', 'göt', 'götünü', 'götün', 'anan(?:ı|ın|a)', 'ebeni', 'ebenin',
  // English line texts have no clips; these only mask subtitles and the browser-voice fallback.
  'fuck\\p{L}*', 'motherfuck\\p{L}*', 'shit\\p{L}*', 'bullshit', 'bitch\\p{L}*', 'asshole\\p{L}*', 'bastard\\p{L}*',
  'cunt\\p{L}*', 'prick\\p{L}*',
];
const WORD = `(^|[^\\p{L}])(${SWEAR_WORDS.join('|')})(?!\\p{L})`; // no lookbehind: Safari before 16.4 has none
const ONE = new RegExp(WORD, 'iu');
const ALL = new RegExp(WORD, 'giu');

export const hasSwear = (text: string) => ONE.test(text);

// "siktir" -> "s••••r": first and last letter stay so the line still reads. Not '*': the HUD reads *x* as emphasis
// and the share clip strips asterisks.
export const maskSwears = (text: string) =>
  text.replace(ALL, (_m, before: string, w: string) => before + (w.length <= 2 ? w[0] + '•' : w[0] + '•'.repeat(w.length - 2) + w[w.length - 1]));

// Character ranges of the swear words in a text (for the bleep tool).
export const swearRanges = (text: string): [number, number][] => [...text.matchAll(ALL)].map((m) => [m.index + m[1].length, m.index + m[0].length]);

// Manifest list of clips that have a bleeped copy: lang -> speaker -> hashes.
export type BleepList = Partial<Record<string, Record<string, string[]>>>;

export const clipName = (hash: string, lang: string, speaker: string, bleep: BleepList | undefined, filter: boolean) =>
  filter && bleep?.[lang]?.[speaker]?.includes(hash) ? `${hash}.b` : hash;
