"""Elif'in 20/30 soruluk formu için köprü (elif-calisma/src).

Ana sistem (omr paketi) kendi 40 soruluk formunu okur. Elif'in çalışması ise farklı
tasarımdaki 20 ve 30 soruluk formları gerçek telefon fotoğraflarından okur
(köşe bulma + ızgara hizalama + gri skor, 56 fotoğrafta F1 1,000). Bu modül Elif'in
kodunu DEĞİŞTİRMEDEN yükler ve sonucu ana sistemin ReadResult biçimine çevirir; böylece
puanlama, web arayüzü, elle düzeltme, CSV/Excel ve madde analizi iki form tipinde de
aynı şekilde çalışır.

Not: Elif'in klasöründe de "omr.py" adlı bir modül var ve ana paketle aynı adı taşıyor.
Bu yüzden onun modülleri geçici olarak ayrı bir içe aktarma ortamında yüklenir; ana
"omr" paketi sys.modules içinde korunur.
"""
import importlib
import sys
import threading
from pathlib import Path

import cv2
import numpy as np

from . import layout as L
from .reader import ReadResult
from .visualize import GREEN, ORANGE, RED

ELIF_SRC = Path(__file__).resolve().parent.parent / "elif-calisma" / "src"

# Form tipi kimlikleri (komut satırı, web arayüzü ve job.json aynı değerleri kullanır)
STANDARD = "standart"
AUTO = "otomatik"
FORM_TYPES = {
    AUTO: "Otomatik algıla (40, 20 ya da 30 soruluk)",
    STANDARD: "Standart form (40 soru, öğrenci numaralı)",
    "elif20": "20 soruluk form (gerçek telefon fotoğrafı)",
    "elif30": "30 soruluk form (gerçek telefon fotoğrafı)",
    "elif": "20/30 soruluk form, otomatik algıla",
}
_SIZES = {"elif20": (20,), "elif30": (30,), "elif": (20, 30)}
_MODULE_NAMES = ("omr", "corners", "bubbles")

# Balon şablonu denetimi: Elif'in köşe bulucusu yalnızca dört kare arar; dört köşesinde kare
# olan herhangi bir kâğıt (ör. rastgele daireler çizilmiş bir sayfa) da "form" sanılabilirdi.
# Hizalanmış ızgaradaki her balonun basılı halkası, hemen dışındaki halkadan RING_CONTRAST
# kadar koyu olmalı. 59 gerçek fotoğrafta bu oran en az 0,89; dört köşe karesi + rastgele
# daire/yazı içeren yapay sayfalarda en çok 0,33 çıktı. Eşik ikisinin arasında.
TEMPLATE_MIN = 0.70
RING_CONTRAST = 25

_lock = threading.Lock()
_modules = None


class ElifFormError(ValueError):
    """Fotoğraf seçilen 20/30 soruluk forma ait değil ya da köşeler bulunamadı."""


def is_elif(form_type) -> bool:
    return form_type in _SIZES


def max_questions(form_type) -> int:
    return max(_SIZES[form_type]) if is_elif(form_type) else L.NUM_QUESTIONS


def template_score(rectified, centers) -> float:
    """Hizalanmış ızgarada basılı balon halkası bulunan balonların oranı (0-1)."""
    bubbles = _load()["bubbles"]
    form = len(centers)
    gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY) if rectified.ndim == 3 else rectified
    dark = bubbles._dark_map(gray, 1.5)
    contrast = bubbles._ring_contrast(dark, np.asarray(centers, np.float32), bubbles.RING_RADIUS[form])
    return float((contrast > RING_CONTRAST).mean())


def _load():
    """Elif'in omr/corners/bubbles modüllerini ana 'omr' paketini bozmadan yükler."""
    global _modules
    with _lock:
        if _modules is not None:
            return _modules
        saved = {name: sys.modules.pop(name) for name in list(sys.modules)
                 if name in _MODULE_NAMES or name.startswith("omr.")}
        sys.path.insert(0, str(ELIF_SRC))
        try:
            mods = {name: importlib.import_module(name) for name in _MODULE_NAMES}
        finally:
            sys.path.remove(str(ELIF_SRC))
            for name in _MODULE_NAMES:
                sys.modules.pop(name, None)
            sys.modules.update(saved)
        _modules = mods
        return mods


def _try_read(image, form):
    m = _load()
    photo = m["bubbles"].read_photo(image, form)
    m["omr"].check_form_shape(photo.corners.points, form)
    return photo


def read_elif_form(image, form_type: str):
    """Fotoğrafı Elif'in yöntemiyle okur.

    Döndürür: (ReadResult, düzeltilmiş renkli görüntü, balon merkezleri (form, 5, 2)).
    ReadResult ana sistemle uyumludur: cevaplar NUM_QUESTIONS uzunluğa None ile tamamlanır,
    çoklu işaret '*' olur, öğrenci numarası bu formda olmadığı için '?' ile doldurulur.
    """
    errors = []
    for form in _SIZES[form_type]:
        try:
            photo = _try_read(image, form)
        except ValueError as e:      # CornersNotFound da ValueError alt sınıfı
            errors.append(f"{form} soru: {e}")
            continue
        score = template_score(photo.rectified, photo.centers)
        if score >= TEMPLATE_MIN:
            break
        errors.append(f"{form} soru: köşe kareleri bulundu ama balonların yalnızca %{score * 100:.0f}'i "
                      "beklenen yerde")
    else:
        raise ElifFormError("Fotoğraf 20/30 soruluk forma uymadı. " + " | ".join(errors))

    method = _load()["bubbles"].METHOD
    scores = np.asarray(photo.scores[method], dtype=float)
    answers, marked = [], []
    for q in range(1, form + 1):
        a = photo.answers[str(q)]
        if a is None:
            answers.append(None)
            marked.append([])
        elif a.startswith("Çoklu:"):
            letters = [x.strip() for x in a.split(":", 1)[1].split(",")]
            answers.append("*")
            marked.append([L.OPTIONS.index(x) for x in letters if x in L.OPTIONS])
        else:
            answers.append(a)
            marked.append([L.OPTIONS.index(a)])
    pad = L.NUM_QUESTIONS - form
    answers += [None] * pad
    marked += [[] for _ in range(pad)]
    ratios = np.zeros((L.NUM_QUESTIONS, len(L.OPTIONS)))
    ratios[:form, :scores.shape[1]] = scores[:, :len(L.OPTIONS)]
    read = ReadResult(answers=answers, marked=marked, ratios=ratios, student_id="?" * L.ID_DIGITS,
                      id_ratios=np.zeros((L.ID_DIGITS, 10)))
    return read, photo.rectified, np.asarray(photo.centers)


def draw_elif_overlay(rectified, centers, read, key, result):
    """Elif formunun düzeltilmiş görüntüsüne ana sistemle aynı renk kurallarıyla çizer:
    yeşil kalın = doğru, ince yeşil = doğru cevap, kırmızı = yanlış, turuncu = çift işaret."""
    img = rectified.copy() if rectified.ndim == 3 else cv2.cvtColor(rectified, cv2.COLOR_GRAY2BGR)
    radius = max(8, int(np.median(np.diff(centers[0, :, 0]))) // 2) if len(centers) else 12

    def ring(q, oi, color, thickness):
        x, y = centers[q, oi]
        cv2.circle(img, (int(round(x)), int(round(y))), radius, color, thickness, cv2.LINE_AA)

    for item in result.items:
        q = item.number - 1
        if q >= len(centers):
            break
        if item.correct in L.OPTIONS:
            ring(q, L.OPTIONS.index(item.correct), GREEN, 3 if item.status == "correct" else 1)
        if item.status in ("wrong", "multiple"):
            for oi in read.marked[q]:
                ring(q, oi, RED if item.status == "wrong" else ORANGE, 3)

    f = cv2.FONT_HERSHEY_SIMPLEX
    cv2.rectangle(img, (10, 10), (460, 90), (255, 255, 255), -1)
    cv2.putText(img, f"PUAN: {result.score:g} / {result.max_score:g}", (22, 45), f, 0.9, (150, 0, 0), 2, cv2.LINE_AA)
    cv2.putText(img, f"D:{result.n_correct}  Y:{result.n_wrong}  B:{result.n_blank}  Cift:{result.n_multiple}",
                (22, 78), f, 0.6, (0, 0, 0), 2, cv2.LINE_AA)
    return img
