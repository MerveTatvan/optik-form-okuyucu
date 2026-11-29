
import argparse
import cv2
from pathlib import Path

import omr

PROJECT_DIR = Path(__file__).resolve().parent.parent

# --input verilmezse kullanılan örnek görseller
SAMPLE_INPUTS = {
    20: "optik_form_isaretli.png",
    30: "omr_filled_30q.png",
}

parser = argparse.ArgumentParser(
    description="Optik formun perspektifini düzeltir."
)
parser.add_argument(
    "--form", type=int, choices=sorted(omr.LAYOUTS), default=20,
    help="Formdaki soru sayısı (varsayılan: 20)"
)
parser.add_argument("--input", type=Path, help="Düzeltilecek görsel")
parser.add_argument(
    "--output", type=Path,
    default=PROJECT_DIR / "data" / "output" / "rectified_form.png",
    help="Çıktı görselinin yolu"
)
args = parser.parse_args()

IMAGE_PATH = (
    args.input
    or PROJECT_DIR / "data" / "input" / SAMPLE_INPUTS[args.form]
)
OUTPUT_PATH = args.output

image = cv2.imread(str(IMAGE_PATH))

if image is None:
    raise FileNotFoundError(f"Görsel bulunamadı: {IMAGE_PATH}")

rectified = omr.rectify(image, args.form)

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

if not cv2.imwrite(str(OUTPUT_PATH), rectified):
    raise OSError("Düzeltilmiş görüntü kaydedilemedi.")

height, width = rectified.shape[:2]

print("Perspektif düzeltme tamamlandı.")
print(f"Çıktı boyutu: {width} x {height}")
print(f"Kaydedilen görsel: {OUTPUT_PATH}")
