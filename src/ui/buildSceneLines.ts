// What is said in the cutscenes of the car from the scrapyard, and the words on them. Data only: the voicing tools can read
// it (tools/audio/collect.mjs), and a line plays its clip as soon as there is one.
import type { BuildStep } from '../game/builds';
import type { L10n, Mood } from '../game/types';

export type SceneSpeaker = 'mechanic' | 'yoldas'; // tools/audio/voices.json
export interface SceneLine { at: number; who: SceneSpeaker; text: L10n; mood?: Mood; face?: string } // at: s into the scene; face: ui/yoldas/<face>

const usta = (at: number, tr: string, en: string): SceneLine => ({ at, who: 'mechanic', text: { tr, en } });
const yoldas = (at: number, face: string, mood: Mood, tr: string, en: string): SceneLine => ({ at, who: 'yoldas', text: { tr, en }, mood, face });

export const SCENE_LINES: Record<BuildStep, SceneLine[]> = {
  shell: [
    usta(0.9, 'Bak hele, altından ne çıktı! Dedesinden kalmış, kıymetini bilen olmamış.', 'Well look what was under there! Grandad’s, and nobody knew what they had.'),
    yoldas(5.6, 'passive_aggressive.png', 'passive_aggressive', 'Buna araba mı diyosun? Tetanos aşın var mı senin?', 'You call that a car? When was your last tetanus shot?'),
  ],
  wheels: [
    usta(1.0, 'Dördü de aynı arabadan, yemin ederim. Hangi arabadan, onu sorma.', 'All four off the same car, I swear. Just don’t ask which car.'),
    yoldas(6.5, 'impressed.png', 'impressed', 'Aa, ayağa kalktı ayol.', 'Oh my, it’s standing up.'),
  ],
  engine: [
    usta(2.5, 'Besmeleyi çek, basıyorum.', 'Say a little prayer, here goes.'),
    yoldas(4.8, 'annoyed.png', 'sarcastic', 'Bi de vurdur istersen.', 'Shall we push it, maybe?'),
    usta(7.9, 'Duydun mu lan! Mahalle ayağa kalktı!', 'You hear that! We just woke the whole street!'),
  ],
  paint: [
    usta(0.6, 'Seç bakalım. Sonradan “abi mavi olsaydı” yok ha.', 'Go on, pick. And no “should’ve been blue” afterwards.'),
    yoldas(4.4, 'impressed.png', 'impressed', 'Vay be, kız istemeye gidilir bununla.', 'Look at that. You could propose in this.'),
  ],
  bumper: [
    usta(0.8, 'Bunu bi koyun tüccarından aldım. Adam ağladı verirken.', 'Got this off a sheep trader. The man cried handing it over.'),
    yoldas(6.6, 'panic.png', 'panic', 'Bana doğru çevirme şunu!', 'Don’t you point that thing at me!'),
  ],
  extras: [
    usta(0.8, 'Kadıköy vapurundan söktük. Kaptan hâlâ arıyo.', 'Took it off the Kadıköy ferry. The captain’s still looking.'),
    yoldas(6.0, 'impressed.png', 'impressed', 'Bana da bi kasket düştü. Kaptan de bana artık.', 'And I got the cap. It’s Captain to you now.'),
  ],
  key: [
    usta(0.4, 'Al oğlum, hayrını gör. Çizersen küserim.', 'Here, son, enjoy it. One scratch and we’re not speaking.'),
    yoldas(7.0, 'helpful.png', 'helpful', 'Bas bas, kim tutar bizi!', 'Floor it, who’s going to stop us!'),
  ],
};
/** The colour was chosen some other time: the paint without its question. */
export const PAINT_SETTLED = usta(0.6, 'Renk belli zaten. Çekil şöyle, üstün başın boya olmasın.', 'Colour’s settled. Step back, or you’ll be wearing it.');
export const linesOf = (step: BuildStep, picks: boolean): SceneLine[] =>
  step === 'paint' && !picks ? [PAINT_SETTLED, SCENE_LINES.paint[1]] : SCENE_LINES[step];

export const SCENE_TEXT = {
  usta: { tr: 'Rıza Usta', en: 'Master Rıza' },
  day: { tr: '{n}. GÜN', en: 'DAY {n}' },
  skip: { tr: 'Geç', en: 'Skip' },
  pick: { tr: 'Rengini seç', en: 'Pick your colour' },
  spray: { tr: 'Boya gitsin', en: 'Paint it' },
} satisfies Record<string, L10n>;

/** On the stamp: a word or two. */
export const SCENE_TITLE: Record<BuildStep, L10n> = {
  shell: { tr: 'Hurdalık', en: 'The scrapyard' },
  wheels: { tr: 'Tekerlekler', en: 'The wheels' },
  engine: { tr: 'Motor', en: 'The engine' },
  paint: { tr: 'Boya', en: 'The paint' },
  bumper: { tr: 'Koçbaşı', en: 'The ram' },
  extras: { tr: 'Vapur düdüğü', en: 'The ferry horn' },
  key: { tr: 'Anahtar', en: 'The key' },
};
