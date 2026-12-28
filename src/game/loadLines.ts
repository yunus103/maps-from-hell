import type { L10n, Mood } from './types';

// What is said about the load on the way (packageFx.ts; at most LINE_MAX per job). YOLDAŞ's lines are merged into LINES
// (lines.ts); an id with _m2 / _m3 is her take when she is Sinirli / Küplere binmiş. The parrot and the match commentator
// have voices of their own.

interface LoadLine {
  text: L10n;
  variants?: L10n[];
  mood: Mood;
  emoji: string;
}

const t = (en: string, tr: string): L10n => ({ en, tr });

export const LOAD_LINES = {
  load_eggs: {
    text: t("Crack. That wasn't one egg, that was a few.", 'Çıt etti bi şey. Kırdın galiba.'),
    variants: [
      t("You can't make an omelette without breaking eggs. You started on the road.", 'Omlet mi yapıyosun arkada sen?'),
      t('I heard a chick. No. That was a shell.', 'Kırdın yumurtaları ya, aferin.'),
    ],
    mood: 'sarcastic', emoji: '🥚💥',
  },
  load_eggs_m2: {
    text: t("You're carrying eggs, not gravel!", 'Yumurta taşıyosun lan, çakıl değil!'),
    variants: [t('Go on, break them all, make yourself menemen!', 'Kır hepsini, üstüne menemen yap bari!')],
    mood: 'annoyed', emoji: '🥚🤬',
  },
  load_cake: {
    text: t('The cake is sliding, sweetie. Go easy on that wheel.', 'Pasta kayıyo canım, yavaş dönsene biraz.'),
    variants: [t("Bends don't agree with this cake. Straight does.", 'Virajda kayıyo bu pasta. Düz git biraz, toparlanır.')],
    mood: 'panic', emoji: '🎂↔️',
  },
  load_cake_drop: {
    text: t('The end of the writing is gone. They can guess the rest.', 'Yazının ucu gitti. Neyse, anlarlar.'),
    variants: [
      t('A few letters fell off. Someone will be born with less.', 'Birkaç harf döküldü. Zaten okumadan yiyolar.'),
      t("It's shorter now. Call it modern.", 'Yazı kısaldı biraz. Bence böyle daha güzel.'),
    ],
    mood: 'sarcastic', emoji: '🎂🔤',
  },
  load_cake_drop_m2: {
    text: t("You wiped the cake like a blackboard!", 'Pastada yazı mazı bırakmadın be!'),
    mood: 'annoyed', emoji: '🎂🤬',
  },
  load_tier: {
    text: t('The top floor collapsed. The bride and groom are in the boot now.', 'Üst kat gitti. Gelinle damat bagajda şu an.'),
    variants: [
      t('They ordered four floors. This building failed inspection.', 'Pastanın katı çöktü ya. Müteahhidi kimdi bunun?'),
      t("One floor less. Say it's under construction.", 'Bi kat eksildi. Kaçak kattı, belediye yıktı dersin.'),
    ],
    mood: 'panic', emoji: '💒💥',
  },
  load_cone: {
    text: t("Half the cone ran down my hand. I don't have a hand, it still did.", 'Dondurma akıyo ya, koltuk battı.'),
    variants: [t("Step on it, dear, it's turning into soup.", 'Bas canım bas, çorba oldu bu.')],
    mood: 'panic', emoji: '🍦💧',
  },
  load_cone_m2: {
    text: t('Hurry up, at this rate we deliver a milkshake!', 'Yürü be, ayran oldu bu!'),
    mood: 'annoyed', emoji: '🍦🤬',
  },
  load_melon: {
    text: t('Thump. That was the watermelon, not me. You turn, it rolls.', 'Küt diye ses geldi ya, karpuz o. Korkma.'),
    variants: [t("It's rolling side to side back there. Take the bends slow and it stays put.", 'Karpuz oradan oraya yuvarlanıyo. Yavaş al şu virajı.')],
    mood: 'annoyed', emoji: '🍉↔️',
  },
  load_spin: {
    text: t("The washing machine switched itself to spin. That's not the car shaking, that's her.", 'Araba sallanmıyo, makine sıkmaya geçti.'),
    variants: [t('Spin cycle. Hold on tight, twelve hundred turns a minute.', 'Makine sıkmaya başladı, tutun bi yere!')],
    mood: 'panic', emoji: '🧺🌀',
  },
  load_hungry: {
    text: t("One bite. They'd never notice.", 'Bi ısırık alsak anlamazlar.'),
    variants: [
      t("That smell got all the way here. I don't have a nose, it still did.", 'Kokusu buraya kadar geldi, canım çekti ya.'),
      t("Tear a bit off the end, we'll call it road tax.", 'Ucundan azıcık kopar, yolda düştü deriz.'),
      t("I'm an app and I'm hungry. Think about what you do to me.", 'Uygulamayım ben, benim bile canım çekti.'),
    ],
    mood: 'helpful', emoji: '🤤🥙',
  },
  load_hungry_m2: {
    text: t("I'm hungry and I'm angry. Drive, or I'm eating it.", 'Zaten açım, sinirliyim. Çabuk sür, yerim bak bunu!'),
    mood: 'annoyed', emoji: '🤤😠',
  },
  load_bouquet: {
    text: t("For me? Oh, you shouldn't have, dear.", 'Bana mı aldın? Ay ne gerek vardı canım.'),
    variants: [t('Flowers? Shall I just put in my own address?', 'Çiçek mi o? Bana getirsene onu.')],
    mood: 'helpful', emoji: '💐😍',
  },
  load_bouquet_m2: {
    text: t('Who would take flowers from you.', 'Çiçek kim, sen kim.'),
    variants: [t("Not for me, is it? Of course not. Why would it be.", 'Bana değil di mi? Tabii canım, bana niye olsun.')],
    mood: 'offended', emoji: '💐😒',
  },
  load_bouquet_m3: {
    text: t("Who the hell takes flowers from you! You'll wilt those too!", 'Senden çiçek mi alınır lan! Soldurmuşsundur onu!'),
    mood: 'angry', emoji: '💐🤬',
  },
  load_fish: {
    text: t("I named the fish Nurettin. He looks like a Nurettin.", 'Balığın adını Nurettin koydum. Tam Nurettin tipi var.'),
    variants: [t('I looked at the fish, the fish looked at me. His name is Nurettin.', 'Balık bana bakıyo ya. Nurettin diyelim buna.')],
    mood: 'helpful', emoji: '🐠❤️',
  },
  load_fish_spill: {
    text: t("Nurettin's water is going down, and so am I.", 'Nurettin susuz kalıyo, yavaş git biraz.'),
    variants: [t('Slow down, Nurettin hit his head!', 'Yavaş ya, Nurettin kafayı cama vurdu!')],
    mood: 'panic', emoji: '🐠💦',
  },
  load_fish_bye: {
    text: t('Goodbye, Nurettin.', 'Güle güle Nurettin.'),
    variants: [
      t("Can't we keep him? Fine, fine. Goodbye, Nurettin.", 'Vermesek mi ya? İyi, tamam. Güle güle Nurettin.'),
      t('Goodbye, Nurettin. They better not forget his dinner.', 'Yemini unutmasınlar. Hadi Nurettin, kendine iyi bak.'),
    ],
    mood: 'sad', emoji: '🐠👋',
  },
  load_glass: {
    text: t('The sound changed, did you hear? One of them is out of tune.', 'Ses değişti duydun mu? Çatladı biri.'),
    variants: [t("Clinking is good. It's the silence I'm afraid of.", 'Şıngırdasın, sorun yok. Susarsa kork.')],
    mood: 'sarcastic', emoji: '🥂👂',
  },
  load_glass_m2: {
    text: t('You drive like an elephant in a glass shop!', 'Züccaciyeye girmiş fil gibi sürüyosun be!'),
    mood: 'annoyed', emoji: '🥂🐘',
  },
  load_growl: {
    text: t("The cat is growling. In your place I'd listen to at least one of us.", 'Kedi hırlıyo bak. Beni dinlemiyosun, bari onu dinle.'),
    variants: [t('It got angry. Take the bends softly or we both get scratched.', 'Kızdı bu. Yumuşak dön, ikimizi de tırmalar.')],
    mood: 'panic', emoji: '🐈😾',
  },
  load_purr: {
    text: t("Listen, it's purring. So you can drive.", 'Aa, mırlıyo. Demek ki istesen düzgün sürüyosun.'),
    mood: 'impressed', emoji: '🐈😻',
  },
  load_tv: {
    text: t("The TV switched itself on. There's a match, keep it down.", 'Televizyon kendi kendine açıldı. Maç varmış, sus iki dakika.'),
    mood: 'helpful', emoji: '📺⚽',
  },
  load_printer: {
    text: t("Don't read that! It's private.", 'Okuma onu ya, özel o!'),
    variants: [t("Is the printer on? Eyes on the road, not on the paper.", 'Yazıcı mı çalışıyo ne? Boş ver kâğıdı, yola bak sen.')],
    mood: 'panic', emoji: '🖨️🙈',
  },
  load_printer_m2: {
    text: t('Drop that paper, man!', 'Bırak lan o kâğıdı!'),
    mood: 'annoyed', emoji: '🖨️🤬',
  },
  load_parrot: {
    text: t('Shut that chicken up!', 'Sustur şu tavuğu ya!'),
    variants: [t("Don't listen to it. That's a bird, I'm the navigation.", 'Onu dinleme, kuş o. Navigasyon benim.')],
    mood: 'annoyed', emoji: '🦜🤐',
  },
  load_parrot_m2: {
    text: t('Shut up, chicken! I say where we go!', 'Kes lan tavuk! Yolu ben söylüyorum burda!'),
    mood: 'angry', emoji: '🦜🤬',
  },
} satisfies Record<string, LoadLine>;

export type LoadLineId = keyof typeof LOAD_LINES;

// The parrot learned to talk from her: calm words, and what it picks up once she is angry.
export const PARROT_LINES: Record<'left' | 'right', { calm: L10n; angry: L10n }> = {
  left: { calm: t('Left, dear! Left, dear!', 'Sola dön canım! Sola dön canım!'), angry: t('Left, man! Left, man!', 'Sola dön lan! Sola dön lan!') },
  right: { calm: t('Right, dear! Right, dear!', 'Sağa dön canım! Sağa dön canım!'), angry: t('Right, man! Right, man!', 'Sağa dön lan! Sağa dön lan!') },
};

export const TV_LINES: Record<'hit' | 'turn' | 'fast' | 'stop', L10n[]> = {
  hit: [
    t('Off the post! Unbelievable!', 'Direkten döndü! İnanılmaz bir pozisyon!'),
    t('What a tackle! The referee says play on!', 'Çok sert girdi, hakem devam diyor!'),
  ],
  turn: [
    t('He cuts in from the wing, the defender is still back there!', 'Kanattan kıvrıldı, rakip arkada kaldı!'),
    t('What a dribble! The crowd is on its feet!', 'Nasıl bir çalım bu! Tribünler ayakta!'),
  ],
  fast: [t("He's away with the ball, nobody can catch him!", 'Aldı topu gidiyor, durdurabilene aşk olsun!')],
  stop: [t('Play has stopped. The crowd is not happy.', 'Oyun durdu, tribünler ıslık çalıyor!')],
};

// Read off the paper, never spoken.
export const PRINTER_NOTES: L10n[] = [
  t('"Secret: the courier is cute. Do not tell."', '"Gizli: Kurye yakışıklı. Söyleme."'),
  t('"Secret: told three lies yesterday, two worked."', '"Gizli: Dün üç yalan attım, ikisini yedi."'),
  t('"Secret: safe code 1234. Change it."', '"Gizli: Kasanın şifresi 1234. Değiştir."'),
  t('"Secret: be nice today, start again tomorrow."', '"Gizli: Bugün iyi davran, yarın yine başlarsın."'),
  t('"Secret: I mix up left and right myself."', '"Gizli: Sağla solu ben de karıştırıyorum."'),
];
