
from pathlib import Path
import json
import cv2
import numpy as np

PROJECT_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = PROJECT_DIR / "data" / "input"

WIDTH, HEIGHT = 1500, 1600
QUESTION_COUNT = 30
OPTIONS = ["A", "B", "C", "D", "E"]

OPTION_X = [430, 510, 590, 670, 750]
SECTION_OFFSET = 650
START_Y = 330
ROW_GAP = 72
RADIUS = 18
# Soru numarasının, sütundaki A baloncuğunun merkezine uzaklığı
LABEL_GAP = 70

# Dengeli örnek cevap anahtarı
answers = list("ACBED" * 6)
ANSWER_KEY = {
    str(q): answers[q - 1]
    for q in range(1, QUESTION_COUNT + 1)
}


def create_form():
    image = np.full(
        (HEIGHT, WIDTH, 3), 255, dtype=np.uint8
    )

    cv2.putText(
        image, "OPTIK CEVAP FORMU",
        (100, 90), cv2.FONT_HERSHEY_SIMPLEX,
        1.4, (0, 0, 0), 3, cv2.LINE_AA
    )

    cv2.putText(
        image, "30 SORU - 5 SECENEK",
        (100, 135), cv2.FONT_HERSHEY_SIMPLEX,
        0.7, (0, 0, 0), 2, cv2.LINE_AA
    )

    cv2.putText(
        image, "AD SOYAD:",
        (100, 200), cv2.FONT_HERSHEY_SIMPLEX,
        0.65, (0, 0, 0), 2, cv2.LINE_AA
    )
    cv2.line(image, (260, 205), (650, 205), (0, 0, 0), 1)

    cv2.putText(
        image, "OGRENCI NO:",
        (750, 200), cv2.FONT_HERSHEY_SIMPLEX,
        0.65, (0, 0, 0), 2, cv2.LINE_AA
    )
    cv2.line(image, (930, 205), (1250, 205), (0, 0, 0), 1)

    # Köşe referans kareleri
    for x, y in [
        (35, 35), (WIDTH - 65, 35),
        (35, HEIGHT - 65), (WIDTH - 65, HEIGHT - 65)
    ]:
        cv2.rectangle(
            image, (x, y), (x + 30, y + 30),
            (0, 0, 0), -1
        )

    # İki sütun, her sütunda 15 soru
    for q in range(1, QUESTION_COUNT + 1):
        section = 0 if q <= 15 else 1
        row = (q - 1) % 15
        offset = section * SECTION_OFFSET
        y = START_Y + row * ROW_GAP

        cv2.putText(
            image, f"{q:02d}",
            (OPTION_X[0] - LABEL_GAP + offset, y + 7),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55, (0, 0, 0), 2, cv2.LINE_AA
        )

        for i, option in enumerate(OPTIONS):
            x = OPTION_X[i] + offset

            if q == (1 if section == 0 else 16):
                cv2.putText(
                    image, option, (x - 8, 285),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, (0, 0, 0), 2, cv2.LINE_AA
                )

            cv2.circle(
                image, (x, y), RADIUS,
                (0, 0, 0), 2, cv2.LINE_AA
            )

    return image


def fill_answer(image, question, option):
    q = int(question)
    section = 0 if q <= 15 else 1
    row = (q - 1) % 15

    x = OPTION_X[OPTIONS.index(option)]
    x += section * SECTION_OFFSET
    y = START_Y + row * ROW_GAP

    cv2.circle(
        image, (x, y), RADIUS - 4,
        (25, 25, 25), -1, cv2.LINE_AA
    )


def save_image(image, filename):
    path = INPUT_DIR / filename

    if not cv2.imwrite(str(path), image):
        raise RuntimeError(f"Görsel kaydedilemedi: {path}")

    print(f"Oluşturuldu: {path.name}")


def main():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Boş form
    blank = create_form()
    save_image(blank, "omr_blank_30q.png")

    # 2. Cevapları doldurulmuş form
    filled = blank.copy()

    for question, option in ANSWER_KEY.items():
        fill_answer(filled, question, option)

    save_image(filled, "omr_filled_30q.png")

    # 3. Test formu: 5. soru boş, 9. soru çoklu işaretli
    test = filled.copy()

    # 5. sorunun tüm baloncuklarını temizle
    q = 5
    y = START_Y + (q - 1) * ROW_GAP

    for x in OPTION_X:
        cv2.circle(
            test, (x, y), RADIUS + 2,
            (255, 255, 255), -1
        )
        cv2.circle(
            test, (x, y), RADIUS,
            (0, 0, 0), 2, cv2.LINE_AA
        )

    # 9. soruya ikinci bir cevap ekle
    q = 9
    extra = "E" if ANSWER_KEY[str(q)] != "E" else "A"
    fill_answer(test, q, extra)

    save_image(test, "omr_test_blank_multiple_30q.png")

    # Cevap anahtarını JSON olarak kaydet
    key_path = INPUT_DIR / "omr_answer_key_30q.json"
    key_path.write_text(
        json.dumps(ANSWER_KEY, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"Oluşturuldu: {key_path.name}")
    print("\nÖrnek optik formlar hazır!")


if __name__ == "__main__":
    main()
