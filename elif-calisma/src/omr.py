"""Optik form düzenleri, perspektif düzeltme, okuma ve puanlama."""
import cv2
import numpy as np

LETTERS = ["A", "B", "C", "D", "E"]

MARKER_THRESHOLD = 80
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
        "width": 1240, "height": 1754, "marker_center": 45,
        "option_x": [350, 495, 640, 785, 930], "section_offset": 0,
        "rows": 20, "row_start_y": 310, "row_gap": 67,
        "result_x": [1050],
    },
    30: {
        "width": 1500, "height": 1600, "marker_center": 50,
        "option_x": [430, 510, 590, 670, 750], "section_offset": 650,
        "rows": 15, "row_start_y": 330, "row_gap": 72,
        "result_x": [778, 1428],
    },
}


def find_marker_centers(image):
    """Dört köşe karesinin merkezlerini TL, TR, BR, BL sırasıyla döndürür."""
    height, width = image.shape[:2]

    # Görüntüyü siyah-beyaz yap
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(
        gray, MARKER_THRESHOLD, 255, cv2.THRESH_BINARY_INV
    )

    # Dış konturları bul
    contours, _ = cv2.findContours(
        binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    candidates = []

    for contour in contours:
        area = cv2.contourArea(contour)

        # Görüntü boyutuna göre olası kare işaretleri filtrele
        if not (width * height * 0.0001 <= area <= width * height * 0.003):
            continue

        perimeter = cv2.arcLength(contour, True)
        if perimeter == 0:
            continue

        approx = cv2.approxPolyDP(contour, 0.04 * perimeter, True)

        if len(approx) != 4:
            continue

        x, y, w, h = cv2.boundingRect(approx)
        ratio = w / h

        if 0.8 <= ratio <= 1.2:
            # İlk ve son pikselin ortası (w / 2 yarım piksel kaydırır)
            center_x = x + (w - 1) / 2
            center_y = y + (h - 1) / 2
            candidates.append((center_x, center_y))

    # Dört görüntü köşesine en yakın kare adayını seç
    corner_zones = {
        "TL": (0, 0),
        "TR": (width, 0),
        "BR": (width, height),
        "BL": (0, height),
    }

    selected = []

    for name, (corner_x, corner_y) in corner_zones.items():
        possible = []

        for cx, cy in candidates:
            near_x = (
                cx < width * 0.3 if corner_x == 0 else cx > width * 0.7
            )
            near_y = (
                cy < height * 0.3 if corner_y == 0 else cy > height * 0.7
            )

            if near_x and near_y:
                possible.append((cx, cy))

        if not possible:
            raise ValueError(
                f"{name} köşesinde kare işareti bulunamadı."
            )

        selected.append(min(
            possible,
            key=lambda p: (p[0] - corner_x) ** 2 + (p[1] - corner_y) ** 2
        ))

    return np.array(selected, dtype=np.float32)


def _marker_ratio(layout):
    """Köşe işaretlerinin oluşturduğu dikdörtgenin en / boy oranı."""
    margin = layout["marker_center"]
    return (
        (layout["width"] - 2 * margin) / (layout["height"] - 2 * margin)
    )


def _check_form_shape(points, form):
    """Görseldeki işaret dizilimi başka bir forma daha çok benziyorsa durur."""
    top_left, top_right, bottom_right, bottom_left = points

    horizontal = (
        np.linalg.norm(top_right - top_left)
        + np.linalg.norm(bottom_right - bottom_left)
    )
    vertical = (
        np.linalg.norm(bottom_left - top_left)
        + np.linalg.norm(bottom_right - top_right)
    )
    ratio = horizontal / vertical

    closest = min(
        LAYOUTS,
        key=lambda f: abs(np.log(ratio / _marker_ratio(LAYOUTS[f])))
    )

    if closest != form:
        raise ValueError(
            f"Görsel {form} soruluk forma benzemiyor; "
            f"{closest} soruluk forma daha yakın."
        )


def rectify(image, form):
    """Formun perspektifini düzeltip standart boyuta getirir."""
    layout = LAYOUTS[form]
    width, height = layout["width"], layout["height"]
    margin = layout["marker_center"]

    # Kaynak noktaları: bulunan karelerin merkezleri
    source_points = find_marker_centers(image)
    _check_form_shape(source_points, form)

    # Hedef noktaları: standart formun dört köşesindeki işaret merkezleri
    target_points = np.array([
        [margin, margin],
        [width - margin, margin],
        [width - margin, height - margin],
        [margin, height - margin],
    ], dtype=np.float32)

    # Perspektif dönüşümünü hesapla
    matrix = cv2.getPerspectiveTransform(source_points, target_points)

    return cv2.warpPerspective(
        image, matrix, (width, height),
        borderValue=(255, 255, 255)
    )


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
