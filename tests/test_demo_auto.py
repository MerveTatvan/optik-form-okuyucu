"""Sınıf demosu: otomatik form tanıma (40/20/30), form olmayan fotoğrafı reddetme, PDF giriş/çıkış."""
import io
from pathlib import Path

import cv2
import numpy as np
import pytest

from omr import elif_form
from omr.batch import STATUS_NOT_FORM, STATUS_OK, process_pages
from omr.documents import Page, load_bytes
from omr.formgen import blank_form_pdf, elif_blank_pdf
from omr.grader import AnswerKey

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "elif-calisma" / "data" / "input" / "photos"
PHOTO_20 = PHOTOS / "gün ışığında-eğik" / "20A_egik.jpeg"
PHOTO_30 = PHOTOS / "oda lambasında-gölge" / "30D_golge.jpeg"
STANDARD = ROOT / "samples" / "ogrenci_01.jpg"


def _decoy_page(seed=0, with_text=False):
    """Dört köşesinde siyah kare olan ama balon düzeni olmayan sayfa (Elif'in köşe bulucusunu kandırır)."""
    rng = np.random.default_rng(seed)
    img = np.full((1754, 1240, 3), 255, np.uint8)
    for cx, cy in [(45, 45), (1195, 45), (45, 1709), (1195, 1709)]:
        cv2.rectangle(img, (cx - 14, cy - 14), (cx + 14, cy + 14), (0, 0, 0), -1)
    for _ in range(200):
        cv2.circle(img, (int(rng.integers(100, 1100)), int(rng.integers(100, 1650))), int(rng.integers(10, 40)),
                   (0, 0, 0), 2)
    if with_text:
        for _ in range(30):
            cv2.putText(img, "yazi 123", (int(rng.integers(50, 900)), int(rng.integers(100, 1650))),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2)
    return img


def _non_forms():
    rng = np.random.default_rng(1)
    text = np.full((1600, 1200, 3), 255, np.uint8)
    for i in range(40):
        cv2.putText(text, "Ders notu: goruntu isleme " * 2, (60, 60 + i * 38), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                    (0, 0, 0), 2)
    blobs = np.zeros((1200, 1600, 3), np.uint8)
    for _ in range(30):
        cv2.circle(blobs, (int(rng.integers(0, 1600)), int(rng.integers(0, 1200))), int(rng.integers(50, 300)),
                   tuple(int(x) for x in rng.integers(0, 255, 3)), -1)
    return {
        "gurultu": rng.integers(0, 255, (1200, 900, 3), np.uint8),
        "ders_notu": text,
        "renkli_fotograf": cv2.GaussianBlur(blobs, (51, 51), 0),
        "karanlik": np.full((1200, 900, 3), 5, np.uint8),
        "sahte_kose_daire": _decoy_page(0),
        "sahte_kose_yazi": _decoy_page(3, with_text=True),
        "grafik": cv2.imread(str(ROOT / "elif-calisma" / "results" / "confusion_genel.png")),
    }


def _grade(img, key="ABCDE" * 4, name="x.jpg"):
    [sheet] = process_pages([Page(name, img)], AnswerKey(list(key)), form_type=elif_form.AUTO)
    return sheet


@pytest.mark.parametrize("path, n", [(STANDARD, 40), (PHOTO_20, 20), (PHOTO_30, 30)])
def test_auto_accepts_all_three_forms(path, n):
    key = "ABCDE" * (n // 5)
    sheet = _grade(cv2.imread(str(path)), key)
    assert sheet.status == STATUS_OK, sheet.message
    assert sheet.result.max_score > 0
    if n != 40:
        assert any(f"{n} soruluk form" in w for w in sheet.warnings)


@pytest.mark.parametrize("name", list(_non_forms()))
def test_auto_rejects_non_forms_with_clear_message(name):
    sheet = _grade(_non_forms()[name])
    assert sheet.status == STATUS_NOT_FORM
    assert sheet.message.startswith("Bu fotoğraf uygun bir optik form değil.")


@pytest.mark.parametrize("seed, with_text", [(0, False), (3, True)])
def test_elif_reader_rejects_corner_decoys(seed, with_text):
    with pytest.raises(elif_form.ElifFormError, match="balon"):
        elif_form.read_elif_form(_decoy_page(seed, with_text), "elif")


def test_elif_template_score_separates_real_from_decoy():
    _, rect, centers = elif_form.read_elif_form(cv2.imread(str(PHOTO_20)), "elif20")
    assert elif_form.template_score(rect, centers) >= 0.9


@pytest.mark.parametrize("n", [20, 30])
def test_blank_elif_pdf_round_trip(n):
    pdf = elif_blank_pdf(n)
    assert pdf[:5] == b"%PDF-"
    [page] = list(load_bytes(pdf, f"bos_{n}.pdf"))
    sheet = _grade(page.image, "A" * n, page.name)
    assert sheet.status == STATUS_OK, sheet.message
    assert sheet.result.n_blank == n


def test_blank_standard_pdf_round_trip():
    [page] = list(load_bytes(blank_form_pdf(), "bos_40.pdf"))
    sheet = _grade(page.image, "A" * 40, page.name)
    assert sheet.status == STATUS_OK and sheet.result.n_blank == 40


@pytest.fixture()
def client(tmp_path):
    from webapp import create_app
    return create_app(data_dir=tmp_path, testing=True).test_client()


@pytest.mark.parametrize("n", [20, 30, 40])
def test_blank_pdf_routes(client, n):
    r = client.get(f"/form/bos_form_{n}.pdf")
    assert r.status_code == 200 and r.data[:5] == b"%PDF-"
    assert client.get("/form/bos_form_25.pdf").status_code == 404


def test_api_grade_auto_with_multi_page_pdf(client):
    """Mobil ekranın yaptığı gibi: tek PDF içinde bir 20 soruluk form ve bir form olmayan sayfa."""
    import pymupdf as fitz
    doc = fitz.open()
    for img in (cv2.imread(str(PHOTO_20)), _non_forms()["ders_notu"]):
        ok, jpg = cv2.imencode(".jpg", img)
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=jpg.tobytes())
    pdf = doc.tobytes()
    r = client.post("/api/grade", data={"form_type": "otomatik", "key_text": "ABCDE" * 4,
                                        "sheets": (io.BytesIO(pdf), "sinif.pdf")},
                    content_type="multipart/form-data")
    js = r.get_json()
    assert r.status_code == 200, js
    assert [s["status"] for s in js["sheets"]] == ["ok", "not_form"]
    assert "uygun bir optik form değil" in js["sheets"][1]["message"]
    assert client.get(f"/results/{js['job_id']}/img/0.jpg").status_code == 200


def test_api_validate_auto(client):
    def check(data, name):
        r = client.post("/api/validate", data={"form_type": "otomatik", "file": (io.BytesIO(data), name)},
                        content_type="multipart/form-data")
        return r.get_json()["pages"][0]

    assert check(PHOTO_30.read_bytes(), "a.jpeg")["message"] == "30 soruluk form"
    assert check(STANDARD.read_bytes(), "b.jpg")["is_form"] is True
    ok, png = cv2.imencode(".png", _decoy_page(0))
    assert check(png.tobytes(), "c.png")["is_form"] is False


def test_mobile_page_offers_pdf_and_all_blank_forms(client):
    html = client.get("/mobil").get_data(as_text=True)
    assert 'id="pdf"' in html
    for n in (20, 30):
        assert f"/form/bos_form_{n}.pdf" in html
