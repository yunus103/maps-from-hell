import type {
  ActiveOrder,
  CarSample,
  EdgeId,
  GamePhase,
  L10n,
  Mood,
  NavCommand,
  NavEvent,
  NodeId,
  PassengerDirector,
  PassengerId,
  PassengerView,
  PatienceCause,
  Place,
  Shift,
  ShiftEvent,
  ShiftState,
  Speaker,
  Subtitle,
  Turn,
  Voice,
} from './types';
import type { PassengerFigure } from './passengerFigure';
import { pickFrom } from './lineBag';
import { hasSwear } from './swears';
import { driftTaste, SULK } from './patience';
import { landmarks } from '../world/districtMap';
import type { WorldGraph } from '../world/roadGraph';

// Direction calls. They are fun, never evidence: whatever a passenger adds to a call goes with right and wrong ones.
const TIE = 1; // m: exits this close to the best cost are equally good (same rule as the navigator)
const FAKE_LIE_SHARE = 0.4; // a "1987" call points into a fake street this often (when there is one)
const TAIL_GOOD: [number, number] = [0.35, 0.6]; // [an old story, else a concrete local reason] after a right call
const TAIL_BAD: [number, number] = [0.6, 0.85]; // after a wrong one
const AGREE_LINE = 0.2;
const YOLDAS_RETORT = 0.2;
const YOLDAS_SULK = 0.3;
const CALLS_MAX = 4; // per ride; with a dead phone the passenger is the navigator and calls them all
const CALL_GAP = 12; // s
const SPEAK_FALLBACK_DIST = 22; // m: say the call even if YOLDAŞ has not spoken yet
const EXIT_DIST = 12; // m from the node centre along the exit street before the exit counts
const PHONE_DEAD_HONESTY = 0.85; // the passenger navigates the whole order: mostly right
const SARMA_HONESTY = 0.55; // the one shortcut teyze is so sure about
// The tip (₺). Gains are × passengerMul, and so is their limit.
const TIP_MAX = 20; // one passenger moves the tip by this much at most, either way
const TIP_KEEP = 10; // anger leaves at least this on the tip
const RIGHT_TIP = 4; // followed a right call
const HAPPY_TIP = 3; // halfway, still in a good mood
const DOOR_TIP = 5; // the same at the door
const PHOTO_TIP = 8;
const DRIFT_TIP_RATE = 2.5; // per s × driftTaste, drift lovers only
const ANGRY_TIP = 3; // getting angry
const ANGRY_AGAIN = 2; // each new reason while angry
const ANGRY_EVERY = 5; // s of anger per further lira
// Talk
const HAPPY_AT = 80; // patience that counts as a good mood
const MOMENTS = 2; // character moments per ride: small talk, the meeting, the photo, a happy word
const MOMENT_AFTER = 8; // s aboard before the first
const COMPLAINTS = 2; // drift / crash lines per ride besides the warning and the anger
const COMPLAINT_GAP = 10; // s
const CHEERS = 2; // drift lines of a drift lover per ride
const CHEER_GAP = 7;
const AGE_TIME = 4; // s the card shows how young Nuri Dede feels
const NOTE_TIME = 2.2; // s the card says why patience fell
const FAST_KMH = 70;
const FAST_HOLD = 1.5;
const SLOW_KMH = 15;
const SLOW_HOLD = 8;
const TALK_GAP = 2.5; // s between minor passenger lines
const CHATTER_MIN = 18;
const CHATTER_RANGE = 12;
const FIGURE_OUT = 3; // m from the place zone to the sidewalk
const CRASH_TTL = 4; // s a crash line may wait out nav lines: chaos is when it should land
const LINE_COOLDOWN = 30; // s before the same passenger line may play again
const TURN_ETA = 4; // s: a junction this close belongs to YOLDAŞ
// The night-shift worker
const DOZE_OFF = 6; // s after boarding
const DOZE_AGAIN = 12; // s after being woken
// Steve
const PHOTO_REACH = 45; // m past a landmark's own radius
const PHOTO_CLEAR = 90; // m from the door: no stop right before arriving
const PHOTO_WAIT = 12; // s to stop
const PHOTO_STILL = 2.5; // s standing
const PHOTO_SPEED = 1; // m/s
const PHOTO_CALMS = 15; // patience a photo gives back

type LineKey =
  | 'greet' | 'left' | 'right' | 'straight' | 'shortcut' | 'wrong' | 'agree' | 'toldYou' | 'smug' | 'sorry'
  | 'drift' | 'crash' | 'fast' | 'slow' | 'byeGood' | 'byeBad' | 'cancel' | 'chatter' | 'warn' | 'angry' | 'happy';

export interface PassengerDef {
  name: L10n;
  emoji: string;
  short: string; // where the full name does not fit
  tagline: L10n; // card hint at how far to trust their directions
  color: number; // figure clothes
  speaker: Speaker;
  honesty: number; // chance a direction call is the true best exit
  callChance: number; // chance to call a direction at a junction YOLDAŞ called
  ages?: number[]; // how old each drift makes him feel, one per drift line: said in order, not at random
  // drift = love lines for whoever likes it (patience.ts driftTaste), hate lines otherwise; any list may be empty
  lines: Record<LineKey, L10n[]>;
}

const t = (en: string, tr: string): L10n => ({ en, tr });
const en = (s: string): L10n => ({ en: s, tr: s }); // the tourist speaks English in both languages
const speaker = (label: L10n, pitch: number, rate: number, voiceRank: number, lang?: 'en'): Speaker => ({
  kind: 'passenger', label, pitch, rate, voiceRank, lang,
});

const TEYZE = t('Auntie Ayşe', 'Ayşe Teyze');
const ABI = t('Emre Abi', 'Emre Abi');
const PLAZA = t('Office Guy Kerem', 'Plazacı Kerem');
const TOURIST = t('Tourist Steve', 'Turist Steve');
const GRANDPA = t('Grandpa Nuri', 'Nuri Dede');
const BRIDE = t('Bride Selin', 'Gelin Selin');
const STUDENT = t('Student Deniz', 'Öğrenci Deniz');
const SLEEPER = t('Night-Shift İsmail', 'Gececi İsmail');

export const PASSENGERS: Record<PassengerId, PassengerDef> = {
  teyze: {
    name: TEYZE,
    short: 'Ayşe',
    emoji: '👵',
    tagline: t('Knows every back street', 'Her ara sokağı bilir'),
    color: 0x7a4b8c,
    speaker: speaker(TEYZE, 1.5, 0.95, 1),
    honesty: 0.55,
    callChance: 0.7,
    lines: {
      greet: [
        t('Hello son. Drive slowly, I have eggs.', 'Merhaba oğlum. Yavaş git, yumurta var.'),
        t('Oh, so young. Does your mother know you drive?', 'Aa, ne kadar genç. Annen biliyor mu araba sürdüğünü?'),
      ],
      left: [t('No no, left! Left!', 'Yok yok, sola! Sola!'), t('Turn left here, son.', 'Buradan sola dön oğlum.')],
      right: [t('Turn right here, son.', 'Buradan sağa dön oğlum.'), t('Right, son, right!', 'Sağa oğlum, sağa!')],
      straight: [t('Go straight, son, straight!', 'Düz git oğlum, düz!')],
      shortcut: [
        t('I know a shortcut. Trust your auntie.', 'Ben kestirme biliyorum. Teyzene güven.'),
        t('My sister-in-law lives there. It is shorter.', 'Görümcem orada oturuyor. Oradan daha kısa.'),
      ],
      wrong: [
        t('There used to be a bakery there. In 1987.', 'Orada eskiden bir fırın vardı. 1987\'de.'),
        t('That is how we went to my wedding.', 'Düğünüme oradan gitmiştik.'),
      ],
      agree: [t('See? Even the phone knows.', 'Bak, telefon bile biliyor.')],
      toldYou: [t('I told you, son. Nobody listens to auntie.', 'Ben sana dedim oğlum. Teyzeyi kimse dinlemiyor.')],
      smug: [t('See? Auntie knows. Write that down.', 'Gördün mü? Teyzen bilir. Yaz bunu bir kenara.')],
      sorry: [t('Hm. When did they close this? Nobody tells me anything.', 'Hıh. Bu ne zaman kapandı? Bana kimse bir şey söylemiyor.')],
      drift: [
        t('Slow down! I have eggs!', 'Yavaş! Yumurta var!'),
        t('Oh my God! Son, what are you doing!', 'Aman Allahım! Oğlum ne yapıyorsun!'),
        t('My blood pressure! Where are my pills?', 'Tansiyonum! Hapım nerede benim?'),
      ],
      crash: [t('Ay, my back! I will tell your mother!', 'Ay belim! Annene söyleyeceğim!')],
      fast: [t('This is not a highway, son!', 'Burası otoban değil oğlum!')],
      slow: [],
      byeGood: [t('You are a good boy. Here, for your tea.', 'Aferin sana. Al bu da çay parası.')],
      byeBad: [t('My son drives better. And he is a dentist.', 'Benim oğlum daha iyi sürer. Diş hekimi ama.')],
      cancel: [t('Stop the car! I am getting out here!', 'Durdur arabayı! Ben burada iniyorum!')],
      warn: [
        t('Look, son. Do that again and I am taking the dolmuş.', 'Bak oğlum, bi daha yaparsan inerim valla.'),
        t('Half the eggs are gone. Leave me the other half.', 'Yumurtaların yarısı gitti evladım, kalanı kucağıma alayım bari.'),
      ],
      angry: [
        t('Enough! My blood pressure hit the roof. Forget the tip!', 'Yeter be oğlum! Tansiyonum çıktı, bahşiş mahşiş yok sana!'),
        t('I am not telling your mother, son. I am telling the headman!', 'Seni muhtara şikâyet edeceğim, görürsün sen!'),
      ],
      happy: [
        t('Mashallah, smooth as water. I have a niece, by the way.', 'Maşallah oğlum, ne güzel sürüyosun. Yeğenim bekâr, aklında olsun.'),
        t('Oh, how lovely. Even the eggs fell asleep.', 'Oh, ne rahat gidiyoruz. İçim geçmiş valla.'),
      ],
      chatter: [
        t('Are you married? I have a niece. Very cultured.', 'Evli misin? Bir yeğenim var. Çok kültürlü.'),
        t('Do not listen to that phone. Phones know nothing.', 'O telefonu dinleme. Telefon ne bilir.'),
        t('Hello, Fatma? I am in the car. No, a courier. Yes, he looks hungry.', 'Alo Fatma? Arabadayım. Yok, kurye. Evet, aç gibi duruyor.'),
      ],
    },
  },

  abi: {
    name: ABI,
    short: 'Emre',
    emoji: '😎',
    tagline: t('Knows the night spots', 'Her mekânı bilir'),
    color: 0x1f1f24,
    speaker: speaker(ABI, 0.8, 1.25, 2),
    honesty: 0.4,
    callChance: 0.45,
    lines: {
      greet: [t('Abi! Finally! Let\'s go, let\'s go!', 'Abi! Nihayet! Bas bas bas!')],
      left: [t('Left, abi, left!', 'Sol abi, sol!')],
      right: [t('Hit the right, abi!', 'Sağa kır abi!')],
      straight: [t('Straight! Floor it!', 'Dümdüz! Gömmek lazım!')],
      shortcut: [t('I park here every night, I know it.', 'Her gece buraya park ediyorum, bilirim.')],
      wrong: [
        t('Trust me. I think. Maybe.', 'Güven bana. Sanırım. Galiba.'),
        t('My uncle said there was a road. In like 1987.', 'Dayım orada yol var demişti. 1987 falan.'),
      ],
      agree: [t('Phone gets it, abi!', 'Telefon da çakmış abi!')],
      toldYou: [t('I said it, abi! Why don\'t you listen!', 'Dedim abi! Neden dinlemiyorsun!')],
      smug: [t('Told you, abi. Night knowledge.', 'Dedim sana abi. Gece bilgisi.')],
      sorry: [t('Ehh. That wasn\'t there yesterday.', 'Eee. Dün orada değildi o.')],
      drift: [
        t('One more, abi! One more!', 'Bir daha abi! Bir daha!'),
        t('Drift it! Drift it!', 'Kaydır abi kaydır!'),
        t('I\'m filming this! Again!', 'Çekiyorum abi! Bir daha yap!'),
      ],
      crash: [t('Haha! That was nothing, abi! Keep going!', 'Haha! Bir şey olmadı abi, devam!')],
      fast: [t('Now we\'re talking, abi!', 'İşte bu abi!')],
      slow: [t('Abi, my grandma drives faster.', 'Abi babaannem daha hızlı sürüyor.')],
      byeGood: [t('You\'re a legend, abi! Keep the change!', 'Efsanesin abi! Üstü kalsın!')],
      byeBad: [t('Abi... that was so boring. Like a bus.', 'Abi... çok sıkıcıydı. Otobüs gibi.')],
      cancel: [t('I\'m out, abi! I\'ll walk!', 'Ben iniyorum abi! Yürürüm!')],
      warn: [t('Abi, I said drift, not hit the wall.', 'Abi kay dedim, duvara gir demedim!')],
      angry: [t('Abi, I need to get into the club in one piece!', 'Abi yapma gözünü seveyim, mekâna sağlam gireyim bari!')],
      happy: [t("Abi, you know this job. I'd let you drive my Şahin.", "Abi sen bu işi biliyosun. Bizim Şahin'i veririm, al sen sür.")],
      chatter: [
        t('Abi, do you have an aux cable?', 'Abi aux kablon var mı?'),
        t('Hello, bro! On my way. Five minutes. Maybe twenty.', 'Alo kanka! Geliyorum. Beş dakika. Belki yirmi.'),
        t('Abi, is this a Şahin? Respect.', 'Abi bu Şahin mi? Saygılar.'),
      ],
    },
  },

  plaza: {
    name: PLAZA,
    short: 'Kerem',
    emoji: '💼',
    tagline: t('Same commute every day', 'Her gün aynı yoldan geçer'),
    color: 0x2f4a6d,
    speaker: speaker(PLAZA, 1.0, 1.4, 1),
    honesty: 0.6,
    callChance: 0.5,
    lines: {
      greet: [t('Hi, yes, hello. I have a meeting in four minutes.', 'Merhaba, evet. Dört dakikaya toplantım var.')],
      left: [t('Left. Quickly.', 'Sol. Hızlı.')],
      right: [t('Right, right, take the right.', 'Sağ, sağ, sağdan gir.')],
      straight: [t('Straight. Don\'t stop. Never stop.', 'Düz. Durma. Asla durma.')],
      shortcut: [t('I take it every day. Saves ninety seconds.', 'Her gün oradan geçiyorum. Doksan saniye kazandırıyor.')],
      wrong: [
        t('I think. My assistant usually does this part.', 'Sanırım. Bu kısmı genelde asistanım hallediyor.'),
        t('It was on a slide once. Q3, maybe.', 'Bir sunumda görmüştüm. Üçüncü çeyrek galiba.'),
      ],
      agree: [t('Fine. The app agrees. Synergy.', 'Tamam. Uygulama da aynı fikirde. Sinerji.')],
      toldYou: [t('That cost us forty seconds. It goes in the report.', 'Bu bize kırk saniye kaybettirdi. Rapora yazıyorum.')],
      smug: [t('See? Efficiency. You\'re welcome.', 'Gördün mü? Verimlilik. Rica ederim.')],
      sorry: [t('Okay. That road was deprecated. My bad.', 'Tamam. O yol kaldırılmış. Benim hatam.')],
      drift: [
        t('Please! My laptop is in the bag!', 'Lütfen! Çantada laptop var!'),
        t('I\'m on a call! Stop sliding!', 'Telefondayım! Kaymayı bırak!'),
      ],
      crash: [t('Great. Now my coffee is on my shirt.', 'Harika. Kahve gömleğime döküldü.')],
      fast: [],
      slow: [t('Faster, please. I have a meeting.', 'Daha hızlı lütfen. Toplantım var.')],
      byeGood: [t('On time. Five stars. Let\'s circle back.', 'Tam vaktinde. Beş yıldız. Sonra dönüş yaparım.')],
      byeBad: [t('I\'m late. I\'m writing an email about this.', 'Geç kaldım. Bununla ilgili mail atacağım.')],
      cancel: [t('Stop. I\'ll take a scooter.', 'Dur. Scooter\'a binerim.')],
      warn: [
        t('Slow down, my camera is on. The whole team is watching.', 'Hocam yavaş, kameram açık. Herkes izliyor.'),
        t('Take this as feedback: I am about to throw up.', 'Hocam bir feedback vereyim mi? Kusacağım.'),
      ],
      angry: [
        t('Right, I am revising the tip. Downwards.', 'Hocam bahşişi aşağı yönlü revize ettim, bilginiz olsun.'),
        t('This ride is in the meeting notes now. With your plate number.', 'Bu sürüşü toplantı notlarına yazdım hocam. Plakayı da ekledim.'),
      ],
      happy: [
        t('Wow. The coffee is still in the cup. That is a first.', 'Vay, kahvem dökülmedi. İlk defa oluyor bu.'),
        t("I'd hire a driver like you. As an intern.", 'Böyle şoförü işe alırım ben. Stajyer olarak tabii.'),
      ],
      chatter: [
        t('Yes, Hakan, I\'m in the car. Share your screen.', 'Evet Hakan, arabadayım. Ekranını paylaş.'),
        t('Can you mute the GPS? I\'m in a meeting.', 'Navigasyonu sessize alır mısın? Toplantıdayım.'),
        t('Do you do invoices? For the company?', 'Fatura kesiyor musunuz? Şirkete?'),
      ],
    },
  },

  tourist: {
    name: TOURIST,
    short: 'Steve',
    emoji: '📸',
    tagline: t('Guidebook from 1987', 'Rehber kitabı 1987 baskı'),
    color: 0xe3a33b,
    speaker: speaker(TOURIST, 1.1, 1.0, 1, 'en'),
    honesty: 0.2,
    callChance: 0.4,
    lines: {
      greet: [en('Merhaba! I learned one word. That was it.')],
      left: [en('Left! Sol? Sol!')],
      right: [en('Right! Sağ! Is that right?')],
      straight: [en('Straight! Düz! I love this word.')],
      shortcut: [en('I walked this street this morning. It works.')],
      wrong: [en('My guidebook says so. It is from 1987.'), en('I saw it on a postcard.')],
      agree: [en('Ha! The phone and I agree. We are friends now.')],
      toldYou: [en('I told you! I am basically a local now.')],
      smug: [en('Shortcut! I will put this in my blog!')],
      sorry: [en('Oh. The guidebook did not mention walls.')],
      drift: [en('Wow! For my Instagram! Again!'), en('Is this normal in Istanbul? I love it!')],
      crash: [en('Oof! Is that part of the tour?')],
      fast: [en('Whoa! Is there a speed limit here?')],
      slow: [],
      byeGood: [en('Teşekkürler! Five stars! Best tour ever!')],
      byeBad: [en('I will write a review. A long one.')],
      cancel: [en('I will walk! I have good shoes!')],
      warn: [en('Okay, my coffee is on my camera now.')],
      angry: [en('This was not in the brochure! None of this!')],
      happy: [en('So smooth! Are you sure you are from Istanbul?')],
      chatter: [
        en('Is this... the Bosphorus?'),
        en('How do you say "I am lost" in Turkish? Asking for me.'),
        en('Mom! I am in a real Turkish car! No, it is fine!'),
      ],
    },
  },

  grandpa: {
    name: GRANDPA,
    short: 'Nuri',
    emoji: '👴',
    tagline: t('Last drove in 1987', 'En son 1987\'de araba sürdü'),
    color: 0x5b4a36,
    speaker: speaker(GRANDPA, 0.6, 0.8, 2),
    honesty: 0.25,
    callChance: 0.45,
    ages: [60, 45, 30, 20, 9],
    lines: {
      greet: [t('Good day, young man. I know this city like my own pocket.', 'Hayırlı günler evladım. Bu şehri avucumun içi gibi bilirim.')],
      left: [t('Turn left here, my boy.', 'Buradan sola kır evladım.')],
      right: [t('To the right, my boy.', 'Sağa evladım, sağa.')],
      straight: [t('Straight on, my boy. No rush.', 'Dümdüz devam evladım. Acele yok.')],
      shortcut: [t('My barber is there. Fifty years. Shortest way.', 'Berberim orada. Elli yıldır. En kısa yol.')],
      wrong: [
        t('In 1987 this was the fastest way.', '1987\'de en kısa yol buydu.'),
        t('My map says so. My map is from 1987.', 'Haritam öyle diyor. Haritam 1987 basımı.'),
        t('The tram used to pass here. Before the war. Which war, I forget.', 'Eskiden tramvay geçerdi buradan. Savaştan önce. Hangi savaş, unuttum.'),
      ],
      agree: [t('That little box is right. Good little box.', 'Bu küçük kutu haklı. Aferin küçük kutu.')],
      toldYou: [t('I told you, my boy. Young people never listen.', 'Söyledim evladım. Gençler hiç dinlemez.')],
      smug: [t('Fifty years in this city, my boy. Fifty years.', 'Elli yıl bu şehirde evladım. Elli yıl.')],
      sorry: [t('Hm. This wall is new. Seventies, maybe.', 'Hmm. Bu duvar yeni. Yetmişlerden kalma herhalde.')],
      drift: [
        t('Ooh! My back just opened up, my boy! I feel sixty!', 'Ohh! Belim açıldı evladım! Altmış yaşıma döndüm!'),
        t("Throw the cane out the window! I'm forty-five!", 'At bastonu camdan! Kırk beş oldum ben!'),
        t('Again! I think my hair is growing back!', 'Bi daha çek şunu! Saçım çıkıyo galiba!'),
        t("I'm twenty, man! Take me to the dance, the girls are waiting!", 'Yirmi yaşındayım lan! Sür düğüne, kızlar bekliyo!'),
        t("Mum, I'm staying out till dark! We're playing football!", 'Anne, beş dakika daha ya! Maç bitmedi!'),
      ],
      crash: [t('Oh! My teeth! Where are my teeth?', 'Ah! Takma dişim! Dişim nerede?')],
      fast: [],
      slow: [],
      byeGood: [t('God bless you, my boy. Here, buy yourself a simit.', 'Allah razı olsun evladım. Al, kendine bir simit al.')],
      byeBad: [t('In 1987, couriers had manners.', '1987\'de kuryelerin terbiyesi vardı.')],
      cancel: [t('Stop here. I will take the tram.', 'Dur burada. Ben tramvaya binerim.')],
      warn: [t("Don't hit things, my boy! Sliding is free, crashing is not.", 'Kay evladım kay da, bi yere çarpma!')],
      angry: [t('Third time I pick my teeth up off the floor. Enough!', 'Dişimi üçüncü kez yerden topluyorum, yeter be!')],
      happy: [t('God bless you. Not even the ambulance was this comfortable.', 'Allah razı olsun evladım. Ambulans bile bu kadar rahat değildi.')],
      chatter: [
        t('In 1987 a simit was five kuruş. Five!', '1987\'de simit beş kuruştu. Beş!'),
        t('Did I tell you about my military service? No? Good. It was long.', 'Askerliğimi anlattım mı? Anlatmadım mı? İyi. Uzundu.'),
        t('This phone talks? In my day, maps did not talk back.', 'Bu telefon konuşuyor mu? Bizim zamanımızda haritalar laf sokmazdı.'),
      ],
    },
  },

  bride: {
    name: BRIDE,
    short: 'Selin',
    emoji: '👰',
    tagline: t('Was here for the rehearsal', 'Provaya buraya gelmişti'),
    color: 0xf2efe9,
    speaker: speaker(BRIDE, 1.6, 1.3, 1),
    honesty: 0.5,
    callChance: 0.5,
    lines: {
      greet: [t('Drive! Drive! The wedding started ten minutes ago!', 'Sür! Sür! Düğün on dakika önce başladı!')],
      left: [t('Left! Left! Hurry!', 'Sol! Sol! Çabuk!')],
      right: [t('Right! Right now!', 'Sağ! Hemen sağ!')],
      straight: [t('Straight! Don\'t stop for anything!', 'Düz! Hiçbir şey için durma!')],
      shortcut: [t('The wedding hall is that way, I did the rehearsal!', 'Düğün salonu o tarafta, provaya geldim!')],
      wrong: [
        t('My cousin said! Or the caterer! Someone said!', 'Kuzenim dedi! Ya da catering! Biri dedi!'),
        t('My mother went this way in 1987. To her wedding!', 'Annem 1987\'de buradan gitmiş. Kendi düğününe!'),
      ],
      agree: [t('Yes! Listen to the phone! Listen to everyone!', 'Evet! Telefonu dinle! Herkesi dinle!')],
      toldYou: [t('I SAID it! Why does nobody listen to the bride!', 'Ben DEDİM! Neden kimse gelini dinlemiyor!')],
      smug: [t('See! I know where my own wedding is!', 'Gördün mü! Kendi düğünümün yerini biliyorum!')],
      sorry: [t('Okay, that was wrong. Don\'t tell my mother.', 'Tamam, yanlıştı. Anneme söyleme.')],
      drift: [
        t('My dress! My hair! My everything!', 'Gelinliğim! Saçım! Her şeyim!'),
        t('If my makeup moves, you are dead!', 'Makyajım bozulursa seni öldürürüm!'),
      ],
      crash: [t('My veil! Where is my veil!', 'Duvağım! Duvağım nerede!')],
      fast: [t('Yes! Faster! But don\'t slide!', 'Evet! Hızlı! Ama kayma!')],
      slow: [t('Why are we slow? I\'m getting married!', 'Neden yavaşız? Evleniyorum ben!')],
      byeGood: [t('You saved my wedding! You\'re invited! Not really.', 'Düğünümü kurtardın! Davetlisin! Şaka şaka.')],
      byeBad: [t('My hair is ruined. This is in the wedding video now.', 'Saçım mahvoldu. Bu artık düğün videosunda.')],
      cancel: [t('Stop! I\'ll run there in heels!', 'Dur! Topuklularla koşarım!')],
      warn: [t('My bun moved! That took three hours, three!', 'Ay topuzum kaydı! Üç saatte yaptılar onu ya!')],
      angry: [t('I was going to pin a gold coin on you. Not anymore!', 'Çeyrek takacaktım sana, avucunu yala!')],
      happy: [t("My mascara didn't even run! Come, be my witness!", 'Rimelim bile akmadı ya! Gel nikâhta şahidim ol!')],
      chatter: [
        t('Mom? Yes, I\'m coming. No, the groom can wait.', 'Alo anne? Geliyorum. Yok, damat beklesin.'),
        t('Do I look okay? Don\'t answer. Drive.', 'İyi görünüyor muyum? Cevap verme. Sür.'),
        t('He\'d better be there. I swear.', 'Orada olsa iyi olur. Yemin ederim.'),
      ],
    },
  },

  student: {
    name: STUDENT,
    short: 'Deniz',
    emoji: '🎧',
    tagline: t('Walks home every night', 'Her gece yurda yürür'),
    color: 0x3f7f6a,
    speaker: speaker(STUDENT, 1.0, 0.85, 2),
    honesty: 0.45,
    callChance: 0.35,
    lines: {
      greet: [t('Hey. Can you go fast? I have an exam. In theory.', 'Selam. Hızlı gidebilir misin? Sınavım var. Teoride.')],
      left: [t('Uh... left. Left, yeah.', 'Şey... sol. Sol, evet.')],
      right: [t('Right. Go right.', 'Sağ. Sağa gir.')],
      straight: [t('Straight, bro.', 'Düz kanka.')],
      shortcut: [t('My dorm is that way. I walk it every night.', 'Yurt o tarafta. Her gece yürüyorum.')],
      wrong: [
        t('Google said so. Last year. Offline.', 'Google öyle dedi. Geçen sene. Çevrimdışı.'),
        t('I saw it in a meme. Memes don\'t lie.', 'Bir capste gördüm. Capsler yalan söylemez.'),
      ],
      agree: [t('Same as the phone. We\'re in sync.', 'Telefonla aynı. Senkronuz.')],
      toldYou: [t('Bro. I literally said it.', 'Kanka. Resmen söyledim.')],
      smug: [t('Ha. Student discount on time, too.', 'Ha. Zamandan da öğrenci indirimi.')],
      sorry: [t('Oops. My bad. Don\'t rate me.', 'Hay aksi. Benim hatam. Bana puan verme.')],
      drift: [t('Yo! That was sick! Again!', 'Oha! Çok iyiydi! Bir daha!'), t('Bro, I\'m posting this.', 'Kanka bunu paylaşıyorum.')],
      crash: [t('Ow. Okay. I\'m awake now.', 'Ay. Tamam. Uyandım şimdi.')],
      fast: [t('Okay, okay, we might make the exam!', 'Tamam tamam, sınava yetişebiliriz!')],
      slow: [],
      byeGood: [t('Thanks, bro. Sorry, I only have coins.', 'Sağ ol kanka. Kusura bakma, bozuk param var sadece.')],
      byeBad: [t('That was... a ride. I guess.', 'Bu... bir yolculuktu. Sanırım.')],
      cancel: [t('I\'ll take the bus. It\'s cheaper anyway.', 'Otobüse binerim. Zaten daha ucuz.')],
      warn: [t('Bro, my notes flew out the window. Slower.', 'Kanka yavaş ya, notlarım camdan uçtu.')],
      angry: [t("Bro, I'm going to an exam, not the ER!", 'Kanka sınava gidiyorum, hastaneye değil!')],
      happy: [t('Bro, I finished two chapters on the way. Keep driving like this.', 'Kanka yolda iki konu bitirdim, hep böyle sürsene.')],
      chatter: [
        t('Do you have a charger? I\'m at three percent.', 'Şarj aletin var mı? Yüzde üçteyim.'),
        t('Is your GPS sarcastic? Mine is too.', 'Senin navigasyon da mı laf sokuyor? Benimki de.'),
        t('Mom? Yes, I\'m studying. In a car. It\'s a study car.', 'Alo anne? Evet, ders çalışıyorum. Arabada. Çalışma arabası bu.'),
      ],
    },
  },

  sleeper: {
    name: SLEEPER,
    short: 'İsmail',
    emoji: '😴',
    tagline: t('Fresh off the night shift', 'Geceden çıktı, bırak uyusun'),
    color: 0x4c5f73,
    speaker: speaker(SLEEPER, 0.85, 0.9, 1),
    honesty: 0.5,
    callChance: 0, // asleep; with a dead phone he has to stay up and call every turn
    lines: {
      greet: [t("Abi, I've been on my feet for twelve hours. Poke me when we're there.", 'Abi on iki saattir ayaktayım ya. Gelince dürt beni.')],
      left: [t('Left, abi. Past the factory.', 'Sola abi, fabrikanın ordan.')],
      right: [t('Right... sorry, I drifted off. Right.', 'Sağa... Pardon ya, dalmışım. Sağa.')],
      straight: [t('Straight. My eyes are closed, but I can feel it.', 'Düz git abi. Gözüm kapalı ama biliyorum burayı.')],
      shortcut: [],
      wrong: [],
      agree: [],
      toldYou: [],
      smug: [],
      sorry: [],
      drift: [],
      crash: [
        t('Huh? Are we there?', 'Ha? Geldik mi?'),
        t('Stop the machine, boss! Oh... Are we there?', 'Usta, durdur makineyi! Haa... Geldik mi?'),
        t('What was that? Who hit who? Are we there?', 'Ne oldu ya? Kim vurdu? Geldik mi?'),
      ],
      fast: [],
      slow: [],
      byeGood: [t('First sleep in two months. Take this, you earned it.', 'İki aydır ilk defa uyudum be. Al abi, helal olsun.')],
      byeBad: [t("I'm home, but I'm wide awake now. Cheers.", 'Eve geldim, uykum kaçtı ya. Neyse, sağ ol abi.')],
      cancel: [t("I'll get out here. The bench is quieter.", 'Ben iniyorum abi. Şu bankta uyurum, daha rahat.')],
      warn: [t('Abi, even my cradle didn\'t rock this much.', 'Abi bu ne ya, beşik bu kadar sallanmıyo.')],
      angry: [t("You cut my sleep in half. I'm cutting the tip in half!", 'Uyandırdın ya beni, kesiyorum bahşişi!')],
      happy: [t("Zzz... Boss, I'm not coming in tomorrow... zzz...", 'Hırrr... Ustam yarın yokum ben... hırrr...')],
      chatter: [],
    },
  },
};

// Twist lines in both languages; the tourist gets the English one either way.
const TWIST_GREET: Record<'sarma' | 'phone_dead', L10n> = {
  sarma: t('I brought sarma. And I know a shortcut. *One.* Listen when I say it.', 'Sarma getirdim. Bir de kestirme biliyorum. *Bir tane.* Dediğimde dinle.'),
  phone_dead: t("Your phone died? Fine. I'll navigate. I was born here.", 'Telefonun mu kapandı? Dur ben söylerim, buralıyım ben.'),
};
const SARMA_CALL: L10n = t('This is it! The shortcut! Trust the sarma!', 'İşte bu! Kestirme bu! Sarmaya güven!');

// Kerem's online meeting hears YOLDAŞ: swearing when she is angry, sweet talk when she is not.
const BOSS: Speaker = { kind: 'customer', label: t('Hakan Bey (meeting)', 'Hakan Bey (toplantı)'), pitch: 0.9, rate: 1.05, voiceRank: 2, voiceKey: 'customer_m' };
const SWEET = /(^|[^\p{L}])(canım|aşkım|tatlım|hayatım|yakışıklı|dear|sweetie|handsome|honey|darling)(?!\p{L})/iu;
type Heard = 'swear' | 'sweet';
const MEETING_BOSS: Record<Heard, L10n[]> = {
  swear: [
    t('Kerem, was that aimed at me?', 'Kerem Bey, o küfür bana mıydı?'),
    t('How do we put that in the minutes, Kerem?', 'Kerem Bey, bunu tutanağa nasıl geçelim?'),
  ],
  sweet: [
    t('Kerem, who is that lady talking to you like that?', 'Kerem Bey, yanınızdaki hanım kim?'),
    t('Kerem, your wife is on this call too, you know.', 'Kerem Bey, eşiniz de toplantıda, haberiniz olsun.'),
  ],
};
const MEETING_KEREM: Record<Heard, L10n[]> = {
  swear: [
    t('Not you, Hakan Bey! It is the navigation, the navigation!', 'Size demiyor Hakan Bey! Navigasyon o ya!'),
    t('My mic was on. I apologise to all forty of you.', 'Mikrofonum açık kalmış arkadaşlar, çok özür dilerim.'),
  ],
  sweet: [
    t('That is for the driver, Hakan Bey! For the driver!', 'Bana demiyor Hakan Bey, şoföre diyor!'),
    t('I have never met this woman, Hakan Bey!', 'Hakan Bey yemin ederim tanımıyorum bu kadını!'),
  ],
};
// The night-shift worker sleeps: YOLDAŞ keeps her voice down (Voice.setWhisper) and says so.
const WHISPER_SLEEPS: L10n[] = [
  t("Shh, he's asleep. I'm whispering, lend me an ear.", 'Şşş, uyudu adam. Fısıldıyorum, iyi dinle.'),
  t("He's out cold. Touch the horn and I'll break your hand.", 'Adam sızdı. Kornaya basarsan kırarım o elini.'),
];
const WHISPER_WOKE: L10n[] = [
  t('Not yet, love, go back to sleep. Well done, courier, you woke him.', 'Gelmedik abicim, uyu sen. Uyandırdın adamı, aferin.'),
  t('That was a speed bump, abicim. Sleep, sleep.', 'Kasisti abicim, bi şey yok. Uyu sen.'),
];
const PHOTO: Record<'ask' | 'got' | 'missed', L10n[]> = {
  ask: [en('Stop, stop, stop! Photo! Dur! Lütfen!')],
  got: [en('Perfect! My mother will cry!')],
  missed: [en('It is okay. I will draw it from memory.')],
};

const WHY: Record<PatienceCause, L10n> = {
  drift: t('Drifting! Less patience', 'Drift! Sabrı azaldı'),
  hit: t('Crash! Less patience', 'Çarptın! Sabrı azaldı'),
  brake: t('Hard braking! Less patience', 'Sert fren! Sabrı azaldı'),
  near: t('Close call! Less patience', 'Kıl payı! Sabrı azaldı'),
};

const RETORTS: { text: L10n; mood: Mood; emoji: string }[] = [
  { text: t('Ignore the passenger. I am the navigator.', 'Yolcuyu dinleme. Navigasyon benim.'), mood: 'offended', emoji: '🙄📍' },
  { text: t('Passengers are not GPS certified.', 'Yolcuların GPS sertifikası yok.'), mood: 'annoyed', emoji: '🚫🛰️' },
  { text: t('I have satellites. They have opinions.', 'Bende uydu var. Onlarda fikir.'), mood: 'sarcastic', emoji: '🛰️🤷' },
  { text: t('Forget the passenger, listen to me.', 'Yolcuyu boş ver, beni dinle.'), mood: 'offended', emoji: '🙄📍' },
  { text: t("Who's the navigator? Me.", 'Navigasyon kim? Ben.'), mood: 'offended', emoji: '📍😤' },
  { text: t('What does the one in the back know about roads?', 'Arkadaki ne bilir yolu?'), mood: 'sarcastic', emoji: '🙄🪑' },
];
const SULKS: { text: L10n; mood: Mood; emoji: string }[] = [
  { text: t('Lucky guess.', 'Şans eseri.'), mood: 'passive_aggressive', emoji: '😒' },
  { text: t('Fine. Write it down. It will not happen again.', 'Peki. Not et. Bir daha olmayacak.'), mood: 'offended', emoji: '📝😤' },
  { text: t("It worked this time. We'll see next time.", 'Bu sefer tuttu. Bir dahakine görürüz.'), mood: 'passive_aggressive', emoji: '😒' },
  { text: t('Coincidence. Just coincidence.', 'Tesadüf. Tesadüf işte.'), mood: 'offended', emoji: '😤' },
  { text: t('The passenger was right. That happened too, today.', 'Yolcu haklı çıktı. Bugün de bu oldu.'), mood: 'sad', emoji: '😔' },
];

interface Ride {
  order: ActiveOrder;
  id: PassengerId;
  def: PassengerDef;
  taste: number; // patience.ts driftTaste
  shortcutLeft: boolean; // sarma: the one shortcut is still to come
  time: number; // s aboard
  crow: number; // m from the pickup to the door, as the crow flies
  halfway: boolean;
  atDoor: boolean;
  praised: boolean;
  minded: number; // RideFeel.n already answered
  stage: 0 | 1 | 2; // RideFeel.stage already voiced
  angryFor: number; // s toward the next lira
  driftAcc: number; // ₺ not yet applied
  sliding: boolean;
  slides: number;
  cheers: number;
  complaints: number;
  moments: number;
  chatted: boolean;
  calls: number;
  saidFast: boolean;
  saidSlow: boolean;
  leaving: boolean;
  note: PassengerView['note'];
  noteFor: number; // s it stays
  dozeIn: number; // s until the night-shift worker is asleep; 0 = asleep, Infinity = nobody sleeps here
  heard: Heard | null; // what Kerem's meeting just heard from YOLDAŞ
  heardFor: number;
  photo: 'no' | 'asked' | 'done';
  photoLeft: number; // s left to stop
  still: number; // s standing for it
}

interface Call {
  node: NodeId;
  entry: EdgeId;
  exit: EdgeId; // the passenger's exit; -1 = no call at this junction (roll failed or agreed)
  turn: Turn;
  good: boolean; // exit is (one of) the true best
  costs: Map<EdgeId, number>;
  bestCost: number;
  text: L10n | null; // spoken after YOLDAŞ's line
  spoken: boolean; // handed to the voice
  heard: boolean; // the voice actually played it: only a heard call can earn a tip
  reached: boolean; // the car has been inside the junction box
}

export function createPassengers(
  figure: PassengerFigure,
  graph: WorldGraph,
  voice: Voice,
  shift: Shift,
  rand: () => number = Math.random,
): PassengerDirector {
  const pickRand = <T>(a: T[]): T => a[Math.floor(rand() * a.length)];
  const incident = (e: EdgeId, n: NodeId) => graph.edges[e].a === n || graph.edges[e].b === n;

  let ride: Ride | null = null;
  let call: Call | null = null;
  let car: CarSample | null = null;
  let phase: GamePhase = 'title';
  let passengerMul = 1;
  let blamedFake: EdgeId | null = null; // fake street the passenger sent the car into (sorry on the crash)
  let nextTurn: NodeId | null = null; // the junction YOLDAŞ's current call is for
  let sub: Subtitle | null = null; // the subtitle last looked at
  let talkCd = 0;
  let callCd = 0;
  let cheerCd = 0;
  let complainCd = 0;
  let fastT = 0;
  let slowT = 0;
  let chatterT = CHATTER_MIN;
  let clock = 0;
  const spokenAt = new Map<L10n, number>(); // no line twice within LINE_COOLDOWN
  const lastOf = new Map<string, L10n>(); // and never the same pick twice in a row per pool
  const pub: PassengerView = { id: 'teyze', name: TEYZE, icon: '', aboard: false, mood: 1, asleep: false, note: null, wants: null, tipDelta: 0 };

  // A line from the pool not heard recently; null when every one is still fresh in the player's ears (critical lines
  // fall back to the least recent).
  function pickFresh(key: string, lines: L10n[], critical = false): L10n | null {
    const ok = lines.filter((l) => l !== lastOf.get(key) && clock - (spokenAt.get(l) ?? -Infinity) > LINE_COOLDOWN);
    let l: L10n | null = ok.length ? pickRand(ok) : null;
    if (!l && critical && lines.length) l = lines.reduce((a, b) => ((spokenAt.get(a) ?? -Infinity) <= (spokenAt.get(b) ?? -Infinity) ? a : b));
    if (!l) return null;
    spokenAt.set(l, clock);
    lastOf.set(key, l);
    return l;
  }

  const ownLang = (l: L10n): L10n => (ride?.def.speaker.lang === 'en' ? { en: l.en, tr: l.en } : l);

  function speak(key: LineKey, critical = false, ttl?: number): boolean {
    if (!ride) return false;
    const l = pickFresh(key, ride.def.lines[key], critical);
    if (!l) return false;
    voice.sayText(l, { speaker: ride.def.speaker, priority: 'react', critical, ttl });
    talkCd = TALK_GAP;
    return true;
  }

  function yoldas(key: string, pool: { text: L10n; mood: Mood; emoji: string }[]) {
    const l = pickFrom(key, pool, rand);
    voice.sayText(l.text, { mood: l.mood, emoji: l.emoji, priority: 'react' });
  }

  function whisper(r: Ride, key: string, pool: L10n[], emoji: string) {
    voice.sayText(pickFrom(key, pool, rand), { mood: 'helpful', emoji, priority: 'react', critical: true, ttl: 8, valid: () => ride === r });
    r.moments--;
  }

  // ₺, gains already × passengerMul. TIP_MAX holds either way and anger never empties the tip.
  function tip(delta: number) {
    if (!ride || delta === 0) return;
    const { order } = ride;
    const room = delta > 0 ? TIP_MAX * passengerMul - order.passengerTip : Math.min(TIP_MAX + order.passengerTip, order.tip - TIP_KEEP);
    const n = Math.min(Math.abs(delta), Math.floor(room));
    if (n > 0) shift.adjustTip(Math.sign(delta) * n);
  }
  const gain = (lira: number) => tip(Math.round(lira * passengerMul));

  function note(r: Ride, text: L10n, tone: 'bad' | 'info', seconds: number) {
    r.note = { text, tone };
    r.noteFor = seconds;
  }

  // The next seconds belong to YOLDAŞ: a character moment waits.
  function turnNear(cs: CarSample): boolean {
    if (nextTurn === null) return false;
    const nd = graph.nodes[nextTurn];
    return Math.hypot(cs.x - nd.x, cs.z - nd.z) < TURN_ETA * Math.max(cs.speed, 3);
  }

  const mayTalk = (r: Ride, cs: CarSample) => r.stage === 0 && r.moments > 0 && r.time > MOMENT_AFTER && talkCd <= 0 && !r.leaving && !turnNear(cs);

  // Same cost as the navigator: road length from node n through exit x to the place.
  function exitCost(n: NodeId, x: EdgeId, place: Place): number {
    const e = graph.edges[x];
    if (e.fake) return Infinity;
    if (place.edge === x) return (n === e.a ? place.t : 1 - place.t) * e.length;
    return e.length + graph.distToPlace(graph.other(x, n), place);
  }

  // Goes with right and wrong calls alike, only not equally often: a hint at best, never proof.
  function tailFor(def: PassengerDef, good: boolean): L10n | null {
    const [story, reason] = good ? TAIL_GOOD : TAIL_BAD;
    const x = rand();
    const key = x < story ? 'wrong' : x < reason ? 'shortcut' : null;
    return key && pickFresh(key, def.lines[key]);
  }

  function onCommand(c: NavCommand) {
    nextTurn = c.node >= 0 ? c.node : null;
    if (!ride || !aboard(ride) || ride.leaving || phase !== 'driving' || !car) return;
    if (c.node < 0 || c.said === 'arrive' || c.said === 'uturn') return;
    if (call && call.node === c.node) return; // one call per junction: a recalc re-issue keeps it
    call = null;
    const pos = graph.locate(car.x, car.z);
    if (pos.kind !== 'edge' || !incident(pos.edge, c.node)) return;
    const { def, order } = ride;
    const { dropoff, twist } = order.offer;
    const n = c.node;
    const entry = pos.edge;
    const none: Call = { node: n, entry, exit: -1, turn: 'straight', good: false, costs: new Map(), bestCost: 0, text: null, spoken: true, heard: false, reached: false };
    call = none;
    const exits = graph.nodes[n].edges.filter((x) => x !== entry);
    const phoneDead = twist === 'phone_dead';
    if (exits.length < 2) return;
    if (!phoneDead && (ride.calls >= CALLS_MAX || callCd > 0 || ride.photo === 'asked' || rand() >= def.callChance)) return;

    const costs = new Map<EdgeId, number>();
    let bestCost = Infinity;
    for (const x of exits) {
      const cost = exitCost(n, x, dropoff);
      costs.set(x, cost);
      bestCost = Math.min(bestCost, cost);
    }
    if (bestCost === Infinity) return;
    const best = exits.filter((x) => costs.get(x)! <= bestCost + TIE);
    const fakes = exits.filter((x) => graph.edges[x].fake);
    const detours = exits.filter((x) => !graph.edges[x].fake && costs.get(x)! > bestCost + TIE);

    const honesty = phoneDead ? PHONE_DEAD_HONESTY : twist === 'sarma' && ride.shortcutLeft ? SARMA_HONESTY : def.honesty;
    let exit: EdgeId;
    if (rand() < honesty) exit = pickRand(best);
    else if (fakes.length && (rand() < FAKE_LIE_SHARE || !detours.length)) exit = pickRand(fakes);
    else if (detours.length) exit = pickRand(detours);
    else exit = pickRand(best); // nowhere wrong to send you: an honest call after all
    const good = costs.get(exit)! <= bestCost + TIE;
    const turn = graph.turn(graph.other(entry, n), n, graph.other(exit, n));
    if (turn === 'uturn') return;

    // Swap-L/R updates never touch passengers: compare with what YOLDAŞ actually said (nothing, with a dead phone).
    if (turn === c.said && !phoneDead) {
      if (rand() < AGREE_LINE) speak('agree');
      return;
    }
    const lines = def.lines[turn];
    if (!lines.length) return;
    const dir = pickRand(lines);
    let tail: L10n | null;
    if (twist === 'sarma' && ride.shortcutLeft) {
      ride.shortcutLeft = false;
      tail = SARMA_CALL;
    } else tail = tailFor(def, good);
    const text = tail ? { en: `${dir.en} ${tail.en}`, tr: `${dir.tr} ${tail.tr}` } : dir;
    ride.calls++;
    callCd = CALL_GAP;
    call = { node: n, entry, exit, turn, good, costs, bestCost, text, spoken: false, heard: false, reached: false };
  }

  // After YOLDAŞ's own line, so the two never talk over each other and the nav line is never delayed.
  function speakCall(c: Call) {
    if (!ride || !c.text) return;
    c.spoken = true;
    voice.sayText(c.text, { speaker: ride.def.speaker, priority: 'react', onPlay: () => (c.heard = true), valid: () => call === c });
    talkCd = TALK_GAP;
    if (rand() < YOLDAS_RETORT) yoldas('pas_retort', RETORTS);
  }

  function resolve(c: Call, x: EdgeId) {
    call = null;
    if (c.exit < 0 || !c.heard) return; // a call the voice dropped never happened for the player
    const tookGood = (c.costs.get(x) ?? Infinity) <= c.bestCost + TIE;
    if (x === c.exit && c.good) {
      speak('smug', true);
      gain(RIGHT_TIP);
      if (rand() < YOLDAS_SULK) yoldas('pas_sulk', SULKS);
    } else if (x === c.exit) {
      if (graph.edges[x].fake) blamedFake = x;
      else speak('sorry');
    } else if (c.good && !tookGood) speak('toldYou', true);
  }

  function trackCall(c: Call, cs: CarSample) {
    if (!c.spoken) {
      const nd = graph.nodes[c.node];
      if (Math.hypot(cs.x - nd.x, cs.z - nd.z) < SPEAK_FALLBACK_DIST) speakCall(c);
    }
    const pos = graph.locate(cs.x, cs.z);
    if (pos.kind === 'off') return;
    if (pos.kind === 'node') {
      if (pos.node === c.node) c.reached = true;
      else call = null; // somewhere else entirely (placed/reset)
      return;
    }
    if (!incident(pos.edge, c.node)) {
      call = null;
      return;
    }
    const e = graph.edges[pos.edge];
    const fromNode = (c.node === e.a ? pos.t : 1 - pos.t) * e.length;
    // The entry street only counts as an exit (a U-turn) once the car has been in the junction.
    if (fromNode > EXIT_DIST && (pos.edge !== c.entry || c.reached)) resolve(c, pos.edge);
  }

  // What the ride did to their patience (game/patience.ts): one warning, one angry line, a few complaints in between.
  function answer(r: Ride, dt: number) {
    const f = r.order.ride!;
    const again = f.n !== r.minded;
    const worse = f.stage > r.stage;
    r.minded = f.n;
    r.stage = f.stage;
    if (worse) speak(f.stage === 1 ? 'warn' : 'angry', true);
    if (again) {
      const woken = f.cause === 'hit' && r.dozeIn === 0;
      note(r, WHY[f.cause!], 'bad', NOTE_TIME);
      if (f.cause === 'hit' && r.dozeIn < DOZE_AGAIN) r.dozeIn = DOZE_AGAIN;
      if (woken && !worse) speak('crash', true);
      else if (!worse && f.stage < 2 && r.complaints < COMPLAINTS && complainCd <= 0 && (f.cause === 'hit' || f.cause === 'drift')) {
        if (speak(f.cause === 'hit' ? 'crash' : 'drift', false, f.cause === 'hit' ? CRASH_TTL : undefined)) {
          r.complaints++;
          complainCd = COMPLAINT_GAP;
        }
      }
      if (woken && !worse && r.moments > 0) whisper(r, 'pas_woke', WHISPER_WOKE, '🤫');
    }
    if (f.stage < 2) {
      r.angryFor = 0;
      return;
    }
    if (worse || again) tip(worse ? -ANGRY_TIP : -ANGRY_AGAIN);
    if (f.calm < ANGRY_EVERY) r.angryFor += dt; // driving calmly stops the leak at once
    if (r.angryFor >= ANGRY_EVERY) {
      r.angryFor = 0;
      tip(-1);
    }
  }

  // Drift lovers: every slide pays while it lasts, and they say so. Nuri Dede drops a decade or two each time.
  function cheer(r: Ride, dt: number) {
    const sliding = r.taste > 0 && r.order.ride!.slide > 0.4;
    if (sliding) {
      r.driftAcc += r.taste * DRIFT_TIP_RATE * passengerMul * dt;
      const whole = Math.trunc(r.driftAcc);
      if (whole > 0) tip(whole);
      r.driftAcc -= whole;
      if (!r.sliding && cheerCd <= 0) {
        const { ages, lines } = r.def;
        if (ages) {
          const i = r.slides++;
          if (i < ages.length) {
            note(r, { en: `Feels ${ages[i]} years old`, tr: `${ages[i]} yaşında hissediyor` }, 'info', AGE_TIME);
            voice.sayText(lines.drift[i], { speaker: r.def.speaker, priority: 'react', ttl: 5, valid: () => ride === r });
            talkCd = TALK_GAP;
            cheerCd = CHEER_GAP;
          }
        } else if (r.cheers < CHEERS && speak('drift')) {
          r.cheers++;
          cheerCd = CHEER_GAP;
        }
      }
    }
    r.sliding = sliding;
  }

  // The tip a good mood is worth: halfway and at the door, so there is nothing to farm.
  function good(r: Ride, cs: CarSample) {
    const { dropoff } = r.order.offer;
    const left = Math.hypot(cs.x - dropoff.x, cs.z - dropoff.z);
    const happy = r.order.packageHealth >= HAPPY_AT;
    if (!r.halfway && left < r.crow / 2) {
      r.halfway = true;
      if (happy) gain(HAPPY_TIP);
    }
    if (r.halfway && happy && !r.atDoor && !r.praised && mayTalk(r, cs) && speak('happy')) {
      r.praised = true;
      r.moments--;
    }
    if (!r.atDoor && left < 30 && cs.speed < 8) {
      r.atDoor = true;
      if (happy) gain(DOOR_TIP);
    }
  }

  function smallTalk(r: Ride, dt: number, cs: CarSample) {
    const kmh = cs.speed * 3.6;
    fastT = kmh > FAST_KMH ? fastT + dt : 0;
    slowT = kmh < SLOW_KMH && r.photo !== 'asked' ? slowT + dt : 0;
    if (talkCd <= 0 && r.stage === 0) {
      if (fastT > FAST_HOLD && !r.saidFast) r.saidFast = speak('fast');
      else if (slowT > SLOW_HOLD && !r.saidSlow) r.saidSlow = speak('slow');
    }
    chatterT -= dt;
    // Kerem's meeting and Steve's photo come first; a ride keeps one moment for a happy word.
    if (chatterT > 0 || r.chatted || r.moments < MOMENTS || !mayTalk(r, cs)) return;
    r.chatted = true;
    const l = pickFresh('chatter', r.def.lines.chatter);
    if (!l) return;
    r.moments--;
    talkCd = TALK_GAP;
    voice.sayText(l, { speaker: r.def.speaker, priority: 'react', valid: () => ride === r });
  }

  // Kerem's boss and thirty-nine colleagues hear whatever YOLDAŞ just said.
  function meeting(r: Ride, dt: number, cs: CarSample) {
    const now = voice.current();
    if (now !== sub) {
      sub = now;
      if (now && !now.speaker) {
        const heard: Heard | null = hasSwear(now.text) || now.text.includes('•') ? 'swear' : SWEET.test(now.text) ? 'sweet' : null;
        if (heard) [r.heard, r.heardFor] = [heard, 8];
      }
    }
    if (!r.heard || r.chatted) return;
    r.heardFor -= dt;
    if (r.heardFor <= 0) r.heard = null;
    else if (mayTalk(r, cs)) {
      const kind = r.heard;
      r.moments--;
      r.chatted = true;
      r.heard = null;
      const valid = () => ride === r;
      const reply = () => voice.sayText(pickFrom(`kerem_${kind}`, MEETING_KEREM[kind], rand), { speaker: r.def.speaker, priority: 'react', ttl: 8, valid });
      voice.sayText(pickFrom(`boss_${kind}`, MEETING_BOSS[kind], rand), { speaker: BOSS, priority: 'react', ttl: 5, valid, onPlay: reply });
    }
  }

  // Steve sees a landmark: stop for a moment and he pays for the photo. Driving on costs nothing.
  function photoStop(r: Ride, dt: number, cs: CarSample) {
    const say = (key: keyof typeof PHOTO, critical = false) =>
      voice.sayText(PHOTO[key][0], { speaker: r.def.speaker, priority: 'react', critical, ttl: 3, valid: () => ride === r });
    if (r.photo === 'no') {
      const { dropoff } = r.order.offer;
      if (!mayTalk(r, cs) || Math.hypot(cs.x - dropoff.x, cs.z - dropoff.z) < PHOTO_CLEAR) return;
      if (!landmarks().some((l) => Math.hypot(cs.x - l.x, cs.z - l.z) < l.r + PHOTO_REACH)) return;
      r.photo = 'asked';
      r.photoLeft = PHOTO_WAIT;
      r.moments--;
      call = null;
      say('ask', true);
    } else if (r.photo === 'asked') {
      r.photoLeft -= dt;
      r.still = cs.speed < PHOTO_SPEED ? r.still + dt : 0;
      if (r.still >= PHOTO_STILL) {
        r.photo = 'done';
        r.order.packageHealth = Math.min(100, r.order.packageHealth + PHOTO_CALMS);
        gain(PHOTO_TIP);
        say('got', true);
      } else if (r.photoLeft <= 0 && r.still === 0) {
        r.photo = 'done';
        say('missed');
      }
    }
  }

  function doze(r: Ride, dt: number) {
    if (r.dozeIn === 0 || r.dozeIn === Infinity || r.leaving) return;
    r.dozeIn = Math.max(0, r.dozeIn - dt);
    if (r.dozeIn > 0) return voice.setWhisper(false);
    voice.setWhisper(true);
    if (r.chatted) return;
    r.chatted = true;
    whisper(r, 'pas_sleeps', WHISPER_SLEEPS, '🤫');
  }

  function showFigure(p: Place, color: number, who: PassengerId) {
    const at = graph.sample(p.edge, p.t);
    // Outward (toward the curb the zone is next to): p.side × the left of a→b, (dirZ, -dirX).
    const ox = p.side * at.dirZ;
    const oz = -p.side * at.dirX;
    figure.show(p.x + ox * FIGURE_OUT, p.y + graph.map.curbH, p.z + oz * FIGURE_OUT, Math.atan2(-ox, -oz), color, who);
  }

  const aboard = (r: Ride) => r.order.phase === 'toDropoff';

  function board(order: ActiveOrder, id: PassengerId): Ride {
    const { pickup, dropoff, twist } = order.offer;
    return {
      order, id, def: PASSENGERS[id], taste: driftTaste(id), shortcutLeft: true, time: 0,
      crow: Math.hypot(pickup.x - dropoff.x, pickup.z - dropoff.z), halfway: false, atDoor: false, praised: false,
      minded: 0, stage: 0, angryFor: 0, driftAcc: 0, sliding: false, slides: 0, cheers: 0, complaints: 0,
      moments: MOMENTS, chatted: false, calls: 0, saidFast: false, saidSlow: false, leaving: false, note: null, noteFor: 0,
      dozeIn: id === 'sleeper' && twist !== 'phone_dead' ? DOZE_OFF : Infinity,
      heard: null, heardFor: 0, photo: 'no', photoLeft: 0, still: 0,
    };
  }

  function reset() {
    if (ride) voice.setWhisper(false);
    ride = null;
    call = null;
    blamedFake = null;
    talkCd = callCd = cheerCd = complainCd = fastT = slowT = 0;
    chatterT = CHATTER_MIN;
    figure.hide();
  }

  return {
    update(dt, cs, state: ShiftState) {
      car = cs;
      phase = state.phase;
      passengerMul = state.mods.passengerMul;
      const order = state.order;
      const pid = order?.offer.item.passenger;
      if (!order || !pid) {
        if (ride) reset();
        return;
      }
      if (ride?.order !== order) {
        reset();
        ride = board(order, pid);
      }
      const r = ride;
      if (aboard(r)) figure.hide();
      else showFigure(order.offer.pickup, r.def.color, r.id);
      figure.update(dt, cs);
      if (phase !== 'driving' || state.cutscene) return;
      clock += dt;
      talkCd -= dt;
      callCd -= dt;
      cheerCd -= dt;
      complainCd -= dt;
      if (!aboard(r) || !order.ride) return;
      r.time += dt;
      if (r.note && (r.noteFor -= dt) <= 0) r.note = null;
      if (order.leaving !== undefined && !r.leaving) {
        r.leaving = true;
        call = null;
        speak('cancel', true);
      }
      if (r.leaving) return;
      if (call) trackCall(call, cs);
      answer(r, dt);
      cheer(r, dt);
      good(r, cs);
      doze(r, dt);
      if (r.id === 'plaza') meeting(r, dt, cs);
      else if (r.id === 'tourist') photoStop(r, dt, cs);
      if (r.dozeIn > 0) smallTalk(r, dt, cs);
    },

    onNavEvent(e: NavEvent) {
      if (e.type === 'command') onCommand(e.command);
      else if (e.type === 'told') {
        if (call && !call.spoken && call.node === e.command.node) speakCall(call);
      } else if (e.type === 'fakeRoadHit' && e.edge === blamedFake) {
        blamedFake = null;
        speak('sorry');
      }
    },

    onShiftEvent(e: ShiftEvent) {
      if (!ride) return;
      if (e.type === 'pickedUp') {
        chatterT = CHATTER_MIN + rand() * CHATTER_RANGE;
        const twist = ride.order.offer.twist;
        if (twist === 'sarma' || twist === 'phone_dead') {
          voice.sayText(ownLang(TWIST_GREET[twist]), { speaker: ride.def.speaker, priority: 'react', critical: true });
          talkCd = TALK_GAP;
        } else speak('greet', true);
      } else if (e.type === 'delivered' && e.result.offer.item.passenger) {
        voice.setWhisper(false);
        call = null;
        const pleased = e.result.stars >= 3 && ride.stage < 2;
        if (e.result.offer.mission && e.result.stars >= 3) return; // a job's rider says the job's own line (missions/director.ts)
        speak(pleased ? 'byeGood' : 'byeBad', true);
      } else if (e.type === 'cancelled' && aboard(ride)) {
        voice.setWhisper(false);
        call = null;
        // After a cancel that cost the shift, the continue prompt has already spoken: don't talk over it.
        if (!e.fled && shift.state.phase === 'driving') speak('cancel', true);
      }
    },

    view() {
      if (!ride) return null;
      pub.id = ride.id;
      pub.name = ride.def.name;
      pub.icon = ride.order.offer.item.icon;
      pub.aboard = aboard(ride);
      pub.mood = Math.max(ride.order.packageHealth, ride.leaving ? 0 : SULK) / 100;
      pub.asleep = ride.dozeIn === 0;
      pub.note = ride.note;
      pub.wants = ride.photo === 'asked' ? 'photo' : call && call.exit >= 0 && call.heard ? call.turn : null;
      pub.tipDelta = ride.order.passengerTip;
      return pub;
    },

    reset,
  };
}
