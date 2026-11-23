"""İsteğe bağlı, çevrimdışı nesne tespiti (YOLOv8/YOLO11 ONNX + OpenCV DNN).

Bu modül, yüklenen görüntü optik form DEĞİLSE görselde ne olduğunu söylemek için kullanılır
("görselde insan, telefon tespit edildi"). Formun kendisini doğrulamak için gerekli değildir;
asıl karar validator.py'deki şablon doğrulamasıyla verilir (COCO veri setinde 'optik form'
sınıfı yoktur).

Neden ONNX + cv2.dnn?
    - PyTorch / ultralytics kurmadan, sadece projede zaten olan OpenCV ile çalışır.
    - Tamamen çevrimdışıdır; model dosyası bir kez indirilir, internet gerekmez.

Model hazırlama (bir kez, internetli bir bilgisayarda):
    pip install ultralytics
    yolo export model=yolov8n.pt format=onnx imgsz=640 opset=12
    # oluşan yolov8n.onnx dosyasını  models/yolov8n.onnx  olarak kopyalayın

Model yolu sırasıyla şuralarda aranır: OMR_YOLO_MODEL ortam değişkeni, models/yolov8n.onnx.
Model yoksa sistem bu adımı sessizce atlar.
"""
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

COCO = (
    "person bicycle car motorcycle airplane bus train truck boat traffic_light fire_hydrant stop_sign "
    "parking_meter bench bird cat dog horse sheep cow elephant bear zebra giraffe backpack umbrella handbag "
    "tie suitcase frisbee skis snowboard sports_ball kite baseball_bat baseball_glove skateboard surfboard "
    "tennis_racket bottle wine_glass cup fork knife spoon bowl banana apple sandwich orange broccoli carrot "
    "hot_dog pizza donut cake chair couch potted_plant bed dining_table toilet tv laptop mouse remote "
    "keyboard cell_phone microwave oven toaster sink refrigerator book clock vase scissors teddy_bear "
    "hair_drier toothbrush"
).split()

TR = {
    "person": "insan", "cat": "kedi", "dog": "köpek", "car": "araba", "cell_phone": "cep telefonu",
    "laptop": "dizüstü bilgisayar", "book": "kitap", "cup": "bardak", "bottle": "şişe", "chair": "sandalye",
    "tv": "televizyon", "keyboard": "klavye", "mouse": "fare", "bird": "kuş", "dining_table": "masa",
    "couch": "kanepe", "bed": "yatak", "clock": "saat", "potted_plant": "saksı bitkisi", "backpack": "sırt çantası",
    "handbag": "el çantası", "bicycle": "bisiklet", "motorcycle": "motosiklet", "bus": "otobüs", "truck": "kamyon",
    "pizza": "pizza", "cake": "pasta", "apple": "elma", "banana": "muz", "orange": "portakal", "horse": "at",
    "scissors": "makas", "teddy_bear": "oyuncak ayı", "remote": "kumanda", "vase": "vazo", "umbrella": "şemsiye",
}

DEFAULT_MODEL = Path(__file__).resolve().parent.parent / "models" / "yolov8n.onnx"


@dataclass
class Detection:
    label: str
    score: float
    box: tuple          # x, y, w, h (orijinal görüntü pikseli)

    @property
    def label_tr(self) -> str:
        return TR.get(self.label, self.label.replace("_", " "))


def letterbox(img: np.ndarray, size: int = 640):
    """Oranı koruyarak size x size kareye yerleştirir. (görüntü, ölçek, (pad_x, pad_y)) döndürür."""
    h, w = img.shape[:2]
    s = size / max(h, w)
    nh, nw = int(round(h * s)), int(round(w * s))
    out = np.full((size, size, 3), 114, np.uint8)
    px, py = (size - nw) // 2, (size - nh) // 2
    out[py:py + nh, px:px + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
    return out, s, (px, py)


def postprocess(output: np.ndarray, scale: float, pad, names=COCO, conf: float = 0.35, iou: float = 0.45):
    """YOLOv8 çıktısını (1, 4+C, N) kutulara çevirir + NMS."""
    pred = np.squeeze(output, axis=0) if output.ndim == 3 else output
    if pred.shape[0] == 4 + len(names):
        pred = pred.T                                  # (4+C, N) -> (N, 4+C)
    boxes_xywh, scores = pred[:, :4], pred[:, 4:]
    cls = scores.argmax(axis=1)
    best = scores[np.arange(len(scores)), cls]
    keep = best >= conf
    if not keep.any():
        return []
    boxes_xywh, cls, best = boxes_xywh[keep], cls[keep], best[keep]
    px, py = pad
    boxes = []
    for cx, cy, w, h in boxes_xywh:
        boxes.append([(cx - w / 2 - px) / scale, (cy - h / 2 - py) / scale, w / scale, h / scale])
    idx = cv2.dnn.NMSBoxes(boxes, best.astype(float).tolist(), conf, iou)
    idx = np.array(idx).reshape(-1)
    out = []
    for i in idx:
        c = int(cls[i])
        out.append(Detection(names[c] if c < len(names) else str(c), float(best[i]), tuple(boxes[i])))
    return sorted(out, key=lambda d: -d.score)


class ObjectDetector:
    def __init__(self, model_path, size: int = 640, conf: float = 0.35):
        self.net = cv2.dnn.readNetFromONNX(str(model_path))
        self.size, self.conf = size, conf

    def detect(self, image_bgr: np.ndarray, top_k: int = 5):
        lb, s, pad = letterbox(image_bgr, self.size)
        blob = cv2.dnn.blobFromImage(lb, 1 / 255.0, (self.size, self.size), swapRB=True, crop=False)
        self.net.setInput(blob)
        return postprocess(self.net.forward(), s, pad, conf=self.conf)[:top_k]


def load_default_detector() -> Optional[ObjectDetector]:
    """Model dosyası varsa dedektörü yükler, yoksa None döndürür (sistem modelsiz de çalışır)."""
    path = os.environ.get("OMR_YOLO_MODEL") or (DEFAULT_MODEL if DEFAULT_MODEL.exists() else None)
    if not path or not Path(path).exists():
        return None
    try:
        return ObjectDetector(path)
    except cv2.error:
        return None
