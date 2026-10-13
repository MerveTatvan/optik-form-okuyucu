
import cv2
import json
import numpy as np
import tkinter as tk
from tkinter import filedialog
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "data" / "output"

LETTERS = ["A", "B", "C", "D", "E"]

# Şimdilik kendi oluşturduğumuz optik form şablonunun koordinatları
OPTION_X = [430, 510, 590, 670, 750]
SECTION_OFFSET = 650
ROW_START_Y = 330
ROW_GAP = 72
SAMPLE_RADIUS = 12
MARK_THRESHOLD = 0.15


def choose_file(title, filetypes):
    """Kullanıcının bilgisayarından dosya seçmesini sağlar."""
    return filedialog.askopenfilename(
        title=title,
        filetypes=filetypes
    )


def main():
    root = tk.Tk()
    root.withdraw()

    print("\n=== OPTİK FORM OKUMA SİSTEMİ ===")
    print("Önce sınav görselini, sonra cevap anahtarını seç.")

    image_path = choose_file(
        "Öğrenci optik formunu seç",
        [
            ("Görüntü dosyaları", "*.png *.jpg *.jpeg *.bmp"),
            ("Tüm dosyalar", "*.*")
        ]
    )

    if not image_path:
        print("Sınav görseli seçilmedi. İşlem iptal edildi.")
        root.destroy()
        return

    key_path = choose_file(
        "Cevap anahtarını seç",
        [
            ("JSON dosyaları", "*.json"),
            ("Tüm dosyalar", "*.*")
        ]
    )

    if not key_path:
        print("Cevap anahtarı seçilmedi. İşlem iptal edildi.")
        root.destroy()
        return

    root.destroy()

    # Cevap anahtarını oku
    try:
        with open(key_path, "r", encoding="utf-8") as file:
            answer_key = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"Cevap anahtarı okunamadı: {error}"
        ) from error

    if not isinstance(answer_key, dict) or not answer_key:
        raise ValueError("Cevap anahtarı boş veya geçersiz.")

    # Soru numaralarını ve cevapları kontrol et
    try:
        question_numbers = sorted(
            int(question) for question in answer_key
        )
    except (ValueError, TypeError) as error:
        raise ValueError(
            "Cevap anahtarındaki soru numaraları sayısal olmalı."
        ) from error

    expected_numbers = list(range(1, len(question_numbers) + 1))

    if question_numbers != expected_numbers:
        raise ValueError(
            "Soru numaraları 1'den başlayarak sıralı olmalı."
        )

    answer_key = {
        str(int(question)): str(answer).strip().upper()
        for question, answer in answer_key.items()
    }

    for question, answer in answer_key.items():
        if answer not in LETTERS:
            raise ValueError(
                f"{question}. sorunun cevabı A, B, C, D veya E olmalı."
            )

    # Sınav görselini yükle
    image = cv2.imread(image_path)

    if image is None:
        raise ValueError("Seçilen sınav görseli okunamadı.")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    _, binary = cv2.threshold(
        gray, 160, 255, cv2.THRESH_BINARY_INV
    )

    detected_answers = {}
    annotated = image.copy()

    # Her sorunun seçeneklerini analiz et

    # Her sorunun seçeneklerini analiz et
    for question in question_numbers:
        section = 0 if question <= 15 else 1
        row = (question - 1) % 15

        offset = section * SECTION_OFFSET
        y = ROW_START_Y + row * ROW_GAP
        darkness_scores = {}

        for index, letter in enumerate(LETTERS):
            x = OPTION_X[index] + offset

            x1 = x - SAMPLE_RADIUS
            x2 = x + SAMPLE_RADIUS + 1
            y1 = y - SAMPLE_RADIUS
            y2 = y + SAMPLE_RADIUS + 1

            if (
                x1 < 0 or y1 < 0
                or x2 > binary.shape[1]
                or y2 > binary.shape[0]
            ):
                raise ValueError(
                    f"{question}. soru için görüntü alanı dışında kalındı."
                )

            roi = binary[y1:y2, x1:x2]
            darkness_scores[letter] = (
                np.count_nonzero(roi) / roi.size
            )

        marked = [
            letter
            for letter, score in darkness_scores.items()
            if score >= MARK_THRESHOLD
        ]

        if len(marked) == 0:
            detected_answers[str(question)] = None
            display_text = "BOS"
            color = (0, 165, 255)

        elif len(marked) > 1:
            detected_answers[str(question)] = (
                "Çoklu: " + ", ".join(marked)
            )
            display_text = "COKLU"
            color = (0, 0, 255)

        else:
            detected_answers[str(question)] = marked[0]
            display_text = marked[0]
            color = (0, 180, 0)

        result_x = 1050 if section == 0 else 1350

        cv2.putText(
            annotated,
            display_text,
            (result_x, y + 7),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            2
        )

    # Cevap anahtarıyla karşılaştır ve puanla
    correct = 0
    wrong = 0
    blank = 0
    multiple = 0

    for question, detected in detected_answers.items():
        expected = answer_key[question]

        if detected is None:
            blank += 1
        elif detected.startswith("Çoklu:"):
            multiple += 1
        elif detected == expected:
            correct += 1
        else:
            wrong += 1

    total_questions = len(answer_key)
    score = correct * (100 / total_questions)

    # Sonuç dosyalarını kaydet
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(
        OUTPUT_DIR / "detected_answers.json",
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            detected_answers,
            file,
            ensure_ascii=False,
            indent=2
        )

    annotated_path = OUTPUT_DIR / "annotated_results.png"

    if not cv2.imwrite(str(annotated_path), annotated):
        raise OSError("Sonuç görseli kaydedilemedi.")

    # Sonuç raporu
    print("\n=== SINAV SONUÇLARI ===")

    for question, detected in detected_answers.items():
        expected = answer_key[question]
        answer_text = detected if detected is not None else "Boş"

        print(
            f"Soru {question:>2}: "
            f"Öğrenci={answer_text} | Anahtar={expected}"
        )

    print("\n=== PUANLAMA ===")
    print(f"Toplam soru: {total_questions}")
    print(f"Doğru: {correct}")
    print(f"Yanlış: {wrong}")
    print(f"Boş: {blank}")
    print(f"Çoklu işaretleme: {multiple}")
    print(f"Puan: {score:.2f}/100")

    print("\nSonuç dosyaları:")
    print(OUTPUT_DIR / "detected_answers.json")
    print(annotated_path)


if __name__ == "__main__":
    main()
