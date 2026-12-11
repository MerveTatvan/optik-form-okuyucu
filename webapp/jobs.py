"""Web arayüzündeki puanlama işlerinin (job) diskte saklanması.

Her iş için `web_data/<id>/` klasörü oluşturulur:
    job.json         -> anahtar, ayarlar ve her kâğıdın okunan cevapları
    img/<n>.jpg      -> renkli sonuç görseli

Puan ve istatistikler her seferinde job.json'daki okunan cevaplardan YENİDEN hesaplanır.
Böylece öğretmen bir cevabı elle düzelttiğinde puan, sınıf istatistiği ve Excel dosyası
otomatik olarak tutarlı kalır.
"""
import json
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from omr import layout as L
from omr.analytics import class_stats
from omr.batch import STATUS_OK, SheetResult
from omr.grader import AnswerKey, grade, key_to_dict
from omr.reader import ReadResult

JOB_ID = re.compile(r"^[0-9a-f]{32}$")
MAX_AGE_HOURS = 24


class JobStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    # ---- yol yardımcıları
    def path(self, job_id: str) -> Optional[Path]:
        if not JOB_ID.match(job_id or ""):
            return None
        p = self.root / job_id
        return p if (p / "job.json").exists() else None

    def cleanup(self, max_age_hours: float = MAX_AGE_HOURS) -> None:
        limit = time.time() - max_age_hours * 3600
        for d in self.root.iterdir():
            if d.is_dir() and JOB_ID.match(d.name) and d.stat().st_mtime < limit:
                shutil.rmtree(d, ignore_errors=True)

    # ---- kaydetme / yükleme
    def create(self, key: AnswerKey, settings: dict, sheets: list, key_warnings: list) -> str:
        self.cleanup()
        job_id = uuid.uuid4().hex
        d = self.root / job_id
        (d / "img").mkdir(parents=True)
        data = {"id": job_id, "created": time.time(), "key": key_to_dict(key), "settings": settings,
                "key_warnings": key_warnings, "sheets": []}
        self._add_sheets(d, data, sheets)
        self._write(d, data)
        return job_id

    def append(self, job_id: str, sheets: list) -> list:
        """Var olan işe yeni kâğıtlar ekler (telefondaki toplu çekim). Eklenen sıra numaralarını döndürür."""
        data = self.load(job_id)
        if data is None:
            raise KeyError(job_id)
        start = len(data["sheets"])
        self._add_sheets(self.root / job_id, data, sheets)
        self._write(self.root / job_id, data)
        return list(range(start, len(data["sheets"])))

    @staticmethod
    def _add_sheets(d: Path, data: dict, sheets: list) -> None:
        for s in sheets:
            i = len(data["sheets"])
            rec = {"name": s.name, "status": s.status, "message": s.message, "warnings": s.warnings,
                   "validation": s.validation.to_dict() if s.validation else None, "image": None, "edited": False}
            if s.ok:
                rec.update(answers=s.read.answers, student_id=s.read.student_id, uncertain=s.read.uncertain,
                           uncertain_id=s.read.uncertain_id, ratios=np.round(s.read.ratios, 3).tolist())
                ok, buf = cv2.imencode(".jpg", s.overlay, [cv2.IMWRITE_JPEG_QUALITY, 88])
                if ok:
                    (d / "img" / f"{i}.jpg").write_bytes(buf.tobytes())
                    rec["image"] = f"{i}.jpg"
            data["sheets"].append(rec)

    def load(self, job_id: str) -> Optional[dict]:
        p = self.path(job_id)
        return json.loads((p / "job.json").read_text(encoding="utf-8")) if p else None

    def save(self, data: dict) -> None:
        self._write(self.root / data["id"], data)

    @staticmethod
    def _write(d: Path, data: dict) -> None:
        tmp = d / "job.json.tmp"
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(d / "job.json")


def key_of(data: dict) -> AnswerKey:
    k = data["key"]
    return AnswerKey(list(k["answers"]), k.get("exam_name", ""), k.get("points_per_question") or 0.0,
                     k.get("wrong_penalty") or 0.0)


def rebuild_sheets(data: dict) -> tuple:
    """job.json'dan (anahtar, SheetResult listesi, istatistikler) üretir."""
    key = key_of(data)
    sheets = []
    for rec in data["sheets"]:
        if rec["status"] != STATUS_OK:
            sheets.append(SheetResult(rec["name"], rec["status"], rec["message"], warnings=rec["warnings"]))
            continue
        answers = rec["answers"]
        marked = [[] if a is None else ([L.OPTIONS.index(a)] if a in L.OPTIONS else []) for a in answers]
        read = ReadResult(answers, marked, np.array(rec.get("ratios") or np.zeros((L.NUM_QUESTIONS, 5))),
                          rec["student_id"], np.zeros((L.ID_DIGITS, 10)),
                          uncertain=rec.get("uncertain", []), uncertain_id=rec.get("uncertain_id", []))
        sheets.append(SheetResult(rec["name"], STATUS_OK, rec["message"], read=read, result=grade(read, key),
                                  warnings=rec["warnings"]))
    stats = class_stats(sheets, key, data["settings"].get("pass_threshold", 50.0))
    return key, sheets, stats
