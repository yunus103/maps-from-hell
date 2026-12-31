import type { L10n, OrderOffer, Place } from '../types';
import type { JobRule } from './contract';
import type { BoardCtx } from './director';
import { ITEMS, buildMissionOffer } from '../orders';
import { CUSTOMER_NAMES, portraitOf } from '../customers';
import { carries, activeVehicle } from '../vehicles';
import { rankPowers } from '../progression';
import { districtAt } from '../../world/districtMap';
import { customerWeight, pickRested, pickWeighted } from '../jobHistory';
import { readNumber, writeJSON } from '../../storage';

// The big job (GDD §2.0.4, rank Sokakların Kurdu): one card a shift that is hard on purpose and pays three times what
// the others on the board do. Made of the board's own items and the vehicle jobs' rules. None of it touches how often
// YOLDAŞ lies.

const PAY = 3; // × the mean fare of the ordinary offers next to it
const PAY_STEP = 10; // ₺
const FROM_ORDER = 1; // orders already started: never the shift's first board, which may be a finale
const VISIT_WAIT = 2; // orders after which it no longer waits for a board without the week's own visit
const LATEST = 0.6; // clock01: later than this the shift could end on the way
const PICKUPS = 4; // nearest shops tried
const KEY = 'mfh.bigjobs.v1'; // index of the next one: all of them before any comes back

interface BigJob {
  id: string;
  item: string; // ITEMS id
  why: L10n; // on the card: what makes it hard
  yoldas: L10n; // what she says when it is taken
  rule: JobRule;
  route: [number, number]; // m, car → pickup → door
  time: number; // × the usual time budget
  cross?: boolean; // only to a door in another district
  upset?: boolean; // YOLDAŞ is angry from the start
}

const l = (tr: string, en: string): L10n => ({ tr, en });

const JOBS: BigJob[] = [
  {
    id: 'rakip', item: 'documents', rule: { kind: 'plain' }, route: [1100, 1900], time: 0.6, upset: true,
    why: l('Rakip navigasyonun ofisine. YOLDAŞ duydu, küplere bindi.', "To the rival map app's office. YOLDAŞ heard, and she's fuming."),
    yoldas: l('Rakibin ofisine mi gidiyoruz? Bunu da mı yapacaktın lan bana?', "We're going to the competition? You'd do that to me, you rat?"),
  },
  {
    id: 'omlet', item: 'eggs', rule: { kind: 'plain' }, route: [1700, 2900], time: 0.8, cross: true,
    why: l('Otuz yumurta, iki semt, sıfır omlet.', 'Thirty eggs, two districts, zero omelettes.'),
    yoldas: l('Yumurtaları ben sayarım, sen yola bak. Yirmi dokuz... Şaka yaptım ya, korkma.', "I'll count the eggs, you watch the road. Twenty-nine… Just kidding."),
  },
  {
    id: 'derbi', item: 'tv', rule: { kind: 'timeAttack' }, route: [1100, 1900], time: 0.65,
    why: l('Derbi başlamak üzere, televizyon daha sende.', "The derby's about to kick off, and you've still got their TV."),
    yoldas: l('Gol olursa ben sana söylerim. Kim attı bilmem ama.', "If there's a goal, I'll tell you. I'll make up who scored."),
  },
  {
    id: 'nikah', item: 'wedding_cake', rule: { kind: 'deadline' }, route: [1000, 1700], time: 0.8,
    why: l('Dört katlı pasta. Süre biterse nikâh da bitmiş olur.', 'A four-tier cake. When the time runs out, so does the wedding.'),
    yoldas: l('Damatla iddiaya girdim, bu pasta sağlam gitmez dedim. Kaybettirme bana.', "I've a bet on with the groom that the cake won't make it. Just so you know."),
  },
  {
    id: 'kedi', item: 'cat', rule: { kind: 'quiet' }, route: [1500, 2600], time: 0.85,
    why: l('Yol uzun. Kornadan nefret ediyor, senden de.', 'Long road. Hates the horn. Hates you more.'),
    yoldas: l('Arkadan biri tıslıyo. Sen değilsin di mi?', "Somebody's hissing back there. Is that you or the cat?"),
  },
];

export const bigJob = (offer: OrderOffer): BigJob | undefined => {
  const m = offer.mission;
  return m?.kind === 'big' ? JOBS.find((j) => j.id === m.job) : undefined;
};

function build(ctx: BoardCtx, j: BigJob, used: Set<number>): OrderOffer | null {
  const g = ctx.graph;
  const item = ITEMS.find((i) => i.id === j.item)!;
  if (!carries(activeVehicle(), item)) return null;
  const at = g.sample(ctx.from.edge, ctx.from.t);
  const district = (p: Place) => districtAt(p.x, p.z);
  const near = (p: Place) => Math.hypot(p.x - at.x, p.z - at.z);
  const pickups = g.openPlaces
    .filter((p) => p.kind === 'shop' && p.shop === item.shop && !used.has(p.id))
    .sort((a, b) => near(a) - near(b)).slice(0, PICKUPS);
  while (pickups.length) {
    const pickup = pickups.splice(Math.floor(ctx.rand() * pickups.length), 1)[0];
    const doors = g.openPlaces.filter((p) => p.kind === 'home' && !used.has(p.id) && (!j.cross || district(p) !== district(pickup))
      && g.placeDist(pickup, p) <= j.route[1]);
    for (let tries = 0; tries < 8 && doors.length; tries++) {
      const door = pickRested(doors, ctx.rand);
      doors.splice(doors.indexOf(door), 1);
      const offer = buildMissionOffer(g, ctx.from, item, pickup, door, ctx.mods, PAY, j.time);
      if (offer.routeLength >= j.route[0] && offer.routeLength <= j.route[1]) return offer;
    }
  }
  return null;
}

// `shown`: this shift had its big job. `visit`: the week's regular is on this board, so the two would compete.
export function bigJobOffer(ctx: BoardCtx, shown: boolean, visit: boolean): OrderOffer | null {
  if (shown || !rankPowers(ctx.rank).bigJob || ctx.orders < FROM_ORDER || ctx.clock01 > LATEST || (visit && ctx.orders < VISIT_WAIT)) return null;
  const plain = ctx.offers.filter((o) => !o.mission);
  if (!plain.length) return null;
  const used = new Set(ctx.offers.flatMap((o) => [o.pickup.id, o.dropoff.id]));
  const first = Math.abs(Math.trunc(readNumber(KEY)));
  for (let k = 0; k < JOBS.length; k++) {
    const j = JOBS[(first + k) % JOBS.length];
    const offer = build(ctx, j, used);
    if (!offer) continue;
    writeJSON(KEY, first + k + 1);
    const names = CUSTOMER_NAMES.filter((n) => !ctx.offers.some((o) => o.customer?.en === n.en)); // no twins on a board
    const customer = pickWeighted(names, (n) => customerWeight(n.en), ctx.rand);
    const fare = (PAY * plain.reduce((sum, o) => sum + o.baseFare, 0)) / plain.length;
    return {
      ...offer, baseFare: Math.round(fare / PAY_STEP) * PAY_STEP, customer, customerPortrait: portraitOf(customer), note: j.why,
      mission: { kind: 'big', job: j.id },
    };
  }
  return null;
}
