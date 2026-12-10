# optik-form-okuma

OpenCV ile optik cevap kâğıdı okuma ve puanlama projesi (Görüntü İşleme dersi).

## Amaç

Telefonla çekilmiş bir optik form fotoğrafından (20 veya 30 soruluk, 5 şıklı)
işaretli baloncukları bulup cevapları okumak ve cevap anahtarına göre puanlamak.
Her doğru cevap `100 / soru sayısı` puan verir; boş, yanlış ve birden fazla
işaretli sorular doğru sayılmaz.

Proje iki parçadan oluşur:

1. **Temiz (bilgisayarda üretilmiş) formlar:** form üretme, işaretleme, okuma ve
   puanlama (`omr.py`, `run_exam.py`).
2. **Gerçek telefon fotoğrafları:** köşe bulma, perspektif düzeltme, baloncuk
   ızgarasını hizalama ve gri skorla okuma (`corners.py`, `bubbles.py`).
   Değerlendirme betikleri bu hattı kullanır.

> **Önemli:** `run_exam.py` iki okuma yöntemi sunar. **Varsayılan `sabit`**
> yöntem eski sabit eşikli okumadır (`omr.read_marks`) ve bilgisayarda
> üretilmiş (sentetik) formlar içindir. **Gerçek telefon fotoğrafları için
> `--method gri` kullanın:** köşe bulma, çözünürlük normalizasyonu, ızgara
> hizalama ve gri skor (`bubbles.read_photo`). Sabit yöntem gerçek
> fotoğraflarda zayıftır (F1 0,530, bkz. Sonuçlar).

## Kurulum

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Sürümler `requirements.txt` içinde sabitlenmiştir (Python 3.12.0 ile denendi).
`tkinter` Python ile gelir; yalnızca `run_exam.py`'nin dosya seçme penceresi
için gerekir.

## Çalıştırma

Komutlar proje kökünden çalıştırılır.

**Temiz formu okuyup puanlama** (eski sabit eşikli okuma):

```bash
# 20 soruluk form, perspektif düzeltmeli
python src/run_exam.py --form 20 --image data/input/optik_form_isaretli.png --key answer_key.json
# 30 soruluk form
python src/run_exam.py --form 30 --image data/input/omr_filled_30q.png --key data/input/omr_answer_key_30q.json
# argümansız: 30 soruluk form, düzeltmesiz, dosya seçme penceresi
python src/run_exam.py
# yalnızca perspektif düzeltme
python src/rectify_form.py --form 20 --input data/input/optik_form_isaretli.png
```

**Gerçek fotoğraf okuyup puanlama** (`--method gri`; `--form` zorunlu):

```bash
python src/run_exam.py --method gri --form 20 \
  --image "data/input/photos/gün ışığında-düz/20A_gun_duz.jpeg" \
  --key answer_key.json --output-dir /tmp/sonuc
python src/run_exam.py --method gri --form 30 \
  --image "data/input/photos/oda lambasında-gölge/30D_golge.jpeg" \
  --key data/input/omr_answer_key_30q.json --output-dir /tmp/sonuc
```

`--method sabit` varsayılandır; verilmezse sentetik formlardaki eski
davranış aynen sürer. `--method gri`, fotoğrafın seçilen form tipine uyup
uymadığını da denetler (yanlış `--form` verilirse hata verir) ve çıktıya
"Okuma yöntemi: gri (eşik 0.14)" satırını ekler. `--output-dir` ile
sonuçları `data/output` yerine başka bir klasöre yazabilirsiniz. Python'dan
doğrudan okumak için `bubbles.read_photo(image, form).answers` kullanılabilir.

**Değerlendirme** (sonuçlar `results/` altına yazılır):

```bash
python scripts/evaluate.py                    # ana değerlendirme, leave-one-form-out CV
python scripts/evaluate.py --demo 30A_golge   # ham / düzeltilmiş / tahmin görseli
python scripts/ml_compare.py                  # SVM ve Random Forest karşılaştırması
python scripts/compare_methods.py             # skor yöntemlerinin karşılaştırması
```

**Testler** (yaklaşık 75 saniye; pytest gerekmez):

```bash
python -m unittest discover -s tests
```

## Klasör yapısı

```
answer_key.json         20 soruluk cevap anahtarı
requirements.txt
src/
  omr.py                düzen tanımları, okuma, puanlama, düzeltme (rectify)
  corners.py            gerçek fotoğrafta dört köşe karesini bulma, çözünürlük sınırı
  bubbles.py            ızgara hizalama, baloncuk skorları, fotoğraftan okuma
  dataset.py            fotoğraf/etiket yükleme
  metrics.py            TP/FP/FN/TN, F1, eşik seçimi
  baseline.py           eski sabit eşikli skor (karşılaştırma için)
  run_exam.py           okuma ve puanlama (--method sabit | gri)
  read_answers.py, rectify_form.py
  generate_form.py, fill_answers.py, ...   temiz form üretimi ve örnekler
scripts/
  evaluate.py           baloncuk/soru düzeyi metrikler, hatalar, şekiller
  ml_compare.py         SVM / Random Forest ile karşılaştırma
  compare_methods.py    skor yöntemlerinin karşılaştırması
tests/                  unittest testleri
data/input/
  photos/               56 gerçek fotoğraf, labels_20.csv, labels_30.csv, SOURCES.md
  _zor_ornekler/        veri seti DIŞI arşiv (okunmaz, değerlendirmeye girmez)
  *.png, *.json         temiz form örnekleri ve 30 soruluk anahtar
results/                betiklerin ürettiği CSV/JSON/PNG
results/once_cozunurluk/  çözünürlük normalizasyonu öncesi sonuçlar
docs/                   referans prototip ve notlar
```

## Veri seti

- **56 gerçek telefon fotoğrafı:** 14 form × 4 koşul. Formlar `20A–20H`
  (20 soruluk) ve `30A–30F` (30 soruluk); koşullar `gun_duz` (gün ışığı, düz),
  `egik` (gün ışığı, eğik), `lamba_duz` (oda lambası, düz), `golge` (oda lambası,
  gölge altında). Dosya adı `<kod>_<koşul>.jpeg`; form ve koşul dosya adından
  okunur.
- **Etiketler elle yazıldı** (`labels_20.csv`, `labels_30.csv`): kâğıtta neyin
  işaretli olduğunu gösterir (`A`–`E`, boş için `-`, çoklu için `A+E`); cevap
  anahtarı değildir. Etiketler okuma hattında **kullanılmaz**, yalnızca
  değerlendirmede.
- **Kaynak bilgisi:** `data/input/photos/SOURCES.md`.
- `data/input/_zor_ornekler/` veri seti dışı bir arşivdir (eski `30F_lamba_duz`
  ilk çekimi); okunmaz ve değerlendirmeye girmez.
- Fotoğraflar ve CSV'ler değiştirilmez; betikler yalnızca okur.

## Yöntem özeti

1. **Çözünürlük normalizasyonu:** `corners.find_corners` girişinde uzun kenarı
   1600 pikseli aşan fotoğraf, oranı koruyarak 1600'e küçültülür
   (`cv2.INTER_AREA`); küçük fotoğraflar değişmez, büyütme yoktur. Köşe karesi
   boyutu sabitleri bu ölçeğe (veri setinin ortak 1200x1600 çözünürlüğü) göre
   yazılmıştır. `MAX_LONG_SIDE = 1600`.
2. **İki aşamalı köşe bulma:** adaptif eşikleme (MEAN_C, blok 41, C 25) ile
   köşe karesi adayları bulunur. Önce sıkı "normal" aşama, sonra toleranslı
   "eğik" aşama çalışır; eğik aşamanın dörtgeni yalnızca alanı normalinkinin
   1,3 katından büyükse kazanır. Dörtgenin boy/en oranı formun beklenen
   oranına (20 soruluk 1,447; 30 soruluk 1,071) göre denetlenir.
3. **Form şekli koruması:** düzeltilen dörtgenin boy/en oranı 1,37'nin altındaysa
   30, üstündeyse 20 soruluk forma benzer (`FORM_SHAPE_SPLIT = 1.37`); seçilen
   form türüyle uyuşmuyorsa hata verilir.
4. **Perspektif düzeltme:** dört köşe merkezi standart form boyutuna eşlenir.
5. **Izgara hizalama (`fit_grid`):** basılı baloncuk halkalarına bakarak önce
   tüm ızgara (çeviri ve aralık), sonra her satır ayrı hizalanır
   (`ROW_SEARCH = 26` piksel). Etiket dosyaları kullanılmaz.
6. **Gri skor:** her baloncuk için iç diskin ortalama grisi, çevresindeki halkada
   (R+6..R+14) ölçülen yerel kâğıt parlaklığına (50. yüzdelik) oranlanır;
   `1 - disk/kâğıt`. ±2 piksel konum toleransı içindeki en koyu yerleşim alınır.
7. **Tek eşik ve leave-one-form-out CV:** skor eşiğin üstündeyse baloncuk
   işaretlidir. Koşula özel ayar yoktur. Başarı sayısı **leave-one-form-out
   CV** ile verilir: her form kodu için eşik diğer 13 formdan (F1'i en yüksek
   yapan) seçilir ve yalnızca o formun fotoğraflarına uygulanır. Depodaki sabit
   eşik `MARK_THRESHOLD = 0.14`'tür.

## Sonuçlar

Değerlendirme: 56 fotoğraf, 6800 baloncuk (1152'si işaretli), 1360 soru.
İşaretli baloncuk pozitif sınıftır. Tüm rakamlar `results/` dosyalarından
alınmıştır (`per_condition.csv`, `ml_comparison.csv`, `metrics.json`,
`once_cozunurluk/`).

### Koşul bazında F1 (baloncuk düzeyi, leave-one-form-out CV)

| Kapsam | Foto | Eski, sabit eşik 0,15 | Eski, eşik CV | **Gri, eşik CV** | SVM özet | SVM yama | RF özet | RF yama |
|---|---|---|---|---|---|---|---|---|
| **Genel** | 56 | 0,530 | 0,928 | **1,000** | 0,997 | 0,996 | 1,000 | 0,999 |
| lamba_duz | 14 | 0,664 | 0,988 | **1,000** | 0,995 | 0,997 | 1,000 | 1,000 |
| gun_duz | 14 | 0,573 | 0,883 | **1,000** | 1,000 | 1,000 | 1,000 | 0,998 |
| egik | 14 | 0,352 | 0,925 | **1,000** | 0,995 | 0,990 | 1,000 | 0,997 |
| golge | 14 | 0,660 | 0,921 | **1,000** | 1,000 | 0,997 | 1,000 | 1,000 |
| 20 soruluk | 32 | 0,707 | 0,908 | **1,000** | 0,995 | 0,992 | 1,000 | 0,998 |
| 30 soruluk | 24 | 0,431 | 0,945 | **1,000** | 1,000 | 0,999 | 1,000 | 0,999 |

### Yöntem karşılaştırması (genel, 56 fotoğraf)

| Yöntem | TP | FP | FN | TN | Kesinlik | Duyarlılık | F1 | Soru tam eşleşme |
|---|---|---|---|---|---|---|---|---|
| Eski, sabit eşik 0,15 | 1128 | 1978 | 24 | 3670 | 0,363 | 0,979 | 0,530 | 691/1360 |
| Eski, eşik CV | 1102 | 122 | 50 | 5526 | 0,900 | 0,957 | 0,928 | 1234/1360 |
| **Gri, eşik CV** | 1152 | 0 | 0 | 5648 | 1,000 | 1,000 | **1,000** | 1360/1360 |
| SVM, özet | 1149 | 3 | 3 | 5645 | 0,997 | 0,997 | 0,997 | 1354/1360 |
| SVM, yama | 1147 | 5 | 5 | 5643 | 0,996 | 0,996 | 0,996 | 1351/1360 |
| Random Forest, özet | 1152 | 0 | 0 | 5648 | 1,000 | 1,000 | 1,000 | 1360/1360 |
| Random Forest, yama | 1150 | 1 | 2 | 5647 | 0,999 | 0,998 | 0,999 | 1357/1360 |

SVM/RF: leave-one-form-out, her fold'da yalnızca diğer 13 formla eğitim,
hiperparametreler önceden sabit (SVM: RBF, C=1, gamma="scale",
`class_weight="balanced"`; RF: 300 ağaç, `class_weight="balanced"`,
`random_state=0`). "Özet" 12 sayılık özellik kümesi, "yama" 16×16 gri
baloncuk yamasıdır. CV'de seçilen eşikler 0,128–0,14 aralığındadır.

### Çözünürlük normalizasyonu: önce / sonra

Normalizasyon öncesi sonuçlar `results/once_cozunurluk/` içindedir. Öncesinde
gölge fotoğraflarının 8'inde (20A–20H) köşe bulunamıyor (köşe kareleri
3024×4032 görüntüde 47–55 piksel, kod en çok 32/36 piksel arıyordu), 5
fotoğrafta ise yanlış dörtgen seçiliyordu. Yanlış okunan fotoğraflar CV
eşiğini de bozdu (0,21–0,39).

| Kapsam | Önce: foto | Önce: F1 | Önce: soru tam eşleşme | Sonra: foto | Sonra: F1 | Sonra: soru tam eşleşme |
|---|---|---|---|---|---|---|
| **Genel** | 48 | 0,858 | 1012/1200 | 56 | **1,000** | 1360/1360 |
| lamba_duz | 14 | 0,913 | 299/340 | 14 | 1,000 | 340/340 |
| gun_duz | 14 | 0,984 | 331/340 | 14 | 1,000 | 340/340 |
| egik | 14 | 0,966 | 321/340 | 14 | 1,000 | 340/340 |
| golge | 6 | 0,329 | 61/180 | 14 | 1,000 | 340/340 |

Önceki 48 fotoğraflık sayıda 8 gölge fotoğrafı değerlendirme dışıydı; iki
satır aynı fotoğraf kümesi üzerinde değildir. Normalizasyon sonrası CV eşikleri
tekrar 0,128–0,14 aralığına döndü; köşe bulunamayan fotoğraf kalmadı.
`errors.csv` yalnızca başlık satırı içerir (hata yok).

## Sınırlar

Sonuçları **iyimser** okuyun; kesin başarı iddiası yoktur.

- **Veri küçük:** 14 form, tek kişi, tek telefon, tek kâğıt/kalem. Başka
  telefon, kâğıt, kalem, ışık veya form düzeni için başarı bilinmiyor.
- **Ayarlar aynı veri üzerinde seçildi:** ızgara arama yarıçapı
  (`ROW_SEARCH`), ±2 piksel tolerans, iç disk yarıçapı, gri skor ve eşik bu
  fotoğraflar üzerinde seçildi. Leave-one-form-out CV yalnızca **eşiği**
  dışarıda bırakır, diğer ayarları değil. `ROW_SEARCH` bazı hatalar görüldükten
  sonra genişletildi.
- **Çözünürlük normalizasyonu gölge sonuçlarını gördükten sonra eklendi:**
  gerçek gölge fotoğrafları ilk okumada başarısız olunca eklendi
  (`MAX_LONG_SIDE = 1600` değeri gölge fotoğraflarına bakılarak ayarlanmadı,
  diğer koşulların ortak çözünürlüğüne göre sabitlendi). Bu yüzden gölge
  sonuçları tam bağımsız bir sınav değildir.
- **Aynı kâğıt 4 kez çekildi:** her formun 4 fotoğrafı aynı baloncuklara
  bakar, hatalar bağımsız değildir; etkin örnek sayısı 56 değil, 14 forma
  yakındır.
- **Sınıflar dengesiz:** baloncukların yaklaşık %83'ü boştur (6800 baloncuğun
  5648'i boş, 1152'si işaretli); doğruluk (accuracy) yanıltıcıdır,
  kesinlik/duyarlılık/F1 esas alınmalıdır. Yarım doldurulmuş işaretler ve
  gölgenin işaret kenarına denk geldiği zor durumlar sistematik olarak
  test edilmedi.
- **`FORM_SHAPE_SPLIT = 1.37` bu veriden seçildi:** 30 soruluk formlar için
  1,066–1,313, 20 soruluk için 1,439–1,762 aralığı ölçüldü.
- **13 `lamba_duz` fotoğrafı küçültüldü** (1760×2274 ve 2460×2560): normalizasyon
  onları da etkiledi, çok küçük farklar oluştu (ölçülen köşe kayması ≤0,9 piksel,
  skor farkı ≤0,056) ve hepsi doğru okunmaya devam etti. Uzun kenarı ≤1600
  olan 28 fotoğrafta köşe noktaları ve skorlar birebir aynı kaldı.
- **Sentetik 20 soruluk form küçültülüp büyütülüyor:** standart form 1240×1754
  olduğundan (>1600) `rectify` sırasında hafifçe bulanıyor (ortalama piksel
  farkı 2,06 gri seviye); okuma etkilenmiyor (20/20).
- **Sessiz yanlış dörtgen:** normalizasyondan önce 5 fotoğrafta köşe kodu hata
  vermeden yanlış dörtgen seçti ve okuma bozuldu. Normalizasyon bu veri
  setinde sorunu gidermiş görünüyor, ancak **hâlâ bir doğrulama kontrolü
  yoktur**; başka bir fotoğrafta aynı sessiz hata yeniden olabilir.
- **SVM/RF "özet" kümesi gri skoru içerir:** bu yüzden gri eşikten bağımsız
  kanıt değildir. Bağımsız karşılaştırma "yama" kümesidir. Makine öğrenmesi gri
  eşiğe üstünlük sağlamadı.
- **Gri yöntem varsayılan değildir:** `run_exam.py`'de gerçek fotoğraflar için
  `--method gri` açıkça verilmelidir. Varsayılan `sabit` yöntem sentetik
  formlar içindir ve fotoğraflarda zayıftır. Sonuç görselindeki açıklama
  yazıları form düzeninin sabit konumuna yazılır; eğik fotoğrafta birkaç
  piksel kayabilir.
- **`30F_lamba_duz`'un ilk çekimi** veri dışıdır ve okunmaz.

## Gelecek çalışma

- **Köşe doğrulama kontrolü** (uygulanmadı): sessiz yanlış dörtgeni yakalamak
  için (1) köşe karesi boyutu çözünürlük normalizasyonundan sonra beklenen
  aralıkta mı, (2) boy/en oranı form tipine ve düz/eğik moda göre beklenen
  aralıkta mı (bu veride 20 soruluk 1,43–1,77; 30 soruluk 1,05–1,32), (3)
  düzeltmeden sonra basılı baloncuk halkalarının ızgara uyumu (`fit_grid`
  karşıtlık skoru) asgari bir değerin üstünde mi. Kontrol başarısızsa
  `CornersNotFound` benzeri bir hata verilmeli.
- Farklı telefon, kâğıt, kalem, aydınlatma ve yarım doldurulmuş işaretlerle
  yeni, bağımsız bir test kümesi toplamak.
- Çözünürlük sınırını (1600) ve form şekli eşiğini bağımsız veriyle yeniden
  sınamak.
