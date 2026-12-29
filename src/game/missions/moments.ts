import type { ActiveOrder, L10n, OrderOffer, PassengerId } from '../types';
import type { CutsceneBeat, CutsceneDef } from './contract';
import { pickFrom } from '../lineBag';
import { readJSON, writeJSON } from '../../storage';
import { anchorById, anchorOfPlace } from '../../world/tiles/anchors';
import { districtAt, type DistrictKey } from '../../world/districtMap';

// Short cutscenes not tied to a regular: street moments at a door or a shop front, landmark moments when an order's
// address is near a cutscene spot, the two FTUE scenes and the first career order's scene. A persistent
// least-recently-seen pick: every moment plays before any repeats, and the pool never runs dry.

const KEY = 'mfh.moments.v1';
const STREET_CHANCE = 0.4; // per plain order
const STREET_MAX = 2; // per shift
const LANDMARK_CHANCE = 0.7;
const LANDMARK_MAX = 1;
const LANDMARK_NEAR = 90; // m from the order's pickup or dropoff to the spot's anchor
const SHIFT_MAX = 4; // scenes of any kind per shift (stories count)
const GAP = 60; // s of driving between two scenes
const RECENT = 8; // a moment among the last few seen waits (a spot near many addresses would repeat every shift)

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
  at: 'pickup' | 'arrival';
  scene: Omit<CutsceneDef, 'id'>;
  near?: string; // landmark: the order's pickup or dropoff is near this cutscene anchor
  district?: DistrictKey; // only at a place in this district
  balcony?: boolean; // needs a dropoff door with a balcony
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
    id: 'dukkan_otuz', at: 'pickup',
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
    id: 'karakoy_kahve', at: 'pickup', district: 'karakoy',
    scene: {
      template: 'shopfront', cast: { shopkeeper: 'genc_m', amca: 'amca' },
      beats: [
        beat('student', BARISTA, l('Filtre mi, V60 mı, soğuk demleme mi?', 'Filter, V60 or cold brew?'), 'shopkeeper'),
        beat('grandpa', AMCA, l('Oğlum, Türk kahvesi yok mu? Orta şekerli.', "Son, haven't you got Turkish coffee? Medium sweet."), 'amca'),
        beat('student', BARISTA, l('Orta şekerli V60 yapayım amca.', "I'll make you a medium-sweet V60, uncle."), 'shopkeeper'),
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
    id: 'kartal_bulusma', at: 'arrival', near: 'A_cut_kartal',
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
    id: 'kartal_taraftar', at: 'arrival', near: 'A_cut_kartal',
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
    id: 'iskele_vapur', at: 'arrival', near: 'A_cut_iskele',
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
    id: 'kule_nerede', at: 'arrival', near: 'A_cut_kule',
    scene: {
      template: 'spot', anchor: 'A_cut_kule', cast: { bride: 'genc_f', photographer: 'esnaf' },
      beats: [
        beat('customer_f', KIZ, l('Pardon, Galata Kulesi ne tarafta?', 'Excuse me, which way is Galata Tower?'), 'bride'),
        beat('grandpa', ESNAF, l('Arkanda kızım. Dönsen burnun değecek.', "Behind you, love. Turn round and you'll bump your nose on it."), 'photographer'),
      ],
    },
  },
  {
    id: 'karakoy_bank', at: 'pickup', near: 'A_cut_karakoy_iskele',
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
    id: 'kopru_posit', at: 'pickup', near: 'A_cut_kopru',
    scene: {
      template: 'spot', anchor: 'A_cut_kopru', cast: { necmi: 'oltaci', fisher: 'oltaci' },
      beats: [
        beat('oltaci', OLTACI, l('Vurdu! Vurdu! Büyük bu!', "A bite! A bite! It's a big one!"), 'necmi', 'clap'),
        beat('abi', OLTACI2, l('Poşet o, salak. Geçen hafta da aynı poşeti tuttun.', "That's a plastic bag, you idiot. You caught the same bag last week."), 'fisher'),
      ],
    },
  },
  {
    id: 'kopru_misina', at: 'pickup', near: 'A_cut_kopru',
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
let street = 0;
let landmark = 0;
let sinceScene = GAP; // s of driving since the last scene
let lastStreetOrder = -2;
let decidedFor = -1; // order index the street roll was made for
let pending: Moment | null = null; // a door moment rolled at the pickup, waiting for the arrival
let pendingFor = -1; // order index pending was rolled for: it never plays at another order's door
let orderHadScene = -1;

export function resetMomentsShift() {
  scenes = street = landmark = 0;
  sinceScene = GAP;
  lastStreetOrder = -2;
  decidedFor = orderHadScene = -1;
  pending = null;
}

// An unfinished shift on disk (runSave.ts). A door moment rolled but not played yet is not worth keeping.
export const saveMoments = () => ({ scenes, street, landmark, sinceScene, lastStreetOrder, decidedFor, orderHadScene });
export const loadMoments = (s: ReturnType<typeof saveMoments>) =>
  void ({ scenes, street, landmark, sinceScene, lastStreetOrder, decidedFor, orderHadScene } = s);

export function momentsElapse(dt: number) {
  sinceScene += dt;
}

// Any cutscene played (stories included): it counts towards the shift's cap and resets the gap.
export function sceneShown(orderIndex: number) {
  scenes++;
  sinceScene = 0;
  orderHadScene = orderIndex;
}

// ---------- Picking ----------
interface Ctx { order: ActiveOrder; orderIndex: number; firstCareerShift: boolean; rand: () => number }

const plain = (o: OrderOffer) => !o.mission && !o.twist && o.package !== 'passenger';
const placeXZ = (id: number): [number, number] | null => {
  const a = anchorOfPlace(id);
  return a ? [a.p[0], a.p[2]] : null;
};
const placeDistrict = (id: number) => {
  const p = placeXZ(id);
  return p ? districtAt(p[0], p[1]) : null;
};
const hasBalcony = (id: number) => {
  const a = anchorOfPlace(id);
  return a?.type === 'door' && !!a.balcony;
};

function near(anchor: string, o: OrderOffer, at: 'pickup' | 'arrival'): boolean {
  const a = anchorById(anchor);
  const p = placeXZ(at === 'pickup' ? o.pickup.id : o.dropoff.id);
  return !!a && !!p && Math.hypot(a.p[0] - p[0], a.p[2] - p[1]) < LANDMARK_NEAR;
}

// Least recently seen first; never seen ones in random order.
function leastSeen(list: Moment[], rand: () => number): Moment | null {
  if (!list.length) return null;
  const rank = (m: Moment) => {
    const i = save.seen.indexOf(m.id);
    return i < 0 ? -1 - rand() : i;
  };
  return list.map((m) => ({ m, k: rank(m) })).sort((a, b) => a.k - b.k)[0].m;
}

const room = () => scenes < SHIFT_MAX && sinceScene >= GAP;
const fresh = (m: Moment) => !save.seen.slice(-RECENT).includes(m.id);

function play(m: Moment, kind: 'street' | 'landmark' | 'first', orderIndex: number): CutsceneDef {
  if (kind === 'street') {
    street++;
    lastStreetOrder = orderIndex;
  } else if (kind === 'landmark') landmark++;
  markSeen(m.id);
  return { id: m.id, ...m.scene };
}

function landmarkFor(c: Ctx, at: 'pickup' | 'arrival'): CutsceneDef | null {
  if (landmark >= LANDMARK_MAX) return null;
  // a spot scene plays at whichever end of the order is near it (its own camera, not the car's door)
  const list = MOMENTS.filter((m) => m.near && fresh(m) && anchorById(m.near) && near(m.near, c.order.offer, at));
  if (!list.length || c.rand() >= LANDMARK_CHANCE) return null;
  const m = leastSeen(list, c.rand);
  return m && play(m, 'landmark', c.orderIndex);
}

// Rolled once per order, at the pickup: a shop moment plays there, a door moment waits for the arrival.
function streetRoll(c: Ctx): Moment | null {
  if (decidedFor === c.orderIndex) return null;
  decidedFor = c.orderIndex;
  pending = null;
  if (street >= STREET_MAX || lastStreetOrder === c.orderIndex - 1 || c.rand() >= STREET_CHANCE) return null;
  const o = c.order.offer;
  const fits = (m: Moment) => {
    const id = m.at === 'pickup' ? o.pickup.id : o.dropoff.id;
    return !m.near && fresh(m) && (!m.district || placeDistrict(id) === m.district) && (!m.balcony || hasBalcony(o.dropoff.id));
  };
  return leastSeen(MOMENTS.filter(fits), c.rand);
}

export function momentAtPickup(c: Ctx): CutsceneDef | null {
  const o = c.order.offer;
  // The first career shift always gets the first-day scene, on its first order that is not a ride or a story card
  // (the first order is often a ride, so this is not tied to order 1).
  if (c.firstCareerShift && !save.seen.includes(FIRST_DAY.id) && o.package !== 'passenger' && !o.mission) {
    decidedFor = c.orderIndex;
    return play(FIRST_DAY, 'first', c.orderIndex);
  }
  if (!plain(o) || !room()) return null;
  const lm = landmarkFor(c, 'pickup');
  if (lm) return lm;
  const m = streetRoll(c);
  if (m?.at === 'arrival') {
    pending = m;
    pendingFor = c.orderIndex;
  }
  return m?.at === 'pickup' ? play(m, 'street', c.orderIndex) : null;
}

export function momentAtArrival(c: Ctx): CutsceneDef | null {
  const o = c.order.offer;
  if (!plain(o) || orderHadScene === c.orderIndex || !room()) return null;
  const lm = landmarkFor(c, 'arrival');
  if (lm) return lm;
  const m = pendingFor === c.orderIndex ? pending : null;
  pending = null;
  return m ? play(m, 'street', c.orderIndex) : null;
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
