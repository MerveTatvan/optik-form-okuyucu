"""Yüklenen görüntünün gerçekten BU projenin optik formu olup olmadığını denetler.

Neden gerekli?
    Web arayüzünde ya da toplu puanlamada kullanıcı yanlışlıkla başka bir fotoğraf
    (selfie, ders notu, başka bir sınavın formu...) yükleyebilir. Eski sürüm bu durumda
    ya anlamsız bir hata verir ya da - daha kötüsü - rastgele dört koyu kareyi köşe sanıp
    saçma bir puan üretebilirdi.

Yöntem (tamamen çevrimdışı, ek model dosyası gerektirmez):
    1. Görüntü kalitesi   : çözünürlük, parlaklık, bulanıklık (Laplace varyansı).
    2. Renklilik          : Hasler-Süsstrunk renklilik ölçüsü. Optik form beyaz kâğıt +
                            siyah baskıdır; çok renkli bir görüntü büyük olasılıkla fotoğraftır.
    3. Geometri           : dört köşe işaretçisi + yön çubuğu bulunabiliyor mu? (align.py)
    4. Şablon doğrulama   : düzleştirilmiş görüntüde, formdaki 280 balonun (40x5 cevap +
                            8x10 öğrenci no) basılı çemberleri beklenen yerde mi? Her balon için
                            çember üzerindeki koyuluk ile hemen dışındaki halkanın aydınlığı
                            karşılaştırılır. Gerçek formda balonların ~%100'ü bu testi geçer,
                            rastgele bir görüntüde ise neredeyse hiçbiri geçmez.
    5. (İsteğe bağlı) YOLO: Görüntü form değilse, çevrimdışı bir YOLO ONNX modeli
                            (bkz. detector.py) varsa, görselde ne olduğu söylenir
                            ("görselde 'person', 'cat' tespit edildi").

Karar:
    şablon uyumu >= FORM_MIN  -> optik form  (is_form=True)
    şablon uyumu >= SUSPECT_MIN -> "şüpheli": form olabilir ama hasarlı/farklı düzen (is_form=False)
    aksi halde                -> optik form değil
"""
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np

from . import layout as L
from .align import AlignmentError, AlignResult, align_form
from .reader import normalize_illumination

FORM_MIN = 0.70          # balonların en az %70'i bulunmalı
SUSPECT_MIN = 0.35
RING_CONTRAST = 25       # çember, dışındaki halkadan en az bu kadar (0-255) koyu olmalı
MIN_SIDE = 300           # px
BLUR_WARN = 30.0         # Laplace varyansı bunun altındaysa "bulanık" uyarısı
COLORFUL_WARN = 45.0     # Hasler-Süsstrunk; kâğıt fotoğrafı tipik olarak 5-30

_ANGLES = np.linspace(0, 2 * np.pi, 32, endpoint=False)


@dataclass
class Check:
    name: str
    ok: bool
    value: float
    message: str


@dataclass
class ValidationResult:
    is_form: bool
    confidence: float                       # 0-1, formun bu projenin formu olma güveni
    verdict: str                            # 'form' | 'suspect' | 'not_form' | 'unreadable'
    message: str                            # kullanıcıya gösterilecek Türkçe açıklama
    checks: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    detections: list = field(default_factory=list)   # isteğe bağlı YOLO çıktısı [(etiket, güven)]
    aligned: Optional[AlignResult] = field(default=None, repr=False)

    def to_dict(self) -> dict:
        return {
            "is_form": self.is_form,
            "confidence": round(self.confidence, 3),
            "verdict": self.verdict,
            "message": self.message,
            "warnings": list(self.warnings),
            "detections": [{"label": l, "score": round(s, 3)} for l, s in self.detections],
            "checks": [{"name": c.name, "ok": c.ok, "value": round(float(c.value), 3), "message": c.message}
                       for c in self.checks],
        }


def _all_bubble_centers():
    pts = [L.answer_bubble_center(q, o) for q in range(L.NUM_QUESTIONS) for o in range(len(L.OPTIONS))]
    pts += [L.id_bubble_center(p, d) for p in range(L.ID_DIGITS) for d in range(10)]
    return np.array(pts, dtype=np.float32)


_CENTERS = _all_bubble_centers()


def _sample_circle(img: np.ndarray, r: float) -> np.ndarray:
    """Her balon merkezi etrafında r yarıçaplı çember üzerindeki pikselleri örnekler -> (N, 32)."""
    xs = (_CENTERS[:, 0:1] + r * np.cos(_ANGLES)[None]).astype(np.float32)
    ys = (_CENTERS[:, 1:2] + r * np.sin(_ANGLES)[None]).astype(np.float32)
    return cv2.remap(img, xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def bubble_template_score(warped_gray: np.ndarray) -> float:
    """Düzleştirilmiş görüntüde basılı balon çemberlerinin bulunma oranı (0-1)."""
    norm = normalize_illumination(warped_gray).astype(np.float32)
    ring = np.min([_sample_circle(norm, r) for r in (11.0, 12.0, 13.0)], axis=0).mean(axis=1)
    outside = _sample_circle(norm, 17.0).mean(axis=1)
    return float(((outside - ring) > RING_CONTRAST).mean())


def colorfulness(img_bgr: np.ndarray) -> float:
    """Hasler & Süsstrunk (2003) renklilik ölçüsü."""
    b, g, r = cv2.split(img_bgr.astype(np.float32))
    rg = r - g
    yb = 0.5 * (r + g) - b
    return float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))


def _small(img: np.ndarray, side: int = 800) -> np.ndarray:
    h, w = img.shape[:2]
    s = side / max(h, w)
    return cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img


def validate_form(image_bgr: np.ndarray, detector=None) -> ValidationResult:
    """Görüntünün optik form olup olmadığına karar verir.

    detector: isteğe bağlı nesne tespit modeli (detector.ObjectDetector). Görüntü form
              değilse içeriğini açıklamak için kullanılır.
    """
    if image_bgr.ndim == 2:
        image_bgr = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
    checks, warnings = [], []
    h, w = image_bgr.shape[:2]

    # 1) Kalite
    ok = min(h, w) >= MIN_SIDE
    checks.append(Check("cozunurluk", ok, min(h, w), f"{w}x{h} piksel"))
    if not ok:
        return _finish(ValidationResult(False, 0.0, "unreadable",
                                        f"Görüntü çok küçük ({w}x{h}). En az {MIN_SIDE} piksel olmalı.",
                                        checks, warnings), image_bgr, detector)

    small = _small(image_bgr)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    brightness = float(gray.mean())
    ok = 25 <= brightness <= 245
    checks.append(Check("parlaklik", ok, brightness, "Ortalama parlaklık (0-255)"))
    if brightness < 25:
        return _finish(ValidationResult(False, 0.0, "unreadable", "Görüntü neredeyse tamamen karanlık.",
                                        checks, warnings), image_bgr, detector)

    sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    checks.append(Check("netlik", sharp >= BLUR_WARN, sharp, "Laplace varyansı (yüksek = net)"))
    if sharp < BLUR_WARN:
        warnings.append("Görüntü bulanık görünüyor; okuma hatalı olabilir.")

    color = colorfulness(small)
    checks.append(Check("renklilik", color < COLORFUL_WARN, color, "Renklilik (kâğıt fotoğrafında düşük)"))
    if color >= COLORFUL_WARN:
        warnings.append("Görüntü çok renkli; bir belge değil, sıradan bir fotoğraf olabilir.")

    # 2) Geometri
    try:
        aligned = align_form(image_bgr)
    except AlignmentError as e:
        checks.append(Check("kose_isaretcileri", False, 0, str(e)))
        msg = "Bu görüntü bir optik form gibi görünmüyor: " + str(e)
        return _finish(ValidationResult(False, 0.0, "not_form", msg, checks, warnings), image_bgr, detector)
    checks.append(Check("kose_isaretcileri", True, 4, "Dört köşe işaretçisi ve yön çubuğu bulundu"))

    # 3) Şablon doğrulama
    score = bubble_template_score(aligned.warped)
    checks.append(Check("balon_sablonu", score >= FORM_MIN, score, "Beklenen yerde bulunan balon oranı"))
    if score >= FORM_MIN:
        conf = min(1.0, 0.5 + 0.5 * (score - FORM_MIN) / (1 - FORM_MIN))
        res = ValidationResult(True, conf, "form", "Optik form doğrulandı.", checks, warnings, aligned=aligned)
        return res
    if score >= SUSPECT_MIN:
        msg = (f"Köşe işaretçileri bulundu ama balonların yalnızca %{score * 100:.0f}'i beklenen yerde. "
               "Form hasarlı, kısmen kapalı ya da farklı bir form düzeni olabilir.")
        return _finish(ValidationResult(False, score * 0.5, "suspect", msg, checks, warnings, aligned=aligned),
                       image_bgr, detector)
    msg = ("Bu görüntü bu sistemin optik formu değil: köşeye benzeyen şekiller bulundu ama "
           f"balon düzeni eşleşmedi (%{score * 100:.0f}).")
    return _finish(ValidationResult(False, 0.0, "not_form", msg, checks, warnings), image_bgr, detector)


def _finish(res: ValidationResult, image_bgr: np.ndarray, detector) -> ValidationResult:
    """Form değilse ve bir nesne tespit modeli varsa, görüntünün içeriğini mesaja ekler."""
    if detector is None or res.is_form:
        return res
    try:
        dets = detector.detect(image_bgr)
    except Exception as e:  # model hatası doğrulamayı bozmasın
        res.warnings.append(f"Nesne tespit modeli çalışmadı: {e}")
        return res
    res.detections = [(d.label, d.score) for d in dets]
    if dets:
        names = ", ".join(sorted({d.label_tr for d in dets}))
        res.message += f" Görselde tespit edilenler: {names}."
    return res
