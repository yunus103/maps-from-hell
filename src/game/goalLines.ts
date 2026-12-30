import type { L10n, Mood } from './types';

// YOLDAŞ on a dare done (goalWatch.ts). Merged into LINES (lines.ts); _m2 is her take when she is Sinirli or worse.

const t = (en: string, tr: string): L10n => ({ en, tr });

export const GOAL_LINES = {
  goal_done: {
    text: t("Huh. Didn't see that one coming.", 'Aa, yaptı valla. Hiç beklemiyodum.'),
    variants: [
      t("I only dared you because I thought you couldn't.", 'Yapamazsın diye sormuştum ya ben onu.'),
      t("Fine, there's your stamp. Don't get cocky.", 'İyi be, bastık damganı. Şımarma hemen.'),
      t('You cheated. I know you did.', 'Hile yaptın sen, di mi? Kesin yaptın.'),
      t("What, you want applause? Here's your money, move.", 'Ne o, alkış mı bekliyosun? Al paranı, yürü.'),
      t("Ugh. Now I'll have to find a harder one.", 'Of ya, şimdi bi de daha zorunu bulucam.'),
      t('Okay, okay, you did it. No need for that grin.', 'Tamam tamam, yaptın. Sırıtma öyle.'),
      t("Look at you. I'd be proud if I felt like it.", 'Vay be. Canım istese gurur duyardım.'),
    ],
    mood: 'sarcastic', emoji: '🙄🏅',
  },
  goal_done_m2: {
    text: t('Take your money and leave me alone!', 'Al paranı da düş yakamdan!'),
    variants: [
      t('THIS you can do. But turn right when I say right? No!', 'Bunu yapıyosun da, sağa dön deyince niye dönmüyosun lan!'),
      t("All right, you won! Stop looking at me!", 'Tamam be, kazandın! Bakma bana öyle!'),
    ],
    mood: 'annoyed', emoji: '😤🏅',
  },
} satisfies Record<string, { text: L10n; variants?: L10n[]; mood: Mood; emoji: string }>;

export type GoalLineId = keyof typeof GOAL_LINES;
