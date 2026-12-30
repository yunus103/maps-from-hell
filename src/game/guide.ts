import type { GamePhase, L10n, NavView, ShiftState } from './types';
import { careerShifts } from './progression';
import { readJSON, writeJSON } from '../storage';

// The first-time guide: what each part of the screen is for, told when that part first matters. Content, the moment
// each chapter waits for and what has been seen; ui/guide.ts lights the parts.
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
  // On the road: true at the moment the part first means something. Once true the chapter waits for a calm stretch.
  moment?(s: ShiftState, nav: NavView): boolean;
  after?(): boolean; // not before this
}

const WORN_HEALTH = 75;
const WORN_RATING = 4.5; // of 5

export const CHAPTERS: GuideChapter[] = [
  {
    id: 'phone', phases: ['ftue', 'driving'], // the intro shows it too (main.ts)
    steps: [{ id: 'phone', title: { tr: 'Telefon', en: 'The phone' }, text: { tr: "YOLDAŞ'ın tarifi burada.", en: "YOLDAŞ's directions are here." } }],
  },
  {
    id: 'arrow', phases: ['ftue', 'driving'], moment: (_, nav) => nav.icon === 'recalc',
    steps: [{ id: 'arrow', title: { tr: 'Hedef oku', en: 'Target arrow' }, text: { tr: 'Yolu şaşırırsan buna bak: gideceğin yerin yönü ve uzaklığı.', en: 'Lost? Look here: which way your target is, and how far.' } }],
  },
  {
    id: 'mood', phases: ['driving'], moment: (_, nav) => nav.mood > 0,
    steps: [
      {
        id: 'mood', title: { tr: "YOLDAŞ'ın ruh hali", en: "YOLDAŞ's mood" },
        text: { tr: 'Doğruyu söylerken dinlemezsen sinirlenir. Dinledikçe sakinleşir.', en: "Ignore her when she's right and she gets angry. Listen and she calms down." },
      },
    ],
  },
  {
    id: 'safe', phases: ['driving'], moment: (s) => s.safe > 0,
    steps: [{ id: 'safe', title: { tr: "YOLDAŞ'ın kasası", en: "YOLDAŞ's safe" }, text: { tr: 'Yuttuğun yalanların parası burada birikir. Haftanın hedefini tutturursan hepsi senin.', en: "Money from the lies you fell for piles up here. Reach the week's target and it is all yours." } }],
  },
  {
    id: 'load', phases: ['driving'], moment: (s) => (s.order?.loadLoss ?? 0) > 0,
    steps: [{ id: 'load', title: { tr: 'Taşıdığın yük', en: 'Your load' }, text: { tr: 'Çarptıkça hasar alır, bahşişin azalır.', en: 'Every hit damages it, and your tip shrinks.' } }],
  },
  {
    id: 'tip', phases: ['driving'], moment: ({ order }) => !!order && order.tip !== order.offer.tipStart,
    steps: [{ id: 'tip', title: { tr: 'Bahşiş', en: 'Tip' }, text: { tr: 'Seni yaklaştıran her doğru dönüşte artar. Geç kalırsan erir.', en: 'Grows with every right turn that brings you closer. Melts when you are late.' } }],
  },
  {
    id: 'condition', phases: ['driving'], moment: (s) => s.health < WORN_HEALTH || s.rating < WORN_RATING,
    steps: [{ id: 'condition', title: { tr: 'Puan ve araba', en: 'Rating and car' }, text: { tr: "Puanın 3'ün altına inerse ya da araba hurdaya dönerse mesai erken biter.", en: 'If your rating drops below 3 or the car is wrecked, the shift ends early.' } }],
  },
  {
    id: 'title', phases: ['title'], after: () => careerShifts() > 0,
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
      { id: 'update', title: { tr: 'YOLDAŞ güncellemesi', en: 'YOLDAŞ update' }, text: { tr: 'Her mesai yeni bir tane gelir, oyunu değiştirir. En fazla 3 tanesi yüklü kalır, sonraki en eskisini siler. Hafta bitince hepsi gider.', en: 'Each shift brings a new one that changes the game. At most 3 stay installed, the next one replaces the oldest. All are gone when the week ends.' } },
    ],
  },
  // The first slip brings the first daily reward: one box and out of its way, the garage with the next slip.
  {
    id: 'target', phases: ['shiftEnd'],
    steps: [{ id: 'week', title: { tr: 'Haftanın hedefi', en: "The week's target" }, text: { tr: 'Bu hafta {n} mesaide {pay} kazan. Tutturursan terfi ve zam alırsın.', en: 'Earn {pay} in {n} shifts this week. Make it and you get a promotion and a raise.' } }],
  },
  {
    id: 'week', phases: ['shiftEnd'], after: () => careerShifts() > 1,
    steps: [
      { id: 'garage', title: { tr: 'Garaj', en: 'Garage' }, text: { tr: 'Motoru, lastiği, kaportayı yükselt ya da yeni araç al.', en: 'Upgrade the engine, tyres and body, or buy a new vehicle.' } },
    ],
  },
];

// Only in the guide opened from the title (ui/guideBook.ts): what a player finds without help, and the week without its
// figures.
const BOOK_ONLY: GuideStep[] = [
  { id: 'ticket', title: { tr: 'Sipariş kartı', en: 'Order card' }, text: { tr: 'Nereden alıp nereye götüreceğin, süren ve kazancın. Birini seçersin.', en: 'Where to pick up, where to deliver, your time and your pay. You pick one.' } },
  { id: 'cards', title: { tr: 'Kurye kartı', en: 'Courier card' }, text: { tr: 'Sana özellik kazandırır. Hafta bitene kadar senin.', en: 'Gives you an edge. It is yours until the week ends.' } },
  { id: 'clock', title: { tr: 'Saat', en: 'Clock' }, text: { tr: "Mesai 10 dakika sürer. Kimi gün sabah başlarsın, kimi gün gece yarısını görürsün.", en: 'A shift lasts 10 minutes. Some start at dawn, some go on past midnight.' } },
  {
    id: 'save_clip', title: { tr: 'Klip düğmesi', en: 'Clip button' },
    text: { tr: 'Az önceki sürüşünü video olarak kaydeder. Kısayolu K.', en: 'Saves the drive you just had as a video. Shortcut: K.' },
    touchText: { tr: 'Az önceki sürüşünü video olarak kaydeder.', en: 'Saves the drive you just had as a video.' },
  },
  {
    id: 'pause', title: { tr: 'Duraklat', en: 'Pause' },
    text: { tr: "Esc'ye bas. Şehir haritası ve ayarlar orada.", en: 'Press Esc. The city map and the settings are there.' },
    touchText: { tr: 'Şehir haritası ve ayarlar orada.', en: 'The city map and the settings are there.' },
  },
  { id: 'wallet', title: { tr: 'Cüzdan', en: 'Wallet' }, text: { tr: 'Kazancın burada. Tamir parası da buradan gider.', en: 'Your earnings are here. Repairs are paid from it too.' } },
  { id: 'week', title: { tr: 'Haftanın hedefi', en: "The week's target" }, text: { tr: 'Haftanın mesaileri bitmeden bu parayı kazan. Tutturursan terfi ve zam alırsın.', en: "Earn this much before the week's shifts run out. Make it and you get a promotion and a raise." } },
];
const step = (id: string) => [...BOOK_ONLY, ...CHAPTERS.flatMap((c) => c.steps)].find((s) => s.id === id)!;
export const GUIDE_BOOK: { title: L10n; steps: GuideStep[] }[] = [
  { title: { tr: 'Yolda', en: 'On the road' }, steps: ['phone', 'arrow', 'mood', 'tip', 'safe', 'load', 'condition', 'clock', 'save_clip', 'pause'].map(step) },
  { title: { tr: 'Mesai', en: 'The shift' }, steps: ['ticket', 'cards', 'update', 'week', 'wallet', 'garage'].map(step) },
  { title: { tr: 'Ayarlar', en: 'Settings' }, steps: ['furious', 'swear', 'clip'].map(step) },
];

// Calm enough to stop the car and point at something: standing, or on a straight with no junction or door close.
const CALM_ETA = 4; // s to the next one
const CALM_YAW = 0.12; // rad/s
const STANDING = 1; // m/s
const DOOR_CLEAR = 60; // m to the shop or the door: closer than that there is something to do
const atDoor = ({ dest, car }: NavView): boolean => !!dest && Math.hypot(dest.x - car.x, dest.z - car.z) < DOOR_CLEAR;
export const calmRoad = (nav: NavView, speed: number, yawRate: number): boolean =>
  !atDoor(nav) && (speed < STANDING ||
  (Math.abs(yawRate) < CALM_YAW && !nav.icon.startsWith('arrive') && nav.distance !== null && nav.distance / speed > CALM_ETA));

const SEEN_KEY = 'mfh.guide.v2';
const V1_KEY = 'mfh.guide.v1'; // chapters by screen; its 'phone' and 'drive' covered what the moments tell now
const V1_COVERS: Record<string, string[]> = { phone: ['phone', 'arrow', 'mood'], drive: ['tip', 'safe', 'load', 'condition'] };
const ALL = CHAPTERS.map((c) => c.id);
let open: GuideChapter[] | null = null; // not seen yet
const met = new Set<string>(); // chapters whose moment came
function load(): string[] {
  const v2 = readJSON<string[] | null>(SEEN_KEY, null);
  if (v2) return v2.includes('week') && !v2.includes('target') ? [...v2, 'target'] : v2; // they were one chapter
  const v1 = readJSON<string[] | null>(V1_KEY, null);
  if (v1) return v1.flatMap((id) => V1_COVERS[id] ?? [id]);
  // Whoever worked a shift before the guide existed knows the screen; the title's menu still shows it on request.
  return careerShifts() > 0 ? ALL : [];
}
function store(ids: string[]) {
  writeJSON(SEEN_KEY, ids);
  open = null;
}
const unseen = () => {
  if (!open) {
    const have = load();
    open = CHAPTERS.filter((c) => !have.includes(c.id));
  }
  return open;
};

// Every frame: what may be told on this screen. A chapter with a moment is only `due` on a calm stretch (ui/guide.ts).
export function dueChapters(s: ShiftState, nav: () => NavView): GuideChapter[] {
  const list = unseen();
  if (!list.length) return list;
  return list.filter((c) => {
    if (!c.phases.includes(s.phase) || (c.after && !c.after())) return false;
    if (c.moment && !met.has(c.id) && c.moment(s, nav())) met.add(c.id);
    return !c.moment || met.has(c.id);
  });
}
export const chapterSeen = (id: string) => {
  if (unseen().some((c) => c.id === id)) store([...load(), id]);
};
export const skipGuide = () => store(ALL);
export const restartGuide = () => {
  met.clear();
  store([]);
};
