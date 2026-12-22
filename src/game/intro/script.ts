// The first-launch intro: what YOLDAŞ says and the one-line rule shown with it. Plain data, no view code; the staging
// is in ui/intro.ts. Every rule here is a real one (shift.ts, orders.ts, yoldas/): change a rule, change its line and
// voice it again (tools/audio/gen-voice.mjs: clips are found by their text).
import type { L10n, Mood } from '../types';

export type IntroBeatId =
  | 'hello' | 'board' | 'fired' | 'trust' | 'lie' | 'tells' | 'mood' | 'wallet' | 'ranks' | 'top' | 'go';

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
    id: 'board',
    mood: 'neutral',
    line: t(
      'Mesai on dakika. Siparişi seç, götür. Geç kalırsan bahşiş erir, çok geç kalırsan sipariş iptal.',
      "A shift is ten minutes. Pick an order, deliver it. Run late and the tip melts; run very late and the order's cancelled.",
    ),
    captions: [t('Mesai 10 dakika: 09:00 → 19:00', '10-minute shift: 09:00 → 19:00'), t('Geç → bahşiş erir · Çok geç → iptal', 'Late → tip melts · Very late → cancelled')],
  },
  {
    id: 'fired',
    mood: 'neutral',
    line: t(
      'Puanın üçün altına inerse ya da arabayı hurdaya çevirirsen mesai biter.',
      'If your rating drops below three, or you wreck the car, the shift is over.',
    ),
    captions: [t('★ 3’ün altı → hesap askıda', 'Below ★ 3 → suspended'), t('Araba hurda → mesai biter', 'Car wrecked → shift over')],
  },
  {
    id: 'trust',
    mood: 'helpful',
    line: t(
      'Her kavşakta yol tarif ederim. Dinlersen güven çarpanın artar, kazancın katlanır.',
      'I give directions at every junction. Listen and your trust multiplier rises; your earnings multiply.',
    ),
    captions: [t('Dinle → güven ↑ → kazanç katlanır', 'Listen → trust ↑ → earnings multiply')],
  },
  {
    id: 'lie',
    mood: 'deceptive',
    line: t(
      'Ama bazen yalan söylerim. Uyarsan duvara toslarsın, çarpan sıfırlanır. Yakalarsan çarpan artar.',
      'But sometimes I lie. Fall for it and you hit a wall, and the multiplier resets. Catch it and the multiplier goes up.',
    ),
    captions: [t('Yalana uydun → ×1', 'Fell for the lie → ×1'), t('Yalanı yakaladın → güven ↑', 'Caught the lie → trust ↑')],
  },
  {
    id: 'tells',
    mood: 'neutral',
    line: t(
      'Yalanda genelde belli ederim: “şey” derim, kibarlaşırım, metreyi virgülüne kadar veririm, okum titrer. Bana güvenip güvenmemek sana kalmış.',
      'When I lie, it usually shows: I say “uh”, I get polite, I give the distance down to the decimal, my arrow glitches. Whether you trust me is up to you.',
    ),
    captions: [t('Yalanın dört ipucu', 'Four signs of a lie')],
  },
  {
    id: 'mood',
    mood: 'annoyed',
    line: t(
      'Doğruyu söylerken dinlemezsen çarpan sıfırlanır, ben de sinirlenirim. Sinirlenince inadına yanlış yol gösteririm, üstelik daha az belli ederim.',
      "Ignore me when I'm telling the truth and the multiplier resets, and I get angry. Angry, I send you the wrong way out of spite, and it shows less.",
    ),
    captions: [
      t('Doğruyu dinlemedin → ×1, sinir ↑', 'Ignored the truth → ×1, anger ↑'),
      t('Sinirliyken inadına yalan, ipucu azalır', 'Angry → lies out of spite, fewer signs'),
      t('Dinle + zamanında teslim et → sakinleşir', 'Listen + deliver on time → calms down'),
    ],
  },
  {
    id: 'wallet',
    mood: 'helpful',
    line: t(
      'Kazanç mesai sonunda cüzdana geçer, kaza tamiri oradan düşer. Biriktir, yeni araç al.',
      'At the end of the shift your earnings go to the wallet, minus crash repairs. Save up and buy a new vehicle.',
    ),
    captions: [t('Kazanç − tamir → cüzdan', 'Earnings − repairs → wallet'), t('Cüzdan → yeni araç', 'Wallet → new vehicle')],
  },
  {
    id: 'ranks',
    mood: 'neutral',
    line: t(
      'Her yıldız bir rütbe puanı; rütbe atladıkça yeni araçlar, kartlar açılır.',
      'Every star is a rank point; each new rank unlocks vehicles and cards.',
    ),
    captions: [t('★ = rütbe puanı · Rütbe ↑ → yeni araç, kart', '★ = rank point · Rank ↑ → new vehicles, cards')],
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
