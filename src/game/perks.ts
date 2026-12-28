// The courier's own cards (GDD §2.0.6): few, strong, kept for the whole week. YOLDAŞ's updates are in updates.ts.
// Numbers are starting values, tuned by playing.
import type { UpdateDef } from './types';

const t = (en: string, tr: string) => ({ en, tr });

export const PERKS: UpdateDef[] = [
  {
    id: 'p_local', family: 'perk', card: '', line: 'prk_local',
    name: t('Local Knowledge', 'Mahalle Bilgisi'),
    desc: t('Two closed roads are on your map from the start.', 'İki kapalı yol baştan haritanda.'),
    felt: t('2 closed roads on your map', '2 kapalı yol haritanda'),
    mods: { revealFakes: 2 },
  },
  {
    id: 'p_ezber', family: 'perk', card: '', line: 'prk_ezber', upgradeOf: 'p_local',
    name: t('Know It by Heart', 'Ezbere Bilirim'),
    desc: t('Five closed roads are on your map from the start.', 'Beş kapalı yol baştan haritanda.'),
    felt: t('5 closed roads on your map', '5 kapalı yol haritanda'),
    mods: { revealFakes: 5 },
  },
  {
    id: 'p_hunter', family: 'perk', card: '', line: 'prk_hunter',
    name: t('Lie Hunter', 'Yalan Avcısı'),
    desc: t('Catch a lie and twice the money comes back from her safe.', 'Yalanı yakalayınca kasadan iki kat para geri gelir.'),
    mods: { safeBackMul: 2 },
  },
  {
    id: 'p_credit', family: 'perk', card: '', line: 'prk_credit',
    name: t('Trust Credit', 'Güven Kredisi'),
    desc: t('The first lie you fall for in each delivery costs nothing.', 'Her teslimatta yediğin ilk yalan bedava.'),
    mods: { lieForgive: 1 },
  },
  {
    id: 'p_fool', family: 'perk', card: '', line: 'prk_fool',
    name: t("Sucker's Insurance", 'Enayi Sigortası'),
    desc: t("Reach the week's target and her safe pays you double.", 'Haftanın hedefi tutarsa kasası sana iki katını öder.'),
    mods: { safePaidMul: 2 },
  },
  {
    id: 'p_walls', family: 'perk', card: '', line: 'prk_walls',
    name: t('Wall Collector', 'Duvar Koleksiyoncusu'),
    desc: t('Every closed road you hit for the first time pays ₺40.', 'İlk kez tosladığın her kapalı yol ₺40 öder.'),
    mods: { wallPay: 40 },
  },
  {
    id: 'p_buddy', family: 'perk', card: '', line: 'prk_buddy',
    name: t('Sweeten Her Up', 'Gönlünü Yap'),
    desc: t('While she is calm she gives real shortcuts twice as often.', 'Sakinken iki kat sık gerçek kestirme söyler.'),
    felt: t('A real shortcut', 'Gerçek kestirme'),
    mods: { insiderMul: 2 },
  },
  {
    id: 'p_greedy', family: 'perk', card: '', line: 'prk_greedy',
    name: t('Never Enough', 'Gözü Doymaz'),
    desc: t('The tip can grow to ₺200, not just ₺120.', 'Bahşiş ₺120 yerine ₺200’e kadar çıkar.'),
    felt: t('Past ₺120, still growing', '₺120’yi geçti, durmuyor'),
    mods: { tipCap: 200 },
  },
  {
    id: 'p_last', family: 'perk', card: '', line: 'prk_last',
    name: t('Last Order', 'Son Sipariş'),
    desc: t('The last delivery of the shift pays double.', 'Mesainin son teslimatı iki kat öder.'),
    felt: t('This delivery pays double', 'Bu teslimat iki kat öder'),
    mods: { lastOrderMul: 2 },
  },
  {
    id: 'p_haggle', family: 'perk', card: '', line: 'prk_haggle',
    name: t('Haggler', 'Pazarlıkçı'),
    desc: t('When you are late the tip melts half as fast.', 'Geç kalınca bahşiş yarı hızda erir.'),
    felt: t('Late, but the tip melts slowly', 'Geç kaldın ama bahşiş yavaş eriyor'),
    mods: { tipDecayMul: 0.5 },
  },
  {
    id: 'p_sweet', family: 'perk', card: '', line: 'prk_sweet',
    name: t('Sweet Talk', 'Tatlı Dil'),
    desc: t('More passengers, and they tip twice as much.', 'Daha çok yolcu, iki kat bahşiş.'),
    felt: t('The passenger tips double', 'Yolcu iki kat veriyor'),
    mods: { passengerMul: 2, passengerNegMul: 0.5 }, // twice the good reactions, the bad ones stay as they are
  },
  {
    id: 'p_box', family: 'perk', card: '', line: 'prk_box',
    name: t('Sturdy Box', 'Sağlam Koli'),
    desc: t('Fragile loads take 40% less damage.', 'Kırılacak yük %40 az hasar alır.'),
    felt: t('The load got off lightly', 'Yük ucuz atlattı'),
    mods: { packageDamageMul: 0.6 },
  },
  {
    id: 'p_kasko', family: 'perk', card: '', line: 'prk_kasko',
    name: t('Full Insurance', 'Kasko'),
    desc: t('The car takes 35% less damage.', 'Araba %35 az hasar alır.'),
    felt: t('The car got off lightly', 'Araba ucuz atlattı'),
    mods: { carDamageMul: 0.65 },
  },
  {
    id: 'p_sanayi', family: 'perk', card: '', line: 'prk_sanayi',
    name: t('Guy at the Garages', 'Sanayi Tanıdığı'),
    desc: t('Every repair is half price.', 'Bütün tamirler yarı fiyatına.'),
    felt: t('Repairs at half price', 'Tamir yarı fiyatına'),
    mods: { mechanicMul: 0.5, repairBillMul: 0.5 },
  },
  {
    id: 'p_sahin', family: 'perk', card: '', line: 'prk_sahin',
    name: t('Şahin Spirit', 'Şahin Ruhu'),
    desc: t('Drifts pay 50% more, and the flames last longer.', 'Drift %50 fazla öder, alev de uzun sürer.'),
    mods: { boostTimeMul: 2, driftCashMul: 1.5 },
  },
  {
    id: 'p_dede', family: 'perk', card: '', line: 'prk_dede', upgradeOf: 'p_sahin',
    name: t("Grandpa's Şahin", 'Dede Yadigârı Şahin'),
    desc: t('Drifts pay double. Flames the way grandpa liked them.', 'Drift iki kat öder. Alev de dede usulü.'),
    mods: { boostTimeMul: 3, driftCashMul: 2 },
  },
  {
    id: 'p_weaver', family: 'perk', card: '', line: 'prk_weaver',
    name: t('Weaver', 'Makasçı'),
    desc: t('Slip past traffic without touching it: ₺4 a car.', 'Trafiği değmeden sıyırıp geç, araba başı ₺4.'),
    mods: { nearMissPay: 4 },
  },
];
