import { challengeCode, keepChallenge, readChallengeCode } from '../game/challenge';
import { dailyNumber } from '../game/dailyProgramme';
import { dailyLinkOpened } from '../game/telemetry';

// The Daily Route's link: the site's address with the result in ?rota= (game/challenge.ts).
const PARAM = 'rota';

export const dailyLinkQuery = (day: number, score: number): string => `${PARAM}=${challengeCode(day, score)}`;

/** Once at boot: takes the result out of the address, so that a reload or a copied address does not carry it on. */
export function takeDailyLink() {
  const url = new URL(location.href);
  const code = url.searchParams.get(PARAM);
  if (code === null) return;
  url.searchParams.delete(PARAM);
  history.replaceState(history.state, '', url);
  const today = dailyNumber();
  const link = readChallengeCode(code, today);
  if (!link) return;
  keepChallenge(link, today);
  dailyLinkOpened(link.day, link.day === today);
}
