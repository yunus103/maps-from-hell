import type { ActiveOrder, L10n, OrderOffer, PassengerId, ShopTag } from '../types';
import type { CutsceneBeat, CutsceneDef } from './contract';
import { pickFrom } from '../lineBag';
import { readJSON, writeJSON } from '../../storage';
import { anchorById, anchorOfPlace } from '../../world/tiles/anchors';
import { districtAt, type DistrictKey } from '../../world/districtMap';

// Short cutscenes not tied to a regular: street moments at a door or a shop front, landmark moments when an order's
// address is near a cutscene spot, the two FTUE scenes and the first career order's scene. Every shift wants two scenes
// at least, stories included, and three as a rule: the longer it has gone without, the surer the next moment. A persistent
// least-recently-seen pick: a moment comes back only when none that is new fits, and only if the shift would be short of one.

const KEY = 'mfh.moments.v1';
const FIRST_CHANCE = 0.75; // on the shift's first order; none by the second: certain
const SECOND_CHANCE = 0.65; // with one scene played...
const SECOND_BY = 0.3; // ...and certain from this clock01 on
const THIRD_CHANCE = 0.4;
const MOMENT_MAX = 3; // scenes of any kind after which only stories go on
const GAP = 75; // s of driving between a scene and the next moment
const LANDMARK_NEAR = 90; // m from the order's pickup or dropoff to the spot's anchor
const WATERSIDE_NEAR = 160; // the piers and the bridge have the sea on one side, so one or two addresses within 90 m
const WATERSIDE = ['A_cut_iskele', 'A_cut_kopru', 'A_cut_karakoy_iskele'];
const RECENT = 12; // moments seen since, before one may repeat

const l = (tr: string, en: string): L10n => ({ tr, en });
const beat = (speaker: string, label: L10n, line: L10n, role?: string, act?: string): CutsceneBeat =>
  ({ speaker, label, line, ...(role ? { role } : {}), ...(act ? { act } : {}) });
const YOLDAS = l('YOLDAŞ', 'YOLDAŞ');

const ESNAF = l('Esnaf', 'Shopkeeper');
const ESNAF2 = l('Karşı esnaf', 'Shopkeeper opposite');
const NEXT_DOOR = l('Yan esnaf', 'Shop next door');
const CIRAK = l('Çırak', 'Apprentice');
const USTA = l('Usta', 'Usta');
const MUHTAR = l('Muhtar', 'Headman');
const AMCA = l('Amca', 'Old man');
const AMCA2 = l('Öbür amca', 'Other old man');
const TEYZE = l('Teyze', 'Auntie');
const KOMSU = l('Komşu teyze', 'Neighbour');
const KOMSU_KADIN = l('Komşu kadın', 'Neighbour');
const MUSTERI = l('Müşteri', 'Customer');
const GENC = l('Genç', 'Young man');
const GENC2 = l('Öbür genç', 'Other young man');
const EVARK = l('Ev arkadaşı', 'Flatmate');
const KIZ = l('Kız', 'Girl');
const ERKEK = l('Erkek', 'Boyfriend');
const KADIN = l('Kadın', 'Wife');
const ADAM = l('Adam', 'Husband');
const PLAZA = l('Plazacı', 'Office guy');
const SIMITCI = l('Simitçi', 'Simit seller');
const BALIKCI = l('Balıkçı', 'Fishmonger');
const OLTACI = l('Oltacı', 'Angler');
const OLTACI2 = l('Öbür oltacı', 'Other angler');
const TARAFTAR = l('Taraftar', 'Fan');
const TARAFTAR2 = l('Öbür taraftar', 'Other fan');
const BARISTA = l('Barista', 'Barista');

interface Moment {
  id: string;
  at: 'pickup' | 'arrival'; // a landmark's plays at either end
  scene: Omit<CutsceneDef, 'id'>;
  near?: string; // landmark: the order's pickup or dropoff is near this cutscene anchor
  district?: DistrictKey; // only at a place in this district
  balcony?: boolean; // needs a dropoff door with a balcony
  shops?: ShopTag[]; // only at one of these
  newcomer?: boolean; // it takes the courier for a new one
  ride?: 'only' | 'too'; // as a passenger gets in, at their door; 'too': a landmark's, nobody in it talks to the courier
}

// ---------- FTUE + the first career order ----------
const FTUE: Record<'pickup' | 'arrival', Omit<CutsceneDef, 'id'>> = {
  pickup: {
    template: 'shopfront', cast: { shopkeeper: 'esnaf', cirak: 'genc_m' },
    beats: [
      beat('abi', USTA, l(
        'Oğlum soğanı ince doğra demedim mi lan! Eşek kadar adam oldun, hâlâ soğan doğramayı bilmiyorsun!',
        "Didn't I tell you to slice the onions thin, you idiot! Grown man like you and you still can't chop an onion!",
      ), 'shopkeeper', 'angry'),
      beat('student', CIRAK, l('Usta, kurye geldi.', "Boss, the courier's here."), 'cirak'),
      beat('abi', USTA, l(
        'Hoş geldin aslanım! Al şu dürümü, Muhtarlık bekliyor. O telefona da pek güvenme.',
        "Welcome, my lion! Take this dürüm, the headman's office is waiting. And don't trust that phone too much.",
      ), 'shopkeeper'),
      beat('yoldas', YOLDAS, l('Duydum onu, usta. Duydum.', 'I heard that, usta. I heard.')),
    ],
  },
  arrival: {
    template: 'door', cast: { customer: 'amca' },
    beats: [
      beat('grandpa', MUHTAR, l('Dürüm mü? Ben çay söylemiştim be evladım.', 'A dürüm? I ordered tea, son.'), 'customer'),
      beat('grandpa', MUHTAR, l('Neyse, ver bakalım. Hoş geldin mahalleye.', 'Never mind, hand it over. Welcome to the neighbourhood.'), 'customer'),
    ],
  },
};

const FIRST_DAY: Moment = {
  id: 'ilk_gun', at: 'pickup',
  scene: {
    template: 'shopfront', cast: { shopkeeper: 'esnaf', komsu_esnaf: 'esnaf' },
    beats: [
      beat('customer_m', NEXT_DOOR, l('Lan Hayri, tabureleri yine benim dükkânın önüne dizmişsin!', "Oi, Hayri, you've lined your stools up in front of my shop again!"), 'komsu_esnaf', 'angry'),
      beat('abi', ESNAF, l('Kaldırım senin babanın malı mı? Siktir git işine bak!', 'Does your dad own the pavement? Piss off and mind your own business!'), 'shopkeeper', 'angry'),
      beat('abi', ESNAF, l('Hoş geldin kardeşim, paketin hazır. Kusura bakma, mahalle böyle.', "Welcome, brother, your package is ready. Sorry about that, that's the neighbourhood."), 'shopkeeper'),
      beat('yoldas', YOLDAS, l('İlk gün, ilk kavga. Güzel başladık.', 'First day, first fight. Off to a great start.')),
    ],
  },
};

// ---------- A passenger gets out (game/patience.ts) ----------
// On the pavement beside the car, wherever it stands: 'spot' without an anchor. Who may leave: patience.ts TEMPER.
const AYSE = l('Ayşe Teyze', 'Auntie Ayşe');
const KEREM = l('Plazacı Kerem', 'Office Guy Kerem');
const RIDER_OUT: Partial<Record<PassengerId, Omit<CutsceneDef, 'id'>[]>> = {
  teyze: [
    {
      template: 'spot', cast: { rider: 'teyze' },
      beats: [
        beat('teyze', AYSE, l('Al şunu, buraya kadarının parası. Ehliyeti nerden aldın sen, bakkaldan mı?', 'Here, that covers it up to here. Did you get your licence at the corner shop?'), 'rider', 'angry'),
        beat('yoldas', YOLDAS, l('Yumurtaları da aldı gitti. Menemen yalan oldu.', 'She took the eggs too. There goes the menemen.')),
      ],
    },
    {
      template: 'spot', cast: { rider: 'teyze' },
      beats: [
        beat('teyze', AYSE, l('Dizlerim ağrıyor ama yürürüm, senin arabana binmekten iyidir!', "My knees ache, but I'll walk! They're in better shape than your car!"), 'rider', 'angry'),
        beat('yoldas', YOLDAS, l('Bu seni bütün apartmana anlatır, haberin olsun.', "The whole building will hear about you, just so you know.")),
      ],
    },
  ],
  plaza: [
    {
      template: 'spot', cast: { rider: 'business' },
      beats: [
        beat('plaza', KEREM, l('Hakan Bey, gecikeceğim biraz. Yok, trafik değil. Şoför.', "Hakan Bey, I'm running late. No, not the traffic. The driver."), 'rider', 'phone'),
        beat('yoldas', YOLDAS, l('Gitti plazacı. Toplantı da yeni ısınmıştı ya.', 'There goes the office guy. And the meeting was just getting good.')),
      ],
    },
    {
      template: 'spot', cast: { rider: 'business' },
      beats: [
        beat('plaza', KEREM, l('Buraya kadarını ödedim. Fiş alayım bir zahmet.', "I've paid up to here. And I'll be needing a receipt."), 'rider', 'angry'),
        beat('yoldas', YOLDAS, l('İndi, hâlâ fiş derdinde. Bas gidelim.', "He's out of the car and still on about the receipt. Step on it.")),
      ],
    },
  ],
};

export function riderOutScene(id: PassengerId): CutsceneDef | null {
  const list = RIDER_OUT[id];
  return list ? { id: `iniyor_${id}`, ...pickFrom(`rider_out_${id}`, list) } : null;
}

// ---------- The pool ----------
const MOMENTS: Moment[] = [
  // doors, on arrival
  {
    id: 'kapi_hanim', at: 'arrival',
    scene: {
      template: 'door', cast: { customer: 'amca', hanim: 'teyze' },
      beats: [
        beat('grandpa', AMCA, l('Ben bir şey sipariş etmedim. Hanım! Sen mi verdin?', "I didn't order anything. Dear! Did you order this?"), 'customer'),
        beat('teyze', TEYZE, l('Verdim verdim. Ver bakalım evladım, bu adam bir şey bilmez.', "I did, I did. Give it here, dear, this man knows nothing."), 'hanim'),
      ],
    },
  },
  {
    id: 'kapi_bozuk', at: 'arrival',
    scene: {
      template: 'door', cast: { customer: 'business' },
      beats: [
        beat('customer_m', MUSTERI, l('Bozuk yok, iki yüzlük var. Üstü var mı sende?', "I've no change, just a two-hundred. Got change?"), 'customer'),
        beat('yoldas', YOLDAS, l('Uygulamadan ödendi zaten.', 'It was already paid in the app.')),
        beat('customer_m', MUSTERI, l('Haa, öyle mi? İyi, bozdurmaktan kurtardın beni.', "Oh, was it? Great, you've saved me breaking a note."), 'customer'),
      ],
    },
  },
  {
    id: 'kapi_corap', at: 'arrival',
    scene: {
      template: 'door', cast: { customer: 'genc_m' },
      beats: [
        beat('student', GENC, l('Abi bir saniye, terliği bulamadım, çorapla çıktım.', "One sec, mate, couldn't find my slippers, came out in my socks."), 'customer'),
        beat('customer_m', EVARK, l('Oğlum kapıyı kapat, ısı kaçıyor!', "Shut the door, the heat's getting out!"), 'off'),
      ],
    },
  },
  {
    id: 'kapi_ayakkabi', at: 'arrival',
    scene: {
      template: 'door', cast: { customer: 'teyze' },
      beats: [
        beat('teyze', TEYZE, l('Gir evladım, içeri gir… Ayakkabıları çıkar ama.', 'Come in, dear, come on in… Shoes off, though.'), 'customer'),
        beat('yoldas', YOLDAS, l('Girmiyoruz teyzeciğim, teslimat kapıda.', "We're not coming in, auntie, delivery is at the door."),),
        beat('teyze', TEYZE, l('Peki, bir bardak su olsun bari?', 'All right, a glass of water at least?'), 'customer'),
      ],
    },
  },
  {
    id: 'kapi_komsu', at: 'arrival',
    scene: {
      template: 'door', cast: { komsu: 'teyze', customer: 'genc_f' },
      beats: [
        beat('teyze', KOMSU, l('Karşı daireye mi o? Ver bana, ben veririm.', "Is that for the flat opposite? Give it to me, I'll pass it on."), 'komsu'),
        beat('customer_f', MUSTERI, l('Sevim Hanım, yine mi? Geçen ay kargomu açmıştınız!', 'Mrs Sevim, again? Last month you opened my parcel!'), 'customer', 'angry'),
        beat('teyze', KOMSU, l('Açmadım, baktım sadece.', "I didn't open it, I just looked."), 'komsu'),
      ],
    },
  },
  {
    id: 'kapi_kat', at: 'arrival', balcony: true,
    scene: {
      template: 'balcony', cast: { customer: 'teyze' },
      beats: [
        beat('teyze', TEYZE, l('Asansör yok, sen çık evladım. Beşinci kat. Gençsin!', "There's no lift, you come up, dear. Fifth floor. You're young!"), 'customer'),
        beat('yoldas', YOLDAS, l('Merdiven benim işim değil.', "Stairs aren't my department.")),
        beat('teyze', TEYZE, l('Tamam tamam, sepeti salıyorum.', "All right, all right, I'm lowering the basket."), 'customer'),
      ],
    },
  },
  {
    id: 'kapi_park', at: 'arrival',
    scene: {
      template: 'door', cast: { customer: 'amca' },
      beats: [
        beat('grandpa', AMCA, l('Lan kardeşim, kapının önüne park edilir mi? Çek şu siktiğimin arabasını!', "Oi, mate, you don't park in front of a door! Move your fucking car!"), 'customer', 'angry'),
        beat('yoldas', YOLDAS, l('İki dakika amca, teslimat.', 'Two minutes, uncle, delivery.')),
        beat('grandpa', AMCA, l('Senin iki dakikan bir saat sürüyor! Çek dedim!', 'Your two minutes take an hour! I said move it!'), 'customer', 'angry'),
      ],
    },
  },
  {
    id: 'kapi_cift', at: 'arrival',
    scene: {
      template: 'door', cast: { kadin: 'teyze', adam: 'amca' },
      beats: [
        beat('teyze', KADIN, l('Yine mi dışarıdan yemek? Evde dolma var!', "Takeaway again? There's dolma at home!"), 'kadin', 'angry'),
        beat('customer_m', ADAM, l('Senin dolmanı kedi bile yemiyor be kadın!', "Even the cat won't eat your dolma, woman!"), 'adam'),
        beat('teyze', KADIN, l('Ne dedin sen, it herif? Gel buraya!', 'What did you say, you dog? Come here!'), 'kadin', 'angry'),
        beat('yoldas', YOLDAS, l('Paketi bırak, hemen kaç.', 'Drop the package and run.')),
      ],
    },
  },
  {
    id: 'galata_yokus', at: 'arrival', district: 'karakoy',
    scene: {
      template: 'door', cast: { customer: 'teyze' },
      beats: [
        beat('teyze', TEYZE, l('Bu yokuşu arabayla mı çıktın? El freni nasıl dayandı?', 'You drove up this hill? How did the handbrake hold?'), 'customer'),
        beat('yoldas', YOLDAS, l('Dayanmadı. Bir şey demedik, sen de deme.', "It didn't. We kept quiet, you do the same.")),
      ],
    },
  },
  // shop fronts, at the pickup
  {
    id: 'dukkan_otuz', at: 'pickup', newcomer: true,
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'esnaf' },
      beats: [
        beat('abi', ESNAF, l('Yeni misin sen? Belli, araba daha tertemiz.', "You're new, aren't you? It shows, the car's still spotless."), 'shopkeeper'),
        beat('abi', ESNAF, l('Ben otuz senedir bu sokaktayım, hâlâ kayboluyorum. Kolay gelsin.', "I've been on this street thirty years and I still get lost. Take it easy."), 'shopkeeper'),
        beat('yoldas', YOLDAS, l(
          'Duydun mu? Adam otuz senede öğrenememiş. Bana güveneceksin, başka çaren yok.',
          "Hear that? Thirty years and he still hasn't learnt it. You'll have to trust me, there's no other way.",
        )),
      ],
    },
  },
  {
    id: 'dukkan_cay', at: 'pickup',
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'esnaf', cirak: 'genc_m' },
      beats: [
        beat('abi', ESNAF, l('Bekle, hazırlanıyor. Bir çay iç, otur şöyle.', "Hang on, it's being made. Have a tea, sit down there."), 'shopkeeper'),
        beat('student', CIRAK, l('Usta, kurye acele ediyormuş.', "Boss, the courier's in a hurry."), 'cirak'),
        beat('abi', ESNAF, l('Acele işe şeytan karışır. Al, hazır, hadi.', "Haste is the devil's work. Here, it's ready, off you go."), 'shopkeeper'),
      ],
    },
  },
  {
    id: 'dukkan_mac', at: 'pickup',
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'esnaf', esnaf2: 'esnaf' },
      beats: [
        beat('abi', ESNAF, l('Dün maçı izledin mi? Hakemin amına koyayım, bizi yaktı.', 'Did you watch the match yesterday? Fuck that ref, he killed us.'), 'shopkeeper', 'angry'),
        beat('customer_m', ESNAF2, l('Hakem değil, sizin defans yaktı.', 'Not the ref, your defence killed you.'), 'esnaf2'),
        beat('abi', ESNAF, l('Kurye, sen söyle, kim haklı?', "Courier, you tell us, who's right?"), 'shopkeeper'),
        beat('yoldas', YOLDAS, l('Hiç bulaşma. Paketi al, kaç.', 'Stay out of it. Grab the package and go.')),
      ],
    },
  },
  {
    id: 'dukkan_veresiye', at: 'pickup',
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'esnaf', amca: 'amca' },
      beats: [
        beat('grandpa', AMCA, l('Bunu deftere yaz, ay başı veririm.', "Put it on my tab, I'll pay at the start of the month."), 'amca'),
        beat('abi', ESNAF, l('Nuri Amca, o defter bitti, ikinciyi açtık.', "Uncle Nuri, that notebook's full, we've started a second."), 'shopkeeper'),
        beat('abi', ESNAF, l('Sen paketini al kardeşim, onun hesabı uzun.', 'You take your package, brother, his account is a long story.'), 'shopkeeper'),
      ],
    },
  },
  {
    id: 'karakoy_kahve', at: 'pickup', district: 'karakoy', shops: ['bakery', 'icecream'],
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'genc_m', amca: 'amca' },
      beats: [
        beat('student', BARISTA, l('Filtre mi, V60 mı, soğuk demleme mi?', 'Filter, V60 or cold brew?'), 'shopkeeper'),
        beat('grandpa', AMCA, l('Oğlum, Türk kahvesi yok mu? Orta şekerli.', "Son, haven't you got Turkish coffee? Medium sweet."), 'amca'),
        beat('student', BARISTA, l('Orta şekerli V60 yapayım amca.', "I'll make you a medium-sweet V60, uncle."), 'shopkeeper'),
      ],
    },
  },
  {
    id: 'dukkan_sira', at: 'pickup',
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'esnaf', teyze: 'teyze' },
      beats: [
        beat('teyze', TEYZE, l('Sıra bendeydi evladım! Kurye olsan ne olur?', "It was my turn, dear! So what if you're a courier?"), 'teyze', 'angry'),
        beat('abi', ESNAF, l('Teyzem onunki hazır ya, verip yollayacam işte.', "His is ready, auntie, I'll just hand it over and he's gone."), 'shopkeeper'),
        beat('teyze', TEYZE, l('Herkesinki hazır, bi benimki hazır değil!', "Everybody's is ready! Everybody's but mine!"), 'teyze', 'angry'),
        beat('yoldas', YOLDAS, l('Al çık hadi, valla peşimizden gelir bu.', "Take it and go, I swear she'll come after us.")),
      ],
    },
  },
  {
    id: 'dukkan_kayip', at: 'pickup',
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'esnaf' },
      beats: [
        beat('abi', ESNAF, l('Geçen hafta bi kurye aldı paketi, hâlâ götürüyo.', 'Courier picked up a parcel last week. Still on his way with it.'), 'shopkeeper'),
        beat('abi', ESNAF, l('İki sokak ötesi lan adres, iki sokak!', 'Two streets away, that address! Two streets!'), 'shopkeeper', 'angry'),
        beat('yoldas', YOLDAS, l('Ben yoktum o gün. Bakma öyle ya, yoktum diyorum.', "I wasn't there that day. Don't look at me like that, I'm telling you I wasn't.")),
      ],
    },
  },
  {
    id: 'karakoy_yokus', at: 'pickup', district: 'karakoy',
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'esnaf', kiz: 'genc_f' },
      beats: [
        beat('customer_f', KIZ, l('Pardon, kuleye bu yokuştan mı çıkılıyo?', 'Sorry, is this the hill up to the tower?'), 'kiz'),
        beat('abi', ESNAF, l('Çıkılıyo da, o ayakkabıyla çıkılmaz.', 'It is, but not in those shoes.'), 'shopkeeper'),
        beat('customer_f', KIZ, l('Nesi varmış ayakkabımın?', "What's wrong with my shoes?"), 'kiz', 'angry'),
        beat('abi', ESNAF, l('Bi şeyi yok kızım. Dönüşte tekini bulursun, tekini bulamazsın.', "Nothing, love. You'll come back down with one of them, that's all."), 'shopkeeper'),
      ],
    },
  },
  {
    id: 'kapi_zil', at: 'arrival',
    scene: {
      template: 'door', cast: { customer: 'genc_m' },
      beats: [
        beat('student', GENC, l('Çok bekledin mi ya? Kulaklık takılıydı, duymadım zili.', "Been waiting long? Had my headphones on, didn't hear the bell."), 'customer'),
        beat('customer_m', EVARK, l('Yarım saattir çalıyo lan zil!', "That bell's been ringing for half an hour!"), 'off', 'angry'),
        beat('student', GENC, l('E açsaydın o zaman!', 'Then why not open the door?'), 'customer', 'angry'),
        beat('customer_m', EVARK, l('Duştayım oğlum ben!', "I'm in the shower, you muppet!"), 'off'),
      ],
    },
  },
  // a passenger gets in: the people of their building, at their door
  {
    id: 'yolcu_cop', at: 'pickup', ride: 'only',
    scene: {
      template: 'door', cast: { komsu: 'teyze' },
      beats: [
        beat('teyze', KOMSU, l('Nereye böyle? Dur dur, inmişken şu çöpü de atıver!', "Where are you off to? Wait, wait, take this rubbish out while you're down there!"), 'komsu'),
        beat('yoldas', YOLDAS, l('Teyzem çöp almıyoruz biz. Yolcu alıyoruz.', "We don't take rubbish, auntie. We take passengers.")),
        beat('teyze', KOMSU, l('E iyi ya, yolcu atsın işte yolda!', 'Well then, the passenger can drop it off on the way!'), 'komsu'),
      ],
    },
  },
  {
    id: 'yolcu_plaka', at: 'pickup', ride: 'only',
    scene: {
      template: 'door', cast: { amca: 'amca' },
      beats: [
        beat('grandpa', AMCA, l('Bak plakayı yazdım kenara, haberin olsun!', "I've written down your plate, just so you know!"), 'amca', 'angry'),
        beat('grandpa', AMCA, l('Bunun şoförü uyuyo mu, bana mı öyle geldi?', 'Is that driver asleep, or is it just me?'), 'amca'),
        beat('yoldas', YOLDAS, l('Uyanık amca uyanık, suratı öyle onun.', "Wide awake, uncle. That's just his face.")),
      ],
    },
  },
  {
    id: 'yolcu_taksi', at: 'pickup', ride: 'only',
    scene: {
      template: 'door', cast: { genc: 'genc_m', amca: 'amca' },
      beats: [
        beat('student', GENC, l('Kurye arabası değil mi lan bu? İçine yolcu biniyo.', "Isn't that a courier's car? There's someone getting in."), 'genc'),
        beat('grandpa', AMCA, l('Ne bileyim, geçen gün içinden çamaşır makinesi indi.', 'How should I know, the other day a washing machine got out of it.'), 'amca'),
        beat('yoldas', YOLDAS, l('Makine daha az konuşuyodu valla.', 'The washing machine talked less, honestly.')),
      ],
    },
  },
  {
    id: 'yolcu_terlik', at: 'pickup', ride: 'only',
    scene: {
      template: 'door', cast: { kadin: 'kadin' },
      beats: [
        beat('customer_f', KOMSU_KADIN, l('Terlikle mi çıktın sen? Aa, valla terlikle çıkmış!', 'Did you come out in your slippers? Oh my God, you did!'), 'kadin'),
        beat('customer_f', KOMSU_KADIN, l('Dur ayakkabını atayım kapıdan, kafana dikkat et!', "Hold on, I'll throw your shoes down. Mind your head!"), 'kadin'),
        beat('yoldas', YOLDAS, l('Arabaya gelmesin de, gerisi sizin meseleniz.', "As long as they miss the car, that's between you two.")),
      ],
    },
  },
  // landmarks: the spot's own camera and marks
  {
    id: 'akaretler_merdiven', at: 'arrival', near: 'A_cut_akaretler',
    scene: {
      template: 'spot', anchor: 'A_cut_akaretler', cast: { neighbour: 'teyze' },
      beats: [
        beat('teyze', TEYZE, l('Bu yokuş mu, merdiven mi? Belediye bir karar versin artık!', "Is this a hill or a staircase? The council should make up its mind!"), 'neighbour', 'angry'),
        beat('yoldas', YOLDAS, l('Araba merdiven çıkmıyor, ona baştan söyleyeyim.', "The car doesn't do stairs, let me say that up front.")),
        beat('teyze', TEYZE, l('Sen kuryesin di mi? Gel şu poşetleri bir taşı.', "You're the courier, right? Come and carry these bags."), 'neighbour'),
      ],
    },
  },
  {
    id: 'kartal_bulusma', at: 'arrival', near: 'A_cut_kartal', ride: 'too',
    scene: {
      template: 'spot', anchor: 'A_cut_kartal', cast: { friend: 'genc_m' },
      extraMarks: [{ role: 'genc2', dx: -2.6, dz: 0.4, heading: 0.6 + Math.PI, archetype: 'genc_f' }],
      beats: [
        beat('student', GENC, l(
          "Kartal'ın önündeyim diyorum! Hangi kartal ne demek, Beşiktaş'ta başka kartal mı var?",
          "I'm telling you, I'm in front of the Eagle! What do you mean which eagle, is there another eagle in Beşiktaş?",
        ), 'friend', 'phone'),
        beat('customer_f', GENC2, l('Ben de önündeyim, seni görmüyorum!', "I'm in front of it too, I can't see you!"), 'genc2', 'phone'),
        beat('yoldas', YOLDAS, l('Heykelin iki tarafı var çocuklar.', 'The statue has two sides, kids.')),
      ],
    },
  },
  {
    id: 'kartal_taraftar', at: 'arrival', near: 'A_cut_kartal', ride: 'too',
    scene: {
      template: 'spot', anchor: 'A_cut_kartal', cast: { friend: 'taraftar' },
      extraMarks: [{ role: 'taraftar2', dx: -2.2, dz: 0.6, heading: 0.6 + Math.PI, archetype: 'taraftar' }],
      beats: [
        beat('abi', TARAFTAR, l('Penaltı lan o! Pezevenk hakem, maç satılmış!', "That was a penalty! Bastard ref, the match was sold!"), 'friend', 'angry'),
        beat('student', TARAFTAR2, l('Ne penaltısı oğlum, adam kendi düştü!', 'What penalty, mate, he fell over on his own!'), 'taraftar2'),
        beat('abi', TARAFTAR, l('Sen hangi takımlısın lan?', 'Which team do you support anyway?'), 'friend', 'angry'),
      ],
    },
  },
  {
    id: 'iskele_vapur', at: 'arrival', near: 'A_cut_iskele', ride: 'too',
    scene: {
      template: 'spot', anchor: 'A_cut_iskele', cast: { passenger: 'business' },
      extraMarks: [{ role: 'simitci', dx: 2.2, dz: 0.8, heading: -2.9341, archetype: 'simitci' }],
      beats: [
        beat('plaza', PLAZA, l('Dur kaptan, dur! …Gitti. Siktir.', 'Wait, captain, wait! …Gone. Fuck.'), 'passenger', 'angry'),
        beat('abi', SIMITCI, l('Otur abi, bir simit ye. Vapur kaçmaz, yenisi gelir.', "Sit down, mate, have a simit. You can't miss a ferry, another one comes."), 'simitci'),
      ],
    },
  },
  {
    id: 'barbaros_selfie', at: 'arrival', near: 'A_cut_barbaros_view',
    scene: {
      template: 'spot', anchor: 'A_cut_barbaros_view',
      // as the teklif couple: between the courier and the rail, side by side as the camera sees them
      extraMarks: [
        { role: 'kiz', dx: -3.9, dz: 0.7, heading: -2.2, archetype: 'genc_f' },
        { role: 'erkek', dx: -5, dz: 0, heading: 0.9, archetype: 'genc_m' },
      ],
      beats: [
        beat('customer_f', KIZ, l('Biraz sağa gel, Boğaz çıkmıyor!', "Move right a bit, the Bosphorus isn't in it!"), 'kiz', 'film'),
        beat('student', ERKEK, l('Boğaz çıkıyor, ben çıkmıyorum!', "The Bosphorus is in it, I'm not!"), 'erkek'),
        beat('customer_f', KIZ, l('Kurye abi, bir çekiver bizi?', 'Courier, could you take one of us?'), 'kiz'),
      ],
    },
  },
  {
    id: 'balikpazari_hamsi', at: 'pickup', near: 'A_cut_balikpazari',
    scene: {
      template: 'spot', anchor: 'A_cut_balikpazari', cast: { fishmonger: 'amca', customer: 'teyze' },
      beats: [
        beat('abi', BALIKCI, l("Hamsi geldi, hamsi! Karadeniz'den yeni indi!", "Anchovies, fresh anchovies! Just in from the Black Sea!"), 'fishmonger'),
        beat('teyze', TEYZE, l('Dünkü hamsi değil mi bu? Gözü bulanık.', "Isn't this yesterday's? Its eyes are cloudy."), 'customer'),
        beat('abi', BALIKCI, l('Abla, gözü bulanık olan benim, balık tertemiz.', "Sister, I'm the one with cloudy eyes, the fish is spotless."), 'fishmonger'),
      ],
    },
  },
  {
    id: 'kule_nerede', at: 'arrival', near: 'A_cut_kule', ride: 'too',
    scene: {
      template: 'spot', anchor: 'A_cut_kule', cast: { bride: 'genc_f', photographer: 'esnaf' },
      beats: [
        beat('customer_f', KIZ, l('Pardon, Galata Kulesi ne tarafta?', 'Excuse me, which way is Galata Tower?'), 'bride'),
        beat('grandpa', ESNAF, l('Arkanda kızım. Dönsen burnun değecek.', "Behind you, love. Turn round and you'll bump your nose on it."), 'photographer'),
      ],
    },
  },
  {
    id: 'karakoy_bank', at: 'pickup', near: 'A_cut_karakoy_iskele', ride: 'too',
    scene: {
      template: 'spot', anchor: 'A_cut_karakoy_iskele', cast: { captain: 'amca' },
      extraMarks: [{ role: 'amca2', dx: 1.1, dz: 0, heading: 0, archetype: 'amca' }],
      beats: [
        beat('grandpa', AMCA, l('Bu vapur on yıldır aynı saatte kalkar.', 'This ferry has left at the same time for ten years.'), 'captain'),
        beat('customer_m', AMCA2, l('On yıldır sen de aynı bankta oturuyorsun.', "And for ten years you've sat on the same bench."), 'amca2'),
      ],
    },
  },
  {
    id: 'kopru_posit', at: 'pickup', near: 'A_cut_kopru', ride: 'too',
    scene: {
      template: 'spot', anchor: 'A_cut_kopru', cast: { necmi: 'oltaci', fisher: 'oltaci' },
      beats: [
        beat('oltaci', OLTACI, l('Vurdu! Vurdu! Büyük bu!', "A bite! A bite! It's a big one!"), 'necmi', 'clap'),
        beat('abi', OLTACI2, l('Poşet o, salak. Geçen hafta da aynı poşeti tuttun.', "That's a plastic bag, you idiot. You caught the same bag last week."), 'fisher'),
      ],
    },
  },
  {
    id: 'kopru_misina', at: 'pickup', near: 'A_cut_kopru', ride: 'too',
    scene: {
      template: 'spot', anchor: 'A_cut_kopru', cast: { necmi: 'oltaci', fisher: 'oltaci' },
      beats: [
        beat('oltaci', OLTACI, l('Misinanı benimkine doladın, hıyar!', "You've tangled your line with mine, you plonker!"), 'necmi', 'angry'),
        beat('abi', OLTACI2, l('Sen benim yerime geçtin, ben mi doladım? Hassiktir!', "You took my spot and I tangled it? Oh, fuck off!"), 'fisher', 'angry'),
      ],
    },
  },
];

// ---------- Persistence ----------
interface Save { seen: string[] } // moment ids, least recently seen first
const ids = new Set([FIRST_DAY.id, ...MOMENTS.map((m) => m.id)]);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  return { seen: Array.isArray(v?.seen) ? v.seen.filter((s): s is string => typeof s === 'string' && ids.has(s)) : [] };
}
let save = read();

function markSeen(id: string) {
  save.seen = [...save.seen.filter((s) => s !== id), id];
  writeJSON(KEY, save);
}

// ---------- This shift ----------
let scenes = 0;
let sinceScene = Infinity; // s of driving since the last scene
let decidedFor = -1; // order index the roll was made for
let pending: Moment | null = null; // a door moment rolled at the pickup, waiting for the arrival
let pendingFor = -1; // order index pending was rolled for: it never plays at another order's door
let orderHadScene = -1;

export function resetMomentsShift() {
  scenes = 0;
  sinceScene = Infinity;
  decidedFor = orderHadScene = pendingFor = -1;
  pending = null;
}

// An unfinished shift on disk (runSave.ts), where Infinity is null.
export const saveMoments = () => ({ scenes, sinceScene, decidedFor, orderHadScene, pendingFor, pending: pending?.id });
export function loadMoments(s: Partial<ReturnType<typeof saveMoments>>) {
  ({ scenes = 0, decidedFor = -1, orderHadScene = -1, pendingFor = -1 } = s);
  sinceScene = s.sinceScene ?? Infinity;
  pending = MOMENTS.find((m) => m.id === s.pending) ?? null;
}

export function momentsElapse(dt: number) {
  sinceScene += dt;
}

export const sceneAgo = (): number => sinceScene;

// Any cutscene played (stories included): it counts towards what the shift wants and resets the gap.
export function sceneShown(orderIndex: number) {
  scenes++;
  sinceScene = 0;
  orderHadScene = orderIndex;
}

// ---------- Picking ----------
interface Ctx {
  order: ActiveOrder;
  orderIndex: number;
  clock01: number;
  shiftIndex: number; // finished career shifts
  pair: boolean; // two orders at once: nothing plays at their doors
  rand: () => number;
}

const NEWCOMER_FOR = 5; // career shifts
const placeXZ = (id: number): [number, number] | null => {
  const a = anchorOfPlace(id);
  return a ? [a.p[0], a.p[2]] : null;
};
const placeDistrict = (id: number) => {
  const p = placeXZ(id);
  return p ? districtAt(p[0], p[1]) : null;
};

function near(anchor: string, place: number): boolean {
  const a = anchorById(anchor);
  const p = placeXZ(place);
  return !!a && !!p && Math.hypot(a.p[0] - p[0], a.p[2] - p[1]) < (WATERSIDE.includes(anchor) ? WATERSIDE_NEAR : LANDMARK_NEAR);
}

const storyOf = (o: OrderOffer) => o.mission?.kind === 'regular' || o.mission?.kind === 'special';
// Whose door it is: a story's people have scenes of their own, a job's customer an own line at the door, and a
// twist most often a doorman, a neighbour or a basket there.
const ownDoor = (o: OrderOffer) => !o.mission && o.package !== 'passenger' && (!o.twist || o.twist === 'ex');

/** The end of the order this moment can play at. */
function fitsAt(m: Moment, c: Ctx): 'pickup' | 'arrival' | null {
  const o = c.order.offer;
  const ride = o.package === 'passenger';
  if (m.near) {
    if (ride && !m.ride) return null;
    if (near(m.near, o.pickup.id)) return 'pickup';
    return !o.mission && (ride || ownDoor(o)) && near(m.near, o.dropoff.id) ? 'arrival' : null;
  }
  if (ride !== (m.ride === 'only')) return null;
  const place = m.at === 'pickup' ? o.pickup : o.dropoff;
  const door = anchorOfPlace(place.id);
  if (m.at === 'pickup' ? !ride && place.kind !== 'shop' : !ownDoor(o)) return null;
  if (ride && door?.type !== 'door') return null;
  if (m.district && placeDistrict(place.id) !== m.district) return null;
  if (m.balcony && !(door?.type === 'door' && door.balcony)) return null;
  if (m.shops && !(place.shop && m.shops.includes(place.shop))) return null;
  return m.newcomer && c.shiftIndex >= NEWCOMER_FOR ? null : m.at;
}

const chance = (c: Ctx): number =>
  scenes === 0 ? (c.orderIndex > 1 ? 1 : FIRST_CHANCE)
    : scenes === 1 ? (c.clock01 >= SECOND_BY ? 1 : SECOND_CHANCE)
    : scenes < MOMENT_MAX ? THIRD_CHANCE : 0;

// New ones first, those that fit few orders before the ones that fit any door; then the one seen longest ago.
function choose(c: Ctx): Moment | null {
  // One at this door comes later than one at this counter: only the counter has to keep the gap.
  const now = sinceScene >= GAP;
  const list = MOMENTS.filter((m) => {
    const at = fitsAt(m, c);
    return at === 'pickup' ? now : at === 'arrival' && !c.pair;
  });
  const fresh = list.filter((m) => !save.seen.includes(m.id));
  const special = fresh.filter((m) => m.near || m.district || m.balcony || m.shops || m.newcomer);
  const from = special.length ? special : fresh;
  if (from.length) return from[Math.floor(c.rand() * from.length)];
  if (scenes > 1) return null;
  const rest = save.seen.slice(0, -RECENT);
  return list.filter((m) => rest.includes(m.id)).sort((a, b) => rest.indexOf(a.id) - rest.indexOf(b.id))[0] ?? null;
}

function play(m: Moment, o: OrderOffer): CutsceneDef {
  markSeen(m.id);
  // A door scene is filmed at the order's dropoff; a passenger's is at the door they come out of.
  const anchor = m.ride === 'only' ? anchorOfPlace(o.pickup.id)?.id : undefined;
  return { id: m.id, ...m.scene, ...(anchor ? { anchor } : {}) };
}

// Rolled once per order, at the pickup: a moment of the shop plays there, one of the door waits for the arrival.
export function momentAtPickup(c: Ctx): CutsceneDef | null {
  const o = c.order.offer;
  // The first career shift always gets the first-day scene, at its first shop that is not a story's (the first order is
  // often a ride, so this is not tied to order 1).
  if (c.shiftIndex === 0 && !save.seen.includes(FIRST_DAY.id) && o.pickup.kind === 'shop' && !storyOf(o) && sinceScene >= GAP) {
    decidedFor = c.orderIndex;
    return play(FIRST_DAY, o);
  }
  if (storyOf(o) || decidedFor === c.orderIndex) return null;
  decidedFor = c.orderIndex;
  pending = null;
  const m = c.rand() < chance(c) ? choose(c) : null;
  if (!m) return null;
  if (fitsAt(m, c) === 'pickup') return play(m, o);
  pending = m;
  pendingFor = c.orderIndex;
  return null;
}

export function momentAtArrival(c: Ctx): CutsceneDef | null {
  const m = pendingFor === c.orderIndex && orderHadScene !== c.orderIndex ? pending : null;
  pending = null;
  return m && sinceScene >= GAP && fitsAt(m, c) === 'arrival' ? play(m, c.order.offer) : null;
}

export const ftueScene = (at: 'pickup' | 'arrival'): CutsceneDef => ({ id: `ftue_${at}`, ...FTUE[at] });

// Dev console (ui/cutscene.ts __cs): every moment by id.
export function devMoments(): Record<string, CutsceneDef> {
  const out: Record<string, CutsceneDef> = { ftue_pickup: ftueScene('pickup'), ftue_arrival: ftueScene('arrival'), ilk_gun: { id: 'ilk_gun', ...FIRST_DAY.scene } };
  for (const m of MOMENTS) out[m.id] = { id: m.id, ...m.scene };
  for (const [who, list] of Object.entries(RIDER_OUT)) list.forEach((s, i) => (out[`iniyor_${who}_${i + 1}`] = { id: `iniyor_${who}`, ...s }));
  return out;
}

// Dev console: forget which moments were seen (the first-day scene plays again on a fresh career).
export function devMomentsReset() {
  save = { seen: [] };
  writeJSON(KEY, save);
}
