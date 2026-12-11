"""Toplu puanlama: birçok sayfayı (görüntü/PDF sayfası) işler, her biri için durum üretir.

Komut satırı (main.py) ve web arayüzü (webapp/) aynı fonksiyonu kullanır, böylece iki
arayüz her zaman aynı sonucu verir.
"""
from dataclasses import dataclass, field
from typing import Iterable, Optional

import numpy as np

from . import elif_form
from .documents import Page
from .grader import AnswerKey, GradeResult, grade
from .reader import ReadResult, ReaderParams, read_form
from .validator import ValidationResult, validate_form
from .visualize import draw_overlay

STATUS_OK = "ok"
STATUS_NOT_FORM = "not_form"      # optik form değil (validator reddetti)
STATUS_ERROR = "error"            # dosya okunamadı vb.


@dataclass
class SheetResult:
    name: str
    status: str
    message: str = ""
    validation: Optional[ValidationResult] = None
    read: Optional[ReadResult] = None
    result: Optional[GradeResult] = None
    overlay: Optional[np.ndarray] = field(default=None, repr=False)
    warnings: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == STATUS_OK

    def answers_string(self, n: int) -> str:
        """Boş='-', çift işaret='*'."""
        if self.read is None:
            return ""
        return "".join(a if a else "-" for a in self.read.answers[:n])


def process_page(page: Page, key: AnswerKey, params: Optional[ReaderParams] = None, detector=None,
                 form_type: str = elif_form.STANDARD) -> SheetResult:
    if page.image is None:
        return SheetResult(page.name, STATUS_ERROR, page.error or "Dosya okunamadı.")
    if elif_form.is_elif(form_type):
        return _process_elif_page(page, key, form_type)
    v = validate_form(page.image, detector)
    if form_type == elif_form.AUTO and not v.is_form:
        return _process_auto_fallback(page, key, v)
    if not v.is_form:
        return SheetResult(page.name, STATUS_NOT_FORM, v.message, validation=v, warnings=list(v.warnings))
    return _process_standard_page(page, key, params, v)


NOT_FORM_TITLE = "Bu fotoğraf uygun bir optik form değil."


def _process_auto_fallback(page: Page, key: AnswerKey, v: ValidationResult) -> SheetResult:
    """Otomatik mod: standart 40 soruluk form değilse 20/30 soruluk formu dener.

    İkisi de tutmazsa kâğıt reddedilir. Mesaj, standart doğrulayıcının açıklamasını taşır
    (karanlık, çok küçük, köşe yok, balon düzeni eşleşmedi...) çünkü o daha bilgilendiricidir.
    """
    if v.verdict != "unreadable":
        try:
            pre = elif_form.read_elif_form(page.image, "elif")
        except elif_form.ElifFormError:
            pass
        else:
            return _process_elif_page(page, key, "elif", pre)
    detail = v.message
    if v.verdict != "unreadable":
        detail = ("Ne 40 soruluk standart form ne de 20/30 soruluk form bulunabildi. " + v.message)
    return SheetResult(page.name, STATUS_NOT_FORM, f"{NOT_FORM_TITLE} {detail}", validation=v,
                       warnings=list(v.warnings))


def _process_standard_page(page: Page, key: AnswerKey, params: Optional[ReaderParams],
                           v: ValidationResult) -> SheetResult:
    read = read_form(v.aligned.warped, params)
    res = grade(read, key)
    overlay = draw_overlay(v.aligned.warped, read, key, res)
    warnings = list(v.warnings)
    if "?" in read.student_id:
        bad = [i + 1 for i, c in enumerate(read.student_id) if c == "?"]
        warnings.append(f"Öğrenci numarasının {bad}. hane(ler)i okunamadı (boş ya da çift işaret).")
    elif read.uncertain_id:
        warnings.append("Öğrenci numarasında soluk/şüpheli işaret var, kontrol edin.")
    unc = [q + 1 for q in read.uncertain if q < key.n]
    if unc:
        warnings.append(f"Şüpheli okunan soru(lar): {unc}. Görsel üzerinde mor çerçeveyle gösterildi.")
    return SheetResult(page.name, STATUS_OK, "Puanlandı", v, read, res, overlay, warnings)


def _process_elif_page(page: Page, key: AnswerKey, form_type: str, pre=None) -> SheetResult:
    """Elif'in 20/30 soruluk formu (gerçek telefon fotoğrafı yöntemi).

    pre: read_elif_form çıktısı zaten varsa (otomatik mod) yeniden okumamak için.
    """
    try:
        read, rectified, centers = pre or elif_form.read_elif_form(page.image, form_type)
    except elif_form.ElifFormError as e:
        return SheetResult(page.name, STATUS_NOT_FORM, str(e))
    n_form = len(centers)
    if key.n > n_form:
        return SheetResult(page.name, STATUS_ERROR,
                           f"Cevap anahtarında {key.n} soru var ama bu form {n_form} soruluk.")
    res = grade(read, key)
    overlay = elif_form.draw_elif_overlay(rectified, centers, read, key, res)
    warnings = [f"{n_form} soruluk form okundu. Bu formda öğrenci numarası alanı yok; "
                "isterseniz kâğıt sayfasından elle girin."]
    return SheetResult(page.name, STATUS_OK, "Puanlandı", None, read, res, overlay, warnings)


def process_pages(pages: Iterable[Page], key: AnswerKey, params: Optional[ReaderParams] = None,
                  detector=None, form_type: str = elif_form.STANDARD) -> list:
    sheets = [process_page(p, key, params, detector, form_type) for p in pages]
    _flag_duplicate_ids(sheets)
    return sheets


def _flag_duplicate_ids(sheets: list) -> None:
    seen = {}
    for s in sheets:
        if s.ok and "?" not in s.result.student_id:
            seen.setdefault(s.result.student_id, []).append(s)
    for sid, group in seen.items():
        if len(group) > 1:
            names = ", ".join(g.name for g in group)
            for g in group:
                g.warnings.append(f"Aynı öğrenci numarası ({sid}) birden fazla kâğıtta var: {names}")

