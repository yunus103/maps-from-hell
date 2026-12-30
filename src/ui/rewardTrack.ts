// The daily reward track (game/rewards.ts) as the player meets it: seven steps on the title, the day's reward on the slip.
import './rewardTrack.css';
import { SLOT_NAMES, cosmetic } from '../game/cosmetics';
import { tx } from '../game/lang';
import { track, trialToday, type Claim, type Reward } from '../game/rewards';
import { streak } from '../game/streak';
import type { L10n } from '../game/types';
import { VEHICLES } from '../game/vehicles';
import { playSfx } from '../sfx';
import { el, money, pic } from './hud';
import { vehiclePic } from './pics';

const T = {
  title: { tr: 'Günlük ödül', en: 'Daily reward' },
  how: { tr: 'Bir mesai ya da Günün Rotası bitir, senin.', en: 'Finish a shift or the Daily Route and it is yours.' },
  row: { tr: '{n} gün üst üste', en: '{n} days in a row' },
  today: { tr: 'Bugün', en: 'Today' },
  done: { tr: 'Bugünkü tamam. Yarın:', en: 'Today’s is yours. Tomorrow:' },
  tomorrow: { tr: 'Yarın', en: 'Tomorrow' },
  repair: { tr: 'Bedava tamir', en: 'Free repair' },
  trial: { tr: '{car}, bir mesailik', en: '{car}, one shift' },
  claimed: { tr: 'Günün ödülü', en: "Today's reward" },
  day: { tr: '{n}. gün', en: 'Day {n}' },
  in_wallet: { tr: 'Cüzdana girdi', en: 'In your wallet' },
  next_repair: { tr: 'Sıradaki tamir faturan bizden', en: 'Your next repair bill is on us' },
  next_shift: { tr: 'Sıradaki mesai bu araç sende', en: 'It is yours for the next shift' },
  worn: { tr: 'Arabana takıldı bile', en: 'Already on your vehicle' },
  worn_face: { tr: 'YOLDAŞ giydi bile', en: 'YOLDAŞ is wearing it already' },
  in_garage: { tr: 'Garajda seni bekliyor', en: 'Waiting for you in the garage' },
  start_trial: { tr: 'Bu mesai {car} sende', en: 'You get the {car} this shift' },
} satisfies Record<string, L10n>;

const REVEAL_MS = 900; // the slip has landed by then

function rewardPic(r: Reward): string {
  if (r.kind === 'cash') return 'ui/items/money.webp';
  if (r.kind === 'repair') return 'ui/items/tools.webp';
  return r.kind === 'trial' ? vehiclePic(r.vehicle) : `ui/garage/${cosmetic(r.id)!.pic}.webp`;
}

function rewardName(r: Reward): string {
  if (r.kind === 'cash') return money(r.amount);
  if (r.kind === 'repair') return tx(T.repair);
  if (r.kind === 'trial') return tx(T.trial, { car: tx(VEHICLES[r.vehicle].name) });
  return tx(cosmetic(r.id)!.name);
}

// In one short line. A sticker's name is its whole slogan: what it is has to do.
function rewardLine(r: Reward): string {
  if (r.kind !== 'item') return rewardName(r);
  const { slot, name } = cosmetic(r.id)!;
  return slot === 'sticker' ? tx(SLOT_NAMES.sticker) : `${tx(SLOT_NAMES[slot])}: ${tx(name)}`;
}

function steps(parent: HTMLElement, rewards: Reward[], got: number, open: boolean) {
  const row = el('div', `rt-steps${open ? '' : ' is-done'}`, parent);
  rewards.forEach((r, i) => {
    const s = el('span', `rt-step${i < got ? ' is-got' : i === got ? ' is-next' : ''}`, row);
    pic(rewardPic(r), String(i + 1), 'rt-pic', s);
  });
}

/** On the title: how far along, what today brings and what tomorrow. */
export function trackCard(parent: HTMLElement) {
  const { rewards, got, today, next } = track();
  const card = el('div', 'rt-card', parent);
  const head = el('div', 'rt-head', card);
  el('strong', '', head, tx(T.title));
  const { days } = streak();
  if (days > 1) el('span', 'rt-row num', head, tx(T.row, { n: days }));
  const prize = el('div', 'rt-now', card);
  pic(rewardPic(today ?? next), '🎁', 'rt-pic', el('span', 'rt-prize', prize));
  const text = el('div', 'rt-text', prize);
  el('span', 'rt-when', text, tx(today ? T.today : T.done));
  el('strong', 'rt-name', text, rewardLine(today ?? next));
  if (today) el('span', 'rt-note', text, tx(T.how));
  steps(card, rewards, got, !!today);
  if (today) el('p', 'rt-next', card, `${tx(T.tomorrow)} · ${rewardLine(next)}`);
}

/** Under "start the shift" while a lent vehicle is waiting for it. */
export function trialNote(button: HTMLElement) {
  const id = trialToday();
  if (id) button.querySelector('.btn-label')?.append(el('small', 'btn-note', undefined, tx(T.start_trial, { car: tx(VEHICLES[id].name) })));
}

function claimNote({ reward, worn }: Claim): string {
  if (reward.kind === 'cash') return tx(T.in_wallet);
  if (reward.kind === 'repair') return tx(T.next_repair);
  if (reward.kind === 'trial') return tx(T.next_shift);
  return tx(!worn ? T.in_garage : cosmetic(reward.id)!.slot === 'face' ? T.worn_face : T.worn);
}

let revealed: Claim | null = null; // the slip is rebuilt by a language switch or a purchase: no second fanfare

/** On the slip. `withNext`: nothing below it tells what tomorrow brings. */
export function claimCard(parent: HTMLElement, claim: Claim, withNext: boolean) {
  const { reward, day } = claim;
  const again = revealed === claim;
  const card = el('div', `rt-claim${again ? '' : ' is-new'}`, parent);
  const art = el('span', 'rt-prize', card);
  pic(rewardPic(reward), '🎁', 'rt-pic', art);
  const text = el('div', 'rt-text', card);
  const kicker = el('div', 'rt-kicker', text);
  el('span', '', kicker, tx(T.claimed));
  const dots = el('span', 'rt-dots', kicker);
  dots.title = tx(T.day, { n: day });
  for (let i = 1; i <= 7; i++) el('i', i <= day ? 'on' : '', dots);
  const slogan = reward.kind === 'item' && cosmetic(reward.id)!.slot === 'sticker';
  el('strong', 'rt-name', text, slogan ? rewardName(reward) : rewardLine(reward));
  el('span', 'rt-note', text, claimNote(claim));
  if (withNext) el('span', 'rt-note', text, `${tx(T.tomorrow)} · ${rewardLine(claim.next)}`);
  if (again) return;
  revealed = claim;
  window.setTimeout(() => card.isConnected && playSfx('bonus', 0.7), REVEAL_MS);
}

/** A row under "Tomorrow" on the slip. */
export function tomorrowRow(parent: HTMLElement, r: Reward) {
  const row = el('div', 'ahead ahead-reward', parent);
  pic(rewardPic(r), '🎁', `ahead-ico${r.kind === 'trial' ? ' ahead-car' : ''}`, row);
  el('span', 'ahead-name', row, rewardLine(r));
  el('span', 'ahead-val', row, tx(T.title));
}
