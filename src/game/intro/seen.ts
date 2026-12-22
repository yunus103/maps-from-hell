import { readText, writeText } from '../../storage';

// Finished or skipped once: the intro never starts on its own again (the title menu replays it).
const SEEN_KEY = 'mfh.intro.v1';
export const introSeen = (): boolean => readText(SEEN_KEY) !== null;
export const markIntroSeen = () => writeText(SEEN_KEY, '1');
