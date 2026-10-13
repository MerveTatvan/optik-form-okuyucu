
import cv2
import numpy as np
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

IMAGE_PATH = PROJECT_DIR / "data" / "input" / "optik_form_isaretli.png"
OUTPUT_PATH = PROJECT_DIR / "data" / "output" / "rectified_form.png"

# Düzeltilmiş formun standart boyutları
FORM_WIDTH = 1240
FORM_HEIGHT = 1754

image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Görsel bulunamadı: {IMAGE_PATH}")

height, width = image.shape[:2]

# Görüntüyü siyah-beyaz yap
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
_, binary = cv2.threshold(gray, 80, 255, cv2.THRESH_BINARY_INV)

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
        center_x = x + w / 2
        center_y = y + h / 2
        candidates.append((center_x, center_y, area))

# Dört görüntü köşesine en yakın kare adayını seç
corner_zones = {
    "TL": (0, 0),
    "TR": (width, 0),
    "BR": (width, height),
    "BL": (0, height),
}

selected = {}

for name, (corner_x, corner_y) in corner_zones.items():
    possible = []

    for cx, cy, area in candidates:
        if name == "TL" and cx < width * 0.3 and cy < height * 0.3:
            possible.append((cx, cy, area))
        elif name == "TR" and cx > width * 0.7 and cy < height * 0.3:
            possible.append((cx, cy, area))
        elif name == "BR" and cx > width * 0.7 and cy > height * 0.7:
            possible.append((cx, cy, area))
        elif name == "BL" and cx < width * 0.3 and cy > height * 0.7:
            possible.append((cx, cy, area))

    if not possible:
        raise ValueError(
            f"{name} köşesinde kare işareti bulunamadı."
        )

    selected[name] = min(
        possible,
        key=lambda p: (p[0] - corner_x) ** 2 + (p[1] - corner_y) ** 2
    )

# Kaynak noktaları: bulunan karelerin merkezleri
source_points = np.array([
    selected["TL"][:2],
    selected["TR"][:2],
    selected["BR"][:2],
    selected["BL"][:2],
], dtype=np.float32)

# Hedef noktaları: standart formun dört köşesindeki işaret merkezleri
margin = 59
target_points = np.array([
    [margin, margin],
    [FORM_WIDTH - margin, margin],
    [FORM_WIDTH - margin, FORM_HEIGHT - margin],
    [margin, FORM_HEIGHT - margin],
], dtype=np.float32)

# Perspektif dönüşümünü hesapla
matrix = cv2.getPerspectiveTransform(source_points, target_points)

rectified = cv2.warpPerspective(
    image, matrix, (FORM_WIDTH, FORM_HEIGHT)
)

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

if not cv2.imwrite(str(OUTPUT_PATH), rectified):
    raise OSError("Düzeltilmiş görüntü kaydedilemedi.")

print("Perspektif düzeltme tamamlandı.")
print(f"Çıktı boyutu: {FORM_WIDTH} x {FORM_HEIGHT}")
print(f"Kaydedilen görsel: {OUTPUT_PATH}")
