"""Elif'in 20/30 soruluk form okuyucusunun (elif-calisma/) ana sisteme bağlanması."""
import csv
import io
import json
import subprocess
import sys
from pathlib import Path

import cv2
import pytest

import omr
from omr import elif_form
from omr.batch import STATUS_NOT_FORM, process_pages
from omr.documents import Page
from omr.grader import AnswerKey
from omr.keysource import answers_from_json

ROOT = Path(__file__).resolve().parent.parent
ELIF = ROOT / "elif-calisma"
PHOTOS = ELIF / "data" / "input" / "photos"
PHOTO_30 = PHOTOS / "oda lambasında-gölge" / "30D_golge.jpeg"
PHOTO_20 = PHOTOS / "gün ışığında-eğik" / "20A_egik.jpeg"


def _labels(form_id):
    size = form_id[:2]
    with open(PHOTOS / f"labels_{size}.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["form"] == form_id:
                return [None if row[f"S{q}"] == "-" else ("*" if "+" in row[f"S{q}"] else row[f"S{q}"])
                        for q in range(1, int(size) + 1)]
    raise KeyError(form_id)


@pytest.mark.parametrize("path, form_id", [(PHOTO_30, "30D"), (PHOTO_20, "20A")])
def test_auto_detect_reads_real_photo(path, form_id):
    read, rectified, centers = elif_form.read_elif_form(cv2.imread(str(path)), "elif")
    expected = _labels(form_id)
    assert len(centers) == len(expected)
    assert read.answers[:len(expected)] == expected
    assert all(a is None for a in read.answers[len(expected):])
    assert rectified.ndim == 3


def test_main_omr_package_is_not_shadowed():
    elif_form._load()
    import omr as again
    assert again is omr and hasattr(again, "__path__")
    assert Path(elif_form._load()["omr"].__file__).parent == ELIF / "src"


def test_wrong_form_type_is_rejected():
    page = Page("ogrenci_01.jpg", cv2.imread(str(ROOT / "samples" / "ogrenci_01.jpg")))
    key = AnswerKey(list("ABCDE" * 4))
    [sheet] = process_pages([page], key, form_type="elif")
    assert sheet.status == STATUS_NOT_FORM


def test_elif_json_key_format():
    answers, extra = answers_from_json((ELIF / "answer_key.json").read_bytes())
    assert len(answers) == 20 and extra == {}
    assert answers == _labels("20A")


def test_web_grades_elif_form(tmp_path):
    from webapp import create_app
    app = create_app(data_dir=tmp_path, testing=True)
    c = app.test_client()
    data = {
        "form_type": "elif",
        "key_mode": "json",
        "key_json": (io.BytesIO((ELIF / "answer_key.json").read_bytes()), "answer_key.json"),
        "sheets": [(io.BytesIO(PHOTO_20.read_bytes()), "20A_egik.jpeg")],
    }
    r = c.post("/grade", data=data, content_type="multipart/form-data")
    assert r.status_code == 302 and "/results/" in r.headers["Location"]
    job = r.headers["Location"].rsplit("/", 1)[-1]
    saved = json.loads((tmp_path / job / "job.json").read_text(encoding="utf-8"))
    assert saved["settings"]["form_type"] == "elif"
    assert saved["sheets"][0]["status"] == "ok"
    for url in (f"/results/{job}", f"/results/{job}/sheet/0", f"/results/{job}/export.csv",
                f"/results/{job}/img/0.jpg"):
        assert c.get(url).status_code == 200

    v = c.post("/api/validate", data={"form_type": "elif", "file": (io.BytesIO(PHOTO_30.read_bytes()), "a.jpeg")},
               content_type="multipart/form-data").get_json()
    assert v["pages"][0]["is_form"] is True


def test_web_rejects_long_key_for_elif_form(tmp_path):
    from webapp import create_app
    c = create_app(data_dir=tmp_path, testing=True).test_client()
    r = c.post("/api/grade", data={"form_type": "elif20", "key_text": "ABCDE" * 5,
                                    "sheets": (io.BytesIO(PHOTO_20.read_bytes()), "a.jpeg")},
               content_type="multipart/form-data")
    assert r.status_code == 400 and "20" in r.get_json()["error"]


def test_elif_own_test_suite_passes():
    """Elif'in kendi testleri (unittest) ayrı süreçte: onun 'omr.py' modülü ana paketle aynı adı taşıyor."""
    proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ELIF,
                          capture_output=True, text=True, timeout=900)
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-3000:]
