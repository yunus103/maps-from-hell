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
      'Her kavşakta yol tarif ederim. Dinlersen bahşişin artar, her doğru dönüş beş lira.',
      'I give directions at every junction. Listen and your tip grows: five lira for every right turn.',
    ),
    captions: [t('Doğru dönüş → bahşiş ↑', 'Right turn → tip ↑')],
  },
  {
    id: 'lie',
    mood: 'deceptive',
    line: t(
      'Ama bazen yalan söylerim. Yersen bahşişinin yarısı benim kasaya. Yakalarsan paranın bir kısmı geri gelir.',
      'But sometimes I lie. Fall for it and half your tip goes into my safe. Catch it and some of your money comes back.',
    ),
    captions: [t('Yalanı yedin → yarısı kasaya', 'Fell for the lie → half to the safe'), t('Yalanı yakaladın → kasadan geri gelir', 'Caught the lie → money comes back')],
  },
  {
    id: 'tells',
    mood: 'neutral',
    line: t(
      'Bazen belli ederim: “şey” derim, kibarlaşırım, metreyi virgülüne kadar veririm, okum titrer. Doğru söylerken de olur ama. Güvenip güvenmemek sana kalmış.',
      'Sometimes it shows: I say “uh”, I get polite, I give the distance down to the decimal, my arrow glitches. It happens when I tell the truth too. Trust me or not, up to you.',
    ),
    captions: [t('Dört ipucu, hiçbiri kesin değil', 'Four signs, none of them certain')],
  },
  {
    id: 'mood',
    mood: 'annoyed',
    line: t(
      'Doğruyu söylerken dinlemezsen bahşişin düşer, ben de sinirlenirim. Sinirlenince inadına yanlış yol gösteririm, üstelik daha az belli ederim.',
      "Ignore me when I'm telling the truth and your tip drops, and I get angry. Angry, I send you the wrong way out of spite, and it shows less.",
    ),
    captions: [
      t('Doğruyu dinlemedin → bahşiş ↓, sinir ↑', 'Ignored the truth → tip ↓, anger ↑'),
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
      'Her haftanın bir hedefi var. Tutturdun mu terfi: zam, yeni bir güç, bir de benim kasa.',
      'Every week has a target. Hit it and you get promoted: a raise, a new power and my safe.',
    ),
    captions: [t('Haftanın hedefi → terfi, zam, yeni güç', 'Target of the week → promotion, raise, new power')],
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
