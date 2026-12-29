import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { GRAPHICS_TIERS, MOBILE, TIER, guessTier } from '../quality';
import { settings, type FpsCap, type GraphicsTier } from '../settings';
import { el } from './hud';

// Copy and controls for the three performance choices, shared by the first-launch screen and the settings card.
export const GO = {
  title: { en: 'Set up your game', tr: 'Oyunu ayarla' },
  sub: { en: 'You can change all of this later in Settings.', tr: 'Bunların hepsini sonra Ayarlar\'dan değiştirebilirsin.' },
  graphics: { en: 'Graphics', tr: 'Grafik' },
  ultra: { en: 'Ultra Performance', tr: 'Ultra Performans' },
  low: MOBILE ? { en: 'Performance', tr: 'Performans' } : { en: 'Low', tr: 'Düşük' },
  medium: MOBILE ? { en: 'Balanced', tr: 'Dengeli' } : { en: 'Medium', tr: 'Orta' },
  high: MOBILE ? { en: 'Quality', tr: 'Kalite' } : { en: 'High', tr: 'Yüksek' },
  recommended: { en: 'recommended', tr: 'önerilen' },
  ultra_d: { en: 'No sun shadows, less distant detail and traffic.', tr: 'Güneş gölgeleri kapalı, uzak binalar daha sade, trafik seyrek.' },
  low_d: MOBILE ? { en: 'Sun shadows and lighter traffic.', tr: 'Güneş gölgeleri açık, trafik daha sakin.' } : { en: 'Simpler lighting, fewer cars and people. For old laptops and weak phones.', tr: 'Sade ışık, az araba ve yaya. Eski laptop ve zayıf telefonlar için.' },
  medium_d: MOBILE ? { en: 'Close to Quality, but easier on the phone. Fine for most phones.', tr: 'Kaliteye yakın görüntü, telefonu daha az yorar. Çoğu telefon için uygun.' } : { en: 'Balanced look and speed. Fine for most laptops.', tr: 'Dengeli görüntü ve hız. Çoğu laptop için uygun.' },
  high_d: MOBILE ? { en: 'Sharpest picture, more distant detail and a busier city. For newer phones.', tr: 'En net görüntü, uzakta daha çok ayrıntı, daha kalabalık şehir. Yeni telefonlar için.' } : { en: 'Shadows, soft occlusion and a busy city. Needs a decent graphics card.', tr: 'Gölgeler, yumuşak karartma ve kalabalık şehir. İyi bir ekran kartı ister.' },
  clip: { en: 'Clip recording', tr: 'Klip kaydı' },
  clip_on: { en: 'On', tr: 'Açık' },
  clip_off: { en: 'Off', tr: 'Kapalı' },
  clip_on_d: { en: 'Keeps the last seconds of driving so you can share a clip; uses some performance and battery.', tr: 'Son birkaç saniyelik sürüşü tutar, klip paylaşabilirsin; biraz performans ve pil harcar.' },
  clip_off_d: { en: 'No recording and no clip button: the most performance and battery.', tr: 'Kayıt ve klip düğmesi yok: en çok performans ve pil.' },
  fps: { en: 'FPS limit', tr: 'FPS sınırı' },
  fps30: { en: '30', tr: '30' },
  fps60: { en: '60', tr: '60' },
  fps0: { en: 'Unlimited', tr: 'Sınırsız' },
  fps30_d: { en: 'Runs cooler and lasts longer on battery, but motion looks less smooth.', tr: 'Daha az ısınır, pil daha uzun gider; hareket daha az akıcı görünür.' },
  fps60_d: { en: 'Smooth motion with moderate heat and battery use.', tr: 'Akıcı hareket, orta düzey ısı ve pil kullanımı.' },
  fps0_d: { en: 'As smooth as your screen allows (e.g. 144 Hz); hottest and hungriest.', tr: 'Ekranın izin verdiği kadar akıcı (örn. 144 Hz); en çok ısınır, en çok pil harcar.' },
  reload_note: { en: 'Changing graphics reloads the game.', tr: 'Grafiği değiştirmek oyunu yeniden yükler.' },
  apply: { en: 'Apply and reload', tr: 'Uygula ve yeniden yükle' },
  start: { en: 'Start', tr: 'Başla' },
} satisfies Record<string, L10n>;

export type Draft = { graphics: GraphicsTier; clip: boolean; fpsCap: FpsCap };

// A tier change navigates away. Don't save it or start the game until the page is reachable.
export function checkTierChange(draft: Draft, button: HTMLButtonElement, note: HTMLElement, apply: () => void) {
  const requested = draft.graphics;
  if (requested === TIER) return apply();
  button.disabled = true;
  const previous = note.textContent;
  note.textContent = tx({ tr: 'Bağlantı kontrol ediliyor…', en: 'Checking connection…' });
  window.__checkGamePage((ok) => {
    if (!button.isConnected) return;
    button.disabled = false;
    note.textContent = previous;
    if (document.hidden || requested !== draft.graphics || document.getElementById('graphics-recovery')) return;
    if (ok) {
      // An explicit choice should also work from a phone comparison link.
      const url = new URL(location.href);
      if (url.searchParams.has('tier')) {
        url.searchParams.delete('tier');
        history.replaceState(history.state, '', url);
      }
      apply();
    }
    else note.textContent = tx({
      tr: 'Oyun sunucusuna ulaşılamadı. Bağlantını kontrol edip tekrar dene.',
      en: 'Could not reach the game. Check your connection and try again.',
    });
  });
}

export const defaultClip = () => !MOBILE;
export const currentDraft = (): Draft => ({
  graphics: TIER,
  clip: settings.clip ?? defaultClip(),
  fpsCap: settings.fpsCap,
});

type Opt = { value: string; label: L10n; desc: L10n; tag?: L10n };
type Group = { label: L10n; opts: Opt[]; get(): string; set(v: string): void };

// compact: segmented buttons with only the picked option's line under them (settings card);
// otherwise every option is a card with its own line (first-launch screen).
// onChange fires after the draft changed.
export function buildGraphicsOptions(parent: HTMLElement, draft: Draft, compact: boolean, onChange: () => void) {
  const rec = guessTier();
  const groups: Group[] = [
    {
      label: GO.graphics,
      opts: GRAPHICS_TIERS.map((t) => ({ value: t, label: GO[t], desc: GO[`${t}_d`], tag: t === rec ? GO.recommended : undefined })),
      get: () => draft.graphics,
      set: (v) => (draft.graphics = v as GraphicsTier),
    },
    {
      label: GO.clip,
      opts: [
        { value: 'on', label: GO.clip_on, desc: GO.clip_on_d, tag: defaultClip() ? GO.recommended : undefined },
        { value: 'off', label: GO.clip_off, desc: GO.clip_off_d, tag: defaultClip() ? undefined : GO.recommended },
      ],
      get: () => (draft.clip ? 'on' : 'off'),
      set: (v) => (draft.clip = v === 'on'),
    },
    {
      label: GO.fps,
      opts: [
        { value: '30', label: GO.fps30, desc: GO.fps30_d },
        { value: '60', label: GO.fps60, desc: GO.fps60_d },
        { value: '0', label: GO.fps0, desc: GO.fps0_d },
      ],
      get: () => String(draft.fpsCap),
      set: (v) => (draft.fpsCap = Number(v) as FpsCap),
    },
  ];

  const syncs = groups.map((g) => {
    const box = el('div', `go-group${compact ? ' go-compact' : ''}`, parent);
    if (g.label === GO.clip) box.dataset.set = 'clip';
    el('div', 'go-label', box, tx(g.label));
    const row = el('div', 'go-opts', box);
    const note = compact ? el('div', 'set-sub go-note', box) : null;
    const btns = g.opts.map((o) => {
      const b = el('button', 'go-opt', row);
      b.type = 'button';
      b.value = o.value;
      b.setAttribute('role', 'radio');
      const head = el('span', 'go-opt-name', b, tx(o.label));
      if (o.tag && !compact) el('span', 'go-tag', head, tx(o.tag));
      if (!compact) el('span', 'go-opt-desc', b, tx(o.desc));
      b.onclick = () => {
        g.set(o.value);
        sync();
        onChange();
      };
      return b;
    });
    row.setAttribute('role', 'radiogroup');
    row.setAttribute('aria-label', tx(g.label));
    const sync = () => {
      g.opts.forEach((o, i) => btns[i].setAttribute('aria-checked', String(g.get() === o.value)));
      const cur = g.opts.find((o) => o.value === g.get())!;
      if (note) note.textContent = tx(cur.desc) + (cur.tag ? ` (${tx(cur.tag)})` : '');
    };
    sync();
    return sync;
  });
  return () => syncs.forEach((f) => f());
}

// Writes the draft to the settings; true when the graphics tier needs a reload to take effect.
export function applyDraft(d: Draft): boolean {
  settings.graphics = d.graphics;
  settings.clip = d.clip;
  settings.fpsCap = d.fpsCap;
  return d.graphics !== TIER;
}
