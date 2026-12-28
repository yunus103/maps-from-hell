// Checks the plan of YOLDAŞ's updates and the card offers over made-up careers (no driving): groups, forbidden pairs,
// stacking, no repeat before all had their turn, cards by rank, a new rank's card in its first pick, the carried card.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/cardSim.ts')).run();await s.close()})"
import { PERKS } from '../src/game/perks';
import { cardRankIndex } from '../src/game/progression';
import { seededRandom } from '../src/game/shift';
import type { UpdateDef, UpdateId } from '../src/game/types';
import { UPDATES, canStack, cardById, cardChoices, installCard, nextUpdate } from '../src/game/updates';
import { weekRule } from '../src/game/week';

const CAREERS = 200;
const WEEKS = 12; // the first five are the demo's 19 shifts
const RETRY = 0.15; // a missed week is driven again

export function run() {
  const all = UPDATES.filter((u) => u.family === 'update').map((u) => u.id);
  const bad: string[] = [];
  const check = (ok: boolean, what: string) => { if (!ok && !bad.includes(what)) bad.push(what); };
  let firstRepeat = Infinity;
  let shortestGap = Infinity;
  let slowest = 0;
  const firsts = new Map<UpdateId, number>();
  const offered = new Map<UpdateId, number>();
  let carried = 0;
  let missedWeeks = 0;
  for (let c = 0; c < CAREERS; c++) {
    const rand = seededRandom(c + 1);
    const retry = c % 2 ? RETRY : 0; // every other career never misses a week: these must not repeat in 19 shifts
    let seen: UpdateId[] = [];
    const order: UpdateId[] = [];
    let lastCards: UpdateDef[] = [];
    let promoted = false;
    for (let week = 1, played = 0; played < WEEKS; played++) {
      let held: UpdateId[] = [];
      let cards: UpdateDef[] = [];
      const rank = Math.min(week - 1, 5);
      for (let shift = 1; shift <= weekRule(week).shifts; shift++) {
        const t0 = performance.now();
        const next = nextUpdate({ week, shift }, held, seen, rand);
        slowest = Math.max(slowest, performance.now() - t0);
        check(next.held[next.held.length - 1] === next.id && next.held.length === Math.min(shift, 3), 'the held list is wrong');
        check(next.held.every((a, i) => next.held.slice(i + 1).every((b) => canStack(a, b))), 'two that cannot stack');
        ({ held, seen } = next);
        const before = order.lastIndexOf(next.id);
        if (before >= 0) {
          shortestGap = Math.min(shortestGap, order.length - before);
          if (!retry) firstRepeat = Math.min(firstRepeat, order.length + 1);
        }
        if (!order.length) firsts.set(next.id, (firsts.get(next.id) ?? 0) + 1);
        order.push(next.id);
        if (shift === 1 && rank >= 2 && lastCards.length) {
          cards = [lastCards[Math.floor(rand() * lastCards.length)]];
          carried++;
        }
        for (let pick = 0; pick < (shift === 1 ? 2 : 1); pick++) {
          const first = shift === 1 && pick === 0 && rank > 0;
          const list = cardChoices(cards, (id) => cardRankIndex(id) <= rank, rand, (id) => first && cardRankIndex(id) === rank);
          check(list.length === 3, `rank ${rank}: only ${list.length} cards to pick from`);
          check(new Set(list).size === list.length, 'the same card twice');
          check(list.every((x) => cardRankIndex(x.id) <= rank), 'a locked card offered');
          check(list.every((x) => !cards.includes(x)), 'a held card offered again');
          check(list.every((x) => !x.upgradeOf || cards.some((h) => h.id === x.upgradeOf)), 'a stronger form without its base');
          check(list.every((x) => !cards.some((h) => h.upgradeOf === x.id)), 'a base offered beside its stronger form');
          // Rank 4 opens a card and a stronger form; the last rank opens none.
          const opens = PERKS.some((p) => cardRankIndex(p.id) === rank && !p.upgradeOf && !cards.includes(p));
          if (first && promoted && opens) check(list.some((x) => cardRankIndex(x.id) === rank), `no new card after the promotion to rank ${rank}`);
          for (const x of list) offered.set(x.id, (offered.get(x.id) ?? 0) + 1);
          cards = installCard(cards, list[Math.floor(rand() * list.length)]);
        }
      }
      lastCards = cards;
      promoted = rand() >= retry;
      if (promoted) week++;
      else missedWeeks++;
    }
    if (!retry) check(new Set(order.slice(0, all.length)).size === all.length, 'not all 19 in the first 19 shifts');
  }
  console.log(`${CAREERS} careers of ${WEEKS} weeks (${missedWeeks} missed and driven again); ${all.length} updates, ${PERKS.length} cards`);
  console.log(`first repeat at shift ${firstRepeat}; the closest an update came back: ${shortestGap} shifts later; slowest plan ${slowest.toFixed(1)} ms; ${carried} cards carried over`);
  console.log(`first ever: ${[...firsts].map(([id, n]) => `${id} ${n}`).join(', ')}`);
  console.log(`offers: ${PERKS.map((p) => `${p.id} ${offered.get(p.id) ?? 0}`).join(', ')}`);
  console.log(`never offered: ${PERKS.filter((p) => !offered.has(p.id)).map((p) => cardById(p.id).name.en).join(', ') || 'none'}`);
  console.log(bad.length ? `PROBLEMS:\n  ${bad.join('\n  ')}` : 'no rule broken');
}
