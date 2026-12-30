// The daily reward track (game/rewards.ts) as the player meets it: the car from the scrapyard on the title, the day's part
// on the slip. Once all cars are built the same two show money and the things that cannot be bought.
import './rewardTrack.css';
import { buildOf, type BuildState } from '../game/builds';
import { SLOT_NAMES, cosmetic } from '../game/cosmetics';
import { activeVehicleId } from '../game/economy';
import { tx } from '../game/lang';
import { CYCLE, buildState, colorPending, sceneUnseen, track, type Claim, type Reward } from '../game/rewards';
import { streak } from '../game/streak';
import type { L10n } from '../game/types';
import { VEHICLES, type VehicleId } from '../game/vehicles';
import { playSfx } from '../sfx';
import { prepareBuildScene } from './buildScene';
import { STEP } from './buildSteps';
import { el, money, pic } from './hud';
import { buildPic } from './pics';

const T = {
  title: { tr: 'Günlük ödül', en: 'Daily reward' },
  promise: { tr: 'Hurdadan süper araba', en: 'From scrap to supercar' },
  days: { tr: '{n} gün', en: '{n} days' },
  row: { tr: '{n} gün üst üste', en: '{n} days in a row' },
  day: { tr: '{n}. gün', en: 'Day {n}' },
  today: { tr: 'Bugün', en: 'Today' },
  tomorrow: { tr: 'Yarın', en: 'Tomorrow' },
  cash: { tr: 'Nakit', en: 'Cash' },
  how_first: { tr: 'Her gün bir mesai ya da Günün Rotası bitir, bir parçası gelsin. {n}.\u00a0gün araba senin.', en: 'Finish a shift or the Daily Route each day and it gets a part. On day {n} it’s yours.' },
  how: { tr: 'Bir mesai ya da Günün Rotası bitir, gerisi ustada.', en: 'Finish a shift or the Daily Route. Usta does the rest.' },
  how_item: { tr: 'Bir mesai ya da Günün Rotası bitir, senin.', en: 'Finish a shift or the Daily Route and it’s yours.' },
  usta: { tr: 'Rıza Usta: “{line}”', en: 'Master Rıza: “{line}”' },
  garage: { tr: 'Garajda bak', en: 'See it in the garage' },
  watch: { tr: 'İzle', en: 'Watch' },
  watch_color: { tr: 'Rengi seç', en: 'Pick the colour' },
  watch_again: { tr: 'Tekrar izle', en: 'Watch again' },
  drive: { tr: 'Hemen sür', en: 'Take it out' },
  claimed: { tr: 'Günün ödülü', en: "Today's reward" },
  color_open: { tr: '{car} boyada, renk senden', en: 'The {car} is being painted. Which colour?' },
  in_wallet: { tr: '{pay} cüzdana girdi', en: '{pay} went into your wallet' },
  ram: { tr: 'Trafiğe dal, arabalar uçsun. Sende hasar az.', en: 'Hit the traffic and it flies. You barely feel it.' },
  in_use: { tr: 'Artık bunu sürüyorsun, garajdan değişir', en: 'You’re driving it now. Change it in the garage' },
  worn: { tr: 'Arabana takıldı bile', en: 'Already on your vehicle' },
  worn_face: { tr: 'YOLDAŞ giydi bile', en: 'YOLDAŞ is wearing it already' },
  in_garage: { tr: 'Garajda seni bekliyor', en: 'Waiting for you in the garage' },
} satisfies Record<string, L10n>;

const REVEAL_MS = 900; // the slip has landed by then

const carName = (v: VehicleId) => tx(VEHICLES[v].name);
const payOf = (r: Reward): string => `+${money(r.kind === 'cash' ? r.amount : r.cash)}`;

function rewardPic(r: Reward): string {
  if (r.kind === 'cash') return 'ui/items/money.webp';
  return r.kind === 'build' ? STEP[r.step].pic : `ui/garage/${cosmetic(r.id)!.pic}.webp`;
}

// Without the money. A sticker's name is its whole slogan: what it is has to do.
function rewardName(r: Reward): string {
  if (r.kind === 'cash') return tx(T.cash);
  if (r.kind === 'build') return tx(STEP[r.step].part);
  const { slot, name } = cosmetic(r.id)!;
  return slot === 'sticker' ? tx(SLOT_NAMES.sticker) : `${tx(SLOT_NAMES[slot])}: ${tx(name)}`;
}

const ustaLine = (r: Reward): string | null => (r.kind === 'build' ? tx(T.usta, { line: tx(STEP[r.step].usta) }) : null);

// The key adds nothing to the picture: the bare car under `CYCLE` has none of what the days before have put on it.
const dressed = (car: BuildState): BuildState => ({ ...car, done: Math.min(car.done, CYCLE - 1) });

function carPic(parent: HTMLElement, car: BuildState, cls = '') {
  pic(buildPic(car), VEHICLES[car.vehicle].emoji, `rt-car ${cls}`, parent);
}

function playButton(parent: HTMLElement, label: L10n, cls: string, onClick: () => void, scene = true) {
  const b = el('button', cls, parent);
  b.type = 'button';
  const face = el('span', 'btn-label', b);
  if (scene) el('i', 'rt-play', face);
  face.append(tx(label));
  b.onclick = onClick;
}

// ---------- on the title ----------
export interface CardActions {
  garage(at?: string): void; // a vehicle or a cosmetic
  watch(): void;
  drive(vehicle: VehicleId): void;
}

/** How far the car is, what today puts on it and what tomorrow. All of it opens the garage, a button on the picture aside. */
export function trackCard(parent: HTMLElement, go: CardActions) {
  const { rewards, got, today, next } = track();
  const up = today ?? next;
  const car = rewards[0].kind === 'build' ? buildState(rewards[0].vehicle) : null;
  const mode = !car ? 'items' : got === 0 ? 'promise' : got === CYCLE ? 'won' : 'building';
  const title = !car ? tx(T.title) : mode === 'promise' ? tx(T.promise) : carName(car.vehicle);

  const card = el('section', `rt-card is-${mode}${today ? '' : ' is-done'}`, parent);
  const open = el('button', 'rt-open', card);
  open.type = 'button';
  open.setAttribute('aria-label', `${title}. ${tx(T.garage)}`);
  open.onclick = () => go.garage(car?.vehicle ?? (up.kind === 'item' ? up.id : undefined));

  const head = el('div', 'rt-head', card);
  el('strong', '', head, title);
  el('span', 'rt-count num', head, mode === 'promise' ? tx(T.days, { n: CYCLE }) : `${got}/${CYCLE}`);
  const { days } = streak();
  if (days > 1 && mode !== 'promise') el('span', 'rt-row num', head, tx(T.row, { n: days }));

  // A finished car whose last scenes were missed stays up until they are watched, whatever the week after it brings.
  const unseen = sceneUnseen();
  const late = unseen && unseen.vehicle !== car?.vehicle ? buildState(unseen.vehicle) : null;
  const stage = el('div', 'rt-stage', card);
  if (late) carPic(stage, dressed(late));
  else if (!car) pic(rewardPic(up), '🎁', 'rt-gift', stage);
  else if (mode === 'promise') {
    carPic(stage, { ...car, done: 1 }, 'is-scrap');
    carPic(stage, { ...car, done: CYCLE });
    el('span', 'rt-tag num', stage, tx(T.day, { n: 1 }));
    el('span', 'rt-tag is-last num', stage, tx(T.day, { n: CYCLE }));
    el('i', 'rt-arrow', stage);
  } else carPic(stage, dressed(car));
  if (unseen) {
    prepareBuildScene(unseen.step);
    playButton(stage, unseen.step === 'paint' && colorPending() ? T.watch_color : T.watch, 'rt-act', go.watch);
  } else if (car && mode === 'won') playButton(stage, T.drive, 'rt-act', () => go.drive(car.vehicle), false);

  const row = el('div', 'rt-steps', card);
  rewards.forEach((r, i) => {
    const s = el('span', `rt-step${i < got ? ' is-got' : i === got ? ' is-next' : ''}`, row);
    s.title = `${tx(T.day, { n: i + 1 })}: ${rewardName(r)}`;
    pic(rewardPic(r), String(i + 1), 'rt-pic', s);
  });

  const lines = el('div', 'rt-lines', card);
  const line = (when: L10n, r: Reward, cls = '') => {
    const l = el('div', `rt-line ${cls}`, lines);
    el('span', 'rt-when', l, tx(when));
    el('strong', '', l, rewardName(r));
    el('b', 'num', l, payOf(r));
  };
  if (today) line(T.today, today, 'is-main');
  else if (got) line(T.today, rewards[got - 1], 'is-got');
  if (today) el('p', 'rt-how', lines, tx(!car ? T.how_item : mode === 'promise' ? T.how_first : T.how, { n: CYCLE }));
  line(T.tomorrow, next, today ? '' : 'is-main');
  const usta = today ? null : ustaLine(next);
  if (usta) el('p', 'rt-how', lines, usta);
}

// ---------- on the slip ----------
let revealed: Claim | null = null; // the slip is rebuilt by a language switch, a purchase or the scene: no second fanfare

/** The key's scene has been watched and its car is the one in use. */
export const newRide = ({ reward }: Claim): VehicleId | null =>
  reward.kind === 'build' && reward.step === 'key' && !sceneUnseen() && activeVehicleId() === reward.vehicle ? reward.vehicle : null;

/** `withNext`: nothing below it tells what tomorrow brings. `watch`: with a car that car's last scene again. */
export function claimCard(parent: HTMLElement, claim: Claim, withNext: boolean, watch: (again?: BuildState) => void) {
  const { reward, day } = claim;
  const again = revealed === claim;
  const card = el('div', `rt-claim is-${reward.kind}${reward.kind === 'build' && reward.step === 'key' ? ' is-won' : ''}${again ? '' : ' is-new'}`, parent);
  const kicker = el('div', 'rt-kicker', card);
  el('span', '', kicker, tx(T.claimed));
  const dots = el('span', 'rt-dots', kicker);
  dots.title = tx(T.day, { n: day });
  for (let i = 1; i <= CYCLE; i++) el('i', i <= day ? 'on' : '', dots);

  const art = el('div', reward.kind === 'build' ? 'rt-stage' : 'rt-prize', card);
  const text = el('div', 'rt-text', card);
  const foot = el('div', 'rt-foot', card);
  if (reward.kind === 'build') buildClaim(art, text, foot, claim, reward, watch);
  else {
    pic(rewardPic(reward), '🎁', 'rt-pic', art);
    const got = tx(T.in_wallet, { pay: money(reward.kind === 'cash' ? reward.amount : reward.cash) });
    const item = reward.kind === 'item' ? cosmetic(reward.id)! : null;
    el('strong', 'rt-name', text, !item ? got : item.slot === 'sticker' ? tx(item.name) : rewardName(reward));
    if (item) el('span', 'rt-note', text, `${got}. ${tx(!claim.worn.length ? T.in_garage : item.slot === 'face' ? T.worn_face : T.worn)}`);
  }
  if (withNext) el('b', 'num', el('span', 'rt-note', foot, `${tx(T.tomorrow)}: ${rewardName(claim.next)} `), payOf(claim.next));
  if (again) return;
  revealed = claim;
  window.setTimeout(() => card.isConnected && playSfx('bonus', 0.7), REVEAL_MS);
}

function buildClaim(art: HTMLElement, text: HTMLElement, foot: HTMLElement, claim: Claim, r: Extract<Reward, { kind: 'build' }>, watch: (again?: BuildState) => void) {
  const fresh = sceneUnseen();
  if (fresh) prepareBuildScene(fresh.step);
  const now = buildState(r.vehicle)!;
  const car = { ...now, done: r.day };
  const open = r.step === 'paint' && colorPending() === r.vehicle;
  carPic(art, dressed(car));
  el('strong', 'rt-name', text, tx(open ? T.color_open : STEP[r.step].done, { car: carName(r.vehicle) }));
  el('span', 'rt-note', text, tx(T.in_wallet, { pay: money(r.cash) }));

  const extras = el('div', 'rt-extras', foot);
  if (r.step === 'paint' && !open) {
    const paint = buildOf(r.vehicle)!.colors.find((c) => c.color === now.color);
    const c = el('span', 'rt-extra', extras);
    el('i', 'rt-color', c).style.background = now.color;
    if (paint) c.append(tx(paint.name));
  }
  for (const id of r.items) {
    const item = cosmetic(id)!;
    const worn = claim.worn.includes(id);
    const c = el('span', `rt-extra${worn && r.items.length > 1 ? ' is-worn' : ''}`, extras);
    pic(`ui/garage/${item.pic}.webp`, '', 'rt-pic', c);
    c.append(r.step === 'bumper' ? tx(T.ram) : worn ? tx(item.name) : `${tx(item.name)}: ${tx(T.in_garage).toLocaleLowerCase()}`);
  }
  if (newRide(claim)) el('span', 'rt-note', text, tx(T.in_use));

  if (fresh || open) playButton(text, r.step === 'paint' ? T.watch_color : T.watch, 'btn btn-primary rt-watch', () => watch(fresh ? undefined : car));
  else playButton(text, T.watch_again, 'rt-again', () => watch(car));
}

/** A row under "Tomorrow" on the slip. */
export function tomorrowRow(parent: HTMLElement, r: Reward) {
  const row = el('div', 'ahead ahead-reward', parent);
  pic(rewardPic(r), '🎁', 'ahead-ico', row);
  const name = el('span', 'ahead-name', row, r.kind === 'build' ? `${carName(r.vehicle)}: ${rewardName(r)}` : rewardName(r));
  el('small', '', name, tx(T.title));
  el('span', 'ahead-val num good', row, payOf(r));
}
