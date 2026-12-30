// Garaj: a live 3D garage. The vehicle stands on a full-screen stage (garageStage.ts) and the UI frames it: category
// rail, item strip, detail panel. The dealer sells vehicles, the rest is for the one in use: its parts (engine, tyres,
// body) and the cosmetics. Selecting anything tries it on the car at once; only buying or equipping keeps it,
// and leaving the category, switching vehicles or closing goes back to the equipped loadout. An overlay above the
// screens layer, opened from the title and shift-end screens, or by stopping at a garage/dealer place mid-shift
// (main pauses the shift).
import './garage.css';
import type { ItemDef, L10n } from '../game/types';
import type { GarageTab } from '../game/garageStop';
import { onLangChange, tx } from '../game/lang';
import {
  PARTS, PART_MAX, activeVehicleId, buyCosmetic, buyPart, buyVehicle, equip, equipped, onEconomyChange, ownsCosmetic, ownsVehicle,
  partLevels, selectVehicle, walletBalance, type PartId, type PartLevels, type Slot,
} from '../game/economy';
import {
  VEHICLES, activeVehicle, barOf, carries, dealerVehicles, factoryPaint, forSale, partPrice, payOf, withParts, type VehicleDef, type VehicleId,
} from '../game/vehicles';
import { jobsOpenedBy } from '../game/missions/vehicleJobs';
import { cosmeticRank, isCosmeticUnlocked, isGiftCosmetic, onProgressChange } from '../game/progression';
import { COSMETICS, SLOTS, SLOT_NAMES, cosmetic, type CosmeticDef } from '../game/cosmetics';
import { BUILD_STEPS, buildOf, buildParts, type BuildState } from '../game/builds';
import { buildState, colorPending, rewardsUntil, sceneUnseen } from '../game/rewards';
import type { Look } from '../game/garageLook';
import { revEngine, setGarageAudio } from '../audio';
import { hornDown, hornUp, playSfx, type SfxId } from '../sfx';
import { STEP } from './buildSteps';
import { pickColor, sceneFailed, takeFinished, watchAgain, watchUnseen } from './buildWatch';
import { buildSceneOpen } from './buildScene';
import { buildPic, vehiclePic } from './pics';
import { yoldasPic } from './yoldasLook';
import { el, money, pic } from './hud';
import { dressStage, focusStage, mountStage, spitFlames, stageReady, unmountStage } from './garageStage';
import { decimal } from './format';

const t = (en: string, tr: string): L10n => ({ en, tr });
const G = {
  title: t('Garage', 'Garaj'),
  sub: t("Usta Rıza's place. Cash only, no refunds, tea is free.", "Usta Rıza'nın yeri. Sadece nakit, iade yok, çay bedava."),
  sub_road: t('Paused on the road. The customer can wait. Probably.', 'Yolda mola. Müşteri bekler. Herhalde.'),
  wallet: t('Wallet', 'Cüzdan'),
  tab_vehicles: t('Dealer', 'Galeri'),
  speed: t('Speed', 'Hız'),
  grip: t('Grip', 'Yol tutuş'),
  toughness: t('Toughness', 'Dayanıklılık'),
  cargo: t('Cargo', 'Yük'),
  in_use: t('In use', 'Kullanımda'),
  select: t('Drive this', 'Bunu sür'),
  buy: t('Buy · {p}', 'Satın al · {p}'),
  short: t('{p} short', '{p} eksik'),
  locked_at: t('Unlocks at {rank}', '{rank} rütbesinde açılır'),
  gift_at: t('Gift at {rank}', '{rank} rütbesinde hediye'),
  tab_parts: t('Upgrades', 'Modifiye'),
  upgrade: t('Upgrade it', 'Modifiye et'),
  level: t('Level {n}/{max}', 'Seviye {n}/{max}'),
  part_full: t('Maxed out', 'Son seviye'),
  pay_level: t('Every order pays 2% more', 'Her sipariş %2 fazla öder'),
  pay_total: t('Every order pays {n}% more with this car', 'Bu araçla her sipariş %{n} fazla öder'),
  jobs: t('Jobs it opens', 'Açtığı işler'),
  jobs_own: t('Its jobs', 'İşleri'),
  job_pay: t('×{n} pay', '×{n} ücret'),
  finish_order: t('Deliver the current order first', 'Önce eldeki siparişi teslim et'),
  none: t('None', 'Yok'),
  none_rim: t('The tyre’s own rims', 'Lastiğin kendi jantı'),
  none_face: t('As she is', 'Kendi hali'),
  gift_in: t('In {n} rewards', '{n} ödül sonra'),
  gift_next: t('Next daily reward', 'Sıradaki ödül'),
  day_how: t('Not for sale. Finish a shift or the Daily Route on any day and collect that day’s reward: this one is {n} rewards away.', 'Satılık değil. Her gün bir mesai ya da Günün Rotası bitir, o günün ödülünü al. Buna {n} ödül kaldı.'),
  day_next: t('Not for sale. It is the next daily reward: finish a shift or the Daily Route.', 'Satılık değil. Sıradaki günlük ödül bu: bir mesai ya da Günün Rotası bitir.'),
  build_how: t('Not for sale. Finish a shift or the Daily Route on any day and it gets its next part.', 'Satılık değil. Her gün bir mesai ya da Günün Rotası bitir, bir parçası daha takılsın.'),
  build_goal: t('This is where 7 days take it', '7 günde böyle olacak'),
  build_now: t('This is how it stands now', 'Şu anki hali'),
  build_was: t('Day {n}: it looked like this', '{n}. gün böyleydi'),
  build_will: t('Day {n}: it will look like this', '{n}. gün böyle olacak'),
  build_days: t('{n} days', '{n} gün'),
  build_next: t('Next: {part}', 'Sıradaki: {part}'),
  build_day: t('Day {n}: {part}', '{n}. gün: {part}'),
  build_hint: t('Pick a day to see the car then', 'Bir güne bas, o günkü halini gör'),
  color: t('Colour', 'Rengi'),
  color_once: t('You can only pick once now.', 'Artık bir kere seçilir, iyi düşün.'),
  color_until: t('You can change it until the key is yours.', 'Anahtarı alana kadar değiştirebilirsin.'),
  watch: t('Watch what’s new', 'Yeniliği izle'),
  watch_again: t('Watch the last scene', 'Son sahneyi izle'),
  ram_how: t('Hit the traffic and it flies, with little damage to you. While it is on, every vehicle of yours has it.', 'Trafiğe dal, arabalar uçsun, sende hasar az. Takılıyken bütün araçlarında çalışır.'),
  horn_how: t('It sits on the roof of every vehicle of yours. Take it off and the sound goes with it.', 'Bütün araçlarının tavanına takılır. Çıkarırsan sesi de gider.'),
  on: t('On', 'Takılı'),
  equip: t('Equip', 'Tak'),
  take_off: t('Take it off', 'Çıkar'),
  owned: t('Owned', 'Sende'),
  stock: t('Stock', 'Standart'),
  preview: t('Listen', 'Dinle'),
  close: t('Close', 'Kapat'),
  back_road: t('Back to the road', 'Yola dön'),
  foot: t('Money comes from shifts: whatever a shift nets goes into the wallet.', 'Para mesaiden gelir: her mesainin neti cüzdana girer.'),
  try_on: t('Try-on — like it? To the till.', 'Prova — beğendiysen kasaya.'),
  try_own: t('Try-on. It is already yours.', 'Prova. Zaten sende.'),
  try_gift: t('Try-on. Not sold, only won.', 'Prova. Satılmaz, kazanılır.'),
  drag: t('Drag to turn', 'Çevirmek için sürükle'),
  inside: t('Inside view', 'İçeriden görünüş'),
  prev: t('Previous', 'Önceki'),
  next: t('Next', 'Sonraki'),
  no_stage: t('The 3D view didn’t open. The rest works.', '3D görünüm açılmadı. Gerisi çalışıyor.'),
} satisfies Record<string, L10n>;

// What each level is called, per part. The electric SUV has no exhaust and the moto its own guards.
type PartText = { name: L10n; pic: string; levels: { name: L10n; blurb: L10n }[] };
const lv = (en: string, tr: string, enBlurb: string, trBlurb: string) => ({ name: t(en, tr), blurb: t(enBlurb, trBlurb) });
const PART_TEXT: Record<PartId, PartText> = {
  engine: {
    name: t('Engine', 'Motor'), pic: 'engine',
    levels: [
      lv('Drilled exhaust', 'Delik egzoz', 'The whole street knows you are here. So does the police.', 'Geldiğini bütün mahalle duyar. Zabıta da.'),
      lv('Chip and twin pipes', 'Çip ve çift egzoz', 'Chipped by a friend in the industrial estate. No receipt.', 'Sanayide tanıdığa çip attırdık. Fiş yok.'),
      lv('Turbo', 'Turbo', 'Spits fire on every gear change. The insurer was not told.', 'Vites attıkça alev atar. Sigortaya söylemedik.'),
    ],
  },
  tyres: {
    name: t('Tyres', 'Lastik'), pic: 'tyre',
    levels: [
      lv('Alloy rims', 'Çelik jant', 'Turns where you point it. New feeling.', 'Direksiyonu kırınca dönüyor. Değişik bir his.'),
      lv('Rally tyres', 'Ralli lastiği', 'White rims, red brakes. Washing them is on you.', 'Beyaz jant, kırmızı fren. Yıkaması sana ait.'),
      lv('Semi-slicks, gold rims', 'Yarış lastiği, altın jant', 'Glued to the road. Do not leave it parked in the street.', 'Yola yapışır. Geceleri sokakta bırakma.'),
    ],
  },
  body: {
    name: t('Body', 'Kaporta'), pic: 'bumper',
    levels: [
      lv('Skid plate', 'Karter koruma', 'Speed bumps lose their say.', 'Kasisler artık düşünsün.'),
      lv('Push bar', 'Ön koruma demiri', 'YOLDAŞ says there is a road there? Now there is.', "YOLDAŞ orada yol var mı dedi? Artık var."),
      lv('Full armour', 'Tam koruma', 'The walls are now afraid of you.', 'Duvarlar senden korksun.'),
    ],
  },
};
const EV_ENGINE = [
  lv('Software unlock', 'Yazılım kilidi', 'The power was always in there. You paid to switch it on.', 'Güç zaten içindeydi. Açılsın diye para verdin.'),
  lv('Big battery', 'Büyük batarya', 'Pulls hard, charges for ages.', 'Fena çeker, şarjı akşamı bulur.'),
  lv('Second motor', 'Çift motor', 'Launches before you say go.', 'Sen bas demeden kalkar.'),
];
const MOTO_BODY = [
  lv('Crash bars', 'Koruma demiri', 'It falls, you get up.', 'Motor yatar, sana bir şey olmaz.'),
  lv('Hand guards', 'Elcik koruma', 'Mirrors of parked cars, beware.', 'Dolmuş aynaları kendine dikkat etsin.'),
  lv('Touring kit', 'Tur seti', 'Dressed for the Alps, delivering lahmacun.', 'Alplere gidecek gibi, lahmacun taşıyor.'),
];
const partText = (v: VehicleDef, p: PartId, level: number) =>
  (p === 'engine' && v.sound.electric ? EV_ENGINE : p === 'body' && v.id === 'moto' ? MOTO_BODY : PART_TEXT[p].levels)[level - 1];
const PART_SFX: Partial<Record<Upgrade, SfxId>> = { tyres: 'wrench', body: 'thud_box', ram: 'thud_box' };
const FITTED_MS = 2600; // a part just bought is shown on its own this long, then the next level is tried on

// The ram is won, not bought, but it is hardware: it stands with the parts and has no category of its own.
const RAM = cosmetic('front_kocbasi')!;
type Upgrade = PartId | 'ram';
const UPGRADES: Upgrade[] = [...PARTS, 'ram'];
type Tab = Exclude<Slot, 'front'>;
type Cat = 'dealer' | 'parts' | Tab;
const isSlot = (c: Slot | Cat): c is Tab => c !== 'dealer' && c !== 'parts' && c !== 'front';
const CATS: Cat[] = ['dealer', 'parts', ...SLOTS.filter(isSlot)];
const CAT_PIC: Record<Cat, string> = { dealer: 'garage/vehicles/hatch', parts: 'items/tools', paint: 'garage/spray', rim: 'garage/rim_tea', mirror: 'garage/nazar', sticker: 'garage/sticker', roof: 'garage/carpet', horn: 'garage/horn', face: 'garage/look_kasket' };
const catName = (c: Cat) => tx(c === 'dealer' ? G.tab_vehicles : c === 'parts' ? G.tab_parts : SLOT_NAMES[c]);
const PART_BARS = ['speed', 'grip', 'toughness'] as const;
const JOBS_SHOWN = 3;
// Slots that can be left empty get a "none" option first; the others start with their stock item.
const OPTIONAL: Slot[] = ['rim', 'front', 'mirror', 'sticker', 'roof', 'face'];
const NONE: Partial<Record<Cat | Slot, L10n>> = { rim: G.none_rim, face: G.none_face };
const OPTIONS = {} as Record<Slot, (CosmeticDef | null)[]>;
for (const s of SLOTS) OPTIONS[s] = [...(OPTIONAL.includes(s) ? [null] : []), ...COSMETICS.filter((c) => c.slot === s)];
const HORN_PREVIEW_MS = 450; // held horns sound this long in the preview; tunes play through

const FERRY_HORN = 'horn_vapur';
// The car of the track with its key: as it comes, without what the player's own vehicles wear.
const PROMISED: Look = { ...Object.fromEntries(SLOTS.map((s) => [s, null])), front: RAM.id, horn: FERRY_HORN, parts: { engine: 0, tyres: 0, body: 0 } };

// What the slot wears now: an id, or null for an empty optional slot.
const equippedId = (slot: Slot): string | null => equipped(slot) ?? OPTIONS[slot][0]?.id ?? null;

type Cta = { label: string; act?: () => void; short?: boolean; plain?: boolean };

export type GarageOpts = {
  onClose?: () => void;
  onRoad?: boolean; // opened from a place mid-shift
  orders?: ItemDef[]; // the running orders' items: vehicles that can't carry them can't be picked
  at?: string; // the vehicle or cosmetic it opens at
};

export function createGarage(root: HTMLElement) {
  const wrap = el('div', 'garage', root);
  let open = false;
  let noStage = false; // this visit goes without the 3D view
  let opts: GarageOpts = {};
  let cat: Cat = 'dealer';
  let veh: VehicleId = 'sedan'; // shown in the dealer
  let build: BuildState | null = null; // the car the daily track is at, until it is the player's: last in the dealer's row
  let day: number | null = null; // of that car: the day it is looked at, null = as it stands
  let part: Upgrade = 'engine'; // selected in the parts category: its next level is tried on
  let fitted = 0; // timer: a part was just bought and stands on the car as it is
  let sel: string | null = null; // selected option in a cosmetic category (tried on unless equipped)
  let cta: Cta | null = null;
  let scrollToSel = false;
  let toStart = false; // another category: its strip starts at the left
  let settling = 0;
  let dom: {
    back: HTMLButtonElement; titles: HTMLElement; wallet: HTMLElement; rail: HTMLElement; hole: HTMLElement;
    prev: HTMLButtonElement; next: HTMLButtonElement; badge: HTMLElement; hint: HTMLElement; face: HTMLElement; panel: HTMLElement; strip: HTMLElement;
    inset: HTMLElement; insetCap: HTMLElement;
  } | null = null;

  const shownVehicle = (): VehicleDef => (cat === 'dealer' ? VEHICLES[veh] : activeVehicle());
  const owned = (): PartLevels => partLevels(activeVehicleId());
  const nextLevel = (p: PartId) => Math.min(PART_MAX, owned()[p] + 1);
  const trying = () => cat === 'parts' && (part === 'ram' ? !cosmeticOwned(RAM) : !fitted && owned()[part] < PART_MAX);
  /** How many days the car on the stage has: of the one looked at, or as it stands. Before the first day the finished one. */
  const daysShown = (car: BuildState) => day ?? (car.done || BUILD_STEPS.length);
  function look(): Look {
    if (trying()) return part === 'ram' ? { front: RAM.id } : { parts: { [part]: nextLevel(part) } };
    if (isSlot(cat)) return sel !== equippedId(cat) ? { [cat]: sel } : {};
    const car = cat === 'dealer' && building(veh);
    if (!car) return {};
    const done = daysShown(car);
    return done < BUILD_STEPS.length ? { build: { ...car, done } } : PROMISED;
  }
  const readBuild = () => {
    const b = buildState();
    takeFinished(b);
    if (b?.done !== build?.done) day = null; // a day further: as it stands now
    build = b && !ownsVehicle(b.vehicle) ? b : null;
  };
  const building = (id: string) => (build?.vehicle === id ? build : null);
  const dealer = (): VehicleId[] => (build ? [...dealerVehicles(), build.vehicle] : dealerVehicles());
  const count = () => (cat === 'dealer' ? dealer().length : cat === 'parts' ? UPGRADES.length : OPTIONS[cat].length);
  const index = () =>
    cat === 'dealer' ? dealer().indexOf(veh) : cat === 'parts' ? UPGRADES.indexOf(part) : OPTIONS[cat].findIndex((o) => (o?.id ?? null) === sel);

  function button(parent: HTMLElement, cls: string, onClick: () => void, text?: string) {
    const b = el('button', cls, parent, text);
    b.type = 'button';
    b.onclick = onClick;
    return b;
  }

  function close() {
    if (!open) return;
    open = false;
    unfit();
    unmountStage();
    setGarageAudio(false);
    wrap.classList.remove('show');
    wrap.textContent = '';
    dom = null;
    const closed = opts.onClose;
    opts = {};
    closed?.();
  }

  // ---------- state ----------
  function setCat(next: Cat) {
    if (cat === next) return;
    cat = next;
    day = null;
    unfit();
    veh = activeVehicle().id; // back to the equipped loadout
    sel = isSlot(cat) ? equippedId(cat) : null;
    if (cat === 'parts') part = PARTS.find((p) => owned()[p] < PART_MAX) ?? 'engine';
    scrollToSel = true;
    toStart = true;
    update();
  }

  function pick(i: number, sound = true) {
    if (cat === 'dealer') {
      veh = dealer()[i];
      day = null;
    } else if (cat === 'parts') {
      part = UPGRADES[i];
      unfit();
      if (sound) partSound(part);
    } else {
      const o = OPTIONS[cat][i];
      sel = o?.id ?? null;
      if (sound && o?.sfx) {
        hornDown(o.sfx);
        setTimeout(hornUp, HORN_PREVIEW_MS);
      }
    }
    scrollToSel = true;
    update();
  }

  function unfit() {
    clearTimeout(fitted);
    fitted = 0;
  }

  // What a part does, heard (and for the engine seen) on the car.
  function partSound(p: Upgrade, level = p === 'ram' ? 0 : nextLevel(p)) {
    if (p !== 'engine') return playSfx(PART_SFX[p]!, 0.8);
    const v = activeVehicle();
    revEngine(withParts(v, { ...owned(), engine: level }).sound);
    if (!noStage) spitFlames(v, level);
  }

  function fitPart(p: PartId, price: number) {
    unfit();
    // Before the purchase redraws the page: the bought level stands alone for a moment.
    fitted = window.setTimeout(() => {
      fitted = 0;
      update();
    }, FITTED_MS);
    if (!buyPart(activeVehicleId(), p, price)) return unfit();
    playSfx('cash');
    partSound(p, owned()[p]);
  }

  const step = (d: number, sound = true) => pick((index() + d + count()) % count(), sound);

  // ---------- rules ----------
  const canCarry = (v: VehicleDef) => !opts.orders?.some((i) => !carries(v, i));
  const watchCta = (): Cta => ({ label: tx(G.watch), act: () => watchUnseen(root, update, { ride: (id) => canCarry(VEHICLES[id]) }) });

  function buildCta(car: BuildState): Cta {
    if (sceneUnseen()) return watchCta();
    return car.done ? { label: tx(G.watch_again), act: () => watchAgain(root, car, update), plain: true } : { label: '' };
  }

  function vehicleCta(v: VehicleDef): Cta {
    const car = building(v.id);
    if (car) return buildCta(car);
    if (sceneUnseen()?.vehicle === v.id && !sceneFailed()) return watchCta();
    if (activeVehicleId() === v.id) return { label: tx(G.upgrade), act: () => setCat('parts') };
    if (!canCarry(v)) return { label: tx(G.finish_order) };
    if (ownsVehicle(v.id)) return { label: tx(G.select), act: () => selectVehicle(v.id) };
    const short = v.price - walletBalance();
    if (short > 0) return { label: tx(G.short, { p: money(short) }), short: true };
    return { label: tx(G.buy, { p: money(v.price) }), act: () => forSale(v) && buyVehicle(v.id, v.price) && playSfx('cash') };
  }

  function partCta(p: PartId): Cta {
    if (owned()[p] === PART_MAX) return { label: tx(G.part_full) };
    const price = partPrice(activeVehicle(), nextLevel(p));
    const short = price - walletBalance();
    if (short > 0) return { label: tx(G.short, { p: money(short) }), short: true };
    return { label: tx(G.buy, { p: money(price) }), act: () => fitPart(p, price) };
  }
  const canUpgrade = () => PARTS.some((p) => owned()[p] < PART_MAX && partPrice(activeVehicle(), owned()[p] + 1) <= walletBalance());

  /** The cosmetic in the panel, and its slot: the ram stands among the parts. */
  const shownItem = (): [Slot, CosmeticDef | null] | null =>
    isSlot(cat) ? [cat, OPTIONS[cat][index()] ?? null] : cat === 'parts' && part === 'ram' ? ['front', RAM] : null;
  const toWin = () => {
    const c = shownItem()?.[1];
    return !!c?.reward && cosmeticLocked(c);
  };
  const cosmeticOwned = (c: CosmeticDef | null) => !c || ownsCosmetic(c.id, c.price);
  const cosmeticLocked = (c: CosmeticDef | null) => !!c && !cosmeticOwned(c) && (!!c.reward || !isCosmeticUnlocked(c.id));
  const giftText = (n: number | null) => tx(n === 1 ? G.gift_next : G.gift_in, { n: n ?? '?' });
  const lockText = (c: CosmeticDef) => c.reward ? giftText(rewardsUntil(c.id)) : tx(isGiftCosmetic(c.id) ? G.gift_at : G.locked_at, { rank: tx(cosmeticRank(c.id)!.name) });

  // The bare slot is selected with it: still tried on, the thing would stay on the car.
  function takeOff(slot: Slot) {
    if (slot === cat) sel = OPTIONS[slot][0]?.id ?? null;
    scrollToSel = true;
    equip(slot, null);
  }

  function cosmeticCta(slot: Slot, c: CosmeticDef | null): Cta {
    if (cosmeticLocked(c)) return { label: lockText(c!) };
    if ((c?.id ?? null) === equippedId(slot)) return c && c.price !== 0 && slot !== 'paint' ? { label: tx(G.take_off), act: () => takeOff(slot), plain: true } : { label: tx(G.on) };
    if (cosmeticOwned(c)) return { label: tx(G.equip), act: () => equip(slot, !c || c.price === 0 ? null : c.id) };
    const short = c!.price - walletBalance();
    if (short > 0) return { label: tx(G.short, { p: money(short) }), short: true };
    return { label: tx(G.buy, { p: money(c!.price) }), act: () => buyCosmetic(slot, c!.id, c!.price) && playSfx('cash') };
  }

  // Short state line for a card or the panel tag: [text, class].
  function vehicleState(v: VehicleDef): [string, string] {
    const car = building(v.id);
    if (car) return [car.done ? `${car.done}/${BUILD_STEPS.length}` : tx(G.build_days, { n: BUILD_STEPS.length }), 'is-build'];
    if (activeVehicleId() === v.id) return [tx(G.in_use), 'is-on'];
    if (ownsVehicle(v.id)) return [tx(G.owned), ''];
    return [money(v.price), v.price > walletBalance() ? 'is-short' : 'is-price'];
  }

  function partState(p: PartId): [string, string] {
    const level = owned()[p];
    if (level === PART_MAX) return [tx(G.part_full), 'is-on'];
    const price = partPrice(activeVehicle(), level + 1);
    return [money(price), price > walletBalance() ? 'is-short' : 'is-price'];
  }

  function cosmeticState(slot: Slot, c: CosmeticDef | null): [string, string] {
    if (cosmeticLocked(c)) return [c!.reward ? lockText(c!) : tx(cosmeticRank(c!.id)!.name), 'is-locked'];
    if ((c?.id ?? null) === equippedId(slot)) return [tx(G.on), 'is-on'];
    if (!c || c.price === 0) return [tx(G.stock), ''];
    if (cosmeticOwned(c)) return [tx(G.owned), ''];
    return [money(c.price), c.price > walletBalance() ? 'is-short' : 'is-price'];
  }

  // ---------- view ----------
  function art(parent: HTMLElement, cls: string, item: VehicleDef | CosmeticDef | PartId | null) {
    const a = el('span', cls, parent);
    if (typeof item === 'string') pic(`ui/garage/${PART_TEXT[item].pic}.webp`, '', 'gar-pic', a);
    else if (item && 'spec' in item) {
      const car = building(item.id);
      a.style.setProperty('--art', buildOf(item.id) ? '#7fb3a6' : factoryPaint(item)); // one that all of its colours stand out on
      a.classList.add('is-plate');
      pic(car ? buildPic(car.done ? car : { ...car, done: BUILD_STEPS.length }) : vehiclePic(item.id), item.emoji, 'gar-pic', a);
    } else if (cat === 'paint' && !(item as CosmeticDef).deco) {
      el('i', 'gar-swatch', a).style.setProperty('--sw', (item as CosmeticDef).color || factoryPaint(activeVehicle()));
    } else pic(`ui/${item ? `garage/${item.pic}` : 'items/none'}.webp`, '', 'gar-pic', a);
  }

  function skeleton() {
    wrap.textContent = '';
    const stage = el('div', 'gar-stage', wrap);
    stage.style.setProperty('--backdrop', `url("${import.meta.env.BASE_URL}ui/garage/backdrop.webp")`);
    // The mirror charm's inside view: frame and caption here, the charm drawn into it by the stage's canvas above.
    const inset = el('div', 'gar-inset', stage);
    inset.hidden = true;
    const insetCap = el('span', 'gar-inset-cap', inset);
    const ui = el('div', 'gar-ui', wrap);
    const back = button(ui, 'btn gar-back', close);
    const titles = el('div', 'gar-titles', ui);
    const wallet = el('div', 'gar-wallet', ui);
    const rail = el('nav', 'gar-rail', ui);
    const hole = el('div', 'gar-hole', ui);
    const prev = button(hole, 'gar-arrow is-prev', () => step(-1));
    el('span', '', prev, '‹');
    const next = button(hole, 'gar-arrow is-next', () => step(1));
    el('span', '', next, '›');
    const badge = el('div', 'gar-tryon', hole);
    const hint = el('div', 'gar-hint', hole);
    const face = el('div', 'gar-face', hole);
    const panel = el('section', 'gar-panel', ui);
    const strip = el('div', 'gar-strip', ui);
    // Fades the edge that has more cards behind it, so a clipped card reads as "scroll", not as a layout bug.
    const edges = () => {
      const more = strip.scrollWidth - strip.clientWidth;
      strip.classList.toggle('more-l', strip.scrollLeft > 4);
      strip.classList.toggle('more-r', strip.scrollLeft < more - 4);
    };
    strip.addEventListener('scroll', edges, { passive: true });
    new ResizeObserver(edges).observe(strip);
    dom = { back, titles, wallet, rail, hole, prev, next, badge, hint, face, panel, strip, inset, insetCap };
    return stage;
  }

  function renderTop() {
    const d = dom!;
    d.back.textContent = '';
    el('span', 'gar-back-arrow', d.back, '‹');
    el('span', 'btn-label gar-back-label', d.back, tx(opts.onRoad ? G.back_road : G.close));
    el('kbd', 'kbd', d.back, 'Esc');
    d.back.setAttribute('aria-label', tx(opts.onRoad ? G.back_road : G.close));
    d.titles.textContent = '';
    el('h2', 'gar-title', d.titles, tx(G.title));
    el('p', 'gar-sub', d.titles, tx(opts.onRoad ? G.sub_road : G.sub));
    d.wallet.textContent = '';
    pic('ui/icons/cash.svg', '💵', 'gar-wallet-ico', d.wallet);
    const wt = el('div', 'gar-wallet-text', d.wallet);
    el('span', 'gar-wallet-label', wt, tx(G.wallet));
    el('span', 'gar-wallet-val num', wt, money(walletBalance()));
  }

  function renderRail() {
    const rail = dom!.rail;
    rail.textContent = '';
    let on: HTMLElement | undefined;
    CATS.forEach((c, i) => {
      const b = button(rail, `gar-cat${cat === c ? ' is-on' : ''}`, () => setCat(c));
      b.title = catName(c);
      b.setAttribute('aria-pressed', String(cat === c));
      pic(`ui/${CAT_PIC[c]}.webp`, '', 'gar-cat-ico', b);
      el('span', 'gar-cat-name', b, catName(c));
      if (c === 'parts' && canUpgrade()) b.classList.add('is-hot');
      el('kbd', 'kbd', b, String((i + 1) % 10)); // the tenth is on 0
      if (cat === c) on = b;
    });
    // On small screens the rail is a row that scrolls.
    if (on && rail.scrollWidth > rail.clientWidth) rail.scrollLeft = on.offsetLeft - rail.offsetLeft - (rail.clientWidth - on.offsetWidth) / 2;
  }

  function renderStrip() {
    const { strip } = dom!;
    strip.textContent = '';
    const at = index();
    const items: (VehicleDef | CosmeticDef | PartId | null)[] =
      cat === 'dealer' ? dealer().map((id) => VEHICLES[id]) : cat === 'parts' ? [...PARTS, RAM] : OPTIONS[cat];
    items.forEach((item, i) => {
      const p = typeof item === 'string' ? item : null;
      const [state, cls] = p ? partState(p) : cat === 'dealer' ? vehicleState(item as VehicleDef) : cosmeticState(cat === 'parts' ? 'front' : (cat as Slot), item as CosmeticDef | null);
      const card = button(strip, `gar-card${i === at ? ' is-sel' : ''}${cls ? ` ${cls}` : ''}${item && typeof item === 'object' && 'reward' in item ? ' is-gift' : ''}`, () => (i === at ? replay() : pick(i)));
      card.setAttribute('aria-pressed', String(i === at));
      art(card, 'gar-card-art', item);
      const name = el('span', 'gar-card-name', card, tx(p ? PART_TEXT[p].name : (item as VehicleDef | CosmeticDef | null)?.name ?? NONE[cat] ?? G.none));
      if (p) pips(name, owned()[p]);
      el('span', `gar-card-state num ${cls}`, card, state);
    });
    // The rest needs the layout: with the frame's own, not one of its own in the middle of the click.
    cancelAnimationFrame(settling);
    const settle = () => {
      if (dom?.strip !== strip) return;
      // Setting scrollLeft stops a glide that is under way, and until the next frame Chrome ignores a new one that
      // ends where that did (often: the end of the strip). So only when needed, and the glide a frame later.
      if (toStart) {
        toStart = false;
        strip.scrollLeft = 0;
        settling = requestAnimationFrame(settle);
        return;
      }
      strip.dispatchEvent(new Event('scroll')); // new cards: refresh the edge fades
      if (!scrollToSel) return;
      scrollToSel = false;
      const card = strip.children[at] as HTMLElement | undefined;
      if (!card) return;
      // Layout read on a selection change only, never per frame.
      const sr = strip.getBoundingClientRect();
      const cr = card.getBoundingClientRect();
      strip.scrollTo({ left: strip.scrollLeft + cr.left - sr.left - (sr.width - cr.width) / 2, behavior: 'smooth' });
    };
    settling = requestAnimationFrame(settle);
  }

  function replay() {
    if (cat === 'parts') return pick(index());
    const o = cat === 'horn' ? OPTIONS.horn[index()] : null;
    if (!o?.sfx) return;
    hornDown(o.sfx);
    setTimeout(hornUp, HORN_PREVIEW_MS);
  }

  function pips(parent: HTMLElement, level: number) {
    const box = el('span', 'gar-pips', parent);
    for (let i = 1; i <= PART_MAX; i++) el('i', i <= level ? 'on' : '', box);
  }

  // One bar per property: filled to what the car has now, and on to `next` in another colour.
  function bars(parent: HTMLElement, v: VehicleDef, keys: readonly (keyof VehicleDef['bars'])[], now: PartLevels, next = now) {
    const box = el('div', 'gar-bars', parent);
    for (const k of keys) {
      const [a, b] = [barOf(v, k, now), barOf(v, k, next)];
      el('span', `gar-bar-label${b > a ? ' is-up' : ''}`, box, tx(G[k]));
      const bar = el('span', 'gar-bar', box);
      el('i', 'gar-bar-next', bar).style.width = `${b * 100}%`;
      el('i', 'gar-bar-now', bar).style.width = `${a * 100}%`;
    }
  }

  // The seven days: what is on the car, and what is still to come instead of a price.
  function buildDays(parent: HTMLElement, car: BuildState) {
    el('p', 'gar-pan-how', parent, tx(G.build_how));
    const list = el('ol', 'gar-days', parent);
    BUILD_STEPS.forEach((step, i) => {
      const li = el('li', i < car.done ? 'is-got' : i === car.done ? 'is-next' : '', list);
      const b = button(li, 'gar-day', () => {
        day = i + 1;
        update();
      });
      b.title = tx(STEP[step].part);
      b.setAttribute('aria-label', `${i + 1}. ${tx(STEP[step].part)}`);
      b.setAttribute('aria-pressed', String(i + 1 === daysShown(car)));
      pic(STEP[step].pic, String(i + 1), 'gar-job-ico', b);
      el('span', '', b, tx(STEP[step].part));
    });
    // Where the list is a row of pictures: the name of one of them.
    const named = day ?? car.done + 1;
    el('p', 'gar-days-next', parent, tx(day === null ? G.build_next : G.build_day, { n: named, part: tx(STEP[BUILD_STEPS[named - 1]].part) }));
  }

  function colors(parent: HTMLElement, id: VehicleId) {
    const { color } = buildState(id)!;
    const box = el('div', 'gar-colors', parent);
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', tx(G.color));
    for (const c of buildOf(id)!.colors) {
      const b = button(box, 'gar-color', () => {
        pickColor(id, c.id);
        day = null;
        update();
      });
      b.title = tx(c.name);
      b.setAttribute('aria-label', tx(c.name));
      b.setAttribute('aria-pressed', String(c.color === color));
      el('i', 'gar-swatch', b).style.setProperty('--sw', c.color);
    }
    el('p', 'gar-pan-note', parent, tx(building(id) ? G.color_until : G.color_once));
  }

  function renderPanel() {
    const p = dom!.panel;
    p.textContent = '';
    const body = el('div', 'gar-pan-body', p);
    el('span', 'gar-kicker', body, `${catName(cat)} · ${index() + 1}/${count()}`);
    const head = el('div', 'gar-pan-head', body);
    if (cat === 'dealer') {
      const v = VEHICLES[veh];
      art(head, 'gar-pan-art', v);
      const ht = el('div', 'gar-pan-htext', head);
      el('h3', 'gar-pan-name', ht, tx(v.name));
      const [state, cls] = vehicleState(v);
      el('span', `gar-pan-tag num ${cls}`, ht, state);
      cta = vehicleCta(v);
      const car = building(v.id);
      if (car) buildDays(body, car);
      else el('p', 'gar-pan-blurb', body, tx(v.blurb));
      if (colorPending() === v.id || (car && buildParts(car).paint)) colors(body, v.id);
      bars(body, v, [...PART_BARS, 'cargo'], partLevels(v.id));
      const jobs = jobsOpenedBy(v).slice(0, JOBS_SHOWN);
      if (jobs.length) {
        const jb = el('div', 'gar-jobs', body);
        el('span', 'gar-jobs-title', jb, tx(v.price ? G.jobs : G.jobs_own));
        for (const j of jobs) {
          const row = el('span', 'gar-job', jb);
          pic(j.icon, '', 'gar-job-ico', row);
          el('span', '', row, tx(j.name));
          el('b', 'num', row, tx(G.job_pay, { n: decimal(j.pay) }));
        }
      }
      const perks = el('ul', 'gar-perks', body);
      for (const pk of v.perks) el('li', '', perks, tx(pk));
    } else if (cat === 'parts' && part !== 'ram') {
      const v = activeVehicle();
      const now = owned();
      const level = trying() ? nextLevel(part) : now[part];
      const text = partText(v, part, level);
      art(head, 'gar-pan-art', part);
      const ht = el('div', 'gar-pan-htext', head);
      el('h3', 'gar-pan-name', ht, tx(text.name));
      el('span', `gar-pan-tag num${now[part] === level ? ' is-on' : ''}`, ht, tx(G.level, { n: level, max: PART_MAX }));
      el('p', 'gar-pan-blurb', body, tx(text.blurb));
      bars(body, v, PART_BARS, now, { ...now, [part]: level });
      const pay = Math.round((payOf(now) - 1) * 100);
      const earns = el('p', 'gar-pay', body);
      pic('ui/items/money.webp', '', 'gar-job-ico', earns);
      earns.append(`${trying() || !pay ? tx(G.pay_level) : tx(G.pay_total, { n: pay })}`);
      cta = partCta(part);
    } else {
      const [slot, c] = shownItem()!;
      art(head, 'gar-pan-art', c);
      const ht = el('div', 'gar-pan-htext', head);
      el('h3', 'gar-pan-name', ht, tx(c?.name ?? NONE[slot] ?? G.none));
      const [state, cls] = cosmeticState(slot, c);
      el('span', `gar-pan-tag num ${cls}`, ht, state);
      if (c?.sfx) {
        const b = button(body, 'gar-listen', replay);
        pic('ui/items/speaker.webp', '', 'gar-job-ico', b);
        el('span', '', b, tx(G.preview));
      }
      if (c?.reward && cosmeticLocked(c)) {
        const n = rewardsUntil(c.id);
        if (n) el('p', 'gar-pan-how', body, tx(n === 1 ? G.day_next : G.day_how, { n }));
      }
      if (c === RAM) el('p', 'gar-pan-blurb', body, tx(G.ram_how));
      if (c?.id === FERRY_HORN) el('p', 'gar-pan-blurb', body, tx(G.horn_how));
      cta = cosmeticCta(slot, c);
    }
    if (!cta.act && (cat === 'dealer' ? building(veh) : toWin())) return; // nothing to press: the text above says how
    const foot = el('div', 'gar-pan-foot', p);
    const b = button(foot, `btn gar-cta${cta.act && !cta.plain ? ' btn-primary' : ''}`, () => cta?.act?.());
    b.disabled = !cta.act;
    el('span', 'btn-label', b, cta.label);
    if (cta.act) el('kbd', 'kbd', b, 'Enter');
    if (cta.short) el('p', 'gar-pan-note', foot, tx(G.foot));
  }

  function dayText(car: BuildState): string {
    const n = daysShown(car);
    return tx(day === null && !car.done ? G.build_goal : n === car.done ? G.build_now : n < car.done ? G.build_was : G.build_will, { n });
  }

  function renderHole() {
    const d = dom!;
    const dealer = cat === 'dealer';
    d.prev.hidden = d.next.hidden = !dealer;
    d.prev.setAttribute('aria-label', tx(G.prev));
    d.next.setAttribute('aria-label', tx(G.next));
    const car = dealer ? building(veh) : null;
    d.badge.hidden = !noStage && !car && !trying() && (!isSlot(cat) || sel === equippedId(cat));
    d.badge.textContent = noStage ? tx(G.no_stage) : car ? dayText(car) : tx(toWin() ? G.try_gift : isSlot(cat) && cosmeticOwned(OPTIONS[cat][index()]) ? G.try_own : G.try_on);
    d.hint.textContent = tx(car ? G.build_hint : G.drag);
    d.hint.hidden = noStage || (cat !== 'dealer' && cat !== 'parts' && cat !== 'paint'); // over the car in the close-ups
    d.face.hidden = cat !== 'face';
    if (cat === 'face') {
      d.face.textContent = '';
      pic(yoldasPic('talking.gif', sel), '', 'gar-face-pic', d.face);
    }
    // First word always; the rest only where the box is wide enough (container query), never an ellipsis.
    const [word, ...more] = tx(G.inside).split(' ');
    d.insetCap.textContent = word;
    el('span', 'gar-inset-more', d.insetCap, ` ${more.join(' ')}`);
  }

  function renderStage() {
    if (noStage) return;
    dressStage(shownVehicle(), look());
    focusStage(cat === 'dealer' ? null : cat === 'parts' ? (part === 'ram' ? 'front' : part) : sel === FERRY_HORN ? 'ferry' : cat);
  }

  function update() {
    if (!open || !dom) return;
    readBuild();
    renderTop();
    renderRail();
    renderStrip();
    renderPanel();
    renderHole();
    renderStage();
  }

  // Capture phase on window: runs before main's pause keys and the screens' menu keys, and keeps them from seeing it.
  window.addEventListener(
    'keydown',
    (e) => {
      if (!open || buildSceneOpen()) return;
      e.stopImmediatePropagation();
      const k = e.key;
      const arrow = k === 'ArrowLeft' || k === 'ArrowRight';
      if (e.repeat && !arrow) return;
      const n = k === '0' ? 10 : Number(k);
      if (k === 'Escape' || k.toLowerCase() === 'g') close();
      else if (n >= 1 && n <= CATS.length) setCat(CATS[n - 1]);
      else if (arrow) step(k === 'ArrowLeft' ? -1 : 1, !e.repeat);
      else if (k === 'ArrowUp' || k === 'ArrowDown') setCat(CATS[(CATS.indexOf(cat) + (k === 'ArrowUp' ? -1 : 1) + CATS.length) % CATS.length]);
      else if (k === 'Enter') {
        // A focused rail tab or arrow keeps its own Enter; anywhere else Enter is the CTA.
        const f = document.activeElement;
        if (f instanceof HTMLButtonElement && wrap.contains(f) && !f.classList.contains('gar-card')) return;
        cta?.act?.();
      } else return;
      e.preventDefault();
    },
    { capture: true },
  );
  onEconomyChange(update);
  onProgressChange(update);
  onLangChange(update);

  return {
    open(at: GarageTab, o: GarageOpts = {}) {
      opts = o;
      noStage = false;
      readBuild();
      const item = cosmetic(o.at);
      cat = item === RAM ? 'parts' : item && isSlot(item.slot) ? item.slot : at === 'vehicles' ? 'dealer' : at === 'parts' ? 'parts' : 'paint';
      veh = dealer().find((id) => id === o.at) ?? activeVehicle().id;
      day = null;
      if (item === RAM) part = 'ram';
      sel = isSlot(cat) ? item?.id ?? equippedId(cat) : null;
      scrollToSel = true;
      open = true;
      setGarageAudio(true);
      cta = null;
      const stage = skeleton();
      const d = dom!;
      renderTop();
      renderStage();
      wrap.classList.add('show');
      // The rest a frame apart: one layout of it all is a long stop on a slow phone. The stage comes last, it is
      // framed by the finished page.
      const rest = [
        renderRail,
        renderStrip,
        () => {
          renderPanel();
          renderHole();
        },
        () => noStage || mountStage(stage, d.hole, d.inset, d.panel, () => d.hint.classList.add('is-gone')),
      ];
      // Some devices give no WebGL context to a second canvas. Buying and choosing work without the view.
      stageReady().catch((err) => {
        console.warn('garage: no 3D view', err);
        if (dom !== d) return;
        noStage = true;
        d.hole.classList.remove('is-loading');
        renderHole();
      });
      const fill = () => {
        if (dom !== d) return;
        rest.shift()!();
        if (rest.length) requestAnimationFrame(fill);
      };
      requestAnimationFrame(fill);
    },
    isOpen: () => open,
    close,
    // For the pictures (tools/models/bake_vehicle_pics.mjs, bake_build_pics.mjs): turns the dealer to a vehicle.
    show(id: VehicleId, as?: BuildState) {
      pick(dealer().indexOf(id));
      if (as) dressStage(VEHICLES[id], { build: as });
    },
  };
}
