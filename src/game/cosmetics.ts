// Cosmetic shop items as data. Meshes are built in garageLook.ts, horns are synthesised in sfx.ts.
import type { SfxId, SampleId } from '../sfx';
import type { L10n } from './types';
import type { Slot } from './economy';
import { equipped } from './economy';

export interface CosmeticDef {
  id: string;
  slot: Slot;
  name: L10n;
  price: number; // 0 = stock, always owned
  pic: string; // ui/garage/<pic>.webp in the garage
  color?: string; // paint
  text?: string; // sticker slogan, always Turkish on the glass (the name carries the translation)
  sfx?: SfxId | SampleId; // horn
}

const t = (en: string, tr: string): L10n => ({ en, tr });
const paint = (id: string, en: string, tr: string, color: string, price: number): CosmeticDef =>
  ({ id: `paint_${id}`, slot: 'paint', name: t(en, tr), price, pic: 'spray', color });
const sticker = (id: string, text: string, en: string, price: number): CosmeticDef =>
  ({ id: `sticker_${id}`, slot: 'sticker', name: t(en, text), price, pic: 'sticker', text });
const horn = (id: string, en: string, tr: string, price: number, pic: string, sfx: SfxId | SampleId): CosmeticDef =>
  ({ id: `horn_${id}`, slot: 'horn', name: t(en, tr), price, pic, sfx });

export const COSMETICS: CosmeticDef[] = [
  // Paint: "stock" is each vehicle's own colour.
  paint('stock', 'Factory colour', 'Fabrika rengi', '', 0),
  paint('taxi', 'Taxi yellow', 'Taksi sarısı', '#f2c230', 60),
  paint('simit', 'Simit brown', 'Simit kahvesi', '#b5773d', 60),
  paint('tulip', 'Tulip red', 'Lale kırmızısı', '#c8323c', 80),
  paint('bosphorus', 'Bosphorus blue', 'Boğaz mavisi', '#1f6fa8', 80),
  paint('pistachio', 'Pistachio green', 'Antep fıstığı', '#8cb84a', 90),
  paint('aubergine', 'Aubergine', 'Patlıcan moru', '#5b2a6e', 110),
  paint('night', 'Night shift', 'Gece mesaisi', '#1d2333', 120),
  paint('candy', 'Cotton candy', 'Pamuk şeker', '#f29bc0', 150),
  // Mirror charms
  { id: 'mirror_nazar', slot: 'mirror', name: t('Evil eye bead', 'Nazar boncuğu'), price: 50, pic: 'nazar' },
  { id: 'mirror_tespih', slot: 'mirror', name: t('Prayer beads', 'Tespih'), price: 75, pic: 'tespih' },
  { id: 'mirror_pine', slot: 'mirror', name: t('Pine air freshener', 'Çam kokusu'), price: 40, pic: 'pine' },
  { id: 'mirror_dice', slot: 'mirror', name: t('Fuzzy dice', 'Peluş zar'), price: 90, pic: 'dice' },
  // Rear-window stickers, dolmuş style
  sticker('app', 'YOLDAŞ DEDİ BEN GELDİM', 'The app said so, so here I am', 30),
  sticker('tea', 'ÇARPMA ÇAYIM DÖKÜLÜR', "Don't hit me, my tea will spill", 35),
  sticker('mother', "ANNEMİN DUASI GPS'İMDİR", "My mother's prayer is my GPS", 45),
  sticker('walls', 'BU ARAÇ DUVAR GÖRMÜŞTÜR', 'This car has seen walls', 40),
  sticker('late', 'GEÇ KALDIYSAM HARİTADANDIR', "If I'm late, blame the map", 50),
  sticker('patience', 'SABRET ABİ PAKET GELİYOR', 'Patience abi, the parcel is coming', 60),
  // Roof
  { id: 'roof_carpet', slot: 'roof', name: t('Rolled carpet', 'Rulo halı'), price: 120, pic: 'carpet' },
  { id: 'roof_cage', slot: 'roof', name: t('Canary in a cage', 'Kafeste kanarya'), price: 160, pic: 'cage' },
  { id: 'roof_armchair', slot: 'roof', name: t("Grandpa's armchair", 'Dedenin koltuğu'), price: 220, pic: 'armchair' },
  // Horns
  horn('stock', 'Stock horn', 'Standart korna', 0, 'horn', 'horn_tr'),
  horn('bell', 'Bicycle bell', 'Bisiklet zili', 40, 'bell', 'horn_bell'),
  horn('truck', 'Truck air horn', 'Kamyon kornası', 110, 'truck_horn', 'horn_truck'),
  horn('wedding', 'Wedding convoy', 'Düğün konvoyu', 90, 'wedding_car', 'horn_wedding'),
  horn('zurna', 'Zurna fanfare', 'Zurna', 130, 'zurna', 'horn_zurna'),
  horn('cucaracha', 'La Cucaracha', 'La Cucaracha', 150, 'cucaracha', 'horn_cucaracha'),
  horn('mehter', 'Marching band', 'Mehter', 200, 'mehter', 'horn_mehter'),
];

export const SLOTS: Slot[] = ['paint', 'mirror', 'sticker', 'roof', 'horn'];

export const SLOT_NAMES: Record<Slot, L10n> = {
  paint: t('Paint', 'Boya'),
  mirror: t('Mirror charm', 'Ayna süsü'),
  sticker: t('Rear sticker', 'Arka cam yazısı'),
  roof: t('Roof', 'Tavan'),
  horn: t('Horn', 'Korna'),
};

const byId = new Map(COSMETICS.map((c) => [c.id, c]));
const STOCK_HORN = byId.get('horn_stock')!;

export const cosmetic = (id: string | undefined): CosmeticDef | undefined => (id ? byId.get(id) : undefined);
export const equippedCosmetic = (slot: Slot): CosmeticDef | undefined => cosmetic(equipped(slot));
export const activeHorn = (): CosmeticDef => equippedCosmetic('horn') ?? STOCK_HORN;
