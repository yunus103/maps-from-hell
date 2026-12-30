import type { L10n, Mood } from './types';

// YOLDAŞ at a junction where the player already fell for her in an earlier shift (rematch.ts). Read by
// tools/audio/collect.mjs.

// yesterday: only true for the shift right before this one. wall: she sent them into the very same closed road again.
// paid: she has made money here.
export interface RematchLine { text: L10n; only?: 'yesterday' | 'wall' | 'paid' }

const t = (tr: string, en: string, only?: RematchLine['only']): RematchLine => ({ text: { tr, en }, ...(only ? { only } : {}) });

// won: seen through this time. again: fooled a second time. always: three times and more.
export type RematchCase = 'won' | 'again' | 'always';
export const REMATCH_LINES: Record<RematchCase, { mood: Mood; emoji: string; lines: RematchLine[] }> = {
  won: {
    mood: 'offended', emoji: '😳',
    lines: [
      t('Demek öğrenmişsin. Neyse, başka sokak buluruz.', 'So you learned. Fine, we will find another street.'),
      t('Aa, burayı unutmamışsın. Unutursun sanmıştım ya.', 'Oh, you remembered this one. I was so sure you would forget.'),
      t('Aynı numara iki kere tutmuyo demek. Aklımda.', 'So the same trick does not work twice. Noted.'),
      t('Dün yedin, bugün niye yemiyosun? Tadı mı kaçtı?', 'You bit yesterday, why not today? Gone stale?', 'yesterday'),
      t('Yapma ya, burası benim şanslı köşemdi.', 'Oh, come on, this was my lucky corner.', 'paid'),
      t('Tamam lan, ödeştik. Uzatma.', 'All right, we are even. Do not rub it in.'),
      t('Hadi ya. Ezberlemişsin burayı.', 'No way. You know this one by heart now.'),
      t('Geçende paranı aldım diye mi bu surat?', 'Is that face because I took your money the other day?', 'paid'),
    ],
  },
  again: {
    mood: 'confused', emoji: '🤦',
    lines: [
      t('Hayda… Dün burada yemiştin ama.', 'Oh dear… You fell for this right here yesterday.', 'yesterday'),
      t('İki gündür aynı duvara giriyosun. Ben artık kendimi suçlu hissediyorum.', 'Two days running, the same wall. I am starting to feel guilty.', 'wall'),
      t('İki gündür aynı köşe, aynı numara. Ben artık kendimi suçlu hissediyorum.', 'Two days running, same corner, same trick. I am starting to feel guilty.', 'yesterday'),
      t('Gene mi burası? Valla ben utandım.', 'This corner again? Honestly, I am embarrassed.'),
      t('İkinci kez ya. Hiç mi tanıdık gelmedi?', 'That is twice now. Did nothing look familiar?'),
      t('Dün ne dediysem onu dedim. Kelimesi kelimesine.', 'I said what I said yesterday. Word for word.', 'yesterday'),
      t('Sen seviyosun galiba bu köşeyi.', 'I think you just like this corner.'),
      t('Aynı yerden ikinci ekmek. Bereketli köşeymiş.', 'Second helping from the same spot. Fertile ground, this.', 'paid'),
      t('Yeni yalan arıyodum ben de. Eskisi yetiyomuş.', 'And I was working on a new lie. The old one still does it.'),
    ],
  },
  always: {
    mood: 'sad', emoji: '😮‍💨',
    lines: [
      t('Kaçıncı oldu bu? Senin adını versinler artık buraya.', 'How many times is that? They should name this place after you.'),
      t('Ben artık zevk almıyorum bak, ciddi diyorum.', 'Look, this is no fun for me any more. I mean it.'),
      t('Bi sandalye koyalım şuraya, hep burdayız.', 'Let us put a chair here, we never leave.'),
      t('Sen iyi misin? Bak hep aynı yer, hep aynı yalan.', 'Are you all right? It is always this place, always this lie.'),
      t('Ya bi kere de yeme be, heyecanı kalmadı.', 'Oh, just once do not fall for it. Where is the thrill?'),
      t('Bu köşenin kirasını çıkardım sayende.', 'You have paid the rent on this corner for me.', 'paid'),
      t('Vicdanım tam burda sızlıyo. Tam bu köşede.', 'This is where my conscience aches. Right at this corner.'),
    ],
  },
};
