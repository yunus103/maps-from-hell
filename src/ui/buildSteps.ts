// The seven days of a car from the scrapyard, in words and small pictures: the title card, the slip and the garage share them.
import type { BuildStep } from '../game/builds';
import type { L10n } from '../game/types';

interface StepText {
  pic: string;
  part: L10n; // what the day brings
  done: L10n; // the news once it is on the car
  usta: L10n; // Rıza Usta, the evening before
}

export const STEP: Record<BuildStep, StepText> = {
  shell: {
    pic: 'ui/build/shell.webp',
    part: { tr: 'Hurdalıktan kasa', en: 'A scrapyard shell' },
    done: { tr: '{car} hurdalıktan çıktı', en: 'The {car} is out of the scrapyard' },
    usta: { tr: 'Hurdalıkta bi kasa gördüm, yarın gel de bakalım.', en: 'Saw a shell down at the scrapyard. Come by tomorrow, we’ll take a look.' },
  },
  wheels: {
    pic: 'ui/garage/tyre.webp',
    part: { tr: 'Dört tekerlek', en: 'Four wheels' },
    done: { tr: '{car} tekerlerinin üstünde', en: 'The {car} is on its wheels' },
    usta: { tr: 'Yarın gel de tekerlerini takalım, takozun üstünde durmaz bu.', en: 'Come by tomorrow, we’ll put the wheels on. Can’t leave it up on blocks.' },
  },
  engine: {
    pic: 'ui/garage/engine.webp',
    part: { tr: 'Motor', en: 'The engine' },
    done: { tr: '{car} çalıştı', en: 'The {car} runs' },
    usta: { tr: 'Motorunu buldum valla, yarın gel çalıştıralım.', en: 'Found you an engine, honest. Come tomorrow, we’ll fire it up.' },
  },
  paint: {
    pic: 'ui/garage/spray.webp',
    part: { tr: 'Boya, rengini sen seç', en: 'Paint, your colour' },
    done: { tr: '{car} boyandı', en: 'The {car} has its paint' },
    usta: { tr: 'Rengini düşün de gel, yarın boyuyoruz.', en: 'Have a think about the colour, we’re painting tomorrow.' },
  },
  bumper: {
    pic: 'ui/garage/front_kocbasi.webp',
    part: { tr: 'Tampon ve Koçbaşı', en: 'Bumper and ram' },
    done: { tr: '{car} koçbaşını taktı', en: 'The {car} got its battering ram' },
    usta: { tr: 'Yarın önüne bi koçbaşı takıyorum, yol kendi açılır artık.', en: 'Tomorrow I’m bolting a ram on the nose. Traffic will sort itself out.' },
  },
  extras: {
    pic: 'ui/garage/horn_vapur.webp',
    part: { tr: 'Vapur düdüğü, bir de kasket', en: 'Ferry horn and cap' },
    done: { tr: '{car} düdüğünü aldı, YOLDAŞ kasketini', en: 'A new horn, and a cap for YOLDAŞ' },
    usta: { tr: 'Vapurdan düdük söktüm, sorma. Yarın gel takalım.', en: 'Got a horn off a ferry, don’t ask. Come by tomorrow.' },
  },
  key: {
    pic: 'ui/build/key.webp',
    part: { tr: 'Anahtar, araba senin', en: 'The key: it’s yours' },
    done: { tr: '{car} artık senin!', en: 'The {car} is yours!' },
    usta: { tr: 'Bitti sayılır ya, yarın gel anahtarını al.', en: 'It’s as good as done. Come tomorrow and get your key.' },
  },
};
