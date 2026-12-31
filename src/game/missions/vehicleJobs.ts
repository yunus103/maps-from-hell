import type { ItemDef, L10n, LoadSoul, OrderOffer, PassengerId, Place, ShiftModifiers, ShopTag } from '../types';
import type { JobRule, LockedCard, VehicleJob, VehicleJobVariant } from './contract';
import type { BoardCtx } from './director';
import { EXPECTED_SPEED, PASSENGER_NAMES, buildMissionOffer, distanceFare } from '../orders';
import { CUSTOMER_NAMES, portraitOf } from '../customers';
import { VEHICLES, VEHICLE_ORDER, activeVehicle, forSale, type VehicleDef } from '../vehicles';
import { anchorsByType } from '../../world/tiles/anchors';
import { readJSON, readText, recordOf, writeJSON } from '../../storage';
import { districtTuning } from './tuning';
import { bigJob } from './bigJobs';
import { customerWeight, pickRested, pickWeighted, sinceFamily } from '../jobHistory';

// Vehicle and cargo jobs: one of the active vehicle's jobs in a board slot on about half the boards, plus a greyed
// teaser for a job it cannot take. Lines are text only for now (voiced later in a batch).

const JOB_CHANCE = 0.5;
const OWN_CHANCE = 0.7; // own jobs over shared cargo jobs when both exist
const SAME_AGAIN = 2; // the same job is not on the board while it is among the last so many taken
const STOP_SLACK = 12; // s per extra door / signature on the way
const STOP_FARE = 8; // ₺ per extra door, before payMul
const FALLBACK_DIST = 120; // m: dropoff floor when nothing reaches the district minimum
const STOP_GAP = 25; // m (straight line) between two doors of a round: neighbours inside one zone would tick off together
const BAG_KEY = 'mfh.vehjobs.v1';
// Dev: localStorage.setItem('mfh.dev.vehjob', '<job id>') forces that job on every board (any vehicle) and shows the
// locked card from the first shift; removeItem to stop.
const DEV_KEY = 'mfh.dev.vehjob';

// Local extras on top of the contract: who rides (passenger jobs), a per-variant rule, the dropoff shop.
type Variant = VehicleJobVariant & { rider?: PassengerId; rule?: JobRule; to?: ShopTag };
type Job = Omit<VehicleJob, 'variants'> & { variants: Variant[] };

const t = (en: string, tr: string): L10n => ({ en, tr });
// `art`: the picture's file under ui/orders/
const it = (en: string, tr: string, art: string, pkg: Variant['item']['package'], shop: ShopTag | null, soul?: LoadSoul): Variant['item'] =>
  ({ name: t(en, tr), icon: `ui/orders/${art}`, package: pkg, shop, ...(soul ? { soul } : {}) });
const ride = (id: string, rider: PassengerId, en: string, tr: string, phone: L10n, door: L10n): Variant =>
  ({ id, rider, item: it(en, tr, '', 'passenger', null), phone, door });

const JOBS: Job[] = [
  {
    id: 'eski_gunler', name: t('The Old Days', 'Eski Günler'), vehicles: ['sedan'], payMul: 1.8, rule: { kind: 'plain' },
    variants: [
      ride('es_sahin', 'grandpa', 'Grandpa Nuri (Şahin memories)', 'Nuri Dede (Şahin anıları)',
        t('Son, take me for a spin. I want to remember what we got up to on these roads in my old Şahin.', 'Evladım, beni bir gezdir. Eskiden Şahin\'le bu yollarda neler yapardık, bir hatırlayayım.'),
        t('Ahh, I feel young again. Here, have a tea on me.', 'Oh be, gençleştim valla. Al şunu, çay paran olsun.')),
      ride('es_kahve', 'grandpa', 'Grandpa Nuri (to the kahvehane)', 'Nuri Dede (kahveye)',
        t("I'm off to the kahvehane, but don't drive straight. Lean into it a bit, like the old days.", 'Kahveye gideceğim ama dümdüz gitme sakın. Biraz yan yatır, eski günler gibi.'),
        t('In my day, touching the brake was shameful. Well done, son.', 'Bizim zamanımızda frene basan ayıplanırdı. Aferin sana.')),
      ride('es_torun', 'grandpa', 'Grandpa Nuri (to see the grandkid)', 'Nuri Dede (toruna)',
        t('Going to see my grandson. You drive, but when I say so, slide it. Alright?', 'Torunu görmeye gidiyorum. Şoför sensin ama ben deyince kaydır, tamam mı?'),
        t('If the kid asks, tell him grandpa does motorsport.', 'Torun sorarsa dedesi motor sporlarıyla uğraşıyor de.')),
    ],
  },
  {
    id: 'pazar_donusu', name: t('Back from the Market', 'Pazar Dönüşü'), cargoTier: 1, payMul: 1.4, rule: { kind: 'plain' },
    variants: [
      { id: 'pz_file', item: it('Full market bag', 'Dolu pazar filesi', 'market_net.webp', 'normal', 'grocer'),
        phone: t("Bought it at the market, couldn't carry it. Tomatoes are at the bottom, don't squash them.", 'Pazardan aldım, taşıyamadım. Domatesler altta, ezme sakın.'),
        door: t('Is it all there? I counted the parsley, mind you.', 'Hepsi tamam mı? Maydanozu saydım bak, eksik olmasın.') },
      { id: 'pz_domates', item: it('Crate of tomatoes', 'Kasa domates', 'tomatoes.webp', 'heavy', 'grocer'),
        phone: t('Got a crate of tomatoes for paste. Bring it to my door, would you.', 'Salçalık bir kasa domates aldım, kapıya kadar getiriver.'),
        door: t("Paste is on us this winter. I'll save you a jar.", 'Bu kış salça bizden, sana da bir kavanoz ayırırım.') },
      { id: 'pz_poset', item: it('Three market bags', 'Üç poşet pazar', 'market_bags.webp', 'normal', 'grocer'),
        phone: t("I left three bags at the greengrocer's. Just say my name, he'll hand them over.", 'Manava üç poşet bıraktım, adımı söyle verir.'),
        door: t('Thought my arm was going to fall off. Thanks, really.', 'Kolum kopacak sandım, sağ ol be.') },
    ],
  },
  {
    id: 'kapida_kaldim', name: t('Locked Out', 'Kapıda Kaldım'), vehicles: ['moto'], payMul: 1.6, timeMul: 0.7, rule: { kind: 'plain' },
    variants: [
      { id: 'kk_anahtar', item: it('Spare key', 'Yedek anahtar', 'house_key.webp', 'normal', null),
        phone: t("I'm locked out, the spare key's at my mum's. Can you run it over?", 'Kapıda kaldım abi, yedek anahtar annemde. Bir koşu getirir misin?'),
        door: t("I've been sitting on the stairs for half an hour. Bless you.", 'Yarım saattir merdivende oturuyorum, Allah razı olsun.') },
      { id: 'kk_sarj', item: it('Phone charger', 'Şarj aleti', 'charger.png', 'normal', null),
        phone: t("Phone's on three percent and I left the charger at a friend's. If it dies, I'm done.", 'Telefon yüzde üçte, şarjı arkadaşta unuttum. Kapanırsa yandım.'),
        door: t('Made it at one percent. Like a movie.', 'Yüzde birde yetiştin, film gibi.') },
      { id: 'kk_kimlik', item: it('Exam ID card', 'Sınav kimliği', 'id_card.webp', 'normal', null),
        phone: t("Exam starts in twenty minutes and my ID's at home! Mum's waiting at the door, grab it.", 'Sınava yirmi dakika var, kimlik evde kaldı! Annem kapıda, al gel.'),
        door: t("Made it! If I fail now, at least it's not on you.", 'Yetişti! Sınavdan kalırsam artık senin suçun değil.') },
      { id: 'kk_evrak', item: it('Signed papers', 'İmzalı evrak', 'documents.png', 'normal', 'stationery'),
        phone: t("Papers are signed, they're at the stationer's. The notary closes in ten minutes, you need to fly.", 'Evrak imzalandı, kırtasiyede. Noter on dakikaya kapanıyor, uçman lazım.'),
        door: t('Just in time. If you were a minute later, I was done for.', 'Tam zamanında. Bir dakika geç kalsan bitmiştim.') },
      { id: 'kk_ilac', item: it("Dad's medicine", 'Babamın ilacı', 'medicine.png', 'normal', 'pharmacy'),
        phone: t("Dad's run out of his meds. The pharmacy has them ready. Quick, please.", 'Babamın ilacı bitmiş, eczane hazırladı. Çabuk ama.'),
        door: t('Right on time. Dad says I owe you a tea.', 'Tam vaktinde geldin. Babam "çocuğa bir çay ısmarla" diyor.') },
      { id: 'kk_gozluk', item: it('Glasses', 'Gözlük', 'glasses_case.webp', 'normal', null),
        phone: t("Left my glasses at home, I can't see a thing. My wife's at the door, get them from her.", 'Gözlüğü evde unuttum, hiçbir şey göremiyorum. Eşim kapıda, ondan alıver.'),
        door: t("Oh, it's you? Honestly couldn't tell. Now I can.", 'Ha, sen miydin? Valla tanıyamadım, şimdi oldu.') },
    ],
  },
  {
    id: 'carsi_turu', name: t('Neighbourhood Round', 'Çarşı Turu'), vehicles: ['moto'], payMul: 2.0, rule: { kind: 'multiDrop', stops: 3 },
    variants: [
      { id: 'ct_simit', item: it('Simit round (3 homes)', 'Simit turu (3 ev)', 'simit.png', 'normal', 'bakery'),
        phone: t('Simit for three houses in the neighbourhood. Get them there warm.', 'Mahallede üç eve simit gidecek, hepsi sıcak gitsin.'),
        door: t("We're the last stop? Still warm. Nice one.", 'Son durak biz miyiz? Simit hâlâ sıcak, helal.') },
      { id: 'ct_ilac', item: it('Pharmacy round (3 homes)', 'Eczane turu (3 ev)', 'medicine.png', 'normal', 'pharmacy'),
        phone: t("Three of our elderly customers need their meds. Addresses are on the boxes, don't mix them up.", 'Üç yaşlıya ilaç gidecek, adresler kutunun üstünde. Karıştırma.'),
        door: t('Mine came too? Thank God. Now if you could just take my blood pressure...', 'Benimki de geldi mi? Şükür. Bir de tansiyonumu ölçsen tam olacak.') },
      { id: 'ct_davetiye', item: it('Wedding invitations (3 homes)', 'Düğün davetiyesi (3 ev)', 'invitations.webp', 'normal', 'stationery'),
        phone: t("My daughter's invitations are printed. Three relatives get them by hand, post would be rude.", 'Kızın davetiyeleri basıldı, üç akrabaya elden gidecek. Postayla olmaz, ayıp olur.'),
        door: t("An invitation? Well, now we can't say no.", 'Davetiye mi? Artık gelmeyiz diyemeyiz, eline sağlık.') },
    ],
  },
  {
    id: 'orta_esya', name: t('Mid-size Haul', 'Orta Boy Eşya'), cargoTier: 2, payMul: 2.0, rule: { kind: 'plain' },
    variants: [
      { id: 'oe_koltuk', item: it('Armchair', 'Tekli koltuk', 'armchair.webp', 'heavy', null),
        phone: t("My mum's armchair is coming to us. It's old but precious, don't scratch it.", 'Annemin berjeri bize gelecek. Eski ama kıymetli, çizme.'),
        door: t('My late grandpa napped in this. My turn now.', 'Rahmetli dedem bunun üstünde uyurdu, şimdi sıra bende.') },
      { id: 'oe_masa', item: it('Folding table', 'Katlanır masa', 'folding_table.webp', 'heavy', null),
        phone: t("Guests tonight, we're borrowing a folding table. You bring it, I'll sort the chairs.", 'Akşam misafir var, komşudan katlanır masa alıyoruz. Sen getir, sandalyeler bende.'),
        door: t("Table's here. Now if only dinner were ready.", 'Masa geldi, şimdi bir de yemek yetişse.') },
      { id: 'oe_koli', item: it('Three boxes of books', 'Üç koli kitap', 'book_boxes.webp', 'heavy', null),
        phone: t('Three boxes, all books. Heavy, but I need every one. One trip.', 'Üç koli var, hepsi kitap. Ağır ama hepsi lazım, tek seferde getir.'),
        door: t("The books are here. I bought them to read them... we'll see.", 'Kitaplar geldi. Okuyacağım diye almıştım, bakalım.') },
      { id: 'oe_bisiklet', item: it('Bicycle', 'Bisiklet', 'bicycle.webp', 'heavy', null),
        phone: t("The boy's bike is out of the repair shop. Will it fit in the back? Sure it will.", 'Oğlanın bisikleti tamirden çıktı. Arkaya sığar mı? Sığar sığar.'),
        door: t("My son was watching from the window. He's bouncing off the walls now.", 'Oğlan camdan bakıyordu, sevincinden zıplıyor şimdi.') },
      { id: 'oe_buzdolabi', item: it('Mini fridge', 'Mini buzdolabı', 'mini_fridge.webp', 'heavy', 'electronics'),
        phone: t('Need a mini fridge for the dorm. Keep it upright, they say it breaks lying down.', 'Yurda mini buzdolabı lazım. Dik taşı ama, yatırırsan bozulurmuş.'),
        door: t('Came upright? Great. Cold ayran all semester.', 'Dik geldi mi? Tamam, bu dönem ayran soğuk.') },
      { id: 'oe_lahmacun', item: it('40 lahmacun (engagement)', '40 lahmacun (nişan)', 'lahmacun_stack.webp', 'normal', 'lahmacun'),
        phone: t("Forty lahmacun for the engagement. The bride's family is waiting, don't embarrass us.", 'Nişana kırk lahmacun söyledik. Kız tarafı bekliyor, rezil etme bizi.'),
        door: t("Forty? Let me count... fine, thirty-nine's enough. One's yours.", 'Kırk tane mi? Say bakalım... Tamam, otuz dokuzu yeter, biri senin.') },
    ],
  },
  {
    id: 'toplu_pasta', name: t('Party Cakes', 'Toplu Pasta'), cargoTier: 2, payMul: 2.2, rule: { kind: 'plain' },
    variants: [
      { id: 'tp_nisan', item: it('Engagement cake', 'Nişan pastası', 'engagement_cake.webp', 'fragile', 'bakery', 'cake'),
        phone: t("Engagement cake's ready. The names are on top, I don't want a single letter smudged.", 'Nişan pastası hazır. Üstünde isimler var, bir harfi bile kaysın istemem.'),
        door: t("Names still there? Phew. My mother-in-law would've made a scene.", 'İsimler duruyor mu? Oh, şükür. Kayınvalide görse olay çıkarırdı.') },
      { id: 'tp_kina', item: it('Henna night cake', 'Kına pastası', 'henna_cake.webp', 'fragile', 'bakery', 'cake'),
        phone: t('Two-tier cake for the henna night. Anything happens on the way, the bride cries. Just so you know.', 'Kına gecesine iki katlı pasta. Yolda bir şey olursa gelin ağlar, haberin olsun.'),
        door: t("Quick, in before the bride sees. It's a surprise.", 'Gelin görmeden içeri alalım, sürpriz bu.') },
      { id: 'tp_sunnet', item: it('Circumcision party cake', 'Sünnet pastası', 'party_cake.webp', 'fragile', 'bakery', 'cake'),
        phone: t("There's a horse on top. If its leg breaks, the kid will sulk all night.", 'Üstünde at var. Bacağı kırılırsa çocuk bütün gece küser.'),
        door: t("Horse is fine! The kid's crying anyway, at least the cake survived.", 'At sağlam! Çocuk zaten ağlıyor, bari pasta sağlam olsun.') },
    ],
  },
  {
    id: 'buyuk_esya', name: t('Big Haul', 'Büyük Eşya'), cargoTier: 3, payMul: 2.6, rule: { kind: 'plain' },
    variants: [
      { id: 'be_koltuk', item: it('Three-seat sofa', 'Üçlü koltuk', 'sofa.webp', 'heavy', null),
        phone: t("Sold the three-seater, you're taking it to the buyer. It fits through the door, we measured.", 'Üçlü koltuğu sattım, alan adamın evine götüreceksin. Kapıdan geçer, ölçtük.'),
        door: t("They said it'd fit, let's see... never mind, we'll take it in over the balcony.", 'Geçer dediler, bakalım... Neyse, balkondan alırız.') },
      { id: 'be_buzdolabi', item: it('Fridge', 'Buzdolabı', 'fridge.webp', 'heavy', 'electronics'),
        phone: t("Fridge broke, we bought a new one. The meat's thawing, be quick.", 'Buzdolabı bozuldu, yenisini aldık. Etler çözülüyor, hızlı ol.'),
        door: t('Welcome home, beautiful. Not you, the fridge.', 'Hoş geldin güzelim. Sen değil, buzdolabı.') },
      { id: 'be_camasir', item: it('Washing machine', 'Çamaşır makinesi', 'washing_machine.png', 'heavy', 'electronics', 'machine'),
        phone: t("The laundry basket is overflowing. We're praying for this machine.", 'Kirli sepeti taştı, bu makineyi dua ederek bekliyoruz.'),
        door: t('Shall we hook it up now? Okay, okay, you get on with your day.', 'Hemen bağlayalım mı? Tamam tamam, sen işine bak.') },
    ],
  },
  {
    id: 'toptan', name: t('Wholesale Run', 'Toptan Teslimat'), cargoTier: 3, payMul: 2.5, rule: { kind: 'plain' },
    variants: [
      { id: 'tt_damacana', to: 'grocer', item: it('Stacks of water jugs', 'Kasa kasa damacana', 'water_crates.webp', 'heavy', 'grocer'),
        phone: t("I'm out of water and the whole street's thirsty. Twenty jugs, fast.", 'Su bitti kardeşim, mahalle susuz kaldı. Yirmi damacana, çabuk.'),
        door: t("You loaded all these yourself? Respect. I'm putting the kettle on.", 'Bunları tek başına mı yükledin? Helal, bir çay koyuyorum.') },
      { id: 'tt_un', to: 'bakery', item: it('10 sacks of flour', '10 çuval un', 'flour_sacks.webp', 'heavy', 'grocer'),
        phone: t('Baker here. Not enough flour for the evening bread. Ten sacks, hurry.', 'Fırından arıyorum, akşam ekmeğine un yetmiyor. On çuval, acele.'),
        door: t("Flour's here, bread's on. First hot loaf is yours.", 'Un geldi, ekmek çıkıyor. İlk sıcak ekmek senin.') },
    ],
  },
  {
    id: 'salon_tasima', name: t('Big Move', 'Salon Taşıma'), cargoTier: 3, payMul: 3.0, rule: { kind: 'plain' },
    variants: [
      { id: 'st_sandalye', item: it('200 chairs (wedding)', '200 sandalye (düğün)', 'chairs.webp', 'heavy', null),
        phone: t("The wedding hall is two hundred chairs short. The wedding's tonight, we have to make it.", 'Düğün salonunda iki yüz sandalye eksik çıktı. Akşam düğün var, yetiştirmemiz lazım.'),
        door: t("Chairs are here, nobody's standing. You come to the wedding too.", 'Sandalyeler geldi, kimse ayakta kalmaz. Düğüne sen de gel.') },
      { id: 'st_ev', rule: { kind: 'multiDrop', stops: 2 }, item: it('House move (2 stops)', 'Ev taşıma (2 durak)', 'house_move.webp', 'heavy', null),
        phone: t("We're moving. Half goes to my mum's, half to the new flat. The boxes are labelled, don't mix them up.", 'Ev taşıyoruz. Yarısı anneme, yarısı yeni eve. Kolilerin üstünde yazıyor, karıştırma.'),
        door: t('Done? Done. If I ever move again, stop me.', 'Bitti mi? Bitti. Bir daha taşınırsam beni durdur.') },
    ],
  },
  {
    id: 'vapur', name: t('Catch the Ferry', 'Vapura Yetiş'), vehicles: ['taxi'], payMul: 2.0, rule: { kind: 'deadline' },
    variants: [
      ride('vp_plaza', 'plaza', 'Kerem (to the ferry)', 'Kerem (vapura)',
        t("Meeting in Kadıköy. If I miss the ferry, I'm finished. Step on it.", 'Kadıköy\'de toplantım var, vapuru kaçırırsam biterim. Bas gaza.'),
        t('They were untying the rope, I basically jumped. Thanks, boss!', 'Halatı çözüyorlardı, resmen atladım. Sağ ol hocam!')),
      ride('vp_ogrenci', 'student', 'Deniz (to the ferry)', 'Deniz (vapura)',
        t("I'm late for class. Miss this ferry and I miss roll call.", 'Derse geç kalıyorum. Bu vapuru kaçırırsam yoklamaya yetişemem.'),
        t('We made it! I even have time for a simit.', 'Yetiştik! Simit alacak vaktim bile var.')),
      ride('vp_teyze', 'teyze', 'Auntie Ayşe (to the ferry)', 'Ayşe Teyze (vapura)',
        t("Son, I'm going to my daughter's across the water. Miss the ferry and I wait an hour, and my feet hurt.", 'Oğlum, karşıya kızıma gidiyorum. Vapuru kaçırırsam bir saat beklerim, ayağım da ağrıyor.'),
        t('Good boy. May God grant you everything you wish for.', 'Aferin evladım, Allah ne muradın varsa versin.')),
    ],
  },
  {
    id: 'dogum', name: t("Baby's Coming", 'Doğum Var'), vehicles: ['taxi'], payMul: 2.2, rule: { kind: 'plain' },
    variants: [
      ride('dg_teyze', 'teyze', 'Auntie Ayşe (to the hospital)', 'Ayşe Teyze (hastaneye)',
        t("My daughter-in-law's in labour! Get me to the hospital, son, but no bumps or my blood pressure goes through the roof.", 'Gelinim doğuruyor! Yetiştir beni oğlum, ama sarsma, tansiyonum fırlar.'),
        t("Did we make it? We did. I'll tell my grandchild about you.", 'Yetiştik mi? Yetiştik. Torunuma seni anlatacağım.')),
      ride('dg_plaza', 'plaza', 'Kerem (to the hospital)', 'Kerem (hastaneye)',
        t("My wife's in the delivery room and I was in a meeting! Hospital, now! Slowly... no, fast! I don't know!", 'Eşim doğumhanede, ben toplantıdaydım! Hastaneye, hemen! Yavaş... yok hızlı! Bilmiyorum!'),
        t("I'm going to be a dad, abi! Hang on, let me breathe.", 'Baba oluyorum abi! Dur bir nefes alayım.')),
    ],
  },
  {
    id: 'gece_donusu', name: t('Night Ride Home', 'Gece Dönüşü'), vehicles: ['taxi'], payMul: 1.8, rule: { kind: 'plain' },
    variants: [
      ride('gd_dugun', 'abi', 'Emre Abi (after the wedding)', 'Emre Abi (düğün dönüşü)',
        t("Abi, I'm at a wedding, drop me home? I know the way, forget that phone.", 'Abi düğündeyim, beni eve atar mısın? Yolu ben bilirim, o telefonu boş ver.'),
        t("Abi, you're a king. The phone wasn't bad, but I'm better.", 'Abi sen kralsın. Telefon da fena değilmiş ama ben daha iyiyim.')),
      ride('gd_mac', 'abi', 'Emre Abi (after the match)', 'Emre Abi (maç dönüşü)',
        t('We won, abi! Home, but first a lap. Honk all the way!', 'Kazandık abi! Eve gidiyoruz ama önce bir tur, korna çala çala!'),
        t("Unforgettable night, abi. I'm not going to work tomorrow, write that down.", 'Bu gece unutulmaz abi. Yarın işe gitmiyorum, yaz bir kenara.')),
      ride('gd_kafe', 'abi', 'Emre Abi (from the café)', 'Emre Abi (kafeden)',
        t("Everyone's gone home. Home's close, but I know a shortcut. Listen to me, abi.", 'Millet dağıldı abi. Ev yakın ama ben bir kestirme biliyorum, beni dinle.'),
        t('See? Shortcut. Fine, you were a bit right too.', 'Gördün mü, kestirme dedim. Neyse, sen de biraz haklıydın.')),
    ],
  },
  {
    id: 'turist_turu', name: t('Tourist Tour', 'Turist Turu'), vehicles: ['taxi'], payMul: 2.0, rule: { kind: 'via', signatures: 2 },
    variants: [
      ride('tr_foto', 'tourist', 'Steve (photo tour)', 'Steve (fotoğraf turu)',
        t('Hello! I want photos. Famous places in Beşiktaş! Please, yes?', 'Hello! Merhaba! Fotoğraf, famous places, Beşiktaş! Lütfen, yes?'),
        t('Amazing! Thank you! My Instagram is exploding!', 'Çok güzel! Teşekkürler! My Instagram is exploding!')),
      ride('tr_balik', 'tourist', 'Steve (fish sandwich hunt)', 'Steve (balık-ekmek peşinde)',
        t('Fish sandwich! Where is it? But first, beautiful places, okay?', 'Balık-ekmek! Where is? Ama first, beautiful places, tamam?'),
        t('Best taxi in Istanbul! Thank you so much!', 'Best taxi in Istanbul! Çok teşekkürler, abi!')),
    ],
  },
  {
    id: 'son_bes_dakika', name: t('Last Five Minutes', 'Son Beş Dakika'), vehicles: ['hatch'], payMul: 2.0, rule: { kind: 'timeAttack' },
    variants: [
      { id: 'sb_kunefe', item: it('Hot künefe', 'Sıcak künefe', 'kunefe.png', 'urgent', 'kebab'),
        phone: t("Künefe's no good cold, you know that. You've got five minutes, I'm counting.", 'Künefe soğursa yenmez, biliyorsun. Beş dakikan var, sayıyorum.'),
        door: t("Cheese is still stretching! Alright, you're a master.", 'Peynir hâlâ uzuyor! Tamam, sen bu işin ustasısın.') },
      { id: 'sb_dondurma', item: it('Ice cream (melting)', 'Dondurma (eriyor)', 'icecream.png', 'urgent', 'icecream'),
        phone: t('I want ice cream, not soup. Five minutes in this heat, no more.', 'Dondurma istedim, çorba değil. Bu sıcakta beş dakika, fazlası yok.'),
        door: t("Not melted! I wouldn't believe it if I hadn't seen it.", 'Erimemiş! Görmesem inanmazdım.') },
      { id: 'sb_cicek', item: it('Apology bouquet', 'Özür buketi', 'bouquet.png', 'normal', 'florist'),
        phone: t("Forgot our anniversary. My wife's home in five minutes, the flowers have to be on the table first.", 'Yıldönümünü unuttum abi. Karım beş dakikaya evde, çiçek ondan önce masada olmalı.'),
        door: t("Her car's outside, I'm off. You were never here, okay?", 'Arabası geldi, ben kaçtım. Sen hiç gelmedin, tamam mı?') },
      { id: 'sb_pasta', item: it('Surprise cake', 'Sürpriz pasta', 'cake.png', 'fragile', 'bakery', 'cake'),
        phone: t("Birthday surprise, she's coming up the stairs. Get the cake here before she does!", 'Doğum günü sürprizi, kız merdivenden çıkıyor. Pastayı ondan önce getir!'),
        door: t("Lights off, she's coming! You too, shh!", 'Işıkları kapatın, geliyor! Sen de sus, sen de!') },
      { id: 'sb_iskender', item: it('İskender (butter on top)', 'İskender (tereyağlı)', 'iskender.png', 'urgent', 'kebab'),
        phone: t("Butter goes on hot, otherwise what's the point. Fly over.", 'Tereyağı sıcakken dökülür, yoksa ne anlamı var. Uçarak gel.'),
        door: t("Butter's still sizzling. You're the man.", 'Tereyağı hâlâ cızırdıyor. Sen adamsın.') },
    ],
  },
  {
    id: 'sessiz_teslimat', name: t('Silent Delivery', 'Sessiz Teslimat'), vehicles: ['esuv'], payMul: 2.0, rule: { kind: 'quiet' },
    variants: [
      { id: 'ss_mama', item: it('Baby formula', 'Bebek maması', 'formula.png', 'normal', 'pharmacy'),
        phone: t('The baby just fell asleep. No horn, no bell, just tap on the door. Please.', 'Bebek yeni uyudu. Korna yok, zil yok, kapıyı tıklat yeter. Ne olur.'),
        door: t("Shh... thanks, he didn't wake. Go quietly, please.", 'Şşş... Sağ ol, uyanmadı. Sessizce git, olur mu?') },
      { id: 'ss_gece', item: it('Midnight chocolate', 'Gece yarısı çikolatası', 'chocolate.webp', 'normal', 'grocer'),
        phone: t("Midnight chocolate craving. The whole house is asleep, come quietly.", 'Gece yarısı canım çikolata çekti. Evdekiler uyuyor, sessiz gel.'),
        door: t('Nobody saw, right? This delivery never happened.', 'Kimse görmedi, değil mi? Bu teslimat hiç yaşanmadı.') },
      { id: 'ss_nobet', item: it('Night pharmacy medicine', 'Nöbetçi eczaneden ilaç', 'medicine.png', 'normal', 'pharmacy'),
        phone: t("Mum's ill, she barely got to sleep. Get it from the night pharmacy and leave it without a sound.", 'Annem hasta, zor uyudu. Nöbetçi eczaneden al, ses çıkarmadan bırak.'),
        door: t("Didn't even hear you. Just how I wanted.", 'Sesini bile duymadım, tam istediğim gibi.') },
      { id: 'ss_bez', item: it('Nappies', 'Bebek bezi', 'nappies.webp', 'normal', 'grocer'),
        phone: t("Out of nappies and the baby's asleep. If he wakes up, all hell breaks loose. Easy does it.", 'Bez bitti, bebek uyuyor. Uyanırsa kıyamet kopar, yavaş gel kardeşim.'),
        door: t("Still asleep. You're this house's hero.", 'Hâlâ uyuyor. Sen bu evin kahramanısın.') },
    ],
  },
  {
    id: 'klip_cekimi', name: t('Music Video Shoot', 'Klip Çekimi'), vehicles: ['muscle'], payMul: 2.5, rule: { kind: 'show' },
    variants: [
      { id: 'kc_ekipman', item: it('Video gear', 'Çekim ekipmanı', 'video_camera.webp', 'normal', 'electronics'),
        phone: t("We're shooting a video, bro. Bring the gear and slide in, the camera's rolling.", 'Klip çekiyoruz kanka. Malzemeyi getir, gelirken bir de kaydır, kamera açık.'),
        door: t("Got it in one take. The editor's going to cry.", 'Tek seferde oldu. Kurgucu sevinçten ağlayacak.') },
      { id: 'kc_zincir', item: it("Rapper's chain", 'Rapçinin zinciri', 'gold_chain.webp', 'normal', null),
        phone: t("The rapper left his chain at home! Bring it, and drift onto the set. Director's orders.", 'Rapçi zinciri evde unutmuş! Getir ama sete drift atarak gir, yönetmen öyle istiyor.'),
        door: t('Director wants one more, but I think that was it.', 'Yönetmen "bir daha" diyor ama bence bu oldu.') },
      { id: 'kc_kostum', item: it('Dancer costumes', 'Dansçı kostümleri', 'costume.webp', 'normal', null),
        phone: t("The dancers' costumes are with you! Come to the set, and make it an entrance.", 'Dansçıların kostümleri sende kalmış! Sete gel, ama öyle sıradan gelme.'),
        door: t('Costumes are here, and what an entrance. Might put you in the video.', 'Kostümler geldi, giriş de efsaneydi. Belki klibe koyarız seni.') },
    ],
  },
  {
    id: 'damat_arabasi', name: t("Groom's Car", 'Damat Arabası'), vehicles: ['muscle'], payMul: 2.5, rule: { kind: 'show' },
    variants: [
      ride('da_gelin', 'bride', 'Bride Selin (to the hall)', 'Gelin Selin (salona)',
        t("The groom's car broke down! You're taking me to the hall. And not just any old way. In style.", 'Damadın arabası bozuldu! Beni salona sen götüreceksin. Ama öyle sıradan değil, şatafatlı.'),
        t("Everyone's clapping! The groom's jealous, you can tell.", 'Millet alkışlıyor! Damat kıskandı, belli.')),
      { id: 'da_buket', item: it('Bridal bouquet', 'Gelin buketi', 'bridal_bouquet.webp', 'fragile', 'florist'),
        phone: t("The bridal bouquet's still at the florist. There's a crowd outside the house, give them a show.", 'Gelin buketi çiçekçide kalmış. Evin önünde kalabalık var, biraz şov yap.'),
        door: t("Bouquet's here, the bride's smiling. The rest is easy.", 'Buket geldi, gelin güldü. Gerisi kolay.') },
      { id: 'da_kurdele', item: it('Convoy ribbons', 'Konvoy kurdeleleri', 'convoy_bow.webp', 'normal', 'stationery'),
        phone: t("The convoy ribbons are at the stationer's. Do a lap outside the wedding house, let everyone see.", 'Konvoy kurdeleleri kırtasiyede. Düğün evinin önünde bir tur at, herkes görsün.'),
        door: t("That entrance is going in the wedding video, just so you know.", 'Bu giriş düğün videosuna giriyor, haberin olsun.') },
    ],
  },
];

const BY_ID = new Map(JOBS.map((j) => [j.id, j]));
export const jobById = (id: string): VehicleJob | undefined => BY_ID.get(id);

const variantOf = (offer: OrderOffer): Variant | undefined => {
  const m = offer.mission;
  return m?.kind === 'vehicle' ? BY_ID.get(m.job)?.variants.find((v) => v.id === m.variant) : undefined;
};

const takes = (v: VehicleDef, j: Job): boolean => (j.vehicles ? j.vehicles.includes(v.id) : v.cargoTier >= (j.cargoTier ?? 9));
const devJob = (): string | null => (import.meta.env.DEV ? readText(DEV_KEY) : null);

// ---------- variant shuffle bag (persisted: no repeat until all of a job's variants were shown) ----------
type Bags = Record<string, string[]>;
const readBags = (): Bags => recordOf(readJSON<unknown>(BAG_KEY, null), (v): v is string[] => Array.isArray(v));

function peekVariant(j: Job, bags: Bags, rand: () => number): Variant {
  let bag = (bags[j.id] ?? []).filter((id) => j.variants.some((v) => v.id === id));
  if (bag.length === 0) {
    bag = j.variants.map((v) => v.id);
    for (let i = bag.length - 1; i > 0; i--) {
      const k = Math.floor(rand() * (i + 1));
      [bag[i], bag[k]] = [bag[k], bag[i]];
    }
  }
  bags[j.id] = bag;
  return j.variants.find((v) => v.id === bag[0])!;
}

// ---------- waypoints: extra doors (multiDrop) and signature spots (via) before the final door ----------
export interface Waypoint {
  place: Place;
  kind: 'door' | 'via';
}
const waypoints = new Map<number, Waypoint[]>(); // offer id → waypoints, for this board's offers only
export const jobWaypoints = (offer: OrderOffer): Waypoint[] => [...(waypoints.get(offer.id) ?? [])];

export const keepWaypoints = (offerId: number, list: Waypoint[]) => void waypoints.set(offerId, list); // a board from an unfinished shift

let sigId = -1;
// A signature anchor as a road point the navigator can route to.
function signaturePlace(ctx: BoardCtx, x: number, z: number, name: L10n, near: Place): Place | null {
  const g = ctx.graph;
  const pos = g.locate(x, z);
  const edgeAt = pos.kind === 'edge' ? { edge: pos.edge, t: pos.t } : (() => {
    const n = pos.kind === 'node' ? pos.node : g.nearestNode(x, z);
    const e = g.nodes[n].edges.find((id) => !g.edges[id].fake);
    return e === undefined ? null : { edge: e, t: g.edges[e].a === n ? 0 : 1 };
  })();
  if (!edgeAt || g.edges[edgeAt.edge].fake) return null;
  const s = g.sample(edgeAt.edge, edgeAt.t);
  return { id: sigId--, ...edgeAt, side: 1, x: s.x, y: s.y, z: s.z, kind: 'shop', shop: null, name, district: near.district };
}

// ---------- building an offer ----------
interface Built { offer: OrderOffer; wps: Waypoint[] }

function build(ctx: BoardCtx, j: Job, v: Variant, used: Set<number>): Built | null {
  const g = ctx.graph;
  const tuning = districtTuning();
  const free = (p: Place) => !used.has(p.id);
  const homes = g.openPlaces.filter((p) => p.kind === 'home' && free(p));
  const rider = v.rider;
  const pickups = rider || !v.item.shop ? homes : g.openPlaces.filter((p) => p.kind === 'shop' && p.shop === v.item.shop && free(p));
  if (pickups.length === 0) return null;
  const pickup = pickRested(pickups, ctx.rand);

  let targets = (v.to ? g.openPlaces.filter((p) => p.kind === 'shop' && p.shop === v.to) : rider ? g.openPlaces.filter((p) => p.kind !== 'mechanic') : homes)
    .filter((p) => p !== pickup && free(p));
  if (j.id === 'vapur') {
    const pier = targets.filter((p) => /iskele|vapur/i.test(`${p.name.en} ${p.name.tr}`));
    if (pier.length) targets = pier;
  }
  const reach = targets.map((p) => ({ p, d: g.placeDist(pickup, p) })).filter((c) => c.d < Infinity).sort((a, b) => a.d - b.d);
  let cands = reach.filter((c) => c.d >= tuning.minDropoff && c.d <= tuning.deliveryMax);
  if (!cands.length) cands = reach.filter((c) => c.d >= FALLBACK_DIST).slice(-3);
  if (!cands.length) return null;
  const dropoff = pickRested(cands.map((c) => c.p), ctx.rand);

  const rule = v.rule ?? j.rule;
  const direct = g.placeDist(pickup, dropoff);
  let wps: Waypoint[] = [];
  let extra = 0;
  if (rule.kind === 'multiDrop') {
    // The extra doors with the least detour, visited nearest-first from the pickup.
    const apart = (a: Place, b: Place) => Math.hypot(a.x - b.x, a.z - b.z) >= STOP_GAP;
    const stops: Place[] = [];
    for (const c of homes
      .filter((h) => h !== pickup && apart(h, pickup) && apart(h, dropoff))
      .map((h) => ({ h, detour: g.placeDist(pickup, h) + g.placeDist(h, dropoff) - direct }))
      .sort((a, b) => a.detour - b.detour)) {
      if (stops.length === rule.stops - 1) break;
      if (stops.every((q) => apart(q, c.h))) stops.push(c.h);
    }
    stops.sort((a, b) => g.placeDist(pickup, a) - g.placeDist(pickup, b));
    if (stops.length < rule.stops - 1) return null;
    wps = stops.map((place) => ({ place, kind: 'door' }));
  } else if (rule.kind === 'via') {
    const sigs = anchorsByType('signature')
      .map((a) => signaturePlace(ctx, a.p[0], a.p[2], a.name, pickup))
      .filter((p): p is Place => !!p);
    if (sigs.length < rule.signatures) return null;
    const chosen: Place[] = [];
    let at = pickup;
    for (let n = 0; n < rule.signatures; n++) {
      const left = sigs.filter((s) => !chosen.includes(s));
      left.sort((a, b) => g.placeDist(at, a) + g.placeDist(a, dropoff) - (g.placeDist(at, b) + g.placeDist(b, dropoff)));
      chosen.push((at = left[0]));
    }
    wps = chosen.map((place) => ({ place, kind: 'via' }));
  }
  if (wps.length) {
    let at = pickup;
    for (const w of wps) {
      extra += g.placeDist(at, w.place);
      at = w.place;
    }
    extra = Math.max(0, extra + g.placeDist(at, dropoff) - direct);
  }

  const item: ItemDef = {
    id: `vj_${v.id}`,
    name: v.item.name,
    icon: iconOf(v),
    package: v.item.package,
    shop: v.item.shop,
    ...(rider ? { passenger: rider } : {}),
    ...(v.item.soul ? { soul: v.item.soul } : {}),
  };
  const base = buildMissionOffer(g, ctx.from, item, pickup, dropoff, ctx.mods, j.payMul, j.timeMul ?? 1);
  const doors = wps.filter((w) => w.kind === 'door').length;
  const names = CUSTOMER_NAMES.filter((n) => !ctx.offers.some((o) => o.customer?.en === n.en)); // no twins on a board
  const customer = rider ? PASSENGER_NAMES[rider] : pickWeighted(names, (n) => customerWeight(n.en), ctx.rand);
  const offer: OrderOffer = {
    ...base,
    routeLength: base.routeLength + extra,
    expectedTime: base.expectedTime + (extra / EXPECTED_SPEED + wps.length * STOP_SLACK) * (j.timeMul ?? 1),
    baseFare: base.baseFare + Math.round((distanceFare(extra) + doors * STOP_FARE) * j.payMul),
    customer,
    ...(rider ? {} : { customerPortrait: portraitOf(customer) }),
    mission: { kind: 'vehicle', job: j.id, variant: v.id },
  };
  return { offer, wps };
}

const boardPlaces = (ctx: BoardCtx) => new Set(ctx.offers.flatMap((o) => [o.pickup.id, o.dropoff.id]));

// One of the active vehicle's jobs for a board slot, or null.
export function vehicleJobOffer(ctx: BoardCtx): OrderOffer | null {
  waypoints.clear();
  const dev = devJob();
  if (!dev && ctx.rand() >= JOB_CHANCE) return null;
  const v = activeVehicle();
  let pool: Job[];
  if (dev && BY_ID.has(dev)) pool = [BY_ID.get(dev)!];
  else {
    const own = JOBS.filter((j) => j.vehicles && takes(v, j));
    const cargo = JOBS.filter((j) => !j.vehicles && takes(v, j));
    pool = own.length && (!cargo.length || ctx.rand() < OWN_CHANCE) ? own : cargo;
  }
  if (!dev) pool = pool.filter((j) => sinceFamily(`vehicle:${j.id}`) >= SAME_AGAIN);
  if (!pool.length) return null;
  const bags = readBags();
  const used = boardPlaces(ctx);
  // Shuffle the pool so a job that can't be built on this map (no signatures, no shop) gives way to another.
  const order = [...pool].sort(() => ctx.rand() - 0.5);
  for (const j of order) {
    const variant = peekVariant(j, bags, ctx.rand);
    const built = build(ctx, j, variant, used);
    if (!built) continue;
    bags[j.id] = bags[j.id].slice(1);
    writeJSON(BAG_KEY, bags);
    if (built.wps.length) waypoints.set(built.offer.id, built.wps);
    return built.offer;
  }
  return null;
}

// The better-paid jobs a vehicle opens, best first: what the starter cannot take (the starter: what it can).
export function jobsOpenedBy(v: VehicleDef): { name: L10n; icon: string; pay: number }[] {
  return JOBS.filter((j) => takes(v, j) && (v.id === 'sedan' || !takes(VEHICLES.sedan, j)))
    .sort((a, b) => b.payMul - a.payMul)
    .map((j) => ({ name: j.name, icon: iconOf(j.variants[0]), pay: j.payMul }));
}

// The cheapest vehicle to be bought that takes the job.
function cheapestFor(j: Job): VehicleDef | null {
  const list = VEHICLE_ORDER.map((id) => VEHICLES[id]).filter((v) => forSale(v) && takes(v, j));
  list.sort((a, b) => a.price - b.price);
  return list[0] ?? null;
}

// The board's greyed teaser for a job the active vehicle cannot take, or null. Never before the 2nd career shift.
export function lockedCard(ctx: BoardCtx): LockedCard | null {
  if (ctx.daily || (ctx.shiftIndex < 1 && !devJob())) return null;
  const active = activeVehicle();
  const options = JOBS.map((j) => ({ j, v: cheapestFor(j) }))
    .filter((o): o is { j: Job; v: VehicleDef } => !takes(active, o.j) && !!o.v);
  if (!options.length) return null;
  // The cheapest next vehicle; a random job among the ones it opens.
  const best = options.reduce((a, b) => (b.v.price < a.v.price ? b : a)).v;
  const jobs = options.filter((o) => o.v === best);
  const { j } = jobs[Math.floor(ctx.rand() * jobs.length)];
  const variant = peekVariant(j, readBags(), ctx.rand);
  const built = build(ctx, j, variant, boardPlaces(ctx));
  if (!built) return null;
  waypoints.delete(built.offer.id);
  // The tip as that vehicle would pay it (tipStart was built with the active vehicle's tipMul).
  const tip = (built.offer.tipStart * best.tipMul) / active.tipMul;
  return {
    job: j.id, name: j.name, needs: best.id, pay: Math.round(built.offer.baseFare + tip),
    icon: iconOf(variant),
  };
}

const iconOf = (v: Variant) => (v.rider ? `ui/passengers/${v.rider}_neutral.png` : v.item.icon);

export function jobRule(offer: OrderOffer): JobRule {
  const m = offer.mission;
  if (m?.kind === 'big') return bigJob(offer)?.rule ?? { kind: 'plain' };
  if (m?.kind !== 'vehicle') return { kind: 'plain' };
  return variantOf(offer)?.rule ?? BY_ID.get(m.job)?.rule ?? { kind: 'plain' };
}

export const jobLines = (offer: OrderOffer): { phone?: L10n; door?: L10n } => {
  const v = variantOf(offer);
  return { phone: v?.phone, door: v?.door };
};

// Shift modifiers for the length of a job order (timeAttack: the tip melts faster).
export const jobMods = (offer: OrderOffer): Partial<ShiftModifiers> =>
  jobRule(offer).kind === 'timeAttack' ? { tipDecayMul: 2.5 } : {};
