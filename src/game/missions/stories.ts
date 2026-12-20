import type { ActiveOrder, CustomerPortrait, DeliveryResult, ItemDef, L10n, OrderOffer, Place, RoadGraph, ShiftModifiers } from '../types';
import type { CutsceneBeat, CutsceneDef, CutsceneTemplate, RegularId, SpecialId } from './contract';
import type { BoardCtx } from './director';
import { ITEMS, buildMissionOffer } from '../orders';
import { career, careerShifts, discover } from '../progression';
import { readJSON, writeJSON } from '../../storage';
import { anchorById, anchorsByType } from '../../world/tiles/anchors';
import { districtAt } from '../../world/districtMap';
import { districtTuning } from './tuning';

// Regulars (three visits each) and the specials their last visit unlocks. Offers are built with orders.ts
// buildMissionOffer and carry a `mission` tag; the director puts them on the board in place of slot A.

const KEY = 'mfh.stories.v1';
const VISITS = 3;
const REGULAR_CHANCE = 0.4; // per board, from the shift's 2nd delivery
const REGULAR_PAY = 1.2;
const HATIR_TIP = 30; // ₺ on top of a delivered regular visit
const SPECIAL_TIME = 0.85;
const SPECIAL_SAME_SHIFT = 0.6; // clock01 before which a special unlocked this shift may still show up
const NEAR_SHOPS = 3; // a regular's pickup shop is one of the nearest few that fit

const l = (tr: string, en: string): L10n => ({ tr, en });
const beat = (speaker: string, label: L10n, line: L10n, role?: string): CutsceneBeat => (role ? { speaker, label, line, role } : { speaker, label, line });

// ---------- Cast ----------
const NERMIN = l('Nermin Teyze', 'Auntie Nermin');
const RIZA = l('Rıza Dayı', 'Uncle Rıza');
const SINAN = l('Sinan', 'Sinan');
const EMIR = l('Emir', 'Emir');
const FAN = l('Taraftar', 'Fan');
const ELIF = l('Elif', 'Elif');
const YOLDAS = l('YOLDAŞ', 'YOLDAŞ');
const FISHMONGER = l('Balıkçı', 'Fishmonger');
const SEVGI = l('Sevgi Hanım', 'Mrs Sevgi');
const SEVGI_PHONE = l('Sevgi Hanım (telefonda)', 'Mrs Sevgi (on the phone)');
const KEMAL = l('Kemal Usta', 'Master Kemal');
const ELENI = l('Madam Eleni', 'Madame Eleni');
const ELENI_PHONE = l('Madam Eleni (telefonda)', 'Madame Eleni (on the phone)');
const NECMI = l('Necmi', 'Necmi');
const ANGLER = l('Oltacı', 'Angler');
const FERRYMAN = l('Vapurcu', 'Ferryman');
const BRIDE = l('Gelin', 'Bride');
const PHOTOGRAPHER = l('Fotoğrafçı', 'Photographer');

// Items that only a story order carries (not in the board's ITEMS pool).
const special = (id: string, pkg: ItemDef['package'], shop: ItemDef['shop'], icon: string, tr: string, en: string, fragility?: number): ItemDef =>
  ({ id, name: { tr, en }, icon, package: pkg, shop, ...(fragility ? { fragility } : {}) });

// ---------- Regulars ----------
interface Visit { item: string | ItemDef; template: CutsceneTemplate; line: L10n; note?: L10n }
interface RegularDef {
  id: RegularId;
  slot: string; // RegularAnchor slot
  atShop: boolean; // the regular's place is the pickup (else the dropoff)
  speaker: string;
  label: L10n;
  portrait: CustomerPortrait;
  archetype: string;
  finale: SpecialId;
  visits: Visit[];
}

const REGULARS: RegularDef[] = [
  {
    id: 'nermin', slot: 'regular_1', atShop: false, speaker: 'nermin', label: NERMIN, portrait: 'aunt', archetype: 'teyze', finale: 'torun',
    visits: [
      {
        item: 'groceries', template: 'balcony',
        line: l(
          'Asansör bozuk evladım, sepeti sarkıtıyorum. Sen yenisin galiba? Çay içersin di mi? İçmez misin… Peki, aceleniz var sizin.',
          "The lift's broken, dear, I'm lowering the basket. You're new, aren't you? You'll have some tea, won't you? No?… All right, you young ones are always in a hurry.",
        ),
        note: l('Torunum geliyor hafta sonu, dolap boş kalmasın.', "My grandson's coming at the weekend, the fridge can't be empty."),
      },
      {
        item: 'baklava', template: 'door',
        line: l('Gene mi sen? Oh, iyi. Emir baklavayı çok sever, hafta sonu geliyor.', "You again? Oh, good. Emir loves baklava, he's coming at the weekend."),
      },
      {
        item: 'medicine', template: 'door',
        line: l(
          'Tansiyon ilacım bitmiş… Emir aradı, bu hafta da gelemiyormuş. Neyse. Sağ ol evladım.',
          "My blood pressure pills ran out… Emir called, he can't make it this week either. Never mind. Thank you, dear.",
        ),
      },
    ],
  },
  {
    id: 'riza', slot: 'regular_5', atShop: true, speaker: 'mechanic', label: RIZA, portrait: 'uncle', archetype: 'amca', finale: 'mac_gunu',
    visits: [
      {
        item: 'lahmacun', template: 'shopfront',
        line: l(
          'Sen misin yeni çocuk? Al bakalım, sıcak sıcak götür. Soğutursan bu kapıdan bir daha giremezsin.',
          "So you're the new kid? Here, take it while it's hot. Let it go cold and you never come through this door again.",
        ),
      },
      {
        item: 'pide', template: 'shopfront',
        line: l('Aa gene mi sen? Hızlısın bak, sevdim. Pazar sana iş var, haberin olsun.', "Oh, you again? You're quick, I like that. I've got a job for you on Sunday, mind."),
      },
      {
        item: 'lahmacun', template: 'shopfront',
        line: l(
          'Pazar maç var. Kırk lahmacun. Kırk! Senin araba kaldırır mı onu? Kaldırır kaldırır.',
          'Match on Sunday. Forty lahmacun. Forty! Can your car even carry that? Course it can.',
        ),
      },
    ],
  },
  {
    id: 'sinan', slot: 'regular_2', atShop: false, speaker: 'customer_m', label: SINAN, portrait: 'office', archetype: 'business', finale: 'teklif',
    visits: [
      {
        item: 'bouquet', template: 'door',
        line: l('Kardeşim, sence papatya mı daha romantik, gül mü? …Boş ver, sağ ol.', "Mate, what's more romantic, daisies or roses? …Never mind, thanks."),
      },
      {
        item: 'cake', template: 'door',
        line: l("Üstüne 'Evlen benimle' yazdırdım. Çok mu? Çok mu ya? Tamam, çok.", "I had 'Marry me' written on top. Too much? Is it too much? OK, it's too much."),
      },
      {
        item: 'tea_glasses', template: 'door',
        line: l(
          'Yarın annesiyle tanışıyorum. Boş gitmeyeyim dedim. Saçma mı?',
          "I'm meeting her mother tomorrow. Didn't want to turn up empty-handed. Is that silly?",
        ),
      },
    ],
  },
  {
    id: 'kemal', slot: 'regular_k1', atShop: true, speaker: 'grandpa', label: KEMAL, portrait: 'uncle', archetype: 'amca', finale: 'olta',
    visits: [
      {
        item: special('kv_vida', 'normal', 'electronics', '🔩', 'Vida kutusu', 'Box of screws'), template: 'shopfront',
        line: l(
          'Al bakalım evlat, vida bunlar. Sakın dökeyim deme, valla tek tek toplatırım.',
          "Here you go, son, screws. Don't you dare spill them, I swear I'll have you pick them up one by one.",
        ),
      },
      {
        item: special('kv_pervane', 'heavy', 'electronics', '🚤', 'Tekne pervanesi', 'Boat propeller'), template: 'shopfront',
        line: l(
          'Pervane bu, oyuncak sanma. Yolda gazlayıp arabayı uçurmaya kalkma, uçmuyor; zamanında ben denedim.',
          "It's a propeller, not a toy. Don't floor it and try to make the car fly, it doesn't; I tried back in the day.",
        ),
      },
      {
        item: special('kv_can', 'fragile', 'electronics', '🔔', 'Gemi çanı', "Ship's bell", 1.2), template: 'shopfront',
        line: l(
          'Şunu bir götürüver. Gemi çanı bu, yolda çalarsan bütün Karaköy vapur kalkıyor sanır.',
          "Take this one for me. It's a ship's bell, ring it on the way and all of Karaköy will think a ferry is leaving.",
        ),
        note: l("Necmi'nin makarası da gelmiş... Neyse, onu sonra konuşuruz.", "Necmi's reel has come in too... Anyway, we'll talk about that later."),
      },
    ],
  },
  {
    id: 'eleni', slot: 'regular_k2', atShop: false, speaker: 'teyze', label: ELENI, portrait: 'aunt', archetype: 'teyze', finale: 'vapur',
    visits: [
      {
        item: 'groceries', template: 'balcony',
        line: l(
          'Sepeti salıyorum evladım. Kuleyi gören tek balkon benimki. Turistler aşağıdan fotoğraf çekiyor, ben de el sallıyorum. Acaba para mı istesem?',
          "I'm lowering the basket, dear. Mine is the only balcony with a view of the Tower. Tourists take photos from below and I wave. Maybe I should charge them?",
        ),
      },
      {
        item: special('el_lakerda', 'fragile', 'grocer', '🐟', 'Lakerda', 'Lakerda (cured bonito)', 0.9), template: 'door',
        line: l(
          "Lakerdayı Karaköy'den aldın değil mi? Başka yerinkini ağzıma sürmem, balığa yazık.",
          "You got the lakerda from Karaköy, didn't you? I won't touch anyone else's, it'd be a waste of fish.",
        ),
      },
      {
        item: 'medicine', template: 'door',
        line: l(
          "Kız kardeşim Kadıköy'de oturuyor, tam yirmi yıldır dargınız. Niye mi? Vallahi unuttum gitti. Ama ilk adımı o atacak, ben aramam.",
          "My sister lives in Kadıköy, we haven't spoken for twenty years. Why? Honestly, I forgot. But she'll have to take the first step, I'm not calling.",
        ),
      },
    ],
  },
];
const regularDef = (id: RegularId): RegularDef => REGULARS.find((r) => r.id === id)!;

// ---------- Specials ----------
interface SpecialDef {
  id: SpecialId;
  item: ItemDef;
  customer: L10n;
  portrait: CustomerPortrait;
  accept?: Omit<CutsceneDef, 'id'>;
  pickup?: Omit<CutsceneDef, 'id'>;
  arrival: Omit<CutsceneDef, 'id'>;
  hint: L10n;
  timeMul?: number; // × expected time instead of SPECIAL_TIME
}

const SPECIALS: Record<SpecialId, SpecialDef> = {
  torun: {
    id: 'torun',
    item: special('sp_borek', 'fragile', 'bakery', '🥧', 'Börek tepsisi', 'Tray of börek', 1.1),
    customer: NERMIN, portrait: 'aunt',
    accept: {
      template: 'incar',
      beats: [beat('nermin', NERMIN, l(
        'Emir vapurla geliyormuş! Börek yaptım, sıcak sıcak iskeleye yetiştir, sürpriz olsun!',
        "Emir's coming on the ferry! I made börek, get it to the pier while it's hot, it's a surprise!",
      ))],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_iskele', cast: { passenger: 'genc_m' }, maxSeconds: 9,
      beats: [
        beat('customer_m', EMIR, l(
          'Babaannem mi gönderdi bunu? Sen her hafta ona mı gidiyorsun? Sağ ol abi, gerçekten.',
          'Grandma sent this? You go round to hers every week? Thanks, man. Really.',
        ), 'passenger'),
        beat('nermin', NERMIN, l('Verdin mi? Ağladı mı? Ağlamadıysa söyleme bana.', "Did you give it to him? Did he cry? If he didn't, don't tell me.")),
      ],
    },
    hint: l("Nermin Teyze'nin torunu bu hafta geliyormuş.", "Auntie Nermin's grandson is coming this week."),
  },
  mac_gunu: {
    id: 'mac_gunu',
    item: special('sp_lahmacun40', 'heavy', 'lahmacun', '🫓', "40'lık lahmacun", 'Forty lahmacun'),
    customer: RIZA, portrait: 'uncle',
    pickup: {
      template: 'shopfront', cast: { shopkeeper: 'amca' },
      beats: [beat('mechanic', RIZA, l(
        'Kırk tane, saydım. Bir eksik çıkarsa senden bilirim. Hadi bas!',
        "Forty, I counted. If one's missing, it's on you. Go on, step on it!",
      ), 'shopkeeper')],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_kartal', cast: { friend: 'genc_m' }, maxSeconds: 9,
      beats: [
        beat('customer_m', FAN, l('Kırk mı bu? Otuz dokuz var abi. Neyse, Allah razı olsun!', "Forty? There's thirty-nine here, mate. Whatever, bless you!"), 'friend'),
        beat('mechanic', RIZA, l(
          'Bir tanesini sen mi yedin? Yediysen helal olsun, yorulmuşsundur.',
          "Did you eat one? If you did, good on you, you'd earned it.",
        )),
      ],
    },
    hint: l("Yarın Rıza Dayı'nın sana bir işi var…", 'Uncle Rıza has a job for you tomorrow…'),
  },
  teklif: {
    id: 'teklif',
    item: special('sp_ring', 'fragile', null, '💍', 'Yüzük kutusu', 'Ring box', 1.3),
    customer: SINAN, portrait: 'office',
    accept: {
      template: 'incar', maxSeconds: 8,
      beats: [
        beat('customer_m', SINAN, l(
          'Abi yüzüğü evde unuttum! Barbaros\'tayım, Elif de geliyor, uçarak gel!',
          "Mate, I left the ring at home! I'm at Barbaros, Elif's on her way, fly!",
        )),
        beat('yoldas', YOLDAS, l('Evlilik. Peki. Ben de buradayım ama, soran yok.', "Marriage. Fine. I'm here too, you know. Not that anyone asks.")),
      ],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_barbaros_view', maxSeconds: 10,
      extraMarks: [
        // on the raised pavement across from the courier, not in the road
        { role: 'sinan', dx: -3.9, dz: 0.7, heading: Math.PI, archetype: 'business' },
        { role: 'elif', dx: -4.9, dz: 1.5, heading: Math.PI, archetype: 'genc_f' },
      ],
      beats: [
        beat('customer_m', SINAN, l('Geldin mi? Yüzük sende mi? Sende mi?!', "You're here? Have you got the ring? Have you got it?!"), 'sinan'),
        beat('customer_f', ELIF, l('Evet! Evet tabii ki! …Kurye de mi geldi?', 'Yes! Of course, yes! …Did the courier come too?'), 'elif'),
        beat('yoldas', YOLDAS, l('Ağlamıyorum. Ekranım terledi.', "I'm not crying. My screen is sweating.")),
      ],
    },
    hint: l('Sinan bir şeyler planlıyor. Büyük bir şey.', "Sinan's planning something. Something big."),
  },
  pazarlik: {
    id: 'pazarlik',
    item: special('sp_fish', 'fragile', null, '🐟', 'Buzda taze balık', 'Fresh fish on ice', 1.1),
    customer: SEVGI, portrait: 'woman',
    pickup: {
      template: 'spot', anchor: 'A_cut_balikpazari', cast: { fishmonger: 'amca', customer: 'kadin' }, maxSeconds: 10,
      beats: [
        beat('mechanic', FISHMONGER, l('Hamsi bugün yüz elli abi, pazarlık yok.', "Anchovies are a hundred and fifty today, mate. No haggling."), 'fishmonger'),
        beat('customer_f', SEVGI_PHONE, l('Yüz yirmi de, bırakır.', "Say a hundred and twenty, he'll take it."), 'customer'),
        beat('mechanic', FISHMONGER, l('Yüz yirmi mi? Tezgâhı da al bari.', 'A hundred and twenty? Why not take the stall too?'), 'fishmonger'),
        beat('mechanic', FISHMONGER, l('Tamam, yüz otuz, senin hatırına.', 'Fine, a hundred and thirty. For your sake.'), 'fishmonger'),
      ],
    },
    arrival: {
      template: 'door', cast: { customer: 'kadin' },
      beats: [beat('customer_f', SEVGI, l(
        'Yüz otuza mı aldın? Valla aferin, ben yüz kırk verecektim.',
        'You got it for a hundred and thirty? Well done, I was going to pay a hundred and forty.',
      ), 'customer')],
    },
    hint: l("Balık Pazarı'nda biri seni soruyormuş.", 'Someone at the Fish Market was asking about you.'),
  },
  olta: {
    id: 'olta',
    item: special('sp_olta', 'fragile', null, '🎣', 'Olta makarası', 'Fishing reel', 1.2),
    customer: KEMAL, portrait: 'uncle',
    pickup: {
      template: 'shopfront', cast: { shopkeeper: 'amca' },
      beats: [beat('grandpa', KEMAL, l(
        "Bu makara bizim Necmi'nin. Üç aydır köprüde pinekliyor, balıklar bile yolunu gözler oldu. Götür ver, para falan da isteme, onda ne gezer.",
        "This reel is our Necmi's. He's been dozing on the bridge for three months, even the fish have started watching for him. Take it over, and don't ask for money, he hasn't got any.",
      ), 'shopkeeper')],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_kopru', cast: { necmi: 'oltaci', fisher: 'oltaci' }, maxSeconds: 10,
      beats: [
        beat('oltaci', NECMI, l(
          'Makaram mı geldi? Oh be dünya varmış! Üç gündür kovaya bir tane bile atamadım, martılar bile halime acıdı.',
          "My reel's here? Oh, the world is good after all! Three days and not one fish in the bucket, even the gulls pitied me.",
        ), 'necmi'),
        beat('abi', ANGLER, l('Bırak Necmi ya, sende iş yok, kabahati makaraya atma.', "Give it a rest, Necmi, you've got no skill, don't blame the reel."), 'fisher'),
        beat('yoldas', YOLDAS, l(
          'Balık tutmak bu kadar dertliyse ben hiç bulaşmayayım. Zaten tutacak elim de yok.',
          "If fishing is this much trouble, I'll stay out of it. I haven't got a hand to hold the rod anyway.",
        )),
      ],
    },
    hint: l('Köprüdeki oltacılardan biri kaç gündür makarasını bekliyormuş.', 'One of the anglers on the bridge has been waiting days for his reel.'),
  },
  vapur: {
    id: 'vapur',
    item: special('sp_kurabiye', 'fragile', null, '🍪', 'Kurabiye kutusu', 'Box of cookies', 1.1),
    customer: ELENI, portrait: 'aunt',
    timeMul: 0.65,
    accept: {
      template: 'incar',
      beats: [beat('teyze', ELENI, l(
        'Kardeşime kurabiye yaptım. Ben götüremem, küsüz bir kere! Şunu Kadıköy vapuruna yetiştir, kaptan tanıdık, ona teslim et.',
        "I baked cookies for my sister. I can't take them myself, we're not speaking, obviously! Get this onto the Kadıköy ferry, the captain's a friend, hand it to him.",
      ))],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_karakoy_iskele', cast: { captain: 'amca' }, maxSeconds: 9,
      beats: [
        beat('customer_m', FERRYMAN, l(
          "Madam Eleni'nin kurabiyesi mi bu? Yirmi senedir her bayram aynı kutu gelir, kardeşi de açmadan geri yollar.",
          "Is this Madame Eleni's cookies? Every holiday for twenty years the same box turns up, and her sister sends it back unopened.",
        ), 'captain'),
        beat('teyze', ELENI_PHONE, l(
          'Yine mi geri yolluyormuş? Bu sefer yesin! Söyle ona, içine zehir koymadım... yani bu sefer.',
          "She's sending it back again? This time she'll eat it! Tell her I didn't put poison in it... well, not this time.",
        )),
      ],
    },
    hint: l("Galata'daki Madam Eleni'nin acil bir işi varmış, haber bekliyor.", "Madame Eleni in Galata has an urgent job, she's waiting to hear back."),
  },
  duvak: {
    id: 'duvak',
    item: special('sp_duvak', 'fragile', 'florist', '👰', 'Duvak ve gelin buketi', 'Veil and bridal bouquet', 1.2),
    customer: BRIDE, portrait: 'woman',
    accept: {
      template: 'incar',
      beats: [beat('bride', BRIDE, l(
        "Duvağımı çiçekçide unutmuşlar! Galata Kulesi'nin önündeyiz, fotoğrafçı 'ışık kaçıyor' diye başımın etini yiyor, ne olur bas gaza!",
        "They left my veil at the florist! We're in front of the Galata Tower, the photographer keeps nagging me that the light is going, please step on it!",
      ))],
    },
    arrival: {
      template: 'spot', anchor: 'A_cut_kule', cast: { bride: 'genc_f', photographer: 'genc_m' }, maxSeconds: 10,
      beats: [
        beat('bride', BRIDE, l(
          'Geldi mi? Sonunda! Kimse bakmasın ne olur, rüzgârdan saçım başım dağıldı zaten.',
          "Has it come? Finally! Nobody look, please, the wind has wrecked my hair already.",
        ), 'bride'),
        beat('customer_m', PHOTOGRAPHER, l(
          "Abla güneş battı artık, gece çekeriz; kule ışıkları yanınca daha şık çıkar. Kurye arkadaş da girsin mi kareye?",
          "The sun's gone down, sis, we'll shoot at night; it'll look classier once the tower lights come on. Should the courier jump in the frame too?",
        ), 'photographer'),
        beat('yoldas', YOLDAS, l(
          'Beni de çekin. Ama sağ profilden olsun, ekranım o açıdan daha iyi çıkıyor.',
          'Take me too. But from my right side, my screen looks better from that angle.',
        )),
      ],
    },
    hint: l('Kule önünde bir gelin panik olmuş, duvağını arıyormuş.', 'A bride in front of the tower is in a panic, looking for her veil.'),
  },
};
const SPECIAL_ORDER: SpecialId[] = ['torun', 'mac_gunu', 'teklif', 'pazarlik', 'olta', 'vapur', 'duvak'];

// ---------- Persistence ----------
interface Unlocked { id: SpecialId; shift: number } // shift: careerShifts() when unlocked
interface Save { visits: Record<RegularId, number>; unlocked: Unlocked[]; done: SpecialId[] }

const noVisits = (): Record<RegularId, number> => Object.fromEntries(REGULARS.map((r) => [r.id, 0])) as Record<RegularId, number>;

const isSpecial = (v: unknown): v is SpecialId => typeof v === 'string' && SPECIAL_ORDER.includes(v as SpecialId);
const visitCount = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? Math.min(VISITS, Math.max(0, Math.floor(v))) : 0);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  const visits = noVisits();
  for (const r of REGULARS) visits[r.id] = visitCount(v?.visits?.[r.id]);
  const done = Array.isArray(v?.done) ? v.done.filter(isSpecial) : [];
  const unlocked = Array.isArray(v?.unlocked)
    ? v.unlocked.filter((u): u is Unlocked => !!u && isSpecial(u.id) && typeof u.shift === 'number' && !done.includes(u.id))
    : [];
  return { visits, unlocked, done };
}

let save = read();
const persist = () => writeJSON(KEY, save);

// Specials with no regular: they open with a rank, and only where the map has their anchor (the teaser must not
// promise a spot the map lacks).
const STANDALONE: { id: SpecialId; rank: number; anchor: string }[] = [
  { id: 'pazarlik', rank: 1, anchor: 'A_cut_balikpazari' },
  { id: 'duvak', rank: 2, anchor: 'A_cut_kule' },
];

// Specials waiting to be played, in unlock order.
function pending(rank: number): Unlocked[] {
  const list = save.unlocked.filter((u) => !save.done.includes(u.id));
  for (const s of STANDALONE) {
    if (rank >= s.rank && !save.done.includes(s.id) && !list.some((u) => u.id === s.id) && anchorById(s.anchor)) list.push({ id: s.id, shift: -1 });
  }
  return list;
}

// ---------- Places ----------
const placeById = (g: RoadGraph, id: number): Place | undefined => g.places.find((p) => p.id === id);

function regularPlace(g: RoadGraph, slot: string): Place | undefined {
  const r = anchorsByType('regular').find((a) => a.slot === slot);
  const t = r && anchorById(r.target);
  return t && (t.type === 'door' || t.type === 'pickup') ? placeById(g, t.place) : undefined;
}

// The order place closest to a cutscene spot.
function spotPlace(g: RoadGraph, anchorId: string): Place | undefined {
  const a = anchorById(anchorId);
  if (!a) return undefined;
  let best: Place | undefined;
  let bestD = Infinity;
  for (const p of g.places) {
    if (p.kind !== 'home' && p.kind !== 'shop') continue;
    const d = Math.hypot(p.x - a.p[0], p.z - a.p[2]);
    if (d < bestD) [best, bestD] = [p, d];
  }
  return best;
}

// A place of the kind (and shop tag) a normal leg away from `from`: one of the nearest few in range, else the one
// closest to the shortest normal leg.
function legFrom(
  g: RoadGraph, from: Place, kind: 'home' | 'shop', tag: string | null, used: Set<number>, rand: () => number, ok: (p: Place) => boolean = () => true,
): Place | undefined {
  const t = districtTuning();
  const list = g.places
    .filter((p) => p.kind === kind && (!tag || p.shop === tag) && p !== from && !used.has(p.id) && ok(p))
    .map((p) => ({ p, d: g.placeDist(from, p) }))
    .sort((a, b) => a.d - b.d);
  const fit = list.filter((c) => c.d >= t.minDropoff && c.d <= t.deliveryMax).slice(0, NEAR_SHOPS);
  if (fit.length) return fit[Math.floor(rand() * fit.length)].p;
  return list.sort((a, b) => Math.abs(a.d - t.minDropoff) - Math.abs(b.d - t.minDropoff))[0]?.p;
}

const usedPlaces = (ctx: BoardCtx): Set<number> => new Set(ctx.offers.flatMap((o) => [o.pickup.id, o.dropoff.id]));
const itemById = (id: string): ItemDef => ITEMS.find((i) => i.id === id)!;
const itemOf = (v: Visit): ItemDef => (typeof v.item === 'string' ? itemById(v.item) : v.item);

// A story place in another district than the car waits until the car is there (cross-district orders bring it over).
// Unknown district (no areas on the map, or between them) never blocks.
function nearCar(ctx: BoardCtx, p: Place): boolean {
  const at = ctx.graph.sample(ctx.from.edge, ctx.from.t);
  const here = districtAt(at.x, at.z);
  const there = districtAt(p.x, p.z);
  return !here || !there || here === there;
}

// ---------- Offers ----------
function buildRegular(ctx: BoardCtx, r: RegularDef, used: Set<number>): OrderOffer | null {
  const visit = save.visits[r.id];
  const v = r.visits[visit];
  const item = itemOf(v);
  const own = regularPlace(ctx.graph, r.slot);
  if (!own || used.has(own.id) || !nearCar(ctx, own)) return null;
  const other = r.atShop ? legFrom(ctx.graph, own, 'home', null, used, ctx.rand) : legFrom(ctx.graph, own, 'shop', item.shop, used, ctx.rand);
  if (!other) return null;
  const [pickup, dropoff] = r.atShop ? [own, other] : [other, own];
  const offer = buildMissionOffer(ctx.graph, ctx.from, item, pickup, dropoff, ctx.mods, REGULAR_PAY);
  return {
    ...offer, customer: r.label, customerPortrait: r.portrait, mission: { kind: 'regular', regular: r.id, visit },
    ...(v.note ? { note: v.note } : {}),
  };
}

export function regularOffer(ctx: BoardCtx): OrderOffer | null {
  if (ctx.shiftIndex === 0 || ctx.deliveries < 1 || ctx.regularDone || ctx.rand() >= REGULAR_CHANCE) return null;
  const used = usedPlaces(ctx);
  // Least progress first, ties in random order.
  const order = REGULARS.filter((r) => save.visits[r.id] < VISITS)
    .map((r) => ({ r, k: save.visits[r.id] + ctx.rand() * 0.5 }))
    .sort((a, b) => a.k - b.k);
  for (const { r } of order) {
    const o = buildRegular(ctx, r, used);
    if (o) return o;
  }
  return null;
}

function specialPlaces(ctx: BoardCtx, id: SpecialId, used: Set<number>): [Place, Place] | null {
  const g = ctx.graph;
  const free = (p: Place | undefined) => (p && !used.has(p.id) ? p : undefined);
  let pickup: Place | undefined;
  let dropoff: Place | undefined;
  if (id === 'pazarlik') {
    pickup = free(spotPlace(g, 'A_cut_balikpazari'));
    dropoff = pickup && legFrom(g, pickup, 'home', null, used, ctx.rand);
  } else if (id === 'duvak') {
    // The florist is in the tower's district when the map has one there.
    dropoff = free(spotPlace(g, SPECIALS.duvak.arrival.anchor!));
    const district = dropoff && districtAt(dropoff.x, dropoff.z);
    pickup = dropoff && legFrom(g, dropoff, 'shop', SPECIALS.duvak.item.shop, used, ctx.rand, (p) => !district || districtAt(p.x, p.z) === district);
  } else {
    const r = REGULARS.find((d) => d.finale === id)!;
    pickup = free(regularPlace(g, r.slot));
    dropoff = free(spotPlace(g, SPECIALS[id].arrival.anchor!));
  }
  return pickup && dropoff && pickup !== dropoff && nearCar(ctx, pickup) ? [pickup, dropoff] : null;
}

function buildSpecial(ctx: BoardCtx, id: SpecialId, used: Set<number>): OrderOffer | null {
  const s = SPECIALS[id];
  const places = specialPlaces(ctx, id, used);
  if (!places) return null;
  const offer = buildMissionOffer(ctx.graph, ctx.from, s.item, places[0], places[1], ctx.mods, 1, s.timeMul ?? SPECIAL_TIME);
  // Fixed pay ₺180–250 in steps of 10; no tip (stars still count).
  const pay = 180 + Math.floor(ctx.rand() * 8) * 10;
  return { ...offer, baseFare: pay, tipMax: 0, customer: s.customer, customerPortrait: s.portrait, mission: { kind: 'special', special: id } };
}

export function specialOffer(ctx: BoardCtx): OrderOffer | null {
  if (ctx.specialDone) return null;
  const used = usedPlaces(ctx);
  for (const u of pending(ctx.rank)) {
    if (ctx.shiftIndex <= u.shift && ctx.clock01 >= SPECIAL_SAME_SHIFT) continue;
    const o = buildSpecial(ctx, u.id, used);
    if (o) return o;
  }
  return null;
}

// A regular / special order was delivered (any result: a ruined one comes back later).
export function onStoryDelivered(offer: OrderOffer, result: DeliveryResult): void {
  const m = offer.mission;
  if (!m || result.ruined) return;
  if (m.kind === 'regular') {
    if (save.visits[m.regular] !== m.visit) return;
    save.visits[m.regular] = m.visit + 1;
    // The shift adds result.tip to the wallet right after this call.
    result.tip += HATIR_TIP;
    discover('story', `${m.regular}_${m.visit + 1}`);
    const finale = regularDef(m.regular).finale;
    if (m.visit + 1 === VISITS && !save.unlocked.some((u) => u.id === finale)) save.unlocked.push({ id: finale, shift: careerShifts() });
    persist();
  } else if (m.kind === 'special' && !save.done.includes(m.special)) {
    save.done.push(m.special);
    save.unlocked = save.unlocked.filter((u) => u.id !== m.special);
    discover('story', m.special);
    persist();
  }
}

// ---------- Cutscenes ----------
function visitScene(offer: OrderOffer, at: 'pickup' | 'arrival'): CutsceneDef | null {
  const m = offer.mission;
  if (m?.kind !== 'regular') return null;
  const r = regularDef(m.regular);
  const v = r.visits[m.visit];
  if (!v || (at === 'pickup') !== (v.template === 'shopfront')) return null;
  return regularScene(r, m.visit);
}

function regularScene(r: RegularDef, visit: number): CutsceneDef {
  const v = r.visits[visit];
  const role = v.template === 'shopfront' ? 'shopkeeper' : 'customer';
  return { id: `${r.id}_${visit + 1}`, template: v.template, cast: { [role]: r.archetype }, beats: [beat(r.speaker, r.label, v.line, role)] };
}

// Dev console (ui/cutscene.ts __cs): every story cutscene by id, e.g. nermin_1, riza_3, teklif_accept, pazarlik_pickup.
export function devScenes(): Record<string, CutsceneDef> {
  const out: Record<string, CutsceneDef> = {};
  for (const r of REGULARS) r.visits.forEach((_, i) => (out[`${r.id}_${i + 1}`] = regularScene(r, i)));
  for (const id of SPECIAL_ORDER) {
    for (const at of ['accept', 'pickup', 'arrival'] as const) {
      const scene = SPECIALS[id][at];
      if (scene) out[`${id}_${at}`] = { id: `${id}_${at}`, ...scene };
    }
  }
  return out;
}

function specialScene(offer: OrderOffer, at: 'accept' | 'pickup' | 'arrival'): CutsceneDef | null {
  const m = offer.mission;
  if (m?.kind !== 'special') return null;
  const scene = SPECIALS[m.special][at];
  return scene ? { id: `${m.special}_${at}`, ...scene } : null;
}

export function storyAccept(offer: OrderOffer): CutsceneDef | null {
  return specialScene(offer, 'accept');
}

export function storyPickup(order: ActiveOrder): CutsceneDef | null {
  return visitScene(order.offer, 'pickup') ?? specialScene(order.offer, 'pickup');
}

export function storyArrival(order: ActiveOrder): CutsceneDef | null {
  return visitScene(order.offer, 'arrival') ?? specialScene(order.offer, 'arrival');
}

// A regular who sends from their own shop (Rıza): someone else opens the dropoff door.
export function sentByShop(offer: OrderOffer): boolean {
  const m = offer.mission;
  return m?.kind === 'regular' && regularDef(m.regular).atShop;
}

// End-of-shift teaser: a waiting special first, else the next visit of the most advanced regular.
const REGULAR_HINT: Record<RegularId, L10n> = {
  nermin: SPECIALS.torun.hint,
  riza: SPECIALS.mac_gunu.hint,
  sinan: SPECIALS.teklif.hint,
  kemal: SPECIALS.olta.hint,
  eleni: SPECIALS.vapur.hint,
};

export function nextHint(): L10n | null {
  const waiting = pending(career().rank.index)[0];
  if (waiting) return SPECIALS[waiting.id].hint;
  const next = REGULARS.filter((r) => save.visits[r.id] > 0 && save.visits[r.id] < VISITS)
    .sort((a, b) => save.visits[b.id] - save.visits[a.id])[0];
  return next ? REGULAR_HINT[next.id] : null;
}

// Modifiers for the length of a story order: numbers multiply, booleans OR.
export function storyMods(offer: OrderOffer): Partial<ShiftModifiers> {
  return offer.mission?.kind === 'special' && offer.mission.special === 'teklif' ? { lieChanceMul: 1.5 } : {};
}

// Dev console: set story progress, e.g. devStories({ nermin: 3, riza: 2 }) or devStories({ unlocked: ['teklif'] }) or
// devStories({ reset: true }). Unlocked specials show from the next board. Returns the saved state.
export function devStories(state: Partial<Record<RegularId, number>> & { unlocked?: SpecialId[]; done?: SpecialId[]; reset?: boolean }): Save {
  if (state.reset) save = { visits: noVisits(), unlocked: [], done: [] };
  for (const r of REGULARS) if (state[r.id] !== undefined) save.visits[r.id] = visitCount(state[r.id]);
  if (state.done) save.done = state.done.filter(isSpecial);
  if (state.unlocked) save.unlocked = state.unlocked.filter(isSpecial).map((id) => ({ id, shift: -1 }));
  save.unlocked = save.unlocked.filter((u) => !save.done.includes(u.id));
  persist();
  return save;
}
