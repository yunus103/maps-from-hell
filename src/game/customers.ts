// Customer flavour: names, ticket notes, delivery reactions and worried phone calls.
import type { CustomerPortrait, DeliveryResult, ItemDef, L10n, LoadArrival, ShopTag } from './types';

const same = (s: string): L10n => ({ en: s, tr: s });
const c = (name: L10n, portrait: CustomerPortrait) => ({ name, portrait });

// Portrait = ui/customers/<portrait>_{happy,angry}.png, picked by the name's age/gender feel.
const CUSTOMERS = [
  c(same('Ayşe Hanım'), 'woman'), c(same('Mehmet Bey'), 'uncle'), c({ en: 'Auntie Fatma', tr: 'Fatma Teyze' }, 'aunt'),
  c({ en: 'Uncle Hüseyin', tr: 'Hüseyin Amca' }, 'uncle'), c(same('Zeynep'), 'woman'), c(same('Emre'), 'kid'),
  c(same('Elif'), 'woman'), c(same('Burak'), 'office'), c(same('Selin'), 'woman'), c(same('Murat Abi'), 'uncle'),
  c(same('Cem'), 'kid'), c(same('Deniz'), 'kid'), c(same('Gökhan Bey'), 'office'), c(same('Esra Hanım'), 'woman'),
  c(same('Oğuz'), 'kid'), c(same('Canan Abla'), 'woman'), c(same('Serkan'), 'office'), c(same('Tuğba'), 'woman'),
  c({ en: 'Master Volkan', tr: 'Volkan Usta' }, 'uncle'),
  c({ en: 'Grandpa İbrahim', tr: 'İbrahim Dede' }, 'uncle'), c(same('Berk'), 'kid'), c(same('Melis'), 'woman'),
  c(same('Kerem'), 'office'), c(same('Duygu'), 'woman'), c(same('Hakan Bey'), 'office'), c(same('Sevgi Hanım'), 'aunt'),
  c(same('Yusuf'), 'kid'), c(same('Gizem'), 'woman'), c(same('Barış'), 'office'), c(same('Ozan'), 'kid'),
  c(same('Pınar'), 'woman'), c(same('Erdem'), 'office'), c({ en: 'Auntie Hatice', tr: 'Hatice Teyze' }, 'aunt'),
  c(same('Tarık'), 'office'), c(same('Ceren'), 'woman'), c(same('Levent Bey'), 'office'),
  c(same('Büşra'), 'woman'), c(same('Metin Abi'), 'uncle'), c(same('Ebru Hanım'), 'woman'),
  c({ en: 'Kemal from the 3rd floor', tr: '3. kattan Kemal' }, 'uncle'), c({ en: "The muhtar's nephew", tr: 'Muhtarın yeğeni' }, 'kid'),
  c({ en: 'Building manager Nuri', tr: 'Yönetici Nuri Bey' }, 'uncle'), c({ en: 'Doorman Recep', tr: 'Kapıcı Recep' }, 'uncle'),
  c({ en: 'Anonymous (cat avatar)', tr: 'Anonim (kedi profilli)' }, 'kid'), c({ en: 'Lawyer Sibel', tr: 'Avukat Sibel' }, 'office'),
  c({ en: 'Engin (night owl)', tr: 'Engin (gece kuşu)' }, 'kid'),
];
export const CUSTOMER_NAMES: L10n[] = CUSTOMERS.map((x) => x.name);
const PORTRAITS = new Map(CUSTOMERS.map((x) => [x.name, x.portrait]));
export const portraitOf = (name: L10n): CustomerPortrait | undefined => PORTRAITS.get(name);

export const NOTES: L10n[] = [
  { en: 'Ring twice, the dog is asleep.', tr: 'Zile iki kere bas, köpek uyuyor.' },
  { en: "Don't ring! The baby just fell asleep.", tr: 'Zile basma! Bebek daha yeni uyudu.' },
  { en: 'Third floor, no elevator. Sorry.', tr: 'Üçüncü kat, asansör yok. Kusura bakma.' },
  { en: 'Leave it with the doorman. He knows.', tr: 'Kapıcıya bırak, o bilir.' },
  { en: "Call when you arrive. I won't answer, but call.", tr: 'Gelince ara. Açmam ama ara.' },
  { en: 'The green door. No, the other green door.', tr: 'Yeşil kapı. Yok, öbür yeşil kapı.' },
  { en: "Bring it up quietly, I'm hiding it from my wife.", tr: 'Sessizce getir, eşimden saklıyorum.' },
  { en: "Please hurry, I'm starving.", tr: 'Ne olur acele et, açlıktan ölüyorum.' },
  { en: "Don't trust the GPS. The street is behind the mosque.", tr: "GPS'e güvenme. Sokak caminin arkasında." },
  { en: 'Bring change for a 200.', tr: "200'lüğe bozuk getir." },
  { en: "If my mom answers, you're my friend from school.", tr: 'Annem açarsa okuldan arkadaşımsın.' },
  { en: 'Say hi to the cat on the stairs.', tr: 'Merdivendeki kediye selam söyle.' },
  { en: "Don't park in front of the garage, Uncle Necati gets angry.", tr: 'Garajın önüne park etme, Necati Amca kızıyor.' },
  { en: "The door number fell off. It's the one with the satellite dishes.", tr: 'Kapı numarası düştü. Çanak antenli bina.' },
  { en: 'Knock softly, the neighbour complains.', tr: 'Kapıyı yavaş çal, komşu şikâyet ediyor.' },
  { en: "I'm in the park across the street. Wave.", tr: 'Karşıdaki parktayım. El salla.' },
  { en: 'The last courier got lost. Please be better.', tr: 'Önceki kurye kayboldu. Lütfen daha iyi ol.' },
  { en: 'Five stars if you smile.', tr: 'Gülümsersen beş yıldız.' },
  { en: 'I tipped in advance. Just kidding.', tr: 'Bahşişi peşin verdim. Şaka şaka.' },
  { en: 'The intercom is broken. Shout "Deliveryyy!"', tr: 'Diyafon bozuk. "Siparişşş!" diye bağır.' },
  { en: 'My name is on the bell, but misspelled.', tr: 'Zilde adım yazıyor ama yanlış yazılmış.' },
  { en: "Don't take the shortcut through the market. Trust me.", tr: 'Pazarın içinden kestirme yapma. Bana güven.' },
  { en: 'Wipe your shoes.', tr: 'Ayakkabılarını sil.' },
  { en: "I'm watching you on the map. Every turn.", tr: 'Seni haritadan izliyorum. Her dönüşü.' },
  { en: "Please don't honk, grandma has a weak heart.", tr: 'Korna çalma, babaannemin kalbi var.' },
  { en: 'Bring napkins. Bring ten napkins.', tr: 'Peçete getir. On tane peçete getir.' },
  { en: 'Our street is on the map but not in real life. Good luck.', tr: 'Sokağımız haritada var ama gerçekte yok. Kolay gelsin.' },
  { en: 'Come up, the tea is ready.', tr: 'Yukarı gel, çay demlendi.' },
  { en: 'If no one answers, knock on the window.', tr: 'Kimse açmazsa cama vur.' },
  { en: "Today is my birthday. No pressure.", tr: 'Bugün doğum günüm. Baskı yok.' },
  { en: "Avoid the street with the stairs. Your car won't fit.", tr: 'Merdivenli sokağa girme. Araba sığmaz.' },
  { en: 'My dad is paying. He will also complain.', tr: 'Babam ödeyecek. Söylenecek de.' },
  { en: 'Hurry, the match starts soon.', tr: 'Acele et, maç başlamak üzere.' },
  { en: "Don't let the neighbour's kid see it. He'll want some.", tr: 'Komşunun çocuğu görmesin, ister.' },
  { en: "I'm on a video call. Just leave it at the door.", tr: 'Görüntülü toplantıdayım. Kapıya bırak.' },
  { en: 'Second building after the bakery. Or the third.', tr: 'Fırından sonraki ikinci bina. Ya da üçüncü.' },
  { en: 'The dog is friendly. Mostly.', tr: 'Köpek uysaldır. Genelde.' },
  { en: 'I gave the last courier one star. He knows why.', tr: 'Son kuryeye bir yıldız verdim. Nedenini o biliyor.' },
  { en: 'Use the back entrance, they are painting the front.', tr: 'Arka kapıdan gel, önü boyanıyor.' },
  { en: 'YOLDAŞ sent the last courier into the sea. Be careful.', tr: 'YOLDAŞ önceki kuryeyi denize yolladı. Dikkat et.' },
  { en: "Don't talk to my aunt, she will feed you.", tr: 'Teyzemle konuşma, seni doyurur.' },
  { en: "I'll lower a basket from the balcony.", tr: 'Balkondan sepet sarkıtacağım.' },
  { en: 'Gate code: 1987. Classic.', tr: 'Bahçe kapısı şifresi: 1987. Klasik.' },
  { en: 'The neighbours are nosy. Act natural.', tr: 'Komşular meraklı. Doğal davran.' },
  { en: "Third time I'm ordering this. Third time's the charm.", tr: 'Üçüncü kez sipariş ediyorum. Üçüncüde olur.' },
];

// Item-specific notes (keyed by ItemDef.id) are preferred over the generic ones. Passenger items always get one.
export const ITEM_NOTES: Record<string, L10n[]> = {
  doner: [
    { en: 'Extra sauce, no onions. Okay, some onions.', tr: 'Bol soslu, soğansız. Tamam, biraz soğan.' },
    { en: "If it's cold, I'll know.", tr: 'Soğuk gelirse anlarım.' },
  ],
  lahmacun: [
    { en: 'Lemon and parsley on the side, please.', tr: 'Limon ve maydanoz ayrı olsun.' },
    { en: 'Two for me, zero for my brother.', tr: 'İkisi benim, kardeşime sıfır.' },
  ],
  pide: [
    { en: 'Sliced, please. Grandpa has no teeth.', tr: 'Dilimli olsun. Dedemin dişi yok.' },
    { en: 'Cheese, mince, mixed. All of them.', tr: 'Kaşarlı, kıymalı, karışık. Hepsinden.' },
  ],
  adana: [{ en: 'Spicy. No, spicier.', tr: 'Acılı. Yok, daha acılı.' }],
  simit: [
    { en: 'Breakfast is getting cold. Well, the tea is.', tr: 'Kahvaltı soğuyor. Yani çay soğuyor.' },
    { en: "Don't feed the seagulls on the way.", tr: 'Yolda martılara verme.' },
  ],
  pogaca: [{ en: 'Cheese ones only. Olive ones are a betrayal.', tr: 'Sadece peynirli. Zeytinli ihanettir.' }],
  groceries: [
    { en: "Don't squash the tomatoes.", tr: 'Domatesleri ezme.' },
    { en: "If they're out of bread, bring bread anyway.", tr: 'Ekmek kalmadıysa yine de ekmek getir.' },
  ],
  bouquet: [
    { en: "It's an apology. A big one.", tr: 'Özür buketi. Büyük bir özür.' },
    { en: "Don't tell her who sent it.", tr: 'Kimin gönderdiğini söyleme.' },
  ],
  catfood: [
    { en: 'The cat ordered this. I just paid.', tr: 'Bunu kedi sipariş etti. Ben sadece ödedim.' },
    { en: "Pamuk hasn't eaten in twenty minutes.", tr: 'Pamuk yirmi dakikadır bir şey yemedi.' },
  ],
  birdseed: [{ en: 'For Maviş. She sings when it arrives.', tr: 'Maviş için. Gelince şarkı söyler.' }],
  charger: [{ en: "My phone is at 1%. I'm writing this at 1%.", tr: "Telefonum %1. Bunu %1'le yazıyorum." }],
  phone_case: [{ en: "Pink with glitter. Don't judge.", tr: 'Simli pembe. Yargılama.' }],
  school_supplies: [
    { en: "Homework is due tomorrow morning. Don't ask.", tr: 'Ödev yarın sabah teslim. Sorma.' },
    { en: 'Blue folder, not red. Red is bad luck.', tr: 'Mavi dosya, kırmızı değil. Kırmızı uğursuz.' },
  ],
  cake: [
    { en: "It's a surprise! Don't ring!", tr: 'Sürpriz! Zile basma!' },
    { en: 'The candles are inside. Do not light them.', tr: 'Mumlar içinde. Sakın yakma.' },
  ],
  wedding_cake: [
    { en: 'The wedding starts in an hour. The cake is the guest of honour.', tr: 'Düğün bir saat sonra. Pasta baş misafir.' },
    { en: 'Four tiers. Four. Please.', tr: 'Dört kat. Dört. Lütfen.' },
  ],
  eggs: [
    { en: 'My mother counts them.', tr: 'Annem sayar.' },
    { en: 'If one breaks, the whole building hears about it.', tr: 'Biri kırılırsa bütün apartman duyar.' },
  ],
  fish: [
    { en: 'His name is Bulut. Be gentle.', tr: 'Adı Bulut. Nazik ol.' },
    { en: 'Bulut gets carsick.', tr: "Bulut'u araba tutuyor." },
  ],
  cat: [
    { en: "He bites. He's a good boy, but he bites.", tr: 'Isırır. İyi çocuktur ama ısırır.' },
    { en: "Don't make eye contact with Paşa.", tr: "Paşa'yla göz göze gelme." },
  ],
  parrot: [
    { en: 'His name is Coco. He repeats whatever he hears.', tr: 'Adı Limon. Ne duyarsa tekrar eder.' },
    { en: "Don't swear near him. He learns fast.", tr: 'Yanında küfür etme. Çabuk kapar.' },
  ],
  tea_glasses: [{ en: "Grandma's set. Six glasses, six saucers.", tr: 'Babaannemin takımı. Altı bardak, altı tabak.' }],
  phone: [
    { en: "Don't open it. I'll know.", tr: 'Açma. Anlarım.' },
    { en: 'No screen protector yet. Careful.', tr: 'Ekran koruyucusu yok. Dikkat.' },
  ],
  vase_flowers: [{ en: "Crystal vase. My mother-in-law's. God help us.", tr: 'Kristal vazo. Kaynanamın. Allah yardımcımız olsun.' }],
  baklava: [
    { en: 'Do not tilt. The syrup goes everywhere.', tr: 'Eğme. Şerbeti her yere akar.' },
    { en: 'If a slice is missing, I will count.', tr: 'Bir dilim eksikse sayarım.' },
  ],
  tv: [{ en: "The final is tonight. Don't scratch it.", tr: 'Final bu akşam. Çizme.' }],
  icecream: [
    { en: "Hurry, it's 35 degrees outside!", tr: 'Acele et, dışarısı 35 derece!' },
    { en: "Pistachio. If it melts, it's soup.", tr: 'Fıstıklı. Erirse çorba olur.' },
  ],
  maras: [{ en: "The ice cream man said it doesn't melt. Let's see.", tr: 'Dondurmacı erimez dedi. Bakalım.' }],
  medicine: [
    { en: 'Grandma is waiting.', tr: 'Babaannem bekliyor.' },
    { en: 'Cough syrup. Cough cough. Hurry.', tr: 'Öksürük şurubu. Öhö öhö. Acele et.' },
  ],
  formula: [{ en: 'The baby is crying. The neighbours are crying.', tr: 'Bebek ağlıyor. Komşular da ağlıyor.' }],
  documents: [
    { en: 'The notary closes at five. Sharp.', tr: 'Noter beşte kapanıyor. Tam beşte.' },
    { en: 'Sign nothing on the way.', tr: 'Yolda hiçbir şey imzalama.' },
  ],
  iskender: [
    { en: 'The butter on top must still be sizzling.', tr: 'Üstündeki tereyağı cızırdamalı.' },
    { en: 'Cold İskender is a crime.', tr: 'Soğuk İskender suçtur.' },
  ],
  kunefe: [{ en: "The cheese must stretch. That's the rule.", tr: 'Peynir uzamalı. Kural bu.' }],
  watermelon: [
    { en: 'Knock on it first. If it sounds wrong, bring another.', tr: 'Önce tıklat. Sesi kötüyse başkasını getir.' },
    { en: 'Fifth floor. The elevator is decorative.', tr: 'Beşinci kat. Asansör süs.' },
  ],
  water_jug: [
    { en: 'One jug. For now.', tr: 'Bir damacana. Şimdilik.' },
    { en: 'Leave it at the door, my back hurts.', tr: 'Kapıya bırak, belim ağrıyor.' },
  ],
  rice: [{ en: 'For the wedding pilaf. Five hundred guests.', tr: 'Düğün pilavı için. Beş yüz kişilik.' }],
  washing_machine: [
    { en: 'The old one flooded the downstairs neighbour. Hurry.', tr: 'Eskisi alt komşuyu su bastı. Acele et.' },
    { en: 'Fourth floor, narrow stairs. Good luck.', tr: 'Dördüncü kat, merdiven dar. Kolay gelsin.' },
  ],
  cat_litter: [{ en: "Urgent. Very urgent. Don't ask why.", tr: 'Acil. Çok acil. Nedenini sorma.' }],
  printer: [{ en: 'It jams on Mondays. Today is Monday.', tr: 'Pazartesileri kâğıt sıkıştırıyor. Bugün pazartesi.' }],
  ficus: [
    { en: 'His name is Fikret. He has seen things.', tr: 'Adı Fikret. Çok şey gördü.' },
    { en: "Don't let the leaves fall. He's sensitive.", tr: 'Yaprakları dökülmesin. Hassastır.' },
  ],
  p_teyze: [
    { en: 'To the bazaar, son. Not too fast.', tr: 'Pazara oğlum. Çok hızlı değil.' },
    { en: 'I know a shortcut. Trust your auntie.', tr: 'Ben kestirme biliyorum. Teyzene güven.' },
  ],
  p_abi: [
    { en: 'Turn the music up, abi. And drift.', tr: 'Müziği aç abi. Bir de kaydır.' },
    { en: "Don't go straight. Straight is boring.", tr: 'Düz gitme abi. Düz sıkıcı.' },
  ],
  p_plaza: [
    { en: 'Meeting in six minutes. Go, go, go.', tr: 'Altı dakikaya toplantı. Bas, bas, bas.' },
    { en: "I'm on a call. Don't talk. Drive faster.", tr: 'Telefondayım. Konuşma. Hızlı sür.' },
  ],
  p_tourist: [
    { en: 'The famous Bosphorus, please? Is close, yes?', tr: 'The famous Bosphorus, please? Is close, yes?' },
    { en: 'My guidebook says turn left at the pigeon.', tr: 'My guidebook says turn left at the pigeon.' },
  ],
  p_grandpa: [
    { en: 'I know the way. Nothing has changed since 1987.', tr: "Yolu bilirim. 1987'den beri hiçbir şey değişmedi." },
    { en: 'Take the tram road. What do you mean, there is no tram?', tr: 'Tramvay yolundan git. Ne demek tramvay yok?' },
  ],
  p_bride: [
    { en: 'The wedding started ten minutes ago!', tr: 'Düğün on dakika önce başladı!' },
    { en: 'Mind the dress! Mind the dress!', tr: 'Gelinliğe dikkat! Gelinliğe!' },
  ],
  p_student: [
    { en: "Exam in twenty minutes. I haven't slept.", tr: 'Yirmi dakikaya sınav var. Hiç uyumadım.' },
    { en: 'Wake me up when we get there.', tr: 'Varınca uyandır.' },
  ],
  p_sleeper: [
    { en: 'Twelve hours on my feet. Easy on the horn.', tr: 'On iki saat ayaktaydım. Kornaya basma, yeter.' },
    { en: 'Home, please. If I snore, let me.', tr: 'Eve lütfen. Horlarsam elleme.' },
  ],
};

type CustomerVoice = 'customer_f' | 'customer_m';
type VoicedLine = L10n & { voice: CustomerVoice; hot?: true }; // hot: only for food that comes hot
const f = (l: L10n): VoicedLine => ({ ...l, voice: 'customer_f' });
const m = (l: L10n): VoicedLine => ({ ...l, voice: 'customer_m' });

const HOT_SHOPS = new Set<ShopTag | null>(['kebab', 'lahmacun']);
const HOT_BAKES = new Set(['simit', 'pogaca', 'vj_ct_simit', 'sp_borek']);
const isHot = (item: ItemDef): boolean => HOT_SHOPS.has(item.shop) || HOT_BAKES.has(item.id);

type ReactionKey = 'fast' | 'late' | 'battered' | 'mess' | 'heavy' | 'heavyBattered' | 'ok';

// Door lines (every delivery). Each category has both voices: a customer only says lines of their own voice.
export const CUSTOMER_LINES: Record<ReactionKey, VoicedLine[]> = {
  fast: [
    f({ en: 'Whoa, that was quick!', tr: 'Oha, ne çabuk geldin!' }),
    f({ en: 'I literally just placed the order.', tr: 'Daha siparişi yeni vermiştim ya.' }),
    { ...m({ en: 'Respect, still piping hot.', tr: 'Helal olsun, sıcak sıcak.' }), hot: true },
    m({ en: "You're the king, thanks.", tr: 'Kral adamsın, sağ ol.' }),
    f({ en: 'What, were you waiting outside my door?', tr: 'Hayırdır, kapının önünde mi bekliyordun?' }),
    m({ en: 'All good, have a good shift.', tr: 'Tamamdır, iyi çalışmalar.' }),
    m({ en: 'Thanks abi, good luck out there.', tr: 'Sağ ol abi, hayırlı işler.' }),
  ],
  late: [
    m({ en: "Bro, where were you? I've been at the window for half an hour.", tr: 'Kardeşim neredesin ya, yarım saattir camdayım.' }),
    f({ en: 'I was just about to order again.', tr: 'Ben de tam yeniden sipariş verecektim.' }),
    m({ en: 'Did you walk here, abi?', tr: 'Yürüyerek mi geldin abi?' }),
    f({ en: "The app kept saying 'two minutes'. Some two minutes.", tr: "Uygulama 'iki dakika' deyip duruyordu, iki dakika bu mu?" }),
    f({ en: "Well, you're here. Better late than never.", tr: 'Neyse, geldin ya. Geç olsun güç olmasın.' }),
  ],
  battered: [
    f({ en: 'Why is it all bent like this?', tr: 'Bu niye böyle yamulmuş?' }),
    m({ en: 'Did you hold the box upside down, abi?', tr: 'Kutuyu ters mi tuttun abi?' }),
    f({ en: "It didn't look like this in the photo...", tr: 'Fotoğrafta böyle değildi ama...' }),
  ],
  mess: [
    f({ en: 'What is this? Is this what I ordered?', tr: 'Bu ne ya? Ben bunu mu sipariş ettim?' }),
    m({ en: "Abi, it's all mixed up inside. What am I supposed to do with this?", tr: 'Abi bunun içi karışmış, ne yapacağım ben bunu?' }),
    m({ en: "Fine, I'm giving you your rating. Guess how many.", tr: 'Tamam, puanını veriyorum. Tahmin et kaç.' }),
  ],
  heavy: [
    f({ en: "Could you just carry it upstairs? The lift's broken.", tr: 'Şunu bir yukarı çıkarıversen? Asansör bozuk da.' }),
    m({ en: 'Oh, thanks. My back gave out anyway.', tr: 'Oh be, sağ ol. Belim tutuldu zaten.' }),
    f({ en: "Leave it by the door, my son will carry it in when he's back.", tr: 'Kapının önüne bırak, oğlan gelince taşır.' }),
  ],
  heavyBattered: [
    m({ en: 'Why is it rattling now?', tr: 'Bu niye tıkırdıyor şimdi?' }),
    f({ en: 'The corner of this is all caved in.', tr: 'Köşesi göçmüş bunun ya.' }),
  ],
  ok: [
    f({ en: 'Thanks, take it easy.', tr: 'Sağ ol, kolay gelsin.' }),
    f({ en: "Thanks. I already paid by card, right?", tr: 'Eline sağlık. Kartla ödedim zaten, değil mi?' }),
    m({ en: 'All good, have a good shift.', tr: 'Tamamdır, iyi çalışmalar.' }),
    m({ en: 'Thanks abi, good luck out there.', tr: 'Sağ ol abi, hayırlı işler.' }),
  ],
};

// The load's own words, by item id, else by kind of load (LoadSoul). {n} = what is left of it.
export const ITEM_LINES: Record<string, Partial<Record<LoadArrival | 'late', VoicedLine[]>>> = {
  eggs: {
    fine: [
      f({ en: 'Thirty. I counted. Well done.', tr: 'Saydım, otuz. Helal olsun valla.' }),
      m({ en: 'Not one broken? Did you carry them on your lap?', tr: 'Hiç kırık yok ya! Kucağında mı getirdin bunları?' }),
    ],
    battered: [
      f({ en: '{n} eggs. Enough for an omelette.', tr: '{n} yumurta kalmış. Neyse, omlete yeter.' }),
      m({ en: '{n} eggs. Did the rest hatch and walk off?', tr: '{n} yumurta var burda. Gerisini yolda mı yedin?' }),
    ],
    mess: [
      f({ en: 'I ordered thirty eggs and got menemen.', tr: 'Otuz yumurta istedim, menemen gelmiş.' }),
      m({ en: 'You started the omelette without me.', tr: 'Abi sen omleti yolda yapmışsın ya.' }),
    ],
  },
  glasses: {
    fine: [
      f({ en: 'All six. Come in, have a tea then.', tr: 'Aa, altısı da sağlam. Gel bi çay iç madem.' }),
      m({ en: 'Listen to that ring. Not a single crack.', tr: 'Hiçbirinde çatlak yok. Eline sağlık usta.' }),
    ],
    battered: [
      f({ en: "{n} glasses. We'll invite fewer guests.", tr: '{n} bardak kalmış. Neyse, idare ederiz.' }),
      m({ en: "{n} glasses left. I didn't like the brother-in-law anyway.", tr: '{n} bardak mı kaldı? Kayınçoya su veririz artık.' }),
    ],
    mess: [
      f({ en: "Broken glass brings luck, they say. We'll win the lottery.", tr: 'Hepsi kırılmış ya! Nazar çıktı diyelim bari.' }),
      m({ en: "We'll take turns drinking tea, then.", tr: 'Bu ne kardeşim, sırayla mı içelim çayı?' }),
    ],
  },
  vase: {
    fine: [f({ en: 'Not a scratch. My mother-in-law will have nothing to say.', tr: 'Çizik bile yok! Kaynanam çatlayacak şimdi.' })],
    battered: [
      f({ en: "I'll turn the cracked side to the wall.", tr: 'Çatlamış ya. O tarafını duvara çeviririm artık.' }),
      m({ en: "There's a crack in it. We'll say it's the design.", tr: 'Çatlak var bunda. Deseni böyle derim artık.' }),
    ],
    mess: [
      f({ en: 'The flowers are fine. The vase is a puzzle.', tr: 'Çiçekler duruyor da vazo nerede?' }),
      m({ en: "It holds flowers. Water, I don't know.", tr: 'Bu su tutmaz ki artık.' }),
    ],
  },
  phone: {
    fine: [m({ en: 'Spotless. I scratched the last one myself on day one.', tr: 'Tertemiz gelmiş, sağ ol kardeşim. Bunu da düşürmem inşallah.' })],
    battered: [
      f({ en: 'A crack on day one. A new record.', tr: 'Daha kutudan çıkmadan çatlamış ya!' }),
      m({ en: "It came pre-cracked. Saves me the trouble.", tr: 'Çatlak gelmiş bu. Neyse, ben de düşürecektim zaten.' }),
    ],
    mess: [
      f({ en: 'Is this a screen or a spider web?', tr: 'Bu ne ya, örümcek ağı gibi olmuş ekran.' }),
      m({ en: 'It rings, I just cannot see who it is.', tr: 'Çalıyo ama kim arıyo göremiyorum.' }),
    ],
  },
  tv: {
    fine: [m({ en: "It's on already? What's the score?", tr: 'Bu açık mı geldi ya? Maç kaç kaç?' })],
    battered: [
      f({ en: "The crack runs right through the goal.", tr: 'Çatlak tam kalenin üstünde ya! Golü nasıl göreceğiz?' }),
      m({ en: "There's a line on it. We'll call it offside.", tr: 'Bi çizgi var bunda. Ofsayt çizgisi mi bu?' }),
    ],
    mess: [
      f({ en: "I can see eleven screens. One match, eleven screens.", tr: 'Paramparça bu ya! Dizim başlayacaktı!' }),
      m({ en: "We'll listen to the final on the radio, then.", tr: 'Bu gitmiş kardeşim. Radyodan dinleriz artık maçı.' }),
    ],
  },
  fish: {
    fine: [
      f({ en: 'Bulut! Are you okay, buddy?', tr: 'Bulut! İyi misin oğlum?' }),
      m({ en: 'Bulut! Who called you Nurettin?', tr: 'Bulut! Gel oğlum gel! Nurettin kim ya?' }),
    ],
    battered: [
      m({ en: "Bulut's not right anymore, look at the way he's staring.", tr: "Bulut'un ayarları kaçmış, bak nasıl bakıyor." }),
      f({ en: "Bulut's a bit dizzy. So am I.", tr: "Bulut'un başı dönmüş, yan yan yüzüyor bu." }),
    ],
    mess: [
      f({ en: 'Quick, water! Bulut is standing up!', tr: 'Su getirin çabuk! Bulut susuz kalmış!' }),
      m({ en: "Half a glass of water. Bulut came on foot, basically.", tr: 'Bu kadarcık suyla nasıl durdu bu balık ya?' }),
    ],
  },
  cat: {
    fine: [
      f({ en: "Paşa's purring? He's never purred at me.", tr: 'Paşa mırlıyor mu o? Bana bir gün mırlamadı nankör.' }),
      m({ en: 'Paşa likes you. He likes nobody.', tr: 'Paşa seni sevmiş. Hayret, kimseyi sevmez o.' }),
    ],
    battered: [
      f({ en: "What did you do to Paşa? He's holding a grudge.", tr: "Ne yaptın sen Paşa'ya? Küsmüş bu." }),
      m({ en: "Paşa's a bit tense. Don't put your hand in.", tr: 'Paşa gergin biraz. Sakın elini uzatma.' }),
    ],
    mess: [
      f({ en: "Paşa's memorised your plate, be careful.", tr: 'Paşa sana çok fena bakıyor, arkanı dönme bence.' }),
      m({ en: 'Leave the carrier and run, abi.', tr: 'Abi bırak kafesi kaç!' }),
    ],
  },
  parrot: {
    fine: [
      f({ en: "He's learned a new word. Who taught you that, Coco?", tr: 'Aa, yeni laf öğrenmiş bu! Kim öğretti sana Limon?' }),
      m({ en: "Why does he keep saying 'turn left, dear'?", tr: 'Bu niye sürekli sola dön canım diyo?' }),
    ],
    battered: [
      f({ en: "Coco learned to swear. In twenty minutes!", tr: 'Limon küfür öğrenmiş! Yirmi dakikada ne yaptın buna?' }),
      m({ en: 'A few feathers short. And his language is a disgrace.', tr: 'Tüyü dökülmüş, ağzı da bozulmuş bunun.' }),
    ],
    mess: [
      f({ en: "He just called me 'man'. My own bird.", tr: 'Bana lan dedi! Kendi kuşum bana lan dedi ya!' }),
      m({ en: "Is this a parrot or a plucked chicken?", tr: 'Abi bu papağan mı, yolunmuş tavuk mu?' }),
    ],
  },
  tiers: {
    fine: [
      f({ en: 'Four tiers, all standing. The bride is crying with joy.', tr: 'Dört kat da duruyor! Gelin sevinçten ağlayacak valla.' }),
      m({ en: 'Four tiers! Even our building is not this straight.', tr: 'Dümdüz gelmiş ya. Bizim apartman bu kadar düz değil.' }),
    ],
    battered: [
      f({ en: "One tier short. The bride's side can skip cake.", tr: 'Bir kat eksik bu. Kız tarafına demeyin sakın.' }),
      m({ en: 'Where are the bride and groom? Eloped?', tr: 'Üstündeki gelinle damat nerde? Kaçtılar mı?' }),
    ],
    mess: [
      f({ en: 'We ordered four floors, you brought a bungalow.', tr: 'Dört katlı dedik, gecekondu gelmiş.' }),
      m({ en: "It's shorter than the groom now.", tr: 'Bu ne ya, damattan kısa kalmış.' }),
    ],
  },
  cone: {
    fine: [
      f({ en: "It hasn't melted! Did you fly?", tr: 'Hiç erimemiş! Uçtun mu sen?' }),
      m({ en: 'Still standing. Good man.', tr: 'Taş gibi duruyo be. Adamsın.' }),
    ],
    battered: [
      f({ en: "It's leaning a bit. I'll eat from that side.", tr: 'Yana yatmış biraz. Olsun, oradan başlarım.' }),
      m({ en: 'Give it here quick, quick, quick!', tr: 'Ver abi çabuk ver, akıyo!' }),
    ],
    mess: [
      m({ en: 'I ordered ice cream and you brought soup.', tr: 'Dondurma diye çorba getirmişsin.' }),
      f({ en: 'The cone is lovely. Where is the ice cream?', tr: 'Külah gelmiş de dondurması nerede bunun?' }),
    ],
  },
  melon: {
    fine: [
      m({ en: '(knocks) Hear that? Perfect.', tr: 'Şuna bi vur bak, tam olmuş bu.' }),
      f({ en: "It's bigger than my kid. Thanks.", tr: 'Ay bu bizim oğlandan büyük! Sağ ol canım.' }),
    ],
    battered: [
      m({ en: 'It has a bruise. Did it fight someone?', tr: 'Morarmış bunun bi tarafı. Kiminle kavga etti bu?' }),
      f({ en: "It's gone flat on one side. At least it won't roll.", tr: 'Bir tarafı ezilmiş ama olsun, içi sağlamdır.' }),
    ],
    mess: [
      f({ en: 'You brought watermelon juice. Is there a straw?', tr: 'Bunun suyu çıkmış, pipetle mi içeceğiz?' }),
      m({ en: 'Sliced it on the way too. Full service.', tr: 'Kesip de getirmişsin abi, zahmet etmeseydin.' }),
    ],
  },
  machine: {
    fine: [f({ en: 'Why is it warm? Did you do a wash on the way?', tr: 'Bu niye sıcak ya? Yolda çamaşır mı yıkadın?' })],
    battered: [
      f({ en: "A dent. I'll put a doily on it.", tr: 'Köşesi göçmüş. Üstüne örtü örterim, olur biter.' }),
      m({ en: 'It rattles. The old one rattled too.', tr: 'Bi şey tıkırdıyo içinde. Eskisi de böyleydi gerçi.' }),
    ],
    mess: [
      f({ en: 'Does this wash clothes or eat them?', tr: 'Bu çamaşırı yıkamaz artık, yer.' }),
      m({ en: 'The drum is at the front, the door is at the back.', tr: 'Kapağı bi yerde, tamburu bi yerde. Koy şuraya, yaparız bi şey.' }),
    ],
  },
  printer: {
    fine: [m({ en: "There's a page in it. 'Secret', it says. Yours?", tr: 'İçinden kâğıt çıktı, gizli yazıyo. Senin mi bu?' })],
    battered: [
      m({ en: 'It printed something about you. You should read it.', tr: 'Bu senin hakkında bi şeyler basmış, okuyayım mı?' }),
      f({ en: 'It only prints diagonally now.', tr: 'Yamuk basıyor bu artık ya.' }),
    ],
    mess: [
      f({ en: "It won't stop printing. Whose secrets are these?", tr: 'Durmuyor bu! Kimin yazıları bunlar?' }),
      m({ en: 'We ordered a printer, you brought a confetti machine.', tr: 'Yazıcı istedik biz kardeşim, konfeti atıyo bu.' }),
    ],
  },
  iskender: { late: [m({ en: 'The butter has set, abi. Rock solid.', tr: 'Tereyağı donmuş abi, taş gibi.' })] },
  medicine: { late: [m({ en: 'Grandma got better on her own. Thanks anyway.', tr: 'Babaannem kendi kendine iyileşti, sağ ol yine de.' })] },
};

// They read out what is left of the writing (WRITINGS in loads.ts): entry 0 = whole, then one per lost piece.
export const CAKE_LINES: Record<string, VoicedLine[][]> = {
  cake: [
    [
      f({ en: 'The cake is perfectly intact. Bravo, honestly.', tr: 'Pasta sapasağlam, valla bravo.' }),
      m({ en: 'Every letter is there. I checked twice.', tr: 'Harflere tek tek baktım, hepsi duruyo.' }),
    ],
    [
      f({ en: "Half the name is gone. We'll call the kid that from now on.", tr: 'İsmin yarısı yok ya! Çocuk ağlayacak şimdi.' }),
      m({ en: "The name's cut short. A nickname, then.", tr: 'İsim yarım kalmış. Olsun, lakabı olur.' }),
    ],
    [
      f({ en: "'Happy birthday.' To whom? A mystery.", tr: "'İyi ki doğdun' yazıyor da, kim doğdu?" }),
      m({ en: "No name on it. We'll use it for the neighbour's kid too.", tr: 'İsim gitmiş. İyi, seneye kardeşine de kullanırız.' }),
    ],
    [
      f({ en: "'Happy birth.' The kid is seven.", tr: "'İyi ki doğ' ne ya? Çocuk yedi yaşında, doğdu zaten." }),
      m({ en: "'Happy birth.' Is this an order?", tr: "'İyi ki doğ.' Emir mi veriyo bu?" }),
    ],
    [
      f({ en: "'Happy.' Good for it.", tr: "'İyi ki.' Eee, iyi ki ne?" }),
      m({ en: "'Happy.' Well, one of us is.", tr: "'İyi ki.' Devamı bagajda mı kaldı?" }),
    ],
    [
      f({ en: "'Hap.' Is it a cake or medicine?", tr: "'İyi.' İyiyim canım, sen nasılsın?" }),
      m({ en: "'Hap.' Short and sweet.", tr: "'İyi.' Karne mi bu ya?" }),
    ],
  ],
  vj_tp_nisan: [
    [f({ en: 'Both names, side by side. God bless them.', tr: 'Ay ikisinin adı da duruyor, nazar değmesin.' }), m({ en: 'Both names are there. The marriage can go ahead.', tr: 'İki isim de yerinde. Tamamdır, oldu bu iş.' })],
    [f({ en: "'Elif & Ca'. Who is Ca?", tr: "'Elif & Ca.' Ca kim ya?" }), m({ en: "The groom's name is short a letter. So is his salary.", tr: 'Damadın bi harfi eksik. Kendi de biraz eksik zaten.' })],
    [f({ en: "'Elif &'. And who? It's not too late to choose.", tr: "'Elif &.' Eee, damat nerede bunun?" }), m({ en: 'The groom fell off the cake. A sign.', tr: 'Damadın adı yok. Vaz mı geçti çocuk?' })],
    [f({ en: 'Only Elif is left. Strong girl.', tr: 'Sadece Elif kalmış. Kız kendi kendine mi nişanlanıyor?' }), m({ en: "Where's my name? I'm the groom!", tr: 'Benim adım nerde abi? Damat benim ya!' })],
    [f({ en: "'Eli'. That's her brother.", tr: "'Eli.' Kızın adını yarım bırakmışsınız ya!" }), m({ en: "'Eli'. Close enough.", tr: "'Eli.' Kardeşim biz kızın hepsini istemiştik." })],
    [f({ en: "'El'. Very international.", tr: "'El.' El âlem ne der şimdi ya?" }), m({ en: "'El'. That's half a hello.", tr: "'El.' Yüzük takacak yer kalmış bari." })],
  ],
  vj_tp_kina: [
    [f({ en: 'Spotless. The bride will cry anyway, that is the custom.', tr: 'Hiç bozulmamış. Gelin yine de ağlar, âdet.' }), m({ en: 'All there. Thank you, brother.', tr: 'Dört dörtlük olmuş. Eyvallah kardeşim.' })],
    [f({ en: "The writing says 'come' now instead of 'bride'.", tr: "'Kınalı gel.' Geldik işte, daha nereye gelelim?" }), m({ en: 'A few letters short. Nobody reads at a henna night.', tr: "'Kınalı gel.' Bizi mi çağırıyo bu?" })],
    [f({ en: 'The bride is gone from the cake. She is still inside, relax.', tr: 'Gelin yazısı gitmiş. Aman gelin görmesin.' }), m({ en: 'No bride on it. Do not tell the bride.', tr: 'Üstünde gelin yok bunun. Çaktırma, sok içeri.' })],
    [f({ en: "'Kına.' At least they know why they came.", tr: "'Kına.' E doğru, kına yapıyoruz zaten." }), m({ en: "'Kına.' Straight to the point.", tr: "'Kına.' Eksik ama yanlış da değil." })],
    [f({ en: "'Kın.' For a sword, is it?", tr: "'Kın.' Kın ne ya?" }), m({ en: "'Kın.' Fine, we will draw the rest with henna.", tr: "'Kın.' Gerisini kınayla biz yazarız artık." })],
    [f({ en: 'Two letters. The bride was going to cry anyway.', tr: 'İki harf kalmış ya. Gelin zaten ağlayacak yer arıyordu.' }), m({ en: 'Two letters. One each, for bride and groom.', tr: 'İki harfe mi verdik biz bu parayı?' })],
  ],
  vj_tp_sunnet: [
    [f({ en: 'The cake survived. The kid is up the tree.', tr: 'Pasta sağlam da çocuk ağaca çıktı, indiremiyoruz.' }), m({ en: 'Good as new. Come in, there is pilav.', tr: 'Sapasağlam. Gel pilav ye, gitme.' })],
    [f({ en: "The kid's name is cut short. Don't say 'cut' today.", tr: 'Çocuğun adı kısalmış. Aman görmesin, zaten korkuyor.' }), m({ en: "The name got cut too. What a day for him.", tr: 'Adını da mı kestiniz çocuğun? Ayıp be abi.' })],
    [f({ en: "The name's gone. He says he's not here either.", tr: 'İsim yok. Çocuk da yok zaten, kaçtı.' }), m({ en: 'No name. The kid says it is not his cake, he is leaving.', tr: 'İsim gitmiş. Çocuk da benim değil o diyo, çıkmıyo odadan.' })],
    [f({ en: "'Maşal'. A new word. Nice.", tr: "'Maşal.' Masal mı yazacaktınız ya?" }), m({ en: "'Maşal'. Almost a blessing.", tr: "'Maşal.' Gerisi nerde bunun?" })],
    [f({ en: "It says 'Masha'. Where's the bear?", tr: "'Maşa.' Koca Ayı da gelecek mi?" }), m({ en: "It says 'Masha'. The kid is thrilled, actually.", tr: "'Maşa.' Çocuk sevindi, çizgi film sandı." })],
    [f({ en: "'Ma'. That is what he's been shouting all day.", tr: "'Ma.' Maşallah mı bu şimdi?" }), m({ en: "'Ma'. The cake is calling its mother too.", tr: "'Ma.' Bunu yazmasaydınız daha iyiydi be abi." })],
  ],
};

// First list with a line in this voice (some item lists are one voice only; the generic lists always have both).
function pickVoiced(lists: (VoicedLine[] | undefined)[], voice: CustomerVoice, rand: () => number): L10n {
  for (const list of lists) {
    const own = list?.filter((l) => l.voice === voice);
    if (own?.length) return own[Math.floor(rand() * own.length)];
  }
  throw new Error(`no ${voice} door line`);
}

// The customer's line at the door, in their own voice: what is wrong with it first, then the time, then thanks.
export function customerLine(result: DeliveryResult, rand: () => number, voice: CustomerVoice): L10n {
  const { load, arrived = 'fine' } = result;
  const { item, package: kind } = result.offer;
  const lines = ITEM_LINES[item.id] ?? (load && ITEM_LINES[load.soul]);
  const pick = (...lists: (VoicedLine[] | undefined)[]) => pickVoiced(lists, voice, rand);
  if (load?.soul === 'cake' && (load.left < load.total || !result.late)) {
    return pick((CAKE_LINES[item.id] ?? CAKE_LINES.cake)[load.total - load.left]);
  }
  if (load && arrived !== 'fine') {
    const text = pick(lines?.[arrived], kind === 'heavy' && arrived === 'battered' ? CUSTOMER_LINES.heavyBattered : CUSTOMER_LINES[arrived]);
    const left = (s: string) => s.replace('{n}', String(load.left));
    return { en: left(text.en), tr: left(text.tr) };
  }
  if (result.late) return pick(lines?.late, CUSTOMER_LINES.late);
  if (kind === 'heavy' && rand() < 0.5) return pick(CUSTOMER_LINES.heavy);
  return pick(lines?.fine, result.stars >= 5 ? CUSTOMER_LINES.fast.filter((l) => !l.hot || isHot(item)) : CUSTOMER_LINES.ok);
}

// The customer calling because the tracker shows their package having a bad time.
export const PHONE_LINES: L10n[] = [
  { en: 'Hello? Is my order okay? I heard a crash. From here.', tr: 'Alo? Siparişim iyi mi? Buradan bir gürültü duydum.' },
  { en: 'Why is the map showing you going sideways?', tr: 'Harita neden seni yan yan gidiyor gösteriyor?' },
  { en: "Please tell me you're not drifting.", tr: 'Lütfen drift yapmadığını söyle.' },
  { en: "I can see you on the map. You're spinning.", tr: 'Seni haritada görüyorum. Dönüp duruyorsun.' },
  { en: 'Is everything alright? Be honest.', tr: 'Her şey yolunda mı? Dürüst ol.' },
];

export const PHONE_ITEM_LINES: Record<string, L10n> = {
  cake: { en: 'Is the cake okay? The writing on top too?', tr: 'Pasta iyi mi? Üstündeki yazı da?' },
  wedding_cake: { en: 'The bride is asking about the cake. What do I tell her?', tr: 'Gelin pastayı soruyor. Ne diyeyim?' },
  eggs: { en: 'Are the eggs okay? All thirty?', tr: 'Yumurtalar iyi mi? Otuzu da?' },
  fish: { en: 'Is Bulut okay? Put him on the phone.', tr: "Bulut iyi mi? Telefonu ona ver." },
  cat: { en: 'Is that Paşa screaming? Why is Paşa screaming?', tr: 'Bağıran Paşa mı? Paşa neden bağırıyor?' },
  tea_glasses: { en: "I hear clinking. Why do I hear clinking?", tr: 'Şıngırtı duyuyorum. Neden şıngırtı duyuyorum?' },
  baklava: { en: 'Is the syrup still in the tray?', tr: 'Şerbet hâlâ tepside mi?' },
  vase_flowers: { en: "My mother-in-law is asking about the vase. I'm sweating.", tr: 'Kaynanam vazoyu soruyor. Terliyorum.' },
};

// Order twists: the customer calls mid-order (phone lines), or someone at the door ("Door" keys, shout_*).
export type TwistLineKey =
  | 'ex' | 'chain' | 'kapici' | 'neighbour' | 'ekmek' | 'sepet' | 'korna'
  | 'kapiciDoor' | 'neighbourDoor' | 'sepetDoor' | 'shout_f' | 'shout_m';

export const TWIST_LINES: Record<TwistLineKey, L10n[]> = {
  ex: [
    { en: "Change of plans, take it to my ex's place. If he asks, I'm doing great.", tr: 'Plan değişti, eski sevgilimin evine götür. Sorarsa çok iyiyim de.' },
    { en: "New address. She blocked me everywhere, just forgot this app.", tr: 'Adres değişti. Beni her yerden engelledi, bir bundan engellememiş.' },
  ],
  chain: [
    { en: "This came wrong, take it back to the shop. I'll wait.", tr: 'Yanlış gelmiş bu, dükkâna geri götür. Ben bekliyorum.' },
    { en: 'Abi, this is the other one, I wanted the other other one. Take it back?', tr: 'Abi bu öbürü, ben öbürünü istemiştim. Geri götürür müsün?' },
  ],
  kapici: [{ en: "Abi, I'm not home, just leave it with the doorman. Recep Efendi, he'll take it.", tr: 'Abi ben evde yokum, kapıcıya bırakıver. Recep Efendi var, o alır.' }],
  neighbour: [{ en: 'Sorry, I had to go out. Leave it next door, with Sevim Hanım.', tr: "Kusura bakma çıkmam gerekti, yan daireye bırak, Sevim Hanım'a." }],
  ekmek: [
    { en: "Grab a loaf of bread on the way? I'll pay you back, promise.", tr: 'Gelirken bir ekmek alır mısın? Parasını veririm, söz.' },
    { en: 'Oh, and get two loaves of bread, I forgot.', tr: 'Bir de iki ekmek al ya, unuttum ben.' },
  ],
  sepet: [{ en: "I can't come down, I'm lowering the basket. Put it in.", tr: 'Aşağı inemiyorum, sepeti sarkıtıyorum, içine koy.' }],
  korna: [{ en: "Honk when you get here, I'll come down.", tr: 'Gelince bir korna çal, iniyorum.' }],
  kapiciDoor: [{ en: "Whose is this? Third floor? Give it here, I'll pass it on.", tr: 'Kimin bu? Üçüncü kat mı? Ver ver, ben veririm.' }],
  neighbourDoor: [{ en: "For me? Oh, it's for the flat across. Fine, leave it, I'll pass it on.", tr: 'Bana mı? Ha, karşı dairenin. Tamam bırak, veririm.' }],
  sepetDoor: [{ en: 'Okay, pull! Slowly, slowly, slowly...', tr: 'Tamam çek! Yavaş yavaş, yavaş...' }],
  shout_f: [{ en: "Enough already! There's a baby sleeping here!", tr: 'Yeter be! Çocuk uyuyor burada!' }],
  shout_m: [{ en: "Honk one more time and I'm coming down, I swear!", tr: 'Bir daha çalarsan aşağı iniyorum ha!' }],
};

// Which customer voice says a name's lines (same markers as tools/audio/voices.json femaleNameMarkers).
const FEMALE_NAME_MARKERS = [
  'Hanım', 'Teyze', 'Abla', 'Ayşe', 'Zeynep', 'Elif', 'Selin', 'Canan', 'Tuğba', 'Melis', 'Duygu', 'Gizem', 'Pınar', 'Ceren',
  'Büşra', 'Sibel', 'Esra', 'Fatma', 'Nermin', 'Hatice', 'Sevgi', 'Ebru', 'Deniz',
];
export const customerSpeakerOf = (name: L10n): 'customer_f' | 'customer_m' =>
  FEMALE_NAME_MARKERS.some((m) => name.en.includes(m)) ? 'customer_f' : 'customer_m';
