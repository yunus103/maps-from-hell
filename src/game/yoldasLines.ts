import type { L10n, Mood } from './types';

// YOLDAŞ v2 lines (GDD §2.7), approved by the owner on Dec 11 2026. Merged into LINES (lines.ts).
// Mood suffix: _1 Alıngan, _2 Sinirli, _3 Küplere binmiş (Sakin uses the original lines in lines.ts).
// Prefixes are chosen so tools/audio/collect.mjs voices them once with the yoldas voice: hes_* get the hesitant
// setting, and nothing here starts with dir_ (that would also voice persona b).

interface YLine {
  text: L10n;
  variants?: L10n[];
  mood: Mood;
  emoji: string;
}

const t = (en: string, tr: string): L10n => ({ en, tr });

export const YOLDAS_LINES = {
  // ---- directions per mood ----
  md_left_1: { text: t('Turn left. If you listen, that is.', 'Sola dön. Dinlersen tabii.'), variants: [t('Left. Listen this time, at least.', 'Sola. Bu sefer dinle bari.')], mood: 'passive_aggressive', emoji: '😒⬅️' },
  md_right_1: { text: t('Turn right. If you listen, that is.', 'Sağa dön. Dinlersen tabii.'), variants: [t('Right. Listen this time, at least.', 'Sağa. Bu sefer dinle bari.')], mood: 'passive_aggressive', emoji: '😒➡️' },
  md_straight_1: { text: t('Straight on. Come on then.', 'Düz devam. Hadi bakalım.'), variants: [t('Go straight. Look, straight.', 'Düz git. Bak, düz.')], mood: 'passive_aggressive', emoji: '😒⬆️' },
  md_left_2: { text: t('I said left, LEFT!', 'Sola dön dedim, sola!'), variants: [t('Left! I am saying left!', 'Sol! Sol diyorum!')], mood: 'annoyed', emoji: '😠⬅️' },
  md_right_2: { text: t('I said right, RIGHT!', 'Sağa dön dedim, sağa!'), variants: [t('Right! I am saying right!', 'Sağ! Sağ diyorum!')], mood: 'annoyed', emoji: '😠➡️' },
  md_straight_2: { text: t('Go straight, do not wander off!', "Düz git, başka bi' yere sapma!"), variants: [t('Straight! Dead straight!', 'Düz! Dümdüz!')], mood: 'annoyed', emoji: '😠⬆️' },
  md_left_3: { text: t('Turn LEFT, man! LEFT!', 'Lan sola dön! SOLA!'), variants: [t('Just turn left already, ugh!', 'Sola kır şunu artık, of!')], mood: 'angry', emoji: '🤬⬅️' },
  md_right_3: { text: t('Turn RIGHT, man! RIGHT!', 'Lan sağa dön! SAĞA!'), variants: [t('Just turn right already, ugh!', 'Sağa kır şunu artık, of!')], mood: 'angry', emoji: '🤬➡️' },
  md_straight_3: { text: t('Go straight, man, straight!', 'Düz git lan, düz!'), variants: [t('For the love of God, go straight.', "Allah'ını seversen düz git.")], mood: 'angry', emoji: '🤬⬆️' },
  md_uturn_1: { text: t('Turn back. Yes, again.', 'Geri dön. Evet, yine.'), mood: 'passive_aggressive', emoji: '😒↩️' },
  md_uturn_2: { text: t('Turn back, where are you going!', 'Dön geri, nereye gidiyosun!'), mood: 'annoyed', emoji: '😠↩️' },
  md_uturn_3: { text: t('U-turn, man, a U!', 'U dönüşü yap lan, U!'), mood: 'angry', emoji: '🤬↩️' },
  md_arrive_left_1: { text: t('On the left. See, I found it.', 'Solda. Gördün mü, buldum.'), mood: 'passive_aggressive', emoji: '📍⬅️' },
  md_arrive_right_1: { text: t('On the right. See, I found it.', 'Sağda. Gördün mü, buldum.'), mood: 'passive_aggressive', emoji: '📍➡️' },
  md_arrive_left_2: { text: t('Left, there, on the left! We are here.', 'Solda işte, solda! Geldik.'), mood: 'annoyed', emoji: '📍⬅️' },
  md_arrive_right_2: { text: t('Right, there, on the right! We are here.', 'Sağda işte, sağda! Geldik.'), mood: 'annoyed', emoji: '📍➡️' },
  md_arrive_left_3: { text: t('We are here, on the left. Thank God.', 'Geldik, solda. Şükür.'), mood: 'angry', emoji: '📍⬅️' },
  md_arrive_right_3: { text: t('We are here, on the right. Thank God.', 'Geldik, sağda. Şükür.'), mood: 'angry', emoji: '📍➡️' },

  // ---- angry stammer: HONEST calls at Sinirli and above (mood noise, not a lie tell) ----
  stam_left: { text: t('Le- left, turn left already!', 'So- sola dön işte!'), mood: 'annoyed', emoji: '😤⬅️' },
  stam_right: { text: t('Ri- right, turn right already!', 'Sa- sağa dön işte!'), mood: 'annoyed', emoji: '😤➡️' },
  stam_straight: { text: t('Stra- straight, go straight already!', 'Dü- düz git işte!'), mood: 'annoyed', emoji: '😤⬆️' },

  // ---- lie tells at Sinirli and above (never the 'deceptive' portrait) ----
  hes_left_x: { text: t('Err… left. Turn left, then.', 'Ee… sola. Sola dön işte.'), mood: 'annoyed', emoji: '🤔⬅️' },
  hes_right_x: { text: t('Err… right. Turn right, then.', 'Ee… sağa. Sağa dön işte.'), mood: 'annoyed', emoji: '🤔➡️' },
  hes_straight_x: { text: t('Straight… on. Go on, then.', 'Düz… git. Git işte.'), mood: 'annoyed', emoji: '🤔⬆️' },
  sug_left_x: { text: t('You would *do well* to turn left.', 'Sola dönsen *iyi edersin*.'), mood: 'annoyed', emoji: '💁⬅️' },
  sug_right_x: { text: t('You would *do well* to turn right.', 'Sağa dönsen *iyi edersin*.'), mood: 'annoyed', emoji: '💁➡️' },
  sug_straight_x: { text: t('You would *do well* to go straight.', 'Düz gitsen *iyi edersin*.'), mood: 'annoyed', emoji: '💁⬆️' },

  // ---- mood changes ----
  mood_up_1: { text: t('Fine. Fine, you know best.', 'Peki. Peki, sen bilirsin.'), variants: [t('OK, got it, we are not listening to me.', 'Tamam, anladım, beni dinlemiyoruz.')], mood: 'offended', emoji: '😒' },
  mood_up_2: { text: t('Look, I am starting to get angry.', 'Bak sinirlenmeye başladım ama.'), variants: [t('Enough, you do the opposite of everything I say!', 'Yeter ama, her dediğimin tersini yapıyosun!')], mood: 'annoyed', emoji: '😠' },
  mood_up_3: { text: t('That is it! I am livid! Happy now?', 'Tamam! Küplere bindim! Mutlu musun?'), variants: [t('I will delete this app, I will delete myself, I swear!', 'Ben bu uygulamayı silerim, bak kendimi silerim ha!')], mood: 'angry', emoji: '🤬' },
  mood_down_2: { text: t('Hm. I cooled off a bit. A bit.', 'Hı. Biraz soğudum. Biraz.'), mood: 'annoyed', emoji: '😤' },
  mood_down_1: { text: t('Whatever… it passed. Sort of.', 'Neyse… geçti. Sayılır.'), mood: 'offended', emoji: '😒' },
  mood_down_0: { text: t('OK, we made up. But I have not forgotten.', 'Tamam, barıştık. Ama unutmadım.'), variants: [t('Keep this up and we will get along fine.', 'Böyle böyle iyi anlaşırız biz.')], mood: 'helpful', emoji: '🙂' },

  // ---- ignored while she was right ----
  ign_0: { text: t('Hm. The other way works too. Longer, though.', 'Hm. Öbür yol da olur. Uzun ama.'), variants: [t('Fine, make your own way.', 'Peki, kendi yolunu çiz.')], mood: 'passive_aggressive', emoji: '🙃' },
  ign_1: { text: t('I say one thing, you do another.', 'Ben ne diyorum, sen ne yapıyorsun?'), variants: [t('Did not listen again. Noted.', 'Dinlemedin yine. Not ettim.')], mood: 'offended', emoji: '😒' },
  ign_2: { text: t('I said turn! Why are you not turning?', 'Dön dedim! Niye dönmüyosun?'), variants: [t('Should I whisper it in your ear?', 'Kulağına mı söyleyeyim?')], mood: 'annoyed', emoji: '😠' },
  ign_3: { text: t('Man, I said turn! I SAID TURN!', 'Lan, dön dedim! Dön dedim!'), variants: [t('Am I talking to myself here?!', 'Ben burada boşuna mı konuşuyorum?!')], mood: 'angry', emoji: '🤬' },

  // ---- followed (said only now and then) ----
  fol_0: { text: t('Nice. Keep it up.', 'Aferin. Böyle devam.'), variants: [t('That is it. Respect.', 'İşte bu. Helal olsun.')], mood: 'helpful', emoji: '👍' },
  fol_1: { text: t('Ha. See, it works when you listen.', 'Hah. Bak, dinleyince oluyor.'), mood: 'passive_aggressive', emoji: '😏' },
  fol_2: { text: t('Hm. Whatever. Carry on.', 'Hı. Neyse. Devam.'), mood: 'annoyed', emoji: '😤' },
  fol_3: { text: t('…OK. Thanks.', '…Tamam. Teşekkür.'), mood: 'annoyed', emoji: '😮‍💨' },

  // ---- caught lying (defensive, denial) ----
  dodge_0: { text: t('Oh, I was testing you. You passed.', 'Ay, test ediyodum seni. Geçtin.'), variants: [t('Me? Did I say it wrong? I doubt it.', 'Ben mi? Yanlış mı dedim? Hiç sanmam.')], mood: 'offended', emoji: '😳' },
  dodge_1: { text: t('OK, I said it wrong, do not make a thing of it.', 'Tamam, yanlış dedim, büyütme.'), variants: [t('The map is old, not my fault.', 'Harita eski, benim suçum değil.')], mood: 'offended', emoji: '😤' },
  dodge_2: { text: t('What are you looking at? Everyone makes mistakes!', 'Ne bakıyosun? Herkes yanılır!'), variants: [t('What lie? Prove it, go on.', 'Ne yalanı, ispatla hadi.')], mood: 'annoyed', emoji: '😠' },
  dodge_3: { text: t('Yes, I did it on purpose! So what?', 'Evet, bilerek yaptım! Ne olacak?'), variants: [t('You do not listen to me, so I do not tell you the truth!', 'Sen beni dinlemiyosun, ben de sana doğruyu söylemiyorum!')], mood: 'angry', emoji: '🤬' },

  // ---- fake-street crash she sent you into ----
  crash_mine_0: { text: t('Oops! Sorry… that road was there. Yesterday it was.', 'Ay! Pardon… o yol vardı ama. Dün vardı.'), variants: [t('My fault. YOLDAŞ Insurance covers it, relax.', 'Benim hatam. YOLDAŞ Sigorta karşılıyor, rahat ol.')], mood: 'panic', emoji: '🧱😅' },
  crash_mine_1: { text: t('Well, I thought you could get through there.', 'Ee, ben oradan geçiliyor sandım.'), mood: 'offended', emoji: '🧱😒' },
  crash_mine_2: { text: t('Who the hell put that there?!', 'Kim koydu lan bunu oraya?!'), mood: 'annoyed', emoji: '🧱😠' },
  crash_mine_3: { text: t('Serves you right. That is what you get for not listening.', 'Oh olsun. Beni dinlemezsen böyle olur.'), mood: 'angry', emoji: '🧱😈' },
  // ---- fake-street crash you found on your own ----
  crash_own_0: { text: t('I never said that, though.', 'Ben öyle bir şey demedim ama.'), mood: 'sarcastic', emoji: '🧱😏' },
  crash_own_1: { text: t('Found that one all by yourself, well done.', 'Kendi başına buldun onu, aferin.'), mood: 'sarcastic', emoji: '🧱😏' },
  crash_own_2: { text: t('Ha! That is what happens when you freestyle.', 'Ha! Kafana göre gidersen böyle olur.'), mood: 'sarcastic', emoji: '🧱😏' },
  crash_own_3: { text: t('Hahaha. Oh. Ohh. Serves you right.', 'Ahahah. Oh. Ohh. Oh olsun.'), mood: 'sarcastic', emoji: '🧱😂' },

  // ---- blocker excuses (first crash after following her) ----
  fx_mural: { text: t('That road was a painting! So nicely painted, though.', 'O yol resimmiş ya! Ne güzel de çizmişler ama.'), mood: 'panic', emoji: '🎨😅' },
  fx_pit: { text: t('There was a dig, nobody told me. The water board never tells me anything.', 'Kazı varmış, haberim yoktu. İSKİ bana da söylemiyor valla.'), mood: 'panic', emoji: '🚧😅' },
  fx_market: { text: t('Was today market day? The calendar update never came.', 'Bugün pazar mıydı? Takvim güncellemesi gelmemiş.'), mood: 'panic', emoji: '🍅😅' },
  fx_wedding: { text: t('A wedding! They closed the street, drums and all…', 'Düğün varmış! Sokağı kapatmışlar, davul zurna…'), mood: 'panic', emoji: '💒😅' },
  fx_van: { text: t('Who parks there? Hazards on, too!', "Oraya park mı edilir be, dörtlüleri yakmış bi' de!"), mood: 'annoyed', emoji: '🚐😠' },
  fx_teagarden: { text: t('The tea guy put his tables on the road. It is a garden now, not a road.', 'Çaycı masaları yola dizmiş. Yol değil, bahçe olmuş.'), mood: 'panic', emoji: '🫖😅' },
  fx_stairs: { text: t('Damn, stairs. The map said hill.', 'Tüh, merdivenmiş. Haritada yokuş yazıyodu.'), mood: 'panic', emoji: '🪜😅' },
  fx_quay: { text: t('The sea! That was the sea. Well, we did not get wet.', 'Deniz! Orası denizmiş. Neyse, ıslanmadık.'), mood: 'panic', emoji: '🌊😅' },
  fx_mosque: { text: t('A mosque courtyard… I thought it was a road, God forgive me.', 'Cami avlusu… Ben yol sandım, Allah affetsin.'), mood: 'panic', emoji: '🕌😅' },
  fx_bollards: { text: t('They pedestrianised it! The council never asked me.', 'Yayalaştırmışlar! Belediye bana sormadan.'), mood: 'offended', emoji: '🚏😤' },
  fx_parking: { text: t('Car park barrier. Got a card? No. OK.', 'Otopark bariyeri. Kartın var mı? Yok. Tamam.'), mood: 'sarcastic', emoji: '🅿️😅' },

  // ---- self-serving detour: app-logic excuse after the call ----
  detour_why: {
    text: t('This street is highly rated, four point seven.', 'Bu sokağın puanı yüksek, dört nokta yedi.'),
    variants: [
      t('An update is downloading on the main road, let us go this way.', 'Ana yolda güncelleme iniyo, buradan gidelim.'),
      t('This way is shorter. I know it well.', 'Bu taraf daha kestirme. İyi bilirim ben.'),
      t('This is not a sponsored route. I said it is not.', 'Sponsorlu rota değil bu. Değil dedim.'),
      t('Weak signal on that street, you would lose me.', 'O sokakta sinyal zayıf, beni kaybedersin.'),
      t('Promo route. A promo for me, not you.', 'Kampanyalı güzergâh. Sana değil, bana kampanya.'),
    ],
    mood: 'helpful',
    emoji: '📱',
  },
  detour_skip_calm: { text: t('The short way is risky, but you know best.', 'Kısa yol riskli ama, sen bilirsin.'), mood: 'passive_aggressive', emoji: '🙄' },
  detour_skip_angry: { text: t('So you did not like my route. Fine.', 'Benim rotamı beğenmedin yani. Tamam.'), mood: 'offended', emoji: '😒' },

  // ---- followed spite lie ----
  spite_won_2: { text: t('See what happens when you do not listen?', 'Gördün mü, dinlemeyince ne oluyo?'), mood: 'sarcastic', emoji: '😏' },
  spite_won_3: { text: t('Ha! Do you get me now, brother?', 'Hah! Şimdi anladın mı beni kardeş?'), mood: 'angry', emoji: '😈' },

  // ---- wrong door ----
  door_wrong: {
    text: t('We are here. …Is this not it? Dikilitaş, Beşiktaş, same thing.', 'Geldik. …Burası değil mi? Ha Dikilitaş, ha Beşiktaş.'),
    variants: [
      t('I read the door number backwards. A bit further on.', 'Kapı numarasını ters okumuşum. Biraz ileride.'),
      t('It was the other end of the street. Same street, so it counts.', 'Bu sokağın öbür ucuymuş. Aynı sokak ama, sayılır.'),
    ],
    mood: 'confused',
    emoji: '🚪🤷',
  },
  door_caught: { text: t('How did you know the door, man? Well, good.', 'Sen nereden bildin kapıyı lan? Neyse, iyi.'), mood: 'offended', emoji: '🚪😳' },

  // ---- happy YOLDAŞ ----
  ins_left: { text: t('Between us, go left. It is a shortcut.', 'Aramızda kalsın, soldan git. Kestirme burası.'), mood: 'helpful', emoji: '🤫⬅️' },
  ins_right: { text: t('Between us, go right. It is a shortcut.', 'Aramızda kalsın, sağdan git. Kestirme burası.'), mood: 'helpful', emoji: '🤫➡️' },
  ins_straight: { text: t('Go straight, do not tell anyone, but this is the shortest.', 'Düz git, kimseye söyleme ama en kısası bu.'), mood: 'helpful', emoji: '🤫⬆️' },
  fake_warn: {
    text: t('Do not go in there! Painted wall, between us.', 'Girme oraya! Boyalı duvar, aramızda.'),
    variants: [t('That street does not exist, only I know.', "O sokak yok, bi' tek ben biliyorum.")],
    mood: 'panic',
    emoji: '🤫🧱',
  },

  // ---- cross-shift memory (one line at shift start) ----
  xs_back: { text: t('Ooh, you again? Welcome, boss.', 'Ooo, yine mi sen? Hoş geldin başkan.'), mood: 'helpful', emoji: '👋' },
  xs_angry: { text: t('We will not talk about yesterday. Fresh start. Sort of.', 'Dünkü olayları konuşmayacağız. Sıfırdan başlıyoruz. Sayılır.'), mood: 'offended', emoji: '😤' },
  xs_calm: { text: t('We were good yesterday. Let us be good today too, OK?', 'Dün iyiydik. Bugün de iyi olalım, tamam mı?'), mood: 'helpful', emoji: '🙂' },
  xs_fired: { text: t('I got your account reopened. Do not let it happen again.', "Hesabını geri açtırdım. Bi' daha olmasın."), mood: 'sarcastic', emoji: '📋' },
  xs_towed: { text: t('The car got patched up. A little respect for walls this time.', 'Araba toplanmış. Bu sefer duvarlara biraz saygı.'), mood: 'sarcastic', emoji: '🚗' },
  xs_follower: { text: t('Respect. Always listen to me like that.', 'Helal olsun, hep beni dinle.'), mood: 'helpful', emoji: '🥹' },
  xs_hunter: { text: t('I think you have figured me out. Let us see what happens today.', "Sen beni çözdün galiba. Bakalım bugün n'olacak."), mood: 'deceptive', emoji: '🕵️' },

  // ---- recalculating per mood ----
  recalc_1: { text: t('Recalculating. Again.', 'Yeniden hesaplıyorum. Yine.'), mood: 'recalculating', emoji: '🔄' },
  recalc_2: { text: t('Calculating! Wait!', 'Hesaplıyorum! Bekle!'), mood: 'annoyed', emoji: '🔄😠' },
  recalc_3: { text: t('There is no route left, ugh!', 'Rota mota kalmadı, of!'), mood: 'angry', emoji: '🔄🤬' },

  // ---- cut-ins per mood (Sakin/Alıngan use cut_in) ----
  cut_in_2: { text: t('Drop it now—', 'Bırak onu şimdi—'), variants: [t('Stop, stop—', 'Kes, kes—')], mood: 'annoyed', emoji: '✋' },
  cut_in_3: { text: t('Shh, shh, now—', 'Sus, sus, şimdi—'), variants: [t('Hold on, man—', 'Lan dur—'), t('Oh, forget it—', 'Ay boşver—')], mood: 'angry', emoji: '✋' },

  // ---- S6 mission twists and stories (here, not in lines.ts, so they join LineId without touching types.ts) ----
  re_kapici: { text: t('Customer is not home. Of course. We leave it with the doorman.', 'Müşteri evde yok. Tabii. Kapıcıya bırakıyoruz.'), mood: 'sarcastic', emoji: '🚪🙄' },
  re_ekmek: { text: t("Bread. We are not couriers anymore, we are the corner shop's errand boy.", 'Ekmek. Kurye değil bakkal çırağıyız artık.'), mood: 'annoyed', emoji: '🍞😒' },
  re_sepet: { text: t('Basket incoming. Do not look up, park.', 'Sepet geliyor. Yukarı bakma, park et.'), mood: 'helpful', emoji: '🧺⬇️' },
  re_korna: { text: t('Honk, they say. So the whole street hears it.', 'Korna çal diyor. Bütün sokak duysun yani.'), mood: 'sarcastic', emoji: '📯🙄' },
  re_neighbour: { text: t('The neighbours did not like you.', 'Komşular seni sevmedi.'), mood: 'passive_aggressive', emoji: '🏠😠' },
  re_regular: { text: t('Them again. I did not set this up, just so you know.', 'Yine o. Bunu ben ayarlamadım, haberin olsun.'), mood: 'sarcastic', emoji: '🔁' },
  re_special: { text: t('This order is a bit different. A bit.', 'Bu sipariş biraz farklı. Biraz.'), mood: 'neutral', emoji: '✨' },
} satisfies Record<string, YLine>;

export type YoldasLineId = keyof typeof YOLDAS_LINES;
