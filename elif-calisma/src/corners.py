"""Gerçek fotoğraflarda dört köşe karesini bulur.

docs/ref/rect7.py prototipinin işlev olarak taşınmış hâlidir; sabitler
ve karar kuralları prototiple aynıdır. İki aşamalı arama yapılır:
sıkı "normal" aşama ve toleranslı "eğik" aşama. Eğik aşamanın dörtgeni
yalnızca alanı normalin 1,3 katından büyükse kazanır.
"""
import itertools
from collections import namedtuple

import cv2
import numpy as np

import omr

# aspect: kare adayının en/boy sınırları, max_size: aday kenarı (piksel),
# big_fill: büyük adayların doluluk oranı, rtol/stol: dörtgenin
# boy/en oranı ve simetri toleransı
STAGES = (
    ("normal", {"aspect": (0.75, 1.33), "max_size": 32,
                "big_fill": 0.8, "rtol": 0.15, "stol": 0.3}),
    ("egik", {"aspect": (0.5, 2.0), "max_size": 36,
              "big_fill": 0.65, "rtol": 0.4, "stol": 0.4}),
)
EGIK_AREA_GAIN = 1.3

# Köşe karesi boyutları (yukarıdaki max_size ve 9-18 piksel sınırları)
# uzun kenarı en çok 1600 piksel olan fotoğraflara göre yazılmıştır
# (veri setinin ortak çözünürlüğü: 1200x1600). Daha büyük fotoğraflar
# oranı koruyarak bu değere küçültülür; küçük fotoğraflar büyütülmez.
# Bu değer gölge fotoğraflarına bakılarak seçilmemiştir.
MAX_LONG_SIDE = 1600

# image: köşelerin koordinatlarının geçerli olduğu (gerekirse küçültülmüş)
# görüntü; düzeltme (warp) bu görüntüden yapılmalıdır.
CornerResult = namedtuple("CornerResult", "points mode ratio area image")


def limit_resolution(image, max_long_side=MAX_LONG_SIDE):
    """Uzun kenar sınırı aşıyorsa oranı koruyarak küçültür (INTER_AREA)."""
    height, width = image.shape[:2]
    long_side = max(height, width)

    if long_side <= max_long_side:
        return image

    scale = max_long_side / long_side
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


class CornersNotFound(ValueError):
    """Dört köşe karesi bulunamadığında fırlatılır."""


def _candidates(gray, contours, stage):
    low, high = stage["aspect"]
    max_size = stage["max_size"]
    found = []

    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)

        if not (
            9 <= w <= max_size and 9 <= h <= max_size
            and low < w / h < high
        ):
            continue

        fill = cv2.contourArea(contour) / (w * h)

        if w > 18 or h > 18:
            approx = cv2.approxPolyDP(
                contour, 0.05 * cv2.arcLength(contour, True), True
            )
            ok = len(approx) == 4 and fill >= stage["big_fill"]
        else:
            ok = fill >= 0.6

        if not ok:
            continue

        inside = gray[y:y + h, x:x + w].mean()
        ring = gray[max(0, y - 12):y + h + 12, max(0, x - 12):x + w + 12].mean()

        if inside < 170 and ring > inside + 50:
            found.append((x + w / 2, y + h / 2))

    return found


def _order(points):
    """Dört noktayı sol-üst, sağ-üst, sağ-alt, sol-alt sırasına koyar."""
    p = np.array(points, np.float32)
    s = p.sum(1)
    d = p[:, 0] - p[:, 1]
    return np.array(
        [p[np.argmin(s)], p[np.argmax(d)], p[np.argmax(s)], p[np.argmin(d)]],
        np.float32
    )


def _search(candidates, image_width, expected, rtol, stol):
    best = None

    for combo in itertools.combinations(candidates, 4):
        quad = _order(combo)

        if len({tuple(p) for p in quad}) < 4:
            continue

        top = np.linalg.norm(quad[1] - quad[0])
        bottom = np.linalg.norm(quad[2] - quad[3])
        left = np.linalg.norm(quad[3] - quad[0])
        right = np.linalg.norm(quad[2] - quad[1])

        if min(top, bottom) < 0.25 * image_width:
            continue
        if min(left, right) < 0.25 * image_width:
            continue

        ratio = (left + right) / (top + bottom)
        symmetry = (
            abs(top - bottom) / max(top, bottom)
            + abs(left - right) / max(left, right)
        )

        if abs(ratio - expected) > rtol or symmetry > stol:
            continue

        area = cv2.contourArea(quad.reshape(-1, 1, 2))

        if best is None or area > best[0]:
            best = (area, quad, ratio)

    return best


def find_corners(image, form):
    """Köşe karelerinin merkezlerini (TL, TR, BR, BL) bulur.

    Fotoğraf önce limit_resolution ile küçültülür; dönen noktalar ve
    CornerResult.image bu (gerekirse küçültülmüş) görüntüye aittir.
    Bulunamazsa CornersNotFound fırlatır.
    """
    image = limit_resolution(image)
    layout = omr.LAYOUTS[form]
    margin = layout["marker_center"]
    expected = (
        (layout["height"] - 2 * margin) / (layout["width"] - 2 * margin)
    )

    gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 41, 25
    )
    contours, _ = cv2.findContours(
        binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    best = None
    mode = None

    for name, stage in STAGES:
        candidates = _candidates(gray, contours, stage)

        if len(candidates) < 4:
            continue

        found = _search(
            candidates, image.shape[1], expected,
            stage["rtol"], stage["stol"]
        )

        if found and (best is None or found[0] > EGIK_AREA_GAIN * best[0]):
            best = found
            mode = name

    if best is None:
        raise CornersNotFound("4 köşe karesi bulunamadı.")

    area, points, ratio = best
    return CornerResult(points, mode, ratio, area, image)
