"""Yeni özellik testleri: form doğrulama, PDF/ZIP girişi, anahtar formu, analiz, dışa aktarma, web arayüzü."""
import io as _io
import zipfile

import cv2
import numpy as np
import pytest

from omr import layout as L
from omr.analytics import class_stats
from omr.batch import STATUS_NOT_FORM, process_pages
from omr.detector import letterbox, postprocess
from omr.documents import Page, load_bytes
from omr.export import to_csv, to_xlsx
from omr.formgen import blank_form_pdf, draw_blank_form, fill_form, random_answers, simulate_photo
from omr.grader import AnswerKey, parse_key_text
from omr.keysource import answers_from_json, answers_from_key_sheet
from omr.pipeline import NotAFormError, process_image
from omr.reader import read_form
from omr.validator import validate_form

KEY = "ABCDEABCDEBCDEACDEABEDCBAEDCBADCBAEBCDAE"


@pytest.fixture(scope="module")
def blank():
    return draw_blank_form(2)


@pytest.fixture(scope="module")
def photos(blank):
    rng = np.random.default_rng(42)
    out = []
    for i in range(6):
        ans = random_answers(KEY, rng, p_correct=0.3 + 0.1 * i, p_blank=0.05)
        out.append(simulate_photo(fill_form(blank, ans, f"2024{i:04d}", 2, i), seed=50 + i, rotate_k=i % 4))
    return out


def jpg(img) -> bytes:
    return cv2.imencode(".jpg", img)[1].tobytes()


def pdf_of(images) -> bytes:
    import pymupdf as fitz
    doc = fitz.open()
    for im in images:
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=jpg(im))
    return doc.tobytes()


# ---------------------------------------------------------------- form doğrulama
def _not_form_images(blank):
    rng = np.random.default_rng(0)
    noise = rng.integers(0, 255, (900, 700, 3), np.uint8)
    scene = np.zeros((900, 1200, 3), np.uint8)
    scene[:] = (60, 140, 200)
    for _ in range(25):
        c = tuple(int(v) for v in rng.integers(0, 1200, 2))
        cv2.circle(scene, c, int(rng.integers(20, 140)), tuple(int(v) for v in rng.integers(0, 255, 3)), -1)
    doc = np.full((1400, 1000), 255, np.uint8)
    for y in range(80, 1350, 28):
        cv2.putText(doc, "Lorem ipsum dolor sit amet", (60, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, 0, 2)
    # Sadece köşe işaretçileri + yön çubuğu olan, balonsuz sahte belge (en zor durum)
    fake = np.full((L.FORM_H * 2, L.FORM_W * 2), 255, np.uint8)
    for cx, cy in L.MARKER_CENTERS:
        cv2.rectangle(fake, (cx * 2 - 40, cy * 2 - 40), (cx * 2 + 40, cy * 2 + 40), 0, -1)
    bx, by = L.ORIENT_BAR_CENTER
    cv2.rectangle(fake, (bx * 2 - 70, by * 2 - 16), (bx * 2 + 70, by * 2 + 16), 0, -1)
    checker = cv2.cvtColor((np.indices((900, 900)).sum(0) // 60 % 2 * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    return {"noise": noise, "scene": scene, "text": simulate_photo(doc, seed=1),
            "only_markers": simulate_photo(fake, seed=2), "checker": checker}


def test_real_forms_are_accepted(photos):
    for p in photos:
        v = validate_form(p)
        assert v.is_form and v.verdict == "form" and v.confidence > 0.9


@pytest.mark.parametrize("name", ["noise", "scene", "text", "only_markers", "checker"])
def test_non_forms_are_rejected(blank, name):
    v = validate_form(_not_form_images(blank)[name])
    assert not v.is_form
    assert v.verdict in ("not_form", "suspect")
    assert v.message


def test_tiny_and_dark_images_unreadable():
    assert validate_form(np.full((200, 150, 3), 255, np.uint8)).verdict == "unreadable"
    assert validate_form(np.full((900, 700, 3), 3, np.uint8)).verdict == "unreadable"


def test_damaged_form_not_graded(blank):
    f = blank.copy()
    f[1300:2600, 200:1800] = 255            # cevap alanı silinmiş
    v = validate_form(simulate_photo(f, seed=3))
    assert not v.is_form


def test_process_image_raises_not_a_form(blank):
    with pytest.raises(NotAFormError) as e:
        process_image(_not_form_images(blank)["scene"], AnswerKey(list(KEY)))
    assert e.value.validation.verdict == "not_form"


def test_detector_hook_used_only_for_non_forms(blank, photos):
    class Fake:
        calls = 0

        def detect(self, img):
            Fake.calls += 1
            from omr.detector import Detection
            return [Detection("cat", 0.9, (0, 0, 10, 10))]

    v = validate_form(_not_form_images(blank)["scene"], Fake())
    assert "kedi" in v.message and v.detections[0][0] == "cat"
    validate_form(photos[0], Fake())
    assert Fake.calls == 1


def test_yolo_postprocess():
    img = np.zeros((480, 640, 3), np.uint8)
    lb, s, pad = letterbox(img, 640)
    assert lb.shape == (640, 640, 3)
    out = np.zeros((1, 84, 10), np.float32)
    out[0, :4, 0] = (320, 320, 100, 100)
    out[0, 4 + 15, 0] = 0.9                 # cat
    out[0, :4, 1] = (322, 321, 100, 100)
    out[0, 4 + 15, 1] = 0.8                 # aynı kedi, NMS ile elenmeli
    dets = postprocess(out, s, pad)
    assert [d.label for d in dets] == ["cat"]
    assert dets[0].label_tr == "kedi"


# ---------------------------------------------------------------- PDF / ZIP / TIFF
def test_pdf_pages_are_split_and_graded(photos):
    pages = list(load_bytes(pdf_of(photos[:3]), "sinif.pdf"))
    assert [p.name for p in pages] == ["sinif.pdf - s.1", "sinif.pdf - s.2", "sinif.pdf - s.3"]
    sheets = process_pages(pages, AnswerKey(list(KEY)))
    assert all(s.ok for s in sheets)
    assert [s.result.student_id for s in sheets] == ["20240000", "20240001", "20240002"]


def test_zip_and_multipage_tiff(photos):
    buf = _io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("a/ogr1.jpg", jpg(photos[0]))
        z.writestr("ogr2.pdf", pdf_of([photos[1]]))
        z.writestr("__MACOSX/._ogr1.jpg", b"junk")
        z.writestr("notlar.txt", b"yok sayilir")
    pages = list(load_bytes(buf.getvalue(), "sinif.zip"))
    assert [p.name for p in pages] == ["ogr1.jpg", "ogr2.pdf"]
    ok, tif = cv2.imencodemulti(".tiff", [cv2.cvtColor(p, cv2.COLOR_BGR2GRAY) for p in photos[:2]])
    assert ok
    assert len(list(load_bytes(tif.tobytes(), "tarama.tif"))) == 2


def test_broken_files_reported():
    p = list(load_bytes(b"not an image", "x.jpg"))[0]
    assert p.image is None and p.error
    p = list(load_bytes(b"%PDF-1.4 broken", "x.pdf"))[0]
    assert p.image is None and p.error


def test_blank_form_pdf_is_gradable():
    pages = list(load_bytes(blank_form_pdf(), "bos.pdf"))
    assert len(pages) == 1
    assert validate_form(pages[0].image).is_form


# ---------------------------------------------------------------- cevap anahtarı
@pytest.mark.parametrize("text,expected", [
    ("abcde", list("ABCDE")),
    ("A, B; C | D E", list("ABCDE")),
    ("1-A 2-B 3) C 4.D 5:E", list("ABCDE")),
    ("3-C\n1-A\n2-X", list("AXC")),
])
def test_parse_key_text(text, expected):
    assert parse_key_text(text) == expected


@pytest.mark.parametrize("bad", ["", "ABZ", "1-A 3-C", "41-A"])
def test_parse_key_text_errors(bad):
    with pytest.raises(ValueError):
        parse_key_text(bad)


def test_key_from_filled_key_sheet(blank):
    photo = simulate_photo(fill_form(blank, list(KEY[:25]), "00000000", 2, 9), seed=9)
    answers, warnings = answers_from_key_sheet(jpg(photo), "anahtar.jpg")
    assert "".join(answers) == KEY[:25]
    answers, _ = answers_from_key_sheet(jpg(photo), "anahtar.jpg", n_questions=20)
    assert len(answers) == 20


def test_key_sheet_with_blank_question_rejected(blank):
    ans = list(KEY[:10])
    ans[3] = ""
    photo = simulate_photo(fill_form(blank, ans, "", 2, 1), seed=1)
    with pytest.raises(ValueError, match="boş"):
        answers_from_key_sheet(jpg(photo), "anahtar.jpg")


def test_key_json():
    answers, extra = answers_from_json('{"answers": "ABX", "wrong_penalty": 0.25}'.encode())
    assert answers == ["A", "B", "X"] and extra == {"wrong_penalty": 0.25}


# ---------------------------------------------------------------- okuma kalitesi
def test_half_filled_bubble_flagged_uncertain(blank):
    ans = list(KEY)
    filled = fill_form(blank, ans, "12345678", 2, 0)
    cx, cy = L.answer_bubble_center(5, 1)               # 6. soru B şıkkına yarım işaret
    cv2.ellipse(filled, (cx * 2, cy * 2), (16, 16), 0, 0, 160, 60, -1)
    read = read_form(__import__("omr.align", fromlist=["x"]).align_form(simulate_photo(filled, seed=4)).warped)
    assert 5 in read.uncertain


def test_duplicate_student_ids_warned(photos):
    pages = [Page("a.jpg", photos[0]), Page("b.jpg", photos[0])]
    sheets = process_pages(pages, AnswerKey(list(KEY)))
    assert all(any("Aynı öğrenci numarası" in w for w in s.warnings) for s in sheets)


# ---------------------------------------------------------------- analiz ve dışa aktarma
def test_stats_and_exports(photos, blank):
    pages = [Page(f"o{i}.jpg", p) for i, p in enumerate(photos)] + [Page("kedi.jpg", _not_form_images(blank)["scene"])]
    key = AnswerKey(list(KEY), wrong_penalty=0.25)
    sheets = process_pages(pages, key)
    assert sheets[-1].status == STATUS_NOT_FORM
    st = class_stats(sheets, key, 50)
    scores = [s.result.score for s in sheets if s.ok]
    assert st.n == 6 and st.mean == pytest.approx(np.mean(scores))
    assert sum(c for _, c in st.histogram) == 6
    assert len(st.questions) == 40 and all(0 <= q.p <= 1 for q in st.questions)
    assert sum(st.questions[0].choices.values()) == 6
    assert -1 <= st.questions[0].d <= 1
    csv_text = to_csv(sheets, key).decode("utf-8-sig")
    assert "FORM DEĞİL" in csv_text and csv_text.count("\n") == 8
    from openpyxl import load_workbook
    wb = load_workbook(_io.BytesIO(to_xlsx(sheets, key, st)))
    assert wb.sheetnames == ["Sonuçlar", "Soru Analizi", "Özet"]
    assert wb["Soru Analizi"].max_row == 41


# ---------------------------------------------------------------- web arayüzü
@pytest.fixture()
def client(tmp_path):
    from webapp import create_app
    app = create_app(data_dir=tmp_path, testing=True)
    return app.test_client()


def test_web_full_flow(client, photos, blank):
    r = client.get("/")
    assert r.status_code == 200 and "Cevap anahtarı" in r.get_data(as_text=True)

    data = {"key_mode": "text", "key_text": KEY, "exam_name": "Deneme", "wrong_penalty": "0.25",
            "sheets": [(_io.BytesIO(jpg(photos[0])), "ogr1.jpg"), (_io.BytesIO(pdf_of(photos[1:3])), "sinif.pdf"),
                       (_io.BytesIO(jpg(_not_form_images(blank)["scene"])), "tatil.jpg")]}
    r = client.post("/grade", data=data, content_type="multipart/form-data")
    assert r.status_code == 302
    url = r.headers["Location"]
    page = client.get(url).get_data(as_text=True)
    assert "1 dosya puanlanmadı" in page and "tatil.jpg" in page and "sinif.pdf - s.2" in page

    job = url.rstrip("/").split("/")[-1]
    assert client.get(f"/results/{job}/export.xlsx").status_code == 200
    assert "FORM" in client.get(f"/results/{job}/export.csv").get_data().decode("utf-8-sig")
    js = client.get(f"/results/{job}/export.json").get_json()
    assert len(js["sheets"]) == 4

    # Elle düzeltme puanı günceller
    before = js["sheets"][0]["score"]
    form = {f"q{q}": KEY[q] for q in range(40)}
    form["student_id"] = "11112222"
    client.post(f"/results/{job}/sheet/0", data=form)
    js2 = client.get(f"/results/{job}/export.json").get_json()
    assert js2["sheets"][0]["score"] == 100.0 >= before
    assert js2["sheets"][0]["student_id"] == "11112222"
    assert client.get(f"/results/{job}/sheet/3").status_code == 200   # form olmayan kâğıdın sayfası


def test_web_validate_api(client, photos, blank):
    r = client.post("/api/validate", data={"file": (_io.BytesIO(jpg(photos[0])), "a.jpg")},
                    content_type="multipart/form-data")
    assert r.get_json()["pages"][0]["is_form"] is True
    r = client.post("/api/validate", data={"file": (_io.BytesIO(jpg(_not_form_images(blank)["text"])), "not.jpg")},
                    content_type="multipart/form-data")
    assert r.get_json()["pages"][0]["is_form"] is False


def test_web_key_errors_and_security(client, photos):
    r = client.post("/grade", data={"key_mode": "text", "key_text": "ABZ",
                                    "sheets": [(_io.BytesIO(jpg(photos[0])), "a.jpg")]},
                    content_type="multipart/form-data", follow_redirects=True)
    assert "Cevap anahtarı hatası" in r.get_data(as_text=True)
    r = client.post("/api/grade", data={"key_mode": "text", "key_text": KEY}, content_type="multipart/form-data")
    assert r.status_code == 400
    assert client.get("/results/../../etc/passwd").status_code == 404
    assert client.get("/results/" + "0" * 32).status_code == 404
    assert client.get("/form/bos_form.pdf").data[:5] == b"%PDF-"


def test_web_key_from_sheet(client, photos, blank):
    key_photo = simulate_photo(fill_form(blank, list(KEY), "", 2, 3), seed=3)
    r = client.post("/api/grade", data={"key_mode": "sheet", "key_file": (_io.BytesIO(jpg(key_photo)), "anahtar.jpg"),
                                        "sheets": [(_io.BytesIO(jpg(photos[0])), "a.jpg")]},
                    content_type="multipart/form-data")
    js = r.get_json()
    assert js["key"] == KEY and js["sheets"][0]["status"] == "ok"


# ---------------------------------------------------------------- telefon kamerası ekranı (/mobil)
def test_mobile_page_and_pwa_files(client):
    page = client.get("/mobil").get_data(as_text=True)
    assert "Optik formu çek" in page and 'capture="environment"' in page and "manifest.webmanifest" in page
    man = client.get("/manifest.webmanifest")
    assert man.status_code == 200 and "manifest+json" in man.content_type
    assert man.get_json()["start_url"] == "/mobil"
    for icon in man.get_json()["icons"]:
        assert client.get(icon["src"]).status_code == 200
    sw = client.get("/sw.js")
    assert sw.status_code == 200 and "javascript" in sw.content_type and sw.headers["Service-Worker-Allowed"] == "/"
    for asset in ("/static/mobile.js", "/static/mobile.css", "/static/icons/apple-touch-icon.png"):
        assert client.get(asset).status_code == 200
    assert "/mobil" in client.get("/").get_data(as_text=True)


def test_mobile_key_from_photo(client, blank):
    key_photo = simulate_photo(fill_form(blank, list(KEY), "", 2, 3), seed=5)
    r = client.post("/api/key", data={"key_file": (_io.BytesIO(jpg(key_photo)), "anahtar.jpg")},
                    content_type="multipart/form-data")
    js = r.get_json()
    assert r.status_code == 200 and js["key"] == KEY and js["n"] == len(KEY)
    r = client.post("/api/key", data={"key_file": (_io.BytesIO(jpg(_not_form_images(blank)["scene"])), "x.jpg")},
                    content_type="multipart/form-data")
    assert r.status_code == 422 and "okunamadı" in r.get_json()["error"]
    assert client.post("/api/key", data={}, content_type="multipart/form-data").status_code == 400


def test_mobile_single_photo_flow(client, photos, blank):
    """Telefonun yaptığı istek: tek fotoğraf + yazılı anahtar -> puan ya da 'form değil'."""
    def send(img, name):
        return client.post("/api/grade", data={"key_mode": "text", "key_text": KEY, "exam_name": "Mobil",
                                               "wrong_penalty": "0", "sheets": [(_io.BytesIO(jpg(img)), name)]},
                           content_type="multipart/form-data").get_json()
    js = send(photos[0], "kagit_1.jpg")
    sh = js["sheets"][0]
    assert sh["status"] == "ok" and sh["max_score"] == 100 and len(sh["answers"]) == 40
    assert client.get(f"/results/{js['job_id']}/img/0.jpg").status_code == 200
    for kind in ("scene", "text", "noise"):
        sh = send(_not_form_images(blank)[kind], f"{kind}.jpg")["sheets"][0]
        assert sh["status"] != "ok" and sh["message"]
