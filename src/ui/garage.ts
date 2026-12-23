// Garaj: a live 3D garage. The vehicle stands on a full-screen stage (garageStage.ts) and the UI frames it: category
// rail, item strip, detail panel. Selecting anything tries it on the car at once; only buying or equipping keeps it,
// and leaving the category, switching vehicles or closing goes back to the equipped loadout. An overlay above the
// screens layer, opened from the title and shift-end screens, or by stopping at a garage/dealer place mid-shift
// (main pauses the shift).
import './garage.css';
import type { ItemDef, L10n } from '../game/types';
import type { GarageTab } from '../game/garageStop';
import { onLangChange, tx } from '../game/lang';
import {
  activeVehicleId, buyCosmetic, buyVehicle, equip, equipped, onEconomyChange, ownsCosmetic, ownsVehicle, selectVehicle,
  walletBalance, type Slot,
} from '../game/economy';
import { VEHICLES, VEHICLE_ORDER, activeVehicle, carries, type VehicleDef, type VehicleId } from '../game/vehicles';
import { cosmeticRank, isCosmeticUnlocked, isGiftCosmetic, isVehicleUnlocked, onProgressChange, vehicleRank } from '../game/progression';
import { COSMETICS, SLOTS, SLOT_NAMES, type CosmeticDef } from '../game/cosmetics';
import type { Look } from '../game/garageLook';
import { hornDown, hornUp, playSfx } from '../sfx';
import { later, pause } from '../world/tiles/pause';
import { el, money, pic } from './hud';
import { dressStage, focusStage, mountStage, stageReady, unmountStage } from './garageStage';

const t = (en: string, tr: string): L10n => ({ en, tr });
const G = {
  title: t('Garage', 'Garaj'),
  sub: t("Usta Rıza's place. Cash only, no refunds, tea is free.", "Usta Rıza'nın yeri. Sadece nakit, iade yok, çay bedava."),
  sub_road: t('Paused on the road. The customer can wait. Probably.', 'Yolda mola. Müşteri bekler. Herhalde.'),
  wallet: t('Wallet', 'Cüzdan'),
  tab_vehicles: t('Dealer', 'Galeri'),
  speed: t('Speed', 'Hız'),
  handling: t('Handling', 'Çeviklik'),
  toughness: t('Toughness', 'Dayanıklılık'),
  cargo: t('Cargo', 'Yük'),
  in_use: t('In use', 'Kullanımda'),
  select: t('Drive this', 'Bunu sür'),
  buy: t('Buy · {p}', 'Satın al · {p}'),
  short: t('{p} short', '{p} eksik'),
  locked_at: t('Unlocks at {rank}', '{rank} rütbesinde açılır'),
  gift_at: t('Gift at {rank}', '{rank} rütbesinde hediye'),
  finish_order: t('Deliver the current order first', 'Önce eldeki siparişi teslim et'),
  none: t('None', 'Yok'),
  on: t('On', 'Takılı'),
  equip: t('Equip', 'Tak'),
  owned: t('Owned', 'Sende'),
  stock: t('Stock', 'Standart'),
  preview: t('Listen', 'Dinle'),
  close: t('Close', 'Kapat'),
  back_road: t('Back to the road', 'Yola dön'),
  foot: t('Money comes from shifts: whatever a shift nets goes into the wallet.', 'Para mesaiden gelir: her mesainin neti cüzdana girer.'),
  try_on: t('Try-on — like it? To the till.', 'Prova — beğendiysen kasaya.'),
  drag: t('Drag to turn', 'Çevirmek için sürükle'),
  inside: t('Inside view', 'İçeriden görünüş'),
  prev: t('Previous', 'Önceki'),
  next: t('Next', 'Sonraki'),
  no_stage: t('The 3D view didn’t open. The rest works.', '3D görünüm açılmadı. Gerisi çalışıyor.'),
} satisfies Record<string, L10n>;

type Cat = 'dealer' | Slot;
const CATS: Cat[] = ['dealer', ...SLOTS];
const CAT_ICON: Record<Cat, string> = { dealer: '🚗', paint: '🎨', mirror: '🧿', sticker: '🏷️', roof: '🛋️', horn: '📯' };
const catName = (c: Cat) => tx(c === 'dealer' ? G.tab_vehicles : SLOT_NAMES[c]);
const BAR_KEYS = ['speed', 'handling', 'toughness', 'cargo'] as const;
// Slots that can be left empty get a "none" option first; the others start with their stock item.
const OPTIONAL: Slot[] = ['mirror', 'sticker', 'roof'];
const OPTIONS = {} as Record<Slot, (CosmeticDef | null)[]>;
for (const s of SLOTS) OPTIONS[s] = [...(OPTIONAL.includes(s) ? [null] : []), ...COSMETICS.filter((c) => c.slot === s)];
const HORN_PREVIEW_MS = 450; // held horns sound this long in the preview; tunes play through

// What the slot wears now: an id, or null for an empty optional slot.
const equippedId = (slot: Slot): string | null => equipped(slot) ?? OPTIONS[slot][0]?.id ?? null;

// Looking up a font for a symbol is the dear part of a first layout: all of the garage's at once stop a slow phone for
// half a second. So each is laid out once behind the title, in its own size and weight (the lookup counts per font).
async function warmSymbols(root: HTMLElement) {
  const box = el('div', 'garage', root); // hidden, as long as it isn't .show
  const ui = el('div', 'gar-ui', box);
  const lay = async (outer: string, inner: string, s: string) => {
    ui.textContent = '';
    el('span', '', el('span', inner, el('button', outer, ui)), s);
    ui.getBoundingClientRect();
    await pause();
  };
  for (const s of Object.values(CAT_ICON)) await lay('gar-cat', 'gar-cat-ico', s);
  for (const s of [...VEHICLE_ORDER.map((id) => VEHICLES[id].emoji), '∅']) await lay('gar-card', 'gar-card-art', s);
  await lay('gar-card', 'gar-card-state num', '🔒₺');
  box.remove();
}

type Cta = { label: string; act?: () => void; short?: boolean };

export type GarageOpts = {
  onClose?: () => void;
  onRoad?: boolean; // opened from a place mid-shift
  order?: ItemDef | null; // the running order's item: vehicles that can't carry it can't be picked
  ahead?: boolean; // false: only the vehicles shown are made ready, not their neighbours (the intro)
  views?: ReadonlyMap<VehicleId, HTMLImageElement>; // non-interactive intro only
};

export function createGarage(root: HTMLElement) {
  const wrap = el('div', 'garage', root);
  let open = false;
  let noStage = false; // this visit goes without the 3D view
  let opts: GarageOpts = {};
  let cat: Cat = 'dealer';
  let veh: VehicleId = 'sedan'; // shown in the dealer
  let sel: string | null = null; // selected option in a cosmetic category (tried on unless equipped)
  let cta: Cta | null = null;
  let scrollToSel = false;
  let toStart = false; // another category: its strip starts at the left
  let settling = 0;
  let dom: {
    back: HTMLButtonElement; titles: HTMLElement; wallet: HTMLElement; rail: HTMLElement; hole: HTMLElement;
    prev: HTMLButtonElement; next: HTMLButtonElement; badge: HTMLElement; hint: HTMLElement; panel: HTMLElement; strip: HTMLElement;
    inset: HTMLElement; insetCap: HTMLElement;
  } | null = null;

  const shownVehicle = (): VehicleDef => (cat === 'dealer' ? VEHICLES[veh] : activeVehicle());
  const look = (): Look => (cat !== 'dealer' && sel !== equippedId(cat) ? { [cat]: sel } : {});
  const count = () => (cat === 'dealer' ? VEHICLE_ORDER.length : OPTIONS[cat].length);
  const index = () => (cat === 'dealer' ? VEHICLE_ORDER.indexOf(veh) : OPTIONS[cat].findIndex((o) => (o?.id ?? null) === sel));

  function button(parent: HTMLElement, cls: string, onClick: () => void, text?: string) {
    const b = el('button', cls, parent, text);
    b.type = 'button';
    b.onclick = onClick;
    return b;
  }

  function close() {
    if (!open) return;
    open = false;
    if (!opts.views) unmountStage();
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
    veh = activeVehicle().id; // back to the equipped loadout
    sel = cat === 'dealer' ? null : equippedId(cat);
    scrollToSel = true;
    toStart = true;
    update();
  }

  function pick(i: number, sound = true) {
    if (cat === 'dealer') veh = VEHICLE_ORDER[i];
    else {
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

  const step = (d: number, sound = true) => pick((index() + d + count()) % count(), sound);

  // ---------- rules ----------
  function vehicleCta(v: VehicleDef): Cta {
    if (activeVehicleId() === v.id) return { label: tx(G.in_use) };
    if (opts.order && !carries(v, opts.order)) return { label: tx(G.finish_order) };
    if (ownsVehicle(v.id)) return { label: tx(G.select), act: () => selectVehicle(v.id) };
    if (!isVehicleUnlocked(v.id)) return { label: tx(G.locked_at, { rank: tx(vehicleRank(v.id)!.name) }) };
    const short = v.price - walletBalance();
    if (short > 0) return { label: tx(G.short, { p: money(short) }), short: true };
    return { label: tx(G.buy, { p: money(v.price) }), act: () => buyVehicle(v.id, v.price) && playSfx('cash') };
  }

  const cosmeticOwned = (c: CosmeticDef | null) => !c || ownsCosmetic(c.id, c.price);
  const cosmeticLocked = (c: CosmeticDef | null) => !!c && !cosmeticOwned(c) && !isCosmeticUnlocked(c.id);
  const lockText = (c: CosmeticDef) => tx(isGiftCosmetic(c.id) ? G.gift_at : G.locked_at, { rank: tx(cosmeticRank(c.id)!.name) });

  function cosmeticCta(slot: Slot, c: CosmeticDef | null): Cta {
    if (cosmeticLocked(c)) return { label: lockText(c!) };
    if ((c?.id ?? null) === equippedId(slot)) return { label: tx(G.on) };
    if (cosmeticOwned(c)) return { label: tx(G.equip), act: () => equip(slot, !c || c.price === 0 ? null : c.id) };
    const short = c!.price - walletBalance();
    if (short > 0) return { label: tx(G.short, { p: money(short) }), short: true };
    return { label: tx(G.buy, { p: money(c!.price) }), act: () => buyCosmetic(slot, c!.id, c!.price) && playSfx('cash') };
  }

  // Short state line for a card or the panel tag: [text, class].
  function vehicleState(v: VehicleDef): [string, string] {
    if (activeVehicleId() === v.id) return [tx(G.in_use), 'is-on'];
    if (ownsVehicle(v.id)) return [tx(G.owned), ''];
    if (!isVehicleUnlocked(v.id)) return [`🔒 ${tx(vehicleRank(v.id)!.name)}`, 'is-locked'];
    return [money(v.price), v.price > walletBalance() ? 'is-short' : 'is-price'];
  }

  function cosmeticState(slot: Slot, c: CosmeticDef | null): [string, string] {
    if (cosmeticLocked(c)) return [`🔒 ${tx(cosmeticRank(c!.id)!.name)}`, 'is-locked'];
    if ((c?.id ?? null) === equippedId(slot)) return [tx(G.on), 'is-on'];
    if (!c || c.price === 0) return [tx(G.stock), ''];
    if (cosmeticOwned(c)) return [tx(G.owned), ''];
    return [money(c.price), c.price > walletBalance() ? 'is-short' : 'is-price'];
  }

  // ---------- view ----------
  function art(parent: HTMLElement, cls: string, item: VehicleDef | CosmeticDef | null) {
    const a = el('span', cls, parent);
    if (item && 'spec' in item) {
      a.style.setProperty('--art', item.paint);
      a.classList.add('is-plate');
      el('span', '', a, item.emoji);
    } else if (cat === 'paint') {
      el('i', 'gar-swatch', a).style.setProperty('--sw', (item as CosmeticDef).color || activeVehicle().paint);
    } else el('span', '', a, item?.icon ?? '∅');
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
    dom = { back, titles, wallet, rail, hole, prev, next, badge, hint, panel, strip, inset, insetCap };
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
    CATS.forEach((c, i) => {
      const b = button(rail, `gar-cat${cat === c ? ' is-on' : ''}`, () => setCat(c));
      b.title = catName(c);
      b.setAttribute('aria-pressed', String(cat === c));
      el('span', 'gar-cat-ico', b, CAT_ICON[c]);
      el('span', 'gar-cat-name', b, catName(c));
      el('kbd', 'kbd', b, String(i + 1));
    });
  }

  function renderStrip() {
    const { strip } = dom!;
    strip.textContent = '';
    const at = index();
    const items: (VehicleDef | CosmeticDef | null)[] = cat === 'dealer' ? VEHICLE_ORDER.map((id) => VEHICLES[id]) : OPTIONS[cat];
    items.forEach((item, i) => {
      const [state, cls] = cat === 'dealer' ? vehicleState(item as VehicleDef) : cosmeticState(cat, item as CosmeticDef | null);
      const card = button(strip, `gar-card${i === at ? ' is-sel' : ''}${cls ? ` ${cls}` : ''}`, () => (i === at ? replay() : pick(i)));
      card.setAttribute('aria-pressed', String(i === at));
      art(card, 'gar-card-art', item);
      el('span', 'gar-card-name', card, item ? tx(item.name) : tx(G.none));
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
    const o = cat === 'horn' ? OPTIONS.horn[index()] : null;
    if (!o?.sfx) return;
    hornDown(o.sfx);
    setTimeout(hornUp, HORN_PREVIEW_MS);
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
      el('p', 'gar-pan-blurb', body, tx(v.blurb));
      const bars = el('div', 'gar-bars', body);
      for (const k of BAR_KEYS) {
        el('span', 'gar-bar-label', bars, tx(G[k]));
        const pips = el('span', 'gar-pips', bars);
        for (let i = 1; i <= 5; i++) el('i', i <= v.bars[k] ? 'on' : '', pips);
      }
      const perks = el('ul', 'gar-perks', body);
      for (const pk of v.perks) el('li', '', perks, tx(pk));
      cta = vehicleCta(v);
    } else {
      const slot = cat;
      const c = OPTIONS[slot][index()] ?? null;
      art(head, 'gar-pan-art', c);
      const ht = el('div', 'gar-pan-htext', head);
      el('h3', 'gar-pan-name', ht, c ? tx(c.name) : tx(G.none));
      const [state, cls] = cosmeticState(slot, c);
      el('span', `gar-pan-tag num ${cls}`, ht, state);
      if (c?.sfx) {
        const b = button(body, 'gar-listen', replay);
        el('span', '', b, '🔊');
        el('span', '', b, tx(G.preview));
      }
      cta = cosmeticCta(slot, c);
    }
    const foot = el('div', 'gar-pan-foot', p);
    const b = button(foot, `btn gar-cta${cta.act ? ' btn-primary' : ''}`, () => cta?.act?.());
    b.disabled = !cta.act;
    el('span', 'btn-label', b, cta.label);
    if (cta.act) el('kbd', 'kbd', b, 'Enter');
    if (cta.short) el('p', 'gar-pan-note', foot, tx(G.foot));
  }

  function renderHole() {
    const d = dom!;
    const dealer = cat === 'dealer';
    d.prev.hidden = d.next.hidden = !dealer;
    d.prev.setAttribute('aria-label', tx(G.prev));
    d.next.setAttribute('aria-label', tx(G.next));
    d.badge.hidden = !noStage && (cat === 'dealer' || sel === equippedId(cat));
    d.badge.textContent = tx(noStage ? G.no_stage : G.try_on);
    d.hint.textContent = tx(G.drag);
    d.hint.hidden = noStage || (cat !== 'dealer' && cat !== 'paint'); // over the car in the close-ups
    // First word always; the rest only where the box is wide enough (container query), never an ellipsis.
    const [word, ...more] = tx(G.inside).split(' ');
    d.insetCap.textContent = word;
    el('span', 'gar-inset-more', d.insetCap, ` ${more.join(' ')}`);
  }

  function renderStage() {
    if (noStage) return;
    if (opts.views) {
      const view = opts.views.get(veh);
      if (view) dom!.hole.replaceChildren(view);
      return;
    }
    dressStage(shownVehicle(), look(), opts.ahead);
    focusStage(cat === 'dealer' ? null : cat);
  }

  function update() {
    if (!open || !dom) return;
    if (opts.views) {
      renderPanel();
      renderStage();
      return;
    }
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
      if (!open) return;
      e.stopImmediatePropagation();
      const k = e.key;
      const arrow = k === 'ArrowLeft' || k === 'ArrowRight';
      if (e.repeat && !arrow) return;
      const n = Number(k);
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
  later(() => warmSymbols(root));
  onEconomyChange(update);
  onProgressChange(update);
  onLangChange(update);

  return {
    open(at: GarageTab, o: GarageOpts = {}) {
      opts = o;
      noStage = false;
      cat = at === 'vehicles' ? 'dealer' : 'paint';
      veh = activeVehicle().id;
      sel = cat === 'dealer' ? null : equippedId(cat);
      scrollToSel = true;
      open = true;
      cta = null;
      const stage = skeleton();
      const d = dom!;
      renderTop();
      renderStage();
      wrap.classList.add('show');
      if (opts.views) {
        // Keep the normal layout and translated stats. Navigation and purchasing are hidden in this shot.
        renderRail();
        renderStrip();
        renderPanel();
        return;
      }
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
    ready: stageReady,
    isOpen: () => open,
    close,
    show: (id: VehicleId) => pick(VEHICLE_ORDER.indexOf(id)), // turns the dealer to a vehicle (the intro)
  };
}
