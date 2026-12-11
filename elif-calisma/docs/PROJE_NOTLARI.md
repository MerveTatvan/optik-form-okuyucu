# Optik Form Okuma - Rapor ve Sunum Notları (Grup EM)

Bu dosya, çalışma sırasında biriken ve rapora/sunuma girecek her önemli noktayı toplar.
Son güncelleme: 10 Aralık 2026, 23:45 (Görev 5-11 ve 13 bitti; 3 yerel commit yapıldı, push YAPILMADI; depo herkese açık; konu metni uyumu ve YOLO kararı bölüm 12'de; sırada temiz klon testi, Merve'ye haber, push/PR ve sunum var).
Bu dosyayı repoda `docs/PROJE_NOTLARI.md` olarak sakla.

---

## 0. DEVAM EDERKEN İLK BAKILACAK YER

### Şu an neredeyiz
- Kod tamam ve çalışıyor: 56 fotoğrafın hepsinde köşe bulunuyor, F1 = 1,000 (1360/1360 soru), **44 test geçiyor** (39 + 5 yeni).
- Görev 5 (requirements.txt + README.md) bitti.
- **Görev 6 bitti (8 Aralık):** `run_exam.py --method gri` ile gri/ızgara yöntemi komut satırından çalışıyor (bkz. bölüm 9). Varsayılan `sabit` kaldı.
- Henüz commit/push yapılmadı.

### Dönünce yapılacaklar (sırayla)
1. **[TAMAMLANDI 8 Aralık, bkz. bölüm 9] Görev 6 kararı.** (Eski durum) Sorun: `src/run_exam.py` hâlâ eski sabit eşikli okuyucuyu kullanıyor. En iyi yöntem (ızgara + gri skor, F1 1,000) komut satırına bağlı değil, yalnızca `evaluate.py` ve `bubbles.read_photo` ile çalışıyor. README bunu açıkça yazıyor. Demoda "programı çalıştır" dendiğinde en iyi yöntemin çalışması için küçük bir Görev 6 öneriyorum. Alternatif: dokunma, README'deki not yeterli sayılsın.
   Claude Code'a gönderilecek mesaj (önce plan, onaysız kod yok):
   ```
   Görev 5 için teşekkürler, README'deki üç sapma doğru.

   Görev 6 (küçük): run_exam.py şu an eski sabit eşikli okuyucuyu kullanıyor. Gri/ızgara yöntemini (bubbles.read_photo) komut satırından da kullanılabilir yapmak istiyorum.
   - Önce kod değiştirmeden bir plan çıkar: nasıl bir seçenek eklenir (örn. --method), varsayılan ne olmalı, mevcut testler ve sentetik form (data/input/optik_form_isaretli.png) bundan nasıl etkilenir. Planı bana göster ve onayımı bekle.
   - Kural: results/ dosyalarındaki sonuçlar, evaluate.py, ml_compare.py, MAX_LONG_SIDE ve eşik ayarları değişmesin. Fotoğraflara ve CSV'lere dokunma. Commit, push yok; main'e dokunma.
   ```
   Tahmini süre: plan 2-3 dk, uygulama 3-5 dk, test 3-5 dk (toplam 10-15 dk).
2. **[KISMEN TAMAM, bkz. bölüm 10] `data/input/photos/SOURCES.md` doldur** (push'tan önce zorunlu): iPhone modeli; gun_duz, egik, lamba_duz için 3 Aralık; golge ve yeniden çekilen 30F_lamba_duz için 4 Aralık; hepsi gerçek telefon fotoğrafı.
3. **[ÇÖZÜLDÜ, bkz. bölüm 10] Kırpılmış gölge fotoğrafları (20D, 30E, 30F):** Telefonda kırpılmış olabilirler (20D 2876x4018, 30E 1650x2002, 30F 2796x3128). Orijinalleriyle ("Orijinale Döndür" + AirDrop, "Tüm Fotoğraf Verileri") değiştirildiyse Claude Code'a önce `evaluate.py`, `ml_compare.py` ve testleri yeniden çalıştırt, sonuçları güncelle de. Değiştirilmediyse SOURCES.md'ye "20D, 30E ve 30F gölge fotoğrafları telefonda kırpılmıştır" yaz. (Durum: kullanıcı fotoğrafları değiştirmediğini söyledi, EXIF kesin söylemiyor; sonuçlar geçerli, yalnızca SOURCES.md'de belgelenecek, bkz. bölüm 10.)
4. **README'yi bir kez oku** (VS Code'da ya da Finder'dan). Beğenilmeyen yer varsa Claude Code'a düzelttir.
5. **Bu notu (PROJE_NOTLARI.md) repoya koy**: `docs/PROJE_NOTLARI.md`.
6. **Git kararları** (hiçbiri henüz yapılmadı): commit yalnızca istenince; yerel commit 3338915 gönderilmedi; push'tan önce fotoğraf boyutunu kontrol et ve SOURCES.md dolu olsun; PR `elif-calisma` -> `main`; Merve ile koordine et.
7. **Sunum materyali** hazırla (bkz. bölüm 8).

### Claude Code ile çalışma kuralları (hep geçerli)
- Manuel mod, her istemde **1 Yes**. "Allow all" / "yes, allow ... for this project" seçeneğini seçme. Bazı istemlerde 2. seçenek "No"dur, dikkat.
- `git push` yok, `main`'e dokunma, commit yalnızca ben isteyince. `git stash` gibi git durumunu değiştiren komutlara No.
- Orijinal fotoğraflara ve CSV etiketlerine kod dokunmaz.
- Rötuşlanmış/düzenlenmiş görüntüler yalnızca sunum içindir, hiçbir zaman veri setine girmez.
- Simüle gölge hiçbir yerde gerçek fotoğraf olarak sunulmaz (artık veri setinde simüle yok).
- Yeni özellik/ayar sonuçlara bakılarak değiştirilmez (dürüstlük).

---

## 1. Proje özeti
- Telefonla çekilen optik form (cevap kâğıdı) fotoğrafından: 4 köşe işaretiyle perspektif düzeltme, eşikleme/baloncuk analizi ve anahtara göre puanlama.
- Hocanın şartları: sınıflandırma metrikleri (confusion matrix dahil: accuracy, precision, recall, F1), veri setinin kaynağı belirtilecek, başkasının/tekrar kullanılan veri seti olmayacak, görüntü işleme bulunacak, sunum görüntü işleme kısmına odaklanacak.
- Ekip: Grup EM (Elif Uyanık, Merve Tatvan). Repo: `optik-form-okuma`, branch `elif-calisma`, venv `./venv`, Python 3.12.0.

## 2. Veri seti (kaynak: kendi çektiğimiz gerçek fotoğraflar)
- 14 form: 8 adet 20 soruluk (20A-20H), 6 adet 30 soruluk (30A-30F). Formları biz çıkardık, elle doldurduk, iPhone ile çektik. Çekimi yapan: Elif Uyanık.
- Her form 4 koşul: `lamba_duz` (oda lambası, düz), `gun_duz` (gün ışığı, düz), `egik` (gün ışığı, eğik), `golge` (oda lambası, gölge). Toplam 14 x 4 = **56 gerçek fotoğraf**. Adlandırma `<kod>_<koşul>.jpeg`.
- Çekim tarihleri: gun_duz, egik, lamba_duz: 3 Aralık 2026. golge ve yeniden çekilen 30F_lamba_duz: 4 Aralık 2026.
- **Gölge koşulu artık gerçek.** İlk başta gölge fotoğrafları bilgisayarda simüle edilmişti (augmentation); bunlar gerçek çekimlerle değiştirildi. Eski simüle dosyalar `data/input/_simule_yedek/` altına taşınmıştı, sonuçlar doğrulandıktan sonra silindi (artık diskte yok). Raporda "gölge koşulu gerçek çekimdir, ilk denemede simüleydi" diye anlatmaya gerek yok ama sunumda sorulursa dürüstçe söylenir.
- Fotoğraf çözünürlükleri farklı: 28 fotoğraf 1200x1600 civarı (ya da ≤1600 uzun kenar); gölge fotoğrafları 3024x4032; 13 lamba_duz fotoğrafı 1760x2274 / 2460x2560. Bu fark çözünürlük normalizasyonuna yol açtı (bölüm 3).
- `data/input/_zor_ornekler/30F_lamba_duz_ilk_cekim.jpeg`: ilk 30F_lamba_duz çekimi (silik sol alt köşe karesi, köşe bulunamıyordu). Veri seti dışında arşiv, saklanıyor; yeniden çekilen fotoğraf veri setinde. Köşe baskısında ayrıca 30F'te alt sol/üst sol silik yarı tonlu baskı vardı (belgelendi).
- Her fotoğrafın doğru cevabı elle CSV'ye yazıldı: `labels_20.csv`, `labels_30.csv`. "-" = boş, "A+E" = çoklu işaret. Etiket = kâğıtta gerçekten olan cevap, anahtar değil.
- Kaynaklar `data/input/photos/SOURCES.md` dosyasında (henüz doldurulmadı, bkz. bölüm 0).
- Kaynak cümlesi (rapor için): "Veri seti bu çalışma için tarafımızdan üretilmiştir. Basılı formlar elle doldurulmuş, farklı ışık ve çekim koşullarında (oda lambası/gün ışığı, düz/eğik/gölge) telefonla fotoğraflanmış ve her form elle etiketlenmiştir. Hazır ya da başkasına ait bir veri seti kullanılmamıştır."

### Form senaryoları (test amaçları)
| Form | Senaryo |
|---|---|
| 20A | Anahtara tam uygun, temiz doldurma |
| 20B | Bilerek 4 yanlış cevap (Q3, Q8, Q12, Q17) |
| 20C | Kaymış işaretler (Q4-Q7), boş sorular (Q9, Q13, Q18) |
| 20D | Çoklu işaret (Q2 B+C, Q9 D+E, Q15 A+E) |
| 20E | Silik/gri işaretler (Q1, Q5, Q9, Q13, Q17), Q4 yanlışlıkla C |
| 20F | Yarım doldurma (Q1-Q10), taşan/dağınık karalama (Q11-Q15), Q19=D Q20=E |
| 20G | Çoklu (Q4 C+D, Q11 A+B), boş (Q2, Q6) |
| 20H | Tamamen boş (yanlış pozitif testi) |
| 30A | Temiz doldurma |
| 30B | Anahtardan farklı cevaplar (Q3, Q8, Q14, Q21, Q27) |
| 30C | Çoklu (Q5, Q12, Q25), boş (Q2, Q9, Q17, Q23, Q28), 17B'de istemsiz çizik, Q26 yanında küçük tik |
| 30D | 8 silik işaret (Q1, Q4, Q7, Q10, Q13, Q18, Q22, Q29), belirgin eğik çekim, silik köşe karesi |
| 30E | Yarım (Q1-Q10), dağınık (Q11-Q20), tam dolu (Q21-Q30), 6B'de istemsiz çizik |
| 30F | Tamamen boş, silik kalem izleri var |

### Etiket düzeltmeleri (fotoğraf kontrolünde yakalananlar)
- 20C: Q4-Q7 kaymış işaretlendi, etiket gerçeğe göre yazıldı.
- 20E: Q4 aslında C işaretli, etiket C olarak düzeltildi.
- 20F: Q19=D, Q20=E olarak düzeltildi.
- Bu üç düzeltme CSV'de Elif tarafından elle yapıldı (CSV'ler kod tarafından hiç değiştirilmedi). Düzeltme sonrası sonuçlar yeniden üretildi.

## 3. Görüntü işleme hattı (sunumun ana kısmı)
Kod: `src/corners.py` (köşe bulma, çözünürlük normalizasyonu), `src/omr.py` (perspektif düzeltme, düzen, form şekli koruması), `src/bubbles.py` (ızgara ve baloncuk okuma).

1. **Çözünürlük normalizasyonu (corners.limit_resolution):** Uzun kenar 1600 pikselden büyükse görüntü cv2.INTER_AREA ile küçültülür, küçükse büyütülmez (`MAX_LONG_SIDE = 1600`, veri setinin ortak çözünürlüğü 1200x1600'e göre). `CornerResult` (points, mode, ratio, area, image) küçültülmüş görüntüyü de taşır; köşeler ve perspektif düzeltme aynı koordinat sisteminde çalışır.
2. **Köşe bulma:** Uyarlamalı eşikleme (MEAN_C, blok 41, C 25) ile koyu kare adayları ayrılır. İki aşamalı arama: önce sıkı kurallar (normal çekim), olmazsa toleranslı "eğik" mod. Toleranslı aşamanın dörtlüsü yalnızca normal aşamadan 1,3 kat daha büyükse seçilir (`EGIK_AREA_GAIN`).
3. **Form şekli koruması (`FORM_SHAPE_SPLIT = 1,37`):** Köşelerden dikey/yatay oran hesaplanır; 1,37'nin altı 30 soruluk, üstü 20 soruluk. Bu veride 30q aralığı 1,066-1,313; 20q aralığı 1,439-1,762. Eşik bu veriden seçildi (sınır). 56 fotoğrafın hiçbiri reddedilmiyor (30A_golge oran 1,08 kabul).
4. **Perspektif düzeltme:** 4 köşe merkezinden homografi (getPerspectiveTransform + warpPerspective), standart boyut (20q: 1240x1754, 30q: 1500x1600). Eğik fotoğraflar önceden düzeltilmez (kural).
5. **Izgara hizalama (bubbles.fit_grid):** Basılı baloncuk halkalarına şablon eşleştirme: önce tüm ızgara, sonra satır bazında kaydırma (ROW_SEARCH 26 px, SHIFT_TOLERANCE 2). Etiket CSV'lerini kullanmaz (Claude Code kodla doğruladı).
6. **Baloncuk skoru ("gri" yöntemi):** İç disk ortalama grisi, yerel kâğıt parlaklığına göre normalleştirilir (halka çevresinden medyan). Skor = 1 - değer/kâğıt. Tek sabit eşik MARK_THRESHOLD ≈ 0,14 (leave-one-form-out CV eşikleri 0,128-0,14).
7. **Puanlama:** Doğru sayısı x (100/N). Çoklu işaret doğru sayılmaz.

### Karşılaşılan sorunlar ve çözümler (sunumda "zorluklar" slaytı)
- Küçük ve silik köşe karesi (30D): sabit koyuluk eşiği yetmedi. Çözüm: yerel (uyarlamalı) eşikleme.
- Arka plandaki başka kâğıtların köşe kareleri sahte aday üretti. Çözüm: en-boy oranı + alan kontrolü.
- Köşe bulunamayınca tekrarlanan nokta kullanılırsa bozuk çıktı oluşuyor. Çözüm: 4 geçerli köşe yoksa net hata ver.
- Yakın çekimde köşe kareleri büyüyor (~20-30 px): boyut sınırı sabit olmamalı.
- Şiddetli eğik çekimde (~45°) kareler uzamış görünür, tek sıkı kuralla bulunamadı. Çözüm: iki aşamalı arama (sıkı, sonra toleranslı). Gevşek kurallar tek başına normal fotoğraflarda yanlış dörtlü seçiyordu, o yüzden sıkıdan başlamak şart.
- Eğik 30 soruluk formlarda sıkı aşama yanlış küçük dörtlü buldu. Çözüm: iki aşama da çalışır, toleranslı dörtlü 1,3 kat büyükse seçilir.
- Tek global sabit eşik gün ışığı, eğik ve gölgede bozuldu. Çözüm: ızgara hizalama + yerel kâğıt seviyesine göre normalleştirme.
- ROW_SEARCH başta 12 idi; 20F_egik'in üst satırlarında ~22 px kayma hataya yol açtı, 26'ya çıkarıldı (tek fotoğraftan seçildi, sınır olarak yazılır).
- Layout doğrulaması: düz fotoğraflarda ızgara kayması 4-7 px; eğik 20q'da ortalama 20-26 px (en fazla 39 px).
- 30C S17 B (kısa çizik) ve 30E S6 B (çapraz çizik) istemsiz işaretler; etiketler "-" ve A olarak kaldı. Hata analizi vakası (bu 56 foto sonuçlarında hata yok, ama sunumda "zor vaka" olarak gösterilebilir).
- **Gerçek gölge fotoğrafları ve çözünürlük bağımlılığı (en güçlü bulgu):** Gerçek gölge fotoğrafları 3024x4032 gelince köşe bulma bozuldu, çünkü sabit sabitler piksel boyutuna bağlıydı. 8 fotoğrafta (20q gölge) köşe bulunamadı, 5 fotoğrafta sessizce yanlış dörtgen seçildi, CV eşikleri kirlendi (0,21-0,39'a kaydı). Çözüm: diğer sabitlere dokunmadan çözünürlük normalizasyonu (uzun kenar ≤1600). Sonuç: 56/56 köşe bulundu, CV eşikleri 0,128-0,14'e döndü, F1 1,000.
  - Önce: 48 fotoğraf (8 gölge fotoğrafı köşe bulunamadığı için dışarıdaydı), F1 0,858 (lamba 0,913, gun 0,984, egik 0,966, gölge 0,329 yalnızca 6 fotoğraf üzerinde). Sonra: 56 fotoğraf, F1 1,000. İki satır aynı fotoğraf kümesi değil; README'de not var, sunumda da söylenecek.
  - Dürüstlük: normalizasyon gerçek gölge sonuçlarını gördükten sonra eklendi, yani gölge sonuçları tam bağımsız bir test değil.
  - 28 fotoğraf (uzun kenar ≤1600) bayt bayt aynı; 13 lamba_duz fotoğrafı küçültüldü: köşe kayması ≤0,9 px, skor farkı ≤0,056, hepsi doğru okunuyor. ("41 fotoğraf hiç değişmedi" demek DOĞRU DEĞİL.)
  - Sentetik 20q form (1240x1754) küçültülüp büyütülüyor: ortalama mutlak fark 2,06 gri seviye (önce <0,5), en fazla 144; okuma yine 20/20.
  - Eşiği 1754'e çıkarmayı reddettik (ayar oynamak sonuçlara bakarak ayar izlenimi verir).
  - Sessiz yanlış dörtgen (normalizasyondan önce 5 fotoğraf) için doğrulama kontrolü YOK, uygulanmadı; README'de "Gelecek çalışma". Zorunlu değil, hocanın şartlarından değil; sınır olarak açıkça yazmak puan kazandırır. Sorulursa: "Hayır fark etmez, bu bir sınır; normalizasyondan önce gördük, zaman nedeniyle gelecek çalışmaya bıraktık."

## 4. Değerlendirme

### Yöntem
- Birim: baloncuk bazında. Sınıf: işaretli / işaretsiz. Metrikler: TP, FP, FN, TN, precision, recall, F1 (+ soru bazında tam eşleşme).
- Sınıf dengesiz: 6800 baloncuğun 5648'i boş (%83), 1152'si işaretli. Bu yüzden accuracy yerine işaretli sınıfta P/R/F1 ana ölçü. (Önceki "yaklaşık %80" yuvarlamaydı, doğrusu %83.)
- **Ana sayı: leave-one-form-out çapraz doğrulama.** Her form için eşik diğer 13 formdan seçilir, o formun 4 fotoğrafı birlikte teste gider (aynı kâğıdın 4 çekimi eğitim ve teste bölünmez).
- Araçlar: `scripts/evaluate.py` (`--demo 20A_egik`, `--forms 20A,30A`), `scripts/ml_compare.py`, `scripts/compare_methods.py`. Çıktılar `results/`: metrics.json, per_condition.csv, before_after.csv, errors.csv (şu an boş, yalnızca başlık), corners_not_found.csv (boş), ml_comparison.csv/json, method_comparison.csv, confusion_*.png. `results/once_cozunurluk/` normalizasyondan önceki sonuçların dondurulmuş kopyası.
- Testler: 44 test geçiyor (39 eski + 5 yeni `--method gri` testi, `tests/test_omr.py`).

### Sonuçlar (56 fotoğraf, 1360 soru, leave-one-form-out)
**Genel: gri yöntem F1 = 1,000 (P 1,000 R 1,000), 1360/1360 soru. TP 1152, FP 0, FN 0, TN 5648.**
Koşul bazında (gri, CV): lamba_duz 1,000; gun_duz 1,000; egik 1,000; golge 1,000 (her biri 340/340 soru).

Yöntem karşılaştırması (genel, 56 fotoğraf):
| Yöntem | P | R | F1 | Soru tam eşleşme |
|---|---|---|---|---|
| Eşik, eski, sabit 0,15 | - | - | 0,530 | - |
| Eşik, eski (CV) | 0,900 | 0,957 | 0,928 | 1234/1360 |
| Eşik, gri (yeni, CV) | 1,000 | 1,000 | 1,000 | 1360/1360 |
| SVM, özet | - | - | 0,997 | 1354/1360 |
| SVM, yama | - | - | 0,996 | 1351/1360 |
| Random Forest, özet | - | - | 1,000 | 1360/1360 |
| Random Forest, yama | - | - | 0,999 | 1357/1360 |

(Tire = bu not için elimde yok; tam tablo `README.md` ve `results/ml_comparison.csv`, `results/method_comparison.csv` içinde. Gölge koşulunda eski CV F1 0,921, SVM yama 0,997.)
- SVM: RBF, C=1, gamma=scale. RF: 300 ağaç, random_state=0, class_weight=balanced. Özellik kümeleri: `ozet` (12 sayı, gri skor dahil: bağımsız kanıt değil) ve `yama` (16x16 piksel yaması, gri skordan bağımsız ama aynı ızgara ve düzeltmeye dayanır).
- Yorum: ML modelleri basit eşik yönteminden daha iyi çıkmadı (en iyi durumda eşit). Sorun tek bir skorla zaten ayrılabiliyor, karmaşık modele gerek yok. Eşik yöntemi daha açıklanabilir ve hafif.
- Önceki ara sonuçlar (gerçek gölge öncesi, 41 gerçek fotoğraf): gri CV 1,000, eski CV 0,923, SVM 0,997/0,995, RF 1,000/0,998. Simüle gölge dönemi sonuçları artık geçersiz, rapora girmez.

**Önce / sonra (köşe + baloncuk okuma birlikte değil, yalnızca yöntem farkı):** eski sabit eşik 0,15 → eski CV eşik → yeni gri CV: genel 0,530 → 0,928 → 1,000. Koşul bazında rakamlar `results/before_after.csv` içinde (rapora oradan al, hafızadan değil).

### Sınırlar (raporda açıkça yazılacak; README'de de var)
- 1,000 dikkatle yorumlanmalı: veri küçük (14 form, tek kişi, tek telefon, tek kâğıt/kalem) ve nispeten kolay; yeni fotoğraflarda 1,000 beklenmemeli.
- CV yalnızca eşiği dışarıda bırakıyor. Izgara arama yarıçapı (ROW_SEARCH), ±2 tolerans, iç disk yarıçapı, FORM_SHAPE_SPLIT ve yöntem seçimi aynı fotoğraflarda yapıldı; sonuçlar iyimser.
- Çözünürlük normalizasyonu gerçek gölge sonuçlarını gördükten sonra eklendi; gölge sonuçları tam bağımsız sınav değil.
- Aynı kâğıt 4 kez fotoğraflandı, hatalar birbirine bağımlı.
- ~%83 baloncuk boş (sınıf dengesiz).
- 13 lamba_duz fotoğrafı küçültüldü, çok küçük farklar oldu (≤0,9 px köşe, ≤0,056 skor).
- Sentetik 20q form küçültülüp büyütülüyor (hafif bulanıklık), okuma etkilenmiyor.
- Normalizasyondan önce 5 fotoğrafta sessiz yanlış dörtgen görüldü; hâlâ doğrulama kontrolü yok.
- SVM/RF `özet` kümesi gri skoru içerir, bağımsız kanıt değildir.
- Yarım doldurulmuş işaretler sistematik olarak test edilmedi (README'de "yok" demek yerine bu yazıldı).
- `run_exam.py` varsayılanı hâlâ eski sabit eşikli okuyucu (yalnızca sentetik formlar için); gerçek fotoğraflar için `--method gri` gerekir. Gri yol `--form` ister, eğik fotoğrafta açıklama yazıları birkaç piksel kayabilir (okumayı etkilemez).
- Kırpılmış gölge fotoğrafı durumu belirsiz (bölüm 0, madde 3).

## 5. Etik / dürüstlük notları
- Sunum için ürettiğimiz düzeltilmiş görüntülerde 30C'deki 17B ve 30E'deki 6B çizikleri görsel olarak temizlendi (sunum amaçlı, eski çalışma dosyaları). Bu görseller etiketli veri setine girmez. Raporda kullanılırsa "görsel temizlenmiştir" notu düşülmeli.
- Gerçek gölge fotoğraflarında 30C 17B, 30E 6B ve 30F pembe kalem izini rötuşlama isteği reddedildi (veri seti yapay olarak kolaylaşır, diğer koşullarla tutarsız olur); fotoğraflar olduğu gibi kullanıldı.
- Orijinal fotoğraflara ve CSV'lere kod dokunmaz (kontrol edildi).
- Fotoğraflarda ad-soyad/numara alanları boş bırakıldı (kişisel veri yok).
- README'deki rakamlar `results/` dosyalarından programla okunarak yazıldı (hafızadan değil).

## 6. Teknik sabitler (kodda)
- Çözünürlük: `MAX_LONG_SIDE = 1600` (INTER_AREA, büyütme yok).
- Köşe: adaptif eşik MEAN_C blok 41, C 25; eğik mod alan oranı 1,3 (`EGIK_AREA_GAIN`); `FORM_SHAPE_SPLIT = 1,37`.
- Okuma: MARK_THRESHOLD ≈ 0,14, ROW_SEARCH = 26, SHIFT_TOLERANCE = 2, RING_RADIUS {20: 23, 30: 18}.
- 20q: 1240x1754, marker_center 45, option_x [350,495,640,785,930].
- 30q: 1500x1600, marker_center 50, option_x [430,510,590,670,750], iki sütun (Q1-15 / Q16-30, section_offset 650), START_Y 330, ROW_GAP 72, RADIUS 18.
- 20q anahtar: 1A 2C 3B 4D 5E 6A 7B 8C 9D 10E 11A 12B 13C 14D 15E 16A 17C 18B 19E 20D.
- 30q anahtar: ACBED x6 (`data/input/omr_answer_key_30q.json` ile doğrulandı).
- `run_exam.py`: `--method {sabit,gri}` (varsayılan `sabit`); `gri` için `--form` zorunlu. Örnek: `python src/run_exam.py --method gri --form 20 --image <foto> --key answer_key.json --output-dir <klasör>`.
- `requirements.txt`: opencv-python==5.0.0.93, numpy==2.5.5, matplotlib==3.11.2, scikit-learn==1.9.1 (Python 3.12.0; tkinter Python ile gelir). Pillow ve scipy venv'de var ama projede kullanılmıyor.

## 7. Git durumu
- Yerel commit 3338915 var, gönderilmedi (push yok). Sonraki değişikliklerin hiçbiri commit edilmedi: corners.py/omr.py/bubbles.py/run_exam.py değişiklikleri, evaluate/ml_compare/compare_methods betikleri, testler, results/, README.md, requirements.txt.
- Branch `elif-calisma`; `main`'e dokunulmadı.
- Push öncesi: SOURCES.md son satırlarla tamam olsun, fotoğraf boyutları (3024x4032 gölge fotoğrafları büyük) kontrol edilsin, Merve ile koordine. GPS temizlendi (0/56 dosyada konum var); `foto_yedek_gps_oncesi/` klasörü (GPS'li orijinaller) depoya ASLA girmemeli. Deponun herkese açık mı özel mi olduğu henüz belli değil.
- Commit mesajı sonuna eklenecek satırlar (sistem notu): `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>` ve `Claude-Session: https://claude.ai/code/session_01TgUiRK7jNGUbKaufH9ADRf`.

## 8. Yapılacaklar
- [x] Köşe bulma, düzeltme, baloncuk okuma, değerlendirme (evaluate.py), SVM/RF karşılaştırması.
- [x] 30q anahtarı doğrulandı. Etiket düzeltmeleri yapıldı (Elif elle).
- [x] Gerçek gölge fotoğrafları çekildi ve yerleştirildi; simüle dosyalar kaldırıldı.
- [x] 30F_lamba_duz yeniden çekildi (ilk çekim `_zor_ornekler`de).
- [x] Çözünürlük normalizasyonu; 56/56 köşe, F1 1,000; 39 test.
- [x] Görev 5: requirements.txt ve README.md.
- [x] Görev 6: run_exam.py + gri yöntem (`--method gri`), 44 test.
- [x] Görev 7: 15 fotoğrafın GPS konum verisi kayıpsız temizlendi (bölüm 10).
- [ ] SOURCES.md'ye bölüm 10'daki son satırları ekle (iPhone 8 Plus, 4 Aralık, kırpma notu, GPS temizliği).
- [x] Kırpılmış 20D/30E/30F gölge fotoğrafları durumu netleşti (bölüm 10): sonuçlar geçerli, belgelenecek.
- [ ] README'yi oku/onayla.
- [ ] Notu `docs/PROJE_NOTLARI.md` olarak repoya koy.
- [ ] Git: commit (istenince), push, PR; Merve ile koordine.
- [ ] İsteğe bağlı: 30D_lamba_duz hafif eğikti, yeniden çekilebilir.
- [ ] Sunum materyali: önce/sonra (eski sabit 0,530 → eski CV 0,928 → gri 1,000), çözünürlük hikâyesi (0,858 → 1,000, "yöntem çözünürlüğe duyarlıydı"), confusion matrix görselleri (`results/confusion_*.png`), koşul bazında F1, zor vakalar (30D silik köşe, 30F ilk çekim, istemsiz çizikler, eğik çekim), SVM/RF karşılaştırması ("karmaşık model gerekmedi"), dürüst sınırlar. Sunum görüntü işleme kısmına odaklanmalı (köşe bulma, homografi, ızgara, gri skor).

## 9. Görev 6 sonucu (8 Aralık 2026): run_exam.py --method gri
- Değişen dosyalar (yalnızca bunlar): `src/run_exam.py` (`--method {sabit,gri}`, varsayılan `sabit`; `gri` için `--form` zorunlu; `bubbles.read_photo` + form şekli koruması; çıktıda "Okuma yöntemi: gri (eşik 0.14)" satırı), `src/omr.py` (`check_form_shape` genel takma adı, eski `_check_form_shape` kaldı), `tests/test_omr.py` (5 yeni test), `README.md` (komut örnekleri, "sabit varsayılan ve sentetik formlar içindir" notu, sınırlar ve klasör yapısı güncellendi, "gri yöntemi run_exam.py'ye bağlamak" maddesi Gelecek çalışma'dan çıkarıldı).
- Değişmeyenler (dosya zamanlarıyla kontrol edildi, değişen dosya sayısı 0): `results/`, `scripts/` (evaluate.py, ml_compare.py dahil), `bubbles.py`, `corners.py`, `dataset.py`, `metrics.py`, `baseline.py`, fotoğraflar, CSV'ler, `SOURCES.md`, `docs/`. (Not: `tests/`, `scripts/`, `results/`, `bubbles.py`, `corners.py` hiç commit edilmediği için git'e göre untracked; `git status` tek başına değişmeyi gösteremez.)
- Kanıt 1: varsayılan (`sabit`) yol değişmedi: 4 sentetik form x 3 çıktı dosyası + terminal çıktısı, değişiklikten önce/sonra bayt bayt aynı (16/16).
- Kanıt 2: gri yol sentetik formlarda sabitle aynı cevapları veriyor (7/7 sentetik form, plan aşamasında; testlerde 4 form).
- Kanıt 3: `--method gri`, gerçek fotoğraflarda komut satırından: CLI puanı = etiketlerden hesaplanan puan, cevaplar = etiket, 7/7:
  | Foto | Koşul | CLI puanı | Etiketten |
  |---|---|---|---|
  | 20A_gun_duz | düz | 100,00 | 100,00 |
  | 20F_egik | eğik | 90,00 | 90,00 |
  | 30A_egik | eğik | 100,00 | 100,00 |
  | 30D_lamba_duz | düz | 100,00 | 100,00 |
  | 20A_golge | gölge | 100,00 | 100,00 |
  | 30D_golge | gölge | 100,00 | 100,00 |
  | 30F_lamba_duz (yeniden çekilen) | düz | 0,00 | 0,00 |
  (Etiket = kâğıtta işaretli olan, anahtar değil. 20F_egik 90 çünkü formda 2 yanlış cevap var; 30F tamamen boş formdur, 0 doğru.)
- Eğik fotoğrafta (20F_egik) açıklama harfleri doğru satırların yanında (görsel kontrol).
- Gözlem (tek form, sistematik test değil, README'ye yazılmadı): 20F_egik'in ilk 10 sorusundaki yarım doldurulmuş baloncuklar doğru okundu. README'deki "yarım doldurulmuş işaretler sistematik olarak test edilmedi" cümlesi hâlâ doğru.
- Test yardımcısı hatası (üretim koduna etkisi yok): yeni testteki `run` yardımcısı `unittest.TestCase.run`'ı eziyordu, `run_cli` olarak yeniden adlandırıldı.
- Süreç notu: macOS `sed -i` hatası, düzenleme Edit aracıyla yapıldı; hiçbir şey bozulmadı.
- Hâlâ commit/push yok, `main`'e dokunulmadı.

## 10. Fotoğraf üstverisi (EXIF), GPS temizliği ve SOURCES.md durumu (8-9 Aralık 2026)

### EXIF taraması (56 fotoğraf, yalnızca okuma)
| Koşul | Boyutlar | EXIF model | EXIF tarih |
|---|---|---|---|
| gun_duz (14) | 1200x1600 (13), 1138x1526 (20A) | yok | yok |
| egik (14) | 1200x1600 (14) | yok | yok |
| lamba_duz (14) | 1760x2274 (8: 20A-20H), 2460x2560 (5: 30A-30E), 3024x4032 (30F) | 13'ünde yok; 30F'de iPhone 8 Plus | yok |
| golge (14) | 3024x4032 (10), diğerleri aşağıda | iPhone 8 Plus (14/14) | 10 dosyada 4 Aralık 2026, 22:33-22:38 |
- Gölgede 3024x4032'den farklı olanlar: 20D 2876x4018, 30E 1650x2002 (579 KB, en küçük), 30F 2796x3128. 30C, 30E, 30F'de çekim tarihi etiketi yok. Bu üçü (ve 30C'nin tarih kaybı) dosyaların telefondan çıktıktan sonra kırpılmış/yeniden kaydedilmiş olabileceğini düşündürüyor; EXIF'ten kesin söylenemez. Kullanıcı bunları değiştirmediğini söylüyor. 20A "farklı" görünüyor ama ham 4032x3024 + Orientation=6 (görüntülenince 3024x4032), sorun değil.
- Sonuç etkisi: yok. Bu dosyalarla zaten 56/56 doğru okundu (1600'e küçültülüyor); yeniden çalıştırma gerekmedi. Yalnızca SOURCES.md'de dürüstçe belirtilir.
- Cihaz: EXIF'e göre Apple iPhone 8 Plus (15 dosyada: 14 gölge + 30F_lamba_duz). Kalan 41 fotoğrafta EXIF yok (yeniden boyutlandırma/dışa aktarma sırasında silinmiş olabilir; 1200x1600 gibi boyutlar da bunu destekliyor), cihaz/tarih EXIF'ten doğrulanamıyor.
- SOURCES.md durumu (Claude Code taraması): çekimi yapan, "Cihaz: iPhone", tek "Çekim tarihi: 3 Aralık 2026 (Perşembe)", dört koşul bölümü (hepsinde "kaynak: telefonla çekilmiş gerçek fotoğraf"); boş/TODO alan yok. Eksikler: model, gölge ve 30F_lamba_duz için 4 Aralık, kırpma notu, GPS temizliği.

SOURCES.md'ye eklenecek metin (kullanıcı kendisi ekler):
```
Cihaz: iPhone (EXIF'e göre Apple iPhone 8 Plus; modeli EXIF'te bulunan 15 dosya: 14 gölge + 30F_lamba_duz. Diğer fotoğraflarda EXIF yok).
Çekim tarihleri: gun_duz, egik ve lamba_duz: 3 Aralık 2026 (Perşembe). golge ve yeniden çekilen 30F_lamba_duz: 4 Aralık 2026 (gölge fotoğraflarının 10'unda EXIF tarihi 4 Aralık 2026, 22:33-22:38).
Not: 20D, 30E ve 30F gölge fotoğrafları 3024x4032'den farklı boyuttadır (2876x4018, 1650x2002, 2796x3128); telefonda kırpılmış ya da yeniden kaydedilmiş olabilir, EXIF'ten kesin söylenemiyor. gun_duz, egik ve çoğu lamba_duz fotoğrafında EXIF yoktur (yeniden boyutlandırma/dışa aktarma sırasında silinmiş olabilir); boyutları 1200x1600, 1760x2274 ve 2460x2560'tır.
Paylaşım öncesi 15 fotoğrafın (14 gölge + 30F_lamba_duz) EXIF'inden GPS konum bilgisi kaldırılmıştır; görüntü (piksel) verisi ve diğer EXIF etiketleri değiştirilmemiştir.
```

### GPS konum verisi ve temizliği (Görev 7)
- Bulgu: GPS konum etiketleri 15 dosyada (14 gölge + 30F_lamba_duz). Konum değerleri hiçbir aşamada ekrana yazdırılmadı. Git geçmişi temiz: bu dosyalar 3338915 dahil hiçbir commit'te, hiçbir dalda ve indekste yok; yani konum bilgisi depoya hiç girmedi.
- Yöntem: kendi yazdığımız kayıpsız EXIF düzenleyicisi (geçici klasörde, repoda yok). JPEG'in sıkıştırılmış piksel verisine dokunmaz; yalnızca EXIF APP1 içinde GPS IFD tablosunu ve dışarıda saklanan değerlerini sıfırlar, IFD0'daki GPS işaretçisini (0x8825) çıkarır (sonraki girdiler ve "sonraki IFD" göstergesi 12 bayt yukarı kayar). Segment uzunluğu ve dosya boyutu aynı, Orientation ve diğer etiketler korunur.
- Neden başka yöntem değil: PIL ile yeniden kaydetmek JPEG'i yeniden sıkıştırır; jpegtran `-copy none` Orientation'ı da siler (20A bunu kullanıyor), `-copy all` GPS'i bırakır; piexif kurulu değil ve EXIF'i yeniden yazarken Apple MakerNote ofsetlerini bozma riski var; exiftool kurulu değil (brew gerekir).
- Süreç: (1) 15 orijinal proje dışına yedeklendi (`.../Görüntü İşleme Optik Form Okuma/foto_yedek_gps_oncesi/`, deponun dışında, proje klasörünün bir üstünde, `SHA256_orijinaller.txt` ile; içinde konum verisi VAR: hiçbir yere yükleme/paylaşma/depoya ekleme, teslimden sonra silinebilir). (2) Önce geçici klasörde kopyalar üzerinde temizlik. (3) 5 katmanlı doğrulama, 15/15: dosya boyutu ve EXIF dışı baytlar aynı; cv2.imread pikselleri birebir aynı; GPS IFD boş, Orientation ve diğer etiketler aynı; GPS bölgeleri sıfır ve eski değerler dosyada hiçbir yerde yok; "sonraki IFD" göstergesi, IFD1 girdileri ve küçük resim sağlam (20A Orientation 6, diğerleri 1). (4) Onayla yerine koyma (mtime yedekten geri yüklendi). (5) Yerine koyma sonrası yedeğe karşı 5 katman yine 15/15, "GPS olan dosya: 0/56", 44 test OK, results/ yeniden üretilmedi ve değişmedi; önceki anlık görüntüye göre başka dosya değişmedi (41 diğer fotoğraf, 2 CSV, SOURCES.md; toplam 44).
- Süreçte yakalanan iki durum (dürüstlük, sunumda "doğrulama neden önemli" örneği): (a) Düzenleyici ilk yazımında göreli/mutlak ofset karışıklığı vardı, doğrulamadan önce Claude Code tarafından düzeltildi. (b) 20A_golge'de 4. katman ilk denemede başarısız göründü: GPS "tarih damgası" parçası (YYYY:AA:GG biçimi) fotoğrafın normal EXIF tarih alanlarında (DateTime, DateTimeOriginal, DateTimeDigitized) da aynı metin olarak duruyordu; GPS bölgesinin kendisi sıfırdı. Bu yanlış alarmdı; kontrol bunu ayıracak şekilde düzeltilip 15 dosyada yeniden çalıştırıldı. (c) Son dosya karşılaştırmasında "145 değişti" çıktı: Claude Code'un kendi karşılaştırma hatasıydı (JSON'dan liste, sonradan demet okununca hepsi farklı görünüyordu), düzeltilince gerçek sonuç 0 oldu.
- 30E_golge'de diğerlerinde olmayan bir FFED (Photoshop/IPTC) segmenti var: yalnızca boş IPTC kaynağı ve 16 baytlık MD5 özeti; yazar/açıklama/anahtar kelime/şehir yok, XMP ve başka GPS metni yok. Kişisel bilgi çıkmadı, dokunulmadı.
- Kural istisnası: "orijinal fotoğraflara dokunulmaz" kuralı yalnızca bu 15 dosyanın üstveri (EXIF GPS) temizliği için, kullanıcının açık onayıyla, yedek alınarak ve piksel eşitliği kanıtlanarak esnetildi. Görüntü (piksel) verisi değişmedi; bu yüzden tüm sonuçlar (results/, F1 1,000) geçerli.
- Raporda gizlilik/etik bölümünde anlatılabilir: "Telefon fotoğraflarının üstverisinde konum bilgisi bulundu; paylaşımdan önce piksel verisine dokunmadan yalnızca GPS bilgisi kaldırıldı ve doğrulandı."
- Açık soru: GitHub deposu herkese açık mı özel mi? (Kullanıcı henüz yanıtlamadı; özel olsa da temizlik doğru.)

## 11. Commit öncesi denetim ve commit'ler (10 Aralık 2026)

### Görev 8: Commit öncesi denetim (salt okuma)
- git status: branch elif-calisma; 4-5 modified (.gitignore, README.md, src/omr.py, src/read_answers.py, src/run_exam.py) + untracked (data/input/photos, _zor_ornekler, docs, requirements.txt, results, scripts, 5 yeni src dosyası, tests).
- Boyut: commit edilecek toplam yaklaşık 40,7 MB; en büyük dosya 1,89 MB (30B_golge.jpeg); GitHub sınırı 100 MB.
- venv/, __pycache__/, *.pyc zaten ignore ediliyordu. `.DS_Store` ignore EDİLMİYORDU (9 aday): .gitignore sonuna `.DS_Store` satırı eklendi (Görev 9), sonra 0 aday.
- `foto_yedek_gps_oncesi` depo içinde YOK (proje klasörünün bir üstünde, git izlemiyor).
- Kişisel yol (/Users/, Desktop/, elifuyanik): yok. Yalnızca ad-soyad geçiyor (SOURCES.md, notlar).
- TODO/FIXME/XXX: tek eşleşme gerçek TODO değil.
- Testler: 44/44 geçti. README komutları: 12 dosya/yol hepsi var; gri örnek (20A_gun_duz) gerçekten çalıştı: 20/20, 100/100, "Okuma yöntemi: gri (eşik 0.14)".
- **İhlal (kayda geçsin):** Claude Code README'deki komutları doğrularken `compare_methods.py -h` çalıştırdı. Bu betik bayrak tanımadığı için baştan sona çalıştı ve `results/method_comparison.csv` dosyasını yeniden yazdı (22:30:04). Metrikler birebir aynı çıktı (gri F1 1,000, eski yöntem CV 0,928, 1 FP). Depoda başka dosya değişmedi. Dosya kodun ürettiği bir çıktı, değerler aynı, zarar yok. Ders: tanımadığın betiğe `-h` verme.
- SOURCES.md'de "4 Aralık" eksik çıktı: kullanıcı satır 8'e ekledi (sonradan doğrulandı: 1 satır, satır 8).

### Görev 9: .gitignore ve son inceleme
- `.DS_Store` satırı eklendi (satır 221), tek satırlık değişiklik; `git status | grep DS_Store` boş.
- `src/read_answers.py`: 124 satırdan 42'ye indi. Eskiden kendi okuma kodunu taşıyordu; şimdi omr.read_marks, omr.annotate ve omr.grade çağırıyor. Davranış aynı (sentetik çıktı HEAD ile birebir aynıydı).
- `docs/ref/`: rect7.py = köşe bulma prototipi (src/corners.py:3 anıyor, KALIR). `docs/ref/PROJE_NOTLARI.md` = eski kopya (4 Aralık, 13 KB), commit EDİLMEDİ, diskte untracked duruyor.

### Görev 10: Ön koşullar ve 3 commit (yerel, push YOK)
- Ön koşullar: SOURCES.md "4 Aralık" (satır 8) ✔; git kimliği ilk başta TANIMSIZDI (✘), kullanıcı kendi `--local` olarak ayarladı ✔ (değerler yazdırılmadı); tüm görüntülerde GPS taraması 0/83 (_zor_ornekler dahil, 30F ilk çekim temiz) ✔.
- Commit'ler (hepsi elif-calisma dalında, en yeni üstte):
  1. `ab7dc0e` Okuma hattı: köşe bulma, balon okuma, değerlendirme ve testler (21 dosya: .gitignore, requirements.txt, src/, scripts/, tests/)
  2. `0e6d560` Veri seti: 56 gerçek telefon fotoğrafı ve etiketler (60 dosya: 57 jpeg + 2 CSV + SOURCES.md; GPS 0)
  3. `d077729` Sonuçlar, README ve proje notları (33 dosya: results/, README.md, docs/PROJE_NOTLARI.md, docs/ref/rect7.py)
- Her commit sonunda `Co-Authored-By: Claude Sonnet 5.5` ve `Claude-Session` satırları var (yapay zekâ yardımı bilgisi; ders kuralı gerektirirse raporda belirtilmeli).
- Yazar: Elif Uyanık (kullanıcının kendi git kimliği).
- Dikkat: `git status` dalı `origin/elif-calisma`'nın 3 commit önünde gösteriyor. Yani uzakta `origin/elif-calisma` zaten var; eski commit'ler (3338915, 51ef5f7...) büyük olasılıkla uzakta. Push yapılmadı; yapılırsa bu 3 commit uzaktaki dala eklenir. Önceki notta "3338915 push edilmedi" yazıyordu, bu satırla düzeltildi: kesin durum `git branch -vv` ile doğrulanmalı.
- `main` dalına dokunulmadı.
- Notlar: bu dosyanın güncel hâli (bölüm 11 dahil) depodaki docs/PROJE_NOTLARI.md'den yenidir. Commit 3'te giren sürüm 9 Aralık 00:15 sürümüydü. Yenisi sonraki küçük bir commit'le eklenecek.

### Açık işler
- [ ] GitHub deposu herkese açık mı özel mi? (hâlâ cevaplanmadı)
- [ ] `git branch -vv` ve `git status -sb` ile uzak durum doğrulanacak, sonra push kararı (kullanıcı onaylamadan push yok).
- [ ] elif-calisma → main için PR; Merve ile koordinasyon.
- [ ] docs/ref/PROJE_NOTLARI.md (eski kopya, untracked): silinecek mi, ignore mu? Kullanıcı kararı.
- [ ] Bu güncel notları docs/PROJE_NOTLARI.md'ye kopyalayıp küçük commit.
- [ ] Sunum malzemesi: 0,530 → 0,928 → 1,000; çözünürlük hikâyesi 0,858 → 1,000; karışıklık matrisleri; koşul bazlı F1; zor örnekler; SVM/RF "karmaşık modele gerek yok"; dürüst sınırlar; gizlilik/GPS hikâyesi.
- [ ] İsteğe bağlı: 30D_lamba_duz yeniden çekim; teslimden sonra foto_yedek_gps_oncesi silinebilir.

## 12. Konu metnine uyum, YOLO kararı ve Merve'nin depodaki katkısı (10 Aralık 2026)

### Onaylanan konu (Grup EM, onaylandı, 29 Eylül 2026)
"Optik Form (Cevap Kâğıdı) Otomatik Okuma: Telefonla çekilen cevap kâğıdı fotoğrafında formu hizalayıp işaretli şıkları tespit eden, cevap anahtarıyla karşılaştırarak puanlayan sistem. Yöntem: OpenCV ile perspektif düzeltme ve eşikleme, kontur analizi, isteğe bağlı Roboflow + YOLO ile şık tespiti. Alan: Sınav değerlendirme, anket okuma, eğitim kurumları."

| Konu metnindeki ifade | Durum |
|---|---|
| Telefonla çekilen cevap kâğıdı fotoğrafı | Yapıldı: 56 gerçek iPhone fotoğrafı (14 form x 4 koşul) |
| Formu hizalama, OpenCV ile perspektif düzeltme | Yapıldı: 4 köşe işaretinden perspektif düzeltme (omr.py) |
| Eşikleme | Yapıldı: köşe bulmada adaptif eşikleme; balon okumada eşik 0,14 |
| Kontur analizi | Büyük olasılıkla yapıldı (köşe işaretleri koyu bölgelerin alan/şekil analiziyle bulunuyor). Raporda "kontur analizi" demeden önce src/corners.py kodunda DOĞRULA. |
| İşaretli şıkları tespit | Yapıldı: bubbles.py, gri iç disk skoru |
| Cevap anahtarıyla puanlama | Yapıldı: run_exam.py, answer_key.json |
| İsteğe bağlı Roboflow + YOLO | YAPILMADI (isteğe bağlıydı) |
| Alan: sınav değerlendirme | Yapıldı |
- Konu metninde web sitesi/web arayüzü YOK; yapılması gerekmiyor (isteğe bağlı demo fikri, zorunlu değil).
- Konu metninin ÖTESİNDE yapılanlar: ML ölçümleri (karışıklık matrisi, accuracy, precision, recall, F1), çözünürlük normalizasyonu, bırak-bir-formu-çıkar doğrulaması, SVM/RF karşılaştırması.

### YOLO kararı: KULLANILMADI (Merve de bilmeli)
- Karar: Roboflow + YOLO kullanılmadı. Konu metninde "isteğe bağlı" olarak geçiyor, yani zorunlu değil.
- Neden: (1) Klasik yöntem 56 fotoğrafta 1360 sorunun 1360'ını doğru okudu (F1 1,000); karmaşık modele ihtiyaç kalmadı. (2) YOLO her balon için kutu etiketi ister; 6800 balonu elle etiketlemek çok uzun sürer; kutuları kendi balon konumlarımızdan otomatik üretirsek YOLO bizim yönteme bağımlı olur ve bağımsız bir karşılaştırma olmaz. (3) Eğitim GPU ister (Mac'te yavaş, Colab gibi ayrı kurulum gerekir). (4) ultralytics + PyTorch birkaç GB; requirements ve README karmaşıklaşır, başkasının bilgisayarında kurulum riskli olur. (5) Dürüst doğrulama için (bırak-bir-formu-çıkar gibi) birden fazla eğitim gerekir; tahminen yarım gün ile bir gün. (6) Şu an F1 1,000; YOLO'nun bunu geçmesi beklenmez, eşit ya da düşük çıkması olası.
- YOLO ne değiştirirdi: yalnızca "bu balon dolu mu boş mu" kararını; köşe bulma, düzeltme, balon yeri, puanlama ve değerlendirme aynı kalırdı. SVM/RF gibi karşılaştırmaya eklenen bir yöntem olurdu.
- Rapor/sunum için önerilen cümle: "İsteğe bağlı Roboflow + YOLO yaklaşımı kullanılmamıştır. Klasik görüntü işleme yöntemi tüm veri setinde F1 1,000 verdiği için bunun yerine SVM ve Random Forest ile karşılaştırma yapılmış ve karmaşık bir modelin gerekli olmadığı görülmüştür. Roboflow + YOLO ile şık tespiti, daha çeşitli form ve daha fazla veriyle gelecek çalışma olarak denenebilir."
- Zaman kalırsa (teslim tarihine göre): küçük, "deneysel" işaretli bir YOLO denemesi sonradan eklenebilir. Şimdilik yapılmıyor.
- Bu bilgiyi Merve'ye ilet; raporda/sunumda ikisi de aynı şeyi söylemeli.

### Merve'nin depodaki katkısı (Görev 11, git geçmişi)
- main dalı: 4 commit, hepsi MerveTatvan, 13 Ekim 2026: Initial commit, "Add optical answer sheet generator", "Add optical form reading and answer validation", "Yeni optik form özellikleri, test senaryoları ve 30 soruluk örnekler eklendi" (30d15d2, main'in ucu; yerel main == origin/main).
- main'deki 26 dosyanın hepsini ilk ekleyen MerveTatvan. 9'u elif-calisma'da DEĞİŞTİ: .gitignore, README.md (2 satırdan 279 satıra, baştan yazıldı), create_omr_samples.py, read_answers.py, rectify_form.py, run_exam.py, omr_blank_30q.png, omr_filled_30q.png, omr_test_blank_multiple_30q.png. 17'si DEĞİŞMEDİ.
- Değişmeyen 17: answer_key.json, omr_answer_key_30q.json, optik_form_bos.png, optik_form_bos_test.png, optik_form_coklu_test.png, optik_form_isaretli.png, data/input/rectified_form.png, data/output/ (annotated_results.png, detected_answers.json, detected_markers.png, dark_regions.png, form_inspection.png), src/detect_markers.py, fill_answers.py, generate_form.py, test_blank_answer.py, test_multiple_answers.py.
- Kullanım: answer_key.json, omr_answer_key_30q.json, optik_form_bos.png, optik_form_coklu_test.png, optik_form_isaretli.png README/testlerde kullanılıyor (kalmalı). generate_form.py/fill_answers.py README ağacında. dark_regions.png ve form_inspection.png hiçbir yerde anılmıyor; detect_markers.py, test_blank_answer.py, test_multiple_answers.py bağımsız betikler (birim test değil; unittest yalnızca tests/ çalıştırır). Hepsi zararsız, SİLİNMEDİ ve silinmeyecek (Merve'nin emeği, silmek PR'ı karıştırır).
- src/omr.py main'de YOK; elif-calisma'da eklendi (okuma, puanlama, düzeltme tek modülde).
- elif-calisma: main'in 5 commit önünde (51ef5f7 ve 3338915, 29 Kasım; ab7dc0e, 0e6d560, d077729, 10 Aralık; hepsi Elif Uyanık). main'de elif-calisma'da olmayan commit yok; ayrışma noktası 30d15d2; birleştirme çakışması beklenmez. main..HEAD: 119 dosya, +6573 / -328; 110 eklendi, 9 değişti, silinen/yeniden adlandırılan YOK.
- Merve'ye haber verilecek: onun 9 dosyası değişti (özellikle 3 örnek PNG, create_omr_samples.py, read_answers.py, rectify_form.py, run_exam.py, README).
- "Website vardı" sorusu: main'de web sitesi/arayüz YOK (dosya adı, README, .py import taraması; silinen dosya yok; yalnızca main ve elif-calisma dalları var). Tek arayüz izi: src/run_exam.py içinde tkinter masaüstü dosya seçme penceresi (satır 5-6 import, 25 askopenfilename, 32 tk.Tk()). Kullanıcının hatırladığı büyük olasılıkla bu pencere. Merve'nin bilgisayarında GitHub'a atılmamış bir şey olabilir; Merve'ye sorulacak.
- Pencere hâlâ çalışıyor mu: `python src/run_exam.py --output-dir /tmp/dosya_penceresi_testi` (ASLA --output-dir'siz çalıştırma: varsayılan data/output/ üstüne yazar). Henüz denenmedi.

### Gizlilik notu
- Grup/üye ekran görüntüsünde öğrenci numaraları var: README, notlar ve depoda numara OLMAMALI; yalnızca "Grup EM, Elif Uyanık ve Merve Tatvan".
- Depo HERKESE AÇIK (kullanıcı 10 Aralık 23:06'da söyledi). Push öncesi: commit e-postası (git log -5 --format='%h %an <%ae>'; kişisel e-posta görünüyorsa GitHub noreply adresi), fotoğraf/form içeriğinde ad-numara-arka plan kontrolü.

### Açık işler (10 Aralık 23:45)
- [ ] Görev 12: temiz klon testi (yalnızca commit edilmiş hâl, /tmp/temiz_klon, yeni venv, testler, README komutları); bekliyor.
- [ ] Commit e-postası ve fotoğraf içeriği kontrolü (herkese açık depo).
- [ ] Merve'ye haber: değişen 9 dosya, YOLO yapılmadı, "website" sorusu, PR.
- [ ] Bu notların güncel hâlini docs/PROJE_NOTLARI.md'ye kopyala + küçük commit.
- [ ] `git branch -vv` ile uzak durum doğrulama; push ve PR (kullanıcı onayı olmadan push yok).
- [ ] Sunum/rapor: "kontur analizi" ifadesini corners.py'de doğrula; YOLO cümlesi; Merve/Elif katkı bölümü.
- [ ] İsteğe bağlı: web arayüzü demosu (zorunlu değil), küçük YOLO denemesi (zaman kalırsa), 30D_lamba_duz yeniden çekim.
