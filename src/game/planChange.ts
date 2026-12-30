// The slip names tomorrow's hours before tomorrow's update is known. When that update moves the shift to the night, she
// has to answer for it. Plain TS.
import type { DayHours, L10n, ShiftState } from './types';
import { NIGHT_HOURS, careerHours } from './dayHours';
import { careerShifts } from './progression';
import { stillHeld } from './updates';
import { weekUpdates, weekView } from './week';

const t = (en: string, tr: string): L10n => ({ en, tr });
// Said instead of the Night Shift's own line.
export const PLAN_CHANGED: L10n[] = [
  t("Yeah, I know what I told you yesterday. Forget it. We start at nine tonight.", 'Ya dün sana başka saat demiştim di mi? Unut onu, akşam dokuzda başlıyoz.'),
  t("I moved your hours. Meant to tell you, slipped my mind. We're on nights.", 'Saatini değiştirdim, söyleyecektim aklımdan çıkmış valla. Gececiyiz artık.'),
  t('I made us a plan, then I got bored of it. Go nap, we work tonight.', 'Güzel plan yapmıştım, sonra sıkıldım bozdum. Git bi uyu, gece çalışıyoz.'),
];
export const PLAN_CHANGED_EMOJI = '🗓️❌🌙';

/** The next shift's hours as far as the slip can know them: a Night Shift that stays installed keeps it in the night. */
export function plannedHours(): DayHours {
  return stillHeld(weekUpdates(), weekView().shift).includes('night') ? NIGHT_HOURS : careerHours(careerShifts());
}

/** The hours the last slip promised for this shift, if today's update broke them. A week's first shift had no promise. */
export function brokenPlan(s: Pick<ShiftState, 'week' | 'activeUpdates'>): DayHours | null {
  const today = s.activeUpdates[s.activeUpdates.length - 1];
  return s.week && s.week.shift > 1 && today?.id === 'night' ? careerHours(careerShifts()) : null;
}

/** The same take for the voice and the screen, however often the shift is quit and started again. */
export const planWord = (): L10n => PLAN_CHANGED[careerShifts() % PLAN_CHANGED.length];
