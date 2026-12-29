import './guideBook.css';
import { GUIDE_BOOK, restartGuide } from '../game/guide';
import { tx } from '../game/lang';
import { openDialog } from './dialog';
import { el } from './hud';
import { S } from './strings';
import { isTouch } from './touch';

// The whole screen guide to read at once, from the title's menu. Its button brings the boxes back while playing.
export function openGuideBook(host: HTMLElement, opener: HTMLElement | null) {
  const d = openDialog(host, { cls: 'dlg-guide', title: S.guide_again, opener });
  for (const part of GUIDE_BOOK) {
    const sec = el('section', 'gb-part', d.body);
    el('h3', 'gb-head', sec, tx(part.title));
    const list = el('dl', 'gb-list', sec);
    for (const s of part.steps) {
      const row = el('div', 'gb-row', list);
      el('dt', '', row, tx(s.title));
      el('dd', '', row, tx(isTouch() && s.touchText ? s.touchText : s.text));
    }
  }
  const again = el('button', 'btn btn-secondary gb-again', d.body);
  again.type = 'button';
  el('span', 'btn-label', again, tx(S.guide_replay));
  again.onclick = () => {
    d.close();
    restartGuide();
  };
}
