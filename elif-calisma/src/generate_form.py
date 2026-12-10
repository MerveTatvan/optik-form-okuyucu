
import cv2
import numpy as np
from pathlib import Path

# Proje klasörünün konumu
PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "data" / "input"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# A4 boyutuna yakın, yüksek çözünürlüklü sayfa
WIDTH = 1240
HEIGHT = 1754

# Beyaz sayfa
image = np.full((HEIGHT, WIDTH, 3), 255, dtype=np.uint8)

# Renkler (OpenCV BGR formatı)
BLACK = (0, 0, 0)
GRAY = (100, 100, 100)

# Başlık
cv2.putText(
    image, "OPTIK FORM - GORUNTU ISLEME PROJESI",
    (150, 90), cv2.FONT_HERSHEY_SIMPLEX,
    1.0, BLACK, 2, cv2.LINE_AA
)

# Öğrenci bilgileri
cv2.putText(
    image, "Ad Soyad:", (100, 155),
    cv2.FONT_HERSHEY_SIMPLEX, 0.7, BLACK, 2
)
cv2.rectangle(image, (280, 120), (650, 175), BLACK, 2)

cv2.putText(
    image, "Ogrenci No:", (700, 155),
    cv2.FONT_HERSHEY_SIMPLEX, 0.7, BLACK, 2
)
cv2.rectangle(image, (880, 120), (1130, 175), BLACK, 2)

# Perspektif düzeltme için dört köşe işareti
marker_size = 28
margin = 45

corners = [
    (margin, margin),
    (WIDTH - margin, margin),
    (margin, HEIGHT - margin),
    (WIDTH - margin, HEIGHT - margin),
]

for cx, cy in corners:
    cv2.rectangle(
        image,
        (cx - marker_size // 2, cy - marker_size // 2),
        (cx + marker_size // 2, cy + marker_size // 2),
        BLACK,
        -1
    )

# Cevap alanı
cv2.putText(
    image, "SORULAR", (100, 245),
    cv2.FONT_HERSHEY_SIMPLEX, 0.8, BLACK, 2
)

letters = ["A", "B", "C", "D", "E"]

# Seçenek sütunlarının x koordinatları
question_x = 140
option_start_x = 350
option_gap = 145

# Dairelerin yarıçapı ve satır aralığı
radius = 23
row_start_y = 310
row_gap = 67

# Sütun başlıkları
for j, letter in enumerate(letters):
    x = option_start_x + j * option_gap
    cv2.putText(
        image, letter, (x - 10, 275),
        cv2.FONT_HERSHEY_SIMPLEX, 0.7, BLACK, 2
    )

# 20 soru ve her soru için 5 boş daire
for i in range(20):
    y = row_start_y + i * row_gap

    cv2.putText(
        image, f"{i + 1:02d}.",
        (question_x, y + 8),
        cv2.FONT_HERSHEY_SIMPLEX, 0.65, BLACK, 2
    )

    for j in range(5):
        x = option_start_x + j * option_gap
        cv2.circle(image, (x, y), radius, BLACK, 2)

# Alt bilgi
cv2.putText(
    image, "Her soru icin yalnizca bir secenek isaretleyiniz.",
    (100, HEIGHT - 95),
    cv2.FONT_HERSHEY_SIMPLEX, 0.65, GRAY, 2
)

# Kaydet
output_path = OUTPUT_DIR / "optik_form_bos.png"
success = cv2.imwrite(str(output_path), image)

if not success:
    raise RuntimeError("Optik form kaydedilemedi.")

print("Optik form oluşturuldu!")
print(f"Boyut: {WIDTH} x {HEIGHT}")
print(f"Soru sayısı: 20")
print(f"Seçenekler: {', '.join(letters)}")
print(f"Dosya: {output_path}")
