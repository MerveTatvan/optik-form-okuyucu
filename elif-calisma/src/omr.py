"""Optik form düzenleri, perspektif düzeltme, okuma ve puanlama."""
import cv2
import numpy as np

LETTERS = ["A", "B", "C", "D", "E"]

BINARY_THRESHOLD = 160
SAMPLE_RADIUS = 12
MARK_THRESHOLD = 0.15

# Form düzenleri (soru sayısına göre).
# 20 soruluk form generate_form.py, 30 soruluk form
# create_omr_samples.py ile aynı olmalı.
# marker_center: köşe karesi merkezinin sayfa kenarına uzaklığı.
# result_x: her sütunda sonuç yazısının x konumu.
LAYOUTS = {
    20: {
        "questions": 20,
        "width": 1240, "height": 1754, "marker_center": 45,
        "option_x": [350, 495, 640, 785, 930], "section_offset": 0,
        "rows": 20, "row_start_y": 310, "row_gap": 67,
        "result_x": [1050],
    },
    30: {
        "questions": 30,
        "width": 1500, "height": 1600, "marker_center": 50,
        "option_x": [430, 510, 590, 670, 750], "section_offset": 650,
        "rows": 15, "row_start_y": 330, "row_gap": 72,
        "result_x": [778, 1428],
    },
}


def check_key_length(form, question_count):
    """Cevap anahtarının soru sayısı form tipine eşit değilse hata verir."""
    expected = LAYOUTS[form]["questions"]

    if question_count != expected:
        raise ValueError(
            f"Cevap anahtarında {question_count} soru var; "
            f"{expected} soruluk form için {expected} soru olmalı."
        )


# Düzeltilmiş görüntüdeki köşe karelerinin kenar-boy (boy / en) oranı
# 20 soruluk formda (1754 - 90) / (1240 - 90) = 1,447, 30 soruluk formda
# (1600 - 100) / (1500 - 100) = 1,071'dir. Eğik çekimde oran büyür.
# 55 gerçek fotoğrafta ölçülen aralıklar:
#   30 soru: 1,066 - 1,313   (düz ve eğik)
#   20 soru: 1,439 - 1,762   (düz ve eğik)
# İki aralık arasındaki boşluğun ortası yaklaşık 1,37'dir; bundan küçükse
# görüntü 30, büyükse 20 soruluk forma aittir. (Oranın tersini
# kullanıp en yakın tasarım oranını seçmek eğik 30 soruluk fotoğrafların
# 6'sından 5'ini yanlışlıkla 20 soruluk sayıyordu.)
FORM_SHAPE_SPLIT = 1.37


def _check_form_shape(points, form):
    """Köşe dizilimi başka bir forma ait görünüyorsa hata verir."""
    top_left, top_right, bottom_right, bottom_left = points

    horizontal = (
        np.linalg.norm(top_right - top_left)
        + np.linalg.norm(bottom_right - bottom_left)
    )
    vertical = (
        np.linalg.norm(bottom_left - top_left)
        + np.linalg.norm(bottom_right - top_right)
    )
    ratio = vertical / horizontal
    looks_like = 30 if ratio < FORM_SHAPE_SPLIT else 20

    if looks_like != form:
        raise ValueError(
            f"Görsel {form} soruluk forma benzemiyor; "
            f"{looks_like} soruluk forma daha yakın (boy/en oranı {ratio:.2f})."
        )


# Genel ad (run_exam.py gibi dış çağıranlar için); eski özel ad da kalır.
check_form_shape = _check_form_shape


def warp_to_form(image, points, form, border_mode=cv2.BORDER_CONSTANT):
    """Dört köşe merkezini (TL, TR, BR, BL) standart form boyutuna oturtur.

    points piksel merkezi koordinatlarında olmalıdır.
    """
    layout = LAYOUTS[form]
    width, height = layout["width"], layout["height"]
    margin = layout["marker_center"]

    # Hedef noktaları: standart formun dört köşesindeki işaret merkezleri
    target_points = np.array([
        [margin, margin],
        [width - margin, margin],
        [width - margin, height - margin],
        [margin, height - margin],
    ], dtype=np.float32)

    # Perspektif dönüşümünü hesapla
    matrix = cv2.getPerspectiveTransform(
        np.asarray(points, dtype=np.float32), target_points
    )

    return cv2.warpPerspective(
        image, matrix, (width, height),
        borderMode=border_mode, borderValue=(255, 255, 255)
    )


def rectify(image, form):
    """Formun perspektifini düzeltip standart boyuta getirir.

    Köşe bulunamazsa corners.CornersNotFound (bir ValueError) fırlatır.
    """
    import corners  # corners, omr.LAYOUTS'u kullandığı için burada içe aktarılır

    result = corners.find_corners(image, form)
    _check_form_shape(result.points, form)

    # corners kare sınırının merkezini kenar koordinatında verir (x + w / 2);
    # OpenCV piksel merkezi kullandığından yarım piksel çıkarılır.
    return warp_to_form(result.image, result.points - 0.5, form)


def _question_position(layout, question):
    """Sorunun sütun numarasını ve satırının y konumunu döndürür."""
    section = 0 if question <= layout["rows"] else 1
    row = (question - 1) % layout["rows"]
    return section, layout["row_start_y"] + row * layout["row_gap"]


def read_marks(image, form, question_numbers):
    """Her soru için işaretli şıkkı, boşu (None) veya çoklu işareti bulur."""
    layout = LAYOUTS[form]

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(
        gray, BINARY_THRESHOLD, 255, cv2.THRESH_BINARY_INV
    )

    detected_answers = {}

    for question in question_numbers:
        section, y = _question_position(layout, question)
        offset = section * layout["section_offset"]
        marked = []

        for index, letter in enumerate(LETTERS):
            x = layout["option_x"][index] + offset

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

            if np.count_nonzero(roi) / roi.size >= MARK_THRESHOLD:
                marked.append(letter)

        if len(marked) == 0:
            detected_answers[str(question)] = None
        elif len(marked) > 1:
            detected_answers[str(question)] = "Çoklu: " + ", ".join(marked)
        else:
            detected_answers[str(question)] = marked[0]

    return detected_answers


def annotate(image, form, detected_answers, result_x):
    """Okunan sonuçları görselin bir kopyasına yazar."""
    layout = LAYOUTS[form]
    annotated = image.copy()

    for question, detected in detected_answers.items():
        section, y = _question_position(layout, int(question))

        if detected is None:
            text, color = "BOS", (0, 165, 255)
        elif detected.startswith("Çoklu:"):
            text, color = "COKLU", (0, 0, 255)
        else:
            text, color = detected, (0, 180, 0)

        cv2.putText(
            annotated, text, (result_x[section], y + 7),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2
        )

    return annotated


def grade(detected_answers, answer_key):
    """Doğru, yanlış, boş, çoklu sayıları ile 100 üzerinden puanı döndürür."""
    result = {"correct": 0, "wrong": 0, "blank": 0, "multiple": 0}

    for question, detected in detected_answers.items():
        if detected is None:
            result["blank"] += 1
        elif detected.startswith("Çoklu:"):
            result["multiple"] += 1
        elif detected == answer_key[question]:
            result["correct"] += 1
        else:
            result["wrong"] += 1

    result["score"] = result["correct"] * (100 / len(answer_key))
    return result
