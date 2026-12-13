# Optik Form Okuyucu - Rapor ve Sunum Notları (Merve Tatvan, Grup EM)

Bu dosya, Merve Tatvan'ın projede yaptığı her önemli işi baştan sona toplar. Rapor yazımında kaynak olarak kullanılması içindir; Elif Uyanık'ın kendi notlarının (`elif-calisma/docs/PROJE_NOTLARI.md`) eşidir.
Kaynak: GitHub deposu `MerveTatvan/optik-form-okuyucu`, git geçmişi ve depodaki belgeler (README.md, docs/TEKNIK_RAPOR.md, kod). Durum: 13 Aralık 2026, `main` ucu `5db1ef1`.
Depodaki yeri: `docs/PROJE_NOTLARI_MERVE.md` (README'nin sonundan bağlantı var).

> Not: Bu notlar git geçmişinden ve depodaki dosyalardan çıkarıldı. Git'e girmeyen işler (formların basılması, sınıf içi denemeler, toplantılar vb.) burada yok; varsa Merve elle eklemeli.

---

## 0. DEVAM EDERKEN İLK BAKILACAK YER

### Şu an neredeyiz
- `main` dalında iki sistem birlikte duruyor:
  1. **Merve'nin ana sistemi** (`omr/` paketi, `main.py`, `webapp/`): 40 soruluk öğrenci numaralı form, web arayüzü, telefon ekranı, PDF/ZIP girişi, form doğrulama, madde analizi.
  2. **Elif'in sistemi** (`elif-calisma/`): 20/30 soruluk form, 56 gerçek telefon fotoğrafı, F1 1,000. Merve bunu `omr/elif_form.py` köprüsüyle ana sisteme bağladı; web ve telefon ekranı iki formu da okuyor.
- Test sayısı: `pytest` **116 test** topluyor (13 Aralık'ta sayıldı). Bunların 86'sı (test_pipeline, test_features, test_mobile_features) temiz bir ortamda çalıştırıldı ve **86/86 geçti**. Kalan 30 test (test_elif_integration, test_demo_auto) gerçek fotoğrafları okuduğu için yavaş; bu kontrolde süre aşımı nedeniyle bitirilemedi, Merve'nin bilgisayarında `pytest` ile doğrulanmalı.
- README'de "71 testin 71'i geçer", docs/TEKNIK_RAPOR.md'de "63 test" yazıyor. İkisi de **eski**: güncellenmeli (bkz. bölüm 12).
- Açık PR yok: PR #2 (Elif'in eski çalışması) ve PR #3 (sınıf demosu + telefon) birleştirildi.

### Rapordan önce yapılacaklar
1. `pytest` tam çalıştır, gerçek sayıyı README ve TEKNIK_RAPOR'a yaz.
2. Elif ile tutarsızlıkları gider (bölüm 12): özellikle **YOLO** cümlesi ve **"web sitesi yok"** bilgisi.
3. Telefon ekranını ve QR'lı formu en az bir kez gerçek telefonla dene, ekran görüntüsü al (sunum için).
4. [TAMAMLANDI] Bu not `docs/PROJE_NOTLARI_MERVE.md` olarak depoya kondu, README'den bağlantı verildi.

---

## 1. Proje özeti ve rol dağılımı
- Konu (onaylı, 29 Eylül 2026): Telefonla çekilen cevap kâğıdı fotoğrafında formu hizalayıp işaretli şıkları tespit eden, cevap anahtarıyla karşılaştırarak puanlayan sistem. OpenCV ile perspektif düzeltme ve eşikleme, kontur analizi, isteğe bağlı Roboflow + YOLO.
- Ekip: Grup EM (Elif Uyanık, Merve Tatvan). Depo: `MerveTatvan/optik-form-okuyucu` (depo sahibi Merve).
- **Merve'nin payı (özet):** depoyu kurdu; ilk form üretici ve okuyucu betiklerini yazdı; 40 soruluk form için modüler okuma hattını (v1.0) geliştirdi; v2.0'da form doğrulama, çoklu dosya girişi, anahtar kaynakları, şüpheli işaret, madde analizi ve Flask web arayüzünü ekledi; Elif'in çalışmasını depoya ve web arayüzüne bağladı; telefon ekranı (PWA), otomatik form tanıma, QR'lı sınav formları ve internetsiz okuma (Pyodide) özelliklerini ekledi.
- **Elif'in payı (özet, onun notlarından):** 20/30 soruluk formun gerçek fotoğraf okuma yöntemi (köşe bulma, çözünürlük normalizasyonu, ızgara hizalama, gri skor), 56 fotoğraflık veri seti, değerlendirme (karışıklık matrisi, F1, leave-one-form-out), SVM/RF karşılaştırması.

## 2. Zaman çizelgesi (git geçmişi)
| Tarih | Commit | İş |
|---|---|---|
| 13 Ekim 2026 | `e4dc786` | Depo kuruldu (Initial commit, .gitignore, README) |
| 13 Ekim | `24875b4` | Optik form üretici (`src/generate_form.py`) |
| 13 Ekim | `13abe05` | Okuma ve cevap kontrolü (`read_answers.py`, `fill_answers.py`, boş/çoklu cevap test betikleri, `answer_key.json`, örnek PNG'ler) |
| 13 Ekim | `30d15d2` | 30 soruluk örnekler, köşe işareti bulma (`detect_markers.py`), perspektif düzeltme (`rectify_form.py`), uçtan uca `run_exam.py` (tkinter dosya seçme penceresi) |
| 29 Kasım | (Elif) | Elif bu tarihe kadar `elif-calisma` dalında Merve'nin Ekim betikleri üzerinde çalıştı |
| 12 Kasım | `ba52c26`, `292205e` | **v1.0**: `omr/` paketiyle yeniden yazılmış okuyucu (40 soru + öğrenci no), demo, 30 test |
| 12 Kasım | `9eb5db7`, `908f3db` | README ayrıntılı anlatımla yazıldı |
| 23 Kasım | `e2d4217` | **v2.0**: web arayüzü, form doğrulama, PDF/ZIP/TIFF, anahtar kaynakları, şüpheli işaret, madde analizi, Excel, Docker, docs/TEKNIK_RAPOR.md, 63 test |
| 11 Aralık | `0567540`, `e63b7b1`, PR #2 `55190ef` | Elif'in eski çalışması (29 Kasım hâli) `elif-calisma/` klasörüne alındı, README'ye katkısı yazıldı |
| 11 Aralık | `80a8c5b` | Elif'in güncel dalı (56 foto, 44 test) birleştirildi; 20/30 soruluk form web arayüzüne bağlandı; 71 test |
| 11 Aralık | `a922769` | Telefon kamerası ekranı (`/mobil`) ve PWA |
| 11 Aralık | `39ce90c` | Sınıf demosu: 40/20/30 otomatik tanıma, form olmayanı reddetme, mobilde PDF, 20/30 boş form PDF'leri |
| 11 Aralık | `0638c1b`, PR #3 `5db1ef1` | Sesli sonuç, toplu mod, sınıf listesi, soru analizi, paylaşma, QR'lı formlar, internetsiz okuma (Pyodide), statik kopya |

- `ba52c26` commit'inin yazar adı "optik" görünüyor (Merve'nin başka bilgisayardaki git kimliği olduğu varsayıldı; teyit et).
- v1.0 (`ba52c26`) yeni bir kök commit olarak başladı; Ekim geçmişi 11 Aralık'taki `0567540` birleştirmesiyle `main`'e yeniden bağlandı. Yani Ekim commit'leri de `main` geçmişinde görünüyor.
- 11 Aralık commit'lerinde `Co-Authored-By: Claude Opus 5.5` satırı var (yapay zekâ yardımı). Ders kuralı gerektiriyorsa raporda belirtilmeli (Elif'in commit'lerinde de benzer satır var).

## 3. Aşama 1 (Ekim): İlk prototip (`src/`, şu an `elif-calisma/src/` altında)
- `generate_form.py`: 20 soruluk boş form, dört köşede siyah kare işaret, 5 şıklı daireler.
- `fill_answers.py`: forma bilgisayarda işaret koyan yardımcı (sentetik dolu form).
- `read_answers.py`: sabit koordinatlardan daireleri okuma; gri tonlama + sabit eşik (160, THRESH_BINARY_INV); işaret eşiği `MARK_THRESHOLD = 0,15`; anahtarla karşılaştırma.
- `test_blank_answer.py`, `test_multiple_answers.py`: boş ve çoklu işaret senaryo betikleri (birim test değil, bağımsız betik).
- `create_omr_samples.py`: 30 soruluk örnek formlar ve `omr_answer_key_30q.json` (anahtar: ACBED x 6).
- `detect_markers.py`: sabit eşik (80) + `findContours` ile köşe karesi adayları; `dark_regions.png`, `form_inspection.png` hata ayıklama görselleri.
- `rectify_form.py`: dört köşe karesinden `getPerspectiveTransform` + `warpPerspective` ile düzeltme.
- `run_exam.py`: tkinter dosya seçme penceresi ile resim + anahtar seçip uçtan uca okuma ve puanlama (`detected_answers.json`, `annotated_results.png`).
- Önemi: Elif'in çalışması bu betiklerin üstüne kuruldu. Elif'in notlarındaki "eski, sabit 0,15 eşik" yöntemi (F1 0,530) büyük olasılıkla bu ilk okuyucunun eşiğidir; raporda bunu "ilk sürüm → geliştirilmiş sürüm" hikâyesi olarak anlatmak mümkün (Elif'le teyit et).

## 4. Aşama 2 (12 Kasım): v1.0, `omr/` paketi (görüntü işleme hattı, sunumun ana kısmı)
Kod: `omr/layout.py`, `formgen.py`, `io.py`, `align.py`, `reader.py`, `grader.py`, `visualize.py`, `pipeline.py`; komut satırı `main.py` (`generate-form`, `grade`, `demo`).

### 4.1 Form tasarımı (`layout.py`, tek doğruluk kaynağı)
- A4 oranında 1000 x 1414 piksellik kanonik tuval. Üretici ve okuyucu aynı sabitleri kullanır.
- Köşe işaretleri: 40x40 px siyah kare, merkezler (50,50) (950,50) (950,1364) (50,1364).
- Yön çubuğu: 70x16 px, merkez (135,50), yalnızca sol üstte (asimetri, dönme belirsizliğini çözer).
- 40 soru x 5 şık, 2 sütun x 20 satır, balon yarıçapı 12 px; sütun x0 170 / 630, şık adımı 50, ilk satır y=680, satır adımı 33.
- Öğrenci no: 8 hane x 10 rakam; x0 130, hane adımı 46, y0 260, rakam adımı 34.
- Form yazıları ASCII (OpenCV yazı tipi Türkçe karakter çizmiyor).

### 4.2 Adımlar
1. **Yükleme (`io.py`):** `np.fromfile` + `cv2.imdecode` (Windows'ta Türkçe karakterli yollarda `cv2.imread` sessizce başarısız oluyor). Uzun kenar 1800 px'e `INTER_AREA` ile küçültülür.
2. **Köşe maskesi (`align.py`):** morfolojik kapama ile arka plan ışığı kestirimi (çekirdek görüntünün %6'sı, en az 31 px) → `cv2.divide` ile düz alan düzeltmesi → Otsu eşikleme → 3x3 açma.
3. **Kontur analizi ve kare seçimi:** `findContours` sonrası dört filtre: alan (görüntünün %0,015-%1'i), en/boy ≥ 0,65 (yön çubuğu elenir), extent ≥ 0,85 (dolu daire ≈ 0,785, yani işaretli balonlar köşe sanılmaz), solidity ≥ 0,90. Ağırlık merkezi momentlerden.
4. **Köşe sıralama:** s = x+y, d = y−x (sol üst argmin s, sağ üst argmin d, sağ alt argmax s, sol alt argmax d). Dörtgen görüntünün %8'inden küçükse `AlignmentError`.
5. **Perspektif düzeltme:** `getPerspectiveTransform` + `warpPerspective` ile 1000x1414'e.
6. **Yön çözme:** köşe sırası `np.roll` ile 4 kez kaydırılır (0/90/180/270°), yön çubuğu bölgesinin koyuluğu `255 − ortalama`; en yüksek skor seçilir, < 100 ise hata.
7. **Işık normalizasyonu (`reader.py`):** 41x41 elips kapama + Gauss σ=8 + bölme (balon çapı 24 < 41).
8. **Balon doluluğu:** yarıçapı 8 px iç disk (basılı çember dışarıda kalır); koyu piksel `norm < 190`; doluluk oranı = koyu piksel / disk pikseli. Ortalama gri yerine oran: soluk kalemde daha ayırt edici, tek lekenin etkisi sınırlı.
9. **Karar:** oran ≥ 0,40 işaretli. 0 işaret boş, 1 harf, ≥2 çift (`*`, geçersiz). Öğrenci no hanesinde tek işaret dışı her durum `?`.
10. **Puanlama (`grader.py`):** puan = max(0, D·p − Y·p·c); p varsayılan 100/n; c yanlış cezası (0,25 = 4 yanlış 1 doğru); boş ve çift ceza almaz; anahtarda `X` = iptal soru, herkese doğru.
11. **Görselleştirme:** kalın yeşil doğru, kırmızı yanlış, ince yeşil doğru cevabın yeri, turuncu çift işaret; PUAN kutusu.
12. **Çıktı:** `sonuclar.csv` (`utf-8-sig`, `;` ayraç, Excel Türkçe karakterleri doğru açar), renkli görsel, `--debug` ile ara adım görselleri. Okunamayan kâğıt toplu işlemi durdurmaz (`HATA: ...`).
13. **Sentetik veri (`formgen.py`):** `fill_form` (kayma, boyut, ton), `simulate_photo` (perspektif ±45 px, ±6° dönme, masa dokusu, ışık gradyanı ±%20, Gauss gürültüsü σ=5, bulanıklık σ=1, 90° dönmeler), `random_answers`. Gerçek cevap bilindiği için okuma birebir ölçülebiliyor.

### 4.3 v1.0 sonuçları (sentetik)
- 30 test: 6 öğrenci x 4 yön birebir doğru (24), soluk kalem + düşük çözünürlük, puanlama matematiği, iptal soru, geçersiz anahtar, boş görüntü, uçtan uca.
- Zor koşullarda 8'er rastgele form: normal, soluk kalem (gri 110-150), çok soluk (140-170), JPEG kalite 40, 520x720 px: hepsinde 8/8 tam doğru.
- Dürüst not (README'de de var): bu ölçümler **simüle** fotoğraflarla; gerçek kamera koşulları farklı olabilir.

## 5. Aşama 3 (23 Kasım): v2.0
Ayrıntılı rapor: `docs/TEKNIK_RAPOR.md` (529 satır, rapora doğrudan kaynak olabilir).

### 5.1 Optik form olmayan görüntü tespiti (`omr/validator.py`)
- Sorun: v1.0'da köşelerinde kare benzeri şekil olan herhangi bir belge hizalamayı geçip anlamsız ama geçerli görünen bir puan üretebilirdi (sessiz yanlış not).
- Kontroller: çözünürlük (< 300 px okunamaz), parlaklık (< 25 okunamaz), netlik (Laplace varyansı < 30 uyarı "bulanık"), renklilik (Hasler-Süsstrunk ≥ 45 uyarı), geometri (4 köşe + yön çubuğu), **280 balonluk şablon testi**.
- Şablon testi: her balon merkezinde r = 11, 12, 13 halkalarında 32 açıda `cv2.remap` ile bilineer örnekleme; çember = minimum; dış = r=17 halkası; dış − çember > 25 ise balon var. Oran ≥ 0,70 form, 0,35-0,70 şüpheli, < 0,35 form değil. İşaretli balonlarda da çember koyu olduğu için öğrenci işaretlerinden etkilenmez.
- Sonuç (sentetik): 60 gerçek form 60/60 kabul; 60 form olmayan (gürültü, renkli sahne, yazılı belge, köşe kareli sahte form, dama tahtası, farklı düzende başka form) 60/60 reddedildi; ~60 ms/görüntü.

### 5.2 İsteğe bağlı YOLO (`omr/detector.py`), DİKKAT: raporda doğru anlatılmalı
- Ne yapıyor: görüntü form **değilse**, kullanıcıya "görselde ne var" bilgisi verir ("insan, cep telefonu"). Hazır COCO modeli (yolov8n.onnx), OpenCV DNN ile çalışır; PyTorch/ultralytics gerekmez. Letterbox 640x640, güven ≥ 0,35, NMS IoU 0,45.
- Ne yapmıyor: şık/balon tespiti yapmıyor; form doğrulama kararını vermiyor (karar kural tabanlı şablon testinde).
- Model dosyası depoda **yok** (`models/README.md` hazırlama adımlarını anlatıyor); yoksa adım atlanır. Son işleme birim testle doğrulandı ama gerçek modelle uçtan uca **denenmedi**.
- Neden YOLO tek başına yetmez: COCO'da "optik form" sınıfı yok; özel model etiketli veri ve GPU ister; formun geometrisi zaten biliniyor.
- Test sırasında yakalanan gerçek hata: YOLO çıktısının devrik olup olmadığına "satır < sütun" ile karar veriliyordu, aday sayısı 84'ten azken yanlıştı; `4 + sınıf sayısı` boyutuna göre düzeltildi.

### 5.3 Diğer v2.0 özellikleri
- **Çok biçimli giriş (`documents.py`):** JPG/PNG/BMP/WEBP, çok sayfalı TIFF (`imdecodemulti`), PDF (PyMuPDF, 200 dpi), ZIP (`__MACOSX` ve gizli dosyalar atlanır). En fazla 500 sayfa, web yüklemesi 150 MB. Boş form A4 PDF olarak da üretilir.
- **Cevap anahtarı kaynakları (`keysource.py`, `grader.py`):** serbest metin (`ABCDE…`, `1-A 2-B 3) C`), JSON, **doldurulmuş anahtar formunun fotoğrafı/PDF'i** (arada boş ya da çift işaretli soru varsa anahtar reddedilir).
- **Şüpheli işaret:** doluluk 0,25-0,55 arası (eşik 0,40 ± 0,15) ise soru "şüpheli"; görselde mor çerçeve, web'de elle düzeltme. Karar kuralı değişmedi (geriye uyumlu).
- **Uyarılar (`batch.py`):** okunamayan/şüpheli öğrenci no hanesi, aynı öğrenci numarası birden çok kâğıtta, bulanık/çok renkli görüntü.
- **Madde analizi (`analytics.py`, Klasik Test Kuramı):** ortalama, medyan, std. sapma, geçen sayısı, not dağılımı; madde güçlüğü pⱼ; ayırt edicilik (üst %27 − alt %27, Ebel ölçütü); çeldirici analizi; KR-20 güvenirlik.
- **Dışa aktarma (`export.py`):** CSV, Excel (3 sayfa: Sonuçlar, Soru Analizi, Özet), JSON.
- **Web arayüzü (`webapp/`, Flask 3):** anahtar (3 sekme) + sürükle-bırak yükleme; dosya seçildiği anda `/api/validate` ile yeşil "form" / kırmızı "form değil" etiketi; sonuç sayfası (özet, dağılım, sıralanabilir tablo, soru analizi); kâğıt sayfasında elle düzeltme; `/api/grade` JSON API. CDN yok, internetsiz çalışır, görüntüler dış servise gitmez.
- **İş saklama (`webapp/jobs.py`):** `web_data/<id>/job.json` yalnızca okunan cevapları saklar; puan ve istatistik her istekte yeniden hesaplanır (elle düzeltmeden sonra tutarlılık). Atomik yazma; 24 saatten eski işler silinir.
- **Güvenlik:** iş kimliği `uuid4().hex` + regex (dizin geçişi engeli), `send_from_directory`, yükleme sınırı, Jinja2 otomatik kaçış. Kimlik doğrulama yok (yerel/okul ağı için tasarlandı).
- **Dağıtım:** Dockerfile (gunicorn, 2 işçi).
- Performans (sentetik, 1300x1800 px): doğrulama ~60 ms, tam işlem ~90 ms/kâğıt, 30 kişilik sınıf ~3 sn, PDF sayfası +~100 ms.
- Testler: 30 eski + 33 yeni = 63.

## 6. Aşama 4 (11 Aralık): Elif'in çalışmasının depoya ve sisteme bağlanması
- PR #2: Elif'in 29 Kasım hâli (`3338915`) commit geçmişiyle birlikte `elif-calisma/` klasörüne alındı; README "Katkıda bulunanlar" bölümüne Elif'in katkısı yazıldı.
- `80a8c5b`: Elif'in güncel `elif-calisma` dalı (56 foto, değerlendirme, 44 test) birleştirildi. Çakışma çözümü: Elif'in tüm projesi `elif-calisma/` klasöründe; kökteki README, .gitignore, requirements ve tests/ ana sistemin hâli olarak kaldı. Elif'in dosyaları değiştirilmedi (bir istisna aşağıda).
- **Köprü `omr/elif_form.py`:** Elif'in kodunu değiştirmeden yükler ve sonucu ana sistemin `ReadResult` biçimine çevirir. Elif'in `omr.py`'si ana `omr` paketiyle aynı adı taşıdığı için onun modülleri geçici, ayrı bir içe aktarma ortamında yüklenir (kilitle korunur). Böylece puanlama, elle düzeltme, CSV/Excel ve madde analizi iki form tipinde aynı akıştan geçer.
- **Form tipi seçimi:** `main.py grade --form standart|elif20|elif30|elif|otomatik`; web'de "Form tipi" alanı.
- JSON anahtarda Elif'in `{"1": "A", ...}` biçimi de kabul edilir.
- Elif'in dosyasına tek dokunuş: `elif-calisma/src/run_exam.py` içinde tkinter yalnızca dosya penceresi gerektiğinde yükleniyor (ekransız sunucu/Docker'da içe aktarma hatası vardı). Elif'e haber verilmeli.
- `tests/test_elif_integration.py`: gerçek fotoğraf okuma, web akışı, yanlış form reddi ve Elif'in kendi 44 testini ayrı süreçte çalıştırma. O tarihte toplam 71/71.
- requirements.txt'ye Elif'in betikleri için matplotlib ve scikit-learn eklendi.

## 7. Aşama 5 (11 Aralık): Sınıf demosu ve telefon ekranı

### 7.1 Otomatik form tanıma ve sahte form reddi (`39ce90c`)
- `--form otomatik` (web'de varsayılan, telefonda her zaman): önce 40 soruluk form, tutmazsa 20/30 soruluk form denenir; ikisine de uymazsa "Bu fotoğraf uygun bir optik form değil".
- Sorun: Elif'in köşe bulucusu yalnızca dört kare aradığı için köşelerinde kare olan rastgele bir sayfayı da form sanabiliyordu.
- Çözüm: `elif_form.template_score`: hizalanan ızgarada basılı balon halkalarının en az %70'i bulunmalı (`TEMPLATE_MIN = 0,70`, `RING_CONTRAST = 25`). README'ye göre 59 gerçek fotoğrafta en düşük oran %89, yapay tuzak sayfalarda en yüksek %33. Bu, Elif'in notlarında "gelecek çalışma" olarak geçen "sessiz yanlış dörtgen için doğrulama kontrolü" eksiğini kısmen kapatıyor (raporda birlikte anlatılabilir; eşik bu veriden seçildiği için sınır olarak yazılmalı).
- Boş formlar A4 PDF: `/form/bos_form_40.pdf`, `/form/bos_form_20.pdf`, `/form/bos_form_30.pdf`.
- Test: `tests/test_demo_auto.py`.

### 7.2 Telefon ekranı (`/mobil`) ve PWA (`a922769`, `0638c1b`)
- Çalıştırma: `python main.py web --host 0.0.0.0 --port 8000` (macOS'ta 5000 portu AirPlay'de olduğu için 8000). Telefon ve bilgisayar aynı Wi-Fi'de; kamera düğmesi dosya seçiciyi açtığı için HTTPS gerekmez. İsteğe bağlı `--https` (kendinden imzalı sertifika).
- PWA: manifest, ikonlar, service worker (`sw.js`), ana ekrana eklenebilir.
- Özellikler: fotoğraf çek / galeriden seç / PDF yükle (her sayfa ayrı kâğıt); **sesli sonuç** (tarayıcı konuşma sentezi, Türkçe); **toplu mod** ve sunucuda tek sınıf listesi; **sınıf özeti** (ortalama, medyan, en yüksek/düşük, geçen, dağılım grafiği); **soru analizi** (en çok yanlış yapılan 5 soru, en çok seçilen yanlış şık); **paylaşma** (Web Share; http'de WhatsApp/e-posta bağlantısı + indirme).
- **QR'lı sınav formları (`omr/qrform.py`):** öğretmen sınavı tanımlar, boş forma QR basılır (`/form/sinav/<kimlik>.pdf`); okurken QR çözülür, anahtar/form tipi/sınav adı kendiliğinden seçilir. QR'da **cevap anahtarı yok** (öğrenci okutup cevapları göremesin), yalnızca `OFO1|kimlik|form tipi|ad`; anahtar `web_data/exams.json` ve telefonda. Yalnızca OpenCV (`QRCodeEncoder`/`QRCodeDetector`).
- **İnternetsiz okuma (`omr/offline.py`, `offline-worker.js`):** projenin Python kodu telefonda Pyodide (WebAssembly) ile Web Worker içinde çalışır; bilgisayardakiyle aynı kod, sonuçlar birebir aynı. İlk açılışta ~25 MB indirme. PDF sayfaları telefonda pdf.js ile görüntüye çevrilir (PyMuPDF WebAssembly'de yok). Excel internetsiz modda yok.
- **Statik kopya:** `python main.py build-mobile --out site` (`webapp/static_build.py`); https'te (ör. GitHub Pages) yayınlanınca bilgisayarsız çalışır. Statik kopyada anahtar formunu fotoğraftan okuma ve Excel yok.
- Test: `tests/test_mobile_features.py`.

## 8. Test ve doğrulama

| Dosya | Test fonksiyonu | Kapsam |
|---|---|---|
| `tests/test_pipeline.py` | 7 (parametreyle 30 durum) | v1.0: 6 öğrenci x 4 yön, soluk kalem, puanlama, iptal, geçersiz anahtar, boş görüntü, uçtan uca |
| `tests/test_features.py` | 26 | v2.0: form olmayan 5 tür, PDF/ZIP/TIFF, anahtar biçimleri, anahtar formu, şüpheli işaret, mükerrer no, istatistik/Excel, web uçtan uca + elle düzeltme, dizin geçişi; /mobil |
| `tests/test_elif_integration.py` | 7 | Elif'in okuyucusu ana sistemde + onun 44 testi |
| `tests/test_demo_auto.py` | 10 | 40/20/30 otomatik tanıma, tuzak sayfa reddi, PDF'ler |
| `tests/test_mobile_features.py` | 15 | sesli/toplu/QR/internetsiz/statik kopya arka uç akışları |
| **Toplam** | **116 test toplanıyor** | 13 Aralık: 86'sı burada çalıştırıldı, 86/86 geçti; kalan 30 yavaş, Merve'nin bilgisayarında doğrulanmalı |

- Değerlendirme birimi: Merve'nin tarafında doğruluk **sentetik** veriyle ölçüldü (gerçek cevap bilinen sahte fotoğraflar). Gerçek fotoğraflar ve ML metrikleri (karışıklık matrisi, P/R/F1, CV, SVM/RF) Elif'in çalışmasından geliyor (56 foto, F1 1,000). Raporda bu ayrım açık yazılmalı.

## 9. Karşılaşılan sorunlar ve çözümler (sunumda "zorluklar" slaytı)
| Sorun | Neden | Çözüm |
|---|---|---|
| Türkçe karakterli yolda görüntü okunamıyor | `cv2.imread` Windows'ta Unicode yol desteklemiyor | `np.fromfile` + `imdecode`, `imencode` + `tofile` |
| Soluk kalem işaretleri kaçıyor | İlk koyu eşik 165 düşüktü | 190'a çıkarıldı; normal ve soluk kalemde 8/8 |
| `grade samples` boş formu da kâğıt sanıyordu | Boş form `samples/` içindeydi | `forms/` klasörüne taşındı |
| İşaretli balon köşe sanılabiliyor | İkisi de koyu ve dolu | extent ≥ 0,85 (daire ≈ 0,785) |
| Yan/baş aşağı çekimde saçma çıktı | Dört köşe kare birbirine benzer | Asimetrik yön çubuğu + 4 dönüşü deneme |
| Düşük çözünürlük testi hatalıydı | Test kurgusunda form tuvalden büyük kalıp kırpılmıştı | Test düzeltildi (kod hatası değil) |
| macOS Documents'ta venv kurulamadı | Terminal'in Documents erişimi kısıtlı | Proje `~/projeler` gibi bir klasöre alındı |
| Form olmayan görüntüye geçerli puan riski | Hizalama yalnızca 4 kare + yön çubuğuna bakıyordu | 280 balonluk şablon testi |
| YOLO son işlemesinde devrik karar hatası | "satır < sütun" varsayımı | `4 + sınıf sayısı` boyutuna göre karar |
| Elif'in modülü ile ad çakışması (`omr`) | İki ayrı `omr` modülü | Ayrı içe aktarma ortamında yükleyen köprü |
| Ekransız sunucuda tkinter hatası | `run_exam.py` tkinter'ı en başta içe aktarıyordu | Yalnızca gerektiğinde yükleme |
| Köşelerinde kare olan rastgele sayfa 20/30 form sanılıyordu | Köşe bulucu yalnızca kare arıyor | `template_score` ≥ %70 şartı |
| macOS'ta 5000 portu dolu | AirPlay Alıcısı | Port 8000 önerildi |

## 10. Sınırlar (raporda açıkça yazılacak)
- 40 soruluk sistemin tüm ölçümleri **sentetik** fotoğraflarla; gerçek telefonda (parlama, buruşuk kâğıt, parmak gölgesi) ayrıca denenmeli. Doğrulayıcı eşikleri (`FORM_MIN`, `RING_CONTRAST`) gerçek örneklerle kontrol edilmeli.
- Köşe işaretlerinden biri kapanırsa form okunamaz (açık mesajla).
- Çift işaret geçersiz; silinmiş işaret toleransı yok.
- Form düzeni sabit (40 soru, 5 şık, 8 hane); başka form için `layout.py`.
- YOLO model dosyası depoda yok, uçtan uca denenmedi; YOLO yalnızca "form değilse ne var" için.
- Web'de kullanıcı hesabı yok; işler 24 saat sonra silinir.
- 20/30 soruluk formda öğrenci numarası alanı yok (web'de elle girilir).
- `TEMPLATE_MIN = 0,70` eşiği aynı gerçek fotoğraflara bakılarak seçildi.
- İnternetsiz modda ilk açılışta ~25 MB indirme; Excel yok.

## 11. Gizlilik ve etik
- Görüntüler hiçbir dış servise gönderilmiyor; web arayüzü CDN kullanmıyor.
- QR kodda cevap anahtarı bulunmuyor (sınav güvenliği).
- Depo herkese açık: öğrenci numaraları ve kişisel bilgiler depoda olmamalı. Demo öğrenci numaraları (20240101 vb.) sentetik.
- Elif'in GPS temizliği ve fotoğraf kaynakları onun notlarında (bölüm 10).

## 12. Elif'in notlarıyla tutarlılık (rapordan önce mutlaka düzelt)
| Konu | Elif'in notunda | Depodaki gerçek durum | Öneri |
|---|---|---|---|
| Depo adı | `optik-form-okuma` | `MerveTatvan/optik-form-okuyucu` | Raporda gerçek adı kullan |
| `main` dalı | 4 commit, uç `30d15d2` (13 Ekim) | Uç `5db1ef1` (11 Aralık); v1.0/v2.0 ve tüm entegrasyon `main`'de | Elif'in Görev 11 bilgisi eski yerel `main`'e dayanıyor |
| Web sitesi | "main'de web sitesi/arayüz YOK" | Flask web arayüzü (23 Kasım) + telefon ekranı/PWA (11 Aralık) var | Raporda web arayüzü Merve'nin katkısı olarak yazılmalı |
| YOLO | "Roboflow + YOLO kullanılmadı" | Şık tespiti için YOLO yok (doğru); ama form olmayan görselin içeriğini söyleyen **isteğe bağlı** YOLO ONNX kancası var, model dosyası yok, uçtan uca denenmedi | Ortak cümle aşağıda |
| Test sayısı | 44 (Elif) | 116 toplanıyor (Elif'in 44'ü ayrı süreçte bunun içinden çalışıyor) | README/TEKNIK_RAPOR güncellensin |
| Sessiz yanlış dörtgen | Doğrulama kontrolü yok, gelecek çalışma | Ana sistem üzerinden `template_score` ile kısmen eklendi | Ortak anlatılabilir |
| `elif-calisma/src/run_exam.py` | Değişmedi | tkinter içe aktarması geciktirildi | Elif'e haber ver |

Önerilen ortak YOLO cümlesi: "Şık tespiti için Roboflow + YOLO kullanılmamıştır; klasik görüntü işleme yöntemi gerçek fotoğraflarda F1 1,000 verdiği için bunun yerine SVM ve Random Forest ile karşılaştırma yapılmıştır. Web arayüzünde, yüklenen görüntü optik form değilse görselde ne bulunduğunu kullanıcıya söylemek için isteğe bağlı, hazır (COCO) bir YOLO modeli kancası bulunur; form olup olmama kararı modelsiz şablon testiyle verilir. Model dosyası depoya eklenmemiş ve bu kanca uçtan uca denenmemiştir."

## 13. Rapor/sunum için hazır cümleler
- Katkı: "Merve Tatvan depoyu kurmuş, ilk form üretici ve okuyucuyu, 40 soruluk form için modüler okuma hattını, form doğrulayıcıyı, çok biçimli girişi, madde analizini, Flask web arayüzünü ve telefon ekranını geliştirmiş; Elif Uyanık'ın 20/30 soruluk gerçek fotoğraf okuyucusunu ana sisteme bağlamıştır."
- Veri: "40 soruluk sistem, gerçek cevabı bilinen ve perspektif, dönme, ışık gradyanı, gürültü ve bulanıklık eklenmiş sentetik fotoğraflarla test edilmiştir. Gerçek telefon fotoğraflarıyla değerlendirme 20/30 soruluk formda yapılmıştır (56 fotoğraf, Elif Uyanık)."
- Tasarım gerekçesi: "Form geometrisi bilindiği için form doğrulama, eğitim verisi gerektiren bir model yerine 280 balonun basılı halkalarını arayan açıklanabilir bir şablon testiyle yapılmıştır."
- Yapay zekâ yardımı (ders kuralı gerektiriyorsa): commit'lerde `Co-Authored-By: Claude` satırları var; raporda belirtilmeli.

## 14. Teknik sabitler (kodda)
- Boyut: kanonik 1000x1414; yükleme uzun kenar 1800 px (`INTER_AREA`). Not: Elif'in sistemi 1600 kullanıyor (ayrı sistem).
- Köşe: kapama çekirdeği max(31, %6); alan %0,015-%1; en/boy ≥ 0,65; extent ≥ 0,85; solidity ≥ 0,90; dörtgen ≥ %8; yön skoru ≥ 100.
- Okuma: elips 41x41, Gauss σ=8, iç disk r=8, `dark_level` 190, `mark_ratio` 0,40, `uncertain_margin` 0,15.
- Doğrulayıcı: min boyut 300 px, parlaklık 25, Laplace 30, renklilik 45, halka r 11-13 / 17, kontrast 25, form ≥ 0,70, şüpheli 0,35-0,70.
- Elif formu köprüsü: `TEMPLATE_MIN` 0,70, `RING_CONTRAST` 25.
- YOLO: 640x640 letterbox, güven 0,35, NMS IoU 0,45.
- Web: yükleme 150 MB (`OMR_MAX_UPLOAD_MB`), 500 sayfa, işler 24 saat; ortam değişkenleri `OMR_DATA_DIR`, `OMR_SECRET_KEY`, `OMR_YOLO_MODEL`.
- requirements.txt: opencv-python≥4.8, numpy≥1.24, pymupdf≥1.24, flask≥3.0, openpyxl≥3.1, pytest≥7.0, matplotlib≥3.8, scikit-learn≥1.4. README "Python 3.9 veya üzeri" diyor; Elif 3.12.0 kullanıyor.
- Komutlar: `generate-form`, `grade`, `validate`, `demo`, `web`, `build-mobile`.

## 15. Açık işler
- [ ] `pytest` tam çalıştır; README (71) ve TEKNIK_RAPOR (63) test sayılarını güncelle.
- [ ] TEKNIK_RAPOR.md'ye v2.0 sonrası (Elif entegrasyonu, otomatik tanıma, telefon, QR, Pyodide) bir bölüm ekle ya da raporda ayrıca anlat.
- [ ] Elif ile: YOLO cümlesi, "web sitesi yok" bilgisi, depo adı, `run_exam.py` tkinter değişikliği, `template_score`.
- [ ] Telefon ekranı + QR'lı form + internetsiz modu gerçek telefonla dene; ekran görüntüleri al.
- [ ] İsteğe bağlı: 40 soruluk formu birkaç gerçek telefon fotoğrafıyla dene (şu an yalnızca sentetik); sonuçları sınır olarak ya da ek bulgu olarak yaz.
- [ ] `ba52c26` yazar kimliğini ("optik") teyit et.
- [x] Bu not `docs/PROJE_NOTLARI_MERVE.md` olarak depoya kondu; README'deki "Katkıda bulunanlar" bölümüne Merve eklendi ve iki proje notuna bağlantı verildi.
- [ ] Sunum: v1.0 hattı (maske → kontur filtreleri → homografi → yön çubuğu → ışık normalizasyonu → doluluk), form doğrulama (şablon testi), web/telefon demosu, madde analizi ekranı, zorluklar tablosu, sınırlar.
