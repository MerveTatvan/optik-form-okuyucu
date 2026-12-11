
import cv2
import json
from pathlib import Path

import omr

PROJECT_DIR = Path(__file__).resolve().parent.parent

IMAGE_PATH = PROJECT_DIR / "data" / "input" / "optik_form_coklu_test.png"
KEY_PATH = PROJECT_DIR / "answer_key.json"

# Bu betik 20 soruluk formu okur; okuma kodu omr.py içindedir
FORM = 20

# Formu yükle
image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Form bulunamadı: {IMAGE_PATH}")

# Cevap anahtarını yükle
with open(KEY_PATH, "r", encoding="utf-8") as file:
    answer_key = json.load(file)

# Her soruyu analiz et
detected_answers = omr.read_marks(
    image, FORM, range(1, omr.LAYOUTS[FORM]["questions"] + 1)
)
annotated = omr.annotate(
    image, FORM, detected_answers, omr.LAYOUTS[FORM]["result_x"]
)

# Cevapları cevap anahtarıyla karşılaştır
result = omr.grade(detected_answers, answer_key)
correct = result["correct"]
wrong = result["wrong"]
blank = result["blank"]
multiple = result["multiple"]

# Her soru 5 puan; yalnızca doğru cevaplar puan kazandırır
score = correct * 5

# Sonuç klasörünü oluştur
output_dir = PROJECT_DIR / "data" / "output"
output_dir.mkdir(parents=True, exist_ok=True)

# Tespit edilen cevapları JSON olarak kaydet
with open(
    output_dir / "detected_answers.json",
    "w",
    encoding="utf-8"
) as file:
    json.dump(
        detected_answers,
        file,
        ensure_ascii=False,
        indent=2
    )

# Açıklamalı görseli kaydet
annotated_path = output_dir / "annotated_results.png"

if not cv2.imwrite(str(annotated_path), annotated):
    raise OSError("Sonuç görseli kaydedilemedi.")

# Sonuçları ekrana yazdır
print("\n--- OPTİK FORM SONUÇLARI ---")

for question, answer in detected_answers.items():
    print(f"Soru {question:>2}: {answer if answer is not None else 'Boş'}")

print("\n--- PUANLAMA ---")
print(f"Doğru: {correct}")
print(f"Yanlış: {wrong}")
print(f"Boş: {blank}")
print(f"Çoklu işaretleme: {multiple}")
print(f"Puan: {score}/100")

print("\nSonuçlar data/output klasörüne kaydedildi.")
