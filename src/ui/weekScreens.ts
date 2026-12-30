import type { L10n, ShiftState, ShiftSummary } from '../game/types';
import { BET_PAY, betWon, weekView, type WeekView } from '../game/week';
import { getLang, tx } from '../game/lang';
import { PARTS, partLevels, walletBalance } from '../game/economy';
import { totals } from '../game/totals';
import { VEHICLES, activeVehicle, partPrice } from '../game/vehicles';
import { ahead } from '../game/ahead';
import { nextVisit } from '../game/missions/stories';
import { RANKS } from '../game/progression';
import { UPDATES, cardById } from '../game/updates';
import type { BuildState } from '../game/builds';
import type { GarageTab } from '../game/garageStop';
import { playSfx } from '../sfx';
import { plannedHours } from '../game/planChange';
import { S } from './strings';
import { decimal } from './format';
import { dayName, friendResult } from './dailyRoute';
import { el, money, pic } from './hud';
import { RAISE_PCT, RANKS_LABEL, openRanks, powerRow, unlockLines } from './rankPanel';
import { GT, goalBlock } from './goalView';
import { claimCard, newRide } from './rewardTrack';
import { aheadList, cardWork, cardsLine, foundLine, storyBlock, streakStamp, updateNames } from './slipStory';
import { playPromotion, promotionPlays } from './promotion';
import { yoldasPic } from './yoldasLook';
import './career.css';

// The week as the player meets it: the strip where a shift is started, the slip after a shift, the screen that closes a
// week, and the card after the final scene.

const ICON = 'ui/icons/';
const COUNT_MS = 900; // the safe's money arriving in the wallet
const SHARE_DRAW_MS = 1200;
const COINS = 7;

const T = {
  goal: { tr: 'hedef', en: 'target' },
  where: { tr: '{n}. hafta · mesai {s}/{of}', en: 'Week {n} · shift {s}/{of}' },
  left: { tr: 'Hedefe {pay}, {n} mesai kaldı', en: '{pay} to go, {n} shifts left' },
  left_last: { tr: 'Hedefe {pay}, son mesai', en: '{pay} to go, last shift' },
  full: { tr: 'Hedef tuttu! Gerisi keyfine', en: 'Target reached! The rest is a bonus' },
  bet: { tr: 'Hedef tuttu! İddia: {pay} daha kazan, {prize} al', en: 'Target reached! Bet: make {pay} more, win {prize}' },
  bet_led: { tr: 'YOLDAŞ’la iddiayı da alıyorsun: {prize}', en: 'You’re winning YOLDAŞ’s bet too: {prize}' },
  bet_won: { tr: 'Hedef de iddia da tuttu! +{prize}', en: 'Target reached, bet won! +{prize}' },
  bet_lost: { tr: 'Hedef tuttu! İddia {pay} farkla kaçtı', en: 'Target reached! {pay} short of the bet' },
  bet_paid: { tr: 'YOLDAŞ’la iddiayı kazandın', en: 'You won YOLDAŞ’s bet' },
  bet_paid_sub: { tr: 'Kendi cebinden ödedi, hâlâ söyleniyor.', en: 'Paid from her own pocket. Still grumbling.' },
  bet_title: { tr: 'Unvanın: YOLDAŞ’ı Terleten', en: 'Your title: The One Who Made YOLDAŞ Sweat' },
  reached: { tr: 'Hedef tuttu!', en: 'Target reached!' },
  missed: { tr: 'Hedefe {pay} eksik kaldı', en: '{pay} short of the target' },
  loan: { tr: 'Hedefe {pay} eksikti, YOLDAŞ verdi', en: '{pay} short, YOLDAŞ paid it' },
  loan_sub: { tr: 'YOLDAŞ kasadan verdi. Yüzüne vuracak.', en: "YOLDAŞ covered it from her safe. You'll hear about it." },
  today: { tr: 'Bugün kazandığın', en: 'Earned today' },
  jobs: { tr: '{n} teslimat', en: '{n} deliveries' },
  job: { tr: '1 teslimat', en: '1 delivery' },
  repair: { tr: 'tamir −{pay}', en: 'repairs −{pay}' },
  wallet: { tr: 'Cüzdanda', en: 'In the wallet' },
  record: { tr: 'Rekor!', en: 'Record!' },
  safe: { tr: 'YOLDAŞ’ın kasasında {pay}. Hedefi tuttur, senin.', en: "{pay} in YOLDAŞ's safe. Hit the target and it's yours." },
  safe_soon: { tr: 'YOLDAŞ’ın kasasında {pay}. Hafta bitince senin.', en: "{pay} in YOLDAŞ's safe. Yours when the week ends." },
  safe_won: { tr: 'YOLDAŞ’ın kasasındaki {pay} artık senin', en: "The {pay} in YOLDAŞ's safe is yours now" },
  first_part: { tr: 'Garajda ilk parçan seni bekliyor', en: 'Your first part is waiting in the garage' },
  first_part_sub: { tr: '{pay}, paran yetiyor', en: '{pay}, you can afford it' },
  details: { tr: 'Ayrıntılar', en: 'Details' },
  summary: { tr: 'Özet', en: 'Summary' },
  next_shift: { tr: '{n}. mesaiye başla', en: 'Start shift {n}' },
  next_in: { tr: '{car} ile başla', en: 'Start in the {car}' },
  close_week: { tr: 'Haftayı kapat', en: 'Close the week' },
  garage: { tr: 'Garaj', en: 'Garage' },
  unranked: { tr: 'Rekorlara sayılmadı', en: 'Not counted for records' },
  yes: { tr: 'devam ettin', en: 'you continued' },
  waived: { tr: 'Usta kalanı sildi', en: 'Usta waived the rest' },
  of_raise: { tr: 'içinde rütbe zammı', en: 'of which your raise' },
  of_parts: { tr: 'içinde araba parçaları', en: 'of which vehicle parts' },
  of_big: { tr: 'içinde büyük iş', en: 'of which the big job' },
  of_pair: { tr: 'içinde çifte teslimat', en: 'of which double delivery' },
  of_riders: { tr: 'içinde yolcu keyfi', en: 'of which happy passengers' },
  load_loss: { tr: 'Yük hasarına giden', en: 'Lost to damaged loads' },
  update: { tr: 'Güncelleme', en: 'Update' },
  repair_free: { tr: 'Tamir: şirketten', en: 'Repairs: on the company' },
  repair_capped: { tr: 'Tamir faturası (tavan)', en: 'Repair bill (capped)' },
  // the end of a week
  week_done: { tr: '{n}. hafta tamam', en: 'Week {n} done' },
  week_n: { tr: '{n}. hafta', en: 'Week {n}' },
  promoted: { tr: 'Terfi aldın!', en: 'Promoted!' },
  top: { tr: 'Hedef yine tuttu!', en: 'Target reached again!' },
  safe_open: { tr: 'YOLDAŞ’ın kasası açıldı', en: "YOLDAŞ's safe is open" },
  safe_empty: { tr: 'YOLDAŞ’ın kasası boş çıktı', en: "YOLDAŞ's safe was empty" },
  safe_empty_sub: { tr: 'Sana pek yalan yutturamamış.', en: "She couldn't fool you much." },
  to_wallet: { tr: 'Cüzdan {pay}', en: 'Wallet {pay}' },
  raise: { tr: '%{n} zam', en: '{n}% raise' },
  raise_sub: { tr: 'Artık her iş daha çok ödüyor.', en: 'Every job pays more now.' },
  next_visit: { tr: 'Yeni hafta: {who} seni bekliyor, {n}/{of}', en: 'New week: {who} expects you, {n}/{of}' },
  next_job: { tr: 'Yarın ilk iş belli. {hint}', en: "Tomorrow's first job is settled. {hint}" },
  next_week: { tr: '{n}. haftaya başla', en: 'Start week {n}' },
  not_yet: { tr: 'Olmadı, bir daha', en: 'Not this time' },
  kept: { tr: 'Kazandığın {pay} cebinde', en: 'The {pay} you earned is yours' },
  kept_sub: { tr: 'Hedefe {pay} eksik kaldı, o kadar.', en: '{pay} short of the target, that is all.' },
  safe_waits: { tr: 'YOLDAŞ’ın kasasında {pay} duruyor', en: "{pay} still sits in YOLDAŞ's safe" },
  safe_waits_sub: { tr: 'Bir yere kaçmıyor. Hedefi tuttur, al.', en: "It's not going anywhere. Hit the target and take it." },
  same_week: { tr: 'Aynı hafta baştan', en: 'Same week, from the top' },
  same_week_sub: { tr: 'Hedef bu sefer {pay}, {n} mesai', en: 'The target is {pay} this time, {n} shifts' },
  to_finale: { tr: 'YOLDAŞ bir şey diyecek', en: 'YOLDAŞ wants a word' },
  // after the final scene
  fin_kicker: { tr: 'Demo burada bitti', en: 'The demo ends here' },
  fin_title: { tr: 'Eline sağlık!', en: 'Nicely done!' },
  fin_body: { tr: 'Oynadığın için teşekkürler. Hikâye bitmedi, YOLDAŞ’ın susacağı da yok.', en: 'Thanks for playing. The story isn’t over, and YOLDAŞ won’t shut up either.' },
  fin_weeks: { tr: 'hafta', en: 'weeks' },
  fin_jobs: { tr: 'teslimat', en: 'deliveries' },
  fin_caught: { tr: 'yakaladığın yalan', en: 'lies caught' },
  fin_believed: { tr: 'yuttuğun yalan', en: 'lies believed' },
  fin_stolen: { tr: 'YOLDAŞ’ın çaldığı', en: 'stolen by YOLDAŞ' },
  fin_on: { tr: 'Mesaiye devam', en: 'Back to work' },
  retry: { tr: 'Haftayı tekrarla', en: 'Try the week again' },
} satisfies Record<string, L10n>;

const pts = (n: number) => Math.round(n).toLocaleString(getLang() === 'tr' ? 'tr-TR' : 'en-US');

const weekLeft = (w: WeekView, earned: number, shiftsLeft: number): string => {
  const pay = w.target - earned;
  if (w.bet) return tx(w.bet > earned ? T.bet : T.bet_led, { pay: money(w.bet - earned), prize: money(BET_PAY) });
  return pay <= 0 ? tx(T.full) : tx(shiftsLeft === 1 ? T.left_last : T.left, { pay: money(pay), n: shiftsLeft });
};

// Week, shift, a bar towards the target. `today`: ₺ of the bar's end that this shift brought.
function weekBar(parent: HTMLElement, w: WeekView, earned: number, today = 0, rank = ''): HTMLElement {
  const box = el('div', 'wk', parent);
  const top = el('div', 'wk-top', box);
  const where = el('span', 'wk-where', top, tx(T.where, { n: w.week, s: w.shift, of: w.shifts }));
  if (rank) where.prepend(el('span', 'wk-rank', undefined, `${rank} · `));
  const goal = w.bet ?? w.target;
  el('span', 'wk-num num', top, `${money(earned)} / ${money(goal)}`);
  const bar = el('div', 'wk-bar', box);
  const share = (v: number) => `${Math.min(1, Math.max(0, v / goal)) * 100}%`;
  el('div', 'wk-fill wk-today', bar).style.width = share(earned);
  if (today > 0) el('div', 'wk-fill', bar).style.width = share(earned - today);
  if (w.bet) el('div', 'wk-mark', bar).style.left = share(w.target);
  return box;
}

// Before a shift (order board, city picker). `msg` spells out what is missing.
export function weekStrip(parent: HTMLElement, w: WeekView, money: number, msg = false) {
  const earned = w.earned + Math.max(0, money);
  const box = weekBar(parent, w, earned);
  box.classList.add('wk-strip');
  if (msg) el('div', 'wk-msg', box, weekLeft(w, earned, w.shifts - w.shift + 1));
}

/** On the title, under the menu. */
export function titleWeek(parent: HTMLElement, rank: string, w: WeekView) {
  const box = weekBar(parent, w, w.earned, 0, rank);
  box.classList.add('wk-strip', 'title-week');
  el('span', 'wk-goal', box.querySelector<HTMLElement>('.wk-num')!, ` ${tx(T.goal)}`);
}

type Button = (parent: HTMLElement, label: L10n, key: string, onClick: () => void, cls?: string) => HTMLButtonElement;
export interface WeekScreenDeps {
  screen(cls: string): HTMLElement;
  button: Button;
  startShift(): void;
  closeWeek(): void;
  playFinale(): void;
  quitToTitle(): void;
  openGarage(tab: GarageTab): void;
  share(b: HTMLButtonElement): void;
  prepareShare(): void; // draws the card ahead, so that the tap only has to open the sheet
  watch(again?: BuildState): void; // the day's cutscene
}

export const weekEnded = (s: ShiftSummary | null): boolean => !!s?.week && s.week.status !== 'running';

export function createWeekScreens(deps: WeekScreenDeps) {
  const label = (text: L10n, params?: Record<string, string | number>): L10n => ({ tr: tx(text, params), en: tx(text, params) });
  // The garage is an overlay, the screen underneath stays: not through act().
  const garageButton = (parent: HTMLElement) =>
    void (deps.button(parent, T.garage, 'G', () => undefined, 'btn-secondary btn-garage').onclick = () => deps.openGarage('vehicles'));

  function firstPartPrice(sum: ShiftSummary): number | null {
    const v = activeVehicle();
    if (sum.week?.view.week !== 1 || sum.week.status !== 'running' || PARTS.some((p) => partLevels(v.id)[p] > 0)) return null;
    const price = partPrice(v, 1);
    return price <= walletBalance() ? price : null;
  }

  function buildEnd(sum: ShiftSummary, s: ShiftState) {
    const sc = deps.screen(`scr-end end-${sum.reason}`);
    const slip = el('div', 'slip', sc);
    const head = el('div', 'slip-head', slip);
    const icon = sum.reason === 'fired' ? 'suspended.svg' : sum.reason === 'towed' ? 'wrecked.svg' : 'timer.svg';
    pic(ICON + icon, sum.reason === 'towed' ? '🚗' : sum.reason === 'fired' ? '🚫' : '🌇', 'slip-ico', head);
    const ht = el('div', 'slip-head-text', head);
    if (sum.daily) el('div', 'slip-kicker', ht, tx(S.daily_header, { n: sum.daily }));
    el('h2', 'slip-title', ht, tx(sum.reason === 'fired' ? S.end_fired : sum.reason === 'towed' ? S.end_towed : S.end_time));
    if (sum.reason !== 'time') el('div', 'stamp stamp-red', head, tx(sum.reason === 'fired' ? S.stamp_fired : S.stamp_towed));
    else if (sum.streak) streakStamp(head, sum.streak);

    const all = el('div', `end-main${sum.story ? ' two' : ''}`, slip);
    const told = el('div', 'end-side', all);
    const main = el('div', 'end-side', all);
    if (sum.story) {
      storyBlock(told, sum);
      cardsLine(told, sum.story.cards);
    }
    if (sum.goal) goalBlock(told, sum.goal);
    const wk = sum.week;
    const repairs = sum.repairs + sum.repairBill;
    const today = sum.total + repairs; // what the week counts
    const hero = el('div', 'end-today', main);
    el('span', 'end-today-label', hero, tx(T.today));
    if (sum.record) el('span', 'end-record', hero, tx(T.record));
    el('span', 'end-today-val num', hero, money(today));
    const notes = [tx(sum.deliveries === 1 ? T.job : T.jobs, { n: sum.deliveries })];
    if (sum.daily) notes.unshift(dayName(sum.daily));
    if (repairs > 0) notes.push(tx(T.repair, { pay: money(repairs) }));
    el('p', 'end-note', main, notes.join(' · '));
    friendResult(main, sum);

    if (wk) {
      const { view, status } = wk;
      const box = weekBar(main, view, view.earned, today);
      const text = status === 'reached' ? (wk.loan ? tx(T.loan, { pay: money(wk.loan) }) : wk.bet === 'won' ? tx(T.bet_won, { prize: money(BET_PAY) }) : wk.bet === 'lost' ? tx(T.bet_lost, { pay: money(view.bet! - view.earned) }) : tx(T.reached)) : status === 'missed' ? tx(T.missed, { pay: money(view.target - view.earned) })
        : weekLeft(view, view.earned, view.shifts - view.shift);
      el('div', `wk-msg${status === 'missed' ? ' bad' : status === 'reached' || view.earned >= view.target ? ' good' : ''}`, box, text);
      const inSafe = status === 'reached' ? wk.safePaid : s.safe;
      if (inSafe >= 1) {
        const safe = el('div', 'end-safe', main);
        pic(`${ICON}safe.svg`, '🔒', 'end-safe-ico', safe);
        el('span', '', safe, tx(status === 'reached' ? T.safe_won : view.earned >= view.target ? T.safe_soon : T.safe, { pay: money(inSafe) }));
      }
      const part = firstPartPrice(sum);
      if (part !== null) {
        const b = el('button', 'end-part', main);
        b.type = 'button';
        pic(`${ICON}mechanic.svg`, '🔧', 'end-safe-ico', b);
        const text2 = el('span', 'end-part-text', b);
        el('strong', '', text2, tx(T.first_part));
        el('small', '', text2, tx(T.first_part_sub, { pay: money(part) }));
        el('span', 'end-part-go', b, '›');
        b.onclick = () => deps.openGarage('parts');
      }
    }
    if (sum.reward) claimCard(told, sum.reward, weekEnded(sum), deps.watch);
    if (!weekEnded(sum)) aheadList(main, ahead(sum.total).filter((a) => a.kind !== 'part' || !main.querySelector('.end-part')), sum.week ? plannedHours() : null, deps.openGarage);
    if (sum.story) foundLine(told, sum.story.found, () => openRanks(sc));
    detailRows(el('div', 'slip-rows', slip), sum, s);
    const more = el('button', 'end-more', slip, tx(T.details));
    more.type = 'button';
    more.onclick = () => (more.textContent = tx(slip.classList.toggle('open') ? T.summary : T.details));

    const btns = el('div', 'end-btns', sc);
    if (weekEnded(sum)) deps.button(btns, T.close_week, 'Enter', deps.closeWeek, 'btn-primary btn-big');
    else {
      const ride = sum.reward && newRide(sum.reward);
      deps.button(btns, ride ? label(T.next_in, { car: tx(VEHICLES[ride].name) }) : wk ? label(T.next_shift, { n: wk.view.shift + 1 }) : S.new_shift, 'Enter', deps.startShift, 'btn-primary btn-big');
      garageButton(btns);
      deps.button(btns, S.to_title, 'Esc', deps.quitToTitle, 'btn-secondary');
    }
    const share = deps.button(btns, S.share, 'S', () => undefined, 'btn-secondary btn-share');
    share.onclick = () => deps.share(share);
    // One row of buttons or two: career.css keeps "Details" right above them.
    new ResizeObserver(() => sc.style.setProperty('--btns-h', `${btns.offsetHeight}px`)).observe(btns);
    drawCardSoon(slip);
  }

  // Once the screen has landed: drawing the picture costs a weak phone a few frames.
  function drawCardSoon(screen: HTMLElement) {
    window.setTimeout(() => screen.isConnected && deps.prepareShare(), SHARE_DRAW_MS);
  }

  // What the end of the day caught: aboard, or not even picked up.
  const leftOver = (u: NonNullable<ShiftSummary['unfinished']>): [string, string] =>
    [tx(u.phase === 'toDropoff' || u.both ? S.row_unfinished : S.row_not_picked), tx(u.both ? S.two_parcels : u.item.name)];

  function detailRows(rows: HTMLElement, sum: ShiftSummary, s: ShiftState) {
    const row = (name: string, val: string, cls = '') => {
      const r = el('div', `slip-row ${cls}`, rows);
      el('span', 'slip-label', r, name);
      el('span', 'slip-dots', r);
      el('span', 'slip-val num', r, val);
    };
    const { story } = sum;
    const part = (name: L10n, val = 0) => void (val > 0 && row(tx(name), money(val), 'muted')); // already in or out of the row above
    row(tx(S.row_fares), money(sum.fares));
    part(T.of_raise, story?.raise);
    part(T.of_parts, story?.parts);
    part(T.of_big, story?.big);
    part(T.of_pair, story?.pair);
    row(tx(S.row_tips), money(sum.tips));
    part(T.of_riders, story?.riders);
    part(S.row_safe, sum.safeCut);
    part(T.load_loss, story?.loadLoss);
    if (sum.cardCash && sum.cardCash > 0) row(tx(S.row_card_cash), money(sum.cardCash));
    for (const g of story?.cards ?? []) row(tx(cardById(g.id).name), cardWork(g), 'muted');
    if (sum.discoveries > 0) row(tx(S.row_reports, { n: sum.discoveries }), money(sum.discoveryBonus));
    if (sum.driftCash > 0) row(tx(S.row_drift_cash), money(sum.driftCash));
    if (sum.spotCash) row(tx(S.row_spots), money(sum.spotCash));
    if (sum.goal?.done) row(tx(GT.dare), money(sum.goal.reward));
    const extra = (sum.bonusCash ?? 0) - (sum.goal?.done ? sum.goal.reward : 0); // rare encounters
    if (extra > 0) row(tx(S.row_extra), money(extra));
    if (sum.repairs > 0) row(tx(S.row_mechanic), `−${money(sum.repairs)}`, 'neg');
    if (sum.repairFree) row(tx(T.repair_free), money(0), 'record');
    else if (sum.repairBill > 0) row(tx(sum.repairCapped ? T.repair_capped : S.row_repair), `−${money(sum.repairBill)}`, 'neg');
    // Repairs can outrun the takings: the real net, in red, rather than a flat ₺0.
    row(tx(S.row_total), sum.total < 0 ? `−${money(-sum.total)}` : money(sum.total), sum.total < 0 ? 'total neg' : 'total');
    if (sum.wallet !== undefined) row(tx(T.wallet), money(walletBalance()), 'muted');
    if (sum.forgiven) row(tx(T.waived), money(sum.forgiven), 'record');
    if (sum.cancelled > 0) row(tx(S.row_cancelled), String(sum.cancelled));
    if (sum.unfinished) row(...leftOver(sum.unfinished), 'neg');
    if (s.activeUpdates.length) row(tx(T.update), updateNames(s.activeUpdates.slice(-1)));
    row(tx(S.row_rating), `★ ${decimal(sum.rating, 1)}`, sum.rating < 3 ? 'neg' : '');
    if (sum.unranked) row(tx(T.unranked), tx(T.yes));
    row(tx(S.row_best), money(sum.best));
    row(tx(S.row_trusted), String(sum.trusted));
    row(tx(S.row_dodged), String(sum.liesDodged));
    row(tx(S.row_followed), String(sum.liesFollowed));
    if (sum.pedsHit > 0) row(tx(S.row_peds), String(sum.pedsHit));
    if (sum.driftScore > 0) row(tx(S.row_drift_score), pts(sum.driftScore));
    if (sum.bestChain > 1) row(tx(S.row_best_chain), `×${sum.bestChain}`);
    if (sum.bestDrift > 0) row(tx(S.row_best_drift), pts(sum.bestDrift));
    rows.style.setProperty('--half', String(Math.ceil(rows.childElementCount / 2))); // phones: two columns
  }

  // `still`: the same screen rebuilt (language, a purchase in the garage), nothing plays again.
  function buildWeek(sum: ShiftSummary, still: boolean) {
    const wk = sum.week!;
    const { view } = wk;
    const won = wk.status === 'reached';
    const promoted = wk.rankAfter > wk.rankBefore;
    const sc = deps.screen(`scr-week week-${wk.status}`);
    const card = el('div', 'wkend', sc);
    const staged = promoted && !still && promotionPlays();

    const hero = el('div', 'wkend-hero', card);
    pic(yoldasPic(`${won ? 'offended' : 'sarcastic'}.png`), won ? '😤' : '😏', 'wkend-face', hero);
    el('div', 'slip-kicker', hero, tx(won ? T.week_done : T.week_n, { n: view.week }));
    el('h2', 'wkend-title', hero, tx(promoted ? T.promoted : won ? T.top : T.not_yet));
    if (promoted) el('div', 'wkend-rank', hero, tx(sum.progress!.rank.name));

    const gains = el('div', 'wkend-gains', card);
    const gain = (icon: string, fallback: string, title: string, sub: string, cls = '') => {
      const row = el('div', `won ${cls}`, gains);
      pic(ICON + icon, fallback, 'won-ico', row);
      const text = el('div', 'won-text', row);
      el('strong', '', text, title);
      return { row, sub: el('span', '', text, sub) };
    };
    if (won) {
      const paid = Math.round(wk.safePaid);
      if (wk.loan) gain('safe.svg', '🤝', tx(T.missed, { pay: money(wk.loan) }), tx(T.loan_sub));
      if (paid > 0) {
        const { row, sub } = gain('safe.svg', '🔓', tx(T.safe_open), tx(T.to_wallet, { pay: money(walletBalance()) }), 'won-safe');
        el('span', 'won-val num', row, `+${money(paid)}`);
        if (!still && !staged) payOut(row, sub, paid);
      } else if (!wk.loan) gain('safe.svg', '🔓', tx(T.safe_empty), tx(T.safe_empty_sub));
      if (wk.bet === 'won') el('span', 'won-val num', gain('cash.svg', '🤝', tx(T.bet_paid), tx(T.bet_paid_sub)).row, `+${money(BET_PAY)}`);
      if (promoted) {
        gain('cash.svg', '💵', tx(T.raise, { n: RAISE_PCT }), tx(T.raise_sub));
        powerRow(gains, sum.progress!.rank, 'won');
        const lines = unlockLines(sum.progress!.unlocked);
        if (lines.length) el('p', 'wkend-more', gains, lines.join(' · '));
      }
      const visit = nextVisit();
      if (sum.hint) el('p', 'wkend-next', gains, tx(T.next_job, { hint: tx(sum.hint) }));
      else if (visit) el('p', 'wkend-next', gains, tx(T.next_visit, { who: tx(visit.who), n: visit.visit, of: visit.of }));
    } else {
      gain('cash.svg', '💵', tx(T.kept, { pay: money(view.earned) }), tx(T.kept_sub, { pay: money(view.target - view.earned) }));
      if (wk.safeLeft >= 1) gain('safe.svg', '🔒', tx(T.safe_waits, { pay: money(wk.safeLeft) }), tx(T.safe_waits_sub));
      gain('continue.svg', '🔁', tx(T.same_week), tx(T.same_week_sub, { n: view.shifts, pay: money(weekView().target) }));
    }

    if (staged) {
      const opened = sum.progress!.unlocked.flatMap((u) => (u.kind === 'card' ? UPDATES.filter((x) => x.id === u.id) : []));
      sc.classList.add('staging');
      playPromotion(sc, {
        paid: Math.round(wk.safePaid), wallet: walletBalance(), from: RANKS[wk.rankBefore], to: RANKS[wk.rankAfter], week: view.week, cards: opened.slice(0, 3),
      }, () => sc.classList.remove('staging'));
    }

    const btns = el('div', 'week-btns', sc);
    if (wk.finale) return void deps.button(btns, T.to_finale, 'Enter', deps.playFinale, 'btn-primary btn-big');
    deps.button(btns, won ? label(T.next_week, { n: view.week + 1 }) : T.retry, 'Enter', deps.startShift, 'btn-primary btn-big');
    const ranks = deps.button(btns, RANKS_LABEL, 'R', () => undefined, 'btn-secondary btn-ranks');
    ranks.onclick = () => openRanks(sc, ranks);
    garageButton(btns);
    deps.button(btns, S.to_title, 'Esc', deps.quitToTitle, 'btn-secondary');
  }

  // The safe's coins jump over into the wallet line, which counts up.
  function payOut(row: HTMLElement, line: HTMLElement, paid: number) {
    for (let i = 0; i < COINS; i++) {
      const c = pic(`${ICON}coin.svg`, '🪙', 'won-coin', row);
      c.style.setProperty('--i', String(i));
    }
    const end = walletBalance();
    const t0 = performance.now() + 500; // the card has landed
    let coins = 0;
    const tick = (now: number) => {
      if (!line.isConnected) return;
      const k = Math.min(1, Math.max(0, (now - t0) / COUNT_MS));
      line.textContent = tx(T.to_wallet, { pay: money(end - paid * (1 - k)) });
      if (k > coins / COINS) {
        coins++;
        playSfx('coin', 0.5);
      }
      if (k < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  // Over the last picture of the final scene.
  function buildFinale() {
    const sc = deps.screen('scr-finale');
    const card = el('div', 'fin', sc);
    el('div', 'slip-kicker', card, tx(T.fin_kicker));
    el('h2', 'fin-title', card, tx(T.fin_title));
    if (betWon()) el('p', 'fin-title-won', card, tx(T.bet_title));
    el('p', 'fin-body', card, tx(T.fin_body));
    const t = totals();
    const row = el('div', 'fin-stats', card);
    const stat = (val: string, name: L10n) => {
      const s = el('div', 'fin-stat', row);
      el('span', 'fin-val num', s, val);
      el('span', 'fin-name', s, tx(name));
    };
    stat(pts(t.weeks), T.fin_weeks);
    stat(pts(t.deliveries), T.fin_jobs);
    stat(pts(t.caught), T.fin_caught);
    stat(pts(t.believed), T.fin_believed);
    stat(money(t.stolen), T.fin_stolen);

    const btns = el('div', 'week-btns', sc);
    deps.button(btns, T.fin_on, 'Enter', deps.startShift, 'btn-primary btn-big');
    const share = deps.button(btns, S.share, 'S', () => undefined, 'btn-secondary btn-share');
    share.onclick = () => deps.share(share);
    drawCardSoon(card);
    deps.button(btns, S.to_title, 'Esc', deps.quitToTitle, 'btn-secondary');
  }

  return { buildEnd, buildWeek, buildFinale };
}
