# Maps From Hell • Mobil performans sırası

Ana çalışma dalı `codex/mobile-30fps`, başlangıç `31adc95`. Samsung M14 ve M22'de Ultra Performans ile ısındıktan sonra da en az 30 FPS hedefleniyor. Honor 400 ve Mi 17T'de mevcut görünüm ve akıcılık korunmalı. Kullanıcı yalnızca en düşük mobil profilde görsel ödünleri kabul etti. Yerel çalışmayı birleştirme ve canlı yayın ayrı kararlardır.

**Hızlı erişim** · [Güncel plan](#plan) · [Açılmama sorunu](#acilis) · [9. dalga](#dalga9) · [8. dalga](#dalga8) · [Telefon testi](#telefon8) · [Devralma notları](#devir) · [7. dalga](#dalga7)

## İlk dalganın iş listesi (tarihsel)

1. Eksik shader hazırlığı, önce tavandaki paket kasası.
2. İntro araç tanıtımını gerçek garajın kaynaklarından ayırma.
3. Sabit intro sahneleri, menüler ve garajda gereksiz çizim.
4. Şehir tamponlarının kapasitesi ve bellek zirveleri.
5. Yükleme sırası, erken ses paketleri ve ilk kare.
6. Bina arkası görünürlük eleme ve ana iş parçacığı maliyeti.
7. Çarpışma verisini hazırlama ve tek adımda oluşan sıçramalar.
8. Büyük dokular ve GPU sıkıştırması, görsel karşılaştırma şartıyla.
9. WEBGL_multi_draw olmayan cihazlardaki çizim yolu.
10. Akşam geçişi, gölgeler ve uzun oturum ısınması.
11. Ölçülen darboğaza göre adaptif kalite ve tekrar testleri.

Birbiriyle ilişkili değişiklikleri gruplandır. Önce/sonra ölçümü olmadan pahalı veya görüntüyü etkileyen deneyleri varsayılan yapma. Masaüstü tarayıcıdaki mobil profil, gerçek telefon doğrulamasının yerini tutmaz.

<a id="plan"></a>

## Güncel durum ve devam sırası • 25 Aralık 2026

İlk dokuz dalga `main` üzerinden [canlıda](https://mapsfromhell.com/). **Kullanıcı Ultra Performans ile M14'ü oynanabilir buldu.** Ölçüm kaydı alınmadı. M22 denenmedi, ısınmış halde 30 FPS henüz doğrulanmadı. Bazı cihazlarda açılış sorunu sürüyor.

1. **Tamamlandı** — İlk mobil iyileştirmeler ve FPS göstergesi, `4c26267` dahil.
2. **Tamamlandı** — Otomatik yenileme ve ana WebGL bağlamının kaybı, `3159b52` ve `cb5efc5`.
3. **Tamamlandı** — Dosya bazında takılma, kopma ve tekrar deneme, `756a5da`.
4. **Tamamlandı** — Mobil indirme sırası, intro hazırlığı ve geçici şehir tamponları, `8bd2ceb`.
5. **Ölçüm aracı hazır, M22 karşılaştırması ertelendi** — Gerçek telefonda ana iş parçacığı, fizik ve GPU maliyetlerini ayır. Aynı sahnede farklı çözünürlükleri karşılaştır.
6. **Yayında** — İntro geçişleri, çarpışma verisini önceden hazırlama ve şehir yüklenirken oluşan duraklamalar.
7. **Yayında, tek başına yetersiz** — `9ee80ef` mobil Düşük çizim maliyeti, gölge yenileme ve zemin materyali. Son telefon örneklerinde 10–16,9 FPS.
8. **Yayında, M14'te oynanabilir** — Ultra Performans, daha az şehir geometrisi, güneş gölgesiz çizim, uyarlamalı çözünürlük ve mobil grafik adları.
9. **Yayında** — Doku sıkıştırması ve bellek zirveleri ([9. dalga](#dalga9)). **iPhone'da doğrulanmadı.**
10. **Ölçüldü, iki düzeltme yayında** — Trafik, yayalar, fizik ve işlemci maliyeti. Asıl sıçrama zemin çarpışma yüzeylerinden geliyordu ([9. dalga](#dalga9)).
11. Akşam geçişi, cihazın ısınması ve uzun oturum doğrulaması.

Bu sıra M22 saha testi sonrası onaylandı. Her dalgayı ayrı doğrula ve kaydet. Test yayını için ayrıca onay al.

<a id="acilis"></a>

### Açılmama sorunu • Devam ediyor

25 Aralık kontrolünde mevcut ağdan ana belge ve `/assets/index-jUq4MHW5.js` HTTP 200 döndü. Pakette `dfb71b9` ve grafik kurtarma kodu var. Daha önceki yayında Chrome dokunmatik profili çevrimdışıyken WebGL kaybı tetiklendiğinde yeni sürüm sayfada kaldı ve grafikler geri geldiğinde eğitime geçebildi. Bu, gerçek telefondaki hatayı açıklamıyor. İlk HTML hiç ulaşmazsa veya tarayıcı sekme işlemini kapatırsa oyun içindeki kurtarma kodu çalışamayabilir.

Etkilenen iPhone'un ekran görüntüsünde Safari'nin “sayfasında birçok kez sorun oluştu” iletisi var ve telefon Wi-Fi'da. O telefonda sayfa açılıyor, sonra tarayıcı sayfayı üst üste kapatıyor. En güçlü şüpheli bellek, gerçek telefonda kanıtlanmadı. Bilgisayarda iPhone kimliğiyle Dengeli profil intro öncesinde Chrome'un çizim ve sayfa işlemlerinde toplam yaklaşık 2,0 GB tuttu. İntronun ikinci garaj sahnesi açılmadığında yaklaşık 280 MB, yüklenmiş resimlerin kopyaları bırakıldığında yaklaşık 150 MB daha az. İki değişiklik de 9. dalgada yapıldı.

`59e4379` ile iPhone 17 Pro Max Dengeli'de `title` ekranında, ardından `/?safe&tier=ultra` ile de çöktü. iOS Safari'nin sekme sınırı telefonun RAM'inden bağımsız olarak yaklaşık 2.048 MB görünüyor. Aynı sürüm bilgisayarda Dengeli'de 2.520, Ultra'da 2.060 MB'a çıkıyordu. Sınırın bu çökmeyi açıkladığı telefondaki sistem kaydıyla doğrulanmadı.

Oyun artık bulunduğu ekranı sayfa öndeyken kaydediyor (`src/net/crashMark.ts`). Tarayıcı sayfayı kapatırsa kayıt silinmeden kalır ve sonraki açılışta `page_crashed` olayı olarak bildirilir. Telefonda `/?safe` kutusundaki `crash` satırı son çökmenin ekranını, grafik seviyesini ve saatini gösterir. Aynı telefonda `/?safe` ile `/?safe&tier=ultra` karşılaştırması belleğin payını sınar.

Etkilenen bir telefonda önce normal bağlantıyı aç. Aynı tarayıcıyı, ekran yönünü ve önbellek koşulunu koru. Her seferinde tek koşulu değiştir. Cihaz zorlanıyor veya aşırı ısınıyorsa denemeyi durdur.

| Gözlem | Ayrıştırma adımı |
| --- | --- |
| Hiç oyun ekranı gelmiyor | Tam adres, yerel saat ve saat dilimi, ülke, tarayıcı hata metni, varsa HTTP kodu ve Cloudflare Ray ID kaydet. Aynı telefon ve güç ayarıyla Wi-Fi ve mobil veriyi karşılaştır. |
| Yükleme başladı, belli bir yerde kaldı | Son yüzdeyi, sahneyi ve varsa oyun içi uyarıyı kaydet. Ağ kaydı alınabiliyorsa ilk başarısız dosyanın yanıtına bak. |
| İntro veya menüden sonra sayfa yeniden başlıyor ya da tarayıcı hata sayfası açıyor | Aynı ağda ikinci cihazla karşılaştır. Sorunlu telefonda tarayıcıyı sabit tutarak güç tasarrufu kapalı ve açık dene. WebGL kurtarma ekranı, tam sayfa yenileme ve tarayıcının sekmeyi kapatmasını ayır. |

Ülke, operatör, alan adı, Cloudflare, güç tasarrufu ve bellek olası etkenler. Farklı ülkelerdeki iki farklı cihaz tek başına ülke farkını göstermez. İlk belgeye erişim hatasını araştırmak için 9. dalgayı beklemek gerekmiyor.

<a id="dalga9"></a>

### Dokuzuncu dalga • Bellek zirvesi ve yeni sokak takılması

Bellek en çok başlık ekranından yaklaşık bir saniye sonra artıyor. Bilgisayarda iPhone kimliğiyle, Chrome'un sayfa ve GPU işlemlerinin toplam tepesi:

| Profil | Önce, `59e4379` | Sonra |
| --- | ---: | ---: |
| Dengeli | 2.520 MB | 1.872–1.879 MB |
| Ultra Performans | 2.060 MB | 1.679–1.683 MB |

Tekrarlar arasında yaklaşık 100 MB oynama var. Bu bilgisayarın ekran kartı ASTC okumadığı için tablo sıkıştırılmış dokuların kazancını içermiyor. Mutlak değerleri Safari'ye taşıma. Koyulan 1.500 MB hedefine ulaşılamadı.

- **İntro (`a69644a`):** Galerideki araçlar her profilde resim. İkinci WebGL sahnesi açılmıyor. Araç artık dönmüyor ve altında gölge yok.
- **Dokular (`878ad08`):** Telefonlar harita dokularını ASTC olarak indiriyor (`tools/map/pack_astc.py`), dosya gelmezse WebP kullanılıyor. Sürüşte ölçülen dokular 242'den yaklaşık 172 MB'a indi. İlk ziyarette indirme yaklaşık 7,9 MB arttı. **WebP dokusu veya Beşiktaş arması değişirse aracı yeniden çalıştır.**
- **Resim kopyaları (`f36496a`):** Doku ekran kartına gidince sayfadaki kopyası siliniyor, WebGL bağlamı kaybolursa yeniden yükleniyor. Tabelalar GPU yerine bellekte boyanıyor.
- **Şehir tamponları (`4814727`):** Telefonda tamponlar baştan son boyutunda açılıyor ve yalnızca dolu kısmı gönderiliyor. **Harita değişirse `cityMap.ts` içindeki `MOBILE_ROOM` yeniden ölçülmeli.**
- **Yeni sokaklar (`tileGeometry.ts`):** Zemin çarpışma yüzeyleri en çok 1.000 üçgenlik parçalara bölünüyor. En uzun adım 12,9'dan 1,4 ms'ye indi. 186 sokakta 12 ve 24 m/s ile aracın yüksekliği ve hızı aynı kaldı. Ters dönmüş araçta sert dikey sarsıntı biraz arttı (2.100 denemede 1.300'den 1.359'a).
- **İşlemci (`cc76cbc`):** Yayaların dükkân listesi ve en yakın kıyı araması ucuzladı. Trafik ve fizik zaten küçüktü, değiştirilmedi.
- **Ses paketleri:** Sayfa belleği yerine `Blob` olarak tutuluyor.

Aynı duraklatılmış karede eski ve yeni sürümün ortalama farkı 255 üzerinden PC Yüksek'te 0,04, Performans'ta 0,04, Dengeli'de 0,12, Ultra'da 0,45. ASTC dokuları ayrıca bire bir kesitlerle karşılaştırıldı, görünür kayıp bulunmadı.

Bilerek bırakılan: şehir geometrisinin sayfadaki kopyası, yaklaşık 137 MB. Yeni sokaklar bu dizilere yazılıyor ve çevrimdışı bağlam kaybında veri buradan geri geliyor.

**Doğrulanmayan:** Safari, gerçek iPhone ve Android, ısınmış cihaz. İlk deneme önce normal bağlantıyla, sonra `/?safe` ile, daha önce çöken iPhone'da yapılmalı.

<a id="dalga8"></a>

### Sekizinci dalga • Ultra Performans

#### 7. dalgadan gelen telefon ölçümleri

Kullanıcının dört ekran görüntüsü 1066×480 ve `MD`. Her satır yaklaşık üç saniye. Son seride cihaz modeli ve her fotoğrafın hangi gölge/AA birleşimine ait olduğu teyit edilmedi. `MD` çoklu çizim yolunu gösterir. GPU zamanlayıcısı sonuç vermedi.

| Sahne | FPS | p95 ms | >100 ms kare | Ana ms | Fiz ms | Çiz ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Yalan, bariyer | 10,0 | 221,3 | 13 | 19,7 | 3,2 | 10,7 |
| Dört ipucu, ilk kart | 16,9 | 133,2 | 5 | 12,8 | 1,5 | 7,4 |
| Dört ipucu, dört kart | 11,3 | 344,2 | 6 | 20,7 | 2,4 | 10,6 |
| Eğitim, ilk alış | 12,5 | 199,9 | 11 | 16,3 | 3,4 | 8,9 |

Ana süresine Fiz ve Çiz dahil. Örneğin 10 FPS'de kare aralığı ortalama 100 ms, ölçülen döngü ise 19,7 ms. Farkı GPU süresi sayma. Tarayıcı, sürücü, ekran birleştirme ve döngü dışı beklemeler ayrıştırılmadı. Önceki M22 denemesinde 684×307 bulanıktı ve 15,1 FPS verdi. Kenar yumuşatma kapalı görünümü kullanıcı reddetti.

#### Uygulanan değişiklikler

- Grafik menüsü ve ilk kurulumda mobil sıra **Ultra Performans** (`ultra`), **Performans** (`low`), **Dengeli** (`medium`), **Kalite** (`high`). Son üçünün çizim profili ve masaüstü seçenekleri korundu. Kayıtlı tercihler otomatik değiştirilmez. İlk kez açanlarda zayıf GPU ailesi ve tarayıcının bildirdiği en fazla 4 GB bellek birlikte görülürse Ultra önerilir. Bu sinyaller her cihazda yok. Elle seçim mümkün. `src/quality.ts`, `src/settings.ts`, `src/ui/graphicsOptions.ts`, `src/ui/settings.css`.
- Ultra doğrudan tuvale çizer. Güneş gölge haritası kapalı, tarayıcı destekliyorsa tuval kenar yumuşatması açık. Gömülü koyuluklar ve temas gölgeleri kalabilir. Mat şehir yüzeyleri daha basit ışık hesabı kullanır. Cam, vitrin ve araç aynı parlaklık hesaplarını kullanmaya devam eder. Doku filtreleme üst sınırı 8× → 4×. `src/direct.ts`, `src/lighting.ts`, `src/world/paintKit.ts`.
- Bina ayrıntı eşikleri 45/100 m → 17/45 m, sokak ayrıntısı çarpanı 0,55 → 0,27. Sis 32–150 m. Şehir çiziminde 162 m arkasındaki parçalar elenir. Genel kamera, ufuk ve görev işaretleri için uzak düzlem değişmedi. Yakın çevre dışındaki nesneler daha belirgin değişebilir. 600 üçgeni aşan yol ve kit parçaları 24 m hücrelere bölünüyor. Worker ve ana iş parçacığı aynı kuralı kullanıyor. Fizik ve çarpışma verisi ayrı kaldı. Yükleme önceliği için eşzamanlı karo sayısı 10 → 6, tutma payı 96 → 64 m. `src/world/cityMap.ts`, `src/world/tiles/{batchPool,occlusion,tileGeometry,tile.worker}.ts`.
- Trafik, yaya, park etmiş araç ve kuş bütçeleri sırasıyla 5/8/10/5 → 2/3/4/0. Oyun evresine göre zaten daha az olabilir. Örneğin eğitimde hareketli trafik kapalı.
- 3B çözünürlük çarpanı 1,25 → 1,125 → 1,0625, ekran DPR'ı üst sınır. 856×384 görünümde 1070×480 → 963×432 → 909×408. En altta yaklaşık %28 daha az piksel çizilir. Arayüzün ölçeği sabit. Uyarlama 30 FPS'yi korumaya çalışır, oyuncunun FPS sınırı ayrı. Geçici takılmalar süzülür. Ultra'da pencere zamanı, 50 ms'ye kırpılmış ortalamadan ayrı sayılır. Kalıcı düşüşte basamak iner, toparlanmada hemen ileri geri geçmez.

#### Yerel karşılaştırma ve sınırlar

Masaüstü Chrome, dokunmatik 856×384, DPR 1,875. Aynı pakette, peş peşe, 1070×480 sabit ve her iki profilde 4 örnekli tuval kenar yumuşatması. Türkçe `trust` sahnesinin görünmesinden `tells` kartları başladıktan 2,7 saniye sonrasına kadar. Sonra Escape ile eğitime geçildi. Aşağıdakiler birer koşu, süreler telefon tahmini değildir.

| Ölçüm | Performans | Ultra Performans |
| --- | ---: | ---: |
| Hareketli intro, ölçülen kare | 1.001 | 1.003 |
| Kare başına ortalama üçgen | 303.013 | 150.505 |
| Üçgen sayısı p95 | 434.007 | 176.383 |
| Ortalama çizim çağrısı | 39,43 | 35,39 |
| Ortalama çizim gönderimi | 1,76 ms | 1,56 ms |
| Ortalama GPU | 2,89 ms | 2,43 ms |
| GPU p95 | 4,99 ms | 5,15 ms |
| Eğitim başlangıcı, ortalama üçgen | 284.562 | 169.645 |

İntroda ortalama geometri yaklaşık %50, ortalama GPU süresi %16 azaldı. **GPU p95 iyileşmedi.** Daha küçük hücreler eklenmeden önce Ultra introda ortalama 169.622 üçgen vardı. Daha çok parça CPU ve bellek maliyeti doğurabilir. Özellikle çoklu çizim desteği olmayan `GL` cihazları ayrıca ölç. Alt basamakta 909×408 ve 4 örnek doğrulandı. Arayüz okunaklı kaldı, uzak binalar daha sisli, çizgiler daha yumuşak.

Tam intro testinde 10 yerleştirme, ilkinden sonra sıfır acil yükleme, WebGL hatası yok, atlama sonrası eğitime geçiş başarılı. 100 ms üzerindeki 322 ve 103 ms aralıklar ilk görünür kareden önce, 127 ms aralık daha sonra görüldü. Takılmalar bitmiş sayılmaz. Yerel ağda 856×384 kurulum ekranında dört seçenek ve Başla aynı anda göründü. Performans bağlantısından Ultra seçilip yeniden yüklenince adres üzerindeki geçici tercih kalktı, kayıt ve ekrandaki `ULTRA` doğrulandı.

Tekrar için önce `npm run build`. Tarayıcı betikleri Chrome ve Node tarafından bulunabilen Playwright gerektirir. Ölçüm betiklerini sırayla çalıştır. Son iki çizim betiğine isteğe bağlı PNG yolu verilebilir.

```sh
node tools/check_quality.mjs
node tools/map/check_city_batches.mjs
node tools/check_recovery.mjs
node tools/check_intro_stream.mjs --ultra
node tools/check_mobile_draw.mjs "tier=ultra&pr=1.0625"
node tools/check_mobile_draw.mjs "tier=ultra&intro=trust"
node tools/check_mobile_draw.mjs "tier=low&intro=trust"
```

Kalite testi sentetik 30/15/60 FPS dizileriyle basamak düşüşü, bekleme ve geri çıkışı denetler. Şehir testi dönen ve yer değiştiren kamerada sis sınırını, sınırı geçen geometriyi ve sonradan eklenen parçaları iki çizim yolunda kontrol eder. Bağlantı ve grafik kurtarma testi eski mobil Düşük profilinde yeniden çalıştırıldı.

<a id="telefon8"></a>

#### 8. dalgayı telefonda deneme

Proje klasöründe `npm run build` ve `npm run preview -- --host <yerel-IPv4> --port 4173 --strictPort`. Güvenilir aynı Wi-Fi ağında verilen adrese sorguyu ekle. İlk kurulum çıkarsa Ultra Performans seçili kalsın, klip kapalı, FPS sınırı 60. Eski `aa=0`, `pr` ve `q` parametreleri normal denemeye taşınmasın. İlk kabul ekranı seçimi kaydeder. Daha önce kayıt varsa bağlantı tek başına onu değiştirmez.

| Deneme | Adres sonu |
| --- | --- |
| Önce aynı intro, bariyer ve kartlar | `/?tier=ultra&fps=detail&ftue&intro=trust` |
| Doğrudan eğitim sürüşü | `/?tier=ultra&fps=detail&ftue` |
| İsteğe bağlı eşit çözünürlük | `/?tier=ultra&fps=detail&ftue&intro=trust&pr=1.25` ve aynı sorguda `tier=low` |

Sayaçta `ULTRA` görünmeli. Aynı cihazda önce kartların olduğu anı, sonra ilk alış noktasını ve mümkünse birkaç dakika sonraki sürüşü kaydet. Model, tarayıcı, güç tasarrufu, çözünürlük, FPS, p95, >100 ms ve ikinci satır yararlı. 30 FPS için kare bütçesi 33,3 ms. Ortalama 30 olsa da tekrarlayan 100 ms üzeri kareler ve kontrol gecikmesi varsa sorun açık. Telefon aşırı ısınıyorsa dur. Yerel HTTP denemesi canlı alan adının erişilebilirliğini sınamaz.

<a id="devir"></a>

#### Sonraki geliştiriciye

1. 8. dalga sonucunu aynı telefon ve rotada al. Hâlâ 10–20 FPS ise çözünürlüğü daha da düşürmeden önce Android'de USB üzerinden Chrome performans kaydı al. Animasyon karesi, ana iş parçacığı, tarayıcı çizimi ve GPU beklemesini ayır. GPU sütunu boşsa süre uydurma. `fps=detail` ve `perf` sayaçlarını aynı anda kullanma. `src/debug.ts`, `src/frameDetails.ts`, `src/main.ts`.
2. 9. dalgada [açılış ayrımını](#acilis) uygula. Ağ yanıtı gelmişse açılış, intro, garaj ve eğitime geçişte eşzamanlı açılan atlasların ve GPU tamponlarının bellek zirvesini ölç. `src/bootAssets.ts`, `src/world/groundLook.ts`, `src/world/paintKit.ts` başlangıç noktaları. Önce en büyük dokulardan birinde cihaz destekli sıkıştırma dene. WebP yedeğini tut, görüntü ve açılış süresini karşılaştır. Bağlantı sorunu, sekme kapanması ve grafik bağlamı kaybını ayrı kaydet.
3. 10. dalga için gerçek vardiyada aynı rotada trafik açık ve kapalı karşılaştır. Fizik adımlarını, çarpışma hazırlığını ve en kötü kareleri izle. Eski kayıtlarda yalnızca fizik maliyeti tüm farkı açıklamıyor.
4. 11. dalgada gündüz ve akşamı aynı rota üzerinde karşılaştır. Oynanabilir cihazlarda 15 dakika sonunda tekrar ölç. M14/M22 yanında Honor 400 ve Mi 17T ile üst profil görünümünü doğrula. Ölçüm olmadan yeni kalite kaybı ekleme. Bu dalgada yayın yapılmadı.

<a id="dalga7"></a>

### Yedinci dalga • Mobil Düşük çizim yükü

- Şehirde bağımsız sokak eşyaları ve küçük ayrıntılar için 64 m yerine 16 m hücreler kullanılıyor. Önceden geniş bir yol parçası uzaktaki nesneleri de yüksek ayrıntıda tutabiliyordu. Aynı nesnenin yakın ve uzak modelleri birlikte geçiş yapıyor. Kamera, sis ve görüş açısındaki değişim hiçbir hücreyi etkileyemeyecek kadar küçükse tarama atlanıyor. Yeni nesne eklenince tekrar kontrol ediliyor. Binaların ayrıntı eşikleri, fizik ve görevler korunuyor.
- Ani kamera veya güneş sıçramasında aynı kareye sıkışan dört gölge şeridi tek geçişte çiziliyor. Normal hareket sırasında güncellemeler yine dört kareye yayılıyor. Işık kutusunun tamamen dışında kalan uzun parçalar eleniyor. Gölge listesi tüm yüklü şehir kapasitesine göre ayrılmak yerine gerektiğinde büyüyor.
- Zemin zaten dünya koordinatlarında. Mobil Düşük zemin materyali her köşe için aynı birim matrisi dokudan dört kez okumuyor. Renk, doku ve geçişler korunuyor.
- Düşük ayarın varsayılan çözünürlüğü, gölge çözünürlüğü ve kenar yumuşatması aynı. Uzak küçük nesneler daha erken sadeleşebilir. Orta, Yüksek ve masaüstü için kalite değişikliği yok. Ultra Performans eklenmedi.

#### Yerel ölçüm ve sınırlar

Masaüstü Chrome, dokunmatik 856×384, DPR 1,875, sabit 1070×480, Türkçe eğitim başlangıcı. `tools/check_mobile_draw.mjs` duran araçta kareleri örnekler. Sonra saati önce 0,8 ve ardından 0,1 konumuna atlatır. Son iki satır yalnızca bu yapay sıçramalarda şehir gölgesine gönderilen geometriyi sayar. Çizim çağrıları malzeme grupları bazında sayıldı.

| Ölçüm | Önce · dfb71b9 | 7. dalga |
| --- | ---: | ---: |
| Normal görünümde koşu başına ortalama üçgen, üçer koşunun aralığı | 327.408–328.906 | 294.953–316.154 |
| Üç koşunun ortanca üçgen sayısı | 328.276 | 301.889 |
| Çizim komutlarını hazırlama süresi, koşu ortalamaları | 1,27–1,31 ms | 1,26–1,30 ms |
| GPU süresi, koşu ortalamaları | 1,08–1,13 ms | 0,97–1,13 ms |
| Ani geçiş başına şehir gölgesi çizim çağrısı | 17 | 5 |
| İki geçişin şehir gölgesi üçgenleri | 281.203 / 271.376 | 163.675 / 158.493 |

Ani geçişlerde gölge geometrisi yaklaşık %42 azaldı. Bir geçişte çizilen beş grubun gölge kimlik dokuları toplam 15.392 bayt tuttu. Aynı grupların tam kapasite hesabı 325.832 bayt. Bu, yalnızca bu listelerin boyutu. Tüm oyunun belleği veya aktarım hızı ölçülmedi.

İlk denemede çizim komutlarının ana iş parçacığındaki ortalama süresi 1,48–1,59 ms'ye çıktı. Hücreleri gereksiz yere taramayı önleyen son değişiklikten sonraki değerler tabloda. Kamera sabitken ortanca üçgen sayısı yaklaşık %8 azaldı. Oyun içi trafik ve görünürlük farklılıkları var. Süre aralıkları örtüşüyor. **Telefonda FPS artışı kanıtlanmadı.** Hareketli rotada işlemci maliyetini ayrıca izle.

İntroda ilk on yerleşim eşleşti, ilkinden sonra acil çarpışma kurulumu olmadı. Bir koşuda sekizinci yerleşimden sonra 619 ms aralık görüldü. Sahne hazırlama ve çizim sürelerini de toplayan tekrarda bu sıçrama görülmedi. Örtü kalkmadan 322 ms, kalktıktan sonra ikinci yerleşimde 134 ms ölçüldü. Son aralıkta çizim komutları yaklaşık 2 ms tuttu. 619 ms kaydının nedeni bilinmiyor. Önceki altıncı dalga kaydından daha fazla uzun aralık var. Takılma sorunu açık kalıyor. Sabit kamera görüntülerinde yakın araç, zemin, yazılar ve bina gölgeleri benzer. Gölgeler kapatıldığında sokak aydınlanıyor, kenar yumuşatma kapatıldığında ince çizgiler basamaklanıyor.

Tekrar için `npm run build`, `node tools/map/check_city_batches.mjs`, `node tools/check_recovery.mjs`, `node tools/check_intro_stream.mjs` ve `node tools/check_mobile_draw.mjs` çalıştır. Tarayıcı kontrolleri Playwright ve Chrome kullanıyor. Çizim betiğinin ilk argümanı sorgu, ikincisi isteğe bağlı PNG yoludur. Örnek komut `node tools/check_mobile_draw.mjs "aa=0&sunshadow=0" deneme.png`. Ölçüm sırasında diğer tarayıcı testlerini kapat.

<a id="telefon"></a>

#### 7. dalga telefon karşılaştırması (tarihsel)

Yerel telefon testi için aynı güvenilir Wi-Fi ağında, proje klasöründen `npm run preview -- --host <bilgisayarın-yerel-IP-adresi>` çalıştır. Yerel sunucunun gösterdiği adresin sonuna aşağıdaki sorguları ekle. Canlıdaki `dfb71b9` bu iki yeni anahtarı okumaz. Sorgular ayarlara kaydedilmez. Test sırasında aynı sahneyi, yatay yönü ve çözünürlüğü koru.

| Deneme | Adres sonu |
| --- | --- |
| A · Mobil Düşük, normal görünüm | `/?tier=low&fps=detail&intro=trust&pr=1.25` |
| B · Sadece güneş gölgeleri kapalı | `/?tier=low&fps=detail&intro=trust&pr=1.25&sunshadow=0` |
| C · Sadece kenar yumuşatma kapalı | `/?tier=low&fps=detail&intro=trust&pr=1.25&aa=0` |
| D · İkisi de kapalı | `/?tier=low&fps=detail&intro=trust&pr=1.25&sunshadow=0&aa=0` |

Önce A ve D, fark belirginse B ve C. Aynı sahnede FPS, p95, 100 ms üzeri kare sayısı, Ana, Fiz, Çiz ve varsa GPU sürelerini karşılaştır. Sürüş için `intro=trust` yerine `ftue` kullan. 5. dalgadaki A/B/C farklı çözünürlük deneyiydi. Burada çözünürlük sabit.

### Cihaz bulguları • Dördüncü dalga sonrası

M22, Düşük, 1070×480, MD. Kullanıcı ilk açılış ve introda iyileşme bildirdi. Sürüş genellikle 10–20 FPS. İki ekran görüntüsü yaklaşık üçer saniyelik örneklerdir.

| Sahne | FPS | p95 kare aralığı | 100 ms üzeri |
| --- | ---: | ---: | ---: |
| İntro, güven çarpanı (`trust`) | 5,4 | 575,9 ms | 7 |
| Eğitim, Usta Kebap | 23,7 | 121,9 ms | 6 |

Canlı adreste bazen ilk sayfa bile gelmiyor, bazen intro veya menü sonrası kesiliyor. iPhone görüntüsünde sayfada birçok kez sorun oluştuğu yazıyor. Kullanıcı bazı Android cihazlarda da benzer veya aynı hatayı gördü. Kendi Honor 400'ünde bu açılmama hatası görülmedi. Önceki yavaş açılış bildirimi ayrı tutulmalı. Aynı sürümle Wi-Fi ve mobil veride etkilenen cihazları Honor 400 ile karşılaştır. İlk HTML yanıtı, kaynak indirme, WebGL kaybı ve sekmenin yeniden yüklenmesini ayrı kaydet. Platformların aynı sebeple etkilendiği, alan adı, operatör veya bellek kaynaklı olduğu doğrulanmadı.

### Altıncı dalga • İntro ve şehir akışı

- Mobilde bir sonraki çekimin başlangıç konumu hazırlanıyor. Önce mevcut aracın zemini, çarpışmaları ve görüntüsü tamamlanıyor. Şehri yüklemek için ayrılan 2 ms'den süre kalırsa yalnızca zaten indirilen bir parçanın çarpışma hazırlığına başlanıyor. Bu iş bir güncellemede yaklaşık 24 işlemle sınırlı. Tahmin için ek dosya istenmiyor. Ses süresi farklıysa gerçek konum yeniden hesaplanıyor. Hazır olmayan çarpışmalar gerektiğinde yine hemen kuruluyor. İntro bitince veya atlanınca tahmin temizleniyor.
- Mobilde acil olmayan çarpışma işleri için 48 işlem civarında duruluyor. Bu yumuşak sınır, çalışmakta olan adımı yarıda kesmiyor. Aracın altı için geçerli değil. Fizik alanı dışında kalan çarpışmalar, çizim verisi hâlâ tutuluyorsa güncelleme başına bir parça halinde kaldırılıyor. Uzun bir karede fizik zaten şehir akışını güncellediyse çizim aynı işi tekrarlamıyor. Bu arada araç taşınırsa yeni konum yine işleniyor.
- Masaüstü Chrome izinde sipariş kartları ve mesai fişi açılırken uzun tarayıcı çizim işlemleri görüldü. İntro kartlarının hareketi korunuyor, seçilen kartın gölgesi artık tek adımda değişiyor. Fişin tırtıklı kenarlarında tüm yüzeyi kaplayan iki konik desen yerine küçük üçgenler tekrarlanıyor. Karşılaştırmada yazılar ve yerleşim korundu, kenar yumuşatmasında küçük farklar var. Normal menü, 3B sahne kalitesi ve çözünürlük basamakları değiştirilmedi.

Yerel üretim paketini `node tools/check_intro_stream.mjs` ile dene. Playwright ve masaüstü Chrome, Türkçe, dokunmatik 856×384, DPR 1,875, Düşük, sabit 1070×480. Araç yerleştirmelerindeki sayaç farkları iki konum arasındaki acil kurulumları da kapsar. İlk 10 yerleştirmeden sonra intro atlanıp eğitime geçilir. `over100` satırları sırasıyla kare aralığı, son şehir güncelleme süresi, çarpışma işi, zaman ve yerleştirme sayısıyla başlar. 7. dalgadan itibaren son iki sütun sahne hazırlama ve onu da içeren toplam çizim komutu süresini ms cinsinden gösterir. Bu iki süre toplanmamalı. İlk 12 uzun aralık gösterilir. `longFrames` destekleniyorsa başlangıç, süre, betik süresi ve ekranı verir.

| Yerel Türkçe intro | Önce (`85e204a`) | Altıncı dalga |
| --- | ---: | ---: |
| İlk yerleştirme dahil acil çarpışma kurulumu | 6 | 1 |
| İlk yerleştirmeden sonraki acil kurulum | 5 | 0 |
| Bir şehir güncellemesinde gözlenen en yüksek çarpışma işi | 206 | 54 |
| İlk yerleştirmeden itibaren 100 ms üstü kare aralığı | 3 | 1 |
| En uzun kare aralığı | 285 ms | 261 ms |

Önce ve sonra birer normal hız koşusu. İlk araç yerleşimi ve son sürümdeki 261 ms aralık intro örtüsü kalkmadan önceydi. On yerleştirmede tam metreye yuvarlanan konumlar eski sürümle eşleşti. Önceki pakette `trust` geçişinde de sıfır acil kurulum vardı. M22'deki 5,4 FPS bu deneyle açıklanmadı. Tek bir büyük üçgen ağının Rapier kurulumu bölünmüyor. Son koşuda en uzun tek çarpışma adımı yaklaşık 9,5 ms sürdü.

`npm run build`, `node tools/map/check_city_batches.mjs`, `node tools/check_intro_stream.mjs`, `node tools/check_recovery.mjs` geçti. Sentetik testlerde erken kesme, tahminin iptali, acil zemin ve bütçe denetlendi. Ayrı bir Chrome koşusunda İngilizce `intro=mood` sonrasındaki fiş, araç tanıtımı ve atlamadan eğitime geçiş WebGL hatası olmadan tamamlandı.

Ek stres kontrolü `node tools/check_intro_stream.mjs --cpu4` geçti. Başlangıç ekranından sonra 4× CPU yavaşlatmada da ilk yerleştirmeden sonra acil kurulum yoktu. Buna rağmen görünür karelerde 100 ms üstü aralıklar tekrarlandı. Pano civarında 170 ms aralık, `-1_0` parçasında 61,7 ms tek çarpışma adımı kaydedildi. Bunlar ayrı ölçümler. Bir adımın kendi süresi hâlâ bütçeyi aşabilir. Zemin birleşimlerinde tekerlek takılması riski nedeniyle fizik ağını bölmedik. Önceki sürümle aynı koşulda 4× karşılaştırma yapılmadı.

M22 ölçümü için aşağıdaki A/B bağlantılarına ek olarak `/?tier=low&fps=detail&intro&pr=1.25` ile baştan izle. Ayrıntılı gösterge altyazı üstüne gelebilir. Temiz görünüm için `fps` parametresini kaldır. Masaüstü sonuçları telefon FPS'si olarak yorumlanmamalı.

### Beşinci dalga • M22 ölçümü

Kullanıcı C testinde (`pr=0.8`) belirgin kalite kaybı ve hâlâ zor oynanış bildirdi. Usta Kebap'a yaklaşırken 684×307 MD, 15,1 FPS, p95 121,8 ms ve 100 ms üzeri 7 aralık. 1070×480'e göre yaklaşık %59 daha az piksel çizildiği halde bu örnekte hedef tutmadı. Araç konumu ve çekim anı farklı. Çözünürlük düşüşünün FPS'yi azalttığı veya tek darboğazın CPU olduğu çıkarılamaz. **0,80 kalıcı profil veya adaptif alt basamak adayı değil.**

Gerçek M22'de aynı tarayıcı ve yatay konumla aşağıdaki iki yerel bağlantının ilk üç satırlık sonucunu kaydet. İkisi de güven çarpanı sahnesinden başlar. `pr` sadece bu bağlantıda adaptif çözünürlüğü sabitler. Birinde anlık yükleme olursa sırayı tersine çevirerek kontrol et.

- A `/?tier=low&fps=detail&intro=trust&pr=1.25`
- B `/?tier=low&fps=detail&intro=trust&pr=1`

İkinci satır çizilmiş karelerin ortalamasıdır. Ana, oyun döngüsünün ölçülen bölümünde geçen süredir ve sürücü beklemelerini de içerebilir. Fiz, fizik döngüsü ve parantez içinde kare başına adım sayısıdır. Çiz, çizim çağrılarının ana iş parçacığındaki süresidir. İkisi de Ana'ya dahildir. GPU, varsa WebGL zamanlayıcısıyla dört çizimde bir örneklenen çizim süresidir. GPU ve ana iş parçacığı aynı anda çalışabilir. Sonuç yoksa, uzantı desteklenmiyorsa veya `perf` sayacı kullanıyorsa GPU alanında çizgi görünür. Test ölçümü küçük ek maliyet getirebilir.

Max satırı aynı pencerede ölçülen en uzun ana iş parçacığı bölümünün sahnesini, süresini ve o karedeki fizik, çizim ve araç yerleştirme (Yer) sürelerini verir. Kareler arasındaki tarayıcı beklemeleri ve çizim sonrası klip kaydı bu süreye dahil değildir. Tek başına p95 ile aynı kare anlamına gelmez. Doğrudan `trust` ile başlamak, önceki sahneden geçiş maliyetini ölçmez. Geçiş sorununu ayrıca tam intro veya `intro=fired` ile incele.

`npm run build` ve `node tools/check_recovery.mjs` geçti. Masaüstü Chrome'da ayrıntılı ve sade gösterge, GPU zamanlayıcısı gizli durum, WebGL kaybı, dönüş ve yeniden başlatma kontrol edildi. Normal oyunda ölçüm kapalıdır. Gösterge ölçümleri dışarıya göndermez. Görüntü ayarları değişmedi.

### Dördüncü dalga • Açılışta kuyruk ve geçici bellek

- Mobilde ilk hazırlık ve bölge geçişi sırasında bir kerede en çok 10 yakın harita parçası işleniyor. Her parçanın görsel modeli ve çarpışma dosyası ayrı gelebiliyor. Sınır tek hazırlık kuyruğu için geçerli. Önceki bölgenin devam eden istekleri ve diğer kaynaklar bu sayıya dahil değil. Aynı bölgedeki yarım yükleme tekrar kullanılıyor. Eski zemin kaldırılacaksa yeni bölgenin indirilmesi bekleniyor. İntro kodu ve stili artık haritayla birlikte isteniyor.
- Sekiz parçalık ilk denemede intro ortalama 0,45 sn daha geç geldi. Ağır parçaları öne almak da yeterli olmadı. Son sürüm en yakından başlıyor. Kaldırılacak eski bölge yoksa hazır parçalar kalan indirmeler sürerken kuruluyor. Görüş mesafesi, çizim ayarları, fizik ve sürüşteki kare bütçesi korunuyor.
- Düşük mobil Beşiktaş introsunda ilk zeminden sonra dört geometri tamponunun bir sonraki büyümesi ölçülen boyuta sıçrıyor. Normal büyüme ve sürüş rezervi korunuyor. (9. dalgada `INTRO_GROWTH` kaldırıldı, yerini `MOBILE_ROOM` aldı.) On parçalık ara sürümde `__stream.batches()` üzerinden `mesh.setGeometrySize` çağrıları izlendi. Başlangıç ekranından introya bu dört grupta 20 ara boyut ve 4 son rezerv vardı. Yeni sürümde her grupta tek ara boyut ve aynı son rezerv var. Zemin ilk büyümeyi başlangıç düğmesi görünmeden yapabiliyor. Ara tahsislerde toplam köşe kapasitesi 3,24 milyondan 1,34 milyona indi. Bu birikimli tahsistir, aynı anda tutulan bellek değildir.

Yerel üretim paketi, masaüstü Chrome, her sürümde iki temiz oturum. Dokunmatik 844 × 390, DPR 2, Düşük, Türkçe, ilk açılış, `?perf&dev`. Yerel HTTP sunucusu JS, CSS, HTML, WASM, SVG ve JSON dosyalarını gzip ile sundu. Chrome ağ emülasyonu 10 Mbit/sn indirme, 100 ms gecikme. Başlangıç düğmesi görünür görünmez F3 ile panel kapatılıp düğmeye basıldı. İntro ölçütü `.intro` görünürken `.intro-cover.on` kalmaması. İstek sayıları Chrome ağ kaydında başlayıp henüz bitmeyen isteklerdir, tarayıcı kuyruğunu da içerir.

| Ölçüm | Üçüncü dalga `756a5da` | Dördüncü dalga |
| --- | --- | --- |
| Başlangıç düğmesi (sn) | 17,21 / 16,51 | 17,45 / 16,42 |
| Hareketli intro (sn) | 21,77 / 21,67 | 21,75 / 21,52 |
| Düğmeye kadar başlatılan harita GLB istekleri | 57 / 57 | 37 / 35 |
| İntroya kadar aynı anda bekleyen harita GLB istekleri, en yüksek | 36 / 39 | 19 / 19 |
| Aynı kaynaktan bekleyen tüm istekler, en yüksek | 70 / 77 | 39 / 51 |
| İntroya kadar tamamlanan aktarım | 23,69 MB | 23,69 MB |
| Ana JS yığını zirvesi (MiB) | 68 / 70 | 71 / 77 |
| Tamponlar dahil `backingStorageSize` zirvesi (MiB) | 244 / 281 | 271 / 258 |

Bellek için ana sayfanın `Runtime.getHeapUsage` değerleri yaklaşık 150 ms aralıkla örneklendi. Çöp toplama zamanı değişiyor. Fiziksel RAM, worker ve GPU toplamı ölçülmedi. Açılış hızında veya toplam bellek zirvesinde güvenilir iyileşme iddiası yok. İlk açılışın büyük kalemleri hâlâ yaklaşık 5,7 MB kit, 1,46 MB sedan, 1,4 MB ışık atlası, 1,18 MB fizik ve 0,86 MB harita JSON paketi.

Dört koşuda da introya kadar 65 harita GLB isteği, 57 hazır shader programı, başlangıç noktasında hazır şehir ve sıfır WebGL hatası görüldü. İntrodan yaklaşık 700 ms sonra alınan karelerde yol, araç, binalar, gölgeler ve arayüzde belirgin kayıp görülmedi. Hareketli karelerin kamera konumu biraz farklı. Gerçek telefonlarda 30 FPS, ısınma ve operatör bağlantısı ayrıca doğrulanmalı.

Dördüncü dalganın son paketinde `npm run build`, `node tools/map/check_city_batches.mjs`, `node tools/check_downloads.mjs` ve `node tools/check_recovery.mjs` geçti. Şehir testi artık yavaş dosya varken kuyruğun ilerlemesini, yarıda bırakılan hazırlığın tekrar kullanımını, sıralı kurulumu, zeminin korunmasını ve tek seferlik tampon büyümesini de sınar.

### Üçüncü dalga • Mobil ağda dosya kurtarma

- `tools/check_downloads.mjs` yerel HTTP sunucusundan üretim paketindeki ağ kodunu gerçek Chrome'a yüklüyor. Başka bir dosya 300 ms aralıklarla veri alırken eski sürümde ilk yanıtı hiç gelmeyen dosya ve yarıda duran dosya 35 saniye içinde ikinci kez istenmedi. Yeni sürümde veri akışı duran dosya yaklaşık 15, henüz yanıtı başlamayan dosya yaklaşık 30 saniyede kurtarıldı. Süreler toplam indirmeyi sınırlamıyor. Bağlantının tamamı durursa önceki 10 saniyelik eşik korunuyor.
- Kesilen yanıtın daha önce aktarılan kısmı tekrar eklenmiyor. Sürüm etiketi veya değişiklik tarihi farklıysa iki sürüm birleştirilmiyor. Bu alanlar yoksa sunucudaki bir değişiklik her zaman saptanamaz. İstenmeden gelen HTTP 206 yeniden deneniyor. Gerçek aralık istekleri tarayıcıya bırakılıyor. Parçalı kopya eksikse bekleyen kardeş istekler iptal edilip asıl dosyaya geçiliyor.
- `npm run build`, `node tools/check_downloads.mjs`, `node tools/check_recovery.mjs`, `node tools/map/check_city_batches.mjs` geçti. Yeni ağ testinde 503 sonrası kurtarma, 404, çevrimdışından dönüş, iptal ve eksik kopyadan asıl dosyaya geçiş de doğrulandı. Sürüm değişiminde beklenen akış hatası doğrudan okuyucuda sınandı.
- Bu değişiklikler oyun sayfası yüklendikten sonra çalışır. Alan adı, ilk bağlantı ve gerçek operatör kaynaklı sorunlar için telefon doğrulaması hâlâ gerekli.

### İkinci dalga • Oturumu koruma

- Eski `31adc95` paketinde Chrome çevrimdışıyken ana grafik bağlamının kaybı tetiklendiğinde yaklaşık 4 saniye sonra otomatik yenileme ve `ERR_INTERNET_DISCONNECTED` gözlendi. Bu, bildirilen sorunu üretebilen bir yol. Telefonlardaki asıl neden henüz bilinmiyor.
- Yeni sürüm grafik bağlamı kaybolduğunda çizimi ve simülasyonu bekletiyor. Bağlam geri gelirken şehir çizimindeki eski GPU kaynakları yeni bağlamda kullanılmıyor. İntro devam ediyor, sürüş güvenlik için duraklatılmış kalıyor. Dört saniye sonra oyuncu isterse yeniden başlatabiliyor. Bu işlem mevcut sürüşü sonlandırıyor.
- Kritik açılış hatalarında sayfa kendiliğinden yenilenmiyor. Kullanıcı yeniden denediğinde veya grafik seviyesi değiştirdiğinde sayfadan ayrılmadan önce oyun belgesi kontrol ediliyor. Kontrol başarısızsa kullanıcı aynı ekranda kalıyor. Kontrolden sonraki bağlantı kopmasını, tarayıcının sekmeyi kapatmasını veya ilk HTML'in hiç ulaşmamasını sayfa içindeki kod önleyemez.
- `npm run build` sonrasında Playwright ve Chrome bulunan ortamda `node tools/check_recovery.mjs` çalıştır. Test yalnızca yerel üretim paketini açıyor. Eksik ana dosya, çevrimdışı tekrar deneme, oyun yerine gelen farklı HTML, bağlantı dönünce tekrar deneme, grafik seçimi, introda bağlam kaybı, gecikmiş yanıt, eğitimde duraklatma ve yeniden başlatma geçti. Düşük ve Orta profillerde geri dönen görüntü ayrıca kontrol edildi. `node tools/map/check_city_batches.mjs` geçti. M14/M22, Honor 400 ve iPhone doğrulaması bekliyor.

## İlk uygulama dalgası • 24 Aralık 2026

- **1–3** Tavan kasası açılışta hazırlanıyor. İlk Düşük tanıtımında standart sedanla başlandığında dört aracın gerçek garajdan alınmış sabit görüntüleri kullanılıyor. Kısa tanıtımda araçlar dönmüyor. Görsel eksikse canlı garaj devreye giriyor. Tekrar izleme ve gerçek garaj 3B. Durağan sıralama sayfasında dünya çizimi duruyor. Açılış saati örtü altında bekliyor.
- **4–5** Mobil Beşiktaş için zemin, önemli yapılar ve bitki tamponları daha küçük aralıklarla ayrılıyor. Gerektiğinde büyüme yolu açık. İlk Düşük introda ikincil ses paketleri ertelendi. Tekil ses isteği beklemiyor. Uzak fizik dosyalarını indirme sırası henüz değişmedi.
- **6** Mobil Düşük artık bina ve sokak nesnesi gruplarını bir bütün olarak test ediyor. Bir bölümü görünen gruplar korunuyor. Kamera yanıtın geçerli olduğu alanın dışındaysa normal çizim yapılıyor. Gölge listesi bağımsız. 26 Aralık'tan beri bütün telefon kademelerinde açık.
- **7** Sokak engeli sınıflandırması her yerleşim için tekrarlanmıyor. Yeni bölgelerde 8 dışbükey gövde, 16 engel veya 128 yerleşim taramasından sonra süre bütçesi tekrar kontrol edilebiliyor. Aracın altındaki acil çarpışmalar bekletilmiyor. Tek büyük üçgen ağının Rapier içinde hazırlanması hâlâ kesintisiz.

### Ölçüm kaydı

Yerel üretim paketi, masaüstü Chrome, dokunmatik profil, 844 × 390 CSS piksel, DPR 2. Masaüstü sonuçlarından Samsung FPS tahmini yapılmamalı.

| Deney | Bulgular |
| --- | --- |
| Türkçe intro, 4× CPU yavaşlatma | Aynı yerel makinede önce `31adc95`, sonra yeni paket. Örtü kalkana dek yaklaşık 24,2 → 19,8 sn. İlk 9 saniyede ana çizim 37,6 → 41,0 FPS, p95 44,8 → 42,3 ms, ortalama üçgen 581.013 → 298.269. Sonradan oluşan program 1 → 0. 100 ms üzeri aralık 6 → 4, en uzunu 201 → 192 ms. Her paket bir kez ölçüldü. Yeni pakette 5,8 ve 6,4 sn civarındaki sıçramalar araştırılmalı. |
| Akış kontrolleri | Düşük profilde intro atlama, eğitim, duraklatma, Orta profilde serbest sürüş ve duraklatma geçti. Chrome'da `WEBGL_multi_draw` gizlenmişken de Düşük intro, atlama ve eğitimde WebGL hatası ya da bağlam kaybı olmadı. Bu kısa kontrol o yoldaki yoğun sürüş maliyetini ölçmüyor. |
| İlk açılış | İzlenen WebGL tampon ve doku tahsisleri yaklaşık 497 → 370 MiB. Önceki İngilizce ve sonraki Türkçe kayıtlar farklı koşular. Sürücünün fiziksel bellek tüketimi ölçülmedi. İlk araç tanıtımından eğitime tek WebGL bağlamı, gerçek garaj açıldığında ikinci bağlam. |
| Harita rezervi | Üç grupta intro 63,75 → 40,60 MiB, normal başlangıç 60,89 → 40,60 MiB, eğitim 65,77 → 40,60 MiB. Bu değerler geometri tamponları. Yukarıdaki kazanca eklenmemeli. Harita yeniden üretilirse tekrar ölçülmeli. |
| Gündüz sürüşü | `?mobile&dev&perf&tier=low&q=0`, F3 ile panel kapalı, serbest sürüş, `__perf.run([24,26,14],30)`. Aynı oturumda `__stream.occlusion.on` sırasıyla kapalı, açık, açık, kapalı. Ortalama gönderilen üçgenler 539.838 / 358.680 / 360.445 / 538.035. Yaklaşık %33 azalma. Bir açık koşuda 164 ms civarında tekil çizim sıçraması görüldü. Sebebi doğrulanmadı. |
| Görsel karşılaştırma | Aynı kamera ve sabit sahnede eleme açık ve kapalı iki çizim. 1266 × 585 çözünürlükte 83 kare çiftinin 67’sinde kanal başına 10/255 üzeri fark yok. En yüksek fark sayısı tek karede 218 piksel. İkinci turda aynı ayarla tekrar çizilen kontrol karelerinde eşik üstü fark sıfır. Piksel eşitliği garantisi yok. |
| Uzun rota | `__perf.black(true)` ve `__perf.bench('tour',32,false)` ile ilk gün batımı turunda 4.782 karenin 4’ünde karanlık satır uyarısı. Bu kontrol tek satırın %20’sini sınar. Tam ekran kararma kanıtı yok. Gün batımı tekrarında 0/4.787, gündüz 0/4.779, yoğun rotada 0/3.245. WebGL hatası saptanmadı. Hızlandırılmış test FPS kıyası için uygun değil. |

### Telefon doğrulaması ve sıradaki işler

1. Test sürümünde `?tier=low&fps` kullan. Aynı yolu `?tier=low&fps&occl=0` ile karşılaştır. Tanı ekranı aktif sürüş ve hareketli introda yaklaşık 3 saniyelik pencerelerde FPS, p95 kare aralığı, 100 ms üstü aralık sayısı, çözünürlük ve çoklu çizim desteğini gösterir. MD uzantının bulunduğunu, GL yedek yolu gösterir. Ekran dışarıya veri göndermez. Normal URL'de kapalıdır.
2. M14 ve M22’de soğuk açılış, erken atlama, eğitim, yoğun sokak, sahil, görev ara sahnesi, garaja girip çıkma, arka plandan dönüş ve en az 15 dakika sonunda gün batımını kaydet. Honor 400 ve Mi 17T’de görünüm ve akıcılığı kontrol et. Hedef hareketli bölümlerde ısınmış halde 30+ FPS, p95 yaklaşık 33,3 ms ve tekrarlayan 100 ms üstü takılma olmaması.
3. **İlk dalgadan kalan notlar** — Cephe ve mağaza ışık dokularında RGB kanalları farklı. Griye çevrilmemeli. Tek kanallı 512² yapı maskesinde olası tasarruf yaklaşık 1 MiB. Büyük atlas sıkıştırması, çoklu çizim desteği olmayan cihazlara özel maliyet, akşam aydınlatması ve adaptif eşikler ayrı denenecek. Görüş mesafesi, trafik, çözünürlük basamakları ve gölgeler ilk dalgada düşürülmedi.

Yerel doğrulama için `npm run build` ve `node tools/map/check_city_batches.mjs` çalıştırılır. Araç modelleri değişirse güncel üretim paketiyle ve Playwright kurulu ortamda `node tools/models/bake_intro_showroom.mjs` çalıştırılıp görseller kontrol edilir, ardından paket yeniden oluşturulur.
