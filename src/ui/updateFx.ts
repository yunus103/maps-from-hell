import './updateFx.css';
import { tx } from '../game/lang';
import type { HudView, L10n } from '../game/types';
import { el, pic } from './hud';
import { S } from './strings';

// What some of YOLDAŞ's updates do to her phone: fullscreen ads over it, the battery dropping out, and small tags on its
// edge (today's sponsor, the seconds left of the Premium trial). The target arrow goes with the ads and the battery.
const AD_FIRST = 9; // s of driving before the first ad
const AD_EVERY = 26; // s from the end of one to the next
const AD_LONG = 6; // s
const AD_LOCKED = 1; // s before it can be skipped

type Ad = { icon: string; title: L10n; text: L10n };
const ADS: Ad[] = [
  { icon: 'ads/doner', title: { en: 'HALF A DÖNER', tr: 'YARIM DÖNER' }, text: { en: 'Buy one, get the other half too.', tr: 'Bir yarım al, öbür yarımı da senin olsun.' } },
  { icon: 'garage/nazar', title: { en: 'EVIL EYE PRO', tr: 'NAZAR PRO' }, text: { en: 'Blocks 99% of your mother-in-law.', tr: 'Kaynananın %99’unu engeller.' } },
  { icon: 'ads/flat', title: { en: 'FLAT, SEA VIEW', tr: 'DENİZ GÖREN DAİRE' }, text: { en: 'If you lean out. Hold on tight.', tr: 'Sarkarsan görüyor. Sıkı tutun.' } },
  { icon: 'ads/hair', title: { en: 'HAIR IN 3 DAYS', tr: '3 GÜNDE SAÇ' }, text: { en: 'Whose hair, we do not say.', tr: 'Kimin saçı, orasını karıştırma.' } },
  { icon: 'ads/wreck', title: { en: 'OWNED BY A LADY', tr: 'BAYANDAN TEMİZ' }, text: { en: 'She only drove it into walls.', tr: 'Hatasız, sadece duvara girdi.' } },
  { icon: 'ads/fortune', title: { en: 'COFFEE FORTUNES', tr: 'KAHVE FALI' }, text: { en: 'I see a road. It is closed.', tr: 'Sana bir yol görünüyor. O da kapalı.' } },
];

export function createUpdateFx(hud: HTMLElement, phone: HTMLElement, screen: HTMLElement) {
  const tags = el('div', 'phone-tags', phone);
  const sponsorTag = el('span', 'phone-tag', tags);
  pic('ui/items/megaphone.webp', '📣', 'tag-ico', sponsorTag);
  const sponsor = el('span', 'tag-text', sponsorTag);
  const trialTag = el('span', 'phone-tag num', tags);
  pic('ui/items/diamond.webp', '💎', 'tag-ico', trialTag);
  const trial = el('span', 'tag-text', trialTag);
  const low = el('div', 'phone-low', screen);
  el('div', 'dead-batt', low);
  const lowText = el('div', 'dead-text num', low);
  const ad = el('button', 'phone-ad', phone);
  ad.type = 'button';
  const adIcon = el('img', 'ad-ico', ad);
  adIcon.alt = '';
  const adTitle = el('span', 'ad-title', ad);
  const adText = el('span', 'ad-text', ad);
  const adSkip = el('span', 'ad-skip', ad);

  let next = 0; // performance.now() of the next ad
  let until = 0; // ... and when the one on screen ends
  let shown = -1;
  let order = Math.floor(Math.random() * ADS.length);

  function closeAd(now: number) {
    until = 0;
    next = now + AD_EVERY * 1000;
    hud.classList.remove('fx-ad');
  }
  function skip() {
    const now = performance.now();
    if (until && now > until - (AD_LONG - AD_LOCKED) * 1000) closeAd(now);
  }
  ad.onclick = skip;
  addEventListener('keydown', (e) => {
    if (e.code === 'KeyX' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) skip();
  });

  function updateAd(on: boolean) {
    const now = performance.now();
    if (!on) {
      if (until) closeAd(now);
      next = now + AD_FIRST * 1000;
      return;
    }
    if (until && now >= until) return closeAd(now);
    if (until || now < next) {
      ad.classList.toggle('can-skip', until > 0 && now > until - (AD_LONG - AD_LOCKED) * 1000);
      return;
    }
    const a = ADS[order++ % ADS.length];
    adIcon.src = `ui/${a.icon}.webp`;
    adTitle.textContent = tx(a.title);
    adText.textContent = tx(a.text);
    adSkip.textContent = tx(S.ad_skip);
    until = now + AD_LONG * 1000;
    hud.classList.add('fx-ad');
  }

  return (v: HudView) => {
    const { mods, phase, sponsor: shop } = v.shift;
    const driving = phase === 'driving';
    updateAd(driving && mods.ad && !mods.phoneDead && v.shift.order !== null);
    const flicker = driving && mods.battery && !mods.phoneDead;
    if (hud.classList.contains('fx-battery') !== flicker) {
      hud.classList.toggle('fx-battery', flicker);
      lowText.textContent = tx(S.battery_low);
    }
    const shop2 = shop ? tx(shop.name) : '';
    if (sponsor.textContent !== shop2) sponsor.textContent = shop2;
    const left = v.nav.trial === undefined ? -1 : Math.ceil(v.nav.trial);
    if (left !== shown) {
      shown = left;
      trial.textContent = left < 0 ? '' : `Premium 0:${String(left).padStart(2, '0')}`;
    }
  };
}
