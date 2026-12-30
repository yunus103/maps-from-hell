import type { L10n, ShiftSummary } from '../game/types';
import type { Totals } from '../game/totals';
import type { ShareMark } from '../game/shiftLog';
import { lieText } from '../game/lieText';
import { getLang, tx } from '../game/lang';
import { herFace } from '../ui/slipStory';
import { isTouch } from '../ui/touch';
import { crashPhoto } from './crashPhoto';
import { deliver } from './output';

// Share card of a shift, or of the whole career after the final scene: one brag, the day's lie with its photo, her face,
// and the question to whoever sees it. Upright (1080×1920, a story) on phones, 1200×630 (what link previews use)
// elsewhere, plus a text version; the Daily Route's adds Wordle-style marks.

type ShiftShare = {
  summary: ShiftSummary;
  daily?: { title: string; sub: string; query: string }; // "Daily Route #12", "Taxi · Passenger Day", and the link's part with the result
};
export type ShareData = ShiftShare | { career: Totals };
export type ShareFormat = 'story' | 'link';

const MARK: Record<ShareMark, string> = { ok: '🟩', late: '🟨', fail: '🟥', wall: '🧱' };
const MAX_MARKS = 16; // the most recent; older ones are dropped
const INK = '#26221f';
const CREAM = '#f4ecd9';
const ORANGE = '#d9702e';
const RAY = '#e58a45';
const GOLD = '#f0b43c';
const RED = '#b83a30';
const GREEN = '#2f7d4f';
const ASPHALT = '#504d4b';
const FONT = '"Nunito", "Segoe UI", system-ui, sans-serif';
const SITE = 'mapsfromhell.com';

const T = {
  fooled_top: { tr: 'YOLDAŞ beni', en: 'YOLDAŞ fooled me' },
  fooled_big: { tr: '{n} kez', en: '{n} times' },
  fooled_once: { tr: '1 kez', en: 'once' },
  fooled_end: { tr: 'kandırdı', en: 'in one shift' },
  stole: { tr: '{n} lira çaldı', en: 'She stole ₺{n}' },
  caught_top: { tr: 'YOLDAŞ’ın', en: 'I caught' },
  caught_big: { tr: '{n} yalanını', en: '{n} lies' },
  caught_once: { tr: '1 yalanını', en: 'one lie' },
  caught_end: { tr: 'yakaladım', en: 'YOLDAŞ told me' },
  none_eaten: { tr: 'Hiçbirini yutmadım', en: 'Fell for none' },
  some_eaten: { tr: '{n} tanesini yuttum', en: 'Fell for {n}' },
  day_top: { tr: 'YOLDAŞ’la bir mesai', en: 'One shift with YOLDAŞ' },
  day_end: { tr: '{n} teslimat', en: '{n} deliveries' },
  day_none: { tr: '0 teslimat', en: '0 deliveries' },
  day_none_end: { tr: 'ama yol güzeldi', en: 'but a lovely drive' },
  career_top: { tr: 'YOLDAŞ bana', en: 'YOLDAŞ told me' },
  career_big: { tr: '{n} yalan', en: '{n} lies' },
  career_end: { tr: 'söyledi', en: 'and I’m still here' },
  career_note: { tr: '{w} hafta, {d} teslimat, {c} yalan yakaladım. Artık ona muhtaç değilim.', en: '{w} weeks, {d} deliveries, {c} lies caught. I don’t need her any more.' },
  ask_fooled: { tr: 'Sen kaç kez kanarsın?', en: 'How long would you last?' },
  ask_caught: { tr: 'Sen kaçını yakalarsın?', en: 'How many would you catch?' },
  ask_day: { tr: 'Sen kaç yaparsın?', en: 'What would you make?' },
  you: { tr: 'Sen?', en: 'You?' },
  // her word on it
  say_fooled: { tr: 'Kestirmeydi canım.', en: 'It was a shortcut, honey.' },
  say_quiet: { tr: 'Ben ağzımı açmadım.', en: 'I never said a word.' },
  say_furious: { tr: 'Dinleseydin!', en: 'Should have listened!' },
  say_caught: { tr: 'Bu sayılmaz.', en: 'That one doesn’t count.' },
  say_towed: { tr: 'Direksiyonda ben yoktum.', en: 'I wasn’t the one driving.' },
  say_fired: { tr: 'Şikâyet eden ben değilim.', en: 'It wasn’t me who complained.' },
  say_career: { tr: 'Nereye gidiyorsun?', en: 'Where are you going?' },
} satisfies Record<string, L10n>;

const num = (n: number) => Math.round(n).toLocaleString(getLang() === 'tr' ? 'tr-TR' : 'en-US');

interface Brag {
  top: string;
  big: string;
  end: string;
  tag: string | null;
  good: boolean;
  ask: L10n;
  say: L10n;
  face: string; // ui/share/<face>.webp
  note: string | null; // the day's lie, in the player's words
}

function brag(d: ShareData): Brag {
  if ('career' in d) {
    const c = d.career;
    return {
      top: tx(T.career_top), big: tx(T.career_big, { n: num(c.caught + c.believed) }), end: tx(T.career_end), tag: tx(T.stole, { n: num(c.stolen) }), good: true,
      ask: T.ask_fooled, say: T.say_career, face: 'offended', note: tx(T.career_note, { w: c.weeks, d: num(c.deliveries), c: num(c.caught) }),
    };
  }
  const s = d.summary;
  const { liesDodged: caught, liesFollowed: eaten } = s;
  const mood = s.story?.mood ?? 0;
  const good = caught > eaten;
  const end = s.reason === 'towed' ? T.say_towed : s.reason === 'fired' ? T.say_fired : null;
  const note = s.story?.lie ? lieText(s.story.lie, true) : null;
  const base = { good, note, face: s.reason === 'towed' ? 'panic' : herFace(mood, good) };
  if (caught + eaten === 0) {
    const worked = s.deliveries > 0;
    return {
      ...base, top: tx(T.day_top), big: worked ? `₺${num(Math.max(0, s.total))}` : tx(T.day_none), end: worked ? tx(T.day_end, { n: s.deliveries }) : tx(T.day_none_end),
      tag: null, ask: T.ask_day, say: end ?? T.say_quiet,
    };
  }
  if (good) {
    return {
      ...base, top: tx(T.caught_top), big: caught === 1 ? tx(T.caught_once) : tx(T.caught_big, { n: caught }), end: tx(T.caught_end),
      tag: eaten ? tx(T.some_eaten, { n: eaten }) : tx(T.none_eaten), ask: T.ask_caught, say: end ?? (mood >= 2 ? T.say_furious : T.say_caught),
    };
  }
  return {
    ...base, top: tx(T.fooled_top), big: eaten === 1 ? tx(T.fooled_once) : tx(T.fooled_big, { n: eaten }), end: tx(T.fooled_end),
    tag: s.safeCut ? tx(T.stole, { n: num(s.safeCut) }) : null, ask: T.ask_fooled, say: end ?? (mood >= 2 ? T.say_furious : T.say_fooled),
  };
}

// ---------- drawing ----------
type G = CanvasRenderingContext2D;

// Resolves null when the file is missing.
function load(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

// Breaks text into at most `maxLines` lines at the largest font size (from `size` down) that fits `maxW`.
function wrapFit(g: G, text: string, maxW: number, size: number, maxLines: number): { lines: string[]; px: number } {
  for (let px = size; ; px -= 2) {
    g.font = `900 ${px}px ${FONT}`;
    const lines: string[] = [];
    let line = '';
    for (const w of text.split(' ')) {
      const next = line ? `${line} ${w}` : w;
      if (line && g.measureText(next).width > maxW) {
        lines.push(line);
        line = w;
      } else line = next;
    }
    lines.push(line);
    if ((lines.length <= maxLines && lines.every((l) => g.measureText(l).width <= maxW)) || px <= 20) return { lines, px };
  }
}

function tilted(g: G, x: number, y: number, deg: number, draw: () => void) {
  g.save();
  g.translate(x, y);
  g.rotate((deg * Math.PI) / 180);
  draw();
  g.restore();
}

function box(g: G, x: number, y: number, w: number, h: number, r: number, fill: string, line = 7, drop = 9) {
  g.beginPath();
  g.roundRect(x, y + drop, w, h, r);
  g.fillStyle = INK;
  g.fill();
  g.beginPath();
  g.roundRect(x, y, w, h, r);
  g.fillStyle = fill;
  g.fill();
  g.lineWidth = line;
  g.strokeStyle = INK;
  g.stroke();
}

function burst(g: G, w: number, h: number, cx: number, cy: number) {
  g.fillStyle = ORANGE;
  g.fillRect(0, 0, w, h);
  g.fillStyle = RAY;
  const far = w + h;
  const rays = 14;
  for (let i = 0; i < rays; i++) {
    const a = ((i + 0.2) / rays) * Math.PI * 2;
    const b = a + Math.PI / rays;
    g.beginPath();
    g.moveTo(cx, cy);
    g.lineTo(cx + Math.cos(a) * far, cy + Math.sin(a) * far);
    g.lineTo(cx + Math.cos(b) * far, cy + Math.sin(b) * far);
    g.fill();
  }
}

// The road along the bottom edge, its top at `y`.
function road(g: G, w: number, h: number, y: number) {
  g.fillStyle = INK;
  g.fillRect(0, y - 12, w, h);
  g.fillStyle = ASPHALT;
  g.fillRect(0, y, w, h);
  g.strokeStyle = GOLD;
  g.lineWidth = 8;
  g.setLineDash([52, 36]);
  g.beginPath();
  g.moveTo(-20, y + 24);
  g.lineTo(w, y + 24);
  g.stroke();
  g.setLineDash([]);
}

// Lettering as on the logo: a fat ink outline and a hard shadow below. Returns the height it took.
function lettering(g: G, text: string, x: number, y: number, maxW: number, size: number, fill: string, center: boolean): number {
  const upper = text.toLocaleUpperCase(getLang());
  const { px } = wrapFit(g, upper, maxW, size, 1);
  g.textAlign = center ? 'center' : 'left';
  g.textBaseline = 'alphabetic';
  g.lineJoin = 'round';
  g.strokeStyle = g.fillStyle = INK;
  g.lineWidth = px * 0.2;
  const base = y + px * 0.8;
  g.strokeText(upper, x, base);
  g.strokeText(upper, x, base + px * 0.07);
  g.fillStyle = fill;
  g.fillText(upper, x, base);
  g.textAlign = 'left';
  return px * 0.98;
}

// `left`: the pill's left end instead of its middle is at cx.
function label(g: G, text: string, cx: number, cy: number, size: number, fill: string, ink: string, maxW: number, deg = 0, left = false) {
  const { px } = wrapFit(g, text, maxW, size, 1);
  const w = g.measureText(text).width + px * 1.1;
  tilted(g, left ? cx + w / 2 : cx, cy, deg, () => {
    const h = px * 1.6;
    box(g, -w / 2, -h / 2, w, h, px * 0.4, fill, px * 0.13, px * 0.16);
    g.fillStyle = ink;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(text, 0, px * 0.06);
    g.textAlign = 'left';
  });
}

// The day's lie: a photo with its caption, or a note without one. Centred on 0/0, `w` wide. Her face stands on the
// right quarter: the text keeps clear of it.
function lieCard(g: G, photo: HTMLCanvasElement | null, note: string, w: number, kicker: string) {
  const pad = w * 0.045;
  const inner = w - pad * 2;
  const picH = photo ? (inner * photo.height) / photo.width : 0;
  const { lines, px } = wrapFit(g, note, inner * 0.72, w * (photo ? 0.062 : 0.088), photo ? 2 : 4);
  const textH = lines.length * px * 1.18;
  const headH = photo ? 0 : w * 0.085;
  const h = pad + headH + picH + pad * 0.7 + textH + pad * 0.8;
  box(g, -w / 2, -h / 2, w, h, 10, CREAM);
  let y = -h / 2 + pad;
  if (photo) {
    g.drawImage(photo, -inner / 2, y, inner, picH);
    g.lineWidth = 5;
    g.strokeRect(-inner / 2, y, inner, picH);
    y += picH;
  } else {
    g.font = `900 ${w * 0.05}px ${FONT}`;
    g.fillStyle = '#a9531d';
    g.textBaseline = 'alphabetic';
    g.fillText(kicker.toLocaleUpperCase(getLang()), -inner / 2, y + w * 0.05);
    y += headH;
  }
  y += pad * 0.7;
  g.font = `900 ${px}px ${FONT}`;
  g.fillStyle = INK;
  g.textBaseline = 'alphabetic';
  for (const l of lines) {
    y += px * 1.18;
    g.fillText(l, -inner / 2, y - px * 0.28);
  }
}

// A cut-out sticker: the picture on a fat cream rim.
function sticker(g: G, img: HTMLImageElement, cx: number, cy: number, size: number, deg: number) {
  const rim = document.createElement('canvas');
  rim.width = rim.height = Math.ceil(size);
  const r = rim.getContext('2d')!;
  r.drawImage(img, 0, 0, size, size);
  r.globalCompositeOperation = 'source-in';
  r.fillStyle = CREAM;
  r.fillRect(0, 0, size, size);
  tilted(g, cx, cy, deg, () => {
    const d = size * 0.028;
    for (let i = 0; i < 16; i++) g.drawImage(rim, -size / 2 + Math.cos((i / 8) * Math.PI) * d, -size / 2 + Math.sin((i / 8) * Math.PI) * d);
    g.drawImage(img, -size / 2, -size / 2, size, size);
  });
}

// Her words, the tail pointing down (or up) at x = tail.
function bubble(g: G, text: string, cx: number, cy: number, maxW: number, size: number, tail: number) {
  const { lines, px } = wrapFit(g, text, maxW, size, 2);
  const w = Math.max(...lines.map((l) => g.measureText(l).width)) + px * 1.3;
  const h = lines.length * px * 1.15 + px * 0.9;
  const bottom = cy + h / 2;
  const tip = () => {
    g.beginPath();
    g.moveTo(cx + tail - px * 0.45, bottom - 5);
    g.lineTo(cx + tail + px * 0.25, bottom + px * 0.85);
    g.lineTo(cx + tail + px * 0.45, bottom - 5);
  };
  box(g, cx - w / 2, cy - h / 2, w, h, px * 0.7, '#fffaf0', 7, 0);
  tip();
  g.fillStyle = '#fffaf0';
  g.fill();
  g.stroke();
  g.fillStyle = INK;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.font = `900 ${px}px ${FONT}`;
  lines.forEach((l, i) => g.fillText(l, cx, cy + (i - (lines.length - 1) / 2) * px * 1.15 + px * 0.05));
  g.textAlign = 'left';
}

const KICKER: L10n = { tr: 'Günün yalanı', en: 'Lie of the day' };
const KICKER_CAUGHT: L10n = { tr: 'Yutmadığım yalan', en: 'I saw through this one' };

interface Art { b: Brag; logo: HTMLImageElement | null; face: HTMLImageElement | null; photo: HTMLCanvasElement | null; header: { title: string; sub: string } | null; marks: string; kicker: string }

function drawStory(g: G, a: Art) {
  const [W, H] = [1080, 1920];
  const mid = W / 2;
  burst(g, W, H, mid, 1010);
  road(g, W, H, 1640);
  // Instagram's own bars cover about 250 px at the top and the bottom: nothing there that has to be read.
  if (a.logo) g.drawImage(a.logo, mid - 235, 190, 470, (470 * a.logo.height) / a.logo.width);
  // The Daily Route's name and marks take their room from the lettering and the photo.
  const k = a.header ? 0.7 : 1;
  const up = a.header ? 24 : 0;
  let y = 480;
  if (a.header) {
    label(g, a.header.title, mid, 480, 42, INK, CREAM, 860);
    label(g, a.header.sub, mid, 550, 34, CREAM, INK, 860);
    y = 592;
  }
  y += lettering(g, a.b.top, mid, y, 960, 92 * k, CREAM, true);
  y += lettering(g, a.b.big, mid, y + 8, 960, 230 * k, a.b.good ? GOLD : '#ffffff', true);
  lettering(g, a.b.end, mid, y - 2, 960, 118 * k, CREAM, true);
  if (a.b.note) tilted(g, 470, (a.photo ? 1310 : 1290) - up, -3.5, () => lieCard(g, a.photo, a.b.note!, a.photo ? 780 : 800, a.kicker));
  const size = a.b.note ? 470 : 620;
  if (a.face) sticker(g, a.face, a.b.note ? 865 : mid + 40, a.b.note ? 1410 : 1330, size, 6);
  bubble(g, tx(a.b.say), a.b.note ? 800 : 300, a.b.note ? (a.photo ? 1085 : 1050) : 1030, 420, 46, a.b.note ? 60 : 110);
  if (a.b.tag) label(g, a.b.tag, a.b.note ? 84 : mid + 190, (a.photo ? 968 : 975) - up, 58, a.b.good ? GREEN : RED, CREAM, 520, -5, !!a.b.note);
  if (a.marks) {
    g.font = `44px ${FONT}`;
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText(a.marks, mid, 1712);
    g.textAlign = 'left';
  }
  const ask = tx(a.b.ask);
  lettering(g, ask, mid, a.marks ? 1742 : 1700, 900, a.marks ? 56 : 66, CREAM, true);
  label(g, SITE, mid, 1838, 44, GOLD, INK, 700);
}

function drawLink(g: G, a: Art) {
  const [W, H] = [1200, 630];
  burst(g, W, H, 820, 300);
  road(g, W, H, 528);
  const left = 48;
  const room = 515;
  if (a.logo) g.drawImage(a.logo, left - 6, 22, 232, (232 * a.logo.height) / a.logo.width);
  let y = 178;
  y += lettering(g, a.b.top, left, y, room, 58, CREAM, false);
  y += lettering(g, a.b.big, left, y + 6, room, 138, a.b.good ? GOLD : '#ffffff', false);
  lettering(g, a.b.end, left, y, room, 72, CREAM, false);
  if (a.b.note) tilted(g, 850, a.photo ? 268 : 290, 3, () => lieCard(g, a.photo, a.b.note!, a.photo ? 520 : 500, a.kicker));
  if (a.header) { // over the photo's corner when it needs the room
    label(g, a.header.title, 306, 64, 26, INK, CREAM, 330, 0, true);
    label(g, a.header.sub, 306, 114, 22, CREAM, INK, 330, 0, true);
  }
  if (a.face) sticker(g, a.face, a.b.note ? 1080 : 900, a.b.note ? 410 : 330, a.b.note ? 250 : 400, 6);
  bubble(g, tx(a.b.say), a.b.note ? 1040 : a.header ? 800 : 700, a.photo ? 215 : a.b.note ? 110 : 90, 260, 26, a.b.note ? 40 : 70);
  if (a.b.tag) label(g, a.b.tag, left, 470, 34, a.b.good ? GREEN : RED, CREAM, 320, -3, true);
  if (a.marks) {
    g.font = `26px ${FONT}`;
    g.textBaseline = 'middle';
    g.fillStyle = CREAM;
    g.fillText(a.marks, 400, 470);
  }
  lettering(g, tx(a.b.ask), left, 562, 640, 46, CREAM, false);
  label(g, SITE, 1010, 588, 30, GOLD, INK, 340);
}

const SIZE: Record<ShareFormat, [number, number]> = { story: [1080, 1920], link: [1200, 630] };

export async function renderShareCard(d: ShareData, format: ShareFormat): Promise<Blob> {
  const b = brag(d);
  const [logo, face] = await Promise.all([load('ui/share/logo.webp'), load(`ui/share/${b.face}.webp`)]);
  const lie = 'career' in d ? null : d.summary.story?.lie;
  const photo = lie && !lie.caught ? crashPhoto(lie.edge) : null;
  const c = document.createElement('canvas');
  [c.width, c.height] = SIZE[format];
  const art: Art = { b, logo, face, photo, header: dailyOf(d), marks: marksOf(d), kicker: tx(lie?.caught ? KICKER_CAUGHT : KICKER) };
  (format === 'story' ? drawStory : drawLink)(c.getContext('2d')!, art);
  return new Promise((resolve, reject) => c.toBlob((x) => (x ? resolve(x) : reject(new Error('toBlob failed'))), 'image/jpeg', 0.92));
}

// The route's number and what it paid, then the day's vehicle and theme.
function dailyOf(d: ShareData): Art['header'] {
  if ('career' in d || !d.daily) return null;
  return { title: `${d.daily.title} · ₺${num(Math.max(0, d.summary.total))}`, sub: d.daily.sub };
}

const marksOf = (d: ShareData): string => (!('career' in d) && d.daily ? (d.summary.story?.marks ?? []).slice(-MAX_MARKS).map((m) => MARK[m]).join('') : '');

export function shareText(d: ShareData): string {
  const b = brag(d);
  const told = b.ask === T.ask_day ? `${b.top}: ${b.big}, ${b.end}` : `${b.top} ${b.big} ${b.end}`;
  const head = `${told}${b.tag ? `, ${b.tag.charAt(0).toLocaleLowerCase(getLang())}${b.tag.slice(1)}` : ''}. ${tx(T.you)}`;
  const day = dailyOf(d);
  const link = `https://${SITE}/?${!('career' in d) && d.daily ? `${d.daily.query}&` : ''}utm_source=share`;
  const lines = [day?.title, day?.sub, head, marksOf(d), b.note && `${b.note}.`.replace(/\.\.$/, '.'), link];
  return lines.filter(Boolean).join('\n');
}

const formatHere = (): ShareFormat => (isTouch() ? 'story' : 'link');

// The card of the screen on show, drawn ahead: a phone opens its share sheet only right after the tap.
let ready: { of: object; lang: string; blob: Promise<Blob> } | null = null;
const subject = (d: ShareData): object => ('career' in d ? d.career : d.summary);
export function prepareShareCard(d: ShareData): Promise<Blob> {
  if (ready?.of === subject(d) && ready.lang === getLang()) return ready.blob;
  const blob = renderShareCard(d, formatHere());
  ready = { of: subject(d), lang: getLang(), blob };
  blob.catch(() => (ready = null)); // the next tap tries again
  return blob;
}

export async function shareCard(d: ShareData): Promise<'shared' | 'saved' | 'cancelled'> {
  return deliver(await prepareShareCard(d), 'maps-from-hell.jpg', shareText(d));
}
