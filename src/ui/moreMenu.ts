import './moreMenu.css';
import type { L10n } from '../game/types';
import { comingCities } from '../game/cities';
import { getLang, tx } from '../game/lang';
import { openCardGuide } from './cardGuide';
import { openDialog } from './dialog';
import { createTitleFullscreenButtons } from './fullscreen';
import { FB, openFeedback } from './feedbackForm';
import { openGuideBook } from './guideBook';
import { el } from './hud';
import { privacyLink } from './pauseMenu';
import { RANKS_LABEL, openRanks } from './rankPanel';
import { openSettings, SS } from './settingsPanel';
import { S } from './strings';

const ABOUT: L10n = { en: 'About the game', tr: 'Oyun hakkında' };

// The title's second level: everything a player doesn't need before each shift.
export function openMoreMenu(o: {
  host: HTMLElement; // the title screen
  root: HTMLElement; // #ui, where the card guide lives
  opener: HTMLElement;
  replayIntro(): void;
  replayFinale(): void;
  toggleLang(): void;
  langToggle(parent: HTMLElement): void;
  records(parent: HTMLElement): void;
}) {
  const d = openDialog(o.host, {
    cls: 'dlg-more', title: S.more, opener: o.opener,
    onKey: (e) => {
      if (e.key.toLowerCase() !== 'l') return false;
      o.toggleLang();
      return true;
    },
  });
  const btns = el('div', 'more-btns', d.body);
  // The menu closes first: two open dialogs would fight over the keys.
  const item = (label: L10n, open: () => void) => {
    const b = el('button', 'btn btn-secondary', btns);
    b.type = 'button';
    el('span', 'btn-label', b, tx(label));
    b.onclick = () => {
      d.close();
      open();
    };
  };
  item(RANKS_LABEL, () => openRanks(o.host, o.opener, o.replayFinale));
  item(S.guide_btn, () => openCardGuide(o.root));
  item(S.replay_intro, o.replayIntro);
  item(S.guide_again, () => openGuideBook(o.host, o.opener));
  item(SS.settings, () => openSettings(o.host, o.opener));
  item(FB.title, () => openFeedback(o.host, o.opener));
  const row = el('div', 'more-row', d.body);
  o.langToggle(row);
  createTitleFullscreenButtons(row);
  const links = el('div', 'more-links', row);
  const about = el('a', 'privacy-link', links, tx(ABOUT));
  about.href = getLang() === 'tr' ? '/hakkinda/' : '/en/';
  about.target = '_blank';
  about.rel = 'noopener';
  privacyLink(links);
  o.records(d.body);
  const soon = comingCities();
  if (soon.length) el('p', 'more-soon', d.body, `${tx(S.cities_soon)} ${soon.map((c) => tx(c.name)).join(' · ')}`);
  return d;
}
