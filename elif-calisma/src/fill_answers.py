
import cv2
import json
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

FORM_PATH = PROJECT_DIR / "data" / "input" / "optik_form_bos.png"
OUTPUT_PATH = PROJECT_DIR / "data" / "input" / "optik_form_isaretli.png"
KEY_PATH = PROJECT_DIR / "answer_key.json"

# Formu ve cevap anahtarını yükle
image = cv2.imread(str(FORM_PATH))

if image is None:
    raise FileNotFoundError(f"Form bulunamadı: {FORM_PATH}")

with open(KEY_PATH, "r", encoding="utf-8") as file:
    answers = json.load(file)

letters = ["A", "B", "C", "D", "E"]

# generate_form.py dosyasındaki koordinatlarla aynı olmalı
option_start_x = 350
option_gap = 145
row_start_y = 310
row_gap = 67
radius = 23

for question_str, answer in answers.items():
    question = int(question_str)

    if answer not in letters:
        raise ValueError(f"Geçersiz cevap: {question} -> {answer}")

    x = option_start_x + letters.index(answer) * option_gap
    y = row_start_y + (question - 1) * row_gap

    # Doğru şıkkın dairesini siyah doldur
    cv2.circle(image, (x, y), radius - 5, (0, 0, 0), -1)

success = cv2.imwrite(str(OUTPUT_PATH), image)

if not success:
    raise RuntimeError("İşaretli form kaydedilemedi.")

print("İşaretli örnek form oluşturuldu.")
print(f"Dosya: {OUTPUT_PATH}")
print(f"İşaretlenen soru sayısı: {len(answers)}")
