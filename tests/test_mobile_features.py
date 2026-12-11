"""Telefon ekranının 2. sürümü: QR'lı sınavlar, toplu çekim (sınıf listesine ekleme), internetsiz okuma
(Pyodide paketi), statik kopya."""
import io
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import cv2
import pytest

from omr import offline, qrform
from omr.batch import process_pages
from omr.documents import Page, load_bytes
from omr.formgen import simulate_photo
from omr.grader import AnswerKey

ROOT = Path(__file__).resolve().parent.parent
PHOTO_20 = ROOT / "elif-calisma" / "data" / "input" / "photos" / "gün ışığında-düz" / "20B_gun_duz.jpeg"
KEY_20 = "ACBDEABCDEABCDEACBED"


# ------------------------------------------------------------------ QR kod
def test_payload_round_trip_and_no_answer_key_inside():
    ex = qrform.Exam("0a1b2c3d", "10-A Matematik Çağrı | 1. Yazılı", "elif20", KEY_20)
    text = qrform.payload(ex)
    assert KEY_20 not in text                        # anahtar QR'da yok: öğrenci okutsa da göremez
    info = qrform.parse_payload(text)
    assert info["id"] == "0a1b2c3d" and info["form_type"] == "elif20"
    assert qrform.parse_payload("baska bir qr") is None
    assert qrform.parse_payload("OFO1|xyz|elif20|a") is None


@pytest.mark.parametrize("form_type, n", [("standart", 40), ("elif20", 20), ("elif30", 30)])
def test_qr_forms_are_read_by_both_readers_and_qr_decodes(form_type, n):
    ex = qrform.Exam("12345678", "Deneme", form_type, "A" * n)
    [page] = list(load_bytes(qrform.qr_form_pdf(ex), "f.pdf"))
    assert qrform.decode_qr(page.image)["id"] == "12345678"
    [sheet] = process_pages([page], AnswerKey(list("A" * n)), form_type="otomatik")
    assert sheet.status == "ok", sheet.message
    assert sheet.result.n_blank == n


def test_qr_decodes_from_simulated_phone_photo():
    img = qrform.qr_form_image(qrform.Exam("12345678", "10-A Matematik 1. Yazili", "standart", "A" * 40))
    hits = sum(qrform.decode_qr(simulate_photo(img, seed=s, rotate_k=s)) is not None for s in range(8))
    assert hits >= 7


def test_exam_store(tmp_path):
    store = qrform.ExamStore(tmp_path / "exams.json")
    ex = store.create("Sınav", "elif20", KEY_20, 0.25)
    assert store.get(ex.id) == ex
    assert store.get("../etc") is None and store.get("00000000") is None
    with pytest.raises(ValueError):
        store.create("Uzun", "elif20", "A" * 21)


# ------------------------------------------------------------------ web API
@pytest.fixture()
def client(tmp_path):
    from webapp import create_app
    return create_app(data_dir=tmp_path, testing=True).test_client()


def _post(client, url, **data):
    return client.post(url, data=data, content_type="multipart/form-data")


def test_qr_exam_flow_key_comes_from_qr(client):
    ex = _post(client, "/api/exam", exam_name="QR Sınav", key_text=KEY_20, form_type="elif20").get_json()["exam"]
    pdf = client.get(ex["pdf_url"]).data
    assert pdf[:5] == b"%PDF-"
    assert _post(client, "/api/qr", file=(io.BytesIO(pdf), "f.pdf")).get_json()["exam"]["key"] == KEY_20
    # anahtar gönderilmeden: kâğıttaki QR'dan bulunur
    js = _post(client, "/api/grade", form_type="otomatik", sheets=(io.BytesIO(pdf), "f.pdf")).get_json()
    assert js["exam"]["id"] == ex["id"] and js["key"] == KEY_20 and js["exam_name"] == "QR Sınav"
    assert js["sheets"][0]["status"] == "ok" and js["sheets"][0]["qr"]["id"] == ex["id"]


def test_grade_without_key_or_qr_is_rejected(client):
    r = _post(client, "/api/grade", form_type="otomatik", sheets=(io.BytesIO(PHOTO_20.read_bytes()), "a.jpeg"))
    assert r.status_code == 400 and "QR" in r.get_json()["error"]


def test_unknown_qr_is_reported(client):
    img = qrform.qr_form_image(qrform.Exam("deadbeef", "Yabanci", "elif20", KEY_20))
    ok, png = cv2.imencode(".png", img)
    r = _post(client, "/api/qr", file=(io.BytesIO(png.tobytes()), "q.png"))
    assert r.status_code == 404 and r.get_json()["qr"]["id"] == "deadbeef"


def test_batch_appends_to_same_class_list(client):
    base = dict(form_type="otomatik", key_text=KEY_20, exam_name="Toplu")
    a = _post(client, "/api/grade", **base, sheets=(io.BytesIO(PHOTO_20.read_bytes()), "a.jpeg")).get_json()
    b = _post(client, "/api/grade", **base, job_id=a["job_id"],
              sheets=(io.BytesIO(PHOTO_20.read_bytes()), "b.jpeg")).get_json()
    assert b["job_id"] == a["job_id"] and b["new"] == [1] and b["stats"]["n"] == 2
    assert client.get(f"/results/{a['job_id']}/img/1.jpg").status_code == 200
    assert client.get(f"/results/{a['job_id']}/export.xlsx").status_code == 200
    # anahtar değişince yeni liste açılır
    c = _post(client, "/api/grade", form_type="otomatik", key_text="A" * 20, exam_name="Toplu",
              job_id=a["job_id"], sheets=(io.BytesIO(PHOTO_20.read_bytes()), "c.jpeg")).get_json()
    assert c["job_id"] != a["job_id"] and c["new"] == [0]


def test_qr_of_other_exam_warns(client):
    ex = _post(client, "/api/exam", exam_name="Başka", key_text="A" * 20, form_type="elif20").get_json()["exam"]
    pdf = client.get(ex["pdf_url"]).data
    other = _post(client, "/api/exam", exam_name="Seçili", key_text=KEY_20, form_type="elif20").get_json()["exam"]
    js = _post(client, "/api/grade", form_type="otomatik", key_text=KEY_20, exam_id=other["id"],
               sheets=(io.BytesIO(pdf), "f.pdf")).get_json()
    assert any("başka bir sınava ait: Başka" in w for w in js["sheets"][0]["warnings"])


def test_mobile_page_has_new_controls(client):
    html = client.get("/mobil").get_data(as_text=True)
    for needle in ('id="voice"', 'id="batch"', 'id="offline"', 'id="qrPhoto"', 'id="qrCreate"', 'id="gallery" multiple',
                   'id="pdf" multiple', 'data-tab="questions"', 'id="shareClassBtn"'):
        assert needle in html, needle
    assert "OFO_STATIC" not in html


# ------------------------------------------------------------------ internetsiz (Pyodide) paketi
def test_offline_grade_matches_server_pipeline():
    res = json.loads(offline.grade_image(PHOTO_20.read_bytes(), "a.jpeg", KEY_20))
    [sheet] = process_pages([Page("a", cv2.imread(str(PHOTO_20)))], AnswerKey(list(KEY_20)), form_type="otomatik")
    assert res["status"] == "ok" and res["score"] == sheet.result.score
    assert res["answers"] == sheet.answers_string(20) and res["image"].startswith("data:image/jpeg;base64,")


def test_offline_uses_exam_from_qr_and_rejects_non_forms():
    ex = qrform.Exam("abcd1234", "Telefon", "elif30", "AB" * 15)
    ok, png = cv2.imencode(".png", qrform.qr_form_image(ex))
    res = json.loads(offline.grade_image(png.tobytes(), "q.png", "", exams_json=json.dumps({ex.id: ex.to_dict()})))
    assert res["status"] == "ok" and res["exam"]["name"] == "Telefon" and res["blank"] == 30
    res = json.loads(offline.grade_image(png.tobytes(), "q.png", ""))
    assert res["status"] == "error" and "kayıtlı değil" in res["message"]
    bad = (ROOT / "docs" / "web_ana_sayfa.png").read_bytes()
    res = json.loads(offline.grade_image(bad, "x.png", KEY_20))
    assert res["status"] == "not_form" and res["message"].startswith("Bu fotoğraf uygun bir optik form değil.")
    assert offline.qr_form_png(json.dumps(ex.to_dict()))[:4] == b"\x89PNG"


def test_offline_bundle_is_self_contained(client, tmp_path):
    """Telefona giden zip, proje klasörü olmadan da çalışmalı (Pyodide'de başka dosya yok)."""
    data = client.get("/offline/omr.zip").data
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = set(z.namelist())
        z.extractall(tmp_path / "app")
    assert {"omr/offline.py", "elif-calisma/src/bubbles.py", "elif-calisma/data/input/omr_blank_30q.png"} <= names
    shutil.copy(PHOTO_20, tmp_path / "foto.jpeg")
    code = ("import sys, json; sys.path.insert(0, 'app'); from omr import offline; "
            f"r = json.loads(offline.grade_image(open('foto.jpeg','rb').read(), 'a', '{KEY_20}')); "
            "print(r['status'], r['score'])")
    out = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert out.stdout.split() == ["ok", "80.0"], out.stderr


# ------------------------------------------------------------------ statik kopya
def test_build_mobile_static_site(tmp_path):
    from webapp.static_build import build
    out = build(tmp_path / "site")
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "window.OFO_STATIC = true" in html
    assert 'href="/' not in html and 'src="/' not in html            # alt klasörde de çalışsın
    for f in ("sw.js", "omr.zip", "manifest.webmanifest", "static/mobile.js", "static/offline-worker.js",
              "form/bos_form_40.pdf", "form/bos_form_20.pdf", "form/bos_form_30.pdf", ".nojekyll"):
        assert (out / f).exists(), f
    assert json.loads((out / "manifest.webmanifest").read_text(encoding="utf-8"))["start_url"] == "./"


@pytest.mark.skipif(shutil.which("node") is None, reason="node yok")
@pytest.mark.parametrize("name", ["mobile.js", "offline-worker.js", "sw.js", "app.js"])
def test_javascript_syntax(name):
    out = subprocess.run(["node", "--check", str(ROOT / "webapp" / "static" / name)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
