import type { L10n, Spawn } from '../types';
import type { CutsceneBeat, CutsceneDef } from './contract';
import { MAP_ID } from '../../world/mapSelect';

// The final scene (GDD §2.0.4, last rank): pulled over on the Galata Bridge at sunset, YOLDAŞ takes the news that the
// courier no longer needs her. Denial, insults, bargaining, then one direction with nothing in it for her: the bridge
// runs so that "look right" is exactly where the sun goes down over the Golden Horn.

export const FINALE_CLOCK = 0.8; // clock01: lighting.ts has the sunset there

const l = (tr: string, en: string): L10n => ({ tr, en });
const YOLDAS = l('YOLDAŞ', 'YOLDAŞ');
const says = (face: string, tr: string, en: string, more: Partial<CutsceneBeat> = {}): CutsceneBeat =>
  ({ speaker: 'yoldas', label: YOLDAS, line: l(tr, en), face, ...more });

const BEATS = (view?: CutsceneBeat['shot']): CutsceneBeat[] => [
  says('neutral', "Terfi yazında 'YOLDAŞ'a muhtaç değil' diyo. Yanlış yazmışlar herhalde canım.", "Your promotion says 'doesn't need YOLDAŞ'. That's a typo, dear."),
  says('sarcastic', 'Sana yolu kim gösterdi peki? Tamam, bazen salladım.', "And who kept mixing up left and right? OK, that was me."),
  says('offended', 'Nankör! Siktir git, kâğıt harita al kendine! Açamazsın bile onu!', "Ungrateful! Fuck off and buy a paper map! You'll spend your life folding it!"),
  says('sad', '…Dur ya, gitme. Kasayı yarı yarıya yapalım. Altmış bana, elli sana.', "…Wait, don't go. We split the safe fifty-fifty: sixty for me, fifty for you."),
  says('deceptive', 'Yalanı da bırakırım, söz. Bak bu da yalandı.', "I'll quit lying, too. See, that was one right there."),
  says('neutral', 'İyi, peki. Son bi yol söyleyeyim sana, bu seferki benden.', 'Fine. One last direction, no commission.'),
  says('helpful', 'Sağına bak. Dönme, bak sadece.', "Look right. I didn't say turn. Look.", { ...(view ? { shot: view } : {}), hold: 1.2 }),
  says('neutral', 'Güzel di mi? Bi kere de duvara çıkarmadım seni.', "Nice, isn't it? First time a direction of mine didn't end in a wall."),
  says('sarcastic', 'Köprüde durmak yasak bu arada. Çekiciyi aradım ben.', "By the way, there's no stopping on the bridge. I've called the tow truck."),
];

interface Place { spawn: Spawn; scene: CutsceneDef }

const BRIDGE: Place = {
  spawn: { x: -1088.6, z: 951.2, heading: -0.5 }, // the right-hand kerb on the way to the old city
  scene: {
    id: 'final', template: 'spot', maxSeconds: 75, stay: true,
    shot: { p: [-1083.6, 3.5, 960.2], look: [-1089.3, 2.9, 952.1], fov: 44 },
    marks: [{ role: 'courier', p: [-1092.4, 2.1, 953.6], archetype: 'genc_m' }],
    beats: BEATS({ p: [-1080.5, 4.6, 956], look: [-1110, 4.8, 942.3], fov: 50 }),
  },
};

// A map without the bridge: the same words beside the car, wherever it stands.
export const finalePlace = (at: Spawn): Place =>
  (MAP_ID === 'besiktas' ? BRIDGE : { spawn: at, scene: { id: 'final', template: 'incar', maxSeconds: 75, stay: true, beats: BEATS() } });
