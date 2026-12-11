"""Cevap anahtarını farklı kaynaklardan oluşturma: metin, JSON dosyası ya da taranmış anahtar formu."""
import json
from pathlib import Path
from typing import Optional

from .documents import load_bytes
from .grader import AnswerKey, key_from_read, parse_key_text
from .reader import ReaderParams, read_form
from .validator import validate_form


def answers_from_key_sheet(data: bytes, filename: str, n_questions: int = 0,
                           params: Optional[ReaderParams] = None) -> tuple:
    """Öğretmenin doğru cevapları işaretlediği optik formun fotoğrafı/PDF'inden anahtar okur.

    Döndürür: (cevap listesi, uyarılar). Form değilse ValueError.
    """
    pages = list(load_bytes(data, filename))
    if not pages:
        raise ValueError("Cevap anahtarı dosyasında sayfa bulunamadı.")
    page = pages[0]
    if page.image is None:
        raise ValueError(page.error)
    v = validate_form(page.image)
    if not v.is_form:
        raise ValueError("Cevap anahtarı formu okunamadı: " + v.message)
    read = read_form(v.aligned.warped, params)
    answers, warnings = key_from_read(read, n_questions)
    if len(pages) > 1:
        warnings.append("Cevap anahtarı dosyasında birden fazla sayfa var; yalnızca ilk sayfa kullanıldı.")
    return answers, warnings + list(v.warnings)


def answers_from_json(data: bytes) -> tuple:
    """data/answer_key.json biçimindeki dosyadan (cevaplar, ayarlar) döndürür."""
    try:
        obj = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"JSON cevap anahtarı okunamadı: {e}")
    if isinstance(obj, dict) and obj and "answers" not in obj and all(str(k).strip().isdigit() for k in obj):
        # Elif'in 20/30 soruluk form anahtarı biçimi: {"1": "A", "2": "C", ...}
        nums = sorted(int(k) for k in obj)
        if nums != list(range(1, len(nums) + 1)):
            raise ValueError("JSON cevap anahtarında soru numaraları 1'den başlayıp ardışık olmalı.")
        by_num = {int(k): v for k, v in obj.items()}
        return [str(by_num[n]).strip().upper() for n in nums], {}
    if not isinstance(obj, dict) or "answers" not in obj:
        raise ValueError("JSON dosyasında 'answers' alanı yok.")
    ans = obj["answers"]
    answers = parse_key_text(ans) if isinstance(ans, str) else [str(a).strip().upper() for a in ans]
    extra = {k: obj.get(k) for k in ("exam_name", "points_per_question", "wrong_penalty") if obj.get(k) is not None}
    return answers, extra


def build_key(answers: list, exam_name: str = "", points_per_question: float = 0.0,
              wrong_penalty: float = 0.0) -> AnswerKey:
    return AnswerKey(answers=answers, exam_name=exam_name, points_per_question=points_per_question or 0.0,
                     wrong_penalty=wrong_penalty or 0.0)


def load_key_any(path, n_questions: int = 0) -> tuple:
    """Komut satırı için: .json, metin (.txt) ya da form görüntüsü/PDF'ten AnswerKey üretir."""
    p = Path(path)
    data = p.read_bytes()
    ext = p.suffix.lower()
    if ext == ".json":
        answers, extra = answers_from_json(data)
        return build_key(answers, **extra), []
    if ext == ".txt":
        return build_key(parse_key_text(data.decode("utf-8-sig"))), []
    answers, warnings = answers_from_key_sheet(data, p.name, n_questions)
    return build_key(answers, exam_name=p.stem), warnings
