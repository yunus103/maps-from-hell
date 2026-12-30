// The daily reward track on a made-up calendar: skipped days, a clock set back and ahead, a second tab, damaged saves, the
// colour, and what is left when everything is won. Prints the rewards, what the money is worth and every broken promise.
// One run per process (the saves are module state):
// node -e "globalThis.localStorage=(m=>({getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}))(new Map());import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/rewardSim.ts')).run(28);await s.close()})"
import { ahead } from '../src/game/ahead';
import { BUILDS, BUILD_STEPS } from '../src/game/builds';
import { DAY_MS } from '../src/game/clock';
import { COSMETICS, cosmetic, ramming } from '../src/game/cosmetics';
import { bank, equipped, loanVehicle, ownsCosmetic, ownsVehicle, partLevels, selectVehicle, spend, walletBalance } from '../src/game/economy';
import {
  CYCLE, buildState, claimDay, colorPending, devTrack, markSceneSeen, pickBuildColor, rewardsUntil, sceneUnseen, track, type Claim, type Reward,
} from '../src/game/rewards';
import { VEHICLES, dealerVehicles, factoryPaint, forSale } from '../src/game/vehicles';
import { readText, writeText } from '../src/storage';

const KEY = 'mfh.build.v1';
const NOON = new Date(2027, 0, 4, 12).getTime();
const at = (day: number) => new Date(NOON + day * DAY_MS);
const cashOf = (r: Reward) => (r.kind === 'cash' ? r.amount : r.cash);
const text = (r: Reward) => `${r.kind === 'build' ? [r.step, ...r.items].join('+') : r.kind === 'item' ? r.id : 'money'} ₺${cashOf(r)}`;
// ₺ of seven shifts, a shift a day: the first seven, and the seven after (careerSim, Dec 30 2026, mean of 8 and 7 careers).
const SHIFTS = { average: [7624, 10158], good: [9951, 13984] };

/** `days` played, two in nine skipped. */
export function run(days = 28) {
  const broken: string[] = [];
  const check = (ok: boolean, what: string) => void (ok || broken.push(what));
  const won = new Set<string>();
  const weeks: number[] = [];
  let step = 0;
  let day = 0;
  let line = '';
  const { vehicle, colors } = BUILDS[0];
  const claim = (d: number): Claim | null => {
    const promised = track(at(d));
    const before = walletBalance();
    const c = claimDay(at(d));
    if (!c) {
      check(promised.today === null, `day ${d}: promised ${promised.today && text(promised.today)}, paid nothing`);
      return null;
    }
    check(!!promised.today && text(promised.today) === text(c.reward), `day ${d}: promised something else than ${text(c.reward)}`);
    check(text(promised.next) === text(c.next) && text(track(at(d)).next) === text(c.next), `day ${d}: tomorrow differs between slip and title`);
    check(c.day === (step % CYCLE) + 1, `day ${d}: step ${c.day} after ${step} rewards`);
    check(track(at(d)).got === c.day && track(at(d)).rewards.length === CYCLE, `day ${d}: the row shows ${track(at(d)).got} of ${c.day}`);
    check(walletBalance() - before === cashOf(c.reward), `day ${d}: the wallet got ${walletBalance() - before}`);
    weeks[Math.floor(step / CYCLE)] = (weeks[Math.floor(step / CYCLE)] ?? 0) + cashOf(c.reward);
    step++;
    for (const id of c.reward.kind === 'build' ? c.reward.items : c.reward.kind === 'item' ? [c.reward.id] : []) {
      check(!won.has(id), `${id} given twice`);
      won.add(id);
      check(ownsCosmetic(id, cosmetic(id)!.price), `${id} is not in the garage`);
    }
    return c;
  };
  const offered = () => forSale(VEHICLES[vehicle]) || ahead(0).some((a) => a.kind === 'vehicle' && a.vehicle.won);

  bank(1e6);
  check(!offered(), `${vehicle} is offered for money`);
  spend(walletBalance());
  check(buildState()?.done === 0 && !dealerVehicles().includes(vehicle), 'something of the car is there before the first day');
  for (let played = 0; played < days; day++) {
    if (day % 9 === 4 || day % 9 === 7) continue; // stayed away: nothing may be lost
    const c = claim(day);
    check(!!c, `day ${day}: no reward`);
    if (c) line += `${c.day === 1 ? `\n${String(step).padStart(3)}: ` : ', '}${text(c.reward)}`;
    check(!claimDay(at(day)), `day ${day}: paid twice`);
    played++;
    for (const id of won) check(ownsCosmetic(id, 1), `${id} was lost`);
    if (played <= CYCLE) {
      const car = buildState(undefined, at(day))!;
      check(c?.reward.kind === 'build' && c.reward.step === BUILD_STEPS[played - 1], `day ${played} is not ${BUILD_STEPS[played - 1]}`);
      check(car.done === played, `the car stands at ${car.done} after ${played} days`);
      check(ownsVehicle(vehicle) === (played === CYCLE) && dealerVehicles().includes(vehicle) === (played === CYCLE), `day ${played}: the car is ${ownsVehicle(vehicle) ? '' : 'not '}theirs`);
      check(ramming() === played >= 5, `day ${played}: the ram is ${ramming() ? 'on' : 'off'}`);
      check(sceneUnseen()?.step === BUILD_STEPS[played - 1] && sceneUnseen()?.car.done === played, `day ${played}: scene ${sceneUnseen()?.step}`);
      markSceneSeen();
      check(!sceneUnseen(), `day ${played}: another scene after the day's own`);
      // The colour: too early on day 3, left at the first one on days 4 and 5, picked and changed on day 6, final with the key.
      if (played === 3) check(!pickBuildColor(vehicle, colors[2].id) && !colorPending(), 'a colour before the paint day');
      if (played === 4) check(colorPending() === vehicle && car.color === colors[0].color, 'no colour picked: not the first one');
      if (played === 6) check(pickBuildColor(vehicle, colors[1].id) && pickBuildColor(vehicle, colors[2].id) && !pickBuildColor(vehicle, 'none') && !colorPending(), 'the colour could not be picked');
      if (played === CYCLE) check(!pickBuildColor(vehicle, colors[0].id) && factoryPaint(VEHICLES[vehicle]) === colors[2].color, 'the key came in another colour');
    }
  }
  console.log(line.trim());
  weeks.slice(0, 2).forEach((sum, i) =>
    console.log(`week ${i + 1}: ₺${sum} = ${Object.entries(SHIFTS).map(([who, s]) => `${((100 * sum) / s[i]).toFixed(1)} % of seven shifts of the ${who} player`).join(', ')}`));

  // Its own paint.
  selectVehicle(vehicle);
  check(equipped('paint') === undefined && equipped('front') === 'front_kocbasi' && partLevels(vehicle).engine === 0, 'the car came in the paint of the others, or without the ram');
  loanVehicle('muscle');
  check(!ramming(), 'the ram works on a lent vehicle');
  loanVehicle(null);
  selectVehicle('sedan');

  // The clock: back a week, day by day to today again, then a month ahead and back.
  const steps = step;
  for (let d = day - 7; d < day; d++) if (d % 9 !== 4 && d % 9 !== 7) claim(d);
  check(step === steps, `set back: ${step - steps} rewards for days that had paid`);
  let early = 0;
  for (let d = day; d < day + 30; d++) if (claim(d)) early++;
  let after = 0;
  for (let d = day; d < day + 30; d++) if (claim(d)) after++;
  console.log(`clock 30 days ahead: ${early} rewards early, and ${after} on those days once they really come`);
  const left = COSMETICS.filter((c) => c.reward && !ownsCosmetic(c.id, c.price));
  check(left.every((c) => rewardsUntil(c.id) !== null), 'something locked cannot be won');
  console.log(`exclusive items left after ${step} rewards: ${left.length}; then ${text(track(at(day + 30)).next)}`);

  // Damaged saves, and one of the track before this: day 1 again, or as much as is left, but never a stop.
  const good = readText(KEY)!;
  for (const [save, done] of [['null', 0], ['[]', 0], ['{"built":7}', 0], ['{"built":{"super":"x"},"days":"no","given":[null,{"id":"?"}],"won":[1]}', 0], ['{"built":{"super":99},"of":"super"}', CYCLE], ['{"built":{"super":3.7},"colors":{"super":"?"},"scenes":{"super":9}}', 3]] as const) {
    writeText(KEY, save);
    try {
      check(buildState(vehicle)!.done === done && track(at(500)).rewards.length === CYCLE && !!claimDay(at(500)), `${save} read as ${buildState(vehicle)!.done} days`);
    } catch (e) {
      broken.push(`${save}: ${e}`);
    }
  }
  writeText(KEY, good);

  // The owner's test parameters.
  devTrack(4);
  check(buildState()!.done === 4 && !ownsVehicle(vehicle) && !ramming() && !sceneUnseen(), 'dev: not as after four days');
  check(claimDay()?.reward.kind === 'build' && ramming() && !claimDay(), 'dev: the fifth day did not come');
  devTrack();
  check(claimDay()?.day === 6, 'dev: no next day');
  console.log(broken.length ? `BROKEN:\n${broken.join('\n')}` : 'all promises kept');
}
