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
    text: t("Crack. That wasn't one egg, that was a few.", 'Çıt dedi. Biri değil, birkaçı gitti.'),
    variants: [
      t("You can't make an omelette without breaking eggs. You started on the road.", 'Yumurta kırmadan omlet olmaz da, sen yolda başladın.'),
      t('I heard a chick. No. That was a shell.', 'Civciv sesi sandım. Kabukmuş.'),
    ],
    mood: 'sarcastic', emoji: '🥚💥',
  },
  load_eggs_m2: {
    text: t("You're carrying eggs, not gravel!", 'Yumurta taşıyosun lan, çakıl değil!'),
    variants: [t('Go on, break them all, make yourself menemen!', 'Kır kır, hepsini kır, üstüne de menemen ye!')],
    mood: 'annoyed', emoji: '🥚🤬',
  },
  load_cake: {
    text: t('The cake is sliding, sweetie. Go easy on that wheel.', 'Pasta kayıyo canım, direksiyonu okşa biraz.'),
    variants: [t("Bends don't agree with this cake. Straight does.", 'Bu pastaya viraj yaramıyo. Düz gidince kendine geliyo.')],
    mood: 'panic', emoji: '🎂↔️',
  },
  load_cake_drop: {
    text: t('The end of the writing is gone. They can guess the rest.', 'Yazının ucu gitti. Gerisini tahmin ederler artık.'),
    variants: [
      t('A few letters fell off. Someone will be born with less.', 'Birkaç harf döküldü. Çocuk eksik doğmuş olacak.'),
      t("It's shorter now. Call it modern.", 'Yazı kısaldı. Sade olmuş, moda bu.'),
    ],
    mood: 'sarcastic', emoji: '🎂🔤',
  },
  load_cake_drop_m2: {
    text: t("You wiped the cake like a blackboard!", 'Pastayı yazı tahtası gibi sildin be!'),
    mood: 'annoyed', emoji: '🎂🤬',
  },
  load_tier: {
    text: t('The top floor collapsed. The bride and groom are in the boot now.', 'En üst kat çöktü. Gelinle damat şu an bagajda.'),
    variants: [
      t('They ordered four floors. This building failed inspection.', 'Dört kat istediler, bina depreme dayanıksız çıktı.'),
      t("One floor less. Say it's under construction.", 'Bir kat eksildi. Kaçak kattı, yıkıldı dersin.'),
    ],
    mood: 'panic', emoji: '💒💥',
  },
  load_cone: {
    text: t("Half the cone ran down my hand. I don't have a hand, it still did.", 'Külahın yarısı elime aktı. Elim yok, yine de aktı.'),
    variants: [t("Step on it, dear, it's turning into soup.", 'Bas canım bas, çorbaya dönüyo bu.')],
    mood: 'panic', emoji: '🍦💧',
  },
  load_cone_m2: {
    text: t('Hurry up, at this rate we deliver a milkshake!', 'Yürü be, bu gidişle ayran teslim edicez!'),
    mood: 'annoyed', emoji: '🍦🤬',
  },
  load_melon: {
    text: t('Thump. That was the watermelon, not me. You turn, it rolls.', 'Küt! O ben değilim, karpuz. Sen döndükçe o da yuvarlanıyo.'),
    variants: [t("It's rolling side to side back there. Take the bends slow and it stays put.", 'Arkada bi o yana bi bu yana. Virajı yavaş al, yerinde dursun.')],
    mood: 'annoyed', emoji: '🍉↔️',
  },
  load_spin: {
    text: t("The washing machine switched itself to spin. That's not the car shaking, that's her.", 'Çamaşır makinesi kendi kendine sıkmaya geçti. Sallanan araba değil, o.'),
    variants: [t('Spin cycle. Hold on tight, twelve hundred turns a minute.', 'Sıkma programı başladı. Sıkı tutun, dakikada bin iki yüz devir.')],
    mood: 'panic', emoji: '🧺🌀',
  },
  load_hungry: {
    text: t("One bite. They'd never notice.", 'Bir ısırık alsak anlamaz.'),
    variants: [
      t("That smell got all the way here. I don't have a nose, it still did.", 'Koku buraya kadar geldi. Burnum yok, yine de geldi.'),
      t("Tear a bit off the end, we'll call it road tax.", 'Ucundan azıcık kopar, yol parası deriz.'),
      t("I'm an app and I'm hungry. Think about what you do to me.", 'Ben uygulamayım, acıktım. Bana ne yaptığını bi düşün.'),
    ],
    mood: 'helpful', emoji: '🤤🥙',
  },
  load_hungry_m2: {
    text: t("I'm hungry and I'm angry. Drive, or I'm eating it.", 'Hem açım hem sinirliyim. Sür, yoksa yerim bunu.'),
    mood: 'annoyed', emoji: '🤤😠',
  },
  load_bouquet: {
    text: t("For me? Oh, you shouldn't have, dear.", 'Bana mı? Ay ne gerek vardı canım.'),
    variants: [t('Flowers? Shall I just put in my own address?', 'Çiçek mi o? Adresi benim ev yapayım mı?')],
    mood: 'helpful', emoji: '💐😍',
  },
  load_bouquet_m2: {
    text: t('Who would take flowers from you.', 'Kim alır ki senden.'),
    variants: [t("Not for me, is it? Of course not. Why would it be.", 'Bana değil, di mi? Tabii. Bana niye olsun.')],
    mood: 'offended', emoji: '💐😒',
  },
  load_bouquet_m3: {
    text: t("Who the hell takes flowers from you! You'll wilt those too!", 'Kim alır lan senden çiçek! Onu da solduracaksın!'),
    mood: 'angry', emoji: '💐🤬',
  },
  load_fish: {
    text: t("I named the fish Nurettin. He looks like a Nurettin.", 'Balığın adını Nurettin koydum. Bakışları tam Nurettin.'),
    variants: [t('I looked at the fish, the fish looked at me. His name is Nurettin.', 'Balığa baktım, o da bana baktı. Adı Nurettin olsun.')],
    mood: 'helpful', emoji: '🐠❤️',
  },
  load_fish_spill: {
    text: t("Nurettin's water is going down, and so am I.", "Nurettin'in suyu azalıyo, benim içim gidiyo."),
    variants: [t('Slow down, Nurettin hit his head!', 'Yavaş, Nurettin kafayı vurdu!')],
    mood: 'panic', emoji: '🐠💦',
  },
  load_fish_bye: {
    text: t('Goodbye, Nurettin.', 'Güle güle Nurettin.'),
    variants: [
      t("Can't we keep him? Fine, fine. Goodbye, Nurettin.", 'Vermesek olmaz mı? Tamam, tamam. Güle güle Nurettin.'),
      t('Goodbye, Nurettin. They better not forget his dinner.', 'Güle güle Nurettin. Yemini unutmasınlar.'),
    ],
    mood: 'sad', emoji: '🐠👋',
  },
  load_glass: {
    text: t('The sound changed, did you hear? One of them is out of tune.', 'Ses değişti, duydun mu? İçlerinden biri falsolu.'),
    variants: [t("Clinking is good. It's the silence I'm afraid of.", 'Şıngırtı iyi. Ben sessizlikten korkarım.')],
    mood: 'sarcastic', emoji: '🥂👂',
  },
  load_glass_m2: {
    text: t('You drive like an elephant in a glass shop!', 'Züccaciyeye girmiş fil gibi sürüyosun!'),
    mood: 'annoyed', emoji: '🥂🐘',
  },
  load_growl: {
    text: t("The cat is growling. In your place I'd listen to at least one of us.", 'Kedi hırlıyo. İkimizden birini dinle bari.'),
    variants: [t('It got angry. Take the bends softly or we both get scratched.', 'Kızdı bu. Virajı yumuşak al, ikimizi de tırmalar.')],
    mood: 'panic', emoji: '🐈😾',
  },
  load_purr: {
    text: t("Listen, it's purring. So you can drive.", 'Dinle, mırlıyo. Demek düzgün de sürebiliyomuşsun.'),
    mood: 'impressed', emoji: '🐈😻',
  },
  load_tv: {
    text: t("The TV switched itself on. There's a match, keep it down.", 'Televizyon kendi açıldı. Maç var, ses etme.'),
    mood: 'helpful', emoji: '📺⚽',
  },
  load_printer: {
    text: t("Don't read that! It's private.", 'Okuma onu! Özel o.'),
    variants: [t("Is the printer on? Eyes on the road, not on the paper.", 'Yazıcı mı çalıştı? Kâğıda değil, yola bak.')],
    mood: 'panic', emoji: '🖨️🙈',
  },
  load_printer_m2: {
    text: t('Drop that paper, man!', 'Bırak lan o kâğıdı!'),
    mood: 'annoyed', emoji: '🖨️🤬',
  },
  load_parrot: {
    text: t('Shut that chicken up!', 'Sustur şu tavuğu!'),
    variants: [t("Don't listen to it. That's a bird, I'm the navigation.", 'Onu dinleme. O kuş, navigasyon benim.')],
    mood: 'annoyed', emoji: '🦜🤐',
  },
  load_parrot_m2: {
    text: t('Shut up, chicken! I say where we go!', 'Kes lan tavuk! Yolu ben söylüyorum!'),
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
    t('Off the post! Unbelievable!', 'Ve direkten döndü! İnanılır gibi değil!'),
    t('What a tackle! The referee says play on!', 'Çok sert girdi! Hakem devam diyor!'),
  ],
  turn: [
    t('He cuts in from the wing, the defender is still back there!', 'Kanattan bir kıvrıldı, rakip hâlâ orada!'),
    t('What a dribble! The crowd is on its feet!', 'Ne çalım ama! Tribünler ayakta!'),
  ],
  fast: [t("He's away with the ball, nobody can catch him!", 'Topu aldı gidiyor, tutabilene aşk olsun!')],
  stop: [t('Play has stopped. The crowd is not happy.', 'Oyun durdu. Tribünler tepkili.')],
};

// Read off the paper, never spoken.
export const PRINTER_NOTES: L10n[] = [
  t('"Secret: the courier is cute. Do not tell."', '"Gizli: Kurye yakışıklı. Söyleme."'),
  t('"Secret: told three lies yesterday, two worked."', '"Gizli: Dün üç yalan attım, ikisini yedi."'),
  t('"Secret: safe code 1234. Change it."', '"Gizli: Kasanın şifresi 1234. Değiştir."'),
  t('"Secret: be nice today, start again tomorrow."', '"Gizli: Bugün iyi davran, yarın yine başlarsın."'),
  t('"Secret: I mix up left and right myself."', '"Gizli: Sağla solu ben de karıştırıyorum."'),
];
