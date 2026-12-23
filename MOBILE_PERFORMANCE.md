# Maps From Hell • Mobil performans sırası

Ana çalışma dalı `codex/mobile-30fps`, başlangıç `31adc95`. Samsung M14 ve M22'de Düşük ayarda ısındıktan sonra da en az 30 FPS hedefleniyor. Honor 400 ve Mi 17T'de mevcut görünüm ve akıcılık korunmalı. Kullanıcı kaliteye ve oyunun bozulmamasına öncelik veriyor. Yerel çalışmayı birleştirme ve canlı yayın ayrı kararlardır.

## Uygulama sırası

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
