import type { ActiveOrder, CustomerPortrait, DeliveryResult, ItemDef, L10n, OrderOffer, Place, RoadGraph } from '../types';
import type { CutsceneBeat, CutsceneDef, CutsceneTemplate, RegularId, SpecialId } from './contract';
import type { BoardCtx } from './director';
import { ITEMS, buildMissionOffer } from '../orders';
import { careerShifts, discover } from '../progression';
import { LAST_WEEK, weekView } from '../week';
import { pickRested } from '../jobHistory';
import { readJSON, writeJSON } from '../../storage';
import { anchorById, anchorsByType } from '../../world/tiles/anchors';
import { districtAt } from '../../world/districtMap';
import { districtTuning } from './tuning';

// Regulars (three visits each) and the specials that end their stories. Offers are built with orders.ts
// buildMissionOffer and carry a `mission` tag; the director puts them on the board in place of slot A.
// Each week of the career belongs to one regular (GDD §2.0.3): their visits are spread over its shifts, and once the
// week is reached their finale is the fixed first job of the next one. The last week has no next one before the final
// scene, so its finale is told inside it, in its last shift. A missed week repeats nothing; a visit the player did not
// take is caught up on later boards, before the finale. The other regulars fill in now and then.

const KEY = 'mfh.stories.v2'; // v1: before the weeks; the career starts over with them, and so do the stories
const VISITS = 3;
const WEEK_REGULARS: RegularId[] = ['nermin', 'riza', 'sinan', 'kemal', 'eleni']; // week 1, 2, …
const OTHER_CHANCE = 0.25; // per board without the week's regular; one such visit a shift
const LONG_WAY = 2400; // m, car → pickup → door: a visit further than this waits for a better moment
const FAR_FROM = 0.5; // clock01 from which the week's own visit no longer waits
const FIRST_VISIT_BY = 2; // orders into the career's first shift after which Nermin's first visit is the only job
const AGAIN_GAP = 5; // career shifts before the same regular's comeback visit can return
const REGULAR_PAY = 1.2;
const HATIR_TIP = 30; // ₺ on top of a delivered regular visit
const SPECIAL_TIME = 0.85;
const NEAR_SHOPS = 3; // a regular's pickup shop is one of the nearest few that fit

const l = (tr: string, en: string): L10n => ({ tr, en });
const beat = (speaker: string, label: L10n, line: L10n, role?: string, act?: string): CutsceneBeat =>
  ({ speaker, label, line, ...(role ? { role } : {}), ...(act ? { act } : {}) });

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
const CIRAK = l('Çırak', 'Apprentice');
const NEXT_DOOR = l('Yan esnaf', 'Shop next door');
const PASSERBY = l('Yoldan geçen kız', 'Passer-by');
const KOMSU = l('Komşu', 'Neighbour');
const PINAR = l('Pınar Abla', 'Pınar');
const KEREM = l('Kerem', 'Kerem');

// Items that only a story order carries (not in the board's ITEMS pool).
const special = (id: string, pkg: ItemDef['package'], shop: ItemDef['shop'], art: string, tr: string, en: string): ItemDef =>
  ({ id, name: { tr, en }, icon: `ui/orders/${art}.webp`, package: pkg, shop });

// ---------- Regulars ----------
interface Visit {
  item: string | ItemDef;
  template: CutsceneTemplate;
  line: L10n; // the regular's first beat
  act?: string; // pedRig clip while saying it (phone, angry…)
  more?: CutsceneBeat[]; // the beats after it (other roles: cast)
  cast?: Record<string, string>; // extra roles → ped archetype
  note?: L10n;
}
interface RegularDef {
  id: RegularId;
  slot?: string; // RegularAnchor slot
  anchor?: string; // else a plain door anchor (the map has no regular slot left for a home)
  atShop: boolean; // the regular's place is the pickup (else the dropoff)
  speaker: string;
  label: L10n;
  portrait: CustomerPortrait;
  archetype: string;
  finale?: SpecialId;
  visits: Visit[];
  again: Visit; // after the story: a visit that comes back (the board never runs dry of regulars)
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
        more: [beat('nermin', NERMIN, l('Parası sepette. Üstü kalsın ama sayarım ha.', "The money's in the basket. Keep the change, but I'll count it, mind."), 'customer')],
      },
      {
        item: 'baklava', template: 'door',
        line: l('Gene mi sen? Oh, iyi. Emir baklavayı çok sever, hafta sonu geliyor.', "You again? Oh, good. Emir loves baklava, he's coming at the weekend."),
        more: [beat('nermin', NERMIN, l('Bak, bu Emir. Bu da Emir. Bu da… o da Emir.', "Look, this is Emir. This is Emir too. And this… also Emir."), 'customer', 'phone')],
      },
      {
        item: 'medicine', template: 'door',
        line: l(
          'Tansiyon ilacım bitmiş… Emir aradı, bu hafta da gelemiyormuş. Neyse. Sağ ol evladım.',
          "My blood pressure pills ran out… Emir called, he can't make it this week either. Never mind. Thank you, dear.",
        ),
        more: [beat('nermin', NERMIN, l('Sen gelmesen kapımı çalan yok. Neyse, git hadi, işin var.', "If you didn't come, nobody would knock on my door. Anyway, off you go, you're busy."), 'customer')],
      },
    ],
    again: {
      item: 'pogaca', template: 'door',
      line: l("Emir aradı, 'o kurye abi hâlâ geliyor mu' dedi.", "Emir called. He asked 'is that courier still coming round?'"),
      more: [beat('nermin', NERMIN, l('Geliyor dedim. Geliyorsun di mi?', "I said you are. You are, aren't you?"), 'customer')],
    },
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
        cast: { cirak: 'genc_m' },
        more: [
          beat('student', CIRAK, l('Usta, sen herkese aynısını diyorsun.', 'Boss, you say that to everyone.'), 'cirak'),
          beat('mechanic', RIZA, l('Sus lan eşşoğlu eşek, işine bak!', 'Shut it, you donkey, get back to work!'), 'shopkeeper', 'angry'),
        ],
      },
      {
        item: 'pide', template: 'shopfront',
        line: l('Aa gene mi sen? Hızlısın bak, sevdim. Pazar sana iş var, haberin olsun.', "Oh, you again? You're quick, I like that. I've got a job for you on Sunday, mind."),
        cast: { cirak: 'genc_m' },
        more: [
          beat('student', CIRAK, l('Usta, pazar beni çağırmıştın ama?', 'Boss, you called me in for Sunday, though?'), 'cirak'),
          beat('mechanic', RIZA, l('Seni de çağırdım. İkiniz taşıyacaksınız.', "I called you too. You'll both carry."), 'shopkeeper'),
        ],
      },
      {
        item: 'lahmacun', template: 'shopfront',
        line: l(
          'Pazar maç var. Kırk lahmacun. Kırk! Senin araba kaldırır mı onu? Kaldırır kaldırır.',
          'Match on Sunday. Forty lahmacun. Forty! Can your car even carry that? Course it can.',
        ),
        cast: { cirak: 'genc_m' },
        more: [
          beat('student', CIRAK, l('Usta, kırk tane hamur yok ki bizde.', "Boss, we haven't got forty lots of dough."), 'cirak'),
          beat('mechanic', RIZA, l('Komşudan iste. Benim adımı ver… yok, verme, borcum var.', "Ask next door. Give them my name… no, don't, I owe them."), 'shopkeeper'),
        ],
      },
    ],
    again: {
      item: 'lahmacun', template: 'shopfront', cast: { cirak: 'genc_m' },
      line: l('Bu sefer kırk bir tane koydum, eksik çıkmasın.', "Put forty-one in this time, so none go missing."),
      more: [beat('student', CIRAK, l('Usta, biri benim.', "Boss, one of those is mine."), 'cirak')],
    },
  },
  {
    id: 'sinan', slot: 'regular_2', atShop: false, speaker: 'customer_m', label: SINAN, portrait: 'office', archetype: 'business', finale: 'teklif',
    visits: [
      {
        item: 'bouquet', template: 'door',
        line: l('Kardeşim, sence papatya mı daha romantik, gül mü? …Boş ver, sağ ol.', "Mate, what's more romantic, daisies or roses? …Never mind, thanks."),
        more: [beat('yoldas', YOLDAS, l("Papatya. Gül 'bir şey yaptım, affet' demek.", "Daisies. Roses mean 'I did something, forgive me'."))],
      },
      {
        item: 'cake', template: 'door',
        line: l("Üstüne 'Evlen benimle' yazdırdım. Çok mu? Çok mu ya? Tamam, çok.", "I had 'Marry me' written on top. Too much? Is it too much? OK, it's too much."),
        more: [beat('yoldas', YOLDAS, l('Çok değil. Ama yüzüğü pastanın içine koyma, yutan oluyor.', "It's not. But don't put the ring inside the cake, people swallow them."))],
      },
      {
        item: 'tea_glasses', template: 'door',
        line: l(
          'Yarın annesiyle tanışıyorum. Boş gitmeyeyim dedim. Saçma mı?',
          "I'm meeting her mother tomorrow. Didn't want to turn up empty-handed. Is that silly?",
        ),
        more: [beat('yoldas', YOLDAS, l("Annesi kesin 'ne gerek vardı' der, sonra vitrinin en önüne koyar.", "Her mum will say 'you shouldn't have', then put them right at the front of the cabinet."))],
      },
    ],
    again: {
      item: 'baklava', template: 'door', cast: { elif: 'genc_f' },
      line: l('Kayınvalide bardakları çok sevmiş. Her bayram onlarla çay içiyoruz.', "My mother-in-law loved the glasses. We drink tea from them every holiday."),
      more: [beat('customer_f', ELIF, l('Sen de gel bir gün, annem seni de soruyor.', 'Come over one day too, my mum asks about you.'), 'elif')],
    },
  },
  {
    id: 'kemal', slot: 'regular_k1', atShop: true, speaker: 'grandpa', label: KEMAL, portrait: 'uncle', archetype: 'amca', finale: 'olta',
    visits: [
      {
        item: special('kv_vida', 'normal', 'electronics', 'screws', 'Vida kutusu', 'Box of screws'), template: 'shopfront',
        line: l(
          'Al bakalım evlat, vida bunlar. Sakın dökeyim deme, valla tek tek toplatırım.',
          "Here you go, son, screws. Don't you dare spill them, I swear I'll have you pick them up one by one.",
        ),
        more: [beat('grandpa', KEMAL, l('Pazar balığa gidiyorum. Gelmezsin sen, sizin nesil balığı paketten bilir.', "I'm going fishing on Sunday. You won't come, your lot think fish come in packets."), 'shopkeeper')],
      },
      {
        item: special('kv_pervane', 'heavy', 'electronics', 'propeller', 'Tekne pervanesi', 'Boat propeller'), template: 'shopfront',
        line: l(
          'Pervane bu, oyuncak sanma. Yolda gazlayıp arabayı uçurmaya kalkma, uçmuyor; zamanında ben denedim.',
          "It's a propeller, not a toy. Don't floor it and try to make the car fly, it doesn't; I tried back in the day.",
        ),
        cast: { esnaf2: 'esnaf' },
        more: [
          beat('abi', NEXT_DOOR, l('Kemal Usta, yine mi o hikâye? Arabayı denize sürdü, herkes biliyor!', 'Master Kemal, that story again? He drove the car into the sea, everyone knows!'), 'esnaf2'),
          beat('grandpa', KEMAL, l('Denize değil, iskeleye! Fark var, cahil herif.', 'Not the sea, the pier! There is a difference, you ignoramus.'), 'shopkeeper', 'angry'),
        ],
      },
      {
        item: special('kv_can', 'fragile', 'electronics', 'ship_bell', 'Gemi çanı', "Ship's bell"), template: 'shopfront',
        line: l(
          'Şunu bir götürüver. Gemi çanı bu, yolda çalarsan bütün Karaköy vapur kalkıyor sanır.',
          "Take this one for me. It's a ship's bell, ring it on the way and all of Karaköy will think a ferry is leaving.",
        ),
        note: l("Necmi'nin makarası da gelmiş... Neyse, onu sonra konuşuruz.", "Necmi's reel has come in too... Anyway, we'll talk about that later."),
        more: [beat('grandpa', KEMAL, l("Köprüdeki Necmi'yi bilirsin. Bakarsın bir gün ona da iş çıkar.", "You know Necmi on the bridge. Maybe one day there'll be a job for him too."), 'shopkeeper')],
      },
    ],
    again: {
      item: special('kv_vida', 'normal', 'electronics', 'screws', 'Vida kutusu', 'Box of screws'), template: 'shopfront',
      line: l('Necmi hâlâ bir şey tutamadı. Artık makarayı değil, havayı suçluyor.', "Necmi still hasn't caught a thing. Now he blames the weather, not the reel."),
    },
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
        cast: { kiz: 'genc_f' },
        more: [
          beat('customer_f', PASSERBY, l('Teyzeciğim, bir el sallar mısınız? Çok tatlısınız!', "Auntie, could you give us a wave? You're so sweet!"), 'kiz', 'film'),
          beat('teyze', ELENI, l('Tatlıyım ama bedava değilim kızım. On lira.', "I'm sweet, but I'm not free, love. Ten lira."), 'customer'),
        ],
      },
      {
        item: special('el_lakerda', 'fragile', 'grocer', 'lakerda', 'Lakerda', 'Lakerda (cured bonito)'), template: 'door',
        line: l(
          "Lakerdayı Karaköy'den aldın değil mi? Başka yerinkini ağzıma sürmem, balığa yazık.",
          "You got the lakerda from Karaköy, didn't you? I won't touch anyone else's, it'd be a waste of fish.",
        ),
        more: [beat('teyze', ELENI, l("Dur, koklayayım… Tamam, Karaköy'ün. Karaköy'ün kokusu başkadır.", "Hold on, let me smell it… Right, it's from Karaköy. Karaköy smells different."), 'customer')],
      },
      {
        item: 'medicine', template: 'door',
        line: l(
          "Kız kardeşim Kadıköy'de oturuyor, tam yirmi yıldır dargınız. Niye mi? Vallahi unuttum gitti. Ama ilk adımı o atacak, ben aramam.",
          "My sister lives in Kadıköy, we haven't spoken for twenty years. Why? Honestly, I forgot. But she'll have to take the first step, I'm not calling.",
        ),
        more: [beat('yoldas', YOLDAS, l('Yirmi yıl küs kalınmaz ki. …Kalınıyormuş.', "Nobody stays cross for twenty years. …Apparently they do."))],
      },
    ],
    again: {
      item: 'medicine', template: 'door',
      line: l('Kardeşim kurabiyeyi yemiş! Yirmi yıl sonra! Kutuyu boş geri yollamış.', 'My sister ate the cookies! After twenty years! She sent the box back empty.'),
      more: [beat('teyze', ELENI, l('Bu da bir cevap. Yarın ben arıyorum… belki.', "That's an answer too. Tomorrow I'll call… maybe."), 'customer')],
    },
  },
  {
    id: 'pinar', slot: 'regular_3', atShop: false, speaker: 'customer_f', label: PINAR, portrait: 'woman', archetype: 'genc_f',
    visits: [
      {
        item: 'catfood', template: 'door', cast: { komsu: 'teyze' },
        line: l('Mama geldi mi? Sus, sokağın hepsi duydu şimdi.', "Is that the cat food? Shh, the whole street heard it now."),
        more: [
          beat('teyze', KOMSU, l('Pınar, yine mi mama? Merdivenler kedi dolu, ben nereden geçeyim?', "Pınar, cat food again? The stairs are full of cats, how am I meant to get past?"), 'komsu', 'angry'),
          beat('customer_f', PINAR, l('Sen de onlara bir günaydın de, yol verirler.', "Say good morning to them, they'll let you through."), 'customer'),
        ],
      },
      {
        item: 'cat_litter', template: 'door',
        line: l('Yirmi kilo mu bu? Kedilerin işi bitmiyor, benimki de bitmiyor.', "Twenty kilos? The cats' work never ends, and neither does mine."),
        more: [beat('customer_f', PINAR, l('Kedi sever misin? Sevmesen de biri seni sevdi, arabanın altına girdi bak.', "Do you like cats? Doesn't matter, one likes you, look, it's gone under your car."), 'customer')],
      },
      {
        item: 'cat', template: 'door', cast: { komsu: 'teyze' },
        line: l('Bu da on dördüncü. Adını sen koy.', "That's number fourteen. You name it."),
        more: [
          beat('yoldas', YOLDAS, l('Navigasyon koyalım. Kaybolunca kendi bulur.', "Let's call it Satnav. If it gets lost it'll find its own way."),),
          beat('teyze', KOMSU, l('On dört! Bu apartmana kedi değil, insan lazım Pınar!', "Fourteen! This building needs people, not cats, Pınar!"), 'komsu', 'angry'),
        ],
      },
    ],
    again: {
      item: 'catfood', template: 'door', cast: { komsu: 'teyze' },
      line: l('On beş oldu. Yok, bu son, valla son.', "That's fifteen. No, that's the last, I swear."),
      more: [beat('teyze', KOMSU, l('Geçen ay da son demiştin!', 'You said that last month!'), 'komsu')],
    },
  },
  {
    id: 'kerem', anchor: 'P_30', atShop: false, speaker: 'plaza', label: KEREM, portrait: 'office', archetype: 'business',
    visits: [
      {
        item: 'charger', template: 'door', act: 'phone',
        line: l("Bir saniye, mute'dayım… Değil miyim? Değilmişim. Herkese merhaba, kurye geldi.", "One sec, I'm on mute… Am I not? I'm not. Hi everyone, the courier's here."),
        more: [beat('plaza', KEREM, l('Teşekkürler, harika bir deneyimdi. Feedback olarak yazacağım.', "Thanks, that was a great experience. I'll write it up as feedback."), 'customer')],
      },
      {
        item: 'printer', template: 'door',
        line: l('Şirket evden çalışın dedi, ben de ofisi eve taşıdım.', 'The company said work from home, so I moved the office home.'),
        more: [beat('yoldas', YOLDAS, l('Bi patronu getirmediğin kaldı.', "All that's missing is the boss."))],
      },
      {
        item: 'kunefe', template: 'door', act: 'phone',
        line: l('Sunumdayım, kamera açık! Künefeyi kadrajın dışından ver.', "I'm presenting, camera's on! Pass the künefe from outside the frame."),
        more: [beat('plaza', KEREM, l('Evet arkadaşlar, künefe. Dördüncü çeyrek hedeflerine dönüyorum.', 'Yes, everyone, künefe. Back to the Q4 targets.'), 'customer', 'phone')],
      },
    ],
    again: {
      item: 'pogaca', template: 'door',
      line: l('Terfi aldım! Unvanım değişti, koltuğum aynı.', 'I got promoted! New title, same chair.'),
    },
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
    item: special('sp_borek', 'fragile', 'bakery', 'borek', 'Börek tepsisi', 'Tray of börek'),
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
    item: special('sp_lahmacun40', 'heavy', 'lahmacun', 'lahmacun_stack', "40'lık lahmacun", 'Forty lahmacun'),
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
    item: special('sp_ring', 'fragile', null, 'ring', 'Yüzük kutusu', 'Ring box'),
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
        // between the courier and the rail, side by side as the camera sees them
        { role: 'sinan', dx: -3.9, dz: 0.7, heading: Math.PI, archetype: 'business' },
        { role: 'elif', dx: -5, dz: 0, heading: Math.PI, archetype: 'genc_f' },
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
    item: special('sp_fish', 'fragile', null, 'fish_ice', 'Buzda taze balık', 'Fresh fish on ice'),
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
    item: special('sp_olta', 'fragile', null, 'reel', 'Olta makarası', 'Fishing reel'),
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
    item: special('sp_kurabiye', 'fragile', null, 'cookies', 'Kurabiye kutusu', 'Box of cookies'),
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
    item: special('sp_duvak', 'fragile', 'florist', 'veil', 'Duvak ve gelin buketi', 'Veil and bridal bouquet'),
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
// lastAgain: careerShifts() of each regular's last comeback visit
interface Save { visits: Record<RegularId, number>; done: SpecialId[]; lastAgain: Partial<Record<RegularId, number>> }

const noVisits = (): Record<RegularId, number> => Object.fromEntries(REGULARS.map((r) => [r.id, 0])) as Record<RegularId, number>;

const isSpecial = (v: unknown): v is SpecialId => typeof v === 'string' && SPECIAL_ORDER.includes(v as SpecialId);
const visitCount = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? Math.min(VISITS, Math.max(0, Math.floor(v))) : 0);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  const visits = noVisits();
  for (const r of REGULARS) visits[r.id] = visitCount(v?.visits?.[r.id]);
  const done = Array.isArray(v?.done) ? v.done.filter(isSpecial) : [];
  const lastAgain: Partial<Record<RegularId, number>> = {};
  for (const r of REGULARS) {
    const n = v?.lastAgain?.[r.id];
    if (typeof n === 'number') lastAgain[r.id] = n;
  }
  return { visits, done, lastAgain };
}

let save = read();
const persist = () => writeJSON(KEY, save);

// The week's regular whose visit is due by the end of this shift, or an earlier one's that was never taken.
function dueVisit(): RegularDef | null {
  const { week, shift, shifts } = weekView();
  for (let i = 0; i < Math.min(week, WEEK_REGULARS.length); i++) {
    const due = i === week - 1 ? Math.min(VISITS, Math.ceil((VISITS * shift) / shifts)) : VISITS;
    if (save.visits[WEEK_REGULARS[i]] < due) return regularDef(WEEK_REGULARS[i]);
  }
  return null;
}

// The finale of a regular whose week is over; of the last one, also in the last shift of that week.
const lastShift = (): boolean => {
  const { week, shift, shifts } = weekView();
  return week === LAST_WEEK && shift === shifts;
};
function dueFinale(): SpecialId | null {
  for (const id of WEEK_REGULARS.slice(0, weekView().week - (lastShift() ? 0 : 1))) {
    const { finale } = regularDef(id);
    if (finale && save.visits[id] >= VISITS && !save.done.includes(finale)) return finale;
  }
  return null;
}

// Specials with no regular: they open with a rank, and only where the map has their anchor.
const STANDALONE: { id: SpecialId; rank: number; anchor: string }[] = [
  { id: 'pazarlik', rank: 1, anchor: 'A_cut_balikpazari' },
  { id: 'duvak', rank: 2, anchor: 'A_cut_kule' },
];

// ---------- Places ----------
const placeById = (g: RoadGraph, id: number): Place | undefined => g.openPlaces.find((p) => p.id === id);

function regularPlace(g: RoadGraph, r: RegularDef): Place | undefined {
  const slot = r.slot && anchorsByType('regular').find((a) => a.slot === r.slot);
  const t = anchorById(slot ? slot.target : r.anchor ?? '');
  return t && (t.type === 'door' || t.type === 'pickup') ? placeById(g, t.place) : undefined;
}

// Visit index VISITS is the comeback visit after the story.
const visitOf = (r: RegularDef, i: number): Visit => r.visits[i] ?? r.again;

// The order place closest to a cutscene spot.
function spotPlace(g: RoadGraph, anchorId: string): Place | undefined {
  const a = anchorById(anchorId);
  if (!a) return undefined;
  let best: Place | undefined;
  let bestD = Infinity;
  for (const p of g.openPlaces) {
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
  const list = g.openPlaces
    .filter((p) => p.kind === kind && (!tag || p.shop === tag) && p !== from && !used.has(p.id) && ok(p))
    .map((p) => ({ p, d: g.placeDist(from, p) }))
    .sort((a, b) => a.d - b.d);
  const fit = list.filter((c) => c.d >= t.minDropoff && c.d <= t.deliveryMax).slice(0, NEAR_SHOPS);
  if (fit.length) return pickRested(fit.map((c) => c.p), rand);
  return list.sort((a, b) => Math.abs(a.d - t.minDropoff) - Math.abs(b.d - t.minDropoff))[0]?.p;
}

const usedPlaces = (ctx: BoardCtx): Set<number> => new Set(ctx.offers.flatMap((o) => [o.pickup.id, o.dropoff.id]));
const itemById = (id: string): ItemDef => ITEMS.find((i) => i.id === id)!;
const itemOf = (v: Visit): ItemDef => (typeof v.item === 'string' ? itemById(v.item) : v.item);

// A special without a week waits until the car is in its district (cross-district orders bring it over).
// Unknown district (no areas on the map, or between them) never blocks.
function nearCar(ctx: BoardCtx, p: Place): boolean {
  const at = ctx.graph.sample(ctx.from.edge, ctx.from.t);
  const here = districtAt(at.x, at.z);
  const there = districtAt(p.x, p.z);
  return !here || !there || here === there;
}

// ---------- Offers ----------
// `far`: however long the way is (a long drive rather than a lost story).
function buildRegular(ctx: BoardCtx, r: RegularDef, used: Set<number>, far: boolean): OrderOffer | null {
  const visit = save.visits[r.id];
  const v = visitOf(r, visit);
  const item = itemOf(v);
  const own = regularPlace(ctx.graph, r);
  if (!own || used.has(own.id)) return null;
  const other = r.atShop ? legFrom(ctx.graph, own, 'home', null, used, ctx.rand) : legFrom(ctx.graph, own, 'shop', item.shop, used, ctx.rand);
  if (!other) return null;
  const [pickup, dropoff] = r.atShop ? [own, other] : [other, own];
  const offer = buildMissionOffer(ctx.graph, ctx.from, item, pickup, dropoff, ctx.mods, REGULAR_PAY);
  if (!far && offer.routeLength > LONG_WAY) return null;
  return {
    ...offer, customer: r.label, customerPortrait: r.portrait, mission: { kind: 'regular', regular: r.id, visit },
    ...(v.note ? { note: v.note } : {}),
  };
}

// The only job on the board: a finale that is due on a shift's first board, and Nermin's first visit if the career's
// first shift is well under way without it. The last week's finale also comes later in its shift, once the last visit
// was made there: the final scene follows that evening.
export function fixedOffer(ctx: BoardCtx): OrderOffer | null {
  const finale = dueFinale();
  if (finale) {
    const now = ctx.orders === 0 || (lastShift() && !ctx.specialsDone.includes(finale));
    return now ? buildSpecial(ctx, finale, new Set()) : null;
  }
  const { week, shift } = weekView();
  const first = regularDef(WEEK_REGULARS[0]);
  return week === 1 && shift === 1 && save.visits[first.id] === 0 && ctx.orders >= FIRST_VISIT_BY && ctx.lastRegular !== first.id
    ? buildRegular(ctx, first, new Set(), ctx.clock01 >= FAR_FROM) : null;
}

// Their scene is at the counter, the next stop: not right after another one, while the shift is young.
const tooSoon = (ctx: BoardCtx, r: RegularDef): boolean => ctx.sceneJust && r.atShop && ctx.clock01 < FAR_FROM;

// The week's own visit comes on every board until it is taken, only not right after an order of the same person.
export function weekOffer(ctx: BoardCtx): OrderOffer | null {
  const r = dueVisit();
  // On the first board too: Karaköy is a long drive from where every shift starts.
  const far = ctx.orders === 0 || ctx.clock01 >= FAR_FROM;
  return r && ctx.lastRegular !== r.id && !tooSoon(ctx, r) ? buildRegular(ctx, r, usedPlaces(ctx), far) : null;
}

// Someone else's visit: regulars without a week, and comebacks of stories that are over. Not in the first shift,
// which is Nermin's.
export function otherRegularOffer(ctx: BoardCtx): OrderOffer | null {
  if (ctx.shiftIndex === 0) return null;
  const others = REGULARS.filter((r) => !WEEK_REGULARS.includes(r.id) || (r.finale && save.done.includes(r.finale)));
  if (others.some((r) => ctx.regularsDone.includes(r.id)) || ctx.rand() >= OTHER_CHANCE) return null;
  const used = usedPlaces(ctx);
  const shift = careerShifts();
  // Least progress first, ties in random order; a finished story's comeback visit after those, not every shift.
  const order = others
    .filter((r) => !tooSoon(ctx, r))
    .filter((r) => save.visits[r.id] < VISITS || shift - (save.lastAgain[r.id] ?? -AGAIN_GAP) >= AGAIN_GAP)
    .map((r) => ({ r, k: save.visits[r.id] + ctx.rand() * 0.5 }))
    .sort((a, b) => a.k - b.k);
  for (const { r } of order) {
    const o = buildRegular(ctx, r, used, false);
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
    pickup = free(regularPlace(g, r));
    dropoff = free(spotPlace(g, SPECIALS[id].arrival.anchor!));
  }
  const standalone = STANDALONE.some((s) => s.id === id); // a finale waits for nobody: it is worth the long drive
  return pickup && dropoff && pickup !== dropoff && (!standalone || nearCar(ctx, pickup)) ? [pickup, dropoff] : null;
}

function buildSpecial(ctx: BoardCtx, id: SpecialId, used: Set<number>): OrderOffer | null {
  const s = SPECIALS[id];
  const places = specialPlaces(ctx, id, used);
  if (!places) return null;
  const offer = buildMissionOffer(ctx.graph, ctx.from, s.item, places[0], places[1], ctx.mods, 1, s.timeMul ?? SPECIAL_TIME);
  // Fixed pay ₺240–310 in steps of 10; the tip starts at nothing and is what the road brings.
  const pay = 240 + Math.floor(ctx.rand() * 8) * 10;
  return { ...offer, baseFare: pay, tipStart: 0, customer: s.customer, customerPortrait: s.portrait, mission: { kind: 'special', special: id } };
}

export function specialOffer(ctx: BoardCtx): OrderOffer | null {
  if (ctx.specialsDone.length || ctx.sceneJust) return null; // both open with a scene
  const used = usedPlaces(ctx);
  for (const s of STANDALONE) {
    if (ctx.rank < s.rank || save.done.includes(s.id) || !anchorById(s.anchor)) continue;
    const o = buildSpecial(ctx, s.id, used);
    if (o) return o;
  }
  return null;
}

// A regular / special order was delivered.
export function onStoryDelivered(offer: OrderOffer, result: DeliveryResult): void {
  const m = offer.mission;
  if (!m) return;
  if (m.kind === 'regular') {
    if (save.visits[m.regular] !== m.visit) return;
    // The shift adds result.tip to the wallet right after this call.
    result.tip += HATIR_TIP;
    if (m.visit >= VISITS) {
      save.lastAgain[m.regular] = careerShifts();
      persist();
      return;
    }
    save.visits[m.regular] = m.visit + 1;
    discover('story', `${m.regular}_${m.visit + 1}`);
    persist();
  } else if (m.kind === 'special' && !save.done.includes(m.special)) {
    save.done.push(m.special);
    discover('story', m.special);
    persist();
  }
}

// ---------- Cutscenes ----------
function visitScene(offer: OrderOffer, at: 'pickup' | 'arrival'): CutsceneDef | null {
  const m = offer.mission;
  if (m?.kind !== 'regular') return null;
  const r = regularDef(m.regular);
  if ((at === 'pickup') !== (visitOf(r, m.visit).template === 'shopfront')) return null;
  return regularScene(r, m.visit);
}

function regularScene(r: RegularDef, visit: number): CutsceneDef {
  const v = visitOf(r, visit);
  const role = v.template === 'shopfront' ? 'shopkeeper' : 'customer';
  return {
    id: visit < VISITS ? `${r.id}_${visit + 1}` : `${r.id}_tekrar`, template: v.template, cast: { [role]: r.archetype, ...v.cast },
    beats: [beat(r.speaker, r.label, v.line, role, v.act), ...(v.more ?? [])],
  };
}

// Dev console (ui/cutscene.ts __cs): every story cutscene by id, e.g. nermin_1, riza_3, teklif_accept, pazarlik_pickup.
export function devScenes(): Record<string, CutsceneDef> {
  const out: Record<string, CutsceneDef> = {};
  for (const r of REGULARS) for (let i = 0; i <= VISITS; i++) { const s = regularScene(r, i); out[s.id] = s; }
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

/** The story place the next shift has a job for; `first`: the finale it opens with. */
export function dueStory(g: RoadGraph): { place: Place; first: boolean } | null {
  const finale = dueFinale();
  const r = finale ? REGULARS.find((d) => d.finale === finale) : dueVisit();
  const place = r && regularPlace(g, r);
  return place ? { place, first: !!finale } : null;
}

export interface NextVisit { who: L10n; portrait: CustomerPortrait; visit: number; of: number }
// The regular's visit that waits in the next shift, for the teaser.
export function nextVisit(): NextVisit | null {
  const r = dueVisit();
  return r && { who: r.label, portrait: r.portrait, visit: save.visits[r.id] + 1, of: VISITS };
}

// The finale the next shift opens with, for the teaser; null when that shift starts with an ordinary board.
export function nextHint(): L10n | null {
  const finale = dueFinale();
  return finale && SPECIALS[finale].hint;
}

// Dev console: set story progress, e.g. devStories({ nermin: 3, riza: 2 }), devStories({ done: ['torun'] }) or
// devStories({ reset: true }). What the board offers follows from it and the week. Returns the saved state.
export function devStories(state: Partial<Record<RegularId, number>> & { done?: SpecialId[]; reset?: boolean }): Save {
  if (state.reset) save = { visits: noVisits(), done: [], lastAgain: {} };
  for (const r of REGULARS) if (state[r.id] !== undefined) save.visits[r.id] = visitCount(state[r.id]);
  if (state.done) save.done = state.done.filter(isSpecial);
  persist();
  return save;
}
