// Garaj: dealer (vehicles) and cosmetics, paid from the persistent wallet. An overlay above the screens layer, opened
// from the title and shift-end screens, or by stopping at a garage/dealer place mid-shift (main pauses the shift).
import './garage.css';
import type { ItemDef, L10n } from '../game/types';
import type { GarageTab } from '../game/garageStop';
import { onLangChange, tx } from '../game/lang';
import {
  activeVehicleId, buyCosmetic, buyVehicle, equip, equipped, onEconomyChange, ownsCosmetic, ownsVehicle, selectVehicle,
  walletBalance, type Slot,
} from '../game/economy';
import { VEHICLES, VEHICLE_ORDER, activeVehicle, carries, type VehicleDef } from '../game/vehicles';
import { cosmeticRank, isCosmeticUnlocked, isGiftCosmetic, isVehicleUnlocked, onProgressChange, vehicleRank } from '../game/progression';
import { COSMETICS, SLOTS, SLOT_NAMES, equippedCosmetic, type CosmeticDef } from '../game/cosmetics';
import { hornDown, hornUp, playSfx } from '../sfx';
import { el, money, pic } from './hud';
import { setGarageFocus, showGaragePreview } from './garagePreview';

const t = (en: string, tr: string): L10n => ({ en, tr });
const G = {
  title: t('Garage', 'Garaj'),
  sub: t("Usta Rıza's place. Cash only, no refunds, tea is free.", "Usta Rıza'nın yeri. Sadece nakit, iade yok, çay bedava."),
  sub_road: t('Paused on the road. The customer can wait. Probably.', 'Yolda mola. Müşteri bekler. Herhalde.'),
  wallet: t('Wallet', 'Cüzdan'),
  tab_vehicles: t('Dealer', 'Galeri'),
  tab_cosmetics: t('Bling', 'Süsler'),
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
  owned: t('Owned', 'Sende'),
  stock: t('Stock', 'Standart'),
  preview: t('Listen', 'Dinle'),
  close: t('Close', 'Kapat'),
  back_road: t('Back to the road', 'Yola dön'),
  foot: t('Money comes from shifts: whatever a shift nets goes into the wallet.', 'Para mesaiden gelir: her mesainin neti cüzdana girer.'),
} satisfies Record<string, L10n>;

const BAR_KEYS = ['speed', 'handling', 'toughness', 'cargo'] as const;
// Slots that can be left empty get a "none" chip first.
const OPTIONAL: Slot[] = ['mirror', 'sticker', 'roof'];
const HORN_PREVIEW_MS = 450; // held horns sound this long in the preview; tunes play through

export type GarageOpts = {
  onClose?: () => void;
  onRoad?: boolean; // opened from a place mid-shift
  order?: ItemDef | null; // the running order's item: vehicles that can't carry it can't be picked
};

export function createGarage(root: HTMLElement) {
  const wrap = el('div', 'garage', root);
  let open = false;
  let tab: GarageTab = 'vehicles';
  let opts: GarageOpts = {};

  function close() {
    if (!open) return;
    open = false;
    wrap.classList.remove('show');
    wrap.textContent = '';
    opts.onClose?.();
  }

  function button(parent: HTMLElement, cls: string, label: string, onClick: () => void, disabled = false) {
    const b = el('button', cls, parent, label);
    b.type = 'button';
    b.disabled = disabled;
    b.onclick = onClick;
    return b;
  }

  // ---------- vehicles ----------
  function vehicleCard(parent: HTMLElement, v: VehicleDef) {
    const active = activeVehicleId() === v.id;
    const owned = ownsVehicle(v.id);
    const card = el('div', `gar-car${active ? ' is-active' : ''}${owned ? '' : ' is-locked'}`, parent);
    const plate = el('div', 'gar-car-plate', card);
    plate.style.setProperty('--paint', v.paint);
    el('span', 'gar-car-emoji', plate, v.emoji);
    if (active) el('span', 'gar-car-tag', plate, tx(G.in_use));
    el('div', 'gar-car-name', card, tx(v.name));
    el('div', 'gar-car-blurb', card, tx(v.blurb));
    const bars = el('div', 'gar-bars', card);
    for (const k of BAR_KEYS) {
      el('span', 'gar-bar-label', bars, tx(G[k]));
      const pips = el('span', 'gar-pips', bars);
      for (let i = 1; i <= 5; i++) el('i', i <= v.bars[k] ? 'on' : '', pips);
    }
    const perks = el('ul', 'gar-perks', card);
    for (const p of v.perks) el('li', '', perks, tx(p));

    const blocked = opts.order && !carries(v, opts.order);
    if (active) button(card, 'btn gar-cta', tx(G.in_use), () => undefined, true);
    else if (blocked) button(card, 'btn gar-cta', tx(G.finish_order), () => undefined, true);
    else if (owned) button(card, 'btn btn-primary gar-cta', tx(G.select), () => selectVehicle(v.id));
    else if (!isVehicleUnlocked(v.id)) button(card, 'btn gar-cta', tx(G.locked_at, { rank: tx(vehicleRank(v.id)!.name) }), () => undefined, true);
    else {
      const short = v.price - walletBalance();
      const label = short > 0 ? `${tx(G.buy, { p: money(v.price) })} (${tx(G.short, { p: money(short) })})` : tx(G.buy, { p: money(v.price) });
      button(card, 'btn btn-primary gar-cta', label, () => buyVehicle(v.id, v.price) && playSfx('cash'), short > 0);
    }
  }

  // ---------- cosmetics ----------
  function preview(parent: HTMLElement) {
    const v = activeVehicle();
    const box = el('div', 'gar-preview', parent);
    showGaragePreview(el('div', 'pv-stage', box));
    const cap = el('div', 'pv-caption', box);
    el('span', 'pv-veh', cap, `${v.emoji} ${tx(v.name)}`);
    const horn = equippedCosmetic('horn');
    el('span', 'pv-horn', cap, `${horn?.icon ?? '📯'} ${tx(horn?.name ?? COSMETICS.find((c) => c.id === 'horn_stock')!.name)}`);
  }

  function chip(parent: HTMLElement, slot: Slot, c: CosmeticDef | null) {
    const id = c?.id ?? null;
    const current = equipped(slot) ?? null;
    const isOn = id === current || (current === null && (c?.price === 0 || c === null));
    const owned = !c || ownsCosmetic(c.id, c.price);
    const locked = !!c && !owned && !isCosmeticUnlocked(c.id);
    const short = c && !owned && !locked ? c.price - walletBalance() : 0;
    // Not `disabled`: a horn you can't afford yet can still be listened to.
    const b = el('button', `gar-chip${isOn ? ' is-on' : ''}${owned ? ' is-owned' : ''}${short > 0 ? ' is-short' : ''}${locked ? ' is-locked' : ''}`, parent);
    b.type = 'button';
    if (slot === 'paint') {
      const sw = el('span', 'gar-swatch', b);
      sw.style.setProperty('--sw', c?.color || activeVehicle().paint);
    } else el('span', 'gar-chip-ico', b, c?.icon ?? '∅');
    const text = el('span', 'gar-chip-text', b);
    el('span', 'gar-chip-name', text, c ? tx(c.name) : tx(G.none));
    const lockText = locked ? tx(isGiftCosmetic(c!.id) ? G.gift_at : G.locked_at, { rank: tx(cosmeticRank(c!.id)!.name) }) : '';
    const price = locked ? lockText : isOn ? tx(G.on) : !c || c.price === 0 ? tx(G.stock) : owned ? tx(G.owned) : money(c.price);
    el('span', `gar-chip-price num${!owned ? ' is-price' : ''}`, text, price);
    b.onclick = () => {
      if (c?.sfx) {
        hornDown(c.sfx);
        setTimeout(hornUp, HORN_PREVIEW_MS);
      }
      if (isOn || short > 0 || locked) return;
      if (!c || c.price === 0) return equip(slot, null);
      if (owned) return equip(slot, c.id);
      if (buyCosmetic(slot, c.id, c.price)) playSfx('cash');
    };
    if (c?.sfx && !owned) b.title = tx(G.preview);
    else if (short > 0) b.title = tx(G.short, { p: money(short) });
  }

  function cosmetics(parent: HTMLElement) {
    const grid = el('div', 'gar-cos', parent);
    preview(grid);
    const list = el('div', 'gar-slots', grid);
    // Mouse only: a touch fires pointerleave right after the tap, which would undo it.
    list.onpointerleave = (e) => e.pointerType === 'mouse' && setGarageFocus(null);
    for (const slot of SLOTS) {
      const sec = el('section', 'gar-slot', list);
      // Hover, touch or keyboard focus on a slot turns the preview camera to it.
      sec.onpointerenter = sec.onpointerdown = () => setGarageFocus(slot);
      sec.addEventListener('focusin', () => setGarageFocus(slot));
      el('h3', 'gar-slot-title', sec, tx(SLOT_NAMES[slot]));
      const row = el('div', 'gar-chips', sec);
      if (OPTIONAL.includes(slot)) chip(row, slot, null);
      for (const c of COSMETICS) if (c.slot === slot) chip(row, slot, c);
    }
  }

  function build() {
    const scroll = wrap.querySelector('.gar-body')?.scrollTop ?? 0;
    wrap.textContent = '';
    const shell = el('div', 'gar-shell', wrap);
    const head = el('div', 'gar-head', shell);
    el('div', 'gar-ico', head, '🔧');
    const ht = el('div', 'gar-head-text', head);
    el('h2', 'gar-title', ht, tx(G.title));
    el('p', 'gar-sub', ht, tx(opts.onRoad ? G.sub_road : G.sub));
    const w = el('div', 'gar-wallet', head);
    pic('ui/icons/cash.svg', '💵', 'gar-wallet-ico', w);
    const wt = el('div', 'gar-wallet-text', w);
    el('span', 'gar-wallet-label', wt, tx(G.wallet));
    el('span', 'gar-wallet-val num', wt, money(walletBalance()));

    const tabs = el('div', 'gar-tabs', shell);
    for (const [i, id, label] of [[1, 'vehicles', G.tab_vehicles], [2, 'cosmetics', G.tab_cosmetics]] as const) {
      const b = el('button', `gar-tab${tab === id ? ' is-on' : ''}`, tabs);
      b.type = 'button';
      el('span', '', b, tx(label));
      el('kbd', 'kbd', b, String(i));
      b.onclick = () => setTab(id);
    }

    const body = el('div', 'gar-body', shell);
    if (tab === 'vehicles') {
      const row = el('div', 'gar-cars', body);
      for (const id of VEHICLE_ORDER) vehicleCard(row, VEHICLES[id]);
    } else cosmetics(body);
    body.scrollTop = scroll;

    const foot = el('div', 'gar-foot', shell);
    el('p', 'gar-foot-text', foot, tx(G.foot));
    const c = el('button', 'btn btn-secondary gar-close', foot);
    c.type = 'button';
    el('span', 'btn-label', c, tx(opts.onRoad ? G.back_road : G.close));
    el('kbd', 'kbd', c, 'Esc');
    c.onclick = close;
  }

  function setTab(next: GarageTab) {
    if (tab === next) return;
    tab = next;
    wrap.querySelector('.gar-body')?.scrollTo(0, 0);
    build();
  }

  // Capture phase on window: runs before main's pause keys and the screens' menu keys, and keeps them from seeing it.
  window.addEventListener(
    'keydown',
    (e) => {
      if (!open) return;
      e.stopImmediatePropagation();
      if (e.repeat) return;
      if (e.key === 'Escape' || e.key.toLowerCase() === 'g') close();
      else if (e.key === '1') setTab('vehicles');
      else if (e.key === '2') setTab('cosmetics');
      else return;
      e.preventDefault();
    },
    { capture: true },
  );
  onEconomyChange(() => open && build());
  onProgressChange(() => open && build());
  onLangChange(() => open && build());

  return {
    open(at: GarageTab, o: GarageOpts = {}) {
      opts = o;
      tab = at;
      setGarageFocus(null);
      open = true;
      wrap.textContent = '';
      build();
      wrap.classList.add('show');
    },
    isOpen: () => open,
  };
}
