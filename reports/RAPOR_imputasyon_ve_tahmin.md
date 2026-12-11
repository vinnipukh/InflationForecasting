# Web Fiyat Verisinde İmputasyon, Fiyat Değişim Günleri ve Kategori 1 Tahmin Baseline'ı

*Rapor tarihi: 11 Aralık 2026. Repo: `InflationForecasting` (commitler `7b52f51` → `46bda88`).
Ham veri: `urazkagangunes/InflationResearchStudy` deposunun yerel kopyası (`InflationItems/Datas`).*

---

## 0. Özet

1. **Ham veri çok eksik.** Ürün-gün bazında 2026'nın büyük kısmı scrape edilmemiş. TÜFE sepet ağırlığıyla bakınca
   Ocak–Şubat'ın %95–97'si, Haziran–Temmuz'un %96'sı, Ekim'in %66'sı imputasyon gerektiriyor. Asıl sebep, marketlerin
   çoğunun bu aylarda hiç scrape edilmemiş olması.
2. **Wayback Machine imputasyon için meyve vermedi.** Ürünlerin çok azının arşiv kaydı vardı, kaydı olanların da
   genelde tek bir kaydı vardı ve arşivden çekmek çok yavaştı. Tam panelde eşleşen fiyat satırların yaklaşık
   %0.01'i. Ocak boşluğu backtest'inde ise endeks hatasını 0.1 puandan az iyileştiriyor.
3. **Geriye doldurmada (Ocak boşluğu) en iyi yöntem, fiyatları TÜİK gıda TÜFE'siyle hareket ettirmek.**
   48 günlük endeks hatası 1.58 puan; ürün başına zaman trendi + kur modeli 2.62 puan.
4. **Ortak bir "fiyat değişim takvimi" yok.** Haftalık broşür zincirleri (A101, Migros) sabit hafta günlerinde,
   ay başı zincirleri (Gürmar, Kim) ayın 1'inde fiyat değiştiriyor.
5. **Kategori 1 (gıda) tahmin baseline'ı:** ARIMA, SARIMA, AutoARIMA, VARIMA ve GARCH, ürün düzeyinde günlük tek adım
   tahminde **hiçbir senaryoda persistence'ı (son fiyatı tekrar etme) geçemedi.**
6. **Eksik değerleri lineer regresyonla doldurmak, NaN bırakmaktan her modelde belirgin biçimde kötü.**
   Persistence'ın hatası %0.98'den %1.74'e, ARIMA'nınki %1.35'ten %2.45'e çıkıyor.
7. **Eksik oranına göre ürün eleme (%90 / 80 / 75 / 70) sonucu neredeyse değiştirmiyor.**
8. **Ana karşılaştırma metriği olarak alt sınıf enflasyon oranları:** Web verisinden TÜİK yöntemiyle hesaplanan
   aylık alt sınıf enflasyonu, TÜİK'in açıkladığı değere 49 gıda alt sınıfında ortalama yaklaşık 4 puan uzak
   (medyan ~1.9 puan). Model eğitmeden yapılan forward fill bu farkı 4.23'ten 3.88 puana indiriyor; "enflasyon = 0"
   benchmark'ı 4.21. Farkın büyük kısmı taze meyve-sebzeden geliyor (orada ~8 puan, diğer gıdada ~2 puan).
9. **Literatür:** Basit persistence tipi benchmark'ı geçmek zor (Atkeson-Ohanian, Stock-Watson, RBA). Online fiyat
   verisiyle başarılı olan çalışmalar, ürün fiyatını değil **aylık enflasyonu** tahmin ediyor ve online endeksi
   ek bilgi olarak kullanıyor.

---

## 1. Veri

### 1.1 Kaynak

- Günlük market fiyatları, 13 COICOP kategorisi, yaklaşık 420 market/kaynak klasörü.
- Çoğu dosyada yalnızca `product_name, price` var; ürün kimliği, kategori veya URL yok. Ürünler normalize edilmiş
  (küçük harf, boşluk düzeltilmiş) isimle eşleştiriliyor.
- Alt kategori kodu: `sub_category_number` sütunu (7 haneli COICOP 2018 kalem kodu). Ekip bu kodları 3 Aralık 2026'da
  düzeltti; düzeltilmiş hâli kullanıldı.

### 1.2 Bilinen veri sorunları

| Sorun | Etki |
|---|---|
| Gürmar scraper'ında 6 Mayıs – 17 Ağustos arası sayfalama hatası: günde ~5 100 satır ama yalnızca 275 farklı ürün, ~19 kez tekrar | Bu dönem Gürmar için güvenilmez; `product-id` ancak 7 Mayıs'tan itibaren var |
| Marketlerin çoğu Haziran başında duruyor; 11 Ağu – 7 Eyl ve 23 Eyl – 6 Eki arasında yeniden scrape ediliyor | Haziran–Temmuz neredeyse tamamen boş |
| Gürmar `_1kg` satırları (kg fiyatı, ayrı satır) | Atıldı |
| Tarih bilgisi dosya adında olmayan dosyalar (ör. `onur_01.09.2026.csv` biçim dışı, `cagri_all_products.csv`) | Gıda klasöründe 189 dosya, tüm panelde 829 dosya atlandı |
| `kalemarketleri_prices_2026-08-25.csv` Marketzade klasöründe ama Kale'nin dosyası | Kale'ye yeniden atandı |
| Ürünlerin bir kısmında alt kategori kodu yok veya `0` | Kodsuz ürünler dışarıda; gıdada `0` → `01199` (diğer gıda ürünleri) |

### 1.3 Kategori 1 (01_Food) taranmış paneli

`src/forecasting/load_food.py` → `data/processed/food_scraped.parquet`

- 1 Şubat – 15 Kasım 2026, ürün-gün başına ortalama fiyat, imputasyon yok.
- 10 747 107 ürün-gün satırı, 189 128 ürün; bunların 105 234'ünün gıda alt kategori kodu var.
- Tahmin için uygun ürün (gıda kodu var, ilk gözlem ≤ 31 Ağustos): **82 714**.

---

## 2. İmputasyon çalışmaları

### 2.1 Tam panel imputasyonu (1 Ocak – 15 Kasım 2026, tüm kategoriler)

Kod: `src/imputation/` · Özet: `reports/imputation/IMPUTATION_SUMMARY.md`

**Amaç:** Bütün grupların aynı veriyle çalışabilmesi için her ürün, her gün için tam bir fiyat paneli.

**Yöntem (iki adım):**
1. **Wayback Machine:** Scrape verisi olmayan günler için arşivlenmiş ürün sayfaları çekildi. JSON-LD veya meta
   fiyat etiketinden fiyat çıkarıldı. Fiyat yalnızca ürün ismi paneldeki bir ürünle birebir eşleşirse
   (önce kesinlik) gözlem sayıldı.
2. **Ürün başına lineer regresyon:** fiyat ~ tarih, ürünün gözlenen günlerinden (scrape + Wayback) fit edildi.
   - Gözlemlerin arası interpolasyonla, ilk gözlemden önce ve son gözlemden sonra ekstrapolasyonla dolduruldu.
   - Tahminler [0.5 × en düşük gözlem, 2 × en yüksek gözlem] aralığına kırpıldı.
   - Tek gözlemi olan ürün sabit değerle dolduruldu.

Her satırda bir bayrak var: 0 scrape, 1 interpolasyon, 2 geriye ekstrapolasyon, 3 ileriye ekstrapolasyon, 4 Wayback.

**Kapsam:**
- 1 341 429 ürün, ~48.3 milyon ürün-gün, 422 kaynak klasörü.
- Dışarıda kalan 1 074 dosya: 829 tarihsiz dosya adı, 183 boş veya okunamaz, 62 isim/fiyat sütunu yok.
- **Wayback:** 207 market sitesi denendi, 70'inde fiyat içeren arşiv sayfası var. ~11.9 bin arşiv sayfası çekildi,
  3 789 ürün-gün birebir eşleşti. Bu, panelin ~%0.01'i; sonucu değiştirmiyor.

**Wayback neden meyve vermedi:**
- **Kapsam çok düşük.** Arşivde çoğunlukla marketlerin ana sayfası ve kategori sayfaları var; tek tek ürün
  sayfalarının çok azı arşivlenmiş. Kaydı olan ürünlerin de genelde boşluk boyunca tek bir kaydı var. Tek fiyat,
  ürünün o günkü seviyesini verir ama fiyat yolunu vermez.
- **Çok yavaş.** Wayback Machine istekleri sık sık bekletiyor ve sınırlıyor (rate limit); binlerce arşiv sayfasını
  çekmek çok uzun sürdü. Kazanılan veri miktarı bu maliyete değmedi.
- **Eşleştirme zor.** Arşiv sayfasındaki ürün ismi, scrape edilen isimle birebir aynı olmadıkça eşleştirme
  yapılmadı (önce kesinlik). Bu, eşleşen kayıt sayısını daha da düşürdü.
- Bu yüzden Wayback'i toplamaya devam etmedim. Bölüm 2.3'teki backtest de aynı sonuca varıyor.

**İmpute edilmiş payı (TÜFE 2026 sepet ağırlığıyla, alt kategori içinde marketler eşit ağırlıklı):**

| Oca | Şub | Mar | Nis | May | Haz | Tem | Ağu | Eyl | Eki | Kas (1–15) |
|---|---|---|---|---|---|---|---|---|---|---|
| %97 | %95 | %81 | %83 | %84 | %96 | %96 | %88 | %91 | %66 | %32 |

**Kategori bazında imputasyon payı (ürün-gün, ağırlıksız):**

| Kategori | İmpute % | Kategori | İmpute % |
|---|---|---|---|
| 01 Gıda | 82.2 | 08 İletişim | 85.6 |
| 02 Alkol-Tütün | 92.4 | 09 Eğlence-Kültür | 94.5 |
| 03 Giyim | 91.3 | 10 Eğitim | 94.2 |
| 04 Konut | 94.0 | 11 Lokanta-Otel | 99.6 |
| 05 Ev eşyası | 83.0 | 12 Sigorta | 94.7 |
| 06 Sağlık | 92.0 | 13 Kişisel bakım | 84.3 |
| 07 Ulaştırma | 97.4 | | |

**Uyarılar:**
- Ocak–Şubat'ın neredeyse tamamı, sonraki verilerden geriye ekstrapolasyon.
- Gürmar'ın Mayıs–Ağustos sayfalama hatası satırları bu panelde "gözlem" olarak duruyor.
- Ürün-günlerin ~%23'ünde kullanılabilir alt kategori kodu yok (çoğu giyim ve ev eşyasında `0`).
- Uzun boşluklardaki fiyat değişim günleri regresyonla geri getirilemez.
- Wayback doğruluk testi (`wayback_validate.py`: aynı gün hem scrape hem arşiv fiyatı olan ürünlerde karşılaştırma)
  yazıldı ama sonuçları repoda yok.

### 2.2 Ayın 1'i paneli

Kod: `src/imputation/first_of_month.py` · Çıktılar: `reports/imputation/first_of_month_*`

Her ürün için her ayın 1'inde tek bir fiyat. Öncelik sırası:
1. O gün gözlenen fiyat (scrape veya Wayback).
2. Yoksa bir önceki günün (önceki ayın son günü) ya da ayın 2'sinin gözlemi; ikisi de varsa önceki gün.
3. Yoksa ürün başına lineer regresyon değeri.

Sepet ağırlıklı paylar (marketler eşit ağırlıklı):

| Ay | Gözlenen % | Komşu gün % | Regresyon % |
|---|---|---|---|
| Oca | 2.7 | 0.0 | 97.3 |
| Şub | 2.7 | 0.0 | 97.3 |
| Mar | 16.0 | 3.3 | 80.7 |
| Nis | 17.9 | 3.5 | 78.6 |
| May | 17.5 | 2.3 | 80.2 |
| Haz | 8.0 | 1.7 | 90.3 |
| Tem | 3.7 | 0.0 | 96.3 |
| Ağu | 3.8 | 0.0 | 96.2 |
| Eyl | 16.8 | 2.0 | 81.2 |
| Eki | 20.1 | 2.1 | 77.8 |
| Kas | 68.2 | 3.4 | 28.3 |

Komşu gün kuralı payı en fazla ~3.5 puan artırıyor. Ay başı panelinde de ağırlığın büyük kısmı regresyon.

### 2.3 Ocak boşluğu: Wayback mi, regresyon mu? (backtest)

Kod: `src/backfill_test/` · Ayrıntı: `docs/backfill_test.md` (commit `f1fa523`)

**Soru:** Scraper'lar markete göre 17 Şubat – 13 Mart arasında başladı. 1 Ocak'tan başlangıca kadarki boşluk
yalnızca regresyonla mı, yoksa Wayback + regresyonla mı doldurulmalı?

**Yöntem:** Boşluk, gerçek fiyatların bilindiği yerde yeniden yaratıldı.
- Her marketin ilk 48 günlük fiyatları gizlendi; bu, gerçek boşlukla aynı uzunlukta.
- Gizli günler yalnızca gerçek boşlukta da elde olacak bilgiyle dolduruldu: pencere sonrasındaki fiyatlar, günlük
  USD/TRY, TÜİK aylık TÜFE ve pencere içindeki Wayback kayıtları.
- 12 market, 75 291 ürün.

| Yöntem | Açıklama |
|---|---|
| A0 geriye taşıma | Pencereden sonraki ilk fiyat geriye tekrarlanır (baseline) |
| A1 trend + kur | Δlog fiyat = α·gün + γ·Δlog USD/TRY, market başına fit |
| A2 gıda TÜFE | Fiyatlar TÜİK gıda TÜFE'siyle bire bir hareket eder (fit yok) |
| A3 trend + gıda TÜFE | Δlog fiyat = α·gün + β·Δlog gıda TÜFE, market başına fit |
| B Wayback | Yakalanan günlerde gerçek fiyat, arada log-lineer, öncesinde A2 (mükemmel ayrıştırma varsayımı) |
| Bg Wayback, gerçek yoğunluk | B gibi, ama gerçek boşluktaki Wayback kapsama yoğunluğuyla |

| Ölçü | A0 | A1 | **A2** | A3 | B | Bg |
|---|---|---|---|---|---|---|
| 48 günlük market enflasyonu hatası (mutlak, puan) | 4.06 | 2.62 | **1.58** | 3.36 | 1.49 | 1.56 |
| Fiyat hatası (MAPE, %) | 4.19 | 4.99 | 5.46 | 5.14 | 5.27 | 5.29 |
| Fiyat değişim günlerini bulma (F1) | 0.00 | 0.03 | 0.08 | 0.06 | 0.08 | 0.08 |

**Wayback'in gerçek boşluktaki kapsamı:** ürünlerin %11.8'i (127 387 üründen 15 060'ı) en az bir kayda sahip, ama
ürün-günlerin yalnızca %0.2'si. Kayıtlı ürün başına ortalama ~1 kayıt var.

**Çıkarımlar:**
- Regresyonu işe yarar kılan şey gıda TÜFE'si. Trend + kur (A1) yılbaşındaki sıçramayı kaçırıyor; gıda TÜFE
  Ocak'ta %6.6, Şubat'ta %6.9 arttı.
- TÜFE katsayısını market başına fit etmek (A3), fit etmemekten (A2) kötü. Nisan–Ekim'de aylık TÜFE değişimi
  katsayıyı belirleyecek kadar oynamıyor, bazı katsayılar negatif çıktı.
- Wayback, A2'nin üstüne mükemmel ayrıştırmada bile 0.02–0.09 puan ekliyor.
- Hiçbir yöntem fiyat değişim günlerini geri getiremiyor (F1 ≤ 0.08).
- Geriye taşıma (A0) ürün başına en düşük hatayı veriyor ama sıfır enflasyon gösterdiği için endeks hatası en kötü.
  Endeks için doğru ölçü enflasyon hatası.
- Marketler gıda TÜFE'sini birebir izlemiyor: Gürmar (%7.4) ve Migros (%5.6) daha hızlı, A101, Hapeloğlu ve Kale
  (%2.3–2.5) daha yavaş arttı. Tek markette A2'nin hatası 3.8 puana çıkabiliyor.

**Öneri:** Ocak boşluğu için gıda TÜFE'siyle regresyon (A2). Wayback imputasyon için toplanmaya değmez. 2.1'deki tam
panel bu öneriyi henüz uygulamıyor; orada hâlâ ürün başına lineer regresyon var.

### 2.4 Tahmin modellerinde eksik değer stratejileri (Kategori 1)

Ayrıntı: Bölüm 4. Burada yalnızca imputasyonla ilgili sonuçlar var.

| Strateji | Nasıl | Sonuç |
|---|---|---|
| **NaN bırak** | Eksik günler boş kalır; durum-uzayı modelleri (ARIMA/SARIMA) bu günleri kendi atlar | En iyi |
| **Lineer regresyon dolgusu** | Ürün başına fiyat ~ gün OLS çizgisi, yalnızca o pencerenin eğitim günlerinden fit, test penceresine uzatılır, [0.5·min, 2·max] kırpılır; gerçek günler değişmez | Her modelde belirgin biçimde kötü |
| **Forward fill** | Eksik gün = son gerçek fiyat (yalnızca ileri, geriye asla) | Modellerle denenmedi; yalnızca model eğitmeden TÜİK yöntemli endekste denendi (Bölüm 5) |
| Backward fill | Henüz denenmedi | Gelecek bilgisini geriye taşıdığı için eğitim/test ayrımında sızıntı riski taşır |

Lineer dolgunun kötü olmasının sebebi: doldurulan gün sayısı çok ve çizgi eğitim penceresinin sonrasına uzatılınca
gerçek fiyattan hızla uzaklaşan uydurma bir trend ekliyor. Model gerçek fiyat yerine bu değerlere uyum sağlıyor.

---

## 3. Fiyatlar hangi günlerde değişiyor? (hedef günler analizi)

Kod: `src/target_days/` · Ayrıntı: `docs/analysis.md` · 16 market, veri 6 Ekim 2026'ya kadar.

**Tanımlar:**
- *Normal fiyat:* indirimler filtrelenmiş raf fiyatı; %0.5'ten büyük düşüş 35 güne kadar indirim sayılır.
- *Değişim:* normal fiyatın bir önceki güne göre %0.5'ten fazla oynaması (iki gün de gözlenmiş olmalı).
- *Hedef günler:* bir tahmin modelinin çalıştırılacağı günler; tarihi evet/hayır'a çeviren herhangi bir kural.

**Bulgular:**
1. **Ortak bir takvim yok.** Gürmar pilotundaki kural (ayın 1, 14, 15, 16'sı + bayramlar) günlerin %19'unu seçiyor ve
   diğer zincirlerde değişimlerin %20'sini yakalıyor; rastgele seçimden iyi değil.
2. **Zincirin tipi belirleyici.** Haftalık broşür zincirleri sabit hafta günlerinde (A101 Cumartesi, Migros
   Perşembe), ay başı zincirleri ayın 1'inde (Gürmar, Kim, Cagri) değiştiriyor.
3. **Ayın günü tepeleri bir sonraki aya taşınmıyor** (lift 0.99). Hafta günü kuralları taşınıyor.
4. **Pazar hiçbir zaman hedef gün olmamalı:** günlerin %14'ü, değişimlerin %6.6'sı.
5. **Kalıcılık testi** (kural Şubat–Haziran'da seçilip donduruldu, Ağustos–Ekim'de puanlandı):

| Zincir | Kural | Ayda gün | Test kapsamı |
|---|---|---|---|
| A101 | Cumartesi (+ Çarşamba) | 4.3 (8.7) | %56 (%96) |
| Migros | Perşembe (+ Çarşamba, Cuma) | 4.3 (13) | %62 (%81) |
| Gürmar | 1, 3, 16 (ve 7, 8, 31) | 5–6 | %54 (sınırda) |
| Kim | 1'i dahil ayın günleri + kendi dünkü değişimi | ~10 | %58 (zayıf) |
| Macrocenter | Perşembe + Cuma | 8.7 | %56 (zayıf) |
| Hapeloğlu | yok | – | %50 için günlerin ~%45'i gerekiyor |

**Yöntem karşılaştırması** (her ayın 1'i başlangıç noktası, kural yalnızca geçmişten seçilir):

| Yöntem | Seçilen gün | Yakalanan değişim |
|---|---|---|
| Zincir başına en iyi kural | %18.5 | **%28.4** |
| Eğitimdeki en iyi 2 hafta günü | %28.6 | %37.8 |
| Gürmar pilot kuralı | %18.9 | %19.8 |
| Öğrenilmiş gün seçici (LightGBM) | %16.5 | %12.3 |

Öğrenilmiş seçici basit takvim kurallarına kaybediyor: ~900 zincir-gün öğrenmek için çok az.

**Sınırlamalar:** zincir başına 2–6 başlangıç noktası, ayın her günü 2–7 kez gözlenmiş; uzun ufuk testi tek bir 35
günlük bölme. Yıllık etkiler (Ocak zamları, Temmuz ücret ayarları) hiç gözlenmedi.

---

## 4. Kategori 1 tahmin baseline'ı (yalnızca fiyat geçmişi)

Kod: `src/forecasting/` (`load_food.py`, `scenarios.py`, `run_baseline.py`, `report_baseline.py`, `metrics_all.py`)

### 4.1 Amaç

Yalnızca ürünün kendi geçmiş fiyatlarını gören, imputasyonsuz bir baseline. İleride eklenecek modeller (dış
değişkenler, TÜİK ağırlıkları, ML modelleri) bu baseline'a göre değerlendirilecek. TÜİK'in açıkladığı değerler
hiçbir modele girdi olarak verilmedi.

### 4.2 Ürün seçimi ve senaryolar

- **Ürünler:** Kategori 1'in tüm marketleri, gıda alt kategori kodu olan ve ilk kez en geç 31 Ağustos 2026'da
  görülen ürünler (82 714 ürün). Sonradan eklenen ürünlere bakılmadı.
- **Eksik oranı:** 1 − (ürünün gözlendiği gün sayısı) / (ürünün marketinin herhangi bir şey scrape ettiği gün
  sayısı), 1 Şubat – 15 Kasım.
- **Senaryolar (ürün filtresi):** filtre yok; eksik oranı ≤ %90; ≤ %80; ≤ %75; ≤ %70.
- **Örnekleme:** Tüm ürünler için eğitim ~10 saat süreceği için her senaryoda **her 4 haneli alt kategoriden en
  fazla 300 ürün** rastgele seçildi (seed 0). Daha katı senaryoların örneği gevşek olanlarla örtüşüyor.
  Senaryo başına 4 434–4 463 ürün, birleşim 5 262 ürün. İlk pilot, alt kategori başına 30 ürünle yapıldı
  (sonuç aynı yöndeydi).
- **Varyantlar:** her senaryo için (a) NaN bırakılan, (b) lineer regresyonla doldurulan (Bölüm 2.4).

### 4.3 Train / test / validasyon bölmesi

Seri 1 Şubat – 15 Kasım 2026 (288 gün). **Genişleyen pencere:** her pencerede model, baştan eğitim sonuna kadarki
tüm gerçek gözlemlerle bir kez eğitildi. Sonra değerlendirme günlerinde parametreler yeniden öğrenilmeden günlük
**tek adım ileri** tahmin yapıldı; her günün tahmini o güne kadarki gerçek değerleri kullanıyor.

| Pencere | Eğitim | Değerlendirme |
|---|---|---|
| test1 | 1 Şub – 30 Nis | 1 May – 30 Haz |
| test2 | 1 Şub – 31 Ağu | 1 Eyl – 31 Eki |
| validasyon | 1 Şub – 31 Eki | 1 – 15 Kas |

- Planlanan "train 2 (Temmuz–Ağustos)" ayrı bir parça değil; test2'nin eğitimi Mayıs–Haziran ve Temmuz–Ağustos'u
  da içeriyor.
- Validasyon hiperparametre seçmek için kullanılmadı (model dereceleri sabit; AutoARIMA dereceyi yalnızca eğitim
  penceresinin AIC'sine göre seçiyor). Pratikte üçüncü bir ileri test penceresi.
- Bir ürün bir pencereye ancak eğitim penceresinde en az 10 gerçek gözlemi ve değerlendirme penceresinde en az bir
  gerçek fiyatı varsa giriyor.
- **Hata yalnızca gerçek scrape fiyatı olan günlerde ölçüldü**; doldurulmuş günler hiçbir zaman hedef değil.

### 4.4 Modeller

| Model | Tanım | Not |
|---|---|---|
| persist_obs | Tahmin = son gerçek gözlem | Eğitim yok; ana referans |
| persistence | Tahmin = modelin gördüğü serinin son değeri | NaN varyantında persist_obs ile aynı; lineer varyantta doldurulmuş serinin son değeri |
| ARIMA | ARIMA(1,1,1), log fiyat, sabit yok | statsmodels SARIMAX durum-uzayı; NaN günler atlanır |
| SARIMA | SARIMA(1,1,1)(1,0,0,7) | Haftalık mevsimsellik |
| AutoARIMA | AIC ızgarası p ∈ {0,1,2}, q ∈ {0,1}, d = 1 | pmdarima yerine kendi ızgaram |
| VARIMA | VARMAX(1,0), log fiyatın birinci farkı (= VARIMA(1,1,0)) | Aynı alt kategoriden 3'lü ürün grupları |
| GARCH | GARCH(1,1), sabit ortalama, log getiri | Fiyat tahmini = son fiyat + ortalama getiri; oynaklık ayrıca QLIKE ile ölçüldü |

- SARIMAX baseline'dan çıkarıldı: dışsal değişken verilmediği için SARIMA ile aynı olurdu.
- Durağanlık ve tersinirlik zorunlu kılındı. İlk koşuda birkaç ürün patlamıştı (hata ~10⁸ %). Tahmini son fiyattan
  e katından fazla uzaklaşan veya sonlu olmayan fit reddedilip persistence'a düşüldü ve sayıldı.
  Reddedilen fit sayısı (ürün-pencere): NaN varyantında ARIMA 52, SARIMA 42, AutoARIMA 41, VARIMA 42; lineer
  varyantta 45–165.
- Girdi: yalnızca fiyat geçmişi. Tarih özellikleri, TÜİK ağırlıkları veya başka değişken yok.

### 4.5 Sonuçlar: log fiyat tek adım hatası

Metrik: log fiyat tahmin hatasının ortalama mutlak değeri (%), tüm modellerin tahmin ürettiği ortak günlerde.
Üç pencere birlikte.

**NaN bırakılan varyant**

| Senaryo | Ürün | persistence | ARIMA | SARIMA | AutoARIMA |
|---|---|---|---|---|---|
| Filtre yok | 3 718 | **0.978** | 1.353 | 1.409 | 1.325 |
| ≤ %90 | 3 974 | **0.990** | 1.363 | 1.421 | 1.331 |
| ≤ %80 | 4 111 | **0.980** | 1.349 | 1.407 | 1.319 |
| ≤ %75 | 4 121 | **0.975** | 1.340 | 1.398 | 1.312 |
| ≤ %70 | 4 203 | **0.972** | 1.337 | 1.394 | 1.309 |

**Lineer regresyonla doldurulan varyant**

| Senaryo | persist_obs | persistence (dolu seri) | ARIMA | SARIMA | AutoARIMA |
|---|---|---|---|---|---|
| Filtre yok | 0.978 | 1.744 | 2.445 | 2.564 | 2.405 |
| ≤ %90 | 0.990 | 1.761 | 2.453 | 2.574 | 2.424 |
| ≤ %80 | 0.980 | 1.740 | 2.425 | 2.546 | 2.396 |
| ≤ %75 | 0.975 | 1.729 | 2.413 | 2.535 | 2.385 |
| ≤ %70 | 0.972 | 1.728 | 2.409 | 2.533 | 2.385 |

**Pencere bazında (filtre yok)**

| Pencere | Ürün | persist_obs | ARIMA | SARIMA | AutoARIMA | AutoARIMA (lineer dolgu) |
|---|---|---|---|---|---|---|
| test1 | 2 663 | **0.598** | 0.813 | 0.849 | 0.769 | 1.500 |
| test2 | 3 634 | **1.459** | 1.868 | 1.870 | 1.859 | 3.594 |
| validasyon | 3 637 | **0.609** | 1.070 | 1.245 | 1.013 | 1.425 |

Test2 (Eylül–Ekim) en zor pencere; bu dönemde zincirlerin çoğu ay başında topluca zam yaptı.

Beş senaryonun ortak 3 510 üründe de sonuç aynı: persistence 0.962, AutoARIMA 1.309, lineer dolguda AutoARIMA 2.370.

**GARCH ve VARIMA** her ürün-günde tahmin üretemiyor (GARCH en az 20 getiri ister, VARIMA grup fit'i başarısız
olabilir). Bu yüzden kendi ortak günlerinde, aynı günlerdeki persistence'la kıyaslandılar (NaN, filtre yok):

| Model | Gün | Model hatası | Aynı günlerde persistence |
|---|---|---|---|
| GARCH | 70 592 | 1.379 | **1.048** |
| VARIMA | 25 006 | 1.340 | **1.148** |

**GARCH oynaklık tahmini (QLIKE, düşük iyi):** NaN varyantında GARCH 8 400, sabit varyans 982. Fiyatların çoğu
günler boyunca hiç değişmediği için koşullu varyans neredeyse sıfıra iniyor. GARCH bu veride oynaklık için
kullanılamaz.

### 4.6 Tüm metrikler (fiyat seviyesinde, TL)

Kod: `src/forecasting/metrics_all.py` · Tüm senaryolar: `reports/model_metrics.csv`, `reports/model_metrics.html`

Tahmin edilen fiyat = gerçek fiyat × exp(log hata). R² (değişim): tek adımlık fiyat değişimi üzerinde 1 − SSE/SST;
0 "değişmez" tahmini kadar iyi, negatif ondan kötü. R² (seviye) ürünler arası fiyat farkı büyük olduğu için
persistence'ta bile ~0.9 çıkıyor ve modelleri ayırmıyor.

**Tablo A: ARIMA ailesi (filtre yok, 3 718 ürün, 152 933 ürün-gün)**

| Model | Eksik değer | MAPE % | sMAPE % | RMSE (TL) | MSE | R² (seviye) | R² (değişim) | MSLE |
|---|---|---|---|---|---|---|---|---|
| Persistence | NaN | **1.27** | **0.92** | **119.0** | 14 155 | 0.915 | 0.000 | **0.0066** |
| ARIMA | NaN | 1.64 | 1.30 | 125.4 | 15 715 | 0.906 | −0.110 | 0.0071 |
| SARIMA | NaN | 1.69 | 1.35 | 126.0 | 15 870 | 0.905 | −0.121 | 0.0073 |
| AutoARIMA | NaN | 1.62 | 1.27 | 120.4 | 14 485 | 0.913 | −0.023 | 0.0072 |
| Persistence (dolu seri) | Lineer | 4.24 | 1.63 | 267.4 | 71 514 | 0.571 | −4.05 | 0.0127 |
| ARIMA | Lineer | 4.96 | 2.32 | 267.6 | 71 592 | 0.571 | −4.06 | 0.0138 |
| SARIMA | Lineer | 5.06 | 2.44 | 267.6 | 71 629 | 0.570 | −4.06 | 0.0140 |
| AutoARIMA | Lineer | 4.90 | 2.29 | 267.6 | 71 627 | 0.570 | −4.06 | 0.0135 |

**Tablo B: GARCH ve VARIMA (her biri kendi günlerinde)**

| Model | Eksik değer | Ürün | Gün | MAPE % | sMAPE % | RMSE (TL) | R² (değişim) | MSLE |
|---|---|---|---|---|---|---|---|---|
| GARCH | NaN | 1 936 | 70 592 | 1.40 | 1.34 | 39.5 | −0.020 | 0.0059 |
| Persistence (aynı günler) | NaN | 1 936 | 70 592 | **1.06** | **1.01** | **39.2** | 0.000 | **0.0056** |
| VARIMA | NaN | 953 | 25 006 | 1.32 | 1.30 | 43.1 | −0.224 | 0.0064 |
| Persistence (aynı günler) | NaN | 953 | 25 006 | **1.13** | **1.11** | **39.0** | 0.000 | **0.0058** |
| GARCH | Lineer | 3 582 | 136 316 | 4.59 | 1.89 | 262.4 | −5.05 | 0.0135 |
| Persistence (aynı günler) | Lineer | 3 582 | 136 316 | **1.29** | **0.99** | **106.6** | 0.000 | **0.0070** |
| VARIMA | Lineer | 2 346 | 62 555 | 6.56 | 2.35 | 76.8 | −6.40 | 0.0112 |
| Persistence (aynı günler) | Lineer | 2 346 | 62 555 | **1.05** | **0.99** | **28.2** | 0.000 | **0.0043** |

Tablo B'deki RMSE'ler Tablo A ile doğrudan karşılaştırılamaz; gün ve ürün kümeleri farklı.

MASE da hesaplandı ama rapordan çıkarıldı: eğitim penceresinde fiyatı neredeyse sabit olan ürünlerde naive ölçek
sıfıra yaklaşıyor ve ortalama anlamsızlaşıyor.

### 4.7 Yorum

- **Persistence'ı geçen model yok**, ne senaryo ne pencere bazında. NaN varyantında log hata, aynı günlerdeki
  persistence'tan VARIMA'da ~%17, GARCH'ta ~%32, AutoARIMA'da ~%35, ARIMA'da ~%38, SARIMA'da ~%44 daha yüksek.
  R² (değişim) ölçüsünde persistence'a en yakın model AutoARIMA (−0.023).
- Sebep: market fiyatları çoğu gün hiç değişmiyor, değiştiğinde de basamak şeklinde (ay başı, broşür günü) ve büyük
  bir sıçramayla değişiyor. Doğrusal zaman serisi modelleri bu sıçramaları önceden göremiyor, aradaki günlerde de
  küçük ama gereksiz hareketler tahmin ediyor.
- **NaN bırakmak, lineer dolgudan her modelde iyi.** Durum-uzayı modelleri boş günleri doğal olarak atlıyor.
- **Eksik oranı eşiği önemsiz:** persistence hatası 0.972–0.990 aralığında.
- Bu sonuç literatürle uyumlu (Bölüm 6).

---

## 5. Ana karşılaştırma metriği: alt sınıf enflasyon oranları (TÜİK'e karşı)

### 5.1 Neden bu metrik

Bölüm 4'teki metrik, tek tek ürün fiyatlarının günlük tahmin hatası. Bu, enflasyon ölçümü açısından dolaylı bir
ölçü: bir modelin bir ürünün yarınki fiyatını iyi tahmin etmesi, o alt kategorinin aylık enflasyonunu iyi
ölçtüğü anlamına gelmiyor. Projenin asıl amacı enflasyon olduğu için ana karşılaştırma metriği olarak şunu
kullanıyoruz:

> Web fiyatlarından **TÜİK'in yöntemiyle** her COICOP 2018 alt sınıfı (5 haneli) için aylık enflasyon oranını
> hesapla, TÜİK'in o alt sınıf için açıkladığı aylık değişimle karşılaştır.

TÜİK'in açıkladığı değerler hiçbir hesaplamaya girdi olarak verilmedi; yalnızca değerlendirme hedefi.

### 5.2 Resmî veri

- Kaynak: TÜİK Veri Portalı, "COICOP 2018 alt sınıflarına göre TÜFE aylık ve yıllık değişim oranları"
  (2025 = 100), 3 Aralık 2026'da portaldan alındı.
- 49 adet 5 haneli gıda ve alkolsüz içecek alt sınıfı (0111x – 0123x) + genel TÜFE, Şubat – Kasım 2026.
- Dosya: `data/processed/tuik_subclass_mom.csv` (`src/forecasting/tuik_official.py`).
- Genel TÜFE aylık %: Şub 2.96, Mar 1.94, Nis 4.18, May 1.71, Haz 0.99, Tem 1.78, Ağu 1.84, Eyl 1.84, Eki 2.58,
  Kas 1.11. (Ağustos ve Eylül portalda ikisi de 1.84 görünüyor.)
- Alt sınıf ağırlıkları: TÜİK 2026 sepet ağırlıkları (`tuik_config.WEIGHT_TREE`, toplam sepet = 100).

### 5.3 Web tarafında alt sınıf enflasyonu nasıl hesaplandı

TÜİK yöntemi (InflationResearchStudy reposundaki `turkey_inflation.py` hesaplayıcısı, `_tuik_cpi` fonksiyonu):

1. **Aylık fiyat:** her (market, ürün) için ay içindeki günlük fiyatların ortalaması.
2. **Fiyat oranı:** ardışık iki ayda bulunan her (market, ürün) için `p(m) / p(m−1)`. Oranı [0.5, 2] dışında
   kalanlar scrape hatası sayılıp atılır.
3. **Elementer endeks (7 haneli kalem):** Jevons, yani oranların geometrik ortalaması:
   `I_kalem = exp( ortalama( log(p_m / p_{m−1}) ) )`.
4. **Alt sınıf (5 haneli):** kalemlerin ortalaması (TÜİK kalem ağırlığı yayımlamıyor).
5. **Üst düzeyler:** alt sınıflar TÜİK sepet ağırlıklarıyla toplanır; verisi olmayan alt sınıfın ağırlığı üst
   düzeyde diğerlerine dağıtılır.

Üç web endeksi karşılaştırıldı:

| Endeks | Veri | Eksik günler |
|---|---|---|
| **Ekip** | Ekibin `turkey_cpi_monthly_<ay>.csv` çıktıları, tüm ürünler, ekibin ürün eşleştirmesiyle | Ay ortalamasında yok sayılır |
| **Ham** | Bizim taranmış gıda panelimiz (`food_scraped.parquet`), 7 haneli kodlu ~121 bin ürün | Ay ortalamasında yok sayılır |
| **Forward fill (FF)** | Aynı panel | Son gerçek fiyatla doldurulur (ilk gözlemden itibaren, geriye asla) |

Hiçbir model eğitilmedi; bu bölüm doğrudan verinin TÜİK'e ne kadar yakın olduğunu ölçüyor.

### 5.4 Hata ölçüleri

Her alt sınıf-ay için fark = web aylık değişim − TÜİK aylık değişim (yüzde puan).

- **Ortalama mutlak fark (MAE):** farkın mutlak değerinin ortalaması.
- **Medyan mutlak fark:** aşırı değerlere dayanıklı özet.
- **Ağırlıklı ortalama mutlak fark:** alt sınıfın TÜİK sepet ağırlığıyla ağırlıklandırılmış MAE.
- **Ortalama işaretli fark (yanlılık):** negatifse web, TÜİK'ten düşük enflasyon gösteriyor.
- **Korelasyon:** web ve TÜİK aylık değişimleri arasında, tüm sınıf-aylar havuzlanarak.
- **İşaret uyumu:** web ve TÜİK aynı yönde (artış/azalış) mi.
- **Benchmark'lar:** "enflasyon = 0" (fiyat persistence'ı: fiyatlar değişmez) ve "geçen ayki resmî değişim"
  (enflasyon persistence'ı).

Dönem: Mart – Kasım 2026 (9 ay × 49 alt sınıf = 441 sınıf-ay). Kasım için web verisi yalnızca 1–15 Kasım'ı
kapsıyor, TÜİK ise tüm ayı.

### 5.5 Genel sonuç

| Endeks | Sınıf-ay | Ort. mutlak fark | Medyan mutlak fark | Ağırlıklı ort. mutlak fark | Ort. işaretli fark | Korelasyon | İşaret uyumu % |
|---|---|---|---|---|---|---|---|
| Ekibin web endeksi | 384 | 4.14 | 1.84 | 3.78 | -0.35 | 0.16 | 71 |
| Bizim panel, ham | 393 | 4.23 | 1.97 | 3.81 | -0.32 | 0.17 | 70 |
| Bizim panel, forward fill | 441 | 3.88 | 1.85 | 3.73 | -0.64 | 0.25 | 71 |
| Benchmark: enflasyon = 0 | 441 | 4.21 | 2.07 | 4.15 | -1.67 | – | – |
| Benchmark: geçen ayki resmî değişim | 441 | 5.40 | 2.43 | 5.03 | 0.31 | 0.15 | 65 |

**Okuma:**
- Üç web endeksi de TÜİK'e ortalama ~4 puan uzak; medyan fark ~1.9 puan. Ortalamayı birkaç aşırı sınıf-ay
  yukarı çekiyor.
- **Forward fill en iyisi** (MAE 3.88, korelasyon 0.25) ve tüm 441 sınıf-ayı kapsıyor. Ham panel ve ekibin endeksi
  Temmuz–Ağustos'ta veri olmadığı için daha az sınıf-ayı kapsıyor.
- **"Enflasyon = 0" benchmark'ı 4.21.** Ham panel (4.23) bu benchmark'ı geçemiyor; forward fill (3.88) ancak ~%8
  geçiyor. Bu, alt sınıf düzeyinde web verisinin TÜİK'e çok yakın olmadığını gösteriyor.
- "Geçen ayki resmî değişim" benchmark'ı en kötüsü (5.40): alt sınıf aylık değişimleri aydan aya çok oynuyor.
- Yanlılık negatif: web verisi TÜİK'ten ortalama 0.3–0.6 puan düşük enflasyon gösteriyor.
- Önceki ara raporda ekip endeksi için "4.41 vs 4.73" verilmişti; o karşılaştırma yalnızca Nisan–Kasım'daki ve
  ekip endeksinin değeri olan sınıf-aylar üzerindeydi. Buradaki tablo tüm Mart–Kasım dönemini kullanıyor.

### 5.6 Ay bazında

TÜİK ve web sütunları, alt sınıfların TÜİK ağırlıklarıyla ağırlıklı ortalaması (gıda grubu enflasyonunun
yaklaşığı); MAE sütunları alt sınıf bazında ortalama mutlak fark.

| Ay | TÜİK (ağırlıklı) | Ekip | Ham | Forward fill | Ekip MAE | Ham MAE | FF MAE | Ekip kapsam | FF korelasyon |
|---|---|---|---|---|---|---|---|---|---|
| Mart | 1.64 | 1.57 | 1.78 | 1.72 | 2.26 | 2.25 | 2.26 | %100 | 0.61 |
| Nisan | 3.51 | 1.24 | 1.21 | 0.55 | 2.39 | 2.48 | 2.73 | %100 | 0.48 |
| Mayıs | 0.69 | 1.45 | 1.23 | 0.79 | 3.89 | 3.74 | 3.98 | %100 | 0.50 |
| Haziran | 0.98 | 1.00 | 1.12 | 0.14 | 6.03 | 5.93 | 6.52 | %100 | 0.45 |
| Temmuz | 1.47 | 2.95 | 2.74 | 0.00 | 7.32 | 6.89 | 4.31 | %41 | 0.18 |
| Ağustos | 0.40 | 2.92 | 2.35 | 1.35 | 7.84 | 8.64 | 3.55 | %43 | 0.13 |
| Eylül | 0.13 | 0.64 | 0.63 | 1.10 | 3.60 | 3.55 | 3.76 | %100 | 0.39 |
| Ekim | 3.92 | 1.64 | 1.52 | 1.61 | 4.42 | 4.45 | 4.27 | %100 | 0.22 |
| Kasım (1–15 web) | 2.33 | 1.10 | 1.02 | 1.61 | 3.49 | 3.57 | 3.52 | %100 | 0.19 |

**Okuma:**
- **Mart en iyi ay:** ağırlıklı gıda enflasyonu TÜİK 1.64, web 1.57–1.78; alt sınıf korelasyonu 0.61.
- **Nisan ve Ekim'de web, TÜİK'in büyük sıçramalarını kaçırıyor** (Nisan TÜİK 3.51, web 0.55–1.24; Ekim TÜİK 3.92,
  web 1.52–1.64). Bu aylarda TÜİK'te taze meyve-sebze çok arttı.
- **Haziran–Ağustos zayıf:** marketlerin çoğu scrape edilmemiş. Ekip endeksinde Temmuz–Ağustos'ta alt sınıfların
  yalnızca %41–43'ünün değeri var.
- **Forward fill'in Temmuz'daki 0.00 değeri bir yapaylık.** Temmuz'da neredeyse hiç yeni fiyat yok; forward fill
  Haziran'ın son fiyatlarını taşıyor ve enflasyon sıfır çıkıyor. Ağustos–Eylül'de yeni fiyatlar gelince birikmiş
  artış o aylara yazılıyor. Forward fill'in Temmuz–Ağustos MAE'sinin düşük çıkması (4.31 ve 3.55), büyük ölçüde
  "sıfır enflasyon" tahmininin o aylarda gürültülü küçük bir örnekten daha isabetli olmasından geliyor.
- Kasım'da web yalnızca 1–15 Kasım'ı görüyor; ayın ikinci yarısındaki değişimler eksik.

### 5.7 Taze meyve-sebze ve diğer gıda

Taze meyve (0116x) ve taze sebze (0117x) alt sınıfları mevsimsel ve çok oynak. Diğer gıda ve içeceklerden ayrı
bakınca:

| Grup | Alt sınıf | Endeks | Sınıf-ay | Ort. mutlak fark | Medyan | Korelasyon |
|---|---|---|---|---|---|---|
| diğer gıda ve içecek | 35 | ekip | 270 | 2.23 | 1.50 | 0.24 |
| diğer gıda ve içecek | 35 | ham | 278 | 2.40 | 1.51 | 0.20 |
| diğer gıda ve içecek | 35 | forward fill | 315 | 2.16 | 1.61 | 0.32 |
| taze meyve-sebze | 14 | ekip | 114 | 8.67 | 4.56 | 0.16 |
| taze meyve-sebze | 14 | ham | 115 | 8.63 | 5.20 | 0.19 |
| taze meyve-sebze | 14 | forward fill | 126 | 8.18 | 4.60 | 0.26 |

| Grup | TÜİK aylık değişimin ortalama mutlak değeri | TÜİK aylık değişimin standart sapması |
|---|---|---|
| diğer gıda ve içecek | 2.51 | 3.04 |
| taze meyve-sebze | 8.47 | 13.84 |

**Okuma:**
- **Farkın çoğu taze meyve-sebzeden geliyor.** Bu 14 alt sınıfta ortalama mutlak fark ~8–9 puan; diğer 35 alt
  sınıfta ~2.2 puan.
- Taze meyve-sebzede TÜİK'in aylık değişimi tek ayda %50–70'e çıkabiliyor (standart sapma ~14 puan). Web
  verisindeki meyve-sebze ürünleri (paketli, belirli marketler) TÜİK'in pazar ve manav fiyatlarını izlemiyor.
- Diğer gıdada forward fill korelasyonu 0.32; yine düşük ama taze ürünlerden belirgin iyi.

### 5.8 Alt sınıf bazında

Her alt sınıf için Mart–Kasım ortalamaları. "0 benchmark MAE" = TÜİK aylık değişiminin ortalama mutlak değeri
(fiyatlar değişmez deseydik yapacağımız hata). FF korelasyonu 9 aylık seri üzerinde.

| Kod | Alt sınıf | Ağırlık | TÜİK ort. aylık % | FF ort. aylık % | Ekip MAE | Ham MAE | FF MAE | 0 benchmark MAE | FF korelasyon |
|---|---|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 0.84 | 1.10 | 0.91 | 1.05 | 1.08 | 1.28 | 0.42 |
| 01112 | Tahıl unları | 0.360 | 1.67 | 1.26 | 2.33 | 2.25 | 2.35 | 2.39 | -0.11 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 1.71 | 0.83 | 1.46 | 1.41 | 1.38 | 1.71 | -0.14 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 2.94 | 1.45 | 2.80 | 2.99 | 3.37 | 4.26 | 0.60 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 1.91 | 1.32 | 2.96 | 2.98 | 2.10 | 2.58 | 0.41 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | 1.52 | 0.88 | 2.55 | 2.65 | 2.26 | 2.63 | 0.60 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 1.46 | 1.46 | 1.44 | 1.43 | 1.60 | 1.58 | -0.01 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 2.24 | 0.67 | 2.53 | 2.52 | 1.92 | 2.24 | 0.68 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 1.66 | 1.35 | 1.46 | 1.46 | 1.92 | 1.95 | -0.30 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | 0.01 | -0.52 | 5.77 | 5.43 | 4.14 | 4.46 | 0.38 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | 2.16 | 1.86 | 4.57 | 4.52 | 3.71 | 3.52 | -0.10 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 1.80 | 1.25 | 0.64 | 0.76 | 1.11 | 1.83 | 0.53 |
| 01142 | Yağı alınmış süt | 0.056 | 2.10 | 0.64 | 1.56 | 3.76 | 1.57 | 2.20 | 0.58 |
| 01143 | Diğer sütler ve krema | 0.053 | 1.49 | 0.94 | 1.52 | 1.46 | 1.66 | 2.18 | 0.58 |
| 01145 | Peynir | 1.497 | 2.48 | 1.31 | 1.10 | 1.26 | 1.35 | 2.48 | -0.02 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 2.07 | 1.00 | 2.12 | 2.11 | 1.56 | 2.35 | 0.83 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 1.86 | 1.17 | 1.18 | 3.66 | 1.49 | 2.07 | 0.33 |
| 01148 | Yumurtalar | 0.601 | 1.37 | 0.47 | 4.09 | 4.25 | 6.40 | 6.86 | 0.54 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 0.85 | 0.92 | 1.77 | 1.78 | 1.76 | 2.22 | 0.47 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 1.98 | 1.24 | 1.12 | 1.16 | 1.49 | 2.06 | 0.29 |
| 01153 | Margarin | 0.073 | 2.37 | 1.65 | 2.83 | 2.69 | 3.19 | 3.71 | 0.69 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | 2.65 | 0.96 | 10.42 | 11.01 | 9.78 | 10.07 | 0.45 |
| 01162 | Turunçgiller, taze | 0.270 | -1.06 | 0.72 | 14.98 | 14.90 | 11.70 | 11.49 | -0.31 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -3.09 | 0.09 | 4.71 | 4.53 | 4.21 | 4.40 | 0.35 |
| 01164 | Üzümsü meyveler, taze | 0.056 | -2.09 | 0.66 | 6.84 | 6.72 | 7.00 | 6.69 | -0.39 |
| 01165 | Diğer meyveler, taze | 0.362 | 4.22 | 0.05 | 15.24 | 15.68 | 16.91 | 16.65 | -0.18 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 1.57 | 0.48 | 2.69 | 2.80 | 1.93 | 1.77 | -0.28 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 0.77 | 0.42 | 0.41 | 0.48 | 0.66 | 0.88 | -0.20 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 5.63 | 1.78 | 18.87 | 17.99 | 15.08 | 16.88 | 0.43 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | -0.00 | 1.51 | 13.84 | 13.87 | 14.96 | 15.74 | 0.53 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | -2.54 | 1.37 | 9.95 | 9.56 | 8.80 | 9.04 | 0.53 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 4.99 | 0.99 | 8.30 | 7.87 | 9.78 | 9.74 | -0.36 |
| 01175 | Yumrulu sebzeler | 0.352 | 7.84 | 1.57 | 10.78 | 10.63 | 11.70 | 11.50 | -0.54 |
| 01176 | Kuru baklagiller | 0.217 | 1.34 | 0.78 | 1.30 | 2.48 | 0.96 | 1.57 | 0.71 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 1.99 | 1.22 | 1.22 | 1.20 | 1.05 | 2.17 | 0.63 |
| 01181 | Şeker | 0.354 | 2.44 | 1.59 | 1.59 | 1.53 | 1.53 | 2.54 | 0.69 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 1.62 | 1.01 | 1.21 | 1.65 | 1.57 | 2.07 | 0.11 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 0.87 | 0.70 | 1.64 | 1.67 | 0.92 | 1.07 | 0.30 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | 0.73 | 0.60 | 3.09 | 3.14 | 3.06 | 2.99 | 0.14 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | 0.14 | -0.08 | 2.34 | 2.80 | 2.15 | 2.39 | 0.39 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | 1.74 | 1.04 | 3.25 | 3.29 | 2.57 | 2.67 | 0.35 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 1.94 | 2.07 | 1.81 | 1.83 | 2.12 | 2.63 | 0.40 |
| 01192 | Bebek mamaları | 0.088 | 1.40 | 1.42 | 2.05 | 2.28 | 2.18 | 1.74 | 0.27 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 2.69 | 1.46 | 2.16 | 2.08 | 2.00 | 2.69 | -0.22 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 1.60 | 0.96 | 1.69 | 1.94 | 1.80 | 2.00 | 0.11 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 1.14 | 1.09 | 1.95 | 1.88 | 1.97 | 1.44 | -0.54 |
| 01210 | Meyve ve sebze suları | 0.183 | 1.61 | 1.21 | 0.54 | 1.29 | 1.34 | 1.61 | -0.33 |
| 01220 | Kahve | 0.337 | 1.44 | 0.90 | 5.17 | 4.35 | 1.94 | 1.82 | 0.12 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 3.63 | 1.55 | 1.80 | 2.48 | 3.07 | 3.71 | -0.46 |

**Okuma:**
- **En küçük farklar** rafta duran, işlenmiş ürünlerde: kuruyemiş (01168, 0.66 puan), kuru baklagiller (01176),
  işlenmiş sebze ürünleri (01179), tahıllar (01111), süt (01141), peynir (01145), ekmek-unlu mamuller (01113).
  Ancak bunların bir kısmında TÜİK'in kendisi de az oynuyor; "0 benchmark" farkı da küçük.
- **En büyük farklar** taze meyve-sebzede (01165, 01171, 01172, 01162, 01175, 01174, 01161, 01173; 9–17 puan),
  yumurtada (01148, 6.4), sert çekirdekli meyvelerde (01163) ve balıkta (01131, 01133).
- **Forward fill 49 alt sınıfın 37'sinde "0 benchmark"ını geçiyor, 12'sinde geçemiyor.** Geçemediği alt sınıfların
  çoğu taze meyve-sebze; diğerleri kurutulmuş meyve (01167), kahve (01220), bebek maması (01192), çikolata
  (01185), işlenmiş balık (01133), işlenmiş et (01123) ve diğer gıda (01199).
- Alt sınıf bazında 9 aylık korelasyon çok değişken (−0.54 ile 0.83 arası); yoğurt (0.83), kuru baklagil (0.71),
  şeker (0.69) ve margarin (0.69) en iyi izlenenler. 9 gözlemle korelasyon da gürültülü.

### 5.9 Kümülatif enflasyon: Mart – Kasım 2026

Aylık değişimlerin zincirlenmesiyle (Şubat sonu = 100'den Kasım'a) her alt sınıfın toplam fiyat artışı. Bir ayı
eksik olan seri için kümülatif değer hesaplanmadı (–).

| Kod | Alt sınıf | Ağırlık | TÜİK Mar–Kas % | Forward fill % | Ham % | Fark (FF − TÜİK) |
|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 7.7 | 10.3 | – | 2.6 |
| 01112 | Tahıl unları | 0.360 | 15.9 | 11.9 | – | -3.9 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 16.3 | 7.7 | 7.7 | -8.6 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 29.1 | 13.8 | – | -15.3 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 18.3 | 12.5 | 1.0 | -5.8 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | 14.2 | 8.2 | 13.7 | -6.0 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 13.8 | 13.9 | 5.2 | 0.0 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 21.7 | 6.1 | – | -15.6 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 15.8 | 12.8 | – | -3.1 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | -1.5 | -4.7 | – | -3.2 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | 20.4 | 18.0 | – | -2.4 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 17.3 | 11.8 | – | -5.5 |
| 01142 | Yağı alınmış süt | 0.056 | 20.3 | 5.8 | – | -14.5 |
| 01143 | Diğer sütler ve krema | 0.053 | 14.0 | 8.8 | 12.2 | -5.2 |
| 01145 | Peynir | 1.497 | 24.6 | 12.4 | – | -12.2 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 20.0 | 9.3 | 19.6 | -10.7 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 17.9 | 11.0 | 39.9 | -6.9 |
| 01148 | Yumurtalar | 0.601 | 9.8 | 4.3 | – | -5.5 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 7.7 | 8.6 | 8.7 | 0.9 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 19.1 | 11.7 | – | -7.5 |
| 01153 | Margarin | 0.073 | 22.3 | 15.6 | – | -6.6 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | 19.7 | 9.0 | 17.8 | -10.7 |
| 01162 | Turunçgiller, taze | 0.270 | -17.2 | 6.7 | 44.1 | 23.9 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -25.3 | 0.8 | 11.5 | 26.1 |
| 01164 | Üzümsü meyveler, taze | 0.056 | -19.4 | 6.1 | 7.6 | 25.4 |
| 01165 | Diğer meyveler, taze | 0.362 | 19.0 | 0.4 | -19.6 | -18.6 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 14.7 | 4.4 | – | -10.3 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 7.2 | 3.8 | – | -3.3 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 28.3 | 16.5 | – | -11.8 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | -17.2 | 13.8 | 41.4 | 31.0 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | -25.0 | 12.9 | – | 37.9 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 46.0 | 9.3 | 21.1 | -36.7 |
| 01175 | Yumrulu sebzeler | 0.352 | 80.5 | 15.0 | – | -65.5 |
| 01176 | Kuru baklagiller | 0.217 | 12.6 | 7.2 | – | -5.4 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 19.4 | 11.5 | 10.8 | -7.8 |
| 01181 | Şeker | 0.354 | 23.9 | 15.1 | – | -8.8 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 15.4 | 9.4 | 8.2 | -6.0 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 8.0 | 6.4 | – | -1.6 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | 6.2 | 5.5 | 10.4 | -0.7 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | 0.9 | -0.7 | 1.1 | -1.6 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | 16.2 | 9.7 | – | -6.5 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 18.5 | 20.1 | – | 1.6 |
| 01192 | Bebek mamaları | 0.088 | 13.0 | 13.5 | 21.9 | 0.5 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 26.7 | 13.9 | – | -12.8 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 15.2 | 8.9 | – | -6.3 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 10.5 | 10.2 | – | -0.2 |
| 01210 | Meyve ve sebze suları | 0.183 | 15.3 | 11.4 | 9.5 | -3.9 |
| 01220 | Kahve | 0.337 | 13.5 | 8.3 | 34.8 | -5.2 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 37.2 | 14.8 | 17.6 | -22.5 |

Kümülatif farkın ortalama mutlak değeri (forward fill): **10.9 puan**, medyan 6.5 puan; korelasyon 0.41 (49 alt sınıf).

**Okuma:** Kümülatif düzeyde web ve TÜİK arasındaki ilişki aylık düzeyden daha güçlü, ama mutlak fark büyük:
aylık farklar birikiyor. Bu tablo, web verisinin 9 aylık enflasyon düzeyini alt sınıf bazında ne kadar
tutturduğunu gösteriyor.

### 5.10 Ürün eleme eşikleri bu metrikte de önemsiz

`index_fill_vs_tuik.py`, Bölüm 4'teki eksik oranı eşikleriyle (ürün düzeyinde filtre):

| Dolgu | Senaryo | Ürün | Sınıf-ay | Ort. mutlak fark | Medyan | Korelasyon | İşaret uyumu |
|---|---|---|---|---|---|---|---|
| ham | filtre yok | 121 019 | 393 | 4.23 | 1.97 | 0.17 | %70 |
| ham | ≤ %90 | 109 254 | 393 | 4.22 | 1.96 | 0.17 | %70 |
| ham | ≤ %80 | 103 099 | 392 | 4.21 | 1.95 | 0.18 | %69 |
| ham | ≤ %75 | 100 386 | 392 | 4.19 | 1.95 | 0.18 | %70 |
| ham | ≤ %70 | 96 050 | 391 | 4.18 | 1.93 | 0.19 | %69 |
| forward fill | filtre yok | 121 019 | 441 | **3.88** | 1.85 | **0.25** | %71 |
| forward fill | ≤ %90 | 109 254 | 441 | 3.88 | 1.88 | 0.25 | %71 |
| forward fill | ≤ %80 | 103 099 | 441 | 3.88 | 1.89 | 0.25 | %71 |
| forward fill | ≤ %75 | 100 386 | 441 | 3.88 | 1.89 | 0.26 | %71 |
| forward fill | ≤ %70 | 96 050 | 441 | 3.89 | 1.84 | 0.25 | %71 |

Eksik günü çok olan ürünleri atmak, alt sınıf enflasyonunun TÜİK'e yakınlığını değiştirmiyor (en fazla 0.05 puan).

### 5.11 En büyük sapmalar (ekip endeksi)

| Ay | Kod | Alt sınıf | Web % | TÜİK % | Fark |
|---|---|---|---|---|---|
| Ekim | 01171 | Yeşil yapraklı veya saplı sebzeler | 1.70 | 71.79 | −70.09 |
| Haziran | 01165 | Diğer meyveler, taze | −2.23 | 54.26 | −56.49 |
| Haziran | 01175 | Yumrulu sebzeler | 2.48 | 44.55 | −42.07 |
| Haziran | 01172 | Meyvesi yenen sebzeler | −3.39 | −37.64 | 34.25 |
| Ağustos | 01162 | Turunçgiller, taze | 15.56 | −17.92 | 33.48 |
| Ağustos | 01220 | Kahve | 32.62 | 0.64 | 31.98 |
| Ekim | 01165 | Diğer meyveler, taze | −2.52 | 27.82 | −30.34 |
| Temmuz | 01162 | Turunçgiller, taze | 16.25 | −12.97 | 29.22 |

Ağustos'taki kahve (+%32.6) büyük olasılıkla az ürünlü bir ayda birkaç ürünün fiyat sıçramasından ya da ürün
eşleştirme hatasından kaynaklanıyor; ayrıca kontrol edilmeli.

### 5.12 Önemli not: bu metrik ve tahmin modelleri

Tek adımlı tahminler gerçek fiyatı neredeyse aynen izliyor; aylığa toplandığında yine web endeksini verir. Bu
yüzden bu bölüm, bir tahmin modelinin başarısını değil web verisinin TÜİK'e ne kadar yakın olduğunu ölçüyor.
Modellerin enflasyon tahmin becerisini bu metrikle ölçmek için ay başından itibaren **çok adımlı** tahmin yapıp
(ör. 1 Ekim'de tüm Ekim fiyatlarını tahmin edip) Ekim alt sınıf enflasyonunu hesaplamak ve TÜİK'e karşı
yukarıdaki benchmark'larla karşılaştırmak gerekiyor. Bu henüz yapılmadı.

Bu metriğin bir üst sınırı da var: web verisinin kendisi TÜİK'e ~4 puan uzaksa, web fiyatlarını tahmin eden bir
model TÜİK'e bundan çok daha yakın olamaz. Önce verinin kapsamını (özellikle Haziran–Temmuz ve taze ürünler)
iyileştirmek gerekiyor.

---

## 6. Literatür analizi

### 6.1 Neden persistence'ı geçmek zor

Enflasyon (ve tek tek fiyatlar) güçlü biçimde kalıcı: bugünkü değer, yarınki değerin en iyi basit tahmini.
Fiyatlar "yapışkan"; aylarca değişmeyip sonra basamak şeklinde sıçrıyor. Bir modelin persistence'ı geçmesi için
**sıçramanın ne zaman ve ne kadar olacağını** önceden bilmesi gerekiyor. Yalnızca geçmiş fiyatı gören doğrusal
modeller (ARIMA ailesi) bunu bilemiyor; aradaki sakin günlerde de küçük, gereksiz hareketler tahmin edip hata
ekliyor. Bizim Bölüm 4 sonucumuz tam olarak bu.

### 6.2 Atkeson ve Ohanian (2001): AO benchmark'ı

- **Ne:** "Gelecek yılın enflasyonu = son dört çeyreğin ortalama enflasyonu." Model kurmak, parametre tahmin
  etmek yok.
- **Bulgu:** ABD'de 1984–1999'da Phillips eğrisi modelleri bu basit tahmini geçemedi.
- **Etki:** Sonraki çalışmaların çoğu yeni modelleri AO'ya (veya saf rastgele yürüyüşe) karşı sınıyor.
- **Persistence ile farkı:** persistence = son gözlem; AO = son 4 gözlemin ortalaması. İkisi de "geçmişi ileriye
  taşı" mantığında.

### 6.3 Stock ve Watson (2007)

- "Why Has U.S. Inflation Become Harder to Forecast?"
- 1985'ten beri neredeyse hiçbir çok değişkenli model, en iyi tek değişkenli modeli (UC-SV: gözlenmeyen bileşen +
  stokastik oynaklık) tutarlı biçimde geçemedi. Bazı dönemlerde iyi, bazılarında kötü.
- Önerdikleri UC-SV modeli, enflasyonu kalıcı (rastgele yürüyüş) ve geçici bileşene ayırıyor; iki bileşenin
  varyansı zamanla değişiyor. Sonraki çalışmalarda (RBA dahil) standart benchmark oldu.

### 6.4 Avustralya Merkez Bankası (RBA)

**RDP 2003-12, "The Real-Time Forecasting Performance of Phillips Curves":** Gerçek zamanlı verilerle Phillips
eğrisi modelleri, naif ve otoregresif benchmark'ları çoğu alt dönemde geçemedi. Yazarlar performansı hayal
kırıklığı yaratıcı buluyor.

**RDP 2009-06, "Inflation Volatility and Forecast Accuracy" (Hall ve Jääskelä):**
- Yöntem: UC-SV ve değiştirilmiş UC-SV (M-UC-SV), 10 yıllık kayan eğitim penceresi, **8 çeyrek ileri** tahmin,
  RMSE, örnek 1977–1992 ve 1993–2008 olarak ikiye bölünmüş.
- Benchmark: AO (8 çeyrek sonrası tahmin = son 4 çeyreğin ortalaması); "geçmesi zor olduğu için" seçilmiş.

| Ülke / dönem | AO | UC-SV | M-UC-SV | Kazanan |
|---|---|---|---|---|
| Avustralya 1977–1992 | 4.23 | **3.77** | 4.05 | Modeller |
| Avustralya 1993–2008 | **1.67** | 1.81 | 2.10 | **AO** |

- 1993–2008'de Avusturya, Kanada, Almanya, Japonya, İngiltere ve ABD'de iki model de AO'yu geçiyor; Fransa'da
  yalnızca UC-SV. İsveç ve Yeni Zelanda'da AO kazanıyor ya da berabere.
- 1977–1992'de Japonya'da iki model de geçiyor; Avusturya, Almanya, Yeni Zelanda ve İngiltere'de yalnızca
  M-UC-SV, Fransa ve İsveç'te yalnızca UC-SV; Kanada ve ABD'de hiçbiri.
- Makalenin özeti: iki model birlikte çoğu ülkede, iki dönemde de AO'yu geçiyor; yakın dönemde AO yalnızca on
  ülkeden birinde (Avustralya) açıkça üstün.
- Kanada ve İsveç rakamları tablodan otomatik çıkarıldı; PDF'ten doğrulanmalı.

**RDP 2010-03, "Modelling Inflation in Australia":** Klasik beklenti-eklemeli Phillips eğrisi ve mark-up modelleri,
yeni Keynesyen Phillips eğrisinden iyi. Alt kalem (disaggregated) modelleri toplam modellerle kabaca aynı sonucu
veriyor; belirgin kazanç yok.

**RBA Bulletin 2019, "Explaining Low Inflation Using Models":** Phillips eğrisi ve mark-up modelleri trimmed mean
enflasyonu açıklamak için kullanılıyor; personelin alt kalem modelleri var. Persistence'a karşı sistematik bir
karşılaştırma raporlanmıyor.

**Sonuç:** RBA'nın kendi çalışmalarında Avustralya için basit benchmark yakın dönemde geçilemedi. "RBA persistence'ı
geçti" denemez; doğru ifade: "bazı yeni modeller bazı ülke ve dönemlerde geçiyor, Avustralya'nın yakın döneminde
geçemiyor."

### 6.5 Makine öğrenmesi: Medeiros, Vasconcelos, Veiga ve Zilberman (2021)

- "Forecasting Inflation in a Data-Rich Environment: The Benefits of Machine Learning Methods", *Journal of
  Business & Economic Statistics* 39(1).
- ABD aylık enflasyonu, 1–12 ay ufuk; benchmark'lar rastgele yürüyüş, AR ve UC-SV; faktör modelleri ve 16 ML
  yöntemi; çok sayıda makro değişken.
- **Random forest tüm modelleri geçiyor**; ML modelleri tek değişkenli benchmark'ları özellikle 2001–2015'te geçiyor.
- Bizim için ders: benchmark'ı geçmek, **çok sayıda dış bilgi** (makro değişkenler) ve doğrusal olmayan modellerle
  mümkün oluyor; yalnızca serinin kendi geçmişiyle değil.

### 6.6 Online fiyat verisiyle enflasyon tahmini

**Cavallo ve Rigobon (2016), "The Billion Prices Project", *Journal of Economic Perspectives*:** Online fiyatların
resmî TÜFE'yi yakından izleyebildiğini ve resmî verinin güvenilmez olduğu ülkelerde alternatif ölçü
sağlayabildiğini gösteren temel çalışma.

**Aparicio ve Bertolotto (2020), "Forecasting Inflation with Online Prices", *International Journal of
Forecasting* 36(2):**
- Birden çok ülkede online fiyat endeksleri.
- Online endeksler resmî enflasyondaki eğilim değişimlerini bir aydan fazla önceden haber veriyor.
- Online endeksi kullanan 1 ay ileri tahmin, Bloomberg tahminci anketlerini geçiyor.
- Hedef: **aylık toplam enflasyon**; online endeks bir girdi.

**Macias, Stelmasiak ve Szafranek (2023), "Nowcasting Food Inflation with a Massive Amount of Online Prices",
*International Journal of Forecasting* 39(2):**
- Polonya, büyük online marketlerden gıda ve alkolsüz içecek fiyatları (2009'dan beri), gerçek zamanlı deney.
- Ham online fiyat değişimleri bile gıda enflasyonunu anlık tahmin etmeye (nowcasting) yardım ediyor; online fiyatları
  basit, yinelemeli optimize edilen bir modele eklemek isabeti artırıyor.
- COVID-19 sonrası online fiyatlı tahminler diğer yaklaşımlara göre iyileşiyor ve uzman yargısıyla yapılan
  tahminlere yakın kalıyor. Çalışma kâğıdı versiyonunda (NBP WP 302) online bilgiyi kullanmayan benchmark
  modellerden iyi olduğu belirtiliyor.
- Bizim projeye en yakın çalışma: aynı kategori (gıda), aynı veri türü (web'den market fiyatları), hedef **aylık
  gıda enflasyonu**.

**Powell, Nason, Elliott ve diğerleri (2018), "Tracking and Modelling Prices Using Web-Scraped Price Microdata:
Towards Automated Daily Consumer Price Index Forecasting", *JRSS Series A* 181(3):** İngiltere istatistik ofisi
(ONS) ile yapılan çalışma; web'den toplanan ürün düzeyinde günlük fiyatlardan günlük TÜFE takibi ve tahmini
hedefliyor. Ürün düzeyinde günlük fiyat modellemesine en yakın çalışma; ayrıntılı sonuçlarını okumadım.

**Cavallo (2018), "Scraped Data and Sticky Prices", NBER w21490:** Beş ülkede günlük online fiyatlar. Fiyat
değişim olasılığı son değişimden 40–90 gün sonra artıyor; rakip ürünler aynı gün değişiyor. Zamanlama takvimle
değil ürün düzeyinde süre ve senkronizasyonla modellenmiş (Bölüm 3 ile ilgili).

### 6.7 Alt kalem (disaggregated) tahmin

- **RBA RDP 2010-03:** alt kalem modelleri toplam modellerle kabaca aynı.
- **Cleveland Fed WP 15-19r:** alt bileşenleri ayrı modellemek (mallar tek değişkenli, hizmetler işsizlikle durum-uzayı
  modeli) toplam enflasyon tahminini nokta ve dağılım olarak anlamlı biçimde iyileştiriyor.
- **Cleveland Fed WP 23-34:** toplam enflasyonu doğrudan tahmin etmek en iyisi; alt bileşenleri toplamak tutarlı
  fayda sağlamıyor.
- **Kanıt karışık.** Alt kalemden toplama yapmak kendiliğinden kazanç getirmiyor.

### 6.8 Karşılaştırma tablosu

| Çalışma | Ülke | Veri | Hedef | Ufuk | Benchmark | Benchmark geçildi mi? |
|---|---|---|---|---|---|---|
| Atkeson-Ohanian 2001 | ABD | Makro | Toplam enflasyon | 4 çeyrek | AO (kendileri) | Phillips eğrileri geçemedi |
| Stock-Watson 2007 | ABD | Makro | Toplam enflasyon | Çeyreklik | Tek değişkenli (UC-SV) | Çoğu model tutarlı geçemedi |
| RBA RDP 2003-12 | Avustralya | Makro, gerçek zamanlı | Toplam enflasyon | Çeyreklik | Naif, AR | Hayır, çoğu alt dönemde |
| RBA RDP 2009-06 | 10 ülke | Makro | Toplam enflasyon | 8 çeyrek | AO | Çoğu ülkede evet; **Avustralya 1993–2008'de hayır** |
| Medeiros vd. 2021 | ABD | Çok sayıda makro değişken | Aylık enflasyon | 1–12 ay | RW, AR, UC-SV | Evet (random forest) |
| Aparicio-Bertolotto 2020 | Çok ülke | Online fiyat endeksi | Aylık enflasyon | 1 ay | Bloomberg anketi | Evet |
| Macias vd. 2023 | Polonya | Online gıda fiyatları | Aylık gıda enflasyonu | Anlık (nowcast) | Online bilgisiz modeller | Evet |
| **Bu çalışma (Bölüm 4)** | Türkiye | Online market fiyatları | **Ürün fiyatı, günlük** | 1 gün | Persistence | **Hayır** |
| **Bu çalışma (Bölüm 5)** | Türkiye | Online market fiyatları | Alt sınıf aylık enflasyonu (model yok) | Aynı ay | Enflasyon = 0 | Forward fill ile ancak ~%8 |

### 6.9 Bizim çalışmamız için çıkarımlar

1. **Persistence'ı geçememek normal.** Toplam enflasyonda bile zor; ürün düzeyinde günlük fiyatta (çoğu gün hiç
   değişmeyen, basamaklı seriler) daha da zor. Literatürde ürün düzeyinde günlük fiyat tahmininde persistence'ı
   geçen bir çalışma bulamadım.
2. **Başarılı online fiyat çalışmaları hedefi farklı tanımlıyor.** Aparicio-Bertolotto ve Macias vd. ürün fiyatını
   değil **aylık (gıda) enflasyonunu** tahmin ediyor; online fiyat endeksi modele bir girdi. Bizim de hedefi
   alt sınıf aylık enflasyonuna çevirmemiz literatürle uyumlu (Bölüm 5).
3. **Başarı dış bilgiyle geliyor.** Medeiros vd. çok sayıda makro değişken, online fiyat çalışmaları online endeksi
   kullanıyor. Bizim baseline'ımız bilerek yalnızca fiyat geçmişini gördü; sonraki adım dış bilgi eklemek (fiyat
   değişim günleri takvimi, kur, gıda TÜFE'si, rakip marketlerin fiyatları).
4. **Taze ürünler ayrı ele alınmalı.** Hem TÜİK'te hem literatürde en oynak ve tahmin edilmesi en zor kalemler; web
   verisi de bunları en kötü izliyor (Bölüm 5.7).
5. **Benchmark net olmalı.** Literatürde benchmark (RW, AO, AR, UC-SV, anket) her çalışmada farklı. Biz ürün
   düzeyinde persistence, alt sınıf düzeyinde "enflasyon = 0" ve "geçen ayki resmî değişim" kullanıyoruz.

### 6.10 Kaynaklar

- Atkeson, A. ve Ohanian, L. (2001). Are Phillips Curves Useful for Forecasting Inflation? *FRB Minneapolis
  Quarterly Review* 25(1). Özet: [Stock & Watson inceleme notu](https://scholar.harvard.edu/sites/scholar.harvard.edu/files/stock/files/forecastinginflation.pdf)
- Stock, J. ve Watson, M. (2007). Why Has U.S. Inflation Become Harder to Forecast? *JMCB* 39(s1). [NBER w14322 (ilgili çalışma)](https://www.nber.org/papers/w14322.pdf)
- RBA RDP 2003-12: [The Real-Time Forecasting Performance of Phillips Curves](https://www.rba.gov.au/publications/rdp/2003/pdf/rdp2003-12.pdf)
- RBA RDP 2009-06: [Inflation Volatility and Forecast Accuracy, bölüm 4](https://www.rba.gov.au/publications/rdp/2009/2009-06/for-inflation.html), [PDF](https://www.rba.gov.au/publications/rdp/2009/pdf/rdp2009-06.pdf)
- RBA RDP 2010-03: [Modelling Inflation in Australia](https://www.rba.gov.au/publications/rdp/2010/pdf/rdp2010-03.pdf)
- RBA Bulletin 2019: [Explaining Low Inflation Using Models](https://www.rba.gov.au/publications/bulletin/2019/jun/explaining-low-inflation-using-models.html)
- Medeiros vd. (2021): [JBES 39(1), RePEc](https://ideas.repec.org/a/taf/jnlbes/v39y2021i1p98-119.html)
- Aparicio ve Bertolotto (2020): [IJF 36(2), RePEc](https://ideas.repec.org/a/eee/intfor/v36y2020i2p232-247.html)
- Macias, Stelmasiak ve Szafranek (2023): [IJF 39(2), RePEc](https://ideas.repec.org/a/eee/intfor/v39y2023i2p809-826.html), [NBP WP 302](https://static.nbp.pl/publikacje/materialy-i-studia/302_en.pdf)
- Powell vd. (2018): [JRSS A 181(3), White Rose](https://eprints.whiterose.ac.uk/123789/)
- Cavallo, A. (2018). Scraped Data and Sticky Prices: [NBER w21490](https://www.nber.org/papers/w21490)
- Cleveland Fed: [WP 15-19r](https://www.clevelandfed.org/-/media/project/clevelandfedtenant/clevelandfedsite/publications/working-papers/2016/wp1519r.pdf), [WP 23-34](https://www.clevelandfed.org/-/media/project/clevelandfedtenant/clevelandfedsite/publications/working-papers/2023/wp2334.pdf)

---

## 7. Sınırlamalar

- Tahmin baseline'ı ürünlerin bir örneğiyle yapıldı (alt kategori başına en fazla 300); tüm 82 714 ürün eğitilmedi.
- Haziran–Temmuz'da çoğu marketin verisi yok; test1'in Haziran'ı büyük ölçüde Gürmar'dan geliyor ve Gürmar bu
  dönemde sayfalama hatalı.
- Bazı Gürmar gıda ürünlerinde alt kategori kodu hâlâ boş; bunlar dışarıda.
- Ürün kimliği isimle eşleştiriliyor; ismi değişen ürünün serisi bölünüyor.
- Model dereceleri sabit tutuldu (AutoARIMA hariç); hiperparametre araması yapılmadı.
- Lineer dolgu, eğitim penceresindeki gözlemlerle fit edilip test penceresine uzatıldı; pencere içi interpolasyon
  (sızıntı riskli) denenmedi.
- TÜİK karşılaştırmasında resmî değerler portaldan elle aktarıldı (Ağustos ve Eylül genel TÜFE portalda ikisi de
  1.84 görünüyor).
- 2.1'deki Wayback doğruluk testi sonuçlanmadı.

## 8. Sonraki adımlar

1. Forward fill (ve kontrollü backward fill) varyantını modellerle eğitip NaN ile karşılaştırmak.
2. Ay başından çok adımlı tahmin yapıp alt kategori aylık enflasyonunu TÜİK'e karşı değerlendirmek.
3. SARIMAX'ı anlamlı dışsal değişkenlerle denemek (hafta günü / ayın günü, zincirin fiyat değişim günü,
   Bölüm 3'teki kurallar).
4. Ocak boşluğunu gıda TÜFE'siyle (A2) doldurup tam paneli güncellemek.
5. Taze meyve-sebze için ayrı veri kaynağı (hal fiyatları) veya ayrı model düşünmek; Ağustos kahve sıçraması gibi
   tek tek sapmaları kontrol etmek.
6. Haziran–Temmuz scrape boşluğunu kapatmak; alt sınıf metriğinin en zayıf olduğu aylar bunlar.

---

## 9. Dosyalar ve yeniden üretme

| Konu | Kod | Çıktı |
|---|---|---|
| Tam panel imputasyonu | `src/imputation/build_panel.py`, `impute.py`, `wayback_*.py` | `data/processed/imputed/`, `reports/imputation/` |
| Sepet ağırlıklı paylar | `src/imputation/weighted_share.py`, `plot_imputed_share.py` | `reports/imputation/*.png`, `*.csv` |
| Ayın 1'i paneli | `src/imputation/first_of_month.py` | `data/processed/first_of_month.parquet` |
| Ocak boşluğu backtest | `src/backfill_test/` | `docs/backfill_test.md` |
| Fiyat değişim günleri | `src/target_days/` | `docs/analysis.md`, `reports/target_days/` |
| Gıda paneli | `src/forecasting/load_food.py` | `data/processed/food_scraped.parquet` |
| Senaryolar | `src/forecasting/scenarios.py` | `data/processed/food_selection.parquet` |
| Modeller | `src/forecasting/run_baseline.py` | `data/processed/food_baseline_errors.parquet` |
| Rapor ve metrikler | `src/forecasting/report_baseline.py`, `metrics_all.py` | `reports/model_metrics.*` |
| TÜİK resmî değerler | `src/forecasting/tuik_official.py` | `data/processed/tuik_subclass_mom.csv` |
| TÜİK karşılaştırması | `src/forecasting/compare_tuik.py`, `index_fill_vs_tuik.py` | `reports/tuik_method_scores.csv`, `data/processed/tuik_method_index.parquet` |
| Alt sınıf enflasyon tabloları | `src/forecasting/subclass_tables.py` | `reports/_fragments/*.md` (Bölüm 5 ve Ek A–B) |

```bash
uv run python -m src.forecasting.load_food          # gıda paneli
uv run python -m src.forecasting.scenarios          # ürün seçimi
uv run python -m src.forecasting.run_baseline       # modeller (~1 saat, örnek üzerinde)
uv run python -m src.forecasting.report_baseline    # log hata tabloları
uv run python -m src.forecasting.metrics_all        # tüm metrikler
uv run python -m src.forecasting.compare_tuik       # ekibin web endeksi vs TÜİK
uv run python -m src.forecasting.index_fill_vs_tuik # ham vs forward fill vs TÜİK
uv run python -m src.forecasting.subclass_tables   # alt sınıf enflasyon tabloları
```

---

## Ek A. Ay ay alt sınıf enflasyon oranları (TÜİK ve web endeksleri)

Her ay için 49 gıda ve alkolsüz içecek alt sınıfının aylık değişimi (%). Ekip: InflationResearchStudy web endeksi; Ham ve Forward fill: bizim taranmış gıda panelimiz (senaryo: filtre yok). – = o ay için hesaplanamadı. Ağırlık: TÜİK 2026 sepet ağırlığı (tüm sepet = 100).

### Mart 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | -0.69 | 0.47 | 1.16 | 1.00 | 1.69 |
| 01112 | Tahıl unları | 0.360 | -3.03 | 1.71 | 0.94 | 0.84 | 3.87 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 0.28 | 0.56 | 0.34 | 0.35 | 0.07 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 5.95 | 3.52 | 2.27 | 2.17 | -3.78 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 0.04 | 1.60 | 1.43 | 1.23 | 1.19 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | 5.85 | 1.89 | 2.10 | 2.09 | -3.76 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 0.76 | 1.50 | 1.61 | 1.74 | 0.98 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 0.91 | 0.20 | 0.22 | 0.64 | -0.27 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 2.56 | 0.15 | 0.35 | 0.04 | -2.52 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | -9.94 | 2.41 | 1.68 | 1.46 | 11.40 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | -0.79 | 4.72 | 4.07 | 4.06 | 4.85 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 1.49 | 0.68 | 0.66 | 0.65 | -0.84 |
| 01142 | Yağı alınmış süt | 0.056 | 4.59 | 2.10 | 2.23 | 1.56 | -3.03 |
| 01143 | Diğer sütler ve krema | 0.053 | 1.08 | 1.87 | 2.23 | 2.04 | 0.96 |
| 01145 | Peynir | 1.497 | 1.82 | 1.63 | 1.47 | 1.47 | -0.35 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | -1.27 | 0.63 | 0.40 | 0.41 | 1.68 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 2.32 | 2.20 | 1.88 | 1.80 | -0.52 |
| 01148 | Yumurtalar | 0.601 | 2.46 | 0.20 | 0.24 | 0.06 | -2.40 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | -1.14 | 1.11 | 1.02 | 0.89 | 2.03 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 3.02 | 1.36 | 1.24 | 0.93 | -2.09 |
| 01153 | Margarin | 0.073 | -2.63 | 0.78 | 0.89 | 0.75 | 3.38 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | 1.39 | 1.50 | 0.67 | 0.36 | -1.03 |
| 01162 | Turunçgiller, taze | 0.270 | -1.18 | 0.31 | 0.62 | 0.52 | 1.70 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | 1.55 | 1.45 | 1.39 | 1.28 | -0.27 |
| 01164 | Üzümsü meyveler, taze | 0.056 | 0.72 | 0.69 | 1.01 | 0.63 | -0.09 |
| 01165 | Diğer meyveler, taze | 0.362 | -0.86 | 1.31 | 1.91 | 1.94 | 2.80 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | -0.84 | 1.92 | 1.80 | 1.97 | 2.81 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 1.12 | 0.80 | 0.76 | 0.65 | -0.47 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 23.34 | 4.75 | 11.65 | 10.85 | -12.49 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | 2.92 | 6.89 | 9.38 | 9.48 | 6.56 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | 4.44 | 1.38 | 1.44 | 1.60 | -2.84 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 1.63 | 2.49 | 3.22 | 2.73 | 1.10 |
| 01175 | Yumrulu sebzeler | 0.352 | 1.16 | 0.87 | 0.94 | 0.84 | -0.32 |
| 01176 | Kuru baklagiller | 0.217 | -0.24 | 0.78 | 0.82 | 0.74 | 0.98 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 2.53 | 0.50 | 0.56 | 0.51 | -2.02 |
| 01181 | Şeker | 0.354 | -0.48 | 0.01 | -0.17 | -0.18 | 0.30 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 0.38 | 0.85 | 0.79 | 0.53 | 0.15 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | -0.58 | 1.03 | 0.94 | 0.65 | 1.23 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | -2.44 | 0.65 | 0.56 | 0.41 | 2.85 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | 3.53 | 1.01 | 0.20 | 0.14 | -3.39 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | -1.92 | 1.03 | 1.41 | 1.47 | 3.39 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 4.43 | 4.44 | 4.92 | 4.78 | 0.35 |
| 01192 | Bebek mamaları | 0.088 | -0.78 | 0.73 | 1.28 | 1.29 | 2.07 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 4.10 | 2.26 | 2.29 | 2.10 | -2.00 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | -0.20 | 2.65 | 3.10 | 3.43 | 3.63 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | -1.10 | 2.15 | 1.71 | 1.77 | 2.87 |
| 01210 | Meyve ve sebze suları | 0.183 | 2.07 | 1.04 | 1.23 | 1.23 | -0.84 |
| 01220 | Kahve | 0.337 | 0.32 | 0.66 | 0.58 | 0.39 | 0.07 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 0.12 | 0.44 | 0.61 | 0.53 | 0.41 |

Forward fill: ortalama mutlak fark 2.26 puan, korelasyon 0.61, işaret uyumu %65.

### Nisan 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 0.22 | 1.35 | 1.24 | 0.59 | 0.37 |
| 01112 | Tahıl unları | 0.360 | 2.57 | 0.73 | 0.40 | 0.03 | -2.54 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 6.70 | 1.69 | 1.94 | 0.63 | -6.07 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 3.58 | 2.20 | 3.36 | 1.07 | -2.51 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 0.33 | -0.13 | -0.04 | -0.14 | -0.47 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | 4.49 | 1.28 | 1.39 | 0.77 | -3.72 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 1.47 | 2.09 | 1.84 | 0.73 | -0.74 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 1.19 | 3.06 | 3.16 | 1.70 | 0.51 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 0.66 | 2.41 | 2.06 | 0.56 | -0.10 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | 7.08 | 1.97 | 2.61 | 1.49 | -5.59 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | 2.41 | 2.81 | 3.25 | 1.71 | -0.70 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 2.62 | 2.11 | 2.05 | 1.02 | -1.60 |
| 01142 | Yağı alınmış süt | 0.056 | 2.21 | -0.12 | -0.05 | -0.81 | -3.02 |
| 01143 | Diğer sütler ve krema | 0.053 | 0.24 | 1.72 | 1.46 | 0.71 | 0.47 |
| 01145 | Peynir | 1.497 | 3.49 | 1.17 | 1.07 | 0.36 | -3.13 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 1.24 | 1.43 | 1.10 | 0.07 | -1.17 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 4.41 | 1.17 | 1.66 | 0.63 | -3.78 |
| 01148 | Yumurtalar | 0.601 | -11.14 | -3.38 | -2.96 | -1.44 | 9.70 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 2.42 | 1.77 | 2.11 | 0.81 | -1.61 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 2.50 | 2.60 | 2.50 | 1.20 | -1.30 |
| 01153 | Margarin | 0.073 | 9.27 | 9.03 | 9.16 | 3.99 | -5.28 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | 14.63 | 5.13 | 4.44 | 2.10 | -12.53 |
| 01162 | Turunçgiller, taze | 0.270 | 7.46 | 2.85 | 2.98 | 1.45 | -6.01 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -0.78 | 1.23 | 1.03 | 0.36 | 1.14 |
| 01164 | Üzümsü meyveler, taze | 0.056 | 6.83 | 1.17 | 1.44 | 0.43 | -6.40 |
| 01165 | Diğer meyveler, taze | 0.362 | 6.66 | 1.55 | 1.26 | 0.82 | -5.84 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 0.90 | 1.59 | 1.91 | 1.05 | 0.15 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 0.73 | 0.78 | 1.39 | 0.48 | -0.25 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 4.16 | 3.94 | 7.08 | 4.91 | 0.75 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | 6.70 | -0.52 | -2.92 | -0.69 | -7.39 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | 2.00 | -0.55 | 0.10 | 0.12 | -1.88 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 5.98 | -0.35 | 0.11 | 0.42 | -5.56 |
| 01175 | Yumrulu sebzeler | 0.352 | 12.25 | 1.00 | 1.38 | 1.02 | -11.23 |
| 01176 | Kuru baklagiller | 0.217 | 1.39 | 0.72 | 0.21 | -0.03 | -1.42 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | -0.79 | 0.74 | 0.83 | 0.16 | 0.95 |
| 01181 | Şeker | 0.354 | 0.87 | -0.05 | -0.08 | 0.04 | -0.83 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 2.72 | 2.71 | 2.78 | 1.35 | -1.37 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | -0.30 | 1.19 | 1.31 | 0.45 | 0.75 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | 4.03 | 0.92 | 0.79 | 0.13 | -3.90 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | -1.29 | 1.15 | 1.39 | -0.15 | 1.14 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | -0.25 | 1.75 | 1.52 | 0.74 | 0.99 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 4.48 | 1.32 | 1.88 | 0.54 | -3.94 |
| 01192 | Bebek mamaları | 0.088 | -0.13 | 1.15 | 1.29 | -0.25 | -0.12 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 0.54 | 2.12 | 2.37 | 1.35 | 0.81 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 1.75 | 1.22 | 0.40 | 0.09 | -1.66 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 0.82 | 1.24 | 1.50 | 0.39 | -0.43 |
| 01210 | Meyve ve sebze suları | 0.183 | 0.72 | 1.47 | 1.58 | 0.73 | 0.01 |
| 01220 | Kahve | 0.337 | -0.04 | 0.52 | 0.43 | -0.72 | -0.68 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 2.54 | 2.51 | 2.32 | 1.08 | -1.46 |

Forward fill: ortalama mutlak fark 2.73 puan, korelasyon 0.48, işaret uyumu %84.

### Mayıs 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 1.30 | 0.76 | 0.16 | -0.05 | -1.35 |
| 01112 | Tahıl unları | 0.360 | 1.38 | 0.34 | 0.83 | 0.60 | -0.78 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 2.70 | 1.35 | 1.48 | 0.90 | -1.80 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | -2.96 | 0.85 | 0.63 | 0.57 | 3.53 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 4.58 | 5.89 | 5.87 | 3.07 | -1.51 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | -1.81 | 1.78 | 1.80 | 1.02 | 2.83 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 5.21 | 3.00 | 3.12 | 2.06 | -3.15 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 0.79 | -0.23 | -0.42 | -0.18 | -0.97 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 1.61 | 2.06 | 2.24 | 1.36 | -0.25 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | 2.99 | -2.86 | -1.10 | -0.64 | -3.63 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | 0.67 | 4.99 | 4.48 | 2.60 | 1.93 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 5.42 | 4.54 | 4.34 | 2.56 | -2.86 |
| 01142 | Yağı alınmış süt | 0.056 | 6.41 | 3.90 | 3.63 | 1.75 | -4.66 |
| 01143 | Diğer sütler ve krema | 0.053 | 6.67 | 2.33 | 3.08 | 1.72 | -4.95 |
| 01145 | Peynir | 1.497 | 2.83 | 3.10 | 3.26 | 2.08 | -0.75 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 7.99 | 4.69 | 5.51 | 3.11 | -4.88 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 4.92 | 2.87 | 3.00 | 1.84 | -3.08 |
| 01148 | Yumurtalar | 0.601 | 5.29 | 1.27 | 1.26 | 0.88 | -4.41 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 1.03 | 1.40 | 1.47 | 0.80 | -0.23 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 4.36 | 2.81 | 3.02 | 1.95 | -2.41 |
| 01153 | Margarin | 0.073 | -0.30 | -1.37 | -1.19 | -0.39 | -0.09 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | 8.64 | 1.45 | -0.45 | 0.06 | -8.58 |
| 01162 | Turunçgiller, taze | 0.270 | 6.66 | 0.45 | -0.12 | 0.18 | -6.48 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | 0.69 | -0.59 | 0.04 | -0.01 | -0.70 |
| 01164 | Üzümsü meyveler, taze | 0.056 | 8.07 | 0.99 | 1.40 | 0.53 | -7.54 |
| 01165 | Diğer meyveler, taze | 0.362 | 4.75 | 0.67 | -0.45 | -0.08 | -4.83 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 7.96 | -0.01 | -0.28 | -0.13 | -8.09 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 0.91 | 0.00 | 0.17 | 0.12 | -0.79 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | -15.54 | -0.03 | -0.68 | -0.57 | 14.97 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | -22.21 | -1.48 | -5.84 | -2.45 | 19.76 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | -19.97 | 1.83 | -0.31 | -0.14 | 19.83 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 13.97 | 1.72 | 1.78 | 0.65 | -13.32 |
| 01175 | Yumrulu sebzeler | 0.352 | 6.70 | 2.19 | 2.65 | 2.77 | -3.93 |
| 01176 | Kuru baklagiller | 0.217 | 1.82 | -0.24 | -0.53 | -0.33 | -2.15 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 2.55 | 1.96 | 1.99 | 1.12 | -1.43 |
| 01181 | Şeker | 0.354 | 0.09 | 1.30 | 0.99 | 0.65 | 0.56 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 2.98 | 1.14 | 1.46 | 0.79 | -2.19 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 1.13 | -0.08 | -0.35 | -0.09 | -1.22 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | -3.14 | 0.39 | 0.15 | 0.19 | 3.33 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | -2.65 | 2.01 | 1.54 | 0.69 | 3.34 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | 4.60 | 0.27 | 0.37 | 0.15 | -4.45 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | -0.32 | 1.72 | 1.95 | 0.96 | 1.28 |
| 01192 | Bebek mamaları | 0.088 | 1.96 | 1.55 | 0.88 | 0.52 | -1.44 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 8.66 | 1.93 | 1.92 | 1.10 | -7.56 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 3.67 | 1.84 | 0.57 | 0.11 | -3.56 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 0.88 | 0.27 | 0.54 | 0.44 | -0.44 |
| 01210 | Meyve ve sebze suları | 0.183 | 1.64 | 1.76 | 2.05 | 1.01 | -0.63 |
| 01220 | Kahve | 0.337 | -1.67 | 1.09 | 1.12 | 0.64 | 2.31 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 1.33 | 2.53 | 2.59 | 1.49 | 0.16 |

Forward fill: ortalama mutlak fark 3.98 puan, korelasyon 0.50, işaret uyumu %71.

### Haziran 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 1.72 | 0.27 | 0.28 | -0.60 | -2.32 |
| 01112 | Tahıl unları | 0.360 | 2.89 | 0.67 | 0.62 | 0.16 | -2.73 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 1.40 | 0.96 | 0.93 | 0.19 | -1.21 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 4.18 | 3.02 | 2.38 | -0.14 | -4.32 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 2.49 | 1.69 | 1.69 | 0.43 | -2.06 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | -0.70 | 1.85 | 1.94 | 0.18 | 0.88 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 3.17 | 1.80 | 1.94 | 0.71 | -2.46 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 0.26 | 3.97 | 3.97 | 1.31 | 1.05 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 3.24 | 1.85 | 1.85 | 0.57 | -2.67 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | 1.77 | 0.15 | 0.27 | 0.40 | -1.37 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | 8.05 | 1.48 | 1.89 | 0.86 | -7.19 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 1.74 | 2.05 | 2.33 | 0.49 | -1.25 |
| 01142 | Yağı alınmış süt | 0.056 | 0.85 | 0.22 | -0.08 | -0.61 | -1.46 |
| 01143 | Diğer sütler ve krema | 0.053 | 1.73 | 0.32 | 0.19 | 0.25 | -1.48 |
| 01145 | Peynir | 1.497 | 4.36 | 1.67 | 1.63 | 0.62 | -3.74 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 2.87 | 1.57 | 1.57 | 0.84 | -2.03 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 1.61 | 0.93 | 0.88 | 0.27 | -1.34 |
| 01148 | Yumurtalar | 0.601 | -2.57 | 0.48 | 0.48 | 0.75 | 3.32 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 2.17 | 0.29 | 0.29 | 0.15 | -2.02 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 2.84 | 1.78 | 1.78 | 0.77 | -2.07 |
| 01153 | Margarin | 0.073 | 2.76 | 0.36 | 0.36 | -0.39 | -3.15 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | -9.54 | -1.59 | -1.36 | -0.91 | 8.63 |
| 01162 | Turunçgiller, taze | 0.270 | 12.85 | 1.82 | 1.82 | 0.26 | -12.59 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -2.30 | 0.48 | 0.48 | -0.46 | 1.84 |
| 01164 | Üzümsü meyveler, taze | 0.056 | -10.55 | -0.39 | -0.38 | -0.13 | 10.42 |
| 01165 | Diğer meyveler, taze | 0.362 | 54.26 | -2.23 | -2.23 | -0.02 | -54.28 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 0.56 | -1.14 | -0.98 | -0.10 | -0.66 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 1.38 | 0.59 | 0.54 | 0.03 | -1.35 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | -24.80 | -3.12 | -3.12 | -0.30 | 24.50 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | -37.64 | -3.39 | -3.55 | -1.69 | 35.95 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | -14.21 | 0.31 | -0.86 | -0.06 | 14.15 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 17.35 | 3.86 | 7.86 | 0.58 | -16.77 |
| 01175 | Yumrulu sebzeler | 0.352 | 44.55 | 2.48 | 2.48 | 0.79 | -43.76 |
| 01176 | Kuru baklagiller | 0.217 | 0.00 | 0.88 | 0.52 | -0.43 | -0.43 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 3.06 | 0.83 | 0.80 | 0.22 | -2.84 |
| 01181 | Şeker | 0.354 | 4.06 | 2.84 | 2.92 | 0.59 | -3.47 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 3.25 | 0.44 | 0.25 | 0.08 | -3.17 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 1.51 | -2.07 | -2.01 | -0.23 | -1.74 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | 4.90 | 1.00 | 0.89 | 0.24 | -4.66 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | 6.27 | 0.12 | 0.20 | 0.07 | -6.20 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | -1.94 | 0.42 | 0.43 | 0.00 | 1.94 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 2.56 | 0.26 | 0.27 | 0.30 | -2.26 |
| 01192 | Bebek mamaları | 0.088 | -0.30 | 2.55 | 2.38 | 0.36 | 0.66 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 3.61 | 0.83 | 0.84 | 0.09 | -3.52 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | -0.12 | 0.72 | 0.67 | -0.03 | 0.09 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 6.90 | 1.46 | 1.48 | 0.47 | -6.43 |
| 01210 | Meyve ve sebze suları | 0.183 | 0.61 | 1.43 | 1.52 | -0.12 | -0.73 |
| 01220 | Kahve | 0.337 | 0.90 | 1.11 | 1.13 | -0.22 | -1.12 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 5.88 | 4.62 | 4.52 | 0.59 | -5.29 |

Forward fill: ortalama mutlak fark 6.52 puan, korelasyon 0.45, işaret uyumu %71.

### Temmuz 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | -1.30 | – | – | 0.01 | 1.31 |
| 01112 | Tahıl unları | 0.360 | 2.63 | – | – | 0.01 | -2.62 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 1.08 | -1.21 | -2.73 | 0.01 | -1.07 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | -2.46 | – | – | 0.02 | 2.48 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | -2.98 | -9.45 | -9.45 | 0.00 | 2.98 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | -1.22 | -1.20 | -1.20 | -0.02 | 1.20 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 0.87 | -4.98 | -4.98 | -0.01 | -0.88 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 0.26 | – | – | -0.00 | -0.26 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 3.18 | – | – | -0.00 | -3.18 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | -0.04 | – | – | 0.00 | 0.04 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | -0.37 | – | – | 0.01 | 0.38 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | -0.11 | – | – | 0.02 | 0.13 |
| 01142 | Yağı alınmış süt | 0.056 | -0.48 | – | – | 0.00 | 0.48 |
| 01143 | Diğer sütler ve krema | 0.053 | -3.10 | 0.00 | 0.00 | -0.01 | 3.09 |
| 01145 | Peynir | 1.497 | 1.07 | – | – | 0.00 | -1.07 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 0.95 | 5.15 | 5.15 | 0.02 | -0.93 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | -0.75 | – | 0.00 | 0.01 | 0.76 |
| 01148 | Yumurtalar | 0.601 | -10.99 | – | – | -0.00 | 10.99 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | -3.07 | 0.00 | 0.00 | 0.00 | 3.07 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 0.59 | – | – | 0.00 | -0.59 |
| 01153 | Margarin | 0.073 | 1.43 | – | – | 0.00 | -1.43 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | -11.76 | 4.51 | 4.51 | 0.02 | 11.78 |
| 01162 | Turunçgiller, taze | 0.270 | -12.97 | 16.25 | 16.25 | 0.01 | 12.98 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | 3.68 | 9.77 | 9.77 | 0.01 | -3.67 |
| 01164 | Üzümsü meyveler, taze | 0.056 | 5.08 | 0.00 | 0.00 | 0.01 | -5.07 |
| 01165 | Diğer meyveler, taze | 0.362 | -20.44 | 1.54 | 1.54 | -0.05 | 20.39 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 0.93 | – | – | -0.05 | -0.98 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 1.35 | – | – | 0.01 | -1.34 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | -10.29 | – | – | -0.00 | 10.29 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | 14.53 | 27.84 | 27.84 | 0.01 | -14.52 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | -2.50 | – | – | -0.00 | 2.50 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 25.87 | 6.96 | 6.96 | -0.01 | -25.88 |
| 01175 | Yumrulu sebzeler | 0.352 | 21.63 | – | – | 0.00 | -21.63 |
| 01176 | Kuru baklagiller | 0.217 | -0.83 | – | -11.42 | 0.00 | 0.83 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 0.32 | -0.00 | -0.00 | 0.00 | -0.32 |
| 01181 | Şeker | 0.354 | 3.25 | – | – | 0.03 | -3.22 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | -1.26 | – | 1.17 | 0.01 | 1.27 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | -0.03 | 0.85 | 0.85 | 0.01 | 0.04 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | -2.87 | 0.00 | 0.00 | 0.01 | 2.88 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | -1.79 | 0.00 | 3.67 | 0.01 | 1.80 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | 0.96 | – | – | 0.01 | -0.95 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | -2.36 | – | – | -0.00 | 2.36 |
| 01192 | Bebek mamaları | 0.088 | 3.47 | 2.57 | 2.21 | 0.10 | -3.37 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 1.48 | – | – | 0.00 | -1.48 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | -1.47 | – | – | 0.01 | 1.48 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 1.80 | – | – | 0.03 | -1.77 |
| 01210 | Meyve ve sebze suları | 0.183 | 5.64 | – | -0.00 | 0.02 | -5.62 |
| 01220 | Kahve | 0.337 | 3.87 | 0.00 | 0.00 | 0.01 | -3.86 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 9.96 | – | 10.70 | 0.03 | -9.93 |

Forward fill: ortalama mutlak fark 4.31 puan, korelasyon 0.18, işaret uyumu %51.

### Ağustos 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 2.10 | – | – | 2.59 | 0.49 |
| 01112 | Tahıl unları | 0.360 | 2.03 | – | – | 3.14 | 1.11 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 0.69 | 1.89 | 1.21 | 1.05 | 0.36 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 5.00 | – | – | 2.32 | -2.68 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 4.36 | -4.71 | -4.71 | 0.86 | -3.50 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | 2.20 | 5.30 | 5.30 | 1.08 | -1.12 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | -0.52 | -1.69 | -1.69 | 2.26 | 2.78 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 0.52 | – | – | -2.02 | -2.54 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | -0.61 | – | – | 2.14 | 2.75 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | -0.21 | 7.57 | 7.57 | -0.27 | -0.06 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | -0.87 | – | – | 1.45 | 2.32 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 1.86 | – | – | 1.19 | -0.67 |
| 01142 | Yağı alınmış süt | 0.056 | 0.99 | – | 22.28 | 0.73 | -0.26 |
| 01143 | Diğer sütler ve krema | 0.053 | 2.15 | 1.58 | 1.58 | 0.84 | -1.31 |
| 01145 | Peynir | 1.497 | 3.06 | – | – | 2.23 | -0.83 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 0.93 | 4.35 | 4.35 | 1.43 | 0.50 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 0.55 | – | 25.00 | 1.80 | 1.25 |
| 01148 | Yumurtalar | 0.601 | 15.70 | – | – | 0.62 | -15.08 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 4.91 | 0.00 | 0.00 | 1.44 | -3.47 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | -0.37 | – | – | 1.46 | 1.83 |
| 01153 | Margarin | 0.073 | -2.36 | – | – | 1.76 | 4.12 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | -1.92 | 9.66 | 9.66 | 2.72 | 4.64 |
| 01162 | Turunçgiller, taze | 0.270 | -17.92 | 15.56 | 15.56 | 1.30 | 19.22 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -10.10 | -0.00 | 0.00 | 0.27 | 10.37 |
| 01164 | Üzümsü meyveler, taze | 0.056 | -12.78 | 0.00 | 0.00 | 1.29 | 14.07 |
| 01165 | Diğer meyveler, taze | 0.362 | -21.50 | -15.87 | -15.87 | -0.32 | 21.18 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | -0.07 | – | – | 0.77 | 0.84 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 0.32 | – | – | 0.69 | 0.37 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 0.40 | – | – | -1.89 | -2.29 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | -7.16 | 1.03 | 1.03 | 1.06 | 8.22 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | -8.84 | – | – | 2.54 | 11.38 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | -2.99 | 0.99 | 0.99 | 1.56 | 4.55 |
| 01175 | Yumrulu sebzeler | 0.352 | -3.67 | – | – | 2.33 | 6.00 |
| 01176 | Kuru baklagiller | 0.217 | 1.60 | – | – | 1.58 | -0.02 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 2.03 | 0.00 | 0.00 | 1.59 | -0.44 |
| 01181 | Şeker | 0.354 | 1.91 | – | – | 3.33 | 1.42 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 3.24 | – | -0.69 | 1.43 | -1.81 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 1.82 | – | – | 1.58 | -0.24 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | 2.13 | 5.74 | 5.74 | 0.66 | -1.47 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | -0.03 | 0.00 | 0.26 | 0.45 | 0.48 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | 2.83 | – | – | 1.33 | -1.50 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | -0.41 | – | – | 2.98 | 3.39 |
| 01192 | Bebek mamaları | 0.088 | -0.11 | 3.95 | 4.57 | 1.80 | 1.91 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 0.88 | – | – | 2.69 | 1.81 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 0.82 | – | – | 0.79 | -0.03 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 0.12 | – | – | 2.37 | 2.25 |
| 01210 | Meyve ve sebze suları | 0.183 | 1.76 | – | 0.00 | 2.16 | 0.40 |
| 01220 | Kahve | 0.337 | 0.64 | 32.62 | 25.01 | 1.62 | 0.98 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 6.06 | 0.00 | -7.27 | 2.16 | -3.90 |

Forward fill: ortalama mutlak fark 3.55 puan, korelasyon 0.13, işaret uyumu %61.

### Eylül 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 0.91 | 0.95 | 0.84 | 1.44 | 0.53 |
| 01112 | Tahıl unları | 0.360 | -0.18 | 1.51 | 1.15 | 2.42 | 2.60 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 0.55 | 1.06 | 1.08 | 1.25 | 0.70 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | -0.51 | 0.57 | 0.82 | 1.92 | 2.43 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 3.92 | 2.79 | 3.58 | 2.39 | -1.53 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | 4.08 | 0.98 | 1.09 | 1.12 | -2.96 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 0.74 | 1.11 | 0.88 | 1.61 | 0.87 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 3.61 | 3.23 | 3.11 | 1.25 | -2.36 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 3.84 | 1.99 | 1.88 | 2.54 | -1.30 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | -8.89 | -6.86 | -6.60 | -4.08 | 4.81 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | 7.29 | 1.21 | 2.01 | 2.18 | -5.11 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 1.73 | 0.97 | 1.09 | 1.48 | -0.25 |
| 01142 | Yağı alınmış süt | 0.056 | 1.39 | 2.34 | 1.47 | 0.41 | -0.98 |
| 01143 | Diğer sütler ve krema | 0.053 | 1.31 | 1.05 | 0.91 | 0.83 | -0.48 |
| 01145 | Peynir | 1.497 | 0.76 | 0.61 | 0.47 | 1.56 | 0.80 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 1.46 | -0.29 | -0.79 | 0.49 | -0.97 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | -0.20 | 0.37 | 0.67 | 1.37 | 1.57 |
| 01148 | Yumurtalar | 0.601 | 7.41 | 1.05 | 0.61 | 0.44 | -6.97 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 1.65 | 1.03 | 1.09 | 1.40 | -0.25 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 0.18 | 1.45 | 1.42 | 1.74 | 1.56 |
| 01153 | Margarin | 0.073 | 12.23 | 5.60 | 5.79 | 4.57 | -7.66 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | 23.31 | 0.80 | 1.03 | 1.59 | -21.72 |
| 01162 | Turunçgiller, taze | 0.270 | -24.41 | 1.20 | 1.15 | 1.05 | 25.46 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -8.41 | -0.91 | -1.32 | -0.31 | 8.10 |
| 01164 | Üzümsü meyveler, taze | 0.056 | -3.52 | 0.35 | 1.00 | 1.19 | 4.71 |
| 01165 | Diğer meyveler, taze | 0.362 | -13.12 | -1.75 | -2.01 | -0.18 | 12.94 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 1.60 | 0.94 | 0.94 | 0.55 | -1.05 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 1.20 | 0.74 | 0.75 | 0.81 | -0.39 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 0.55 | -3.91 | -2.51 | -0.15 | -0.70 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | -3.83 | -0.41 | -0.22 | -0.18 | 3.65 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | -6.61 | 0.73 | 1.54 | 2.72 | 9.33 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | -17.62 | -0.96 | -1.16 | 0.44 | 18.06 |
| 01175 | Yumrulu sebzeler | 0.352 | -11.78 | 2.79 | 1.78 | 1.69 | 13.47 |
| 01176 | Kuru baklagiller | 0.217 | 1.82 | 0.59 | 0.57 | 0.98 | -0.84 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 1.45 | 0.40 | 0.55 | 1.22 | -0.23 |
| 01181 | Şeker | 0.354 | 1.92 | 0.57 | 0.65 | 2.71 | 0.79 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 1.12 | 0.86 | 0.86 | 1.31 | 0.19 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 2.07 | 0.47 | 0.29 | 0.78 | -1.29 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | -0.28 | 0.55 | 0.50 | 0.55 | 0.83 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | 1.59 | 0.79 | 0.62 | 0.54 | -1.05 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | 2.49 | 1.29 | 1.10 | 1.45 | -1.04 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 5.84 | 2.86 | 2.34 | 3.11 | -2.73 |
| 01192 | Bebek mamaları | 0.088 | -0.21 | 1.77 | 2.17 | 2.27 | 2.48 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 2.06 | 1.03 | 1.07 | 2.07 | 0.01 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 1.75 | 0.89 | 1.33 | 1.28 | -0.47 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | -0.09 | 0.48 | 0.64 | 1.76 | 1.85 |
| 01210 | Meyve ve sebze suları | 0.183 | 0.46 | 0.81 | 0.58 | 1.67 | 1.21 |
| 01220 | Kahve | 0.337 | 3.78 | 1.26 | 0.99 | 1.41 | -2.37 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 2.76 | 0.98 | 1.18 | 1.98 | -0.78 |

Forward fill: ortalama mutlak fark 3.76 puan, korelasyon 0.39, işaret uyumu %76.

### Ekim 2026

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 2.25 | 3.22 | 2.91 | 2.61 | 0.36 |
| 01112 | Tahıl unları | 0.360 | 1.53 | 2.75 | 2.68 | 2.70 | 1.17 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 0.82 | 2.20 | 2.05 | 1.46 | 0.64 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 6.10 | 2.59 | 2.54 | 3.09 | -3.01 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 0.53 | 3.27 | 3.60 | 3.15 | 2.62 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | 2.07 | 0.14 | -0.28 | 0.60 | -1.47 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 1.40 | 1.92 | 1.84 | 2.51 | 1.11 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 3.33 | 0.05 | 0.70 | 0.02 | -3.31 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | 1.14 | 2.49 | 2.59 | 3.27 | 2.13 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | -0.98 | -3.35 | -3.82 | -3.29 | -2.31 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | 7.18 | 1.54 | 0.21 | 2.14 | -5.04 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 0.69 | 1.24 | 1.56 | 1.38 | 0.69 |
| 01142 | Yağı alınmış süt | 0.056 | 0.89 | -0.38 | 0.85 | 0.69 | -0.20 |
| 01143 | Diğer sütler ve krema | 0.053 | 2.53 | 1.08 | 1.15 | 0.82 | -1.71 |
| 01145 | Peynir | 1.497 | 2.49 | 1.21 | 1.08 | 1.40 | -1.09 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 3.11 | 0.45 | 0.73 | 1.33 | -1.78 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 1.34 | 1.64 | 1.52 | 0.71 | -0.63 |
| 01148 | Yumurtalar | 0.601 | 1.16 | 1.91 | 2.02 | 1.86 | 0.70 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | 1.63 | 1.69 | 1.72 | 1.85 | 0.22 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 1.49 | 0.49 | 0.48 | 1.01 | -0.48 |
| 01153 | Margarin | 0.073 | -0.72 | 3.57 | 3.54 | 0.58 | 1.30 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | 9.27 | 1.18 | -1.42 | 1.49 | -7.78 |
| 01162 | Turunçgiller, taze | 0.270 | 0.12 | 1.71 | 1.33 | 1.44 | 1.32 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -5.73 | 1.97 | 0.73 | 0.30 | 6.03 |
| 01164 | Üzümsü meyveler, taze | 0.056 | -4.90 | 2.01 | 1.29 | 0.80 | 5.70 |
| 01165 | Diğer meyveler, taze | 0.362 | 27.82 | -2.52 | -4.06 | -1.54 | -29.36 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 2.97 | -1.11 | -1.30 | 1.03 | -1.94 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | -0.46 | -0.64 | -0.65 | 0.26 | 0.72 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 71.79 | 1.70 | 0.21 | 2.60 | -69.19 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | 26.77 | 9.14 | 10.73 | 5.98 | -20.79 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | 3.92 | 1.66 | 1.37 | 2.60 | -1.32 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | -0.74 | 0.01 | 0.02 | 1.53 | 2.27 |
| 01175 | Yumrulu sebzeler | 0.352 | -1.01 | -0.09 | 0.01 | 1.72 | 2.73 |
| 01176 | Kuru baklagiller | 0.217 | 3.48 | 1.70 | 1.59 | 2.41 | -1.07 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 3.94 | 3.70 | 3.61 | 3.04 | -0.90 |
| 01181 | Şeker | 0.354 | 2.52 | 3.38 | 3.66 | 1.74 | -0.78 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | 2.90 | 0.78 | 0.90 | 1.61 | -1.29 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 0.02 | 1.19 | 1.25 | 1.35 | 1.33 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | -1.44 | 0.71 | 0.89 | 1.85 | 3.29 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | -3.69 | -2.07 | -5.21 | -1.91 | 1.78 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | -0.09 | 2.18 | 2.05 | 2.00 | 2.09 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 1.63 | 2.59 | 2.11 | 3.64 | 2.01 |
| 01192 | Bebek mamaları | 0.088 | 7.69 | 2.91 | 3.53 | 2.95 | -4.74 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 1.26 | 1.42 | 1.25 | 1.68 | 0.42 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 2.52 | 0.91 | 1.36 | 1.08 | -1.44 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | -0.16 | 2.09 | 2.17 | 1.46 | 1.62 |
| 01210 | Meyve ve sebze suları | 0.183 | 0.56 | 0.49 | 0.33 | 1.02 | 0.46 |
| 01220 | Kahve | 0.337 | 4.64 | 1.69 | 1.55 | 1.52 | -3.12 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | 4.35 | 1.68 | 1.98 | 2.57 | -1.78 |

Forward fill: ortalama mutlak fark 4.27 puan, korelasyon 0.22, işaret uyumu %80.

### Kasım 2026 (web: yalnızca 1–15 Kasım)

| Kod | Alt sınıf | Ağırlık | TÜİK % | Ekip % | Ham % | Forward fill % | FF − TÜİK |
|---|---|---|---|---|---|---|---|
| 01111 | Tahıllar | 0.467 | 1.01 | 2.12 | 2.18 | 2.34 | 1.33 |
| 01112 | Tahıl unları | 0.360 | 5.23 | 1.69 | 0.90 | 1.47 | -3.76 |
| 01113 | Ekmek ve unlu mamuller | 3.387 | 1.14 | 1.85 | 1.23 | 1.61 | 0.47 |
| 01114 | Kahvaltılık tahıl ürünleri | 0.028 | 7.62 | 1.43 | 0.85 | 2.05 | -5.57 |
| 01115 | Makarna, erişte, kuskus ve benzeri makarn… | 0.207 | 3.95 | 0.80 | -0.09 | 0.88 | -3.07 |
| 01122 | Et, taze, soğutulmuş veya dondurulmuş | 3.672 | -1.29 | 0.16 | 0.96 | 1.08 | 2.37 |
| 01123 | Et, kurutulmuş, tuzlanmış, salamura edilm… | 0.611 | 0.07 | 0.17 | 0.79 | 1.49 | 1.42 |
| 01124 | Kesilmiş hayvanların sakatat ve diğer par… | 0.083 | 9.33 | 2.60 | 2.40 | 3.33 | -6.00 |
| 01125 | Kesilmiş hayvanların et, sakatat ve diğer… | 0.242 | -0.68 | 0.35 | 0.48 | 1.69 | 2.37 |
| 01131 | Balıklar, canlı, taze, soğutulmuş veya do… | 0.341 | 8.27 | -0.80 | -0.59 | 0.27 | -8.00 |
| 01133 | Konserve edilmiş veya işlenmiş balık ürün… | 0.037 | -4.09 | -0.59 | -0.39 | 1.74 | 5.83 |
| 01141 | Çiğ ve tam yağlı süt | 0.520 | 0.78 | 1.46 | 1.53 | 2.48 | 1.70 |
| 01142 | Yağı alınmış süt | 0.056 | 2.03 | 1.29 | 1.72 | 2.01 | -0.02 |
| 01143 | Diğer sütler ve krema | 0.053 | 0.81 | 1.08 | 1.01 | 1.28 | 0.47 |
| 01145 | Peynir | 1.497 | 2.45 | 1.64 | 1.26 | 2.05 | -0.40 |
| 01146 | Yoğurt ve benzeri ürünler | 0.491 | 1.36 | 0.98 | 0.24 | 1.29 | -0.07 |
| 01147 | Süt bazlı tatlı ve içecekler | 0.058 | 2.57 | 1.27 | 1.74 | 2.09 | -0.48 |
| 01148 | Yumurtalar | 0.601 | 5.05 | 0.61 | 0.45 | 1.05 | -4.00 |
| 01151 | Bitkisel sıvı yağlar | 0.996 | -1.93 | 0.22 | 0.71 | 0.95 | 2.88 |
| 01152 | Tereyağı ve sütten elde edilen diğer yağl… | 0.333 | 3.18 | 1.98 | 1.48 | 2.08 | -1.10 |
| 01153 | Margarin | 0.073 | 1.65 | 3.42 | 2.86 | 3.94 | 2.29 |
| 01161 | Hurma, incir ve tropikal meyveler, taze | 0.241 | -10.13 | 0.39 | -0.04 | 1.23 | 11.36 |
| 01162 | Turunçgiller, taze | 0.270 | 19.81 | -1.75 | -0.70 | 0.30 | -19.51 |
| 01163 | Sert çekirdekli ve yumuşak çekirdekli mey… | 0.506 | -6.37 | -1.57 | -0.73 | -0.64 | 5.73 |
| 01164 | Üzümsü meyveler, taze | 0.056 | -7.80 | 2.22 | 1.64 | 1.17 | 8.97 |
| 01165 | Diğer meyveler, taze | 0.362 | 0.41 | 0.42 | -0.29 | -0.14 | -0.55 |
| 01167 | Kurutulmuş ve dehidre meyveler | 0.111 | 0.09 | -0.91 | -1.15 | -0.73 | -0.82 |
| 01168 | Sert kabuklu meyveler, kabuklu veya kabuk… | 0.747 | 0.41 | 0.58 | 0.32 | 0.71 | 0.30 |
| 01171 | Yeşil yapraklı veya saplı sebzeler, taze… | 0.216 | 1.07 | 2.64 | 1.25 | 0.55 | -0.52 |
| 01172 | Meyvesi yenen sebzeler, taze veya soğutul… | 1.331 | 19.88 | 4.03 | 2.72 | 2.04 | -17.84 |
| 01173 | Yeşil baklagil sebzeleri, taze veya soğut… | 0.149 | 18.89 | 0.72 | 0.60 | 2.94 | -15.95 |
| 01174 | Diğer sebzeler, taze veya soğutulmuş (soğ… | 0.740 | 1.50 | 0.01 | -0.06 | 1.02 | -0.48 |
| 01175 | Yumrulu sebzeler | 0.352 | 0.74 | 2.60 | 3.38 | 2.96 | 2.22 |
| 01176 | Kuru baklagiller | 0.217 | 2.98 | 1.54 | 1.98 | 2.11 | -0.87 |
| 01179 | Konserve edilmiş veya işlenmiş sebze içer… | 0.439 | 2.86 | 1.92 | 2.01 | 3.16 | 0.30 |
| 01181 | Şeker | 0.354 | 7.78 | 2.70 | 2.77 | 5.38 | -2.40 |
| 01183 | Reçel, meyve jöleleri, marmelat, meyve pü… | 0.288 | -0.76 | 0.21 | 0.45 | 1.95 | 2.71 |
| 01184 | Sert kabuklu meyve püresi, meyve ezmesi v… | 0.064 | 2.17 | 0.62 | 0.82 | 1.77 | -0.40 |
| 01185 | Çikolata, kakao, kakao bazlı gıda ürünleri | 0.351 | 5.67 | 0.91 | 0.56 | 1.37 | -4.30 |
| 01186 | Buz, dondurma ve buzlu şerbet (sorbe) | 0.213 | -0.67 | 0.35 | -1.35 | -0.55 | 0.12 |
| 01189 | Başka yerde sınıflandırılmamış tatlılar v… | 0.255 | 8.94 | 1.30 | 1.10 | 2.18 | -6.76 |
| 01191 | Yemeye hazır gıdalar (hazır pizza, börek,… | 0.264 | 1.60 | 0.39 | 0.43 | 2.33 | 0.73 |
| 01192 | Bebek mamaları | 0.088 | 0.97 | 0.29 | 1.81 | 3.77 | 2.80 |
| 01193 | Tuz, çeşniler ve soslar | 0.132 | 1.62 | 0.59 | 1.21 | 2.04 | 0.42 |
| 01194 | Baharatlar, yemeklerde kullanılan otlar v… | 0.175 | 5.71 | 2.44 | 2.27 | 1.86 | -3.85 |
| 01199 | Başka yerde sınıflandırılmamış diğer gıda… | 0.069 | 1.05 | -0.03 | 0.19 | 1.13 | 0.08 |
| 01210 | Meyve ve sebze suları | 0.183 | 1.03 | 1.64 | 1.88 | 3.19 | 2.16 |
| 01220 | Kahve | 0.337 | 0.50 | 1.81 | 1.81 | 3.42 | 2.92 |
| 01230 | Çay ve demlenerek hazırlanan diğer bitkis… | 0.705 | -0.36 | 0.75 | 0.60 | 3.51 | 3.87 |

Forward fill: ortalama mutlak fark 3.52 puan, korelasyon 0.19, işaret uyumu %80.


---

## Ek B. Tüm senaryolarda model metrikleri (fiyat seviyesinde)

Bölüm 4.6'daki tabloların 5 senaryo × 2 varyant için tam hâli (`reports/model_metrics.csv`). garch ve varima satırları kendi ortak günlerinde hesaplandı; aynı günlerdeki persistence `persist_obs@garch` / `persist_obs@varima` satırında.

### NaN bırakılan · Filtre yok

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 152 933 | 3 718 | 1.27 | 0.92 | 119.0 | 14 155 | 0.915 | -0.000 | 0.0066 |
| persistence | 152 933 | 3 718 | 1.27 | 0.92 | 119.0 | 14 155 | 0.915 | -0.000 | 0.0066 |
| arima | 152 933 | 3 718 | 1.64 | 1.30 | 125.4 | 15 715 | 0.906 | -0.110 | 0.0071 |
| sarima | 152 933 | 3 718 | 1.69 | 1.35 | 126.0 | 15 870 | 0.905 | -0.121 | 0.0073 |
| autoarima | 152 933 | 3 718 | 1.62 | 1.27 | 120.4 | 14 485 | 0.913 | -0.023 | 0.0072 |
| garch | 70 592 | 1 936 | 1.40 | 1.34 | 39.5 | 1 564 | 0.994 | -0.020 | 0.0059 |
| persist_obs@garch | 70 592 | 1 936 | 1.06 | 1.01 | 39.2 | 1 534 | 0.994 | -0.000 | 0.0056 |
| varima | 25 006 | 953 | 1.32 | 1.30 | 43.1 | 1 857 | 0.993 | -0.224 | 0.0064 |
| persist_obs@varima | 25 006 | 953 | 1.13 | 1.11 | 39.0 | 1 518 | 0.994 | -0.000 | 0.0058 |

### NaN bırakılan · Eksik ≤ %90

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 163 745 | 3 974 | 1.79 | 0.92 | 115.2 | 13 275 | 0.918 | -0.000 | 0.0075 |
| persistence | 163 745 | 3 974 | 1.79 | 0.92 | 115.2 | 13 275 | 0.918 | -0.000 | 0.0075 |
| arima | 163 745 | 3 974 | 2.16 | 1.29 | 121.4 | 14 737 | 0.909 | -0.110 | 0.0080 |
| sarima | 163 745 | 3 974 | 2.22 | 1.35 | 122.1 | 14 905 | 0.908 | -0.123 | 0.0081 |
| autoarima | 163 745 | 3 974 | 2.13 | 1.26 | 116.6 | 13 587 | 0.916 | -0.023 | 0.0080 |
| garch | 76 127 | 2 075 | 2.32 | 1.33 | 39.5 | 1 562 | 0.994 | -0.024 | 0.0077 |
| persist_obs@garch | 76 127 | 2 075 | 2.22 | 1.00 | 39.1 | 1 525 | 0.994 | -0.000 | 0.0074 |
| varima | 26 802 | 1 019 | 1.30 | 1.27 | 41.9 | 1 753 | 0.993 | -0.221 | 0.0062 |
| persist_obs@varima | 26 802 | 1 019 | 1.11 | 1.09 | 37.9 | 1 435 | 0.995 | -0.000 | 0.0056 |

### NaN bırakılan · Eksik ≤ %80

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 171 341 | 4 111 | 1.74 | 0.91 | 112.6 | 12 674 | 0.920 | -0.000 | 0.0073 |
| persistence | 171 341 | 4 111 | 1.74 | 0.91 | 112.6 | 12 674 | 0.920 | -0.000 | 0.0073 |
| arima | 171 341 | 4 111 | 2.11 | 1.28 | 118.6 | 14 068 | 0.912 | -0.110 | 0.0078 |
| sarima | 171 341 | 4 111 | 2.17 | 1.34 | 119.3 | 14 240 | 0.910 | -0.124 | 0.0079 |
| autoarima | 171 341 | 4 111 | 2.09 | 1.25 | 113.9 | 12 975 | 0.918 | -0.024 | 0.0079 |
| garch | 79 572 | 2 166 | 2.28 | 1.34 | 39.5 | 1 559 | 0.993 | -0.034 | 0.0075 |
| persist_obs@garch | 79 572 | 2 166 | 2.18 | 1.00 | 38.8 | 1 508 | 0.994 | -0.000 | 0.0072 |
| varima | 27 961 | 1 045 | 1.32 | 1.30 | 38.7 | 1 499 | 0.994 | -0.100 | 0.0062 |
| persist_obs@varima | 27 961 | 1 045 | 1.12 | 1.10 | 36.9 | 1 364 | 0.995 | -0.000 | 0.0056 |

### NaN bırakılan · Eksik ≤ %75

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 173 222 | 4 121 | 1.73 | 0.91 | 112.0 | 12 538 | 0.921 | -0.000 | 0.0072 |
| persistence | 173 222 | 4 121 | 1.73 | 0.91 | 112.0 | 12 538 | 0.921 | -0.000 | 0.0072 |
| arima | 173 222 | 4 121 | 2.10 | 1.27 | 118.0 | 13 916 | 0.912 | -0.110 | 0.0078 |
| sarima | 173 222 | 4 121 | 2.15 | 1.33 | 118.7 | 14 087 | 0.911 | -0.124 | 0.0079 |
| autoarima | 173 222 | 4 121 | 2.07 | 1.24 | 113.3 | 12 835 | 0.919 | -0.024 | 0.0078 |
| garch | 80 610 | 2 183 | 2.26 | 1.33 | 39.2 | 1 540 | 0.993 | -0.034 | 0.0075 |
| persist_obs@garch | 80 610 | 2 183 | 2.15 | 1.00 | 38.6 | 1 490 | 0.994 | -0.000 | 0.0072 |
| varima | 28 412 | 1 059 | 1.31 | 1.29 | 38.5 | 1 483 | 0.994 | -0.103 | 0.0061 |
| persist_obs@varima | 28 412 | 1 059 | 1.12 | 1.09 | 36.7 | 1 345 | 0.995 | -0.000 | 0.0055 |

### NaN bırakılan · Eksik ≤ %70

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 178 440 | 4 203 | 1.71 | 0.91 | 110.4 | 12 184 | 0.922 | -0.000 | 0.0071 |
| persistence | 178 440 | 4 203 | 1.71 | 0.91 | 110.4 | 12 184 | 0.922 | -0.000 | 0.0071 |
| arima | 178 440 | 4 203 | 2.07 | 1.27 | 116.3 | 13 522 | 0.913 | -0.110 | 0.0077 |
| sarima | 178 440 | 4 203 | 2.13 | 1.33 | 117.0 | 13 688 | 0.912 | -0.123 | 0.0078 |
| autoarima | 178 440 | 4 203 | 2.05 | 1.24 | 111.7 | 12 473 | 0.920 | -0.024 | 0.0077 |
| garch | 83 409 | 2 233 | 2.23 | 1.33 | 38.8 | 1 508 | 0.993 | -0.034 | 0.0073 |
| persist_obs@garch | 83 409 | 2 233 | 2.12 | 1.00 | 38.2 | 1 459 | 0.994 | -0.000 | 0.0070 |
| varima | 29 633 | 1 092 | 1.30 | 1.28 | 38.0 | 1 446 | 0.994 | -0.103 | 0.0060 |
| persist_obs@varima | 29 633 | 1 092 | 1.10 | 1.08 | 36.2 | 1 312 | 0.995 | -0.000 | 0.0054 |

### Lineer regresyonla doldurulan (lr imputed) · Filtre yok

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 152 933 | 3 718 | 1.27 | 0.92 | 119.0 | 14 155 | 0.915 | -0.000 | 0.0066 |
| persistence | 152 933 | 3 718 | 4.24 | 1.63 | 267.4 | 71 514 | 0.571 | -4.052 | 0.0127 |
| arima | 152 933 | 3 718 | 4.96 | 2.32 | 267.6 | 71 592 | 0.571 | -4.058 | 0.0138 |
| sarima | 152 933 | 3 718 | 5.06 | 2.44 | 267.6 | 71 629 | 0.570 | -4.060 | 0.0140 |
| autoarima | 152 933 | 3 718 | 4.90 | 2.29 | 267.6 | 71 627 | 0.570 | -4.060 | 0.0135 |
| garch | 136 316 | 3 582 | 4.59 | 1.89 | 262.4 | 68 829 | 0.598 | -5.054 | 0.0135 |
| persist_obs@garch | 136 316 | 3 582 | 1.29 | 0.99 | 106.6 | 11 370 | 0.934 | -0.000 | 0.0070 |
| varima | 62 555 | 2 346 | 6.56 | 2.35 | 76.8 | 5 895 | 0.968 | -6.397 | 0.0112 |
| persist_obs@varima | 62 555 | 2 346 | 1.05 | 0.99 | 28.2 | 797 | 0.996 | -0.000 | 0.0043 |

### Lineer regresyonla doldurulan (lr imputed) · Eksik ≤ %90

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 163 745 | 3 974 | 1.79 | 0.92 | 115.2 | 13 275 | 0.918 | -0.000 | 0.0075 |
| persistence | 163 745 | 3 974 | 5.53 | 1.63 | 258.6 | 66 867 | 0.588 | -4.037 | 0.0137 |
| arima | 163 745 | 3 974 | 6.25 | 2.32 | 258.7 | 66 941 | 0.588 | -4.043 | 0.0148 |
| sarima | 163 745 | 3 974 | 6.35 | 2.44 | 258.8 | 66 981 | 0.587 | -4.046 | 0.0150 |
| autoarima | 163 745 | 3 974 | 6.19 | 2.29 | 258.9 | 67 019 | 0.587 | -4.048 | 0.0145 |
| garch | 146 214 | 3 824 | 6.05 | 1.89 | 253.5 | 64 253 | 0.613 | -5.027 | 0.0147 |
| persist_obs@garch | 146 214 | 3 824 | 1.88 | 0.99 | 103.2 | 10 660 | 0.936 | -0.000 | 0.0080 |
| varima | 66 929 | 2 505 | 9.86 | 2.34 | 74.8 | 5 601 | 0.969 | -5.936 | 0.0131 |
| persist_obs@varima | 66 929 | 2 505 | 2.38 | 0.99 | 28.4 | 808 | 0.995 | -0.000 | 0.0059 |

### Lineer regresyonla doldurulan (lr imputed) · Eksik ≤ %80

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 171 341 | 4 111 | 1.74 | 0.91 | 112.6 | 12 674 | 0.920 | -0.000 | 0.0073 |
| persistence | 171 341 | 4 111 | 5.34 | 1.61 | 252.5 | 63 766 | 0.599 | -4.031 | 0.0133 |
| arima | 171 341 | 4 111 | 6.05 | 2.29 | 252.6 | 63 802 | 0.599 | -4.034 | 0.0143 |
| sarima | 171 341 | 4 111 | 6.15 | 2.41 | 252.7 | 63 852 | 0.598 | -4.038 | 0.0146 |
| autoarima | 171 341 | 4 111 | 5.99 | 2.27 | 252.8 | 63 889 | 0.598 | -4.041 | 0.0141 |
| garch | 153 068 | 3 953 | 5.84 | 1.87 | 247.4 | 61 222 | 0.623 | -5.020 | 0.0143 |
| persist_obs@garch | 153 068 | 3 953 | 1.83 | 0.98 | 100.8 | 10 169 | 0.937 | -0.000 | 0.0078 |
| varima | 70 333 | 2 611 | 9.48 | 2.33 | 71.4 | 5 094 | 0.971 | -5.664 | 0.0127 |
| persist_obs@varima | 70 333 | 2 611 | 2.30 | 0.98 | 27.7 | 765 | 0.996 | -0.000 | 0.0058 |

### Lineer regresyonla doldurulan (lr imputed) · Eksik ≤ %75

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 173 222 | 4 121 | 1.73 | 0.91 | 112.0 | 12 538 | 0.921 | -0.000 | 0.0072 |
| persistence | 173 222 | 4 121 | 5.29 | 1.60 | 251.2 | 63 078 | 0.600 | -4.031 | 0.0132 |
| arima | 173 222 | 4 121 | 6.00 | 2.28 | 251.2 | 63 114 | 0.600 | -4.034 | 0.0142 |
| sarima | 173 222 | 4 121 | 6.10 | 2.40 | 251.3 | 63 166 | 0.600 | -4.038 | 0.0144 |
| autoarima | 173 222 | 4 121 | 5.94 | 2.26 | 251.4 | 63 201 | 0.599 | -4.041 | 0.0140 |
| garch | 154 768 | 3 964 | 5.79 | 1.86 | 246.1 | 60 555 | 0.624 | -5.020 | 0.0141 |
| persist_obs@garch | 154 768 | 3 964 | 1.82 | 0.98 | 100.3 | 10 058 | 0.938 | -0.000 | 0.0078 |
| varima | 71 122 | 2 625 | 9.37 | 2.30 | 71.0 | 5 035 | 0.971 | -5.675 | 0.0125 |
| persist_obs@varima | 71 122 | 2 625 | 2.28 | 0.97 | 27.5 | 754 | 0.996 | -0.000 | 0.0057 |

### Lineer regresyonla doldurulan (lr imputed) · Eksik ≤ %70

| Model | Gün | Ürün | MAPE % | sMAPE % | RMSE (TL) | MSE | R² seviye | R² değişim | MSLE |
|---|---|---|---|---|---|---|---|---|---|
| persist_obs | 178 440 | 4 203 | 1.71 | 0.91 | 110.4 | 12 184 | 0.922 | -0.000 | 0.0071 |
| persistence | 178 440 | 4 203 | 5.36 | 1.60 | 247.5 | 61 257 | 0.606 | -4.028 | 0.0132 |
| arima | 178 440 | 4 203 | 6.06 | 2.28 | 247.6 | 61 294 | 0.606 | -4.031 | 0.0142 |
| sarima | 178 440 | 4 203 | 6.16 | 2.40 | 247.7 | 61 344 | 0.606 | -4.035 | 0.0144 |
| autoarima | 178 440 | 4 203 | 6.01 | 2.26 | 247.7 | 61 377 | 0.606 | -4.037 | 0.0140 |
| garch | 159 567 | 4 044 | 5.86 | 1.86 | 242.4 | 58 760 | 0.631 | -5.014 | 0.0141 |
| persist_obs@garch | 159 567 | 4 044 | 1.79 | 0.97 | 98.8 | 9 771 | 0.939 | -0.000 | 0.0077 |
| varima | 73 550 | 2 687 | 9.55 | 2.29 | 70.0 | 4 896 | 0.971 | -5.552 | 0.0127 |
| persist_obs@varima | 73 550 | 2 687 | 2.23 | 0.96 | 27.3 | 747 | 0.996 | -0.000 | 0.0057 |

