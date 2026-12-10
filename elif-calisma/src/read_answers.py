
import cv2
import json
import numpy as np
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

IMAGE_PATH = PROJECT_DIR / "data" / "input" / "optik_form_coklu_test.png"
KEY_PATH = PROJECT_DIR / "answer_key.json"

# Formu yükle
image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Form bulunamadı: {IMAGE_PATH}")

# Gri tonlama ve eşikleme
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

_, binary = cv2.threshold(
    gray, 160, 255, cv2.THRESH_BINARY_INV
)

# Cevap anahtarını yükle
with open(KEY_PATH, "r", encoding="utf-8") as file:
    answer_key = json.load(file)

letters = ["A", "B", "C", "D", "E"]

# Optik form koordinatları
option_start_x = 350
option_gap = 145
row_start_y = 310
row_gap = 67
sample_radius = 12

detected_answers = {}
annotated = image.copy()

# İşaretleme tespit eşiği
MARK_THRESHOLD = 0.15

# Her soruyu analiz et
for question in range(1, 21):
    y = row_start_y + (question - 1) * row_gap
    darkness_scores = {}

    for j, letter in enumerate(letters):
        x = option_start_x + j * option_gap

        roi = binary[
            y - sample_radius:y + sample_radius + 1,
            x - sample_radius:x + sample_radius + 1
        ]

        if roi.size == 0:
            raise ValueError(
                f"{question}. soru için görüntü alanı bulunamadı."
            )

        darkness_scores[letter] = (
            np.count_nonzero(roi) / roi.size
        )

    # İşaretli olduğu düşünülen seçenekleri bul
    marked_letters = [
        letter
        for letter, score in darkness_scores.items()
        if score >= MARK_THRESHOLD
    ]

    # Sorunun durumunu belirle
    if len(marked_letters) == 0:
        detected_answers[str(question)] = None
        result_text = "BOS"
        color = (0, 165, 255)

    elif len(marked_letters) > 1:
        detected_answers[str(question)] = (
            "Çoklu: " + ", ".join(marked_letters)
        )
        result_text = "COKLU"
        color = (0, 0, 255)

    else:
        detected_answers[str(question)] = marked_letters[0]
        result_text = marked_letters[0]
        color = (0, 180, 0)

    # Sonucu görsel üzerinde göster
    cv2.putText(
        annotated,
        result_text,
        (1050, y + 7),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        color,
        2
    )

# Cevapları cevap anahtarıyla karşılaştır
correct = 0
wrong = 0
blank = 0
multiple = 0

for question, detected in detected_answers.items():
    expected = answer_key[question]

    if detected is None:
        blank += 1

    elif isinstance(detected, str) and detected.startswith("Çoklu:"):
        multiple += 1

    elif detected == expected:
        correct += 1

    else:
        wrong += 1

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
