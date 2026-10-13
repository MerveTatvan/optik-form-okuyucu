
import cv2
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

IMAGE_PATH = (
    PROJECT_DIR / "data" / "input" / "optik_form_isaretli.png"
)
OUTPUT_PATH = (
    PROJECT_DIR / "data" / "output" / "detected_markers.png"
)

image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Görsel bulunamadı: {IMAGE_PATH}")

gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

# Siyah alanları beyaz, açık alanları siyah yap
_, binary = cv2.threshold(
    gray, 80, 255, cv2.THRESH_BINARY_INV
)

# Nesnelerin dış konturlarını bul
contours, _ = cv2.findContours(
    binary,
    cv2.RETR_EXTERNAL,
    cv2.CHAIN_APPROX_SIMPLE
)

markers = []

for contour in contours:
    area = cv2.contourArea(contour)

    # Küçük yazıları ve büyük alanları ele
    if area < 400 or area > 2000:
        continue

    perimeter = cv2.arcLength(contour, True)

    if perimeter == 0:
        continue

    approx = cv2.approxPolyDP(
        contour,
        0.04 * perimeter,
        True
    )

    # Köşe işaretleri yaklaşık dört kenarlı olmalı
    if len(approx) != 4:
        continue

    x, y, w, h = cv2.boundingRect(approx)
    ratio = w / h

    if 0.8 <= ratio <= 1.2:
        markers.append((x, y, w, h))

# Soldan sağa ve yukarıdan aşağıya sırala
markers.sort(key=lambda item: (item[1], item[0]))

annotated = image.copy()

for index, (x, y, w, h) in enumerate(markers, start=1):
    cv2.rectangle(
        annotated,
        (x, y),
        (x + w, y + h),
        (0, 0, 255),
        3
    )

    cv2.putText(
        annotated,
        str(index),
        (x, y - 8),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (0, 0, 255),
        2
    )

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
cv2.imwrite(str(OUTPUT_PATH), annotated)

print(f"Bulunan kare adaylarının sayısı: {len(markers)}")
print(f"Kontrol görseli: {OUTPUT_PATH}")

if len(markers) == 4:
    print("Dört köşe işareti bulundu.")
else:
    print("Dört işaretin tamamı bulunamadı; eşikleri incelemeliyiz.")
