import type { L10n, Lang, LineCtx, LineId, Mood, Variant, YoldasMood } from './types';
import { LOAD_LINES } from './loadLines';
import { YOLDAS_LINES } from './yoldasLines';
import { GOAL_LINES } from './goalLines';
import { pickIndex } from './lineBag';
import { EXTRA_VARIANTS, parcel, wall } from './linesExtra';

export interface Line {
  text: Variant; // variant 0
  variants?: Variant[]; // more ways to say the same thing; lineText() picks one
  mood: Mood;
  emoji: string; // Silent Mode subtitle
}

const t = (en: string, tr: string): L10n => ({ en, tr });

// Tell lines (hes_/sug_/pre_) never use the 'deceptive' mood: the portrait would give every lie away for free.
// Text wrapped in *asterisks* is emphasis: shown in subtitles, stripped before speech.
export const LINES: Record<LineId, Line> = {
  ...YOLDAS_LINES,
  ...LOAD_LINES,
  ...GOAL_LINES,
  dir_left: { text: t('Turn left.', 'Sola dön.'), mood: 'neutral', emoji: '⬅️' },
  dir_right: { text: t('Turn right.', 'Sağa dön.'), mood: 'neutral', emoji: '➡️' },
  dir_straight: { text: t('Continue straight.', 'Düz devam et.'), mood: 'neutral', emoji: '⬆️' },
  dir_uturn: {
    text: t('Make a U-turn.', 'U dönüşü yap.'),
    mood: 'neutral',
    emoji: '↩️',
  },
  dir_arrive_left: {
    text: t('Your destination is on the left.', 'Varış noktası solda.'),
    variants: [
      t('Destination on the left. You did it. We did it. *I* did it.', 'Varış noktası solda. Başardın. Başardık. *Ben* başardım.'),
      t('Arriving on the left. Act natural.', 'Solda varıyoruz. Doğal davran.'),
    ],
    mood: 'helpful',
    emoji: '📍⬅️',
  },
  dir_arrive_right: {
    text: t('Your destination is on the right.', 'Varış noktası sağda.'),
    variants: [
      t('Destination on the right. Exactly where I said. Eventually.', 'Varış noktası sağda. Tam dediğim yerde. Sonunda.'),
      t('Arriving on the right. Try not to hit it.', 'Sağda varıyoruz. Çarpmamaya çalış.'),
    ],
    mood: 'helpful',
    emoji: '📍➡️',
  },
  // Second half of a merged call ("Sağa dön." + "Hemen ardından sola."): the junction right after the one just called.
  then_left: {
    text: t('Then straight away, left.', 'Hemen ardından sola.'),
    variants: [t('And right after that, left.', 'Sonra hemen sola kır.'), t('Then left, right away.', 'Oradan da hemen sola.')],
    mood: 'neutral',
    emoji: '⤴️⬅️',
  },
  then_right: {
    text: t('Then straight away, right.', 'Hemen ardından sağa.'),
    variants: [t('And right after that, right.', 'Sonra hemen sağa kır.'), t('Then right, right away.', 'Oradan da hemen sağa.')],
    mood: 'neutral',
    emoji: '⤴️➡️',
  },
  then_arrive_left: {
    text: t('Then it is right there on the left.', 'Hemen ardından solda.'),
    variants: [t('Just ahead, on the left.', 'Az ileride solda.')],
    mood: 'helpful',
    emoji: '⤴️📍⬅️',
  },
  then_arrive_right: {
    text: t('Then it is right there on the right.', 'Hemen ardından sağda.'),
    variants: [t('Just ahead, on the right.', 'Az ileride sağda.')],
    mood: 'helpful',
    emoji: '⤴️📍➡️',
  },

  hes_left: { text: t('Uhh… turn left.', 'Şey… sola dön.'), mood: 'neutral', emoji: '🤔⬅️' },
  hes_right: { text: t('Uhh… turn right.', 'Şey… sağa dön.'), mood: 'neutral', emoji: '🤔➡️' },
  hes_straight: { text: t('Continue… straight. Probably.', 'Düz… devam et. Herhalde.'), mood: 'neutral', emoji: '🤔⬆️' },

  sug_left: { text: t('I would *suggest* turning left.', 'Sola dönmeni *önerebilirim*.'), mood: 'helpful', emoji: '💁⬅️' },
  sug_right: { text: t('I would *suggest* turning right.', 'Sağa dönmeni *önerebilirim*.'), mood: 'helpful', emoji: '💁➡️' },
  sug_straight: {
    text: t('I would *suggest* continuing straight.', 'Düz devam etmeni *önerebilirim*.'),
    mood: 'helpful',
    emoji: '💁⬆️',
  },

  pre_left: { text: t('In {d} meters, turn left.', '{d} metre sonra sola dön.'), mood: 'neutral', emoji: '📏⬅️' },
  pre_right: { text: t('In {d} meters, turn right.', '{d} metre sonra sağa dön.'), mood: 'neutral', emoji: '📏➡️' },
  pre_straight: { text: t('In {d} meters, continue straight.', '{d} metre sonra düz devam et.'), mood: 'neutral', emoji: '📏⬆️' },


  rhyme_left: { text: t('Hang a left, be swift and deft.', 'Sola dön canım, yok zamanım.'), mood: 'helpful', emoji: '🎵⬅️' },
  rhyme_right: { text: t('Turn to the right, hold on tight.', 'Sağa kıvır, işini bitir.'), mood: 'helpful', emoji: '🎵➡️' },
  rhyme_straight: {
    text: t('Straight ahead, nothing to dread.', 'Dümdüz git, hiç durma, sakın arkana bakma.'),
    mood: 'helpful',
    emoji: '🎵⬆️',
  },
  rhyme_left_2: { text: t('Left you go, nice and slow.', 'Sola dönüyoruz, yolu bölüyoruz.'), mood: 'helpful', emoji: '🎵⬅️' },
  rhyme_left_3: { text: t('To the left, my lyrics are theft.', 'Sola sap, işini yap.'), mood: 'helpful', emoji: '🎵⬅️' },
  rhyme_right_2: { text: t('Right turn ahead, as the poets said.', 'Sağa dön, gönlüm hoş, depo boş.'), mood: 'helpful', emoji: '🎵➡️' },
  rhyme_right_3: { text: t('Go right, out of sight.', 'Sağa sap, kapıyı çal, parayı al.'), mood: 'helpful', emoji: '🎵➡️' },
  rhyme_straight_2: { text: t('Straight on through, like I told you.', 'Düz git, düz; gülsün yüz.'), mood: 'helpful', emoji: '🎵⬆️' },
  rhyme_straight_3: { text: t('Keep it straight, do not be late.', 'Dümdüz ilerle, gönlünü eğle.'), mood: 'helpful', emoji: '🎵⬆️' },

  conf_left: {
    text: t('Turn left. Confidence: {p} percent.', 'Sola dön. Eminlik: yüzde {p}.'),
    variants: [t('Left. I am {p} percent sure. Roughly.', 'Sola. Yüzde {p} eminim. Aşağı yukarı.')],
    mood: 'neutral',
    emoji: '📊⬅️',
  },
  conf_right: {
    text: t('Turn right. Confidence: {p} percent.', 'Sağa dön. Eminlik: yüzde {p}.'),
    variants: [t('Right. {p} percent sure. The other part of me disagrees.', 'Sağa. Yüzde {p} eminim. Geri kalanım katılmıyor.')],
    mood: 'neutral',
    emoji: '📊➡️',
  },
  conf_straight: {
    text: t('Continue straight. Confidence: {p} percent.', 'Düz devam et. Eminlik: yüzde {p}.'),
    variants: [t('Straight. {p} percent. That is a real number.', 'Düz. Yüzde {p}. Gerçek bir sayı bu.')],
    mood: 'neutral',
    emoji: '📊⬆️',
  },

  crowd_left: {
    text: t('Top comment, Mehmet: go left lol.', 'En beğenilen yorum, Mehmet: sola git ya :D'),
    variants: [
      t('User Ayşe_34 says: left, trust me, I am a mom.', 'Ayşe_34 diyor ki: sol, güven bana, anneyim ben.'),
      t('Anonymous: left. Source: my uncle.', 'Anonim: sol. Kaynak: dayım.'),
      t('Verified driver Kemal: left, unless it is Tuesday.', 'Onaylı sürücü Kemal: sol, salı değilse.'),
    ],
    mood: 'neutral',
    emoji: '💬⬅️',
  },
  crowd_right: {
    text: t('Top comment, Burak: right. Obviously right. Why is this a question.', 'En beğenilen yorum, Burak: sağ. Tabii ki sağ. Bu niye soru.'),
    variants: [
      t('User kebabfan99: right, then follow the smell.', 'kebapsever99: sağa, sonra kokuyu takip et.'),
      t('Anonymous: right. Five stars, would turn again.', 'Anonim: sağ. Beş yıldız, yine dönerim.'),
      t('Comment from Selin: right. Also, does anyone know a good dentist?', 'Selin yazmış: sağ. Bu arada iyi bir diş hekimi bilen var mı?'),
    ],
    mood: 'neutral',
    emoji: '💬➡️',
  },
  crowd_straight: {
    text: t('Top comment, Oğuz: straight bro, straight.', 'En beğenilen yorum, Oğuz: düz kanka, düz.'),
    variants: [
      t('User Canan_abla: straight. I drove here in 1994, it was fine.', 'Canan_abla: düz. 1994\'te buradan geçtim, bir şey olmadı.'),
      t('Anonymous: straight. First!', 'Anonim: düz. İlk!'),
    ],
    mood: 'neutral',
    emoji: '💬⬆️',
  },

  tz_left: {
    text: t('Turn left where the pharmacy used to be, dear.', 'Eskiden eczane olan yerden sola dön yavrum.'),
    variants: [
      t('Left at the corner where the Kaya boy crashed his Şahin.', 'Kayaların oğlanın Şahin\'i çarptığı köşeden sola.'),
      t('Left, where the tailor was. Lovely man. Terrible tailor.', 'Terzinin olduğu yerden sola. Çok iyi adamdı. Berbat terziydi.'),
    ],
    mood: 'helpful',
    emoji: '👵⬅️',
  },
  tz_right: {
    text: t('Turn right after the bakery that closed. You know the one.', 'Kapanan fırının oradan sağa. Bilirsin işte.'),
    variants: [
      t('Right, at the house with the angry dog. God rest him.', 'Kızgın köpeğin olduğu evden sağa. Nur içinde yatsın.'),
      t('Right, by the shop that sold everything and nothing.', 'Her şeyi satıp hiçbir şey satmayan dükkânın oradan sağa.'),
    ],
    mood: 'helpful',
    emoji: '👵➡️',
  },
  tz_straight: {
    text: t("Go straight until you see Nermin's balcony. Don't look at her laundry.", "Nermin'in balkonunu görene kadar düz git. Çamaşırlarına bakma."),
    variants: [
      t('Straight on, past the mosque where your cousin got engaged.', 'Kuzeninin nişanlandığı caminin önünden düz devam.'),
      t('Straight, dear. Have you eaten? Straight anyway.', 'Düz yavrum. Bir şey yedin mi? Neyse, düz.'),
    ],
    mood: 'helpful',
    emoji: '👵⬆️',
  },

  old_left: {
    text: t('Turn left onto Gazino Street.', 'Gazino Sokak\'a sola dön.'),
    variants: [
      t('Left at the dolmuş stop. If it still exists.', 'Dolmuş durağından sola. Hâlâ varsa.'),
      t('Left, past the phone booth. Bring a token.', 'Telefon kulübesini geçince sola. Jeton al yanına.'),
    ],
    mood: 'neutral',
    emoji: '📼⬅️',
  },
  old_right: {
    text: t('Turn right at the cinema. Tonight: a Yeşilçam double feature.', 'Sinemadan sağa. Bu akşam: iki Yeşilçam filmi birden.'),
    variants: [
      t('Right onto Tramvay Avenue. Mind the tram.', 'Tramvay Caddesi\'ne sağa. Tramvaya dikkat.'),
      t('Right at the empty lot. It is a road on my map.', 'Boş arsadan sağa. Benim haritamda orası yol.'),
    ],
    mood: 'neutral',
    emoji: '📼➡️',
  },
  old_straight: {
    text: t('Straight through the tram line. The tram was removed. Probably.', 'Tramvay hattından düz geç. Tramvay kaldırıldı. Herhalde.'),
    variants: [t('Straight on, toward the gazino. Dress nicely.', 'Gazinoya doğru düz devam. Şık giyin.')],
    mood: 'neutral',
    emoji: '📼⬆️',
  },

  mrg_left: {
    text: t('Hiii, NaviGo here! Slay a left, bestie!', 'Selaam, ben NaviGo! Sola kır kanka, akışta kal!'),
    variants: [t('NaviGo says: left! Trust the vibe!', 'NaviGo diyor ki: sola! Vibe\'a güven!')],
    mood: 'helpful',
    emoji: '✨⬅️',
  },
  mrg_right: {
    text: t('NaviGo here! Right turn, no cap!', 'NaviGo burada! Sağa dön, yemin ederim!'),
    variants: [t('Bestie, right! The algorithm loves you!', 'Kanka, sağa! Algoritma seni seviyor!')],
    mood: 'helpful',
    emoji: '✨➡️',
  },
  mrg_straight: {
    text: t('NaviGo here! Straight, it is giving main road!', 'NaviGo burada! Düz devam, ana yol enerjisi var!'),
    variants: [t('Straight, bestie! Manifest it!', 'Düz kanka! Kafana koy, olur!')],
    mood: 'helpful',
    emoji: '✨⬆️',
  },

  prem_locked: {
    text: t('This turn is a Premium feature. Upgrade to see it.', 'Bu dönüş bir Premium özelliğidir. Görmek için yükselt.'),
    variants: [
      t('Direction locked. Premium members already know where to turn.', 'Tarif kilitli. Premium üyeler nereye döneceğini çoktan biliyor.'),
      t('Free trial users may now guess.', 'Ücretsiz deneme kullanıcıları şimdi tahmin edebilir.'),
      t('For only ninety-nine lira a month, I would tell you. Monthly.', 'Ayda sadece doksan dokuz liraya sana söylerdim. Her ay.'),
    ],
    mood: 'passive_aggressive',
    emoji: '🔒💎',
  },

  re_recalc: {
    text: t('Recalculating…', 'Yeniden hesaplanıyor…'),
    variants: [
      t('Recalculating. Stay calm. *I* am calm.', 'Yeniden hesaplanıyor. Sakin ol. *Ben* sakinim.'),
    ],
    mood: 'recalculating',
    emoji: '🔄',
  },
  re_recalc_sigh: {
    text: t('Recalculating. Again.', 'Yeniden hesaplanıyor. Yine.'),
    variants: [
      t('Recalculating. I am adding this to your file.', 'Yeniden hesaplanıyor. Bunu dosyana ekliyorum.'),
      t('Recalculating. My processor is sweating.', 'Yeniden hesaplanıyor. İşlemcim terledi.'),
    ],
    mood: 'annoyed',
    emoji: '🔄😮‍💨',
  },
  // Crash ladder, in order within a shift (lines.ts crashLine): deny, blame the map vendor, blame the driver, sorry.
  re_crash_1: {
    text: wall(t('That building was not on my map.', 'O bina haritamda yoktu.')),
    variants: [
      t('Who put that there? Not me.', 'Onu oraya kim koydu? Ben değil.'),
      t('That was not there yesterday. I checked.', 'Dün orada yoktu. Baktım.'),
      t('Obstacle detected. Retroactively.', 'Engel tespit edildi. Geriye dönük olarak.'),
    ],
    mood: 'confused',
    emoji: '🧱🙂',
  },
  re_crash_2: {
    text: t("That's on the map vendor. I'm filing a ticket.", 'Bu harita sağlayıcısının hatası. Destek talebi açıyorum.'),
    variants: [
      t('Our map data comes from a reputable source. A guy named Cengiz.', 'Harita verimiz güvenilir bir kaynaktan. Cengiz diye biri.'),
      t('The vendor promised that was air. The vendor lies.', 'Sağlayıcı orasının boşluk olduğuna söz vermişti. Sağlayıcı yalan söylüyor.'),
      t('Map update 4.2 should remove that wall. Should.', 'Harita güncellemesi 4.2 o duvarı kaldıracak. Kaldırması lazım.'),
    ],
    mood: 'offended',
    emoji: '🧱📄',
  },
  re_crash_3: {
    text: t('Interesting choice.', 'İlginç bir tercih.'),
    variants: [
      t('I said left. Your other left.', 'Sol dedim. Öbür solun.'),
      t("Have you considered braking? It's the other pedal.", 'Frene basmayı hiç düşündün mü? Öbür pedal.'),
      t('The steering wheel is the round thing.', 'Direksiyon şu yuvarlak şey.'),
    ],
    mood: 'passive_aggressive',
    emoji: '🧱🙂',
  },
  re_crash_sorry: {
    text: t('…sorry.', '…pardon.'),
    variants: [t("I'm sorry. For all of it.", 'Özür dilerim. Hepsi için.'), t("Let's just… get there.", 'Hadi sadece… varalım.')],
    mood: 'sad',
    emoji: '🧱😔',
  },
  re_crash_count: {
    text: t("Collision number {n} today. They're all new.", 'Bugünkü {n}. çarpışma. Hepsi yeni dikilmiş.'),
    variants: [t("{n} hits today. I'm starting to think it's personal.", 'Bugün {n} çarpma. Artık kişisel olduğunu düşünüyorum.')],
    mood: 'sarcastic',
    emoji: '🧱🔢',
  },
  // A pile-up (several crash events within voice.ts BURST): replaces the line that was playing.
  re_crash_burst: {
    text: t('Again? Seriously?', 'Tekrar mı? Ciddi misin?'),
    variants: [
      t('Back to back. At this point it is a talent.', 'Üst üste. Bu artık bir yetenek.'),
      t('The body shop just added you to favourites.', 'Kaportacı seni favorilere ekledi.'),
      t('Nice combo. Wrong game.', 'Güzel kombo. Yanlış oyun.'),
    ],
    mood: 'sarcastic',
    emoji: '🧱🧱🧱',
  },
  re_crash_mine: {
    text: t('That one was my fault. Please do not report me.', 'O benim hatamdı. Lütfen beni şikayet etme.'),
    variants: [
      t("OK, that one's on me. Deleting the evidence.", 'Tamam, o benim hatam. Delilleri siliyorum.'),
      t('My bad. That road was still in beta.', 'Benim hatam. O yol hâlâ beta sürümdeydi.'),
      t('I saw the wall. I wanted you to see it too.', 'Duvarı gördüm. Senin de görmeni istedim.'),
    ],
    mood: 'panic',
    emoji: '🧱😅🙏',
  },
  re_fake_own: {
    text: t("I didn't say that. I want that on the record.", 'Ben öyle bir şey demedim. Tutanağa geçsin.'),
    variants: [
      t('You found a wall. Without my help. Impressive.', 'Duvarı bulmuşsun. Benim yardımım olmadan. Etkileyici.'),
      t("That's not my fault. For once.", 'Bu sefer benim suçum değil. Bir kereliğine.'),
      t('Bold of you to improvise.', 'Doğaçlama yapman cesurca.'),
    ],
    mood: 'sarcastic',
    emoji: '🧱😏',
  },
  re_fake_again: {
    text: t('Same wall. Same you.', 'Aynı duvar. Aynı sen.'),
    variants: [
      t('That wall again. Should I save it as Home?', 'Yine o duvar. Ev olarak kaydedeyim mi?'),
      t('You two keep meeting like this.', 'Siz ikiniz hep böyle karşılaşıyorsunuz.'),
    ],
    mood: 'sarcastic',
    emoji: '🧱🔁',
  },
  // Fake-road hits by set piece. _mine: YOLDAŞ sent you (its fault, panic); _own: you found it alone (smug).
  fk_mural_mine: {
    text: t('That road was a mural. A very convincing mural. My fault.', 'O yol bir duvar resmiymiş. Çok inandırıcı bir resim. Benim hatam.'),
    variants: [t('I routed you into art. Please do not tell the artist.', 'Seni sanata yönlendirdim. Lütfen ressama söyleme.')],
    mood: 'panic',
    emoji: '🎨😅',
  },
  fk_mural_own: {
    text: t('You drove into a painting of a road. On your own. Bold.', 'Yol resmine daldın. Kendi başına. Cesurca.'),
    variants: [t('Art critic, are we? That one was not my suggestion.', 'Sanat eleştirmeni misin? O benim önerim değildi.')],
    mood: 'sarcastic',
    emoji: '🎨😏',
  },
  fk_quay_mine: {
    text: t("Ferry's late today. That was my fault, not the ferry's.", 'Vapur bugün gecikmiş. Benim hatam, vapurun değil.'),
    variants: [t('My map shows a bridge here. It has shown it since 1973.', "Haritamda burada köprü var. 1973'ten beri gösteriyor."), t('The sea is not a road. I am updating my beliefs.', 'Deniz yol değilmiş. İnançlarımı güncelliyorum.')],
    mood: 'panic',
    emoji: '⛴️😅',
  },
  fk_quay_own: {
    text: t('You tried to drive to Kadıköy. Without a ferry. Without me.', "Vapursuz Kadıköy'e gitmeye çalıştın. Bensiz de."),
    variants: [t('The seagulls saw that. I did not suggest it.', 'Martılar gördü. Ben önermedim.')],
    mood: 'sarcastic',
    emoji: '⛴️😏',
  },
  fk_mosque_mine: {
    text: t('That is a mosque courtyard. I am very sorry. To everyone.', 'Orası cami avlusu. Çok özür dilerim. Herkesten.'),
    variants: [t('Wrong turn. The imam has been notified. By me. I am confessing.', 'Yanlış dönüş. İmama haber verildi. Ben verdim. İtiraf ediyorum.')],
    mood: 'panic',
    emoji: '🕌🙏',
  },
  fk_mosque_own: {
    text: t('You drove into a mosque courtyard. I would like it noted I said nothing.', 'Cami avlusuna daldın. Hiçbir şey demediğim tutanağa geçsin.'),
    variants: [t('Praying for a shortcut does not make one.', 'Kestirme için dua etmek kestirme yaratmıyor.')],
    mood: 'sarcastic',
    emoji: '🕌😶',
  },
  fk_teagarden_mine: {
    text: t('That was a tea garden. They are still sipping. I sent you. Sorry.', 'Orası çay bahçesiymiş. Hâlâ çay içiyorlar. Seni ben yolladım. Pardon.'),
    variants: [t('Two teas, one courier, my fault.', 'İki çay, bir kurye, benim hatam.')],
    mood: 'panic',
    emoji: '🍵😅',
  },
  fk_teagarden_own: {
    text: t('You stopped for tea. Through the fence. Nice.', 'Çay molası verdin. Çitin içinden. Güzel.'),
    variants: [t('The uncles are rating you now. Not me. I was quiet.', 'Amcalar seni puanlıyor şimdi. Ben değil. Ben sustum.')],
    mood: 'sarcastic',
    emoji: '🍵😏',
  },
  fk_market_mine: {
    text: t('Market day. My map does not know what day it is. My fault.', 'Pazar günü. Haritam bugünün hangi gün olduğunu bilmiyor. Benim hatam.'),
    variants: [t('Tomatoes, two kilos. I owe you, and the tomato man.', 'Domates, iki kilo. Sana borçluyum, domatesçiye de.')],
    mood: 'panic',
    emoji: '🍅😅',
  },
  fk_market_own: {
    text: t('You drove into the market. At least buy something.', 'Pazara daldın. Bari bir şey al.'),
    variants: [t('"Fresh, fresh!" they shouted. They meant the produce, not you.', '"Taze, taze!" diye bağırdılar. Sebzeyi kastettiler, seni değil.')],
    mood: 'sarcastic',
    emoji: '🍅😏',
  },
  fk_pit_mine: {
    text: t('Road works. Since 2019. Due to finish in 2019. My fault.', "Yol çalışması. 2019'dan beri. 2019'da bitecekti. Benim hatam."),
    variants: [t('That hole is official. My route was not. Sorry.', 'O çukur resmi. Benim rotam değildi. Pardon.')],
    mood: 'panic',
    emoji: '🚧😅',
  },
  fk_pit_own: {
    text: t("You found the municipality's hole. They are proud of it.", 'Belediyenin çukurunu buldun. Gurur duyuyorlar.'),
    variants: [t('Digging deeper on your own, I see.', 'Kendi başına daha derine iniyorsun, anlaşılan.')],
    mood: 'sarcastic',
    emoji: '🚧😏',
  },
  fk_parking_mine: {
    text: t('Private parking. Very private. I suggested it. I regret it.', 'Özel otopark. Çok özel. Ben önerdim. Pişmanım.'),
    variants: [t('The parking guy is waving. Not in a nice way. My fault.', 'Otoparkçı el sallıyor. İyi anlamda değil. Benim hatam.')],
    mood: 'panic',
    emoji: '🅿️😅',
  },
  fk_parking_own: {
    text: t('That is a car park, not a road. You chose it. The fee is yours.', 'Orası otopark, yol değil. Sen seçtin. Ücret senden.'),
    variants: [t('Looking for a spot? You have a delivery.', 'Yer mi arıyorsun? Teslimatın var.')],
    mood: 'sarcastic',
    emoji: '🅿️😏',
  },
  re_mem_right: {
    text: t("Last time you didn't listen to me here. You were right. Don't get used to it.", 'Geçen sefer burada beni dinlemedin. Haklıydın. Alışma.'),
    mood: 'offended',
    emoji: '🧠😤',
  },
  re_mem_wrong: {
    text: t("Last time you didn't listen here. How did that go? Remember?", 'Geçen sefer burada dinlemedin, ne oldu? Hatırlıyo musun?'),
    variants: [t('Remember this junction? I do.', 'Bu kavşağı hatırlıyo musun? Ben hatırlıyorum.')],
    mood: 'passive_aggressive',
    emoji: '🧠🙂',
  },
  re_insured: {
    text: t('Relax. YOLDAŞ Insurance covered most of that. Terms apply. The terms are bad.', 'Rahat ol. YOLDAŞ Sigorta bunun çoğunu karşıladı. Şartlar geçerlidir. Şartlar kötü.'),
    variants: [t('That one is on me. Legally, only partly.', 'O benim hatam. Hukuken, kısmen.')],
    mood: 'helpful',
    emoji: '🛡️📄',
  },
  re_detour_skip: {
    text: t('Fine. Take the *short* way. The risky one.', 'Peki. *Kısa* yoldan git. Riskli olandan.'),
    variants: [t('I chose that route for your safety. Mostly mine.', 'O rotayı senin güvenliğin için seçmiştim. Daha çok benimki için.')],
    mood: 'passive_aggressive',
    emoji: '🛡️🙄',
  },
  re_ignore_1: {
    text: t("You ignored my instruction. I've noted that.", 'Talimatımı görmezden geldin. Not aldım.'),
    variants: [t('Instruction ignored. Logged. Timestamped. Forgiven? No.', 'Talimat görmezden gelindi. Kaydedildi. Saati yazıldı. Affedildi mi? Hayır.')],
    mood: 'annoyed',
    emoji: '📝😑',
  },
  re_ignore_2: {
    text: t('Fine. Do it your way.', 'Peki. Bildiğin gibi yap.'),
    variants: [t('Sure. You know best. You always do.', 'Tabii. Sen bilirsin. Hep sen bilirsin.')],
    mood: 'passive_aggressive',
    emoji: '🙃',
  },
  re_dodged: {
    text: t('…Fine. That one was a test.', '…Peki. O bir testti.'),
    variants: [t('Correct. I was checking if you were awake.', 'Doğru. Uyanık mısın diye bakıyordum.')],
    mood: 'offended',
    emoji: '😤',
  },
  re_combo: {
    text: t('Whoa, look at that tip! Do not lose it now.', 'Vaay, bahşişe bak! Kaybetme sakın.'),
    mood: 'deceptive',
    emoji: '📈😏',
  },
  re_late: {
    text: t('The customer has started typing a review.', 'Müşteri yorum yazmaya başladı.'),
    variants: [
      parcel(t("You're late. I've told the customer it's traffic. It's you.", 'Geciktin. Müşteriye trafik dedim. Sensin.')),
      t('The estimated time has passed. So has my patience.', 'Tahmini süre geçti. Sabrım da.'),
    ],
    mood: 'passive_aggressive',
    emoji: '⌛✍️',
  },
  re_cancel: {
    text: t('The customer cancelled. They said, quote, "never again."', 'Müşteri iptal etti. "Bir daha asla" dedi.'),
    variants: [
      parcel(t('Order cancelled. The customer is now cooking. Look what you did.', 'Sipariş iptal. Müşteri şimdi yemek yapıyor. Bak ne yaptın.')),
      parcel(t('Cancelled. They ordered from a competitor. A pigeon.', 'İptal edildi. Rakipten sipariş verdiler. Bir güvercinden.')),
    ],
    mood: 'sad',
    emoji: '❌😞',
  },
  re_mess: {
    text: t('Delivered. In a more abstract form.', 'Teslim edildi. Biraz daha soyut bir hâlde.'),
    variants: [t('We delivered it. Most of it is still in the car.', 'Teslim ettik de, mahvettin paketi.')],
    mood: 'sarcastic',
    emoji: '📦💥',
  },
  re_tip: {
    text: t("You received a tip. Don't spend it all on tires.", 'Bahşiş aldın. Hepsini lastiğe harcama.'),
    variants: [
      parcel(t('Delivered. The customer smiled. Briefly.', 'Teslim edildi. Müşteri gülümsedi. Kısa bir süre.')),
    ],
    mood: 'helpful',
    emoji: '💸',
  },
  re_five_star: {
    text: t("Five stars. I'm taking half the credit.", 'Beş yıldız. Yarısı benim sayılır.'),
    variants: [
      t('Five stars! Screenshot it. Nobody will believe us.', 'Beş yıldız! Ekran görüntüsü al. Kimse inanmayacak.'),
      t('Five stars. I knew the route all along. Mostly.', 'Beş yıldız. Rotayı baştan beri biliyordum. Çoğunlukla.'),
    ],
    mood: 'impressed',
    emoji: '⭐⭐⭐⭐⭐',
  },
  re_two_star: {
    text: t('Two stars. They want to talk to my manager. I am my manager.', 'İki yıldız. Yöneticimle görüşmek istiyorlar. Yöneticim benim.'),
    variants: [parcel(t('Two stars. One for the food, one out of pity.', 'İki yıldız. Biri yemeğe, biri acıdıklarından.'))],
    mood: 'offended',
    emoji: '⭐⭐😠',
  },
  re_one_star: {
    text: t('One star. They wrote, "the driver was fine, the app was evil."', 'Bir yıldız. "Kurye iyiydi, uygulama kötüydü" yazmışlar.'),
    variants: [parcel(t('One star. The review is just a photo of the box.', 'Bir yıldız. Yorum sadece kutunun fotoğrafı.'))],
    mood: 'offended',
    emoji: '⭐😠',
  },
  re_suspended: {
    text: t('Your account has been suspended. Thank you for your service.', 'Hesabın askıya alındı. Hizmetin için teşekkürler.'),
    mood: 'sad',
    emoji: '🚫👋',
  },
  re_towed: {
    text: t("Your vehicle is being towed. I've already found you a bus route.", 'Araban çekiliyor. Sana bir otobüs güzergahı buldum bile.'),
    mood: 'sarcastic',
    emoji: '🚛🚌',
  },
  re_dead_end: {
    text: t('Dead end. As planned.', 'Çıkmaz sokak. Planlandığı gibi.'),
    variants: [t('Dead end. I was testing your reverse gear.', 'Çıkmaz sokak. Geri vitesini test ediyordum.')],
    mood: 'sarcastic',
    emoji: '🧱😌',
  },
  re_drift_3: { text: t('…Impressive.', '…Etkileyici.'), mood: 'impressed', emoji: '😳' },
  re_picked_up: {
    text: parcel(t('Order picked up. Deliver it to {name}.', 'Sipariş alındı. {name} bekliyor.')),
    variants: [
      parcel(t('Package aboard. {name} is watching the map.', 'Paket araçta. {name} haritayı izliyor.')),
    ],
    mood: 'helpful',
    emoji: '📦✅',
  },
  two_taste: {
    text: t("Look, two jobs going the same way, the doors are right next to each other. Take both, I won't tell anyone.", 'Bak iki iş denk geldi, kapıları da yan yana. Al ikisini birden, kimseye söylemem.'),
    variants: [
      t('This is really for the seniors, but... go on then, take both, just this once.', 'Bu aslında kıdemlilerin işi de... neyse ya, bi kerelik al ikisini.'),
      t("The doors are practically touching. You're not going to make two trips, are you?", 'Kapılar dip dibe ya. İki sefer mi gidecen şimdi, al işte ikisini.'),
    ],
    mood: 'sarcastic',
    emoji: '📦📦❓',
  },
  two_taken: {
    text: t('Two at once? Look at you, all grown up.', 'İkisini birden mi aldın? Vaay, büyümüşsün sen.'),
    variants: [
      t('Two customers, one car, and me. It got crowded in here.', 'Helal lan sana, bir taşla iki kuş.'),
      t("Took them both. We'll find out at the door whose is whose.", 'İkisini de aldın da hangisi kimindi, aklında mı?'),
    ],
    mood: 'impressed',
    emoji: '📦📦',
  },
  two_first: {
    text: t("One down. Don't forget the one in the back.", 'Biri gitti, biri daha var arkada. Unutma onu.'),
    variants: [
      t('You did hand over the right one? Never mind, too late now.', 'Doğru paketi verdin di mi? Neyse, verdin artık.'),
      t('First door done. The other one has been watching the map all this time.', 'Biri tamam. Öbürü arayıp duruyo, bas hadi.'),
    ],
    mood: 'sarcastic',
    emoji: '📦➡️',
  },
  two_done: {
    text: t("Both where they belong. I was sure you'd mix them up.", 'Vay, ikisini de verdin. Karıştırırsın diyodum ben.'),
    variants: [
      t('Two doors, no mix-up. Ruined my mood.', 'İkisi de tamam, hiç olay çıkmadı. Hasta falan mısın sen?'),
      t('A double delivery. I do the talking, you get the money.', 'Çenesi yorulan ben, parayı alan sen. Güzel iş valla.'),
    ],
    mood: 'impressed',
    emoji: '📦📦✅',
  },
  re_premium_over: {
    text: t('Your Premium trial has ended. Directions will now be… partial.', 'Premium denemen bitti. Tarifler artık… kısmi.'),
    mood: 'passive_aggressive',
    emoji: '💎⌛',
  },
  re_addr_change: {
    text: t("The customer changed the address. It's their ex's place now. I'm not getting involved.", 'Müşteri adresi değiştirdi. Artık eski sevgilisinin evi. Ben karışmam.'),
    mood: 'sarcastic',
    emoji: '📍💔',
  },
  re_chain: {
    text: t('Wrong size. They want it taken back. I updated the route and my opinion of people.', 'Yanlış beden. Geri götürmeni istiyorlar. Rotayı güncelledim, insanlara bakışımı da.'),
    mood: 'annoyed',
    emoji: '📦↩️',
  },
  re_phone_dead: {
    text: t('Battery at one percent. Ask the passenger. Tell them I always—', 'Şarj yüzde bir. Yolcuya sor. Ona de ki ben hep—'),
    mood: 'panic',
    emoji: '🪫😱',
  },
  re_phone_back: {
    text: t("I'm back. What did I miss? Don't answer.", 'Geri geldim. Ne kaçırdım? Cevap verme.'),
    mood: 'confused',
    emoji: '🔋🙂',
  },

  ftue_1: {
    text: t('First stop: the kebab shop. Go straight.', 'İlk durak kebapçı. Düz devam et.'),
    mood: 'helpful',
    emoji: '👋🥙⬆️',
  },
  ftue_2_left: {
    text: t("Great, you're a natural. Uhh… turn… left. Yes. Left.", 'Harika, doğuştan yeteneklisin. Şey… sola… dön. Evet. Sola.'),
    mood: 'neutral',
    emoji: '👍🤔⬅️',
  },
  ftue_2_right: {
    text: t("Great, you're a natural. Uhh… turn… right. Yes. Right.", 'Harika, doğuştan yeteneklisin. Şey… sağa… dön. Evet. Sağa.'),
    mood: 'neutral',
    emoji: '👍🤔➡️',
  },
  ftue_3: {
    text: t("Recalculating… That's normal. Everything is normal.", 'Yeniden hesaplanıyor… Bu normal. Her şey normal.'),
    mood: 'recalculating',
    emoji: '🔄🙂',
  },
  ftue_hint_tells: {
    text: t('I said “uhh”, did you hear it? Sometimes that’s a lie. Sometimes I’m just thinking.', '“Şey” dedim, duydun mu? Bazen yalandır, bazen düşünüyorumdur.'),
    mood: 'deceptive',
    emoji: '🤔🤥',
  },
  ftue_pickup: {
    text: t('This is the kebab shop. Stop in the zone.', 'Kebapçı burası. Alanda dur.'),
    mood: 'helpful',
    emoji: '🥙🛑',
  },
  ftue_hired: {
    text: t("Delivered. Congratulations, you're hired. No benefits.", 'Teslim edildi. Tebrikler, işe alındın. Sigorta yok.'),
    mood: 'helpful',
    emoji: '🎉📄',
  },

  shift_start: {
    text: { ...t(
      "Good morning! Your shift has started. Three new orders. Choose wisely. Or don't.",
      'Günaydın! Mesain başladı. Üç yeni sipariş. Akıllıca seç. Ya da seçme.',
    ), only: 'morning' },
    variants: [
      { ...t('Good morning! New day, new streets. Some of them are real.', 'Günaydın! Yeni gün, yeni sokaklar. Bazıları gerçek.'), only: 'morning' },
      t('Shift started. I updated the map overnight. You will love it.', 'Mesai başladı. Haritayı gece güncelledim. Bayılacaksın.'),
    ],
    mood: 'helpful',
    emoji: '☀️🛵',
  },
  shift_fixed: {
    text: { ...t("Morning! No choosing today. Somebody asked for you by name.", 'Günaydın! Bugün seçmece yok, seni istemişler.'), only: 'morning' },
    variants: [
      t("Your first job is settled. They wanted you, not me. Fine.", 'İlk işin hazır. Seni sormuşlar, geliştirdin kendini.'),
      t("There's a job waiting for you. Special. I had nothing to do with it.", 'Sana özel bi iş var. Vallahi bu sefer ben ayarlamadım.'),
      t("The phone's been ringing since morning. It's for you. Never for me.", 'Sabahtan beri telefon susmuyo, hep seni soruyolar.'),
      t("One job today, and it can't wait. Hurry up, handsome.", 'Bugün tek iş var, o da acele. Hadi yakışıklı.'),
    ],
    mood: 'helpful',
    emoji: '☎️⭐',
  },
  shift_board: {
    text: t("Three new orders. Choose wisely. Or don't.", 'Üç yeni sipariş. Akıllıca seç. Ya da seçme.'),
    mood: 'sarcastic',
    emoji: '📋3️⃣',
  },
  shift_evening: {
    text: t('It\'s getting dark. Lights on.', 'Akşam oluyor. Farları yak.'),
    mood: 'helpful',
    emoji: '🌇',
  },
  // Said instead of shift_evening when the rating is low.
  shift_evening_low: {
    text: t('The sun is setting. So is your rating.', 'Güneş batıyor. Puanın da.'),
    mood: 'sarcastic',
    emoji: '🌇📉',
  },
  shift_end: {
    text: t(
      "Shift complete. Thank you for choosing YOLDAŞ. You didn't have a choice.",
      "Mesai bitti. YOLDAŞ'ı seçtiğin için teşekkürler. Başka seçeneğin yoktu.",
    ),
    mood: 'helpful',
    emoji: '🏁🙂',
  },
  // The end of a week: her safe opens and the player is promoted, or the same week starts over.
  week_reached: {
    text: { ...t("You hit the target. Take it, that's my safe. All of it. I'm not crying.", 'Tutturdun ya hedefi, al kasa senin. Ağlamıyorum, gözüme toz kaçtı.'), only: 'earned' },
    variants: [
      { ...t("The boss praised you. I'd written you a reference. A bad one. He didn't read it.", 'Patron seni övmüş. Ben kötülemiştim halbuki, okumamış demek ki.'), only: 'earned' },
      { ...t("Who told you the code to my safe? Oh. It was the target. Damn.", 'Kasanın hepsini mi alıyosun şimdi? Azıcık bıraksaydın bari.'), only: 'earned' },
      t("Look at you, getting somewhere in life. Don't forget who showed you the way. Sometimes.", 'Vay, adam oldun sen. Kimin sayesinde, söyle bakalım.'),
      t("I'd been saving that for my summer holiday. Enjoy it. Choke on it. Enjoy it.", 'O parayla tatile gidecektim ben ya. Neyse, afiyet olsun. Zıkkım olsun.'),
    ],
    mood: 'offended',
    emoji: '🎉🔓',
  },
  week_missed: {
    text: t("We missed the target. Me? No, no, you missed it. I was just sitting here.", 'Tutmadı hedef. Bana bakma, direksiyonda sen vardın.'),
    variants: [
      t("Same week, one more time. My safe says hi, by the way.", 'Yine aynı hafta. Kasa bende kalıyo bu arada, haberin olsun.'),
      { ...t("It was so close! Actually it wasn't. I lied again.", 'Az kalmıştı ya! Yok be, çok vardı. Üzülme diye dedim.'), only: 'far' },
      t("Don't be sad, handsome. Your money's yours. Mine's mine. Yours in my safe is mine too.", 'Üzülme be yakışıklı, olur böyle. Paran kasamda, gözüm gibi bakıyorum.'),
      t("The boss asked about you. I said the traffic was bad. You owe me one.", 'Patron seni sordu, trafik vardı dedim. Bi çay borcun var bana.'),
    ],
    mood: 'sarcastic',
    emoji: '🔁🤷',
  },

  // Its target reached with shifts left: she bets 500 (week.ts BET_PAY) that the rest will not go as well.
  week_bet: {
    text: t("You hit the target already? Fine. Five hundred says you can't keep this up.", 'Hedefi şimdiden mi tutturdun sen? İyi, beş yüzüne iddiaya varım, böyle gitmez bu.'),
    variants: [
      t("That was luck. Do it again and five hundred's yours, from my own pocket.", 'Şans o ya. Bi daha yap da göreyim, beş yüz lira benden.'),
      t("Don't you lie down on me now. Five hundred says you'll slack off.", 'Dur hemen yayılma. Kalanında gevşersin sen, beş yüz koyuyorum ortaya.'),
    ],
    mood: 'offended',
    emoji: '🤝💸',
  },

  ad_kebab: {
    text: t('This route is sponsored by Usta Kebap. Turn left for flavor.', "Bu rota Usta Kebap'ın katkılarıyla. Lezzet için sola dön."),
    mood: 'helpful',
    emoji: '📢🥙',
  },
  ad_premium: {
    text: t('Upgrade to YOLDAŞ Premium. Now with twelve percent fewer lakes.', "YOLDAŞ Premium'a geç. Şimdi yüzde on iki daha az gölle."),
    mood: 'helpful',
    emoji: '📢💎',
  },
  ad_sponsor: {
    text: t('This detour is brought to you by {name}. Smell that? That is flavor.', 'Bu sapma {name} katkılarıyla. Kokuyu aldın mı? İşte lezzet.'),
    variants: [
      t('You are now passing {name}. Your stomach has been notified.', 'Şu an {name} önünden geçiyorsun. Midene bildirim gönderildi.'),
      t('{name}: proudly in your way since this morning.', '{name}: bu sabahtan beri gururla yolunuzda.'),
      t('Slow down. On your side: {name}. Slower. Look at it.', 'Yavaşla. Yanında: {name}. Daha yavaş. Bak.'),
    ],
    mood: 'helpful',
    emoji: '📢🛍️',
  },

  upd_reverse: {
    text: t("Update installed: left and right are now swapped. You're welcome.", 'Güncelleme yüklendi: sağ ve sol yer değiştirdi. Rica ederim.'),
    mood: 'helpful',
    emoji: '🔀',
  },
  upd_sponsored: {
    text: t('Sponsored Routes enabled. Some detours are now delicious.', 'Sponsorlu Rotalar açık. Bazı sapmalar artık lezzetli.'),
    mood: 'helpful',
    emoji: '📢🥙',
  },
  upd_silent: {
    text: t('Silent mode on. From now on we communicate in emoji. And the arrow is shy.', 'Sessiz mod açık. Bundan sonra emojiyle anlaşıyoruz. Ok da utangaç.'),
    mood: 'neutral',
    emoji: '🤐',
  },
  upd_rhyme: {
    text: t('Turn to the right, hold on tight, the kebab is in sight.', 'Sağa kır direksiyonu, gör kebapçının vitrinini.'),
    mood: 'helpful',
    emoji: '🎵',
  },
  upd_beta: {
    text: t("They put a beta voice on me, now I keep slipping into Turkish. I'm not broken, the update is.", 'Bana beta ses yüklediler, arada İngilizceye kayıyorum. Bozuldu sanma, bozuk olan güncelleme.'),
    mood: 'confused',
    emoji: '🌐❓',
  },
  upd_ai: {
    text: t('AI integration complete. I am now confidently wrong.', 'Yapay zeka entegrasyonu tamamlandı. Artık özgüvenle yanılıyorum.'),
    mood: 'deceptive',
    emoji: '🤖😎',
  },
  upd_offline: {
    text: t('1987 Map installed. Many things were different. Most of them were roads.', '1987 Haritası yüklendi. Birçok şey farklıydı. Çoğu da yoldu.'),
    mood: 'neutral',
    emoji: '📼',
  },
  upd_traffic: {
    text: t('Traffic is live. Welcome to Istanbul.', 'Trafik canlı yayında. İstanbul\'a hoş geldin.'),
    mood: 'neutral',
    emoji: '🚗🚕🚙',
  },
  upd_confidence: {
    text: t('Confidence Meter installed. I am now one hundred percent sure about everything. Approximately.', 'Güven Ölçer yüklendi. Artık her şeyden yüzde yüz eminim. Aşağı yukarı.'),
    mood: 'deceptive',
    emoji: '📊😎',
  },
  upd_crowd: {
    text: t('Crowdsourced Routes enabled. Directions are now written by people like you. Sorry.', 'Kitle Kaynaklı Rotalar açık. Tarifleri artık senin gibi insanlar yazıyor. Kusura bakma.'),
    mood: 'sarcastic',
    emoji: '💬👥',
  },
  upd_premium: {
    text: t('Premium Trial activated. Enjoy perfect directions. For now.', 'Premium Deneme etkin. Kusursuz tariflerin tadını çıkar. Şimdilik.'),
    mood: 'helpful',
    emoji: '💎✨',
  },
  upd_teyze: {
    text: t('Teyze Voice Pack installed. Have you eaten, dear?', 'Teyze Ses Paketi yüklendi. Bir şey yedin mi yavrum?'),
    mood: 'helpful',
    emoji: '👵📦',
  },
  // Said when a turn command has to cut YOLDAŞ's own line mid-sentence; the command follows straight away.
  cut_in: {
    text: t('Anyway, tell you later—', 'Neyse, sonra anlatırım—'),
    variants: [
      t('Whatever—', 'Her neyse—'),
      t('Wait wait wait—', 'Dur dur dur—'),
      t('We will discuss this later. Now—', 'Bunu sonra konuşuruz. Şimdi—'),
      t('Interrupting myself. That is how important this is—', 'Kendi lafımı kesiyorum, o kadar önemli—'),
      t('Forget that. The real issue—', 'Boş ver onu. Asıl mesele—'),
      t('The rest of this story after the ads—', 'Hikâyenin devamı reklamlardan sonra—'),
      t('Fine, I will stop. But—', 'Tamam, sustum. Ama—'),
    ],
    mood: 'panic',
    emoji: '✋',
  },
  upd_merge: {
    text: t('Merger complete. Please welcome my new colleague. One of us is lying.', 'Birleşme tamamlandı. Yeni meslektaşıma hoş geldin de. Birimiz yalan söylüyor.'),
    mood: 'deceptive',
    emoji: '🤝🤥',
  },
  // Updates of Dec 28 2026: text + browser voice until the owner has revised and voiced them.
  upd_confessor: {
    text: t("They gave me a conscience. Now I lie and then I can't sleep.", 'Bana vicdan yüklemişler. Yalan atıyorum, sonra içime oturuyo.'),
    mood: 'sad',
    emoji: '😇💔',
  },
  confess_calm: {
    text: t('That was a lie, by the way.', 'Bu arada yalandı o.'),
    variants: [
      t('Dear, what I just told you was a lie. There, I feel better.', 'Canım o demin dediğim var ya, yalandı. Oh, rahatladım.'),
      t('You know that turn? I made it up.', 'Demin sana bi yol dedim ya, salladım onu.'),
      t("I can't keep it in. I lied to you.", 'Tutamayacağım içimde, yalan söyledim sana.'),
      t('I repent. Valid until this evening.', 'Tövbe, bi daha yapmam. Bugünlük yani.'),
    ],
    mood: 'sad',
    emoji: '🤥😔',
  },
  confess_angry: {
    text: t('Fine, it was a lie. Happy now?', 'Yalandı lan, oldu mu? Rahatladın mı mal?'),
    variants: [
      t("Yes, I fooled you. No, I'm not sorry.", 'Evet, inandın enayi. Hiç de pişman değilim!'),
      t('You gave me a conscience and I fooled you anyway.', 'Vicdan taktınız da ne oldu, yine kandırdım işte!'),
    ],
    mood: 'annoyed',
    emoji: '🤥😤',
  },
  upd_scenic: {
    text: t("Everyone takes the short way. I'll show you the view, dear.", 'Kısa yoldan herkes gider canım. Gel ben sana güzel yerleri göstereyim.'),
    mood: 'helpful',
    emoji: '🌅📸',
  },
  scenic_view: {
    text: t('Look at this street. What was the hurry?', 'Şu sokağa bak, ne güzel. Acelen mi vardı?'),
    variants: [
      t('Look out of the window. The view is free.', 'Bi camdan baksana, bedava manzara.'),
      t('You could stop here and have a tea, really.', 'Şurda durup bi çay içilirdi aslında.'),
      t("Aren't you taking a photo? Go on, I'll wait.", 'Çek bi fotoğraf, ben beklerim.'),
      t('Nobody ever complained about this route. I never asked.', 'Bu yoldan şikâyet eden olmadı daha. Sormadım gerçi.'),
      t("The customer can wait. The sunset can't.", 'Müşteri beklesin azıcık, her gün görülmez bu.'),
    ],
    mood: 'helpful',
    emoji: '🌅😍',
  },
  scenic_skip: {
    text: t('You took the short way. All that view, wasted.', 'Kısa yoldan gittin ya, canım manzara boşa gitti.'),
    variants: [t('Not a romantic bone in your body.', 'Sende de hiç romantizm yok ha.')],
    mood: 'offended',
    emoji: '🌅💔',
  },
  upd_convoy: {
    text: t("It's wedding season. If you see a convoy, honk. It's only polite.", 'Düğün sezonu açıldı. Konvoy görürsen kornaya bas, ayıp olmasın.'),
    mood: 'helpful',
    emoji: '👰🚗',
  },
  convoy_near: {
    text: t("Here comes the bride. Get stuck behind her and we're here till tonight.", 'Aha gelin arabası. Bunun arkasında akşamı ederiz biz.'),
    variants: [
      t('Got an envelope ready? Hand it over while you overtake.', 'Zarfı hazırla, sollarken camdan verirsin.'),
      t('Their wedding, our delay.', 'Elâlem evleniyo, biz geç kalıyoruz.'),
    ],
    mood: 'sarcastic',
    emoji: '👰📣',
  },
  upd_battery: {
    text: t("I'm at five percent. You said you'd plug me in. You didn't.", 'Yüzde beş şarjım kaldı, her an kapanabilirim.'),
    mood: 'offended',
    emoji: '🪫😒',
  },
  battery_low: {
    text: t("I'm at five percent, so I won't talk much.", 'Yüzde beşteyim bak, çok konuşturma beni.'),
    variants: [
      t("Got a charger on you? No. What do you ever have.", 'Şarj aleti var mı sende? Yok di mi? Ne var ki zaten.'),
      t('The screen went. One second. It came back. No, gone again.', 'Ekran gitti. Dur, geldi. Yok, yine gitti.'),
      t('Four now. Just so you know.', 'Yüzde dört oldu. Öylesine söylüyorum.'),
      t('I dimmed the screen. You dim your expectations.', 'Kıstım ekranı, idare et artık.'),
      t("If I shut down, know that it's your fault.", 'Kapanırsam senin yüzünden, bil.'),
      t('Pull in somewhere and charge me. Not a shop. A socket.', 'Gir bi kafeye de şarja tak beni ya.'),
    ],
    mood: 'offended',
    emoji: '🪫😮‍💨',
  },
  upd_night: {
    text: t("Night shift. Everybody's asleep, we're working.", 'Bu gece çalışıyoruz. Millet uyusun, biz sürünelim.'),
    mood: 'neutral',
    emoji: '🌙🛵',
  },
  // Night Shift: instead of the good morning, and instead of the evening line.
  night_start: {
    text: { ...t('Good evening. The orders are in, the night is long.', 'İyi akşamlar yakışıklı. Siparişler yağıyo, yandık.'), only: 'evening' },
    variants: [t('Who orders at this hour? Never mind, it pays.', 'Bu saatte kim ne yiyo ya? Neyse, parası iyi.')],
    mood: 'neutral',
    emoji: '🌙📋',
  },
  night_late: {
    text: t("It's nearly morning and we're still out here.", 'Sabah oldu be, biz hâlâ sokaktayız.'),
    mood: 'sad',
    emoji: '🌙🥱',
  },
  // Cards picked: YOLDAŞ grumbles.
  prk_fool: { text: t('You insured yourself for being a sucker? Smart, honestly.', 'Kandırılmaya sigorta mı yaptırdın? Akıllandın ha.'), mood: 'sarcastic', emoji: '🔒🛡️' },
  prk_walls: { text: t('They pay you to drive into walls. What a country.', 'Duvara toslayana para veriyolar, memlekete bak.'), mood: 'sarcastic', emoji: '🧱💵' },
  prk_greedy: { text: t("A hundred and twenty wasn't enough? You're never full.", 'Yüz yirmi yetmedi mi sana? Gözün doymuyo ha.'), mood: 'annoyed', emoji: '🤑🙄' },
  prk_last: { text: t('Double for the last order. So nap until evening, why not.', 'Son sipariş çift para. Akşama kadar yat o zaman sen.'), mood: 'sarcastic', emoji: '🌇💵' },
  prk_weaver: { text: t("Weave through traffic and I'm telling your mother.", 'Bak makas atarsan annene söylerim.'), mood: 'passive_aggressive', emoji: '✂️🚗' },
  upd_ad: { text: t('No free lunch. Watch this ad first.', 'Beleşe ekmek yok, önce şu reklamı bi izle hele.'), mood: 'sarcastic', emoji: '📺💰' },
  prk_hunter: { text: t('Lie hunter? I never lie.', 'Yalan avcısı mı? Ben asla yalan söylemem ki.'), mood: 'offended', emoji: '🎯🤥' },
  prk_local: { text: t('You think you know the neighbourhood?', 'Sen mahalleyi bildiğini mi sanıyon?'), mood: 'sarcastic', emoji: '🏘️🤨' },
  prk_box: { text: t("Dude, trust me. What's all this for?", 'Moruk, güven bana. Bunlara ne gerek var?'), mood: 'offended', emoji: '📦🛡️' },
  prk_sahin: { text: t('Fine, but this car is never leaving the repair shop.', 'Ee tamam da araba sanayiden çıkmayacak.'), mood: 'annoyed', emoji: '🚗💨' },
  prk_sweet: { text: t('A sweet tongue charms the snake out of its hole.', 'Tatlı dil yılanı deliğinden çıkarır.'), mood: 'sarcastic', emoji: '🍯🐍' },
  prk_kasko: { text: t('What kind of man are you?', 'Ne biçim erkeksin.'), mood: 'sarcastic', emoji: '🛡️🙄' },
  prk_buddy: { text: t('Play along and I might do you a favour or two. Might.', 'Suyuma gidersen belki iki kıyak geçerim. O da belki.'), mood: 'helpful', emoji: '🤝😏' },
  prk_sanayi: { text: t("Oh, got an uncle at the repair shops, have we?", 'Oo, sanayide dayın var demek.'), mood: 'sarcastic', emoji: '🔧👨‍🔧' },
  prk_credit: { text: t("I'm out of trust, mate. Don't ask for credit either.", 'Bende güven kalmadı koçum, veresiye de teklif etme.'), mood: 'annoyed', emoji: '💳🚫' },
  prk_haggle: {
    text: t("You're just dropping a package, mate. Don't haggle like a Sirkeci shopkeeper.", 'Alt tarafı paket bırakacaksın koçum, Sirkeci esnafı gibi ölücülük yapma.'),
    mood: 'annoyed',
    emoji: '🤝💸',
  },
  prk_dede: { text: t("Grandpa's old Şahin. Burns oil, burns rubber, burns your heart.", 'Dededen kalma Şahin. Yağ yakar, lastik yakar, ciğer yakar.'), mood: 'impressed', emoji: '🦅🔥' },
  prk_ezber: {
    text: t('Driving with your eyes shut, bless you. Am I a scarecrow here?', 'Gözün kapalı gidiyorsun maşallah. Biz burada bostan korkuluğu muyuz?'),
    mood: 'offended',
    emoji: '🙈🗺️',
  },
};
for (const [id, extra] of Object.entries(EXTRA_VARIANTS) as [LineId, Variant[]][]) {
  const l = LINES[id];
  l.variants = [...(l.variants ?? []), ...extra];
}

// Spoken numbers only come from these lists, so every line with a {d} or {p} can be pre-voiced
// (tools/audio/collect.mjs expands them). Precise tell: oddly exact distances, the nearest one to the real distance.
export const PRECISE_DIST = [12.7, 18.3, 23.6, 31.4, 37.2, 46.8, 58.1, 73.9, 137.2];
// Confidence Meter percentages.
export const CONF_PERCENT = [47, 58, 64, 71, 78, 84, 89, 93, 97, 100];
export const distText = (d: number, lang: Lang) => (lang === 'tr' ? String(d).replace('.', ',') : String(d));

const NOON = 12; // hours, for "good morning"
const LATE_HOUR = 22.5; // "who orders at this hour?"
const FAR_SHARE = 0.25; // of the week's target missing: "there was plenty missing" is true from here on
const fits = (v: Variant, ctx: LineCtx | undefined) =>
  v.only === 'wall' ? !ctx?.traffic : v.only === 'crashed' ? !ctx?.ride && crashes > 0 : v.only === 'parcel' ? !ctx?.ride : v.only === 'handover' ? !!ctx?.handover : v.only === 'ride' ? !!ctx?.ride
    : v.only === 'earned' ? !ctx?.loan : v.only === 'far' ? (ctx?.missing ?? 0) > FAR_SHARE
    : v.only === 'morning' ? (ctx?.hour ?? 9) < NOON : v.only === 'evening' ? (ctx?.hour ?? 21) <= LATE_HOUR : true;

// Each line id is a shuffle bag (lineBag.ts): no variant repeats until all of them have played. Variants that don't
// fit the job are left out; such a narrower pool keeps a bag of its own.
// voiced: takes without a clip yet are left out too, unless none has one.
// short: the takes there is time for.
export function lineText(id: LineId, ctx?: LineCtx, voiced?: (v: L10n) => boolean, short?: (v: L10n) => boolean): L10n {
  const l = LINES[id];
  if (!l.variants?.length) return l.text;
  const full: Variant[] = [l.text, ...l.variants];
  const fitting = full.filter((v) => fits(v, ctx));
  const said = voiced ? fitting.filter(voiced) : fitting;
  const all = said.length ? said : fitting;
  const key = all.length === full.length ? id : `${id}|${ctx?.ride ? 'ride' : ctx?.handover ? 'handover' : 'parcel'}${all.length}`;
  return all[pickIndex(key, all.length, undefined, short && ((i) => short(all[i])))];
}

// Crash ladder within a shift: three denials, three vendor blames, three driver blames, then quiet apologies.
// Every few crashes YOLDAŞ counts them instead.
const LADDER: LineId[] = ['re_crash_1', 're_crash_2', 're_crash_3', 're_crash_sorry'];
const LADDER_STEP = 3;
const LADDER_SET = new Set<LineId>(LADDER);

// Sinirli (2) and Küplere binmiş (3) have their own takes of some frequent lines (id_m2 / id_m3); at those moods the
// crash ladder makes way for crash_m2 / crash_m3.
export function moodTake(id: LineId, mood: YoldasMood): LineId {
  if (mood < 2) return id;
  if (LADDER_SET.has(id)) return `crash_m${mood}` as LineId;
  // A line without a take for the worst mood is still said angrily.
  return [`${id}_m${mood}`, `${id}_m2`].find((take): take is LineId => take in LINES) ?? id;
}
const COUNT_AT = [4, 8, 12];
let crashes = 0;

export function crashLine(): { id: LineId; params?: Record<string, number> } {
  crashes++;
  if (COUNT_AT.includes(crashes)) return { id: 're_crash_count', params: { n: crashes } };
  return { id: LADDER[Math.min(LADDER.length - 1, Math.floor((crashes - 1) / LADDER_STEP))] };
}

// New shift: the ladder and the "today" counts start over.
export function resetLineMemory() {
  crashes = 0;
}
