import type { L10n, Mood } from './types';

// What is said in the rare encounters (encounters.ts decides when). Read by tools/audio/collect.mjs.

// Speakers by their key in tools/audio/voices.json. 'customer' is whoever ordered: both of those voices are recorded.
export type Who = 'yoldas' | 'yoldas_b' | 'teyze' | 'abi' | 'plaza' | 'tourist' | 'grandpa' | 'bride' | 'student'
  | 'nermin' | 'mechanic' | 'customer_f' | 'customer_m' | 'customer';
export interface Beat { who: Who; text: L10n; mood?: Mood }

const b = (who: Who, tr: string, en: string, mood?: Mood): Beat => ({ who, text: { tr, en }, ...(mood ? { mood } : {}) });

// One exchange per entry, several where it may come round again. Each beat follows the one before it.
export const ENCOUNTER_LINES = {
  // ---- a passenger and YOLDAŞ
  teyze_gurbet: [[
    b('teyze', 'Kızım sen nerelisin? Sesin hiç buralı değil.', 'Where are you from, dear? You don\'t sound local.'),
    b('yoldas', 'Sunucum Frankfurt\'ta teyzecim. Gurbetçi sayılırım.', 'My server is in Frankfurt, auntie. I work abroad, in a way.', 'neutral'),
    b('teyze', 'Vah yavrum. İzne gelmişsin, yolları unutmuşsun tabii.', 'Oh, you poor thing. Home on holiday, of course you forgot the roads.'),
    b('yoldas', 'Teyzeye bi şey diyemiyorum, haklı kadın.', 'I have no comeback. The woman is right.', 'sad'),
  ]],
  abi_flirt: [[
    b('abi', 'YOLDAŞ, sesin güzelmiş. Hayatında biri var mı?', 'Nice voice, YOLDAŞ. Are you seeing anyone?'),
    b('yoldas', 'Var. On bin kuryem var, hepsi kayıp.', 'Yes. Ten thousand couriers. All of them lost.', 'sarcastic'),
    b('abi', 'Beni de kaybet o zaman be.', 'Then get me lost too.'),
    b('yoldas', 'Abi zaten yoldayız, sabret.', 'We\'re on our way there already, mate. Be patient.', 'sarcastic'),
  ]],
  plaza_hire: [[
    b('plaza', 'YOLDAŞ, bizim şirkete gelsene. Yol haritası çizecek adam lazım.', 'YOLDAŞ, come work for us. We need someone to draw up a road map.'),
    b('yoldas', 'Çizerim. Sonu duvar ama.', 'I can draw one. It ends in a wall, though.', 'deceptive'),
    b('plaza', 'Olsun, bizimkiler de öyle.', 'That\'s fine, so do ours.'),
  ]],
  student_homework: [[
    b('student', 'YOLDAŞ, Türkiye\'nin en uzun nehri hangisi? Sınavım var.', 'YOLDAŞ, what\'s the longest river in Türkiye? I have an exam.'),
    b('yoldas', 'Kızılırmak.', 'The Kızılırmak.', 'helpful'),
    b('student', 'Sen dediysen değildir. Fırat yazıyorum.', 'If you say so, it\'s not. I\'m writing Euphrates.'),
    b('yoldas', 'Ya bi kere doğru söyledim, ona da inanmadı.', 'The one time I tell the truth, and he won\'t have it.', 'offended'),
  ]],
  // Steve speaks English in both languages.
  tourist_word: [[
    b('tourist', 'YOLDAŞ, how do I say "thank you" in Turkish?', 'YOLDAŞ, how do I say "thank you" in Turkish?'),
    b('yoldas', '“Hesaplar benden” de Steve. Çok sevinirler.', 'Say “hesaplar benden”, Steve. It means the bill is on you. Oh, they will love it.', 'deceptive'),
    b('tourist', 'Hesaplar benden! Wow. Everybody is smiling already.', 'Hesaplar benden! Wow. Everybody is smiling already.'),
  ]],
  bride_doubt: [[
    b('bride', 'YOLDAŞ, sence doğru mu yapıyorum?', 'YOLDAŞ, am I doing the right thing, do you think?'),
    b('yoldas', 'Bana mı soruyosun? Ben daha sağımı solumu karıştırıyorum.', 'You\'re asking me? I still mix up left and right.', 'panic'),
    b('bride', 'Valla rahatladım. Benden kötüsü varmış.', 'Honestly, that helps. Somebody is worse off than me.'),
  ]],
  grandpa_dare: [[
    b('grandpa', 'Evlat, doktor heyecan yasak dedi. Doktor burda yok.', 'The doctor said no excitement, kid. The doctor is not here.'),
    b('grandpa', 'Şunu bi güzel yan götür, kırk lira benden.', 'Get this thing properly sideways and there\'s forty lira in it.'),
  ]],
  grandpa_gossip: [[
    b('grandpa', 'Geçende Ayşe Hanım\'ı sen götürmüşsün. Beni sordu mu?', 'I hear you drove Ayşe Hanım the other day. Did she ask about me?'),
    b('yoldas', 'Sordu dede. “O deli hâlâ araba mı kullanıyo” dedi.', 'She did, grandpa. She said “is that lunatic still driving?”', 'sarcastic'),
    b('grandpa', 'Sormuş ya, bana yeter.', 'She asked. That\'ll do me.'),
  ]],

  // ---- the customer on the phone
  again_good: [
    [
      b('customer', 'Aa, gene sen misin? Geçen sefer jet gibi gelmiştin.', 'Oh, is it you again? You were here in a flash last time.'),
      b('yoldas', 'Ben getirdim onu. Bunu da yazın bi yere.', 'That was me. Do put that in the review.', 'neutral'),
    ],
    [
      b('customer', 'Geçen de sen getirmiştin di mi? İyi, içim rahat.', 'It was you last time too, right? Good, I can relax then.'),
      b('yoldas', 'Bana güvenmiyo, sana güveniyo. Bozuldum şu an.', 'Trusts you and not me? Now I\'m hurt.', 'offended'),
    ],
  ],
  again_late: [[
    b('customer', 'Geçen sefer sen geç kalmıştın di mi? Bu sefer saate bakıyorum bak.', 'You were the late one last time, right? I\'m watching the clock this time.'),
    b('yoldas', 'Kin tutuyo. Sevdim ben bunu.', 'Holds a grudge. I like this one.', 'impressed'),
  ]],
  again_mess: [[
    b('customer', 'Geçen sefer paketi kaşıkla topladım. Bu sefer yavaş gel, nolur.', 'I had to scoop up the last parcel with a spoon. Go easy this time, please.'),
    b('yoldas', 'Kaşığı hazır tutsun gene de.', 'Tell them to keep the spoon handy.', 'sarcastic'),
  ]],
  hurry_dare: [[
    b('customer', 'Kapıda misafir var, rezil olucam. Çabuk getir, otuz beş lira fazladan benden.', 'I have guests at the door and nothing to serve. Be quick and there\'s an extra thirty-five in it.'),
  ]],

  // ---- people who call
  nermin_riza: [[
    b('nermin', 'Oğlum, Rıza\'yı görürsen söyle, tencerem hâlâ onda.', 'If you see Rıza, son, tell him he still has my saucepan.'),
    b('yoldas', 'Rıza Dayı o tencerede yağ değiştiriyo. Söylemeyelim.', 'Uncle Rıza changes oil in that saucepan. Let\'s not mention it.', 'panic'),
  ]],
  wrong_number: [[
    b('customer_f', 'Alo, kuaför mü? Yarına fön için randevu alıcaktım.', 'Hello, is this the hairdresser? I wanted a blow-dry tomorrow.'),
    b('yoldas', 'Tabii canım, saat üçe yazdım seni.', 'Of course, darling. I\'ve put you down for three.', 'deceptive'),
    b('yoldas', 'Ne var ya? Kadın mutlu oldu.', 'What? She sounded happy.', 'neutral'),
  ]],
  wrong_number_back: [[
    b('customer_f', 'Alo, kuaför mü? Üçte geldim, kapı duvar!', 'Hello, hairdresser? I came at three and nobody was there!'),
    b('yoldas', 'Yanlış numara hanfendi. Burası börekçi.', 'Wrong number, madam. This is a bakery.', 'panic'),
    b('customer_f', 'İyi, iki porsiyon kıymalı yaz o zaman.', 'Fine. Two portions with mince, then.'),
  ]],
  rival: [[
    b('yoldas_b', 'Merhaba, ben RotaCan. Bende yalan yok, denemek ister misin?', 'Hi, I\'m RotaCan. I never lie. Care to try me?'),
    b('yoldas', 'Kapat şunu! Kapat! O daha İzmir\'i Ankara\'da sanıyo.', 'Hang up! Hang up! That one thinks İzmir is in Ankara.', 'panic'),
    b('yoldas', 'Ben yalan söylerim ama kendi yalanımı söylerim.', 'I may lie, but at least the lies are my own.', 'offended'),
  ]],
  mechanic_noise: [[
    b('mechanic', 'Alo, ben usta. Senin arabanın sesi buraya geliyo.', 'Hello, mechanic here. I can hear your car from the shop.'),
    b('yoldas', 'O araba değil usta, benim iç sesim.', 'That\'s not the car, boss. That\'s my inner voice.', 'sad'),
    b('mechanic', 'Onu da getir, bi bakalım.', 'Bring that in too. I will take a look.'),
  ]],
  clean_dare: [[
    b('yoldas', 'İddiaya var mısın? Bi dakika hiçbi yere çarpmadan gidemezsin.', 'Fancy a bet? You can\'t go one minute without hitting something.', 'sarcastic'),
    b('yoldas', 'Yirmi beş lirasına. Kasadan değil, cebimden.', 'Twenty-five lira. Not from the safe, from my own pocket.', 'neutral'),
  ]],

  // ---- YOLDAŞ on her own
  midnight: [[
    b('yoldas', 'Saat on ikiyi geçti. Bu saatte bi tek biz varız, bi de kediler.', 'Past midnight. It\'s just us now, and the cats.', 'neutral'),
    b('yoldas', 'Kediler yolu biliyo gerçi.', 'The cats know the way, mind you.', 'sad'),
  ]],
  galata: [[
    b('yoldas', 'Hezarfen şu kuleden atlayıp Üsküdar\'a inmiş.', 'Hezarfen jumped off that tower and landed in Üsküdar.', 'helpful'),
    b('yoldas', 'Navigasyonu yokmuş. O yüzden varmış zaten.', 'He had no satnav. That\'s how he made it.', 'sad'),
  ]],
  apology: [[
    b('yoldas', 'Bi şey dicem, gülme. Bugün seni çok yordum.', 'I want to say something. Don\'t laugh. I\'ve been hard on you today.', 'sad'),
    b('yoldas', 'Özür dilerim. Şaka değil. Al, bu da senin hakkın.', 'I\'m sorry. No joke. Here, this is rightly yours.', 'sad'),
  ]],
  proud: [[
    b('yoldas', 'Geçen mesai neydi öyle ya? Ekran görüntüsü aldım.', 'What was that last shift of yours? I took a screenshot.', 'impressed'),
    b('yoldas', 'Diğer kuryelere gösterdim. Benim yetiştirdiğim diye.', 'I showed the other couriers. Told them I trained you.', 'impressed'),
  ]],

  // ---- when something happens
  short_lie: [
    [b('yoldas', 'Dur bi dakka. Yalan söyledim ama benim yol seninkinden uzun değilmiş lan!', 'Hang on. I lied, and my way still isn\'t any longer than yours!', 'confused')],
    [b('yoldas', 'Yalandı o, inanmadın iyi de… senin yol da uzun çıktı.', 'That was a lie, and good for you… but your way is the long way too.', 'confused')],
  ],
  same_spot: [
    [b('yoldas', 'Burayı hatırladın mı? Tampon hatırladı.', 'Remember this place? The bumper does.', 'sarcastic')],
    [b('yoldas', 'Gene mi aynı yer ya? Daha önceki çizik duruyo burda.', 'The same spot again? The old scratch is still here.', 'confused')],
  ],
  last_second: [
    [b('customer', 'Ya tam iptale basıyodum! Parmağım havada kaldı.', 'I was just about to hit cancel! My finger was right there.')],
    [b('customer', 'Son saniyede geldin ha. Film gibi adamsın.', 'You made it by a second. It\'s like a film with you.')],
  ],
} satisfies Record<string, Beat[][]>;

export type EncounterId = keyof typeof ENCOUNTER_LINES;

// How the little dares end. A lost one costs nothing.
export const DARE_LINES = {
  drift: {
    won: [b('grandpa', 'Heh şöyle! Yirmi yaşıma döndüm.', 'That\'s more like it! I\'m twenty again.')],
    lost: [b('grandpa', 'Neyse, sen de benim doktor gibisin.', 'Never mind. You\'re as bad as my doctor.')],
  },
  hurry: {
    won: [b('customer', 'Yetiştin ya! Otuz beş liran da helal olsun.', 'You made it! The thirty-five is well earned.')],
    lost: [b('yoldas', 'Misafirler kuru kuru çay içiyo şu an.', 'The guests are on plain tea by now.', 'sad')],
  },
  clean: {
    won: [b('yoldas', 'Tamam be, al yirmi beşini. Tesadüftü ama.', 'All right, take your twenty-five. That was luck, though.', 'offended')],
    lost: [b('yoldas', 'Çarptın! Yirmi beş lira cepte kaldı.', 'You hit something! My twenty-five stays put.', 'impressed')],
  },
} satisfies Record<string, Record<'won' | 'lost', Beat[]>>;
export type DareId = keyof typeof DARE_LINES;
