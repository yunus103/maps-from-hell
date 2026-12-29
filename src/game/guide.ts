import type { GamePhase, L10n } from './types';
import { careerShifts } from './progression';
import { readJSON, writeJSON } from '../storage';

// The first-time guide: what each part of the screen is for, shown the first time that part comes up. Content and
// what has been seen; ui/guide.ts lights the parts.
export interface GuideStep {
  id: string; // ui/guide.ts knows which element it is
  title: L10n;
  text: L10n;
  touchText?: L10n;
}
export interface GuideChapter {
  id: string;
  phases: GamePhase[];
  steps: GuideStep[];
}

export const CHAPTERS: GuideChapter[] = [
  {
    id: 'phone', phases: ['ftue', 'driving'],
    steps: [
      { id: 'phone', title: { tr: 'Telefon', en: 'The phone' }, text: { tr: "YOLDAŞ'ın tarifi burada.", en: "YOLDAŞ's directions are here." } },
      { id: 'arrow', title: { tr: 'Hedef oku', en: 'Target arrow' }, text: { tr: 'Gideceğin yerin yönü ve uzaklığı.', en: 'Which way your target is, and how far.' } },
      {
        id: 'mood', title: { tr: "YOLDAŞ'ın ruh hali", en: "YOLDAŞ's mood" },
        text: { tr: 'Doğruyu söylerken dinlemezsen sinirlenir. Dinledikçe sakinleşir.', en: "Ignore her when she's right and she gets angry. Listen and she calms down." },
      },
    ],
  },
  {
    id: 'title', phases: ['title'],
    steps: [
      { id: 'more', title: { tr: 'Diğer', en: 'More' }, text: { tr: 'Ayarlar, rütbeler ve kart rehberi burada. Bu rehberi de buradan tekrar açabilirsin.', en: 'Settings, ranks and the card guide are here. You can also open this guide again.' } },
      { id: 'furious', title: { tr: 'YOLDAŞ hep küplere binmiş', en: 'YOLDAŞ is always livid' }, text: { tr: 'Açarsan YOLDAŞ hep sinirli olur, hiç sakinleşmez.', en: 'Turn it on and she stays angry the whole time.' } },
      { id: 'swear', title: { tr: 'Küfür filtresi', en: 'Swear filter' }, text: { tr: "Açarsan küfürler bip'lenir.", en: 'Turn it on and swearing is bleeped.' } },
      { id: 'clip', title: { tr: 'Klip kaydı', en: 'Clip recording' }, text: { tr: 'Açıkken son sürüşünü hep hafızada tutar, istediğin anı video olarak kaydedersin.', en: 'While on, it keeps your last seconds of driving, ready to save as a video.' } },
    ],
  },
  {
    id: 'update', phases: ['update'],
    steps: [
      { id: 'update', title: { tr: 'YOLDAŞ güncellemesi', en: 'YOLDAŞ update' }, text: { tr: 'Her mesai yeni bir tane gelir, oyunu değiştirir. Hafta bitene kadar hepsi yüklü kalır.', en: 'Each shift brings a new one that changes the game. They all stay until the week ends.' } },
    ],
  },
  {
    id: 'cards', phases: ['cards'],
    steps: [
      { id: 'cards', title: { tr: 'Kurye kartı', en: 'Courier card' }, text: { tr: 'Sana özellik kazandırır. Birini seç, hafta bitene kadar senin.', en: 'Gives you an edge. Pick one, it is yours until the week ends.' } },
    ],
  },
  {
    id: 'board', phases: ['board'],
    steps: [
      { id: 'ticket', title: { tr: 'Sipariş kartı', en: 'Order card' }, text: { tr: 'Nereden alıp nereye götüreceğin, süren ve kazancın. Birini seç.', en: 'Where to pick up, where to deliver, your time and your pay. Pick one.' } },
    ],
  },
  {
    id: 'drive', phases: ['driving'],
    steps: [
      { id: 'tip', title: { tr: 'Bahşiş', en: 'Tip' }, text: { tr: 'Seni yaklaştıran her doğru dönüşte artar. Geç kalırsan erir.', en: 'Grows with every right turn that brings you closer. Melts when you are late.' } },
      { id: 'safe', title: { tr: "YOLDAŞ'ın kasası", en: "YOLDAŞ's safe" }, text: { tr: 'Yuttuğun yalanların parası burada birikir. Haftanın hedefini tutturursan hepsi senin.', en: "Money from the lies you fell for piles up here. Reach the week's target and it is all yours." } },
      { id: 'clock', title: { tr: 'Saat', en: 'Clock' }, text: { tr: "Mesai 10 dakika sürer, 19:00'da biter.", en: 'A shift lasts 10 minutes and ends at 19:00.' } },
      { id: 'condition', title: { tr: 'Puan ve araba', en: 'Rating and car' }, text: { tr: "Puanın 3'ün altına inerse ya da araba hurdaya dönerse mesai erken biter.", en: 'If your rating drops below 3 or the car is wrecked, the shift ends early.' } },
      {
        id: 'save_clip', title: { tr: 'Klip düğmesi', en: 'Clip button' },
        text: { tr: 'Az önceki sürüşünü video olarak kaydeder. Kısayolu K.', en: 'Saves the drive you just had as a video. Shortcut: K.' },
        touchText: { tr: 'Az önceki sürüşünü video olarak kaydeder.', en: 'Saves the drive you just had as a video.' },
      },
      {
        id: 'pause', title: { tr: 'Duraklat', en: 'Pause' },
        text: { tr: "Esc'ye bas. Şehir haritası ve ayarlar orada.", en: 'Press Esc. The city map and the settings are there.' },
        touchText: { tr: 'Şehir haritası ve ayarlar burada.', en: 'The city map and the settings are here.' },
      },
    ],
  },
  {
    id: 'week', phases: ['shiftEnd'],
    steps: [
      { id: 'week', title: { tr: 'Haftanın hedefi', en: "The week's target" }, text: { tr: 'Bu hafta {n} mesaide {pay} kazan. Tutturursan terfi ve zam alırsın.', en: 'Earn {pay} in {n} shifts this week. Make it and you get a promotion and a raise.' } },
      { id: 'wallet', title: { tr: 'Cüzdan', en: 'Wallet' }, text: { tr: 'Kazancın burada. Tamir parası da buradan gider.', en: 'Your earnings are here. Repairs are paid from it too.' } },
      { id: 'garage', title: { tr: 'Garaj', en: 'Garage' }, text: { tr: 'Motor, lastik ve kasa yükselt ya da yeni araç al.', en: 'Upgrade the engine, tyres and body, or buy a new vehicle.' } },
    ],
  },
];

const SEEN_KEY = 'mfh.guide.v1';
let seen: string[] | null = null;
// Whoever worked a shift before the guide existed knows the screen; the title's menu still shows it on request.
const load = (): string[] => (seen ??= readJSON<string[] | null>(SEEN_KEY, null) ?? (careerShifts() > 0 ? CHAPTERS.map((c) => c.id) : []));
function store(ids: string[]) {
  seen = ids;
  writeJSON(SEEN_KEY, ids);
}

export const nextChapter = (phase: GamePhase): GuideChapter | undefined => {
  const have = load();
  return have.length === CHAPTERS.length ? undefined : CHAPTERS.find((c) => c.phases.includes(phase) && !have.includes(c.id));
};
export const chapterSeen = (id: string) => store([...load(), id]);
export const skipGuide = () => store(CHAPTERS.map((c) => c.id));
export const restartGuide = () => store([]);
