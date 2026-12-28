import type { L10n, ShiftSummary } from '../game/types';
import { getLang, tx } from '../game/lang';
import { deliver } from './output';
import { activeVehicle } from '../game/vehicles';
import { equippedCosmetic } from '../game/cosmetics';
import type { Totals } from '../game/totals';
import { decimal } from '../ui/format';

// Share card of a shift, or of the whole career after the final scene: a 1200×630 PNG (the size link previews use) plus
// a Wordle-style text version.

export type ShareMark = 'ok' | 'late' | 'fail' | 'wall';
type ShiftShare = {
  summary: ShiftSummary;
  marks: ShareMark[]; // one per order outcome and fake-wall hit, in order
  walls: number;
  smashed: number; // loads that arrived as a mess
  header?: string; // e.g. "Daily Route #12"; replaces the default kicker
};
export type ShareData = ShiftShare | { career: Totals };

const W = 1200;
const H = 630;
const MARK: Record<ShareMark, string> = { ok: '🟩', late: '🟨', fail: '🟥', wall: '🧱' };
const MAX_MARKS = 40; // the most recent; older ones are dropped
const MARK_ROWS = 2;
const MARK_MAX_PX = 40;
const INK = '#26221f';
const CREAM = '#e8dcc2';
const ORANGE = '#d9702e';
const FONT = '"Nunito", "Segoe UI", system-ui, sans-serif';

const T = {
  kicker: { en: 'Shift report', tr: 'Mesai raporu' },
  towed: { en: 'Totalled the car. YOLDAŞ called it "a shortcut".', tr: 'Arabayı hurdaya çevirdim. YOLDAŞ "kestirme" dedi.' },
  fired: { en: 'Suspended by an app that lies for a living.', tr: 'Yalan söylemek işi olan bir uygulama beni uzaklaştırdı.' },
  walls: { en: 'Drove into {n} walls because an app told me to.', tr: 'Bir uygulama dedi diye {n} duvara girdim.' },
  record: { en: 'New record. YOLDAŞ takes full credit.', tr: 'Yeni rekor. YOLDAŞ tüm övgüyü üstleniyor.' },
  smashed: { en: '{n} packages delivered as abstract art.', tr: '{n} paket soyut sanat olarak teslim edildi.' },
  survived: { en: 'Survived a shift with YOLDAŞ. Mostly.', tr: "YOLDAŞ'la bir mesaiyi atlattım. Çoğunlukla." },
  trusted: { en: 'Trusted YOLDAŞ {n}×', tr: "YOLDAŞ'a {n} kez güvendim" },
  walls_stat: { en: 'Walls hit {n}', tr: 'Duvara {n} kez' },
  smashed_stat: { en: 'Packages smashed {n}', tr: 'Kırılan paket {n}' },
  drift: { en: 'Drift {n}', tr: 'Drift {n}' },
  career_kicker: { en: 'The end (of the demo)', tr: 'Demo bitti' },
  career_head: { en: "I don't need YOLDAŞ any more. She's taking it badly.", tr: "Artık YOLDAŞ'a muhtaç değilim. Kendisi kabullenemedi." },
  career_work: { en: '{w} weeks · {d} deliveries', tr: '{w} hafta · {d} teslimat' },
  career_lies: { en: 'Caught {c} lies, fell for {b}', tr: '{c} yalan yakaladım, {b} yalan yuttum' },
  career_stolen: { en: 'She stole ₺{n}', tr: 'Benden ₺{n} çaldı' },
  footer: { en: 'your route, our idea · mapsfromhell.com', tr: 'senin rotan, bizim fikrimiz · mapsfromhell.com' },
} satisfies Record<string, L10n>;

function headline(d: ShareData): string {
  if ('career' in d) return tx(T.career_head);
  const s = d.summary;
  if (s.reason === 'towed') return tx(T.towed);
  if (s.reason === 'fired') return tx(T.fired);
  if (!s.unranked && s.total > 0 && s.total >= s.best) return tx(T.record);
  if (d.walls >= 3) return tx(T.walls, { n: d.walls });
  if (d.smashed >= 2) return tx(T.smashed, { n: d.smashed });
  return tx(T.survived);
}

function portrait(d: ShareData): string {
  if ('career' in d) return 'offended.png';
  const s = d.summary;
  if (s.reason === 'fired') return 'offended.png';
  if (s.reason === 'towed') return 'panic.png';
  if (!s.unranked && s.total > 0 && s.total >= s.best) return 'impressed.png';
  if (d.walls >= 3) return 'deceptive.png';
  return d.summary.rating < 3.5 ? 'sarcastic.png' : 'passive_aggressive.png';
}

// The ride and its bling: "🛵 Courier Moto · 🧿 Evil eye bead · “ÇARPMA ÇAYIM DÖKÜLÜR”".
function rideLine(): string {
  const v = activeVehicle();
  const bits = [`${v.emoji} ${tx(v.name)}`];
  for (const slot of ['mirror', 'roof'] as const) {
    const c = equippedCosmetic(slot);
    if (c) bits.push(`${c.icon} ${tx(c.name)}`);
  }
  const sticker = equippedCosmetic('sticker');
  if (sticker?.text) bits.push(`“${sticker.text}”`);
  return bits.join(' · ');
}

const num = (n: number) => Math.round(n).toLocaleString(getLang() === 'tr' ? 'tr-TR' : 'en-US');

const kickerOf = (d: ShareData): string => ('career' in d ? tx(T.career_kicker) : d.header ?? tx(T.kicker));
const marksOf = (d: ShareData): ShareMark[] => ('career' in d ? [] : d.marks);

function statLines(d: ShareData): string[] {
  if ('career' in d) {
    const c = d.career;
    return [tx(T.career_work, { w: c.weeks, d: num(c.deliveries) }), tx(T.career_lies, { c: num(c.caught), b: num(c.believed) }), tx(T.career_stolen, { n: num(c.stolen) }), rideLine()];
  }
  const s = d.summary;
  const a = [tx(T.trusted, { n: s.trusted }), tx(T.walls_stat, { n: d.walls })];
  if (d.smashed > 0) a.push(tx(T.smashed_stat, { n: d.smashed }));
  const total = s.total < 0 ? `−₺${num(-s.total)}` : `₺${num(s.total)}`;
  return [a.join(' · '), [tx(T.drift, { n: num(s.driftScore) }), total, `★ ${decimal(s.rating, 1)}`].join(' · '), rideLine()];
}

// At most MARK_ROWS rows of equal length.
function markRows(marks: ShareMark[]): string[] {
  const shown = marks.slice(-MAX_MARKS).map((m) => MARK[m]);
  const perRow = Math.max(1, Math.ceil(shown.length / MARK_ROWS));
  const rows: string[] = [];
  for (let i = 0; i < shown.length; i += perRow) rows.push(shown.slice(i, i + perRow).join(''));
  return rows;
}

// Breaks text into at most `maxLines` lines at the largest font size (from `size` down) that fits `maxW`.
function wrapFit(g: CanvasRenderingContext2D, text: string, maxW: number, size: number, maxLines: number): { lines: string[]; px: number } {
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

// Resolves null when the file is missing (optional art).
function load(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });
}

function fitText(g: CanvasRenderingContext2D, text: string, maxW: number, size: number, weight = 900): void {
  let s = size;
  do g.font = `${weight} ${s}px ${FONT}`;
  while (g.measureText(text).width > maxW && (s -= 2) > 14);
}

export async function renderShareCard(d: ShareData): Promise<Blob> {
  const [bg, logo, face] = await Promise.all([
    load('ui/brand/share_bg.png'),
    load('ui/brand/logo_en.png'), // the transparent logo; logo_tr.png has an opaque box
    load(`ui/yoldas/${portrait(d)}`),
  ]);
  const c = document.createElement('canvas');
  c.width = W;
  c.height = H;
  const g = c.getContext('2d')!;

  if (bg) g.drawImage(bg, 0, 0, W, H);
  else {
    const grad = g.createLinearGradient(0, 0, W, H);
    grad.addColorStop(0, '#3a3430');
    grad.addColorStop(1, INK);
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);
    // A fat orange road stripe, the app's accent.
    g.save();
    g.translate(W * 0.78, H * 0.5);
    g.rotate(-0.35);
    g.fillStyle = ORANGE;
    g.fillRect(-90, -700, 180, 1400);
    g.setLineDash([46, 34]);
    g.strokeStyle = CREAM;
    g.lineWidth = 10;
    g.beginPath();
    g.moveTo(0, -700);
    g.lineTo(0, 700);
    g.stroke();
    g.restore();
  }

  // share_bg.png is a cream sheet inside a road frame: ink text, kept inside the frame's empty centre (≈130..1070 ×
  // 85..525). The drawn fallback is dark: cream text out to a smaller margin.
  const L = bg
    ? { pad: 128, top: 92, bottom: 522, logoH: 84, face: 330, text: INK, soft: 'rgba(38, 34, 31, 0.82)', pill: INK, pillText: CREAM, shadow: false, footer: false }
    : { pad: 56, top: 50, bottom: H - 70, logoH: 130, face: 360, text: CREAM, soft: 'rgba(232, 220, 194, 0.9)', pill: CREAM, pillText: INK, shadow: true, footer: true };
  const { pad } = L;
  if (logo) g.drawImage(logo, pad - 6, L.top - 22, (logo.width / logo.height) * L.logoH, L.logoH);
  // Portrait: big, right side, standing on the bottom of the content area.
  const faceX = W - pad - L.face + 20;
  if (face) g.drawImage(face, faceX, L.bottom - L.face + 10, L.face, L.face);

  // Kicker pill (Daily Route header goes here).
  const kicker = 'header' in d && d.header ? d.header : `YOLDAŞ · ${kickerOf(d)}`;
  g.font = `900 26px ${FONT}`;
  const kw = g.measureText(kicker).width + 36;
  g.fillStyle = L.pill;
  g.beginPath();
  g.roundRect(W - pad - kw, L.top - 18, kw, 46, 23);
  g.fill();
  g.fillStyle = L.pillText;
  g.textBaseline = 'middle';
  g.fillText(kicker, W - pad - kw + 18, L.top + 5);

  const textW = faceX - pad - 24;
  g.textBaseline = 'alphabetic';
  g.fillStyle = L.text;
  if (L.shadow) {
    g.shadowColor = INK;
    g.shadowOffsetY = 4;
  }
  const head = wrapFit(g, headline(d), textW, 54, 2);
  let y = L.top + L.logoH + 10 + head.px;
  for (const line of head.lines) {
    g.fillText(line, pad, y);
    y += head.px * 1.12;
  }
  g.shadowOffsetY = 0;

  g.fillStyle = L.soft;
  y += 12;
  for (const line of statLines(d)) {
    fitText(g, line, textW, 32, 800);
    g.fillText(line, pad, y);
    y += 44;
  }

  // Marks fill the space left above the bottom edge, shrinking to fit both the width and the height.
  const marks = marksOf(d);
  const rows = markRows(marks);
  if (rows.length) {
    const perRow = Math.ceil(marks.slice(-MAX_MARKS).length / rows.length);
    const room = Math.max(L.bottom - y, 30);
    const px = Math.max(16, Math.min(MARK_MAX_PX, textW / (perRow * 1.2), room / (rows.length * 1.15 + 0.3)));
    g.font = `${px}px ${FONT}`;
    y += px * 0.3;
    for (const row of rows) {
      y += px * 1.15;
      g.fillText(row, pad, Math.min(y, L.bottom));
    }
  }

  if (L.footer) {
    g.font = `800 22px ${FONT}`;
    g.globalAlpha = 0.6;
    g.fillStyle = L.text;
    g.fillText(tx(T.footer), pad, H - 30);
    g.globalAlpha = 1;
  }

  return new Promise((resolve, reject) => c.toBlob((b) => (b ? resolve(b) : reject(new Error('toBlob failed'))), 'image/png'));
}

export function shareText(d: ShareData): string {
  const rows = markRows(marksOf(d));
  return [`Maps From Hell · ${kickerOf(d)}`, headline(d), ...rows, ...statLines(d), 'https://mapsfromhell.com/?utm_source=share'].join('\n');
}

export async function shareCard(d: ShareData): Promise<'shared' | 'saved' | 'cancelled'> {
  const blob = await renderShareCard(d);
  return deliver(blob, 'maps-from-hell-shift.png', shareText(d));
}
