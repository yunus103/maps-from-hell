// Pedestrian bark lines (S7) and traffic drivers' shouts (DRIVER, below). Plain data: which archetype says what on which topic, and in which voice.
// Turkish is the owner-approved text; EN is a short natural gloss for the EN build.
// Topics match PedBark.topic (world/pedCast.ts). 'gather' and 'argue' are shared by every adult archetype.
import type { Archetype, BarkTopic } from '../world/pedCast';
import type { DriverYell, L10n } from './types';

const t = (en: string, tr: string): L10n => ({ en, tr });

// Voice speaker key (tools/audio/voices.json) per archetype. 'oltaci' is a new voice, picked at voicing time.
export const NPC_SPEAKER: Record<Archetype, string> = {
  teyze: 'teyze',
  amca: 'grandpa',
  genc_m: 'student',
  genc_f: 'customer_f',
  business: 'plaza',
  esnaf: 'mechanic',
  simitci: 'customer_m',
  taraftar: 'abi',
  oltaci: 'oltaci',
  kadin: 'teyze', // not cast any more; sounds like a teyze if one ever shows up
};

type Lines = Partial<Record<Exclude<BarkTopic, 'gather' | 'argue'>, L10n[]>>;

const OWN: Record<Exclude<Archetype, 'kadin'>, Lines> = {
  teyze: {
    hit: [
      t('Ouch, my back! My back is gone!', 'Ayy belim! Belim gitti!'),
      t('Have you no mother and father, you good-for-nothing!', 'Senin anan baban yok mu hayırsız!'),
      t('Are you blind, child!', 'Kör müsün evladım!'),
      t('God damn you!', 'Allah belanı versin!'),
      t('Ow, my leg! Help!', 'Ahh bacağım! Yetişin!'),
    ],
    near: [
      t('Oh, my heart jumped into my mouth!', 'Ay yüreğim ağzıma geldi!'),
      t('Slow down, son!', 'Yavaş be oğlum!'),
      t('Oh oh oh, it nearly ran me over!', 'Ay ay ay, ezecekti beni!'),
      t('May you go blind!', 'Kör olasıca!'),
    ],
    horn: [
      t('My blood pressure shot up! Why are you honking!', 'Tansiyonum fırladı! Ne korna çalıyon!'),
      t('Go on, honk, climb on top of me why don\'t you!', 'Bas bas, tepeme çık istersen!'),
      t('Why are you shouting, am I deaf?!', 'Ne bağırıyorsun be, sağır mıyım!'),
    ],
    pass: [t('Bought two kilos of onions at the market, my arm\'s about to fall off.', 'Pazardan iki kilo soğan aldım, kolum koptu valla.'), t('Can a tomato really cost this much…', 'Bu domates bu fiyata mı olur ya…')],
    stopTraffic: [
      t('Hold on there, child!', 'Dur hele evladım!'),
      t('This is a crosswalk, child!', 'Yaya geçidi bu evladım!'),
      t('Wait, I\'m crossing!', 'Dur bekle, geçiyorum!'),
    ],
  },
  amca: {
    hit: [
      t('Did you buy your license from a butcher?!', 'Ehliyeti kasaptan mı aldın lan!'),
      t('Ah, my back! There goes my hernia!', 'Ah belim! Gitti fıtık!'),
      t('Where did our old city go…', 'Nereye gitti bizim eski şehir…'),
      t('Screw your license!', 'Hay senin ehliyetini sikeyim!'),
      t('Is this how we drove in my day?!', 'Bizim zamanımızda böyle mi sürülürdü!'),
    ],
    near: [
      t('Whoa! Easy there, young man!', 'Hoop! Ağır ol delikanlı!'),
      t('Slow down, will you!', 'Yavaş lan!'),
      t('Man, that was close!', 'Lan az kalsın!'),
      t('Whoa! Bless you, slow down!', 'Hoppala! Gözünü seveyim, yavaş!'),
    ],
    horn: [
      t('Just run me over and be at peace.', 'Üstümden geç de rahatla.'),
      t('Will you fly if you press the horn?', 'Kornaya basınca uçacak mısın?'),
      t('Stop that, my ears are gone!', 'Çalma şunu be, kulağım gitti!'),
    ],
    pass: [
      t('Forty years on this street, never seen traffic like this.', 'Kırk yıldır bu sokaktayım, böyle trafik görmedim.'),
      t('If only the municipality would fix this sidewalk…', 'Şu belediye bir el atsa şu kaldırıma…'),
      t('Where did the tea house move to?', 'Çay ocağı nereye taşındı ya?'),
    ],
  },
  genc_m: {
    hit: [
      t('Bro, what are you doing, watch it!', 'Birader napıyosun lan, dikkat etsene!'),
      t('Idiot, look where you\'re going!', 'Hayvan, önüne baksana!'),
      t('I got your plate, you just wait!', 'Plakanı aldım senin, bekle sen!'),
      t('Fuck, man, my foot!', 'Siktir lan, ayağım!'),
      t('For fuck\'s sake, what did you do, man!', 'Amına koyayım, ne yaptın lan!'),
    ],
    near: [
      t('Whoa whoa, you almost ran me over!', 'Oha oha, üstüme çıksaydın!'),
      t('Watch the road, man!', 'Önüne bak lan!'),
      t('For fuck\'s sake, that was close!', 'Amına koyayım, az kalsın!'),
      t('Whoa, the guy\'s crazy!', 'Oha, adam deli!'),
      t('Fuck, man, are you blind?!', 'Siktir lan, gözün kör mü!'),
    ],
    horn: [
      t('Okay bro, we\'re moving!', 'Tamam birader, geçiyoruz!'),
      t('Bro, enough already!', 'Birader yeter be!'),
      t('What, man?!', 'Ne var lan!'),
    ],
    pass: [
      t('I\'m filming this, hold on.', 'Bunu çekiyorum, dur.'),
      t('This courier is fast as a bullet.', 'Bu kurye mermi gibi ha.'),
      t('Bro, this courier flies.', 'Kanka bu kurye uçuyor.'),
    ],
  },
  genc_f: {
    hit: [
      t('Are you kidding me?! I can\'t believe this!', 'Ya şaka mısın sen?! İnanamıyorum ya!'),
      t('My phone! Is the screen cracked?!', 'Telefonum! Ekranı kırıldı mı?!'),
      t('Hey, look where you\'re going!', 'Ayol önüne baksana!'),
      t('Oh, my bag! Everyone saw!', 'Ay, çantam! Herkes gördü!'),
      t('I\'m calling the police, I\'m not joking!', 'Polis çağırıcam, şaka değil!'),
    ],
    near: [
      t('Aah! Are you insane?!', 'Aaa! Manyak mısın sen?!'),
      t('My heart just dropped!', 'Ayol kalbime indi!'),
      t('Ugh, watch out!', 'Ayy, dikkat etsene be!'),
      t('Maniac!', 'Manyak!'),
      t('Are you stupid or what?!', 'Salak mısın ya!'),
    ],
    horn: [
      t('Just shut up already!', 'Ya bi sus!'),
      t('Stop leaning on the horn, we\'re not deaf!', 'Kornaya basıp durma, sağır değiliz!'),
      t('What do you want?!', 'Ne istiyorsun ya!'),
    ],
    pass: [
      t('Posting this to my story, hold on.', 'Hikâyeye atıyorum bunu, dur.'),
      t('The bus didn\'t come again.', 'Otobüs gene gelmedi ya.'),
      t('The coffee line is so long too…', 'Kahve sırası da uzun ya…'),
    ],
  },
  business: {
    hit: [
      t('I\'m already late for the meeting, and now this!', 'Toplantıya geç kalıyorum zaten, bir de bu!'),
      t('Do you know how much this jacket costs?', 'Ya bu ceket kaç para biliyor musun?'),
      t('I\'ll have the company sue you, I\'m serious!', 'Şirkete dava açtırırım, ciddiyim!'),
      t('My lawyer will call you!', 'Avukatım sizi arayacak!'),
      t('It was this suit\'s first day!', 'Bu takım elbisenin ilk günüydü!'),
    ],
    near: [
      t('Doesn\'t even say sorry!', 'Pardon da demiyor ya!'),
      t('Easy, man, my coffee spilled!', 'Abi yavaş, kahve döküldü!'),
      t('Damn it, my phone fell!', 'Allah kahretsin, telefon düştü!'),
      t('Oh fuck, my coffee!', 'Hassiktir, kahvem!'),
    ],
    horn: [
      t('Okay okay, I\'m in a meeting!', 'Tamam be, meetingdeyim!'),
      t('What stress, honestly.', 'Bu ne stres ya.'),
      t('OK, I\'m crossing, relax!', 'Tamam, geçiyorum, sakin!'),
    ],
    pass: [
      t('Yes yes, sending the slides now…', 'Evet evet, slaytı atıyorum şimdi…'),
      t('I\'ll reply to that email, it\'s on my mind.', 'Mail\'e dönüş yapacağım, aklımda.'),
      t('One minute, I\'ll call you back…', 'Bir dakika, geri arayacağım…'),
    ],
  },
  esnaf: {
    hit: [
      t('Good God, you almost took out my stall!', 'Hay Allah\'ım ya, tezgâhı devirecektin!'),
      t('Wow wow wow! Do you even have insurance?', 'Vay vay vay! Sigortan var mı senin?'),
      t('Pal, don\'t do this in front of my shop!', 'Hemşerim dükkânın önünde yapma bunu!'),
      t('You knocked the goods over, pick them up!', 'Malları dağıttın, topla bakalım!'),
      t('Oh fuck, my stall!', 'Hassiktir, tezgâh!'),
    ],
    near: [
      t('Hey, watch where you\'re going!', 'Lan önüne baksana!'),
      t('This is a sidewalk, not a road!', 'Kaldırım bu, yol değil!'),
      t('Slow down, you nearly hit the window!', 'Yavaş be, vitrine giriyordun!'),
      t('Whoa whoa whoa!', 'Hop hop hop!'),
    ],
    horn: [
      t('Go on, honk, you\'ve scared off every customer!', 'Bas bakalım, bütün müşteriyi kaçırdın!'),
      t('Why are you giving me a headache at dawn!', 'Sabahın köründe ne kafa ütülüyorsun!'),
      t('Calling customers with your horn?!', 'Kornayla müşteri mi çağırıyorsun!'),
    ],
    pass: [
      t('Here you go, miss, nice and fresh!', 'Buyrun abla, taze taze!'),
      t('Go grab two strong teas from over there, buddy!', 'Oradan iki açık çay kap gel koçum!'),
      t('Come on, come on, prices are down!', 'Gel abi gel, ucuzladı!'),
    ],
  },
  simitci: {
    hit: [
      t('The simits are gone!', 'Simitler gitti!'),
      t('Who\'s going to pay for this tray now?', 'Bu tablayı kim ödeyecek şimdi?'),
      t('Bro, this is our bread and butter!', 'Abi ekmek paramız bu ya!'),
      t('Tray on the ground, simits in the mud!', 'Tabla yere, simit çamura!'),
      t('Today\'s earnings are gone!', 'Bugünkü kazanç gitti be!'),
    ],
    near: [
      t('Whoops! The tray was about to fall!', 'Hoppala! Tabla düşecekti!'),
      t('Easy, boss!', 'Ağır gel usta!'),
      t('Careful, the sesame is falling off!', 'Aman ha, susamlar döküldü!'),
      t('Fuck, the tray!', 'Siktir, tabla!'),
    ],
    horn: [
      t('Do you want a simit or are you honking?', 'Simit mi istiyosun, korna mı çalıyorsun?'),
      t('Don\'t shout, bro, I\'m right here!', 'Bağırma abi, dibindeyim zaten!'),
      t('If you\'re not buying a simit, stop honking!', 'Simit almayacaksan çalma be!'),
    ],
    pass: [
      t('Simiiit! Fresh simit!', 'Simiiit! Taze simit!'),
      t('Hot simit, nice and crispy!', 'Sıcak simit var, gevrek gevrek!'),
      t('Got poğaça too, got açma too!', 'Poğaça da var, açma da var!'),
    ],
  },
  taraftar: {
    hit: [
      t('Who does this on match day!', 'Maç günü yapılır mı bu ya!'),
      t('You ruined my jersey!', 'Lan mahvettin formayı!'),
      t('Brother, we\'re tense enough today already!', 'Kardeşim biz bugün zaten gerginiz!'),
      t('We\'re losing already, and now you!', 'Lan zaten kaybediyoruz, bir de sen!'),
      t('For fuck\'s sake, look at my jersey!', 'Amına koyayım, formaya bak!'),
    ],
    near: [
      t('Easy there, champ, we\'re making it to the match!', 'Yavaş kral, maça yetişiyoruz!'),
      t('Whoa, that\'s a straight red card move!', 'Oha, direkt kırmızı kartlık hareket!'),
      t('That\'s a foul, man, a foul!', 'Faul lan bu, faul!'),
      t('Oh fuck, that was close!', 'Hassiktir, az kalsın!'),
    ],
    horn: [
      t('Honk at the match, brother!', 'Kornayı maçta çalarsın kardeşim!'),
      t('Go on, honk, like the stands!', 'Bas bas, tribün gibi!'),
      t('Hit the horn, who\'s the champion?!', 'Bas kornaya, şampiyon kim!'),
    ],
    pass: [
      t('We need three points today!', 'Bugün üç puan lazım!'),
      t('Did you find a ticket?', 'Bilet buldun mu sen?'),
      t('This is our year!', 'Bu sene bizim sene!'),
    ],
  },
  oltaci: {
    hit: [
      t('You broke my rod!', 'Oltamı kırdın be!'),
      t('One horse mackerel since morning, and you scared that off too!', 'Sabahtan beri tek istavrit tuttum, onu da kaçırdın!'),
      t('Curse your steering wheel!', 'Hay senin direksiyonuna!'),
      t('The bucket, the bait, everything is gone!', 'Kova gitti, yem gitti, her şey gitti!'),
      t('Lad, what have you done!', 'Uşağum ne yaptun!'),
    ],
    near: [
      t('Don\'t scare the fish!', 'Balıkları ürkütme be!'),
      t('Easy, the bucket will tip!', 'Yavaş, kova devrilecek!'),
      t('Easy, lad, the fish will run!', 'Yavaş uşağum, balık kaçar!'),
      t('Whoa, don\'t snag my line!', 'Hoop, misinaya takılma!'),
    ],
    horn: [
      t('Don\'t shout, the fish will flee!', 'Bağırma, balık kaçar!'),
      t('Are you going to catch fish by honking?', 'Korna çalarak balık mı tutacaksın?'),
      t('Calling anchovies with your horn?', 'Kornayla hamsi mi çağırıyon?'),
    ],
    pass: [
      t('They\'re not biting today.', 'Bugün vurmuyor bunlar.'),
      t('Bluefish will come in the evening, you\'ll see.', 'Lüfer çıkar akşama, görürsün.'),
      t('Did the anchovies reach the market?', 'Hamsi geldi mi pazara?'),
    ],
  },
};

// Spoken by whichever adult archetype is nearby, in that archetype's own voice.
const SHARED: Record<'gather' | 'argue', L10n[]> = {
  gather: [
    t('Are you okay, man?', 'Abi iyi misin?'),
    t('Can you get up?', 'Kalkabildin mi?'),
    t('Get his plate!', 'Plakasını çeksene!'),
    t('Drive slower, man!', 'Yavaş sür lan!'),
    t('Call an ambulance!', 'Ambulans çağırın!'),
    t('Nothing happened, right?', 'Bir şey olmadı, değil mi?'),
  ],
  argue: [
    t('You watch out too!', 'Sen de dikkat etsene!'),
    t('Me watch out? Tell that to the car!', 'Ben mi dikkat edeyim, o arabaya söyle!'),
    t('Don\'t yell at me, pal!', 'Bana bağırma kardeşim!'),
    t('Who are you to shout at me?!', 'Sen kimsin de bana bağırıyorsun!'),
    t('Get out of here, man!', 'Hadi lan oradan!'),
    t('Fuck off, man!', 'Siktir git lan!'),
  ],
};

// Close passes fire far more often than the rest, so 'near' also draws on lines the archetype already has (and
// already voiced) that fit a car brushing past. Indices into OWN[arch][topic].
const NEAR_EXTRA: Partial<Record<Exclude<Archetype, 'kadin'>, [Exclude<BarkTopic, 'gather' | 'argue'>, number][]>> = {
  teyze: [['hit', 2]],
  amca: [['hit', 0]],
  genc_m: [['hit', 0], ['hit', 1]],
  genc_f: [['hit', 2]],
  business: [['horn', 1]],
  esnaf: [['hit', 2]],
  taraftar: [['hit', 2]],
  oltaci: [['hit', 2]],
};
const NEAR: Partial<Record<Archetype, L10n[]>> = {};
for (const [arch, own] of Object.entries(OWN) as [Exclude<Archetype, 'kadin'>, Lines][])
  NEAR[arch] = [...(own.near ?? []), ...(NEAR_EXTRA[arch] ?? []).map(([tp, i]) => own[tp]![i])];

export function npcLines(arch: Archetype, topic: BarkTopic): readonly L10n[] {
  if (topic === 'gather' || topic === 'argue') return SHARED[topic];
  const a = arch === 'kadin' ? 'teyze' : arch;
  return (topic === 'near' ? NEAR[a] : OWN[a][topic]) ?? [];
}

// Traffic drivers shouting from their car. Every line is voiced in each DRIVER_VOICES speaker, so no line may
// give away who says it (no "ayol").
export const DRIVER_VOICES = ['mechanic', 'customer_f', 'student', 'driver_m', 'driver_f'] as const;

const DRIVER: Record<DriverYell['topic'], L10n[]> = {
  hit: [
    t('Who the hell gave you a license!', 'Ehliyeti kim verdi lan sana!'),
    t('Man, I haven\'t even peeled the plastic off yet!', 'Abi daha jelatinini sökmedim!'),
    t('This thing has no insurance, damn it!', 'Kasko yok lan bunda!'),
    t('Get out and let\'s talk, pal!', 'İn aşağı da konuşalım hemşerim!'),
    t('I\'m still paying this thing off, brother!', 'Bunun daha taksiti bitmedi kardeşim!'),
    t('You didn\'t see a whole car, chief?!', 'Koskoca arabayı görmedin mi reis!'),
    t('Well done, boss, there goes the bumper!', 'Helal olsun başkan, tamponu indirdin!'),
    t('You\'re paying the body shop!', 'Kaportacının parasını sen vericen!'),
    t('Not even the evil eye bead could save it!', 'Nazar boncuğu bile kurtarmadı be!'),
    t('I just had it washed this morning!', 'Daha sabah yıkattım be!'),
    t('We\'re filling out an accident report, don\'t move!', 'Tutanak tutcaz, kıpırdama!'),
    t('You think this is a fairground or what!', 'Lunapark mı sandın lan burayı!'),
    t('Did you get your license from a butcher, you oaf!', 'Ehliyeti kasaptan mı aldın ayı!'),
    t('What\'s up, bro, look where you\'re going!', 'Hayırdır birader, önüne baksana lan!'),
    t('Are you blind, you idiot!', 'Kör müsün lan mal!'),
    t('I spit on any car you drive, you dog!', 'Senin kullanacağın arabaya tüküreyim it!'),
    t('Man, I just drove this out of the showroom!', 'Lan arabayı yeni çıkardım galeriden!'),
    t('Do you even have insurance, man?', 'Sigortan var mı lan senin?'),
    t('My insurance ran out yesterday, yesterday!', 'Kaskom dün bitti, dün!'),
    t('Look, look at the scratch!', 'Bak bak, çiziği gör!'),
    t('I bought this on installments!', 'Bunu taksitle aldım be!'),
    t('Oh fuck, the door is gone!', 'Hassiktir, kapı gitti!'),
    t('Fuck off, man, tear up your license!', 'Siktir git lan, ehliyetini yırt!'),
    t('For fuck\'s sake, you ripped off my bumper!', 'Amına koyayım, tamponu söktün!'),
    t('I\'m calling the police, don\'t run!', 'Polis çağırıyorum, kaçma!'),
    t('What kind of driving is that, man?!', 'Ne biçim sürüyorsun lan sen!'),
    t('Who\'s paying for this, who?!', 'Kim ödeyecek bunu, kim!'),
    t('Are you blind, man?!', 'Gözün kör mü lan!'),
    t('Show me your registration!', 'Ver bakayım ruhsatı!'),
    t('Man, today of all days!', 'Lan bugün de mi!'),
    t('Goddamn courier!', 'Siktiğimin kuryesi!'),
    t('Fucking hell, my car!', 'Amına koduğumun, arabam!'),
  ],
  near: [
    t('You think you own the road?!', 'Yol babanın malı mı lan!'),
    t('Is signalling a sin, bro?!', 'Sinyal vermek haram mı birader!'),
    t('You doing a rally here or what?!', 'Ralli mi yapıyon lan burda!'),
    t('Man, you scared the hell out of me!', 'Ödüm koptu be adam!'),
    t('Is your mirror just for decoration?!', 'Dikiz aynası süs mü abi!'),
    t('Where\'s the fire?!', 'Yangından mal mı kaçırıyon!'),
    t('You cut right under my nose!', 'Burnumun dibinden kırdın be!'),
    t('I\'ve got the deed to this lane, chief!', 'Bu şeridin tapusu bende reis!'),
    t('Use your signal, you clod!', 'Sinyal versene davar!'),
    t('What\'s up, bro, look where you\'re going!', 'Hayırdır birader, önüne baksana lan!'),
    t('Are you blind, you idiot!', 'Kör müsün lan mal!'),
    t('Signal, man, signal!', 'Sinyal ne lan, sinyal!'),
    t('Are you flying, man?!', 'Uçuyor musun lan!'),
    t('Slow down, man, there\'s a kid in the car!', 'Yavaş lan, çocuk var arabada!'),
    t('Where are you going, man, where?!', 'Nereye lan, nereye!'),
    t('No overtaking on the right!', 'Sağdan sollama yapılmaz be!'),
    t('Whoa, that was close!', 'Oha, az kalsın!'),
    t('Don\'t squeeze me, man!', 'Sıkıştırma lan beni!'),
    t('Did you win your license in a raffle?!', 'Ehliyet çekilişten mi çıktı!'),
    t('Late for a wedding or what?!', 'Düğüne mi yetişiyon be!'),
    t('Fuck, man, that was close!', 'Siktir lan, az kalsın!'),
    t('Come here, man!', 'Gel lan buraya!'),
    t('Is the road yours, man?!', 'Yol senin mi lan!'),
    t('Couriers are always like this!', 'Kuryeler zaten hep böyle!'),
    t('Fuck off, you excuse for a courier!', 'Siktir git, kurye müsveddesi!'),
    t('Use your signal, for fuck\'s sake!', 'Sinyal ver, amına koyayım!'),
  ],
};
// One-word shouts (owner's): traffic throws these more often than the long lines, on hits and close calls alike.
const DRIVER_SHORT: L10n[] = [
  t('Scumbag!', 'Şerefsiz!'),
  t('Animal!', 'Hayvan!'),
  t('Ox!', 'Öküz!'),
  t('Donkey!', 'Eşek!'),
  t('Moron!', 'Dangalak!'),
  t('Idiot!', 'Mal!'),
  t('Stupid!', 'Salak!'),
  t('Oaf!', 'Ayı!'),
  t('Clod!', 'Davar!'),
  t('Dimwit!', 'Angut!'),
  t('Cucumber!', 'Hıyar!'),
  t('Jerk!', 'Dallama!'),
  t('Halfwit!', 'Gerizekalı!'),
  t('Maniac!', 'Manyak!'),
  t('Blockhead!', 'Odun!'),
  t('Dingbat!', 'Dingil!'),
  t('Loser!', 'Lavuk!'),
  t('Fool!', 'Ahmak!'),
  t('Get lost!', 'Defol!'),
  t('Whoa!', 'Oha!'),
  t('Get going!', 'Yürü git!'),
  t('Scumbag!', 'Şerefsiz herif!'),
  t('Prick!', 'Yavşak!'),
  t('Prick of a man!', 'Yavşak herif!'),
  t('Pimp!', 'Pezevenk!'),
  t('Bastard!', 'Piç!'),
  t('Fuck off!', 'Siktir!'),
  t('Oh fuck, man!', 'Hassiktir lan!'),
  t('For fuck\'s sake!', 'Amına koyayım!'),
  t('Goddamn!', 'Siktiğimin!'),
];
export const DRIVER_SHORT_SHARE = 0.4; // chance a driver's shout is a one-worder

export const driverLines = (topic: DriverYell['topic']): readonly L10n[] => DRIVER[topic];
export const driverShortLines = (): readonly L10n[] => DRIVER_SHORT;

// The kadın sürücü car (trafficBrain persona 'female'): someone shouts at it when the player tangles with it. The
// owner's own clip (KADIN_CLIP) replaces these placeholders once it is in public/audio.
export const KADIN_SPEAKER = 'mechanic';
export const KADIN_CLIP = 'sfx/kadin_surucu.mp3';
const KADIN: L10n[] = [t('Woman driver!', 'Kadın sürücü!'), t('Of course, a woman driver!', 'Tabii ya, kadın sürücü!')];
export const kadinLines = (): readonly L10n[] => KADIN;

// Taxi and dolmuş drivers get one of the two deep voices, couriers the young one, other cars any of the five.
export function driverSpeaker(vehicle: DriverYell['vehicle'], seed: number, female = false): string {
  if (female) return seed % 2 ? 'driver_f' : 'customer_f';
  if (vehicle === 'taxi' || vehicle === 'dolmus') return seed % 2 ? 'driver_m' : 'mechanic';
  if (vehicle === 'moto') return 'student';
  return DRIVER_VOICES[seed % DRIVER_VOICES.length];
}
