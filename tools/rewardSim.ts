// The daily reward track on a made-up calendar: skipped days, a clock set back and ahead, a second tab, and what is left
// when everything is won. Prints the rewards and every broken promise. One run per process (the saves are module state):
// node -e "globalThis.localStorage=(m=>({getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}))(new Map());import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/rewardSim.ts')).run(70);await s.close()})"
import { DAY_MS } from '../src/game/clock';
import { COSMETICS, cosmetic } from '../src/game/cosmetics';
import { bank, buyVehicle, ownsCosmetic, walletBalance } from '../src/game/economy';
import { CYCLE, claimDay, freeRepairs, payRepair, rewardsUntil, track, trialAhead, type Claim, type Reward } from '../src/game/rewards';
import { VEHICLES, VEHICLE_ORDER } from '../src/game/vehicles';

const NOON = new Date(2027, 0, 4, 12).getTime();
const at = (day: number) => new Date(NOON + day * DAY_MS);
const text = (r: Reward) => (r.kind === 'cash' ? `₺${r.amount}` : r.kind === 'item' ? r.id : r.kind === 'trial' ? `drive ${r.vehicle}` : 'free repair');

/** `days` played, two in nine skipped; from day `rich` on the player owns every vehicle. */
export function run(days = 70, rich = 45) {
  const broken: string[] = [];
  const check = (ok: boolean, what: string) => void (ok || broken.push(what));
  const won = new Set<string>();
  let cash = 0;
  let step = 0;
  let day = 0;
  let line = '';
  const claim = (d: number): Claim | null => {
    const promised = track(at(d));
    const before = walletBalance();
    const c = claimDay(at(d));
    if (!c) {
      check(promised.today === null, `day ${d}: promised ${promised.today && text(promised.today)}, paid nothing`);
      return null;
    }
    check(!!promised.today && text(promised.today) === text(c.reward), `day ${d}: promised something else than ${text(c.reward)}`);
    check(text(track(at(d)).next) === text(c.next), `day ${d}: tomorrow differs between slip and title`);
    check(c.day === (step % CYCLE) + 1, `day ${d}: step ${c.day} after ${step} rewards`);
    step++;
    cash += walletBalance() - before;
    if (c.reward.kind === 'item') {
      check(!won.has(c.reward.id), `${c.reward.id} given twice`);
      won.add(c.reward.id);
      check(ownsCosmetic(c.reward.id, cosmetic(c.reward.id)!.price), `${c.reward.id} is not in the garage`);
    }
    return c;
  };
  for (let played = 0; played < days; day++) {
    if (day % 9 === 4 || day % 9 === 7) continue; // stayed away: nothing may be lost
    if (played === rich) {
      bank(1e6);
      for (const id of VEHICLE_ORDER) buyVehicle(id, VEHICLES[id].price);
    }
    const c = claim(day);
    check(!!c, `day ${day}: no reward`);
    if (c) line += `${c.day === 1 ? `\n${String(step).padStart(3)}: ` : ', '}${text(c.reward)}`;
    check(!claimDay(at(day)), `day ${day}: paid twice`);
    played++;
    for (const id of won) check(ownsCosmetic(id, 1), `${id} was lost`);
  }
  console.log(line.trim());
  // The clock: back a week, day by day to today again, then a month ahead and back.
  const steps = step;
  for (let d = day - 7; d < day; d++) if (d % 9 !== 4 && d % 9 !== 7) claim(d);
  check(step === steps, `set back: ${step - steps} rewards for days that had paid`);
  let ahead = 0;
  for (let d = day; d < day + 30; d++) if (claim(d)) ahead++;
  let after = 0;
  for (let d = day; d < day + 30; d++) if (claim(d)) after++;
  console.log(`clock 30 days ahead: ${ahead} rewards early, and ${after} on those days once they really come`);
  const left = COSMETICS.filter((c) => c.reward && !ownsCosmetic(c.id, c.price));
  check(left.every((c) => rewardsUntil(c.id) !== null), 'something locked cannot be won');
  console.log(`cash ₺${cash} in ${step} rewards, ${freeRepairs()} free repairs, trial waiting: ${trialAhead()?.vehicle ?? 'none'}, exclusive items left: ${left.length}`);
  const repairs = freeRepairs();
  check(!payRepair(10) && freeRepairs() === repairs, 'a scratch used up a free repair');
  check(!repairs || (payRepair(120) && freeRepairs() === repairs - 1), 'a free repair did not pay');
  console.log(broken.length ? `BROKEN:\n${broken.join('\n')}` : 'all promises kept');
}
