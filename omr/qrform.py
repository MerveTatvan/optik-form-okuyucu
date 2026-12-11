"""QR kodlu sınav formları.

Öğretmen bir sınav tanımlar (ad, form tipi, cevap anahtarı, yanlış cezası). Sunucu sınava kısa
bir kimlik verir ve boş formun köşesine QR kod basar. Kâğıt okunurken QR kod çözülür ve
cevap anahtarı, form tipi ve sınav adı kendiliğinden seçilir.

Neden cevap anahtarı QR kodun İÇİNDE değil?
    QR kod öğrencinin kâğıdında durur; anahtar içinde olsaydı herhangi bir QR okuyucuyla sınav
    sırasında cevaplar görülebilirdi. Bu yüzden QR kod yalnızca "OFO1|<kimlik>|<form tipi>|<ad>"
    taşır; anahtar öğretmenin bilgisayarında (web_data/exams.json) ve telefonunda saklanır.

Yalnızca OpenCV kullanılır (cv2.QRCodeEncoder / cv2.QRCodeDetector), ek kütüphane gerekmez.
"""
import json
import re
import secrets
import threading
import time
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from . import elif_form
from . import layout as L
from .formgen import ELIF_BLANKS, draw_blank_form, image_pdf

PREFIX = "OFO1"
EXAM_ID = re.compile(r"^[0-9a-f]{8}$")
FORM_SIZES = {elif_form.STANDARD: L.NUM_QUESTIONS, "elif20": 20, "elif30": 30}


@dataclass
class Exam:
    id: str
    name: str
    form_type: str          # standart | elif20 | elif30
    key: str                # "ACBD..." (X = iptal)
    wrong_penalty: float = 0.0
    created: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def ascii_text(text: str) -> str:
    """OpenCV'nin Hershey yazı tipi Türkçe karakter çizemez: 'Çağrı' -> 'Cagri'."""
    text = text.replace("ı", "i").replace("İ", "I")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def payload(exam: Exam) -> str:
    name = ascii_text(exam.name).replace("|", "/")[:20]
    return f"{PREFIX}|{exam.id}|{exam.form_type}|{name}"


def parse_payload(text: str) -> Optional[dict]:
    parts = (text or "").split("|")
    if len(parts) < 3 or parts[0] != PREFIX or not EXAM_ID.match(parts[1]) or parts[2] not in FORM_SIZES:
        return None
    return {"id": parts[1], "form_type": parts[2], "name": parts[3] if len(parts) > 3 else ""}


# ------------------------------------------------------------------ QR çizme / okuma
def qr_image(text: str, size: int) -> np.ndarray:
    """size x size piksel siyah-beyaz QR (sessiz bölge dahil)."""
    enc = cv2.QRCodeEncoder.create()
    qr = enc.encode(text)                       # modül başına 1 px, kenarda sessiz bölge var
    return cv2.resize(qr, (size, size), interpolation=cv2.INTER_NEAREST)


def decode_qr(image: np.ndarray) -> Optional[dict]:
    """Fotoğraftaki OFO QR kodunu çözer. Bulamazsa None.

    Telefon fotoğrafları büyük olduğu için önce küçültülmüş görüntü denenir, sonra asıl boyut.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    det = cv2.QRCodeDetector()
    h, w = gray.shape[:2]
    for side in (1600, 2400, max(h, w)):
        s = min(1.0, side / max(h, w))
        img = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
        try:
            text, _, _ = det.detectAndDecode(img)
        except cv2.error:
            text = ""
        info = parse_payload(text)
        if info:
            return info
        if s == 1.0:
            break
    if max(h, w) < 2400:                        # küçük görüntüde modüller birkaç piksel: büyütüp dene
        try:
            text, _, _ = det.detectAndDecode(cv2.resize(gray, None, fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC))
        except cv2.error:
            text = ""
        return parse_payload(text)
    return None


# ------------------------------------------------------------------ QR'lı boş formlar
def _label(img, text, x, y, scale=0.55, thick=1):
    cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, 0, thick, cv2.LINE_AA)


def qr_form_image(exam: Exam) -> np.ndarray:
    """Sınavın boş formunu QR kod ve sınav adıyla birlikte (gri) çizer.

    QR'ın yeri her formda köşe işaretçilerinden ve balonlardan uzak, boş bir alandır;
    tests/test_mobile_features.py iki okuyucunun da QR'lı formu sorunsuz okuduğunu denetler.
    """
    text = payload(exam)
    name = ascii_text(exam.name)[:34]
    if exam.form_type == elif_form.STANDARD:
        s = 2
        img = draw_blank_form(s)
        size = 120 * s                     # "PUAN (ogretmen)" kutusunun sağ tarafı
        x, y = 800 * s, 432 * s
        img[y:y + size, x:x + size] = qr_image(text, size)
        _label(img, f"SINAV: {name}", 562 * s, 590 * s, 0.5 * s, s)
        return img
    img = cv2.imread(str(ELIF_BLANKS[FORM_SIZES[exam.form_type]]), cv2.IMREAD_GRAYSCALE)
    if exam.form_type == "elif20":
        size, x, y = 140, 1030, 195        # öğrenci no kutusunun altı, E sütununun sağı
        img[y:y + size, x:x + size] = qr_image(text, size)
        _label(img, name, 100, 1700, 0.6, 2)
    else:
        size, x, y = 130, 685, 1405        # iki sütunun ortası, en alt satırın altı
        img[y:y + size, x:x + size] = qr_image(text, size)
        _label(img, f"SINAV: {name}", 90, 1480, 0.6, 2)
    return img


def qr_form_pdf(exam: Exam) -> bytes:
    return image_pdf(qr_form_image(exam))


# ------------------------------------------------------------------ sınav kayıtları
class ExamStore:
    """Sınav tanımlarını tek bir JSON dosyasında tutar (web_data/exams.json)."""

    def __init__(self, path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def create(self, name: str, form_type: str, key: str, wrong_penalty: float = 0.0) -> Exam:
        if form_type not in FORM_SIZES:
            raise ValueError("QR'lı form için form tipi standart, elif20 ya da elif30 olmalı.")
        if len(key) > FORM_SIZES[form_type]:
            raise ValueError(f"Bu form {FORM_SIZES[form_type]} soruluk ama anahtarda {len(key)} cevap var.")
        with self._lock:
            data = self._read()
            exam_id = secrets.token_hex(4)
            while exam_id in data:
                exam_id = secrets.token_hex(4)
            exam = Exam(exam_id, name.strip()[:120] or "Sınav", form_type, key, float(wrong_penalty), time.time())
            data[exam_id] = exam.to_dict()
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path)
        return exam

    def get(self, exam_id: str) -> Optional[Exam]:
        if not EXAM_ID.match(exam_id or ""):
            return None
        d = self._read().get(exam_id)
        return Exam(**d) if d else None
