# İstanbul ve araç görselleri için teknik devir

19 Aralık 2026 · Kaynak dal `codex/sedan-hd` · Başlangıç `main@6b5a1f7`

**Güncel değil:** haritanın bugünkü görünümü ve üretimi için [VISUAL_PASS.md](VISUAL_PASS.md) son bölümüne bak (23 Aralık 2026). Bu belge birleştirme öncesindeki durumu anlatıyor. Harita, araçlar ve geliştirme sunucusu aynı geçmişte. Oyun derlemesi Git'teki dosyalarla yapılabilir. Blender'dan yeniden üretim için ayrıca yerel kaynaklar gerekir. [VISUAL_PASS.md](VISUAL_PASS.md) önceki denemeleri, ölçümleri ve komutları içeriyor. Güncel harita tarifi için **Map quality pass**, araçlar için **HD player vehicles** bölümlerini kullanın.

## Dal geçmişi ve birleştirme

| Durak | İçerik |
|---|---|
| `6b5a1f7` | Görsel çalışma öncesi main. Yaya ızgarasının açılış düzeltmesi dahil. |
| `651181f` | İlk ışık ve malzeme geçişleri, cepheler, seyreltilen tenteler, ağaçlar ve ara araç sürümü. |
| `c93528a` | Lüleci Hendek'te 25 bina üzerinde pilot. |
| `0068f0c` | Ortak kitin iki ilçeye uygulanması. Son harita düzeltmelerinin girdi sürümü. |
| `97db1c1`, `570538d` | Harita, aktarım ve çizim düzeltmeleri, ölçümler ve üretim notları. |
| `6b5afd8`, `da84f4a` | Önce Emektar Sedan, ardından diğer yedi oyuncu aracı. |
| `08ee511` | Vite geliştirme sunucusunun ilk taraması ve dosya izleme kapsamı. |

Kontrol anında yerel ve uzak main aynıydı. Diğer dört Codex dalı bu dalın atası. Tek tek birleştirmek veya son araç commitini tek başına almak gerekmiyor. Yedi ek Claude worktree'sinin commitleri main geçmişinde bulunuyor. Kök çalışma ağacında ve ek worktree'lerde takip edilen dosyalarda bekleyen değişiklik yoktu.

Birleştirme henüz onaylanmadı. Onaydan sonra önce uzak main'i ve çalışma ağacını yeniden kontrol edin. Aşağıdaki ilk blok dal değiştirmez.

~~~powershell
git fetch origin
git status --short -uno
git worktree list
git rev-list --left-right --count main...codex/sedan-hd
git rev-list --left-right --count origin/main...codex/sedan-hd
git diff --name-status main..codex/sedan-hd
~~~

Her iki karşılaştırmanın sol sayısı sıfır, main uçları eşit ve takip edilen dosyalar temizse yerel işlem aşağıdaki kadar kısa olabilir. İleride main ayrışırsa önce farkı inceleyin. `--ff-only` bu durumda durur. İkili harita ve araç dosyalarını topluca bir tarafı seçerek çözmeyin.

~~~powershell
git switch main
git merge --ff-only codex/sedan-hd
~~~

Bu işlem eski commitleri korur. Push ayrı bir işlem. Birleştirme öncesi ve sonrasında aşağıdaki kontrolleri tekrarlayın. Çalışma klasörlerinde takip edilmeyen kaynaklar var. `git clean`, zorla dal değiştirme ve worktree silme bu akışın parçası değil.

## Yerel dosyalar ve kurtarma

Bu makinedeki yedek kökü `C:/PROJECTS/maps-from-hell-backups/`. Göreli yollar bu köke göre. Aynı diskteki kopyalar disk kaybına karşı koruma sağlamaz. Yerel dosyalar GitHub'a aktarılmaz.

| Yol | Ne saklıyor |
|---|---|
| `6b5a1f7-lookdev/assets/raw/`, `6b5a1f7-lookdev/public/` | İlk ham kaynaklar ve main'in oyun dosyaları. 2.193 takipli public dosyası main ile karşılaştırıldı. |
| `0068f0c-polish/base/map/` | Harita son geçişi için tam girdi. 520 dosya 0068f0c ile eşleşti. |
| `0068f0c-polish/kitfine2.blend` | Son ortak kitin düzenlenebilir sahnesi. Yanındaki kitfine2.glb ile oyundaki kit.glb aynı SHA-256 değerine sahip. |
| `fleet-6b5afd8/raw/`, `previous/`, `release/` | Ham Tripo, sedan pilotu sonrası sekiz araç ve son sekiz oyun modeli. İlk oyun sürümü için lookdev/public altına bakın. |
| `fleet-6b5afd8/sources/`, `fleet-6b5afd8/Blender-HD.zip` | Sekiz adet 4K dokusu içine kaydedilmiş .blend. Arşiv açılarak dosyalarla eşleştirildi. |
| `merge-safety-da84f4a/primary/` | Ana klasördeki 1.890 takip dışı dosya ile assets/raw altındaki 70 takipli kaynak dosyasının o andaki kopyası. |
| `merge-safety-da84f4a/karakoy/` | B worktree'sindeki 146 takip dışı dosyanın ayrı kopyası. 126 eşleşme, 20 Python önbellek farkı. |
| `merge-safety-da84f4a/inventory.csv` | Yukarıdaki iki kopyanın 2.106 satırlık SHA-256 dökümü. Son sütun primary için lookdev ile, karakoy için kök çalışma ağacı ile kıyas. |
| `merge-safety-da84f4a/editable/` | Son kit, Lüleci pilotu ve sekiz araçlık Blender arşivinin ek kopyası. |

Kök ve B worktree'sindeki yerel `.env` dosyaları, bağımlılıklar ve derleme çıktıları envantere dahil değil. Gizli ayarları repoya eklemeyin. Yeni bir çalışma ağacına kaynak taşırken önce eksik ham dosyaları alın. Git'teki güncel üretim betiklerinin üzerine eski kopyaları yazmayın. Git geçmişi için yedek kökündeki `merge-safety-da84f4a/history.bundle` dosyasını `git bundle verify` ile denetleyip ayrı, boş bir klasöre klonlayabilirsiniz.

## Harita üretimi

- Yol ve giydirilmiş sahneler `assets/raw/map/besiktas/`, ortak kit `assets/raw/map/kit/kit.blend`. Bu dosyalar Git dışında. Karaköy de oyunda `public/map/besiktas/` altından yükleniyor. Oyun modelleri, yerleşimler ve betikler Git'te.
- `tools/map/city_kit.py` ortak parçaları üretir. Cephe, zemin, dükkân, bitki, balkon ve kıyı parçaları tekrar kullanılır. İlçe, konum ve bina kimliği uygun cephe varyantını belirler. Paylaşılan sıva ve ahşap atlası ile köşe başına çevre gölgesi Blender'da hazırlanır. Son kit 881 modül ve 695.007 üçgen içerir.
- `polish_blocks.py` ve `ground_contacts.py` aynı 0068f0c girdisine karşı çalışır. Her biri değişen dosyaları verir. Tam klasörü ayrı bir konuma kopyalayıp önce geometriyi, ardından yerleşimleri üzerine uygulayın. Stadyum yamasını ve değişmeyen parçaları koruyun. 133 hücrede 56.224 yerleşim var. 4.979 konum veya dönüş düzeltildi. Yol ağı ve dışa aktarılan çarpışma dosyaları korundu. Dekoratif basamaklar ayrı çarpışma şekilleri taşımıyor.
- `src/world/tiles/` içinde ortak geometri, 16 bit renkler, ince nesnelerde görünürlük sınırları ve çoklu çizim olmadığında gruplama var. Hedef bölge hazır olana kadar önceki zemin tutuluyor. Geç gelen parçalar sabit kamera ve yakın gölge listelerini yeniliyor.
- `?luleci=city` ortak kitte örnek rotayı, `?luleci=after` pilotu açar. `?luleci=before` da güncel kiti gösterir. Gerçek eski görünüm için c93528a gerekir. Normal oyunda pilot GLB yüklenmez.

## Araç üretimi ve bağlantılar

- Blender 5.2 ve Node kullanılıyor. `npm ci` ile meshoptimizer dahil geliştirme bağımlılıklarını kurun. Her aracın girdi dosyası `assets/raw/vehicles/remake/<id>/<id>_h35_hd.glb`. Eski betik modellerinden sedanın taşıma parçaları ile motor sürücüsü alınır.
- `street_car.py` ham konum, normal ve UV dizilerini birlikte okur. Sarı yüzey ile çıta arasındaki renk farkı sadeleştirmede ek veri olarak kullanılır. `simplify_vehicle.mjs` her otomobil için metre cinsinden ayrı koruma bölgeleriyle taban, geniş paneller ve gövde sırasını izler. Otomobillerde bağımsız jant ve sabit davlumbaz vardır. Motorda ham dokulu iki tekerlek ayrılır, çamurluk kesiti içten kapatılır. Sürücünün diz, sele ve ayak konumları düzeltildi.
- WebP kalite 95, 4096 kare doku, Draco konum ve UV hassasiyeti 16 bit. `paint` opak kalır. RGB yüzey rengidir. Alfa `0.125 + 0.875 × boya payı` taşır. `src/coat.ts` sedanın `coat_sedan` ve diğerlerinin `coat_hd` dokularını aynı şekilde okur. Ham cam yansımaları korunur. Eski `coat_v4` önizleme desteği sürer. Hasar kaputu atlas yerine canlı boya rengini alır.
- Dört tekerli araçlarda `wheel_FL/FR/RL/RR`, motorda `wheel_F/R` fizik pivotlarına bağlanır. `socket_roof/mirror/rear/horn` tüm araçlarda bulunur. Takside `roof_sign` ayrı parçadır. Yükün yalnızca görsel konumu ve derinliği tabelaya göre ayarlanır. Kurye motoruna oyun kuralları gereği ağır sipariş verilmez.
- 8 araçta toplam 498.476 üçgen bulunuyor. Tam mip zinciriyle bir RGBA8 4K doku yaklaşık 85,3 MiB tutabilir. Garaj ayrı WebGL bağlamında çalışır. Araç önbelleği ve GPU sıkıştırması, cihaz profilleri ve fiziksel telefon ölçümleri sonraki değerlendirmeye bırakıldı.

## Açılış sorunu ve doğrulama

Yüzde 6, HTML içindeki ilk genişliktir. Bu sırada modüller henüz yükleniyor olabilir. Temiz Vite önbelleğinde 95 istek aynı anda bekledi. `vite.config.ts` bağımlılık taramasını index.html ile başlatır, iç worktree'leri ve ham kaynakları izleme dışında tutar, main.ts için ön hazırlık yapar. Chrome denemesinde GPU başlatma kaydı 15,8 saniyeden 1,4 saniyeye, yükleme katmanının kalkması yaklaşık 23,7 saniyeden 9,1 saniyeye indi. Bunlar tek makinede iki ayrı başlatma ölçümüdür. Kullanıcının tarayıcı profili ve kayıtları değiştirilmedi.

~~~powershell
npm run build
python -B tools/vehicles/check_street_cars.py
python -B tools/map/check_city_kit.py public/map/kit.glb --baseline C:/PROJECTS/maps-from-hell-backups/0068f0c-polish/base/map/kit.glb
python -B tools/map/check_city_polish.py --baseline C:/PROJECTS/maps-from-hell-backups/0068f0c-polish/base/map/besiktas
node tools/map/check_city_batches.mjs
~~~

Bu kontroller geçti. Normal açılış, kayıtlı taksi profili ve `?dev` sürüşü Chrome'da kontrol edildi. Araç geçişinde önceki testler her araç için 9 boya, 4 ayna süsü, 6 çıkartma ve 3 tavan eşyasını ve 7 yeni modelde hızlanma, tekerlek dönüşü ve yönlendirmeyi kapsadı. `?viewer` ile tekrar inceleyin. Çok yakın çekimde kaynak yüzey kusurları kalabilir. Mevcut büyük paket uyarısı ve isteğe bağlı sesin yedek yola düşmesi açılışı engellemedi.
