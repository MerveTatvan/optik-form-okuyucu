"""Fotoğraftan baloncuk okuma: düzeltme, ızgara hizalama ve özellikler.

Akış:
1. rectify_photo: dört köşe karesiyle formu standart boyuta getirir.
2. fit_grid: yazdırılmış baloncuk halkalarına bakarak her baloncuğun
   gerçek merkezini bulur. Önce tüm ızgara, sonra her satır ayrı
   hizalanır (eğik çekimde düzeltmeden artakalan kayma 20 pikseli bulur).
3. bubble_scores: her baloncuk için "işaretli olma" skorları üretir.
"""
from collections import namedtuple

import cv2
import numpy as np

import corners
import omr

# Baloncuk çizgisinin (halka) yarıçapı, düzeltilmiş görüntü pikseli
RING_RADIUS = {20: 23, 30: 18}
# İç disk yarıçapı: halka çizgisine konum toleransı kadar mesafe kalmalı
INNER_RADIUS = {20: 13, 30: 9}

ANGLES = np.linspace(0, 2 * np.pi, 24, endpoint=False)
UNIT = np.stack([np.cos(ANGLES), np.sin(ANGLES)], 1)

# Satır hizalamasında arama yarıçapı (piksel). Komşu satır 67 piksel
# uzakta olduğundan 26 başka satıra kilitlenmeye yol açmaz; 12 değeri
# eğik çekilmiş bir 20 soruluk fotoğrafta (20F_egik) üst satırlara yetmedi.
ROW_SEARCH = 26
# Baloncuk başına konum toleransı (piksel). Satır hizalamasından sonra
# ±6 hafifçe zarar verdi (F1 0,983'e karşı 0,989), ±0 ve ±2 eşitti.
SHIFT_TOLERANCE = 2
SHIFT_STEP = 2

# Seçilen yöntem ve TEK eşik (koşula özel ayar yok). Karşılaştırma ve
# seçim gerekçesi scripts/compare_methods.py ile yeniden üretilebilir.
# Eşik, 55 fotoğraflık veride F1'in en yüksekten en fazla 0,005 düştüğü
# 0,065-0,21 platosunun ortasıdır; yani eşiğe duyarlılık düşüktür. Not:
# eşik ve bu parametreler aynı 55 fotoğraf üzerinde seçildi.
METHOD = "gri"
MARK_THRESHOLD = 0.14


def rectify_photo(image, form):
    """Fotoğrafı köşe karelerinden düzeltir. (düzeltilmiş, CornerResult)."""
    result = corners.find_corners(image, form)

    # Kare sınırı merkezi kenar koordinatında; piksel merkezine çevrilir
    rectified = omr.warp_to_form(
        result.image, result.points - 0.5, form, cv2.BORDER_REPLICATE
    )
    return rectified, result


def layout_centers(form):
    """Tasarım koordinatlarındaki baloncuk merkezleri: (soru, şık, 2)."""
    layout = omr.LAYOUTS[form]
    centers = np.zeros((layout["questions"], 5, 2), np.float32)

    for question in range(1, layout["questions"] + 1):
        section, y = omr._question_position(layout, question)
        offset = section * layout["section_offset"]

        for index, x in enumerate(layout["option_x"]):
            centers[question - 1, index] = (x + offset, y)

    return centers


def _dark_map(gray, sigma):
    return 255 - cv2.GaussianBlur(gray, (0, 0), sigma).astype(np.float32)


def _ring_contrast(dark, centers, radius):
    """Halka üzerindeki koyuluk - hemen dışındaki koyuluk (her merkez için)."""
    def sample(rad):
        points = np.rint(
            centers[..., None, :] + rad * UNIT
        ).astype(int)
        points[..., 0] = points[..., 0].clip(0, dark.shape[1] - 1)
        points[..., 1] = points[..., 1].clip(0, dark.shape[0] - 1)
        return dark[points[..., 1], points[..., 0]].mean(-1)

    return sample(radius) - sample(radius + 7)


def _grid_centers(form, params):
    """params = (xc, dx, yc, dy, bölüm farkı); xc, yc ızgaranın ortasıdır."""
    layout = omr.LAYOUTS[form]
    rows = layout["rows"]
    centers = np.zeros((layout["questions"], 5, 2), np.float32)

    for question in range(1, layout["questions"] + 1):
        section = 0 if question <= rows else 1
        row = (question - 1) % rows

        for index in range(5):
            centers[question - 1, index] = (
                params[0] + (index - 2) * params[1] + section * params[4],
                params[2] + (row - (rows - 1) / 2) * params[3],
            )

    return centers


def fit_grid(rectified, form, refine_rows=True):
    """Her baloncuğun gerçek merkezini bulur: (soru, şık, 2) dizisi."""
    gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY)
    fine = _dark_map(gray, 1.5)
    wide = _dark_map(gray, 3.0)
    radius = RING_RADIUS[form]
    layout = omr.LAYOUTS[form]
    rows = layout["rows"]

    def score(dark, params):
        return _ring_contrast(
            dark, _grid_centers(form, params), radius
        ).mean()

    params = np.array([
        layout["option_x"][2], layout["option_x"][1] - layout["option_x"][0],
        layout["row_start_y"] + (rows - 1) / 2 * layout["row_gap"],
        layout["row_gap"], layout["section_offset"],
    ], np.float64)

    # 1) Geniş çeviri taraması (büyük kaymaları yakalamak için)
    best = (-1e9, params)

    for shift_x in range(-48, 49, 3):
        for shift_y in range(-48, 49, 3):
            candidate = params.copy()
            candidate[0] += shift_x
            candidate[2] += shift_y
            value = score(wide, candidate)

            if value > best[0]:
                best = (value, candidate)

    # 2) Tüm parametreler için ince ayar
    params = best[1]
    best_value = score(fine, params)
    count = 5 if form == 30 else 4

    for step in (4, 2, 1, 0.5, 0.25):
        improved = True

        while improved:
            improved = False

            for k in range(count):
                for direction in (-step, step):
                    candidate = params.copy()
                    candidate[k] += direction
                    value = score(fine, candidate)

                    if value > best_value + 1e-6:
                        best_value, params, improved = value, candidate, True

    centers = _grid_centers(form, params)

    # 3) Her satırı (5 baloncuk) ortak kaymayla ayrıca hizala
    offsets = np.arange(-ROW_SEARCH, ROW_SEARCH + 1)
    grid_u, grid_v = np.meshgrid(offsets, offsets)

    for question in range(layout["questions"] if refine_rows else 0):
        shifted = (
            centers[question][:, None, None, :]
            + np.stack([grid_u, grid_v], -1)[None]
        )
        total = _ring_contrast(fine, shifted, radius).sum(0)
        row, column = np.unravel_index(np.argmax(total), total.shape)
        centers[question] += (offsets[column], offsets[row])

    return centers


def _disc_kernel(radius):
    size = 2 * radius + 1
    yy, xx = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    kernel = (xx ** 2 + yy ** 2 <= radius ** 2).astype(np.float32)
    return kernel / kernel.sum()


def _value_at(image_map, points):
    """Harita değerini (kenara sıkıştırarak) noktalarda okur."""
    x = np.rint(points[..., 0]).astype(int).clip(0, image_map.shape[1] - 1)
    y = np.rint(points[..., 1]).astype(int).clip(0, image_map.shape[0] - 1)
    return image_map[y, x]


def _paper_level(channel, centers, form, how):
    """Baloncuğun çevresindeki yerel kâğıt parlaklığı."""
    radius = RING_RADIUS[form]
    yy, xx = np.mgrid[-(radius + 14):radius + 15, -(radius + 14):radius + 15]
    distance = np.sqrt(xx ** 2 + yy ** 2)
    ring_mask = (distance >= radius + 6) & (distance <= radius + 14)
    offsets = np.stack([xx[ring_mask], yy[ring_mask]], 1)

    levels = np.zeros(len(centers), np.float32)

    for number, (cx, cy) in enumerate(centers):
        points = np.rint(offsets + (cx, cy)).astype(int)
        points[:, 0] = points[:, 0].clip(0, channel.shape[1] - 1)
        points[:, 1] = points[:, 1].clip(0, channel.shape[0] - 1)
        values = channel[points[:, 1], points[:, 0]]
        levels[number] = np.percentile(values, how)

    return np.maximum(levels, 1.0)


def bubble_scores(rectified, form, centers, tolerance=SHIFT_TOLERANCE):
    """Her baloncuk için işaretli olma skorları (yüksek = daha işaretli).

    Dönen sözlükteki her dizi (soru, şık) biçimindedir.
    tolerance: merkez çevresinde denenen en büyük kayma (piksel).
    """
    layout = omr.LAYOUTS[form]
    flat = centers.reshape(-1, 2)
    inner = INNER_RADIUS[form]

    bgr = rectified.astype(np.float32)
    gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY).astype(np.float32)
    green = bgr[:, :, 1]
    kernel = _disc_kernel(inner)

    gray_mean = cv2.filter2D(gray, -1, kernel, borderType=cv2.BORDER_REPLICATE)
    green_mean = cv2.filter2D(green, -1, kernel, borderType=cv2.BORDER_REPLICATE)

    # Yerel adaptif eşik: komşu piksellerin ortalamasından belirgin koyu mu?
    blurred = cv2.GaussianBlur(gray.astype(np.uint8), (5, 5), 0)
    adaptive = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY_INV, 51, 12
    ).astype(np.float32) / 255
    dark_fraction = cv2.filter2D(
        adaptive, -1, kernel, borderType=cv2.BORDER_REPLICATE
    )

    # Konum toleransı: ±SHIFT_TOLERANCE içindeki en uygun yerleşim
    steps = np.arange(-tolerance, tolerance + 1, SHIFT_STEP)
    shifts = np.array([(u, v) for v in steps for u in steps], np.float32)
    moved = flat[:, None, :] + shifts[None]

    paper_gray = _paper_level(gray, flat, form, 50)
    paper_green = _paper_level(green, flat, form, 50)

    # gri: iç diskin ortalama grisi, çevredeki kâğıda oranla ne kadar koyu
    # yesil: aynısı yeşil kanalda (mor mürekkep yeşili güçlü yutar)
    # uyarlamali_oran: iç diskte yerel adaptif eşikle koyu çıkan piksel oranı
    scores = {
        "gri": 1 - _value_at(gray_mean, moved).min(1) / paper_gray,
        "yesil": 1 - _value_at(green_mean, moved).min(1) / paper_green,
        "uyarlamali_oran": _value_at(dark_fraction, moved).max(1),
    }

    return {
        name: values.reshape(layout["questions"], 5)
        for name, values in scores.items()
    }


def answers_from_scores(scores, threshold=MARK_THRESHOLD):
    """Skorlardan soru başına cevap üretir (omr.read_marks ile aynı biçim).

    None: boş, "A": tek işaret, "Çoklu: A, E": birden çok işaret.
    """
    detected = {}

    for number, row in enumerate(scores, start=1):
        marked = [
            letter for letter, score in zip(omr.LETTERS, row)
            if score >= threshold
        ]

        if not marked:
            detected[str(number)] = None
        elif len(marked) > 1:
            detected[str(number)] = "Çoklu: " + ", ".join(marked)
        else:
            detected[str(number)] = marked[0]

    return detected


PhotoResult = namedtuple(
    "PhotoResult", "answers scores centers rectified corners"
)


def read_photo(image, form, threshold=MARK_THRESHOLD, method=METHOD):
    """Fotoğraftan cevapları okur: düzeltme, hizalama, skor, karar.

    Köşe bulunamazsa corners.CornersNotFound fırlatır.
    """
    rectified, corner_result = rectify_photo(image, form)
    centers = fit_grid(rectified, form)
    scores = bubble_scores(rectified, form, centers)
    answers = answers_from_scores(scores[method], threshold)

    return PhotoResult(answers, scores, centers, rectified, corner_result)
