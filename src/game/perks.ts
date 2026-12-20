// Courier perks (D26): cards that make the courier stronger. They pay no tips; the cursed YOLDAŞ updates do.
// Plain data, no three.js. Numbers are owner-approved starting values (Dec 15 2026), tuned by playing.
import type { UpdateDef } from './types';

const t = (en: string, tr: string) => ({ en, tr });

export const PERKS: UpdateDef[] = [
  {
    id: 'p_hunter', family: 'perk', rarity: 'common', tags: ['lie', 'money'], card: '', line: 'prk_hunter',
    name: t('Lie Hunter', 'Yalan Avcısı'),
    desc: t('+₺8 for every lie you see through.', 'Yakaladığın her yalan için +₺8.'),
    mods: { lieBounty: 8 },
  },
  {
    id: 'p_local', family: 'perk', rarity: 'common', tags: ['local', 'lie'], card: '', line: 'prk_local',
    name: t('Local Knowledge', 'Mahalle Bilgisi'),
    desc: t('2 fake streets show on the pause map.', 'Duraklatınca açılan haritada 2 sahte sokak görünür.'),
    mods: { revealFakes: 2 },
  },
  {
    id: 'p_box', family: 'perk', rarity: 'common', tags: ['package'], card: '', line: 'prk_box',
    name: t('Sturdy Box', 'Sağlam Koli'),
    desc: t('Fragile packages take 40% less damage.', 'Kırılacak paket %40 daha az hasar alır.'),
    mods: { packageDamageMul: 0.6 },
  },
  {
    id: 'p_sahin', family: 'perk', rarity: 'common', tags: ['drift'], card: '', line: 'prk_sahin',
    name: t('Şahin Spirit', 'Şahin Ruhu'),
    desc: t('Drift cash +50%. Flames last twice as long.', 'Drift parası +%50. Alev de 2 kat uzun, şov olsun.'),
    mods: { boostTimeMul: 2, driftCashMul: 1.5 },
  },
  {
    id: 'p_esnaf', family: 'perk', rarity: 'common', tags: ['package'], card: '', line: 'prk_esnaf',
    name: t("Shopkeepers' Nod", 'Esnaf Selamı'),
    desc: t('Customers are more patient: +15% time.', 'Müşteriler daha sabırlı: +%15 süre.'),
    mods: { timeBudgetMul: 1.15 },
  },
  {
    id: 'p_deaf', family: 'perk', rarity: 'common', tags: ['lie'], card: '', line: 'prk_deaf',
    name: t('Selective Hearing', 'Vurdumduymaz'),
    desc: t('YOLDAŞ gets angry slower when you ignore her.', 'Onu dinlemeyince YOLDAŞ daha geç sinirlenir.'),
    mods: { moodGainMul: 0.7 },
  },
  {
    id: 'p_sweet', family: 'perk', rarity: 'common', tags: ['passenger', 'money'], card: '', line: 'prk_sweet',
    name: t('Sweet Talk', 'Tatlı Dil'),
    desc: t('Passenger tip reactions ×2. More passenger orders.', 'Yolcu bahşiş tepkileri 2 kat. Yolcu siparişi daha sık gelir.'),
    mods: { passengerMul: 2 },
  },
  {
    id: 'p_kasko', family: 'perk', rarity: 'common', tags: ['car'], card: '', line: 'prk_kasko',
    name: t('Full Insurance', 'Kasko'),
    desc: t('35% less car damage.', 'Araç hasarı %35 az.'),
    mods: { carDamageMul: 0.65 },
  },
  {
    id: 'p_exhaust', family: 'perk', rarity: 'common', tags: ['drift'], card: '', line: 'prk_exhaust',
    name: t('Exhaust Pops', 'Egzoz Patlatma'),
    desc: t('Long drifts pop the exhaust: the chain waits 60% longer for the next one.', 'Uzun drift egzozu patlatır, zincir bir sonrakini %60 daha uzun bekler.'),
    mods: { popLinkMul: 1.6 },
  },
  {
    id: 'p_pirate', family: 'perk', rarity: 'rare', tags: ['nav', 'local'], card: '', line: 'prk_pirate',
    name: t('Pirate Map', 'Korsan Harita'),
    desc: t('A live minimap in the corner. Streets, no route.', 'Köşede canlı mini harita. Rota çizmez.'),
    mods: { minimap: true },
  },
  {
    id: 'p_buddy', family: 'perk', rarity: 'common', tags: ['lie'], card: '', line: 'prk_buddy',
    name: t('Sweeten Her Up', 'Gönlünü Yap'),
    desc: t('A happy YOLDAŞ gives real shortcuts twice as often.', 'YOLDAŞ keyifliyken 2 kat sık gerçek kestirme verir.'),
    mods: { insiderMul: 2 },
  },
  {
    id: 'p_ear', family: 'perk', rarity: 'common', tags: ['lie'], card: '', line: 'prk_ear',
    name: t('I Know That Voice', 'Sesinden Tanırım'),
    desc: t('+50% chance she gives a tell when lying.', 'Yalan söylerken ipucu verme ihtimali +%50.'),
    mods: { tellChanceMul: 1.5 },
  },
  {
    id: 'p_hype', family: 'perk', rarity: 'common', tags: ['money'], card: '', line: 'prk_hype',
    name: t('Hyped', 'Gaza Gelen'),
    desc: t('The trust multiplier climbs 30% faster.', 'Güven çarpanı %30 daha hızlı yükselir.'),
    mods: { multiplierGainMul: 1.3 },
  },
  {
    id: 'p_sanayi', family: 'perk', rarity: 'common', tags: ['car', 'money'], card: '', line: 'prk_sanayi',
    name: t('Guy at the Garages', 'Sanayi Tanıdığı'),
    desc: t('Mechanic and end-of-shift repair bill 50% off.', 'Tamirci ve vardiya sonu tamir kesintisi %50 indirimli.'),
    mods: { mechanicMul: 0.5, repairBillMul: 0.5 },
  },
  {
    id: 'p_credit', family: 'perk', rarity: 'rare', tags: ['money', 'lie'], card: '', line: 'prk_credit',
    name: t('Trust Credit', 'Güven Kredisi'),
    desc: t('Fall for a lie and the trust multiplier drops one step instead of resetting (once per delivery).', 'Yalanı yersen güven çarpanı sıfırlanmaz, bir basamak düşer (teslimat başına 1 kez).'),
    mods: { lieForgive: 1 },
  },
  {
    id: 'p_haggle', family: 'perk', rarity: 'common', tags: ['money'], card: '', line: 'prk_haggle',
    name: t('Haggler', 'Pazarlıkçı'),
    desc: t('When late, the tip melts half as fast.', 'Geç kalınca bahşiş yarı hızda erir.'),
    mods: { tipDecayMul: 0.5 },
  },
  {
    id: 'p_bounty', family: 'perk', rarity: 'rare', tags: ['lie', 'money'], card: '', line: 'prk_bounty', upgradeOf: 'p_hunter',
    name: t('Bounty Hunter', 'Ödül Avcısı'),
    desc: t('₺15 for every lie you see through.', 'Yakaladığın her yalan için ₺15.'),
    mods: { lieBounty: 15 },
  },
  {
    id: 'p_teyze_net', family: 'perk', rarity: 'common', tags: ['passenger', 'local'], card: '', line: 'prk_teyze_net',
    name: t('Auntie Network', 'Teyze Ağı'),
    desc: t("Passengers' directions are 30% more accurate, and they talk more.", 'Yolcuların tarifleri %30 daha isabetli, daha sık konuşurlar.'),
    mods: { passengerHonesty: 0.3, passengerTalkMul: 1.5 },
  },
  {
    id: 'p_dede', family: 'perk', rarity: 'legendary', tags: ['drift'], card: '', line: 'prk_dede', upgradeOf: 'p_sahin',
    name: t("Grandpa's Şahin", 'Dede Yadigârı Şahin'),
    desc: t('Drift cash ×2. Flames last 3× as long.', 'Drift parası 2 kat. Alev 3 kat uzun, dede usulü.'),
    mods: { boostTimeMul: 3, driftCashMul: 2 },
  },
  {
    id: 'p_ezber', family: 'perk', rarity: 'legendary', tags: ['local'], card: '', line: 'prk_ezber', upgradeOf: 'p_local',
    name: t('Know It by Heart', 'Ezbere Bilirim'),
    desc: t('Every fake street in the city is on the map.', 'Şehirdeki bütün sahte sokaklar haritada.'),
    mods: { revealFakes: 999, minimapFakes: true },
  },
];
