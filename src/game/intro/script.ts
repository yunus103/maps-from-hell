// The first-launch intro: what YOLDAŞ says and the one-line rule shown with it. Plain data, no view code; the staging
// is in ui/intro.ts. It only sets up who she is; how things work is the guide's part (game/guide.ts). Every rule here is a real one (shift.ts, orders.ts, yoldas/): change a rule, change its line and
// voice it again (tools/audio/gen-voice.mjs: clips are found by their text).
import type { L10n, Mood } from '../types';

export type IntroBeatId = 'hello' | 'lie' | 'catch' | 'top' | 'go';

export interface IntroBeat {
  id: IntroBeatId;
  line: L10n;
  mood: Mood;
  captions: L10n[]; // shown one after another over the beat, evenly unless the staging says otherwise
}

const t = (tr: string, en: string): L10n => ({ tr, en });

export const INTRO: IntroBeat[] = [
  {
    id: 'hello',
    mood: 'helpful',
    line: t(
      'Ben YOLDAŞ, navigasyonun. Sen de kuryesin: paket de taşırsın, yolcu da.',
      "I'm YOLDAŞ, your navigation app. You're the courier: you carry packages and passengers.",
    ),
    captions: [t('YOLDAŞ yolu söyler · Sen sürersin', 'YOLDAŞ navigates · You drive')],
  },
  {
    id: 'lie',
    mood: 'deceptive',
    line: t(
      'Arada yalan söylüyorum, baştan diyeyim. Yalanı yersen bahşişin yarısını alırım.',
      "I lie now and then, just so you know. Fall for it and I take half your tip.",
    ),
    captions: [t('Yalanı yuttun → bahşişin yarısı kasaya', 'Fell for the lie → half the tip to her safe')],
  },
  {
    id: 'catch',
    mood: 'annoyed',
    line: t(
      'Yakalarsan da bi kısmını geri veriyorum, mecbur.',
      'Catch me and I have to give some of it back.',
    ),
    captions: [t('Yalanı yakaladın → para geri gelir', 'Caught the lie → money comes back')],
  },
  {
    id: 'top',
    mood: 'annoyed',
    line: t(
      'En büyük rütbe “YOLDAŞ’a Muhtaç Değil”. Kim koyduysa Allah’ından bulsun.',
      'The top rank is “Doesn’t Need YOLDAŞ”. Whoever named it, I hope it comes back to bite them.',
    ),
    captions: [t('En büyük rütbe', 'The top rank')],
  },
  {
    id: 'go',
    mood: 'helpful',
    line: t(
      'Hadi, ilk iş deneme teslimatı. Geçersen işe alındın.',
      "Come on, first job's a trial delivery. Pass it and you're hired.",
    ),
    captions: [t('İlk iş: deneme teslimatı', 'First job: trial delivery')],
  },
];
