import type { L10n, Lang } from './types';
import { readText, writeText } from '../storage';

const KEY = 'mfh.lang';

function initial(): Lang {
  const saved = readText(KEY);
  if (saved === 'en' || saved === 'tr') return saved;
  return navigator.language.toLowerCase().startsWith('tr') ? 'tr' : 'en';
}

let lang: Lang = initial();
const listeners = new Set<(l: Lang) => void>();

export const getLang = (): Lang => lang;

export function setLang(l: Lang) {
  lang = l;
  writeText(KEY, l);
  for (const f of listeners) f(l);
}

export function onLangChange(f: (l: Lang) => void) {
  listeners.add(f);
}

// Localised text with {name} placeholders filled.
export function tx(s: L10n, params?: Record<string, string | number>): string {
  let out = s[lang];
  if (params) for (const [k, v] of Object.entries(params)) out = out.replaceAll(`{${k}}`, String(v));
  return out;
}
