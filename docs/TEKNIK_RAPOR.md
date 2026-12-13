# Optik Form Okuyucu: Teknik Rapor

**Ders:** Görüntü İşleme
**Proje:** OpenCV tabanlı Optik İşaret Tanıma (OMR) ve otomatik puanlama sistemi
**Sürüm:** 1.0 (mevcut sistemin incelemesi) → 2.0 (geliştirilmiş sistem) → Aralık 2026 eklemeleri (Bölüm 16)
**Tarih:** Kasım 2026 (Bölüm 16: Aralık 2026)

---

## İçindekiler

1. [Özet](#1-özet)
2. [Mevcut sistemin (v1.0) incelemesi](#2-mevcut-sistemin-v10-incelemesi)
3. [v1.0'da tespit edilen sınırlar ve riskler](#3-v10da-tespit-edilen-sınırlar-ve-riskler)
4. [Geliştirilmiş mimari (v2.0)](#4-geliştirilmiş-mimari-v20)
5. [Optik form olmayan görüntülerin tespiti](#5-optik-form-olmayan-görüntülerin-tespiti)
6. [Çok biçimli giriş: PDF, ZIP, çok sayfalı TIFF](#6-çok-biçimli-giriş-pdf-zip-çok-sayfalı-tiff)
7. [Cevap anahtarı kaynakları](#7-cevap-anahtarı-kaynakları)
8. [Şüpheli işaret tespiti ve kalite uyarıları](#8-şüpheli-işaret-tespiti-ve-kalite-uyarıları)
9. [Sınıf istatistikleri ve madde analizi](#9-sınıf-istatistikleri-ve-madde-analizi)
10. [Web uygulaması](#10-web-uygulaması)
11. [Test ve doğrulama](#11-test-ve-doğrulama)
12. [Performans](#12-performans)
13. [Kurulum ve çalıştırma](#13-kurulum-ve-çalıştırma)
14. [Sınırlar ve gelecek çalışmalar](#14-sınırlar-ve-gelecek-çalışmalar)
15. [Ek: değişen ve eklenen dosyalar](#15-ek-değişen-ve-eklenen-dosyalar)
16. [v2.0 sonrası geliştirmeler (Aralık 2026)](#16-v20-sonrası-geliştirmeler-aralık-2026)

---

## 1. Özet

Proje, telefonla çekilmiş ya da taranmış bir optik formu düzleştiren, işaretli şıkları okuyan ve cevap anahtarına göre puanlayan bir görüntü işleme sistemidir. v1.0 komut satırından çalışan, sağlam bir klasik görüntü işleme hattına (köşe işaretçisi tespiti, perspektif dönüşümü, morfolojik ışık düzeltme, balon doluluk ölçümü) sahipti.

v2.0'da sistem şu yönlerde geliştirildi:

| Alan | v1.0 | v2.0 |
|---|---|---|
| Arayüz | Komut satırı | Komut satırı + **Flask web uygulaması** + JSON API + Docker |
| Yanlış görüntü | Anlamsız hata ya da yanlış puan riski | **Form doğrulayıcı**: kalite + geometri + 280 balonluk şablon testi; isteğe bağlı çevrimdışı **YOLO** ile "görselde ne var" bilgisi |
| Giriş biçimi | Görüntü dosyası / klasör | Görüntü, **çok sayfalı PDF**, **ZIP**, çok sayfalı TIFF |
| Cevap anahtarı | JSON dosyası | JSON, serbest metin (`1-A 2-B …`), **doldurulmuş anahtar formunun fotoğrafı** |
| Okuma güvenilirliği | İkili karar (işaretli/boş) | Eşiğe yakın balonlar **"şüpheli"** olarak işaretlenir, görselde mor çerçeve, web'de **elle düzeltme** |
| Çıktı | CSV + renkli görsel | CSV, **Excel (3 sayfa)**, JSON, renkli görsel |
| Analiz | Yok | Ortalama, medyan, std. sapma, not dağılımı, **madde güçlüğü, ayırt edicilik, çeldirici analizi, KR-20** |
| Veri kontrolü | Yok | **Mükerrer öğrenci no**, okunamayan hane, bulanık/çok renkli görüntü uyarıları |
| Test | 30 test | **63 test** (hepsi geçiyor) |

Tüm işlem yerel bilgisayarda, internet bağlantısı olmadan çalışır.

---

## 2. Mevcut sistemin (v1.0) incelemesi

### 2.1 Teknoloji yığını

| Bileşen | Kullanım |
|---|---|
| Python ≥ 3.9 | Dil |
| OpenCV (`opencv-python` ≥ 4.8) | Görüntü okuma, morfoloji, eşikleme, kontur analizi, perspektif dönüşümü, çizim |
| NumPy (≥ 1.24) | Piksel dizileri, maske ve istatistik işlemleri |
| pytest | Otomatik testler |

Dış bir makine öğrenmesi modeli kullanılmaz; sistem tamamen **klasik (kural tabanlı) görüntü işleme** ile çalışır. Bu, açıklanabilirlik ve eğitim verisi gerektirmemesi açısından ders projesi için doğru bir tercihtir.

### 2.2 Modül yapısı

```
main.py              Komut satırı (generate-form | grade | demo), CSV yazımı
omr/layout.py        Formun kanonik geometrisi: tek doğruluk kaynağı
omr/formgen.py       Boş form çizimi, sentetik doldurma, "kamera fotoğrafı" simülasyonu
omr/io.py            Unicode (Türkçe) yol destekli imread / imwrite
omr/align.py         Köşe işaretçisi tespiti, perspektif düzeltme, yön çözümü
omr/reader.py        Işık normalizasyonu, balon doluluk ölçümü, karar, öğrenci no
omr/grader.py        Cevap anahtarı doğrulama ve puanlama
omr/visualize.py     Sonuçların renkli halkalarla çizimi
omr/pipeline.py      Uçtan uca akış ve debug görselleri
tests/test_pipeline.py  30 test
```

Bağımlılık yönü tek yönlüdür: `layout` ← `formgen`, `align`, `reader` ← `grader` ← `visualize` ← `pipeline` ← `main`. Formun geometrisinin tek bir dosyada (`layout.py`) tutulması, üretici ve okuyucunun her zaman tutarlı kalmasını sağlayan iyi bir tasarım kararıdır.

### 2.3 Form tasarımı (`layout.py`)

Form, A4 oranında **1000 × 1414 piksellik kanonik bir tuval** üzerinde tanımlıdır. Tüm okuma işlemleri bu koordinat sisteminde yapılır.

| Öğe | Geometri |
|---|---|
| Köşe işaretçileri | 4 adet 40×40 px dolu siyah kare, merkezler (50,50) (950,50) (950,1364) (50,1364) |
| Yön çubuğu | 70×16 px siyah dikdörtgen, merkez (135,50), yalnızca sol üst köşenin yanında (asimetri) |
| Cevap alanı | 40 soru × 5 şık (A–E), 2 sütun × 20 satır, balon yarıçapı 12 px; sütun x0 = 170 / 630, şık adımı 50 px, ilk satır y = 680, satır adımı 33 px |
| Öğrenci no | 8 hane × 10 rakam; x0 = 130, hane adımı 46 px, y0 = 260, rakam adımı 34 px |

Balon merkezleri kapalı formüllerle hesaplanır:

```
answer_bubble_center(q, o) = (ANSWER_X0[q // 20] + 50·o,  680 + 33·(q mod 20))
id_bubble_center(p, d)     = (130 + 46·p,  260 + 34·d)
```

### 2.4 İşlem hattı (pipeline)

```mermaid
flowchart LR
    A[Görüntü] --> B[io.imread\nUnicode yol] --> C[limit_size\nuzun kenar 1800 px]
    C --> D[Arka plan kestirimi\nMORPH_CLOSE + divide] --> E[Otsu + açma]
    E --> F[Kontur filtreleri\nalan, en/boy, extent, solidity] --> G[order_points\nx+y, y−x]
    G --> H[4 dönüş için\nwarpPerspective] --> I[Yön çubuğu skoru\nen koyu = doğru yön]
    I --> J[Işık normalizasyonu\n41×41 elips + Gauss σ=8] --> K[Balon doluluk oranı\nr=8 disk, norm<190]
    K --> L[Karar\noran ≥ 0,40] --> M[Puanlama] --> N[Overlay + CSV]
```

#### Adım 1: Ön işleme ve boyut sınırlama
`io.imread`, dosyayı `np.fromfile` ile bayt dizisi olarak okuyup `cv2.imdecode` ile çözer. Böylece Windows'ta `cv2.imread`'in Türkçe karakterli yollarda sessizce `None` döndürmesi sorunu aşılır. Telefon fotoğrafları (4000+ px) uzun kenarı 1800 px olacak şekilde `INTER_AREA` (alan ortalaması, örtüşme bozulmasını en aza indirir) ile küçültülür.

#### Adım 2: Köşe işaretçisi maskesi (`align._marker_mask`)
1. **Arka plan kestirimi:** Gri görüntüye, işaretçiden büyük (görüntünün %6'sı, en az 31 px, tek sayı) dikdörtgen yapı elemanıyla **morfolojik kapama** (genişletme → aşındırma) uygulanır. Kapama, yapı elemanından küçük koyu nesneleri (işaretçi, yazı, balon) "doldurur" ve geriye yavaş değişen aydınlatma alanını bırakır.
2. **Normalizasyon:** `cv2.divide(gray, bg, scale=255)` ile piksel bazında oran alınır. Kâğıt ~255'e çekilir, gölgeler ortadan kalkar. Bu, Retinex benzeri bir **düz alan düzeltmesidir** (flat-field correction).
3. **Otsu eşikleme:** Histogramı iki sınıfa ayıran, sınıf içi varyansı en aza indiren eşik otomatik seçilir (`THRESH_BINARY_INV | THRESH_OTSU`).
4. **3×3 morfolojik açma** ile tuz-biber gürültüsü temizlenir.

#### Adım 3: Kare aday seçimi (`_find_square_candidates`)
`findContours(RETR_LIST)` ile bulunan her kontur dört geometrik filtreden geçer:

| Ölçü | Formül | Eşik | Amaç |
|---|---|---|---|
| Alan oranı | A / (W·H) | 1,5·10⁻⁴ … 10⁻² | Gürültüyü ve büyük nesneleri ele |
| En/boy | min(w,h) / max(w,h) (minAreaRect) | ≥ 0,65 | Kareye yakın; yön çubuğu (70×16) elenir |
| Extent | A / (w·h) | ≥ 0,85 | Dolu daire π/4 ≈ 0,785 olduğundan **işaretli balonlar elenir** |
| Solidity | A / A(convexHull) | ≥ 0,90 | Girintili/düzensiz şekilleri ele |

Geçen konturların ağırlık merkezi momentlerden hesaplanır: (m10/m00, m01/m00).

#### Adım 4: Köşe sıralama (`order_points`)
s = x + y ve d = y − x değerleriyle: sol üst = argmin(s), sağ üst = argmin(d), sağ alt = argmax(s), sol alt = argmax(d). Dört indeks farklı değilse ya da seçilen dörtgen görüntünün %8'inden küçükse `AlignmentError` fırlatılır.

#### Adım 5: Perspektif düzeltme ve yön çözümü
Dört nokta eşlemesinden 3×3 homografi `getPerspectiveTransform` ile hesaplanır, `warpPerspective` ile kanonik tuvale açılır. Dört köşe kare simetrik olduğundan köşe sırası `np.roll` ile 4 kez kaydırılır (0°/90°/180°/270°); her biri için yön çubuğunun olması gereken bölgenin koyuluğu `255 − ortalama` ile ölçülür ve en yüksek skor seçilir. Skor < 100 ise hata verilir.

#### Adım 6: Okuma (`reader.py`)
1. Düzleştirilmiş formda tekrar ışık normalizasyonu: 41×41 **elips** yapı elemanıyla kapama (balon çapı 24 < 41 olduğu için balonlar arka plana karışmaz) + σ = 8 Gauss yumuşatma + bölme.
2. Koyu maske: `norm < dark_level (190)`.
3. Her balon merkezinde **yarıçapı 8 px** disk maske. Basılı çember yarıçapı 12 olduğundan çember çizgisi ölçüme girmez (boş balonun "dolu" görünmesi engellenir).
4. **Doluluk oranı** = diskteki koyu piksel sayısı / disk piksel sayısı.
5. Karar: oran ≥ `mark_ratio (0,40)` olan şıklar işaretli. 0 işaret → boş (`None`), 1 → harf, ≥ 2 → çift (`*`). Öğrenci numarasında tek işaret dışındaki her durum `?`.

Ortalama gri değeri yerine **koyu piksel oranı** kullanılması, soluk kurşun kalemde ayırt ediciliği artırır ve tek bir lekenin etkisini sınırlar.

#### Adım 7: Puanlama (`grader.py`)
Anahtar yüklenirken doğrulanır (1–40 soru, yalnızca A–E veya X). Puan:

```
puan = max(0,  D·p − Y·p·c)        p: soru başı puan (varsayılan 100/n),  c: yanlış cezası
```

Boş ve çift işaret ceza almaz; anahtarda `X` (iptal) herkese doğru sayılır.

#### Adım 8: Görselleştirme ve çıktı
Doğru (kalın yeşil), yanlış (kırmızı), doğru cevabın yeri (ince yeşil), çift işaret (turuncu) halkaları çizilir; PUAN kutusuna özet yazılır. CSV `utf-8-sig` + `;` ayraçla Excel uyumlu yazılır.

#### Adım 9: Sentetik veri üretimi (`formgen.py`)
`fill_form` (rastgele kayma, boyut, ton ile el işareti), `simulate_photo` (rastgele perspektif ±45 px, ±6° dönme, masa dokusu, ışık gradyanı ±%20, Gauss gürültüsü σ=5, bulanıklık σ=1, isteğe bağlı 90° dönmeler) ve `random_answers` fonksiyonları, **gerçek değeri bilinen** test verisi üretir. Bu, sistemin doğruluğunu nicel olarak ölçmeyi mümkün kılan önemli bir mühendislik kararıdır.

### 2.5 v1.0'ın güçlü yönleri

- Açık, modüler ve tek yönlü bağımlılık yapısı; `layout.py` tek doğruluk kaynağı.
- Işığa dayanıklılık için iki aşamalı morfolojik arka plan çıkarma.
- İşaretli balonların köşe sanılmasını önleyen *extent* filtresi gibi düşünülmüş ayrıntılar.
- Asimetrik yön çubuğu ile dönme belirsizliğinin çözümü.
- Gerçek değeri bilinen sentetik veriyle 24 senaryolu (6 öğrenci × 4 yön) uçtan uca test.
- Türkçe yol desteği, Excel uyumlu CSV, hatalı kâğıtta durmayan toplu işlem.

---

## 3. v1.0'da tespit edilen sınırlar ve riskler

| # | Bulgu | Etki | v2.0'daki çözüm |
|---|---|---|---|
| 1 | **Form olmayan görüntü denetimi yok.** Hizalama yalnızca "4 kare benzeri şekil + yön çubuğu bölgesi koyu mu?" sorusuna bakıyor. Köşelerinde koyu kare benzeri nesneler olan başka bir belge (ör. QR kodlu bir kâğıt, başka bir kurumun optik formu) hizalamayı geçip **anlamsız ama geçerli görünen bir puan** üretebilir. | Sessiz yanlış not | `validator.py`: 280 balonun basılı çemberini doğrulayan şablon testi (Bölüm 5) |
| 2 | Kullanıcıya hata mesajı yalnızca teknik ("Köşe işaretçileri bulunamadı 0/4"); görüntünün ne olduğu söylenmiyor. | Kullanılabilirlik | Doğrulayıcı mesajları + isteğe bağlı YOLO içerik tespiti |
| 3 | Yalnızca tek tek görüntü dosyası; okulda taramalar genelde **çok sayfalı PDF** olarak gelir. | Pratik kullanım | `documents.py`: PDF/ZIP/TIFF |
| 4 | Eşiğe yakın balonlar (yarım doldurma, silinmiş işaret) sessizce bir tarafa karar veriyor. | Sessiz okuma hatası | Şüpheli işaret tespiti + mor çerçeve + elle düzeltme |
| 5 | Aynı öğrenci numarasının iki kâğıtta görünmesi denetlenmiyor. | Veri hatası | Mükerrer numara uyarısı |
| 6 | Sınıf düzeyinde analiz yok; öğretmen için en değerli bilgilerden olan **soru kalitesi** ölçülmüyor. | Eksik özellik | `analytics.py` (Bölüm 9) |
| 7 | Cevap anahtarı yalnızca JSON dosyası ile giriliyor. | Kullanılabilirlik | Metin, JSON ve anahtar formu fotoğrafı |
| 8 | `demo` komutu `samples/` içindeki görüntüleri her çalıştırmada yeniden yazıyor; OpenCV/libjpeg sürümüne göre baytlar değiştiği için git'te gereksiz değişiklik görünüyor. | Küçük | Raporda not edildi (davranış korunarak bırakıldı) |
| 9 | Form düzeni sabit (40 soru, 8 hane). Farklı formlar için `layout.py` değiştirilmeli. | Tasarım gereği | Değişmedi; gelecek çalışma |

---

## 4. Geliştirilmiş mimari (v2.0)

### 4.1 Katmanlar

```mermaid
flowchart TB
    subgraph Arayuz["Arayüz katmanı"]
        CLI["main.py\ngrade | validate | demo | web | generate-form"]
        WEB["webapp/\nFlask: sayfalar + JSON API"]
    end
    subgraph Uygulama["Uygulama katmanı"]
        BATCH["batch.py\ntoplu işlem, uyarılar"]
        KEYS["keysource.py\nanahtar kaynakları"]
        AN["analytics.py\nistatistik + madde analizi"]
        EX["export.py\nCSV / Excel"]
        JOBS["webapp/jobs.py\niş saklama"]
    end
    subgraph Goruntu["Görüntü işleme çekirdeği"]
        DOC["documents.py\nPDF / ZIP / TIFF"]
        VAL["validator.py\nform doğrulama"]
        DET["detector.py\nYOLO ONNX (isteğe bağlı)"]
        AL["align.py"]
        RD["reader.py"]
        GR["grader.py"]
        VIS["visualize.py"]
        LY["layout.py"]
    end
    CLI --> BATCH
    WEB --> BATCH
    WEB --> JOBS
    CLI --> KEYS
    WEB --> KEYS
    BATCH --> DOC
    BATCH --> VAL --> AL
    VAL -. form değilse .-> DET
    BATCH --> RD --> GR --> VIS
    WEB --> AN
    CLI --> AN
    AN --> EX
    AL --> LY
    RD --> LY
```

Komut satırı ve web arayüzü **aynı** `batch.process_pages` fonksiyonunu kullanır; iki arayüz her zaman aynı sonucu üretir. Görüntü işleme çekirdeği Flask'a bağımlı değildir.

### 4.2 Bir kâğıdın yolculuğu (v2.0)

```mermaid
sequenceDiagram
    participant K as Kullanıcı
    participant W as Web / CLI
    participant D as documents
    participant V as validator
    participant R as reader + grader
    participant A as analytics
    K->>W: anahtar + dosyalar (jpg/pdf/zip)
    W->>D: load_bytes()
    D-->>W: Page listesi (her PDF sayfası ayrı)
    loop her sayfa
        W->>V: validate_form(image)
        alt form değil
            V-->>W: not_form + mesaj (+ YOLO etiketleri)
        else form
            V-->>W: form + hizalanmış görüntü
            W->>R: read_form → grade → overlay
            R-->>W: puan, şüpheli sorular, uyarılar
        end
    end
    W->>A: class_stats()
    A-->>K: sonuç tablosu, dağılım, soru analizi, Excel
```

Doğrulayıcı hizalama sonucunu (`AlignResult`) geri döndürdüğü için hizalama **iki kez yapılmaz**.

---

## 5. Optik form olmayan görüntülerin tespiti

### 5.1 Neden YOLO tek başına yeterli değil?

Hazır YOLO modelleri (YOLOv8/YOLO11) COCO veri setinin 80 sınıfıyla eğitilmiştir: insan, araba, kedi, cep telefonu, kitap… **"Optik form" sınıfı yoktur.** Bu nedenle hazır bir YOLO modeli "bu bir optik form mu?" sorusunu doğrudan cevaplayamaz. Projeye özel bir YOLO eğitmek ise etiketli veri ve GPU gerektirir. Öte yandan bizim formumuzun **geometrisini tam olarak biliyoruz**; bu bilgi, genel amaçlı bir öğrenme modelinden çok daha güçlü ve açıklanabilir bir doğrulama sağlar.

Bu yüzden iki katmanlı bir tasarım seçildi:

1. **Asıl karar:** kural tabanlı, modelsiz, çevrimdışı şablon doğrulayıcı (`validator.py`).
2. **Yardımcı bilgi:** isteğe bağlı YOLO ONNX modeli (`detector.py`), yalnızca görüntü form *değilse* çalışır ve kullanıcıya görselde ne olduğunu söyler.

### 5.2 Doğrulama adımları (`validator.py`)

| # | Kontrol | Yöntem | Karar |
|---|---|---|---|
| 1 | Çözünürlük | min(genişlik, yükseklik) | < 300 px → *okunamaz* |
| 2 | Parlaklık | ortalama gri değer (800 px'e küçültülmüş) | < 25 → *okunamaz* |
| 3 | Netlik | Laplace operatörünün varyansı | < 30 → uyarı ("bulanık") |
| 4 | Renklilik | Hasler–Süsstrunk ölçüsü | ≥ 45 → uyarı ("sıradan fotoğraf olabilir") |
| 5 | Geometri | `align_form` (4 köşe + yön çubuğu) | başarısız → *form değil* |
| 6 | **Balon şablonu** | 280 balonun basılı çemberi beklenen yerde mi? | oran ≥ 0,70 → *form*; 0,35–0,70 → *şüpheli*; < 0,35 → *form değil* |

**Hasler–Süsstrunk renklilik ölçüsü:**

```
rg = R − G,   yb = ½(R + G) − B
C  = √(σ_rg² + σ_yb²) + 0,3 · √(μ_rg² + μ_yb²)
```

Beyaz kâğıt + siyah baskı fotoğraflarında C tipik olarak 5–30 arasındadır; renkli sahne fotoğraflarında 50'nin üzerine çıkar.

**Balon şablon testi (asıl ayırt edici adım):** Düzleştirilmiş ve ışığı normalize edilmiş görüntüde, `layout.py`'deki 280 balon merkezinin her biri için:

```
halka(r)  = merkez etrafında r yarıçaplı çember üzerinde 32 açıda örneklenen piksel değerleri
            (cv2.remap ile alt-piksel doğrulukta bilineer örnekleme)
çember    = ortalama_açılar( min(halka(11), halka(12), halka(13)) )     # basılı çizgi
dış       = ortalama( halka(17) )                                    # çizginin hemen dışı (kâğıt)
balon var ⇔ dış − çember > 25
şablon_skoru = (balonu bulunanların sayısı) / 280
```

Üç yarıçapın minimumunun alınması, hizalamadaki ±1 px hatalara karşı dayanıklılık sağlar. Dolu (işaretli) balonlarda da çember koyu, 17 px'teki halka beyaz olduğundan test geçer; yani doğrulama öğrencinin işaretlemelerinden etkilenmez. Tüm hesap vektörel (tek `remap` çağrısı / yarıçap) olduğundan çok hızlıdır.

Gerçek formlarda skor ≈ 1,00 çıkar. Köşelerinde kare olan ama balon düzeni olmayan bir belgede skor ≈ 0,01'dir. Cevap alanı kapatılmış ya da yırtık bir formda (ör. %32) "form değil/şüpheli" kararı verilir ve kâğıt **puanlanmaz**; böylece sessiz yanlış not riski ortadan kalkar.

### 5.3 Deneysel sonuç

Sentetik veri üzerinde (`formgen.py`):

| Küme | Adet | İçerik | Doğru karar |
|---|---|---|---|
| Gerçek formlar | 60 | 4 yön; normal, çok soluk kalem, 650×900 düşük çözünürlük, JPEG kalite 40 | **60/60 form** |
| Form olmayanlar | 60 | rastgele gürültü, renkli sahne, yazılı belge, **köşe kare + yön çubuğu + rastgele daireler içeren sahte form**, dama tahtası, farklı düzende balonlu başka form | **60/60 reddedildi** (0 yanlış kabul) |

Ortalama doğrulama süresi: ~60 ms/görüntü (4 çekirdekli sanal makine).

> **Dürüst not:** Bu ölçümler simüle edilmiş fotoğraflarla yapılmıştır. Gerçek fotoğraflarda eşiklerin (`FORM_MIN`, `RING_CONTRAST`) birkaç gerçek örnekle kontrol edilmesi önerilir.

### 5.4 İsteğe bağlı YOLO (`detector.py`)

- **Çalışma zamanı:** OpenCV DNN (`cv2.dnn.readNetFromONNX`). PyTorch veya `ultralytics` kurulumu **gerekmez**; tamamen çevrimdışıdır.
- **Ön işleme:** *Letterbox* (oranı koruyarak 640×640'a yerleştirme, gri 114 dolgu), 1/255 ölçekleme, BGR→RGB.
- **Son işleme:** YOLOv8 çıktısı (1, 84, 8400) → (8400, 84) devrik; her satırda sınıf skorlarının en büyüğü; güven ≥ 0,35; kutular letterbox'tan orijinal koordinata geri dönüştürülür; `cv2.dnn.NMSBoxes` ile IoU 0,45 çakışma bastırma.
- **Etkinleştirme:** `models/yolov8n.onnx` dosyası varsa ya da `OMR_YOLO_MODEL` ortam değişkeni verilirse otomatik yüklenir; yoksa sistem bu adımı atlar. Model hazırlama adımları `models/README.md` içindedir.
- **Kullanıcıya etkisi:** "Bu görüntü bir optik form gibi görünmüyor… Görselde tespit edilenler: insan, cep telefonu." Etiketler Türkçeye çevrilir.
- Son işleme mantığı birim testle doğrulanmıştır (NMS dahil). Gerçek model dosyası, geliştirme ortamında internet erişimi kısıtlı olduğu için uçtan uca denenememiştir; model eklendiğinde `python main.py validate kedi.jpg` ile kontrol edilmesi önerilir.

### 5.5 Projeye özel YOLO önerisi (gelecek çalışma)
`formgen.simulate_photo` perspektif matrisini bildiği için formun fotoğraftaki dörtgeni kesin olarak hesaplanabilir. Bu, **otomatik etiketli** binlerce eğitim görüntüsü üretmeyi mümkün kılar (arka plana gerçek masa/oda fotoğrafları eklenerek). Böyle eğitilen tek sınıflı bir YOLO modeli, köşe işaretçilerinden biri kapalı olsa bile formun yerini bulabilir.

---

## 6. Çok biçimli giriş: PDF, ZIP, çok sayfalı TIFF

`documents.py` her girdiyi `Page(name, image, error)` nesnelerine açar:

| Biçim | Yöntem |
|---|---|
| JPG/PNG/BMP/WEBP | `cv2.imdecode` |
| TIFF (çok sayfalı) | `cv2.imdecodemulti` → her sayfa ayrı |
| PDF | **PyMuPDF** ile her sayfa **200 dpi** RGB olarak rasterleştirilir (A4 ≈ 1654×2339 px). Poppler gibi sistem kurulumu gerektirmez. |
| ZIP | İçindeki görüntü ve PDF'ler sıralı açılır; `__MACOSX` ve gizli dosyalar atlanır |

Sayfa adları kullanıcıya `sinif.pdf - s.3` biçiminde gösterilir. Bozuk dosyalar sistemi durdurmaz; `error` alanıyla raporlanır. Kötü niyetli/dev girdilere karşı en fazla 500 sayfa işlenir; web yüklemesi 150 MB ile sınırlıdır.

Ayrıca `formgen.blank_form_pdf()` boş formu A4 PDF olarak üretir; PNG'nin aksine yazıcıda ölçek sorunu yaşanmaz.

---

## 7. Cevap anahtarı kaynakları

| Kaynak | Fonksiyon | Ayrıntı |
|---|---|---|
| Serbest metin | `grader.parse_key_text` | `ABCDE…`, `A, B; C`, `1-A 2-B 3) C 4.D` (sıra önemsiz, eksik numara hatası). `X` = iptal. |
| JSON | `keysource.answers_from_json` | v1.0 biçimi; `exam_name`, `points_per_question`, `wrong_penalty` de okunur |
| **Anahtar formu** | `keysource.answers_from_key_sheet` | Öğretmen boş forma doğru cevapları işaretler, fotoğrafını ya da PDF'ini yükler. Form doğrulanır, okunur; soru sayısı verilmezse **son işaretli soruya kadar** kullanılır. Arada boş veya çift işaretli soru varsa anahtar **reddedilir** (anahtarda belirsizlik kabul edilemez). Soluk işaretler uyarı olarak bildirilir. |

---

## 8. Şüpheli işaret tespiti ve kalite uyarıları

`ReaderParams.uncertain_margin = 0,15` ile, bir sorunun herhangi bir şıkkının doluluk oranı eşiğe yakınsa (|oran − 0,40| < 0,15, yani 0,25–0,55 arası) soru **şüpheli** olarak işaretlenir. Bu durum tipik olarak yarım doldurma, tam silinmemiş eski işaret ya da leke durumlarında oluşur. Karar kuralı değişmez (geriye dönük uyumluluk korunur); yalnızca öğretmen uyarılır:

- Sonuç görselinde soru satırı **mor çerçeve** ile gösterilir.
- Web'de kâğıt sayfasında soru mor kenarlıkla vurgulanır ve öğretmen cevabı **açılır listeden düzeltebilir**. Düzeltme kaydedilince puan, sınıf istatistikleri ve Excel otomatik yeniden hesaplanır (bkz. 10.3).

Diğer uyarılar (`batch.py`): okunamayan öğrenci no hanesi, şüpheli öğrenci no, **aynı öğrenci numarasının birden çok kâğıtta görünmesi**, bulanık görüntü, çok renkli görüntü.

---

## 9. Sınıf istatistikleri ve madde analizi

`analytics.class_stats` Klasik Test Kuramı ölçülerini hesaplar (N: puanlanan öğrenci, k: soru sayısı, X: doğru/yanlış matrisi N×k):

| Ölçü | Formül | Yorum |
|---|---|---|
| Ortalama, medyan, std. sapma, min, max | standart | — |
| Geçen sayısı | puan/maks ≥ geçme notu | varsayılan %50 |
| Not dağılımı | %10'luk aralıklarla histogram | — |
| **Madde güçlüğü** | pⱼ = (1/N) Σᵢ Xᵢⱼ | 0 = çok zor, 1 = çok kolay |
| **Ayırt edicilik** | Dⱼ = p(üst %27) − p(alt %27) | ≥ 0,40 çok iyi, 0,30–0,39 iyi, 0,20–0,29 düzeltilmeli, < 0,20 zayıf (Ebel ölçütü). N ≥ 4 gerekir. |
| **Çeldirici analizi** | her şıkkın seçilme sayısı | en çok seçilen yanlış şık (≥ 2 kişi) vurgulanır; hiç seçilmeyen çeldirici işlevsizdir |
| **KR-20 güvenirlik** | (k/(k−1)) · (1 − Σ pⱼ(1−pⱼ) / σ²_toplam) | ≥ 0,70 kabul edilebilir iç tutarlılık |

Bu analizler öğretmene hangi soruların hatalı/belirsiz olabileceğini (ör. ayırt ediciliği negatif soru: başarılı öğrenciler yanlış yapıyor → anahtar hatası olabilir) gösterir.

`export.py`:
- **CSV:** `utf-8-sig`, `;` ayraç, Excel'de Türkçe karakterler doğru açılır; form olmayanlar `FORM DEĞİL: …` olarak listelenir.
- **Excel (openpyxl):** "Sonuçlar", "Soru Analizi", "Özet" sayfaları; başlık biçimlendirme ve sabitlenmiş başlık satırı.

---

## 10. Web uygulaması

### 10.1 Teknoloji ve ilkeler
- **Flask 3**, Jinja2 şablonları, saf CSS ve ~150 satır saf JavaScript. Hiçbir CDN veya dış kaynak kullanılmaz; sistem internetsiz çalışır.
- Görüntüler hiçbir dış servise gönderilmez.
- Açık/koyu tema (`prefers-color-scheme`), telefon genişliğinde (390 px) yatay kaydırmasız düzen.
- Üretim için `Dockerfile` (gunicorn, 2 işçi).

### 10.2 Sayfalar ve uç noktalar

| Yöntem | Yol | İşlev |
|---|---|---|
| GET | `/` | Ana sayfa: anahtar (3 sekme) + ayarlar + sürükle-bırak yükleme |
| POST | `/grade` | Puanlama; sonuç sayfasına yönlendirir |
| GET | `/results/<id>` | Özet kartları, not dağılımı, öğrenci tablosu (sıralanabilir), form olmayan dosyalar uyarısı, soru analizi |
| GET/POST | `/results/<id>/sheet/<n>` | Kâğıt detayı: renkli görsel, cevap düzenleme, doğrulama ayrıntıları |
| GET | `/results/<id>/export.{csv,xlsx,json}` | Dışa aktarma |
| GET | `/results/<id>/img/<ad>` | Sonuç görseli |
| GET | `/form/bos_form.pdf` | Yazdırılacak boş form |
| POST | `/api/validate` | Tek dosya (her sayfası) form mu? Ana sayfa bunu dosya seçildiği **anda** çağırır |
| POST | `/api/grade` | Programatik puanlama, JSON yanıt |

**Anında uyarı:** Kullanıcı dosyaları seçtiği anda her dosya `/api/validate`'e gönderilir (aynı anda en fazla 3 istek) ve listede yeşil **"form"** / kırmızı **"form değil"** etiketi ile nedeni gösterilir. Böylece yanlış görsel puanlamadan önce fark edilir. Puanlama sonrasında da sonuç sayfasının en üstünde puanlanmayan dosyalar kırmızı kutuda listelenir.

### 10.3 İş saklama (`webapp/jobs.py`)
Her puanlama işi `web_data/<32 hex id>/` altında saklanır: `job.json` (anahtar, ayarlar, her kâğıdın okunan cevapları, doğrulama ayrıntıları) ve `img/<n>.jpg`. **Puan ve istatistikler saklanmaz; her istekte okunan cevaplardan yeniden hesaplanır.** Bu tasarım, elle düzeltmeden sonra puan, istatistik ve Excel'in her zaman tutarlı olmasını garanti eder. `job.json` atomik olarak (geçici dosya + `replace`) yazılır. 24 saatten eski işler yeni iş oluşturulurken silinir.

### 10.4 Güvenlik önlemleri
- İş kimliği `uuid4().hex`, regex (`^[0-9a-f]{32}$`) ile doğrulanır → dizin geçişi (path traversal) engellenir.
- Görseller `send_from_directory` ile sunulur.
- Yükleme boyut sınırı (`MAX_CONTENT_LENGTH`, varsayılan 150 MB), PDF/ZIP için sayfa sınırı.
- Jinja2 otomatik HTML kaçışı (dosya adları ve mesajlar).
- Sayısal form alanları aralığa sıkıştırılır (`_float(..., lo, hi)`).
- Not: Kimlik doğrulama yoktur; uygulama yerel/okul ağı içinde kullanım için tasarlanmıştır. İnternete açılacaksa önüne parola korumalı bir ters vekil (reverse proxy) konmalıdır.

### 10.5 Ekran görüntüleri

| Ana sayfa: anında form denetimi | Sınıf sonuçları |
|---|---|
| ![](web_ana_sayfa.png) | ![](web_sonuclar.png) |

| Soru analizi | Kâğıt detayı ve elle düzeltme |
|---|---|
| ![](web_soru_analizi.png) | ![](web_kagit_detay.png) |

---

## 11. Test ve doğrulama

```bash
pytest          # 63 passed
```

> Not: Bu bölüm 23 Kasım 2026'daki v2.0 sürümünü anlatır. Sonradan eklenen Elif entegrasyonu, otomatik form tanıma ve telefon ekranı testleriyle güncel sayı **116 testtir, hepsi geçiyor** (13 Aralık 2026); dosya dosya dağılım README'nin "Test ve doğrulama" bölümünde.

| Dosya | Test | Kapsam |
|---|---|---|
| `test_pipeline.py` | 30 (orijinal, değiştirilmedi) | 24 yön/öğrenci kombinasyonu, soluk kalem + düşük çözünürlük, puanlama matematiği, iptal soru, geçersiz anahtar, boş görüntü, uçtan uca |
| `test_features.py` | 33 (yeni) | Gerçek formların kabulü; 5 farklı form olmayan türün reddi (gürültü, renkli sahne, yazılı belge, **sadece köşe işaretçili sahte form**, dama tahtası); küçük/karanlık görüntü; hasarlı form; `NotAFormError`; YOLO kancasının yalnızca form değilse çağrılması; YOLO son işleme + NMS; PDF bölme ve puanlama; ZIP + çok sayfalı TIFF; bozuk dosyalar; boş form PDF'inin okunabilirliği; 4 anahtar metin biçimi + 4 hatalı biçim; anahtar formundan okuma; boş sorulu anahtar formunun reddi; JSON anahtar; yarım işaretin "şüpheli" bulunması; mükerrer öğrenci no; istatistik + CSV + Excel; web uçtan uca akış (yükleme → sonuç → dışa aktarma → **elle düzeltme ile puanın 100'e çıkması**); `/api/validate`; hatalı anahtar, dizin geçişi denemesi, boş yükleme; web'de anahtar formundan puanlama |

Geliştirme sırasında testler gerçek bir hata da yakaladı: YOLO son işlemesinde çıktı tensörünün devrik olup olmadığına "satır sayısı < sütun sayısı" ile karar veriliyordu; aday sayısı 84'ten azken yanlış sonuç veriyordu. Karar, çıktı boyutunun `4 + sınıf sayısı` olmasına göre düzeltildi.

---

## 12. Performans

4 çekirdekli sanal makinede, 1300×1800 px sentetik fotoğrafla:

| İşlem | Süre |
|---|---|
| Form doğrulama (hizalama dahil) | ~60 ms |
| Tam işlem (doğrulama + okuma + puanlama + görsel) | ~90 ms / kâğıt |
| 30 kişilik sınıf | ~3 saniye |
| PDF sayfası rasterleştirme (200 dpi) | sayfa başına ek ~100 ms |

---

## 13. Kurulum ve çalıştırma

```bash
pip install -r requirements.txt     # opencv-python, numpy, pymupdf, flask, openpyxl, pytest
python main.py web                  # http://127.0.0.1:5000
python main.py web --host 0.0.0.0   # aynı ağdaki telefondan erişim
python main.py grade sinif.pdf --key anahtar.jpg --xlsx --penalty 0.25
python main.py validate foto.jpg
python main.py generate-form --pdf --out forms/bos_form.pdf
docker build -t optik-form . && docker run -p 5000:5000 optik-form
```

Ortam değişkenleri: `OMR_DATA_DIR` (iş klasörü), `OMR_MAX_UPLOAD_MB`, `OMR_SECRET_KEY`, `OMR_YOLO_MODEL`.

---

## 14. Sınırlar ve gelecek çalışmalar

**Bilinen sınırlar**
- Form düzeni sabittir (40 soru, 5 şık, 8 haneli numara). Farklı formlar için `layout.py` uyarlanmalıdır.
- Dört köşe işaretçisinden biri kapalıysa form okunamaz (açık mesajla bildirilir).
- Ölçümler sentetik fotoğraflarla yapılmıştır; gerçek kamera koşullarında (parlama, buruşuk kâğıt) eşiklerin birkaç gerçek örnekle doğrulanması gerekir.
- Web uygulamasında kullanıcı hesabı yoktur; işler 24 saat sonra silinir.
- Form üzerindeki yazılar ASCII'dir (OpenCV Hershey yazı tipi kısıtı).

**Gelecek çalışmalar**
1. **Kitapçık türü (A/B) desteği:** formda kitapçık balonu, her kitapçık için ayrı anahtar.
2. **Projeye özel YOLO / segmentasyon modeli:** sentetik veriyle otomatik etiketleme (Bölüm 5.5); 3 köşeden homografi kestirimi.
3. **Kalıcı veritabanı (SQLite):** sınav geçmişi, öğrenci bazında gelişim grafikleri.
4. **Adaptif eşik:** her kâğıt için doluluk oranlarının iki tepeli dağılımından (ör. Otsu) kişiye özel `mark_ratio`.
5. **Pillow ile Türkçe karakterli form** yazıları.
6. **Telefon kamerasından canlı yakalama:** tarayıcıda köşeler bulununca otomatik çekim.

---

## 15. Ek: değişen ve eklenen dosyalar

| Dosya | Durum | Açıklama |
|---|---|---|
| `omr/validator.py` | yeni | Form doğrulama (kalite, renklilik, geometri, 280 balon şablon testi) |
| `omr/detector.py` | yeni | İsteğe bağlı YOLO ONNX nesne tespiti (OpenCV DNN) |
| `omr/documents.py` | yeni | Görüntü/PDF/ZIP/TIFF → sayfalar |
| `omr/keysource.py` | yeni | Anahtar: JSON, metin, anahtar formu |
| `omr/batch.py` | yeni | Toplu işlem, uyarılar, mükerrer numara |
| `omr/analytics.py` | yeni | Sınıf istatistikleri, madde analizi, KR-20 |
| `omr/export.py` | yeni | CSV ve Excel |
| `omr/reader.py` | değişti | `uncertain`, `uncertain_id` alanları ve `is_uncertain` |
| `omr/grader.py` | değişti | `parse_key_text`, `key_from_read`, `key_to_dict` |
| `omr/pipeline.py` | değişti | Doğrulama adımı, `NotAFormError` (geriye uyumlu imza) |
| `omr/visualize.py` | değişti | Şüpheli sorular için mor çerçeve |
| `omr/formgen.py` | değişti | `blank_form_pdf` |
| `main.py` | değişti | `validate`, `web` komutları; PDF/ZIP, anahtar formu, `--xlsx`, `--penalty` |
| `webapp/` | yeni | Flask uygulaması, şablonlar, CSS, JS, iş saklama |
| `tests/test_features.py` | yeni | 33 test |
| `Dockerfile`, `.dockerignore`, `models/README.md` | yeni | Dağıtım ve model belgeleri |
| `requirements.txt`, `README.md`, `.gitignore`, `.vscode/launch.json` | değişti | Bağımlılıklar, belgeler, VS Code yapılandırmaları |

---

## 16. v2.0 sonrası geliştirmeler (Aralık 2026)

Bu bölüm, 23 Kasım'daki v2.0'dan sonra 11 Aralık 2026'da eklenen dört özelliği anlatır: Elif Uyanık'ın 20/30 soruluk okuyucusunun sisteme bağlanması ve buna dayanan otomatik form tanıma, telefon ekranı, QR kodlu sınav formları ve telefonda internetsiz okuma (Pyodide). İlgili commit'ler: `80a8c5b`, `a922769`, `39ce90c`, `0638c1b` (PR #3).

### 16.1 Elif'in 20/30 soruluk okuyucusuna köprü (`omr/elif_form.py`)

Sistem artık iki ayrı form tasarımını okur: bu projenin 40 soruluk, öğrenci numaralı formu (`omr/` paketi, Bölüm 2) ve Elif Uyanık'ın gerçek telefon fotoğrafları için geliştirdiği 20 ve 30 soruluk form (`elif-calisma/`: köşe bulma, çözünürlük normalizasyonu, ızgara hizalama, gri skor; 56 gerçek fotoğrafta F1 1,000).

- **Kod değiştirilmeden yükleme.** Elif'in klasöründeki `omr.py` ana `omr` paketiyle aynı adı taşır. Köprü, ana paketi `sys.modules` içinden geçici olarak ayırır, Elif'in `omr`, `corners` ve `bubbles` modüllerini kendi klasöründen içe aktarır, sonra ana paketi geri koyar. Bu işlem kilitle korunur ve bir kez yapılır.
- **Ortak sonuç biçimi.** Elif'in okuması ana sistemin `ReadResult` biçimine çevrilir: cevaplar 40 soruya `None` ile tamamlanır, çoklu işaret `*` olur, öğrenci numarası bu formda olmadığından `?` ile doldurulur. Böylece puanlama, elle düzeltme, CSV/Excel ve madde analizi iki formda da aynı koddan geçer.
- **Görselleştirme.** `draw_elif_overlay`, Elif formunun düzeltilmiş görüntüsüne ana sistemle aynı renk kurallarıyla çizer (kalın yeşil doğru, ince yeşil doğru cevap, kırmızı yanlış, turuncu çift işaret).
- **Form tipi seçimi.** Komut satırında `--form standart|elif20|elif30|elif|otomatik`, web arayüzünde "Form tipi" alanı. JSON anahtarda Elif'in `{"1": "A", ...}` biçimi de kabul edilir.

### 16.2 Otomatik form tanıma ve sahte form reddi (`omr/batch.py`, `omr/elif_form.py`)

Web arayüzünde varsayılan, telefon ekranında her zaman kullanılan `otomatik` modda her kâğıt için:

1. Önce 40 soruluk form doğrulayıcısı (Bölüm 5) çalışır. Form ise standart okuyucu kullanılır.
2. Değilse (ve görüntü karanlık/çok küçük gibi okunamaz durumda değilse) 20 soruluk, sonra 30 soruluk form denenir. Her denemede Elif'in köşe bulucusu, form şekli koruması (dikey/yatay oran) ve aşağıdaki şablon testi uygulanır.
3. Hiçbiri tutmazsa kâğıt **puanlanmaz**: "Bu fotoğraf uygun bir optik form değil." mesajı, standart doğrulayıcının açıklamasıyla birlikte verilir.

**Sorun:** Elif'in köşe bulucusu yalnızca dört koyu kare arar. Köşelerinde kare olan, ama balon düzeni olmayan rastgele bir sayfa da hizalanabiliyor ve anlamsız bir puan üretebiliyordu (Bölüm 3'teki 1 numaralı riskin 20/30 soruluk formdaki karşılığı).

**Çözüm: balon şablon skoru (`template_score`).** Hizalanmış ızgaradaki her balon için basılı halkanın, hemen dışındaki halkadan en az `RING_CONTRAST = 25` gri düzeyi koyu olması beklenir. Bu koşulu sağlayan balonların oranı şablon skorudur; skor `TEMPLATE_MIN = 0,70`'in altındaysa fotoğraf o forma ait sayılmaz. Hesap Elif'in `bubbles` modülündeki koyuluk haritası ve halka kontrastı fonksiyonlarıyla yapılır; Bölüm 5.2'deki 280 balonluk testin 20/30 soruluk formdaki karşılığıdır.

| Küme | Şablon skoru |
|---|---|
| Gerçek telefon fotoğrafları (59, README'deki ölçüm) | en düşük 0,89 |
| Yapay tuzak sayfalar (dört köşe karesi + rastgele daire/yazı) | en yüksek 0,33 |

Eşik iki kümenin arasından seçildi. Dürüst not: eşik aynı fotoğraflara bakılarak seçildiği için bu sonuç bağımsız bir sınav değildir.

**Boş formlar:** 40, 20 ve 30 soruluk formların A4 PDF'leri `/form/bos_form_40.pdf`, `/form/bos_form_20.pdf`, `/form/bos_form_30.pdf` adreslerinden indirilir. Testler, her PDF'in rasterleştirilip boş form olarak geri okunabildiğini denetler.

### 16.3 Telefon ekranı ve PWA (`/mobil`)

Sınıf içinde öğretmenin telefonla kullanması için ayrı, tek sütunlu bir ekran eklendi (`webapp/templates/mobile.html`, `webapp/static/mobile.js`, `mobile.css`).

- **Çalıştırma:** `python main.py web --host 0.0.0.0 --port 8000`. Telefon ve bilgisayar aynı Wi-Fi ağında olmalı; terminal telefonda açılacak adresi yazar. macOS'ta 5000 numaralı port AirPlay Alıcısı tarafından kullanıldığı için 8000 önerilir.
- **Giriş:** kamera ile çekim, galeriden seçim ya da PDF. Kamera düğmesi tarayıcının dosya seçicisini kullandığı için HTTPS gerekmez. PDF sayfaları telefonda pdf.js ile görüntüye çevrilir; çok sayfalı PDF'te her sayfa ayrı kâğıttır.
- **PWA:** web uygulaması bildirimi (`manifest.webmanifest`), ikonlar ve service worker (`sw.js`) ile ana ekrana eklenebilir. Service worker yalnızca uygulama kabuğunu (sayfa, stil, betik, ikon) önbelleğe alır, önce ağı dener; puanlama sonuçları ve görseller hiçbir zaman önbelleğe alınmaz.
- **Sesli sonuç:** tarayıcının konuşma sentezi (`SpeechSynthesisUtterance`, `tr-TR`) ile puan ve doğru/yanlış/boş sayıları okunur.
- **Toplu mod ve sınıf listesi:** birden çok dosya sırayla okunur. `/api/grade` isteğinde iş kimliği verilirse ve anahtar aynıysa yeni kâğıtlar aynı işe **eklenir**; böylece telefonla tek tek çekilen kâğıtlar bilgisayardaki sonuç sayfasında ve Excel'de tek sınıf olarak görünür.
- **Sınıf özeti ve soru analizi:** kâğıt sayısı, ortalama, medyan, en yüksek/en düşük, geçen sayısı, not dağılımı; en çok yanlış yapılan 5 soru, her birinde en çok seçilen yanlış şık ve sorunun bilinme yüzdesi.
- **Paylaşma:** Web Share API ile sonuç görseli, CSV ya da Excel telefonun paylaş menüsüne gönderilir. Sayfa http ile açıldıysa tarayıcı dosya paylaşımına izin vermez; o zaman WhatsApp/e-posta bağlantıları ve indirme düğmesi gösterilir. İsteğe bağlı `--https` seçeneği kendinden imzalı sertifikayla çalışır.
- Telefon ayarları (sınav adı, anahtar, ses, toplu mod) yalnızca telefonun tarayıcısında saklanır.

### 16.4 QR kodlu sınav formları (`omr/qrform.py`)

Öğretmen bir sınav tanımlar (ad, form tipi, cevap anahtarı, yanlış cezası). Sunucu sınava 8 karakterlik rastgele onaltılık bir kimlik verir (`secrets.token_hex(4)`) ve boş formun boş bir alanına QR kod basar (`/form/sinav/<kimlik>.pdf`). Kâğıt okunurken QR kod çözülür; anahtar, form tipi ve sınav adı kendiliğinden seçilir. Öğretmenin her kâğıtta anahtarı yeniden girmesi gerekmez.

- **QR içeriği:** `OFO1|<kimlik>|<form tipi>|<sınav adı>`. **Cevap anahtarı QR kodun içinde değildir.** QR öğrencinin kâğıdında durduğu için, anahtar içinde olsaydı sınav sırasında herhangi bir QR okuyucuyla cevaplar görülebilirdi. Anahtar öğretmenin bilgisayarında (`web_data/exams.json`, atomik yazma) ya da telefonunda saklanır.
- **Üretim ve çözme:** yalnızca OpenCV (`cv2.QRCodeEncoder`, `cv2.QRCodeDetector`); ek kütüphane yoktur. Telefon fotoğrafları büyük olduğu için çözme önce uzun kenarı 1600, sonra 2400 piksele küçültülmüş görüntüde, en son asıl boyutta denenir. Küçük görüntülerde modüller birkaç piksele düştüğü için görüntü 1,6 kat büyütülüp yeniden denenir.
- **Yerleşim:** QR her formda köşe işaretlerinden ve balonlardan uzak bir alana konur (40 soruluk formda PUAN kutusunun sağı, 20 soruluk formda öğrenci bilgisi kutusunun altı, 30 soruluk formda iki sütunun arası). Testler, QR'lı formların iki okuyucu tarafından da sorunsuz okunduğunu denetler.
- **Hata durumları:** anahtar girilmemiş ve QR yoksa ya da QR'daki sınav kayıtlı değilse kâğıt puanlanmaz ve neden söylenir. Kâğıdın QR kodu seçili sınavdan farklı bir sınava aitse uyarı verilir.
- Form yazıları için sınav adı ASCII'ye çevrilir (OpenCV yazı tipi Türkçe karakter çizemez: "Çağrı" → "Cagri").

### 16.5 Telefonda internetsiz okuma (Pyodide) ve statik kopya

**Amaç:** sınıfta bilgisayar ya da Wi-Fi olmadan, yalnızca telefonla okuma.

**Yaklaşım:** okuyucu JavaScript'e yeniden yazılmadı. Projenin Python kodu (`omr/` paketi ve Elif'in okuyucusu) telefonda **Pyodide** (WebAssembly üzerinde CPython) ile çalıştırılır. Böylece telefon ve bilgisayar aynı kodu kullanır, iki ayrı sürümün sonuçlarının ayrışma riski olmaz.

- `webapp/static/offline-worker.js`: arayüzü dondurmamak için bir Web Worker içinde Pyodide'ı, NumPy ve OpenCV paketlerini yükler, sunucunun `/offline/omr.zip` adresinden verdiği kod paketini sanal dosya sistemine açar.
- `omr/offline.py`: worker'ın çağırdığı giriş noktası. `grade_image` görüntüyü çözer, QR kodu okur, anahtar girilmemişse sınavı telefonda kayıtlı sınavlar arasında arar ve sunucudaki `process_page` fonksiyonunu `otomatik` modda çağırır; sonucu JSON olarak döndürür. `qr_form_png` telefonda tanımlanan sınav için QR'lı boş formu üretir.
- İlk açılışta yaklaşık 25 MB (Pyodide, NumPy, OpenCV) indirilir. Bu dosyalar jsDelivr CDN'den gelir; service worker bunları ayrı bir önbellekte saklar, sonraki açılışlarda internet gerekmez. PyMuPDF WebAssembly'de bulunmadığı için PDF sayfaları telefonda pdf.js ile görüntüye çevrilip Python'a görüntü olarak verilir.
- İnternetsiz modda Excel raporu ve anahtar formunu fotoğraftan okuma yoktur; CSV ve paylaşım vardır.

**Statik kopya:** `python main.py build-mobile --out site` (`webapp/static_build.py`) telefon ekranını sunucusuz bir klasör olarak üretir: `index.html`, statik dosyalar, kod paketi (`omr.zip`), üç boş form PDF'i ve GitHub Pages için `.nojekyll`. Adresler göreli yazıldığı için site bir alt klasörde de çalışır. Klasör bir https adresinde yayınlandığında ilk açılıştan sonra uygulama bilgisayar ve internet olmadan çalışır; QR'lı sınavlar telefonda saklanır.

### 16.6 Testler

| Dosya | Test | Kapsam |
|---|---|---|
| `test_elif_integration.py` | 8 | Gerçek fotoğrafların otomatik algılamayla okunması, ana `omr` paketinin gölgelenmemesi, yanlış form tipinin reddi, Elif'in JSON anahtar biçimi, web akışı, form için fazla uzun anahtarın reddi, Elif'in kendi 44 testinin ayrı süreçte çalıştırılması |
| `test_demo_auto.py` | 22 | Otomatik modda 40/20/30 soruluk formların kabulü; form olmayan görsellerin açık mesajla reddi; köşe kareli tuzak sayfaların reddi; şablon skorunun gerçek ve tuzak sayfaları ayırması; boş form PDF'lerinin geri okunması; çok sayfalı PDF ile `/api/grade`; `/api/validate` |
| `test_mobile_features.py` | 20 | QR içeriğinin gidiş-dönüşü ve **anahtarın QR'da bulunmaması**; QR'lı formların iki okuyucuyla okunması; simüle telefon fotoğrafından QR çözme; sınav kayıtları; anahtarın QR'dan gelmesi; anahtarsız/QR'sız ve bilinmeyen QR durumları; toplu modda aynı sınıf listesine ekleme; başka sınavın QR'ı uyarısı; internetsiz okuma sonucunun sunucu hattıyla aynı olması; kod paketinin kendi kendine yeterli olması; statik kopya üretimi; JavaScript sözdizimi |

Toplam 116 testin hepsi geçiyor (13 Aralık 2026).

Dürüst not: "internetsiz okuma sonucu sunucuyla aynı" testi `omr/offline.py`'yi normal Python'da (CPython) çalıştırıp sunucu hattıyla karşılaştırır; tarayıcıdaki Pyodide ortamı otomatik testle denenmez. Telefon ekranı, sesli sonuç, paylaşma ve internetsiz modun gerçek telefonlarda elle denenmesi gerekir.

### 16.7 Ek sınırlar

- İnternetsiz mod ilk açılışta internet ister (~25 MB, CDN'den); v2.0'daki "hiçbir CDN kullanılmaz" ilkesi bu mod için geçerli değildir. Normal web arayüzü ve sunuculu telefon ekranı CDN kullanmaz.
- 20/30 soruluk formlarda öğrenci numarası alanı yoktur; numara web arayüzündeki kâğıt sayfasından elle girilir.
- `TEMPLATE_MIN` eşiği aynı gerçek fotoğraflara bakılarak seçilmiştir.
- QR'lı sınav kayıtları bilgisayarda tek bir JSON dosyasında ve telefonun tarayıcısında tutulur; kullanıcı hesabı ve eşitleme yoktur.
- Telefonda dosya paylaşımı https ister; http'de yalnızca bağlantı ve indirme seçenekleri çalışır.
