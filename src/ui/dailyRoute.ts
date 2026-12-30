import './dailyRoute.css';
import { challengeOn, type Challenge } from '../game/challenge';
import { dailyTheme, type DailyTheme } from '../game/dailyProgramme';
import { tx } from '../game/lang';
import type { DailyStatus, L10n, SavedRun, ShiftSummary } from '../game/types';
import { VEHICLES } from '../game/vehicles';
import { decimal } from './format';
import { el, money, pic } from './hud';
import { vehiclePic } from './pics';
import { runNote } from './resumeButtons';
import { S } from './strings';

const signed = (pay: number): string => (pay < 0 ? `−${money(-pay)}` : money(pay));
const car = (theme: DailyTheme) => pic(vehiclePic(theme.vehicle), VEHICLES[theme.vehicle].emoji, 'daily-car');

/** "Taxi · Passenger Day" */
export const dayName = (day: number): string => {
  const theme = dailyTheme(day);
  return `${tx(VEHICLES[theme.vehicle].name)} · ${tx(theme.name)}`;
};

function friendLine(c: Challenge, mine?: number): string {
  if (c.kind === 'old') return tx(S.daily_friend_old, { n: c.day });
  const pay = money(c.score);
  if (mine === undefined) return tx(S.daily_friend, { pay });
  const ahead = c.score - Math.round(mine);
  return tx(ahead > 0 ? S.daily_friend_ahead : ahead < 0 ? S.daily_friend_beaten : S.daily_friend_tie, { pay, n: money(ahead) });
}

type Button = (parent: HTMLElement, label: L10n, key: string, onClick: () => void, cls?: string) => HTMLButtonElement;

/** The title's button. Played with a result: it reopens it. Played and lost halfway: locked until tomorrow. */
export function dailyButton(parent: HTMLElement, button: Button, d: DailyStatus, run: SavedRun | null, start: () => void) {
  const challenge = challengeOn(d.day);
  const waiting = challenge?.kind === 'today' && !d.played;
  const result = d.played ? d.summary : undefined;
  let label = tx(S.daily_btn, { n: d.day });
  if (result) label += ` · ${signed(result.total)} · ★\u00a0${decimal(result.rating, 1)}`;
  else if (d.running) label += ` · ${tx(S.daily_running)}`;
  const b = button(parent, { en: label, tr: label }, 'D', start, `btn-secondary btn-daily${d.running ? ' btn-resume' : ''}${waiting ? ' btn-challenge' : ''}`);
  if (d.played && !result && !d.running) b.disabled = true;
  if (waiting) parent.prepend(b);
  b.prepend(car(dailyTheme(d.played && !d.running ? d.day + 1 : d.day)));

  const hints: string[] = [];
  if (d.running && run) hints.push(runNote(run));
  else if (d.played) {
    // Both on one line: who won is on the slip.
    const next = VEHICLES[dailyTheme(d.day + 1).vehicle].name;
    if (challenge?.kind === 'today' && result) hints.push(`${tx(S.daily_friend_short, { pay: money(challenge.score) })} · ${tx(S.daily_tomorrow, { what: tx(next) })}`);
    else hints.push(tx(S.daily_tomorrow, { what: dayName(d.day + 1) }));
  } else {
    if (challenge) hints.push(friendLine(challenge));
    hints.push(dayName(d.day));
  }
  for (const h of hints) b.querySelector('.btn-label')!.append(el('small', 'daily-hint', undefined, h));
}

/** On the notice the shift opens with: the vehicle everybody got, and what the day is about. */
export function dayRow(parent: HTMLElement, day: number) {
  const row = el('div', 'news-day', parent);
  row.append(car(dailyTheme(day)));
  const text = el('div', '', row);
  el('strong', '', text, dayName(day));
  el('small', '', text, `${tx(dailyTheme(day).pitch)} ${tx(S.daily_once)}`);
}

/** On the slip, next to a friend's result. */
export function friendResult(parent: HTMLElement, sum: ShiftSummary) {
  const challenge = sum.daily ? challengeOn(sum.daily) : null;
  if (challenge?.kind !== 'today') return;
  el('p', `end-friend${sum.total > challenge.score ? ' won' : ''}`, parent, friendLine(challenge, sum.total));
}
