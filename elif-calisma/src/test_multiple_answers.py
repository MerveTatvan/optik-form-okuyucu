
import cv2
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

input_path = (
    PROJECT_DIR / "data" / "input" / "optik_form_isaretli.png"
)
output_path = (
    PROJECT_DIR / "data" / "input" / "optik_form_coklu_test.png"
)

image = cv2.imread(str(input_path))

if image is None:
    raise FileNotFoundError(f"Görsel bulunamadı: {input_path}")

# 5. soruda mevcut E işaretine ek olarak A'yı da işaretle.
question = 5
option_index = 0  # A seçeneği

x = 350 + option_index * 145
y = 310 + (question - 1) * 67

cv2.circle(image, (x, y), 18, (0, 0, 0), -1)

cv2.imwrite(str(output_path), image)

print("Çoklu işaretleme test görseli oluşturuldu.")
print("5. soruda A ve E seçenekleri işaretli.")
print(f"Dosya: {output_path}")
