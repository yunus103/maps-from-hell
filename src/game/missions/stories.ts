import type { ActiveOrder, CustomerPortrait, DeliveryResult, ItemDef, L10n, OrderOffer, Place, RoadGraph, ShiftModifiers } from '../types';
import type { CutsceneBeat, CutsceneDef, CutsceneTemplate, RegularId, SpecialId } from './contract';
import type { BoardCtx } from './director';
import { ITEMS, buildMissionOffer } from '../orders';
import { career, careerShifts, discover } from '../progression';
import { readJSON, writeJSON } from '../../storage';
import { anchorById, anchorsByType } from '../../world/tiles/anchors';
import { districtTuning } from './tuning';

// Regulars (three visits each) and the specials their last visit unlocks. Offers are built with orders.ts
// buildMissionOffer and carry a `mission` tag; the director puts them on the board in place of slot A.

const KEY = 'mfh.stories.v1';
const VISITS = 3;
const REGULAR_CHANCE = 0.4; // per board, from the shift's 2nd delivery
const REGULAR_PAY = 1.2;
const HATIR_TIP = 30; // ₺ on top of a delivered regular visit
const SPECIAL_TIME = 0.85;
const SPECIAL_SAME_SHIFT = 0.6; // clock01 before which a special unlocked this shift may still show up
const NEAR_SHOPS = 3; // a regular's pickup shop is one of the nearest few that fit

const l = (tr: string, en: string): L10n => ({ tr, en });
const beat = (speaker: string, label: L10n, line: L10n, role?: string): CutsceneBeat => (role ? { speaker, label, line, role } : { speaker, label, line });

// ---------- Cast ----------
const NERMIN = l('Nermin Teyze', 'Auntie Nermin');
const RIZA = l('Rıza Dayı', 'Uncle Rıza');
const SINAN = l('Sinan', 'Sinan');
const EMIR = l('Emir', 'Emir');
const FAN = l('Taraftar', 'Fan');
const ELIF = l('Elif', 'Elif');
const YOLDAS = l('YOLDAŞ', 'YOLDAŞ');
const FISHMONGER = l('Balıkçı', 'Fishmonger');
const SEVGI = l('Sevgi Hanım', 'Mrs Sevgi');
const SEVGI_PHONE = l('Sevgi Hanım (telefonda)', 'Mrs Sevgi (on the phone)');

// ---------- Regulars ----------
interface Visit { item: string; template: CutsceneTemplate; line: L10n; note?: L10n }
interface RegularDef {
  id: RegularId;
  slot: string; // RegularAnchor slot
  atShop: boolean; // the regular's place is the pickup (else the dropoff)
  speaker: string;
  label: L10n;
  portrait: CustomerPortrait;
  archetype: string;
  finale: SpecialId;
  visits: Visit[];
}

const REGULARS: RegularDef[] = [
  {
    id: 'nermin', slot: 'regular_1', atShop: false, speaker: 'nermin', label: NERMIN, portrait: 'aunt', archetype: 'teyze', finale: 'torun',
    visits: [
      {
        item: 'groceries', template: 'balcony',
        line: l(
          'Asansör bozuk evladım, sepeti sarkıtıyorum. Sen yenisin galiba? Çay içersin di mi? İçmez misin… Peki, aceleniz var sizin.',
          "The lift's broken, dear, I'm lowering the basket. You're new, aren't you? You'll have some tea, won't you? No?… All right, you young ones are always in a hurry.",
        ),
        note: l('Torunum geliyor hafta sonu, dolap boş kalmasın.', "My grandson's coming at the weekend, the fridge can't be empty."),
      },
      {
        item: 'baklava', template: 'door',
        line: l('Gene mi sen? Oh, iyi. Emir baklavayı çok sever, hafta sonu geliyor.', "You again? Oh, good. Emir loves baklava, he's coming at the weekend."),
      },
      {
        item: 'medicine', template: 'door',
        line: l(
          'Tansiyon ilacım bitmiş… Emir aradı, bu hafta da gelemiyormuş. Neyse. Sağ ol evladım.',
          "My blood pressure pills ran out… Emir called, he can't make it this week either. Never mind. Thank you, dear.",
        ),
      },
    ],
  },
  {
    id: 'riza', slot: 'regular_5', atShop: true, speaker: 'mechanic', label: RIZA, portrait: 'uncle', archetype: 'amca', finale: 'mac_gunu',
    visits: [
      {
        item: 'lahmacun', template: 'shopfront',
        line: l(
          'Sen misin yeni çocuk? Al bakalım, sıcak sıcak götür. Soğutursan bu kapıdan bir daha giremezsin.',
          "So you're the new kid? Here, take it while it's hot. Let it go cold and you never come through this door again.",
        ),
      },
      {
        item: 'pide', template: 'shopfront',
        line: l('Aa gene mi sen? Hızlısın bak, sevdim. Pazar sana iş var, haberin olsun.', "Oh, you again? You're quick, I like that. I've got a job for you on Sunday, mind."),
      },
      {
        item: 'lahmacun', template: 'shopfront',
        line: l(
          'Pazar maç var. Kırk lahmacun. Kırk! Senin araba kaldırır mı onu? Kaldırır kaldırır.',
          'Match on Sunday. Forty lahmacun. Forty! Can your car even carry that? Course it can.',
        ),
      },
    ],
  },
  {
    id: 'sinan', slot: 'regular_2', atShop: false, speaker: 'customer_m', label: SINAN, portrait: 'office', archetype: 'business', finale: 'teklif',
    visits: [
      {
        item: 'bouquet', template: 'door',
        line: l('Kardeşim, sence papatya mı daha romantik, gül mü? …Boş ver, sağ ol.', "Mate, what's more romantic, daisies or roses? …Never mind, thanks."),
      },
      {
        item: 'cake', template: 'door',
        line: l("Üstüne 'Evlen benimle' yazdırdım. Çok mu? Çok mu ya? Tamam, çok.", "I had 'Marry me' written on top. Too much? Is it too much? OK, it's too much."),
      },
      {
        item: 'tea_glasses', template: 'door',
        line: l(
          'Yarın annesiyle tanışıyorum. Boş gitmeyeyim dedim. Saçma mı?',
          "I'm meeting her mother tomorrow. Didn't want to turn up empty-handed. Is that silly?",
        ),
      },
    ],
  },
];
const regularDef = (id: RegularId): RegularDef => REGULARS.find((r) => r.id === id)!;

// ---------- Specials ----------
const special = (id: string, pkg: ItemDef['package'], shop: ItemDef['shop'], icon: string, tr: string, en: string, fragility?: number): ItemDef =>
  ({ id, name: { tr, en }, icon, package: pkg, shop, ...(fragility ? { fragility } : {}) });

interface SpecialDef {
  id: SpecialId;
  item: ItemDef;
  customer: L10n;
  portrait: CustomerPortrait;
  accept?: Omit<CutsceneDef, 'id'>;
  pickup?: Omit<CutsceneDef, 'id'>;
  arrival: Omit<CutsceneDef, 'id'>;
  hint: L10n;
}

const SPECIALS: Record<SpecialId, SpecialDef> = {
  torun: {
    id: 'torun',
    item: special('sp_borek', 'fragile', 'bakery', '🥧', 'Börek tepsisi', 'Tray of börek', 1.1),
    customer: NERMIN, portrait: 'aunt',
    accept: {
      template: 'incar',
      beats: [beat('nermin', NERMIN, l(
        'Emir vapurla geliyormuş! Börek yaptım, sıcak sıcak iskeleye yetiştir, sürpriz olsun!',
        "Emir's coming on the ferry! I made börek, get it to the pier while it's hot, it's a surprise!",
      ))],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_iskele', cast: { passenger: 'genc_m' }, maxSeconds: 9,
      beats: [
        beat('customer_m', EMIR, l(
          'Babaannem mi gönderdi bunu? Sen her hafta ona mı gidiyorsun? Sağ ol abi, gerçekten.',
          'Grandma sent this? You go round to hers every week? Thanks, man. Really.',
        ), 'passenger'),
        beat('nermin', NERMIN, l('Verdin mi? Ağladı mı? Ağlamadıysa söyleme bana.', "Did you give it to him? Did he cry? If he didn't, don't tell me.")),
      ],
    },
    hint: l("Nermin Teyze'nin torunu bu hafta geliyormuş.", "Auntie Nermin's grandson is coming this week."),
  },
  mac_gunu: {
    id: 'mac_gunu',
    item: special('sp_lahmacun40', 'heavy', 'lahmacun', '🫓', "40'lık lahmacun", 'Forty lahmacun'),
    customer: RIZA, portrait: 'uncle',
    pickup: {
      template: 'shopfront', cast: { shopkeeper: 'amca' },
      beats: [beat('mechanic', RIZA, l(
        'Kırk tane, saydım. Bir eksik çıkarsa senden bilirim. Hadi bas!',
        "Forty, I counted. If one's missing, it's on you. Go on, step on it!",
      ), 'shopkeeper')],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_kartal', cast: { friend: 'genc_m' }, maxSeconds: 9,
      beats: [
        beat('customer_m', FAN, l('Kırk mı bu? Otuz dokuz var abi. Neyse, Allah razı olsun!', "Forty? There's thirty-nine here, mate. Whatever, bless you!"), 'friend'),
        beat('mechanic', RIZA, l(
          'Bir tanesini sen mi yedin? Yediysen helal olsun, yorulmuşsundur.',
          "Did you eat one? If you did, good on you, you'd earned it.",
        )),
      ],
    },
    hint: l("Yarın Rıza Dayı'nın sana bir işi var…", 'Uncle Rıza has a job for you tomorrow…'),
  },
  teklif: {
    id: 'teklif',
    item: special('sp_ring', 'fragile', null, '💍', 'Yüzük kutusu', 'Ring box', 1.3),
    customer: SINAN, portrait: 'office',
    accept: {
      template: 'incar', maxSeconds: 8,
      beats: [
        beat('customer_m', SINAN, l(
          'Abi yüzüğü evde unuttum! Barbaros\'tayım, Elif de geliyor, uçarak gel!',
          "Mate, I left the ring at home! I'm at Barbaros, Elif's on her way, fly!",
        )),
        beat('yoldas', YOLDAS, l('Evlilik. Peki. Ben de buradayım ama, soran yok.', "Marriage. Fine. I'm here too, you know. Not that anyone asks.")),
      ],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_barbaros_view', maxSeconds: 10,
      extraMarks: [
        { role: 'sinan', dx: 1.2, dz: 1.5, heading: Math.PI, archetype: 'business' },
        { role: 'elif', dx: 2.2, dz: 1.5, heading: Math.PI, archetype: 'kadin' },
      ],
      beats: [
        beat('customer_m', SINAN, l('Geldin mi? Yüzük sende mi? Sende mi?!', "You're here? Have you got the ring? Have you got it?!"), 'sinan'),
        beat('customer_f', ELIF, l('Evet! Evet tabii ki! …Kurye de mi geldi?', 'Yes! Of course, yes! …Did the courier come too?'), 'elif'),
        beat('yoldas', YOLDAS, l('Ağlamıyorum. Ekranım terledi.', "I'm not crying. My screen is sweating.")),
      ],
    },
    hint: l('Sinan bir şeyler planlıyor. Büyük bir şey.', "Sinan's planning something. Something big."),
  },
  pazarlik: {
    id: 'pazarlik',
    item: special('sp_fish', 'fragile', null, '🐟', 'Buzda taze balık', 'Fresh fish on ice', 1.1),
    customer: SEVGI, portrait: 'woman',
    pickup: {
      template: 'spot', anchor: 'A_cut_balikpazari', cast: { fishmonger: 'amca', customer: 'kadin' }, maxSeconds: 10,
      beats: [
        beat('mechanic', FISHMONGER, l('Hamsi bugün yüz elli abi, pazarlık yok.', "Anchovies are a hundred and fifty today, mate. No haggling."), 'fishmonger'),
        beat('customer_f', SEVGI_PHONE, l('Yüz yirmi de, bırakır.', "Say a hundred and twenty, he'll take it."), 'customer'),
        beat('mechanic', FISHMONGER, l('Yüz yirmi mi? Tezgâhı da al bari.', 'A hundred and twenty? Why not take the stall too?'), 'fishmonger'),
        beat('mechanic', FISHMONGER, l('Tamam, yüz otuz, senin hatırına.', 'Fine, a hundred and thirty. For your sake.'), 'fishmonger'),
      ],
    },
    arrival: {
      template: 'door', cast: { customer: 'kadin' },
      beats: [beat('customer_f', SEVGI, l(
        'Yüz otuza mı aldın? Valla aferin, ben yüz kırk verecektim.',
        'You got it for a hundred and thirty? Well done, I was going to pay a hundred and forty.',
      ), 'customer')],
    },
    hint: l("Balık Pazarı'nda biri seni soruyormuş.", 'Someone at the Fish Market was asking about you.'),
  },
};
const SPECIAL_ORDER: SpecialId[] = ['torun', 'mac_gunu', 'teklif', 'pazarlik'];

// ---------- Persistence ----------
interface Unlocked { id: SpecialId; shift: number } // shift: careerShifts() when unlocked
interface Save { visits: Record<RegularId, number>; unlocked: Unlocked[]; done: SpecialId[] }

const isSpecial = (v: unknown): v is SpecialId => typeof v === 'string' && SPECIAL_ORDER.includes(v as SpecialId);
const visitCount = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? Math.min(VISITS, Math.max(0, Math.floor(v))) : 0);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  const visits = { nermin: visitCount(v?.visits?.nermin), riza: visitCount(v?.visits?.riza), sinan: visitCount(v?.visits?.sinan) };
  const done = Array.isArray(v?.done) ? v.done.filter(isSpecial) : [];
  const unlocked = Array.isArray(v?.unlocked)
    ? v.unlocked.filter((u): u is Unlocked => !!u && isSpecial(u.id) && typeof u.shift === 'number' && !done.includes(u.id))
    : [];
  return { visits, unlocked, done };
}

let save = read();
const persist = () => writeJSON(KEY, save);

// Specials waiting to be played, in unlock order; pazarlık opens with rank 1.
function pending(rank: number): Unlocked[] {
  const list = save.unlocked.filter((u) => !save.done.includes(u.id));
  if (rank >= 1 && !save.done.includes('pazarlik') && !list.some((u) => u.id === 'pazarlik')) list.push({ id: 'pazarlik', shift: -1 });
  return list;
}

// ---------- Places ----------
const placeById = (g: RoadGraph, id: number): Place | undefined => g.places.find((p) => p.id === id);

function regularPlace(g: RoadGraph, slot: string): Place | undefined {
  const r = anchorsByType('regular').find((a) => a.slot === slot);
  const t = r && anchorById(r.target);
  return t && (t.type === 'door' || t.type === 'pickup') ? placeById(g, t.place) : undefined;
}

// The order place closest to a cutscene spot.
function spotPlace(g: RoadGraph, anchorId: string): Place | undefined {
  const a = anchorById(anchorId);
  if (!a) return undefined;
  let best: Place | undefined;
  let bestD = Infinity;
  for (const p of g.places) {
    if (p.kind !== 'home' && p.kind !== 'shop') continue;
    const d = Math.hypot(p.x - a.p[0], p.z - a.p[2]);
    if (d < bestD) [best, bestD] = [p, d];
  }
  return best;
}

// A place of the kind (and shop tag) a normal leg away from `from`: one of the nearest few in range, else the one
// closest to the shortest normal leg.
function legFrom(g: RoadGraph, from: Place, kind: 'home' | 'shop', tag: string | null, used: Set<number>, rand: () => number): Place | undefined {
  const t = districtTuning();
  const list = g.places
    .filter((p) => p.kind === kind && (!tag || p.shop === tag) && p !== from && !used.has(p.id))
    .map((p) => ({ p, d: g.placeDist(from, p) }))
    .sort((a, b) => a.d - b.d);
  const fit = list.filter((c) => c.d >= t.minDropoff && c.d <= t.deliveryMax).slice(0, NEAR_SHOPS);
  if (fit.length) return fit[Math.floor(rand() * fit.length)].p;
  return list.sort((a, b) => Math.abs(a.d - t.minDropoff) - Math.abs(b.d - t.minDropoff))[0]?.p;
}

const usedPlaces = (ctx: BoardCtx): Set<number> => new Set(ctx.offers.flatMap((o) => [o.pickup.id, o.dropoff.id]));
const itemById = (id: string): ItemDef => ITEMS.find((i) => i.id === id)!;

// ---------- Offers ----------
function buildRegular(ctx: BoardCtx, r: RegularDef, used: Set<number>): OrderOffer | null {
  const visit = save.visits[r.id];
  const v = r.visits[visit];
  const item = itemById(v.item);
  const own = regularPlace(ctx.graph, r.slot);
  if (!own || used.has(own.id)) return null;
  const other = r.atShop ? legFrom(ctx.graph, own, 'home', null, used, ctx.rand) : legFrom(ctx.graph, own, 'shop', item.shop, used, ctx.rand);
  if (!other) return null;
  const [pickup, dropoff] = r.atShop ? [own, other] : [other, own];
  const offer = buildMissionOffer(ctx.graph, ctx.from, item, pickup, dropoff, ctx.mods, REGULAR_PAY);
  return {
    ...offer, customer: r.label, customerPortrait: r.portrait, mission: { kind: 'regular', regular: r.id, visit },
    ...(v.note ? { note: v.note } : {}),
  };
}

export function regularOffer(ctx: BoardCtx): OrderOffer | null {
  if (ctx.shiftIndex === 0 || ctx.deliveries < 1 || ctx.regularDone || ctx.rand() >= REGULAR_CHANCE) return null;
  const used = usedPlaces(ctx);
  // Least progress first, ties in random order.
  const order = REGULARS.filter((r) => save.visits[r.id] < VISITS)
    .map((r) => ({ r, k: save.visits[r.id] + ctx.rand() * 0.5 }))
    .sort((a, b) => a.k - b.k);
  for (const { r } of order) {
    const o = buildRegular(ctx, r, used);
    if (o) return o;
  }
  return null;
}

function specialPlaces(ctx: BoardCtx, id: SpecialId, used: Set<number>): [Place, Place] | null {
  const g = ctx.graph;
  const free = (p: Place | undefined) => (p && !used.has(p.id) ? p : undefined);
  let pickup: Place | undefined;
  let dropoff: Place | undefined;
  if (id === 'pazarlik') {
    pickup = free(spotPlace(g, 'A_cut_balikpazari'));
    dropoff = pickup && legFrom(g, pickup, 'home', null, used, ctx.rand);
  } else {
    const r = REGULARS.find((d) => d.finale === id)!;
    pickup = free(regularPlace(g, r.slot));
    dropoff = free(spotPlace(g, SPECIALS[id].arrival.anchor!));
  }
  return pickup && dropoff && pickup !== dropoff ? [pickup, dropoff] : null;
}

function buildSpecial(ctx: BoardCtx, id: SpecialId, used: Set<number>): OrderOffer | null {
  const s = SPECIALS[id];
  const places = specialPlaces(ctx, id, used);
  if (!places) return null;
  const offer = buildMissionOffer(ctx.graph, ctx.from, s.item, places[0], places[1], ctx.mods, 1, SPECIAL_TIME);
  // Fixed pay ₺180–250 in steps of 10; no tip (stars still count).
  const pay = 180 + Math.floor(ctx.rand() * 8) * 10;
  return { ...offer, baseFare: pay, tipMax: 0, customer: s.customer, customerPortrait: s.portrait, mission: { kind: 'special', special: id } };
}

export function specialOffer(ctx: BoardCtx): OrderOffer | null {
  if (ctx.specialDone) return null;
  const used = usedPlaces(ctx);
  for (const u of pending(ctx.rank)) {
    if (ctx.shiftIndex <= u.shift && ctx.clock01 >= SPECIAL_SAME_SHIFT) continue;
    const o = buildSpecial(ctx, u.id, used);
    if (o) return o;
  }
  return null;
}

// A regular / special order was delivered (any result: a ruined one comes back later).
export function onStoryDelivered(offer: OrderOffer, result: DeliveryResult): void {
  const m = offer.mission;
  if (!m || result.ruined) return;
  if (m.kind === 'regular') {
    if (save.visits[m.regular] !== m.visit) return;
    save.visits[m.regular] = m.visit + 1;
    // The shift adds result.tip to the wallet right after this call.
    result.tip += HATIR_TIP;
    discover('story', `${m.regular}_${m.visit + 1}`);
    const finale = regularDef(m.regular).finale;
    if (m.visit + 1 === VISITS && !save.unlocked.some((u) => u.id === finale)) save.unlocked.push({ id: finale, shift: careerShifts() });
    persist();
  } else if (m.kind === 'special' && !save.done.includes(m.special)) {
    save.done.push(m.special);
    save.unlocked = save.unlocked.filter((u) => u.id !== m.special);
    discover('story', m.special);
    persist();
  }
}

// ---------- Cutscenes ----------
function visitScene(offer: OrderOffer, at: 'pickup' | 'arrival'): CutsceneDef | null {
  const m = offer.mission;
  if (m?.kind !== 'regular') return null;
  const r = regularDef(m.regular);
  const v = r.visits[m.visit];
  if (!v || (at === 'pickup') !== (v.template === 'shopfront')) return null;
  return regularScene(r, m.visit);
}

function regularScene(r: RegularDef, visit: number): CutsceneDef {
  const v = r.visits[visit];
  const role = v.template === 'shopfront' ? 'shopkeeper' : 'customer';
  return { id: `${r.id}_${visit + 1}`, template: v.template, cast: { [role]: r.archetype }, beats: [beat(r.speaker, r.label, v.line, role)] };
}

// Dev console (ui/cutscene.ts __cs): every story cutscene by id, e.g. nermin_1, riza_3, teklif_accept, pazarlik_pickup.
export function devScenes(): Record<string, CutsceneDef> {
  const out: Record<string, CutsceneDef> = {};
  for (const r of REGULARS) r.visits.forEach((_, i) => (out[`${r.id}_${i + 1}`] = regularScene(r, i)));
  for (const id of SPECIAL_ORDER) {
    for (const at of ['accept', 'pickup', 'arrival'] as const) {
      const scene = SPECIALS[id][at];
      if (scene) out[`${id}_${at}`] = { id: `${id}_${at}`, ...scene };
    }
  }
  return out;
}

function specialScene(offer: OrderOffer, at: 'accept' | 'pickup' | 'arrival'): CutsceneDef | null {
  const m = offer.mission;
  if (m?.kind !== 'special') return null;
  const scene = SPECIALS[m.special][at];
  return scene ? { id: `${m.special}_${at}`, ...scene } : null;
}

export function storyAccept(offer: OrderOffer): CutsceneDef | null {
  return specialScene(offer, 'accept');
}

export function storyPickup(order: ActiveOrder): CutsceneDef | null {
  return visitScene(order.offer, 'pickup') ?? specialScene(order.offer, 'pickup');
}

export function storyArrival(order: ActiveOrder): CutsceneDef | null {
  return visitScene(order.offer, 'arrival') ?? specialScene(order.offer, 'arrival');
}

// A regular who sends from their own shop (Rıza): someone else opens the dropoff door.
export function sentByShop(offer: OrderOffer): boolean {
  const m = offer.mission;
  return m?.kind === 'regular' && regularDef(m.regular).atShop;
}

// End-of-shift teaser: a waiting special first, else the next visit of the most advanced regular.
const REGULAR_HINT: Record<RegularId, L10n> = {
  nermin: SPECIALS.torun.hint,
  riza: SPECIALS.mac_gunu.hint,
  sinan: SPECIALS.teklif.hint,
};

export function nextHint(): L10n | null {
  const waiting = pending(career().rank.index)[0];
  if (waiting) return SPECIALS[waiting.id].hint;
  const next = REGULARS.filter((r) => save.visits[r.id] > 0 && save.visits[r.id] < VISITS)
    .sort((a, b) => save.visits[b.id] - save.visits[a.id])[0];
  return next ? REGULAR_HINT[next.id] : null;
}

// Modifiers for the length of a story order: numbers multiply, booleans OR.
export function storyMods(offer: OrderOffer): Partial<ShiftModifiers> {
  return offer.mission?.kind === 'special' && offer.mission.special === 'teklif' ? { lieChanceMul: 1.5 } : {};
}

// Dev console: set story progress, e.g. devStories({ nermin: 3, riza: 2 }) or devStories({ unlocked: ['teklif'] }) or
// devStories({ reset: true }). Unlocked specials show from the next board. Returns the saved state.
export function devStories(state: Partial<Record<RegularId, number>> & { unlocked?: SpecialId[]; done?: SpecialId[]; reset?: boolean }): Save {
  if (state.reset) save = { visits: { nermin: 0, riza: 0, sinan: 0 }, unlocked: [], done: [] };
  for (const r of REGULARS) if (state[r.id] !== undefined) save.visits[r.id] = visitCount(state[r.id]);
  if (state.done) save.done = state.done.filter(isSpecial);
  if (state.unlocked) save.unlocked = state.unlocked.filter(isSpecial).map((id) => ({ id, shift: -1 }));
  save.unlocked = save.unlocked.filter((u) => !save.done.includes(u.id));
  persist();
  return save;
}
