"""Telefonda internetsiz okuma için giriş noktası (Pyodide / WebAssembly).

Telefon ekranı (webapp/static/mobile.js) "İnternetsiz" modda bu modülü bir Web Worker içinde,
Pyodide ile çalıştırır. Böylece telefonda da bilgisayardakiyle BİREBİR aynı Python kodu
(doğrulayıcı, 40 soruluk okuyucu, Elif'in 20/30 soruluk okuyucusu, QR çözücü) kullanılır;
ayrı bir JavaScript sürümü yazılmadığı için iki tarafın sonuçları hiç ayrışmaz.

PDF sayfaları telefonda pdf.js ile görüntüye çevrilip buraya görüntü olarak gelir
(PyMuPDF WebAssembly'de yok). Excel raporu internetsiz modda üretilmez; CSV ve paylaşım çalışır.
"""
import base64
import json

import cv2
import numpy as np

from . import elif_form, qrform
from .batch import process_page
from .documents import Page
from .grader import CANCELLED, parse_key_text
from .keysource import build_key
from .qrform import Exam


def grade_image(data: bytes, name: str, key_text: str, exam_name: str = "", penalty: float = 0.0,
                exams_json: str = "{}") -> str:
    """Tek bir görüntüyü okuyup puanlar; sonucu JSON metni olarak döndürür.

    key_text boşsa kâğıttaki QR koddan sınav, exams_json (telefonda kayıtlı sınavlar) içinde aranır.
    """
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    out = {"name": name, "qr": None, "exam": None}
    if img is None:
        out.update(status="error", message="Görüntü dosyası okunamadı.", warnings=[])
        return json.dumps(out, ensure_ascii=False)
    qr = qrform.decode_qr(img)
    out["qr"] = qr
    exams = json.loads(exams_json or "{}")
    if not key_text.strip():
        exam = exams.get(qr["id"]) if qr else None
        if exam is None:
            msg = ("Cevap anahtarı girilmedi ve kâğıttaki QR kodun sınavı bu telefonda kayıtlı değil."
                   if qr else "Cevap anahtarı girilmedi ve kâğıtta QR kod bulunamadı.")
            out.update(status="error", message=msg, warnings=[])
            return json.dumps(out, ensure_ascii=False)
        key_text, exam_name, penalty = exam["key"], exam_name or exam["name"], exam.get("wrong_penalty", 0.0)
        out["exam"] = exam
    key = build_key(parse_key_text(key_text), exam_name or "Sınav", 0.0, float(penalty or 0))
    sheet = process_page(Page(name, img), key, form_type=elif_form.AUTO)
    if sheet.status == "not_form" and not sheet.message.startswith("Bu fotoğraf"):
        sheet.message = "Bu fotoğraf uygun bir optik form değil. " + sheet.message
    out.update(status=sheet.status, message=sheet.message, warnings=list(sheet.warnings))
    if qr and out["exam"] is None and exams.get(qr["id"]) and exams[qr["id"]]["key"] != key_text:
        out["warnings"].append(f"Bu kâğıdın QR kodu başka bir sınava ait: {exams[qr['id']]['name']}.")
    if sheet.ok:
        r = sheet.result
        ok, jpg = cv2.imencode(".jpg", sheet.overlay, [cv2.IMWRITE_JPEG_QUALITY, 82])
        out.update(student_id=r.student_id, score=r.score, max_score=r.max_score, correct=r.n_correct,
                   wrong=r.n_wrong, blank=r.n_blank, multiple=r.n_multiple, answers=sheet.answers_string(key.n),
                   key="".join(key.answers),
                   image="data:image/jpeg;base64," + base64.b64encode(jpg.tobytes()).decode() if ok else None)
    return json.dumps(out, ensure_ascii=False)


def qr_form_png(exam_json: str) -> bytes:
    """Telefonda tanımlanan sınav için QR'lı boş formu PNG olarak üretir (PDF'e JS'te gömülür)."""
    exam = Exam(**{k: v for k, v in json.loads(exam_json).items() if k in Exam.__dataclass_fields__})
    ok, png = cv2.imencode(".png", qrform.qr_form_image(exam))
    return png.tobytes()


__all__ = ["grade_image", "qr_form_png", "CANCELLED"]
