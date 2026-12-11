"""Optik form okuyucu web arayüzü (Flask).

Çalıştırma:
    python main.py web                 # http://127.0.0.1:5000
    python main.py web --host 0.0.0.0  # aynı Wi-Fi'deki telefondan erişim

Tüm işlem yerel bilgisayarda yapılır; görüntüler hiçbir dış servise gönderilmez.
"""
import json
import math
import os
import secrets
from pathlib import Path

from flask import (Flask, Response, abort, flash, jsonify, redirect, render_template, request, send_from_directory,
                   url_for)

from omr import elif_form
from omr import layout as L
from omr.batch import process_pages
from omr.detector import load_default_detector
from omr.documents import SUPPORTED_EXTS, load_bytes
from omr.export import to_csv, to_xlsx
from omr.formgen import blank_form_pdf, elif_blank_pdf
from omr.grader import CANCELLED, parse_key_text
from omr.keysource import answers_from_json, answers_from_key_sheet, build_key
from omr.reader import ReaderParams
from omr.validator import validate_form
from omr import qrform

from omr.grader import key_to_dict

from .jobs import JobStore, key_of, rebuild_sheets

ROOT = Path(__file__).resolve().parent.parent


def _float(value, default=0.0, lo=None, hi=None):
    try:
        v = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return default
    if math.isnan(v):
        return default
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def create_app(data_dir=None, testing: bool = False) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("OMR_SECRET_KEY") or secrets.token_hex(16),
        MAX_CONTENT_LENGTH=int(os.environ.get("OMR_MAX_UPLOAD_MB", "150")) * 1024 * 1024,
        TESTING=testing,
    )
    store = JobStore(data_dir or os.environ.get("OMR_DATA_DIR") or ROOT / "web_data")
    exams = qrform.ExamStore(store.root / "exams.json")
    detector = load_default_detector()
    app.extensions["omr_store"] = store
    app.extensions["omr_exams"] = exams

    @app.template_filter("pct")
    def pct(v):
        return "-" if v is None or (isinstance(v, float) and math.isnan(v)) else f"%{v * 100:.0f}"

    @app.template_filter("num")
    def num(v, digits=2):
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return "-"
        return f"{v:.{digits}f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)

    @app.context_processor
    def globals_():
        return {"OPTIONS": L.OPTIONS, "NUM_QUESTIONS": L.NUM_QUESTIONS, "detector_on": detector is not None,
                "FORM_TYPES": elif_form.FORM_TYPES,
                "accept": ",".join(sorted(SUPPORTED_EXTS))}

    # ------------------------------------------------------------------ sayfalar
    @app.get("/")
    def index():
        return render_template("index.html")

    @app.post("/grade")
    def grade_route():
        try:
            key, key_warnings, settings = _key_from_request()
        except ValueError as e:
            flash(f"Cevap anahtarı hatası: {e}", "error")
            return redirect(url_for("index"))
        files = [f for f in request.files.getlist("sheets") if f and f.filename]
        if not files:
            flash("En az bir optik form (görüntü, PDF veya ZIP) yükleyin.", "error")
            return redirect(url_for("index"))
        pages = []
        for f in files:
            pages += list(load_bytes(f.read(), Path(f.filename).name))
        params = ReaderParams(dark_level=int(settings["dark_level"]), mark_ratio=settings["mark_ratio"])
        sheets = process_pages(pages, key, params, detector, settings["form_type"])
        job_id = store.create(key, settings, sheets, key_warnings)
        return redirect(url_for("results", job_id=job_id))

    @app.get("/results/<job_id>")
    def results(job_id):
        data = _job(job_id)
        key, sheets, stats = rebuild_sheets(data)
        rows = list(zip(range(len(sheets)), sheets, data["sheets"]))
        return render_template("results.html", data=data, key=key, rows=rows, stats=stats,
                               n_rejected=sum(1 for s in sheets if not s.ok))

    @app.route("/results/<job_id>/sheet/<int:idx>", methods=["GET", "POST"])
    def sheet(job_id, idx):
        data = _job(job_id)
        if not 0 <= idx < len(data["sheets"]):
            abort(404)
        rec = data["sheets"][idx]
        if request.method == "POST" and rec["status"] == "ok":
            sid = "".join(c for c in request.form.get("student_id", "") if c.isdigit() or c == "?")[:L.ID_DIGITS]
            answers = []
            for q in range(L.NUM_QUESTIONS):
                v = request.form.get(f"q{q}", rec["answers"][q] or "")
                answers.append(None if v in ("", "-") else ("*" if v == "*" else (v if v in L.OPTIONS else None)))
            if answers != rec["answers"] or sid != rec["student_id"]:
                rec["answers"], rec["student_id"], rec["edited"] = answers, sid.ljust(L.ID_DIGITS, "?"), True
                rec["uncertain"] = []
                note = "Öğretmen tarafından elle düzeltildi."
                rec["warnings"] = [w for w in rec["warnings"] if not w.startswith("Şüpheli") and w != note] + [note]
                store.save(data)
                flash("Değişiklikler kaydedildi, puan yeniden hesaplandı.", "ok")
            return redirect(url_for("sheet", job_id=job_id, idx=idx))
        key, sheets, _ = rebuild_sheets(data)
        return render_template("sheet.html", data=data, rec=rec, s=sheets[idx], idx=idx, key=key,
                               n=len(data["sheets"]))

    @app.get("/results/<job_id>/img/<name>")
    def image(job_id, name):
        p = store.path(job_id)
        if p is None:
            abort(404)
        return send_from_directory(p / "img", name)

    @app.get("/results/<job_id>/export.<fmt>")
    def export(job_id, fmt):
        data = _job(job_id)
        key, sheets, stats = rebuild_sheets(data)
        base = (key.exam_name or "sonuclar").replace(" ", "_")
        if fmt == "csv":
            return _download(to_csv(sheets, key), f"{base}.csv", "text/csv; charset=utf-8")
        if fmt == "xlsx":
            return _download(to_xlsx(sheets, key, stats), f"{base}.xlsx",
                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        if fmt == "json":
            return _download(json.dumps(_api_payload(data, sheets, stats), ensure_ascii=False, indent=2).encode(),
                             f"{base}.json", "application/json")
        abort(404)

    @app.get("/form/bos_form.pdf")
    def blank_pdf():
        return _download(blank_form_pdf(), "bos_optik_form.pdf", "application/pdf")

    @app.get("/form/bos_form_<int:n>.pdf")
    def blank_pdf_n(n):
        """40 (standart), 20 ve 30 soruluk boş formlar; yazdırıp demo için doldurulabilir."""
        if n == L.NUM_QUESTIONS:
            return blank_pdf()
        if n not in (20, 30):
            abort(404)
        return _download(elif_blank_pdf(n), f"bos_optik_form_{n}_soru.pdf", "application/pdf")

    # ------------------------------------------------------------------ mobil (telefon kamerası)
    @app.get("/mobil")
    def mobile():
        """Telefonda kamerayla çekip anında puanlama ekranı (ana ekrana eklenebilir web uygulaması)."""
        return render_template("mobile.html")

    @app.get("/offline/omr.zip")
    def offline_bundle():
        """İnternetsiz mod için okuyucunun Python kodu (telefonda Pyodide ile çalışır)."""
        return Response(offline_zip(), mimetype="application/zip", headers={"Cache-Control": "no-cache"})

    @app.get("/manifest.webmanifest")
    def manifest():
        return send_from_directory(app.static_folder, "manifest.webmanifest",
                                   mimetype="application/manifest+json", max_age=0)

    @app.get("/sw.js")
    def service_worker():
        # Kök adresten sunulur ki uygulamanın tamamını kapsayabilsin.
        resp = send_from_directory(app.static_folder, "sw.js", mimetype="text/javascript", max_age=0)
        resp.headers["Service-Worker-Allowed"] = "/"
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    # ------------------------------------------------------------------ JSON API
    @app.post("/api/validate")
    def api_validate():
        """Tek dosyayı (görüntü/PDF) hızlıca denetler: her sayfa optik form mu?"""
        f = request.files.get("file")
        if not f or not f.filename:
            return jsonify(error="Dosya yok"), 400
        form_type = _form_type(request.form)
        out = []
        for page in load_bytes(f.read(), Path(f.filename).name):
            if page.image is None:
                out.append({"page": page.name, "is_form": False, "verdict": "error", "message": page.error})
                continue
            if form_type == elif_form.AUTO:
                v = validate_form(page.image, detector)
                if v.is_form:
                    d = v.to_dict()
                    d.update(page=page.name, message="40 soruluk standart form")
                    out.append(d)
                    continue
                try:
                    _, _, centers = elif_form.read_elif_form(page.image, "elif")
                    out.append({"page": page.name, "is_form": True, "verdict": "form",
                                "message": f"{len(centers)} soruluk form"})
                except elif_form.ElifFormError:
                    d = v.to_dict()
                    d.update(page=page.name, message="Bu fotoğraf uygun bir optik form değil. " + v.message)
                    out.append(d)
                continue
            if elif_form.is_elif(form_type):
                try:
                    _, _, centers = elif_form.read_elif_form(page.image, form_type)
                    out.append({"page": page.name, "is_form": True, "verdict": "form",
                                "message": f"{len(centers)} soruluk form"})
                except elif_form.ElifFormError as e:
                    out.append({"page": page.name, "is_form": False, "verdict": "not_form", "message": str(e)})
                continue
            v = validate_form(page.image, detector).to_dict()
            v["page"] = page.name
            out.append(v)
        return jsonify(pages=out)

    @app.post("/api/key")
    def api_key():
        """Doğru cevapları işaretlenmiş anahtar formunun fotoğrafından cevap anahtarını okur."""
        f = request.files.get("key_file")
        if not f or not f.filename:
            return jsonify(error="Cevap anahtarı formunun fotoğrafı yok"), 400
        n_q = int(_float(request.form.get("n_questions"), 0, 0, L.NUM_QUESTIONS))
        try:
            answers, warnings = answers_from_key_sheet(f.read(), Path(f.filename).name, n_q)
        except ValueError as e:
            return jsonify(error=str(e)), 422
        return jsonify(key="".join(answers), n=len(answers), warnings=warnings)

    @app.post("/api/grade")
    def api_grade():
        """Programatik kullanım: form alanları web formuyla aynı, sonuç JSON döner.

        Ek alanlar (telefon ekranı kullanır):
            job_id  : verilirse ve anahtar aynıysa kâğıtlar bu işe EKLENİR (toplu çekim, sınıf listesi).
            exam_id : telefonda seçili QR'lı sınav; kâğıttaki QR başka sınavı gösterirse uyarı verilir.
            Anahtar boş gönderilirse kâğıttaki QR koddan sınav (anahtar, form tipi, ad) bulunur.
        """
        pages = []
        for f in request.files.getlist("sheets"):
            if f and f.filename:
                pages += list(load_bytes(f.read(), Path(f.filename).name))
        if not pages:
            return jsonify(error="Optik form dosyası yok"), 400
        qrs = [qrform.decode_qr(p.image) if p.image is not None else None for p in pages]
        exam = exams.get(request.form.get("exam_id", ""))
        from_qr = False
        if not request.form.get("key_text", "").strip() and request.form.get("key_mode", "text") == "text":
            exam = next((exams.get(q["id"]) for q in qrs if q and exams.get(q["id"])), None)
            if exam is None:
                msg = ("Cevap anahtarı girilmedi ve kâğıtta bu bilgisayarda kayıtlı bir sınavın QR kodu bulunamadı."
                       if any(qrs) else "Cevap anahtarı girilmedi ve kâğıtta QR kod bulunamadı.")
                return jsonify(error=msg), 400
            from_qr = True
        try:
            key, key_warnings, settings = _key_from_request(exam if from_qr else None)
        except ValueError as e:
            return jsonify(error=str(e)), 400
        params = ReaderParams(dark_level=int(settings["dark_level"]), mark_ratio=settings["mark_ratio"])
        sheets = process_pages(pages, key, params, detector, settings["form_type"])
        for sheet, q in zip(sheets, qrs):
            if q and exam and q["id"] != exam.id:
                other = exams.get(q["id"])
                sheet.warnings.append(f"Bu kâğıdın QR kodu başka bir sınava ait: {other.name if other else q['name']}. "
                                      "Doğru cevap anahtarıyla okunduğundan emin olun.")
        job_id, new_idx = request.form.get("job_id", ""), None
        old = store.load(job_id) if job_id else None
        if old is not None and old["key"] == key_to_dict(key):
            new_idx = store.append(job_id, sheets)
        else:
            job_id = store.create(key, settings, sheets, key_warnings)
            new_idx = list(range(len(sheets)))
        data = store.load(job_id)
        _, all_sheets, stats = rebuild_sheets(data)
        payload = _api_payload(data, all_sheets, stats)
        payload["new"] = new_idx
        for i, q in zip(new_idx, qrs):
            payload["sheets"][i]["qr"] = q
        payload["exam"] = _exam_json(exam) if exam else None
        payload["results_url"] = url_for("results", job_id=job_id, _external=True)
        return jsonify(payload)

    # ------------------------------------------------------------------ QR'lı sınavlar
    @app.post("/api/exam")
    def api_exam_create():
        """Sınav tanımla: QR'lı boş form PDF'i ve sınav kimliği döner."""
        form = request.form
        ft = form.get("form_type", elif_form.STANDARD)
        try:
            key = parse_key_text(form.get("key_text", ""))
            if not key:
                raise ValueError("Cevap anahtarı boş.")
            exam = exams.create(form.get("exam_name", ""), ft, "".join(key),
                                _float(form.get("wrong_penalty"), 0.0, 0, 1))
        except ValueError as e:
            return jsonify(error=str(e)), 400
        return jsonify(exam=_exam_json(exam))

    @app.get("/api/exam/<exam_id>")
    def api_exam_get(exam_id):
        exam = exams.get(exam_id)
        return jsonify(exam=_exam_json(exam)) if exam else (jsonify(error="Sınav bulunamadı."), 404)

    @app.post("/api/qr")
    def api_qr():
        """Fotoğraftaki QR kodu çözer ve sınavı (anahtar dahil) döndürür: telefonda 'QR'lı formu okut'."""
        f = request.files.get("file")
        if not f or not f.filename:
            return jsonify(error="Dosya yok"), 400
        for page in load_bytes(f.read(), Path(f.filename).name):
            q = qrform.decode_qr(page.image) if page.image is not None else None
            if q:
                exam = exams.get(q["id"])
                if exam is None:
                    return jsonify(error=f"QR kod okundu ({q['name'] or q['id']}) ama bu sınav bu bilgisayarda "
                                         "kayıtlı değil.", qr=q), 404
                return jsonify(exam=_exam_json(exam))
        return jsonify(error="Fotoğrafta QR kod bulunamadı. QR kod net ve kadrajın içinde olsun."), 422

    @app.get("/form/sinav/<exam_id>.pdf")
    def exam_pdf(exam_id):
        exam = exams.get(exam_id)
        if exam is None:
            abort(404)
        name = "".join(c if c.isalnum() else "_" for c in qrform.ascii_text(exam.name))[:40] or "sinav"
        return _download(qrform.qr_form_pdf(exam), f"{name}_qr_form.pdf", "application/pdf")

    def _exam_json(exam):
        d = exam.to_dict()
        d["n"] = qrform.FORM_SIZES[exam.form_type]
        d["pdf_url"] = url_for("exam_pdf", exam_id=exam.id)
        return d

    @app.errorhandler(413)
    def too_large(_):
        flash("Yüklenen dosyalar çok büyük. Daha az dosyayla tekrar deneyin.", "error")
        return redirect(url_for("index"))

    # ------------------------------------------------------------------ yardımcılar
    def _job(job_id):
        data = store.load(job_id)
        if data is None:
            abort(404)
        return data

    def _form_type(form):
        ft = form.get("form_type", elif_form.STANDARD)
        return ft if ft in elif_form.FORM_TYPES else elif_form.STANDARD

    def _key_from_request(exam=None):
        form = request.form
        if exam is not None:            # anahtar kâğıttaki QR koddan
            form = {**form.to_dict(), "key_mode": "text", "key_text": exam.key, "form_type": exam.form_type,
                    "exam_name": form.get("exam_name") or exam.name,
                    "wrong_penalty": form.get("wrong_penalty") or str(exam.wrong_penalty)}
        mode = form.get("key_mode", "text")
        form_type = _form_type(form)
        max_q = elif_form.max_questions(form_type)
        n_q = int(_float(form.get("n_questions"), 0, 0, max_q))
        extra, warnings = {}, []
        if mode == "sheet" and elif_form.is_elif(form_type):
            raise ValueError("Anahtar formu yükleme yalnızca standart formda var. 20/30 soruluk form için "
                             "anahtarı elle yazın ya da JSON dosyası seçin.")
        if mode == "sheet":
            f = request.files.get("key_file")
            if not f or not f.filename:
                raise ValueError("Cevap anahtarı formunun fotoğrafını ya da PDF'ini yükleyin.")
            answers, warnings = answers_from_key_sheet(f.read(), Path(f.filename).name, n_q)
        elif mode == "json":
            f = request.files.get("key_json")
            if not f or not f.filename:
                raise ValueError("JSON cevap anahtarı dosyası seçin.")
            answers, extra = answers_from_json(f.read())
        else:
            answers = parse_key_text(form.get("key_text", ""))
        if n_q and mode != "sheet":
            if len(answers) < n_q:
                raise ValueError(f"Soru sayısı {n_q} ama anahtarda {len(answers)} cevap var.")
            answers = answers[:n_q]
        if len(answers) > max_q:
            raise ValueError(f"Seçilen form en fazla {max_q} soruluk ama anahtarda {len(answers)} cevap var.")
        penalty = _float(form.get("wrong_penalty"), extra.get("wrong_penalty", 0.0), 0, 1)
        ppq = _float(form.get("points_per_question"), extra.get("points_per_question", 0.0), 0, 1000)
        name = (form.get("exam_name") or extra.get("exam_name") or "Sınav").strip()[:120]
        key = build_key(answers, name, ppq, penalty)
        n_cancel = sum(a == CANCELLED for a in key.answers)
        if n_cancel:
            warnings.append(f"{n_cancel} soru iptal (X) olarak işaretli; herkese doğru sayılacak.")
        settings = {
            "pass_threshold": _float(form.get("pass_threshold"), 50.0, 0, 100),
            "dark_level": _float(form.get("dark_level"), ReaderParams.dark_level, 50, 250),
            "mark_ratio": _float(form.get("mark_ratio"), ReaderParams.mark_ratio, 0.05, 0.95),
            "key_mode": mode,
            "form_type": form_type,
        }
        return key, warnings, settings

    return app


def offline_zip() -> bytes:
    """omr/ paketi, Elif'in okuyucusu ve QR'lı form için boş form görselleri: telefonda çalışacak kod."""
    import io as _io
    import zipfile
    files = sorted((ROOT / "omr").glob("*.py"))
    files += [ROOT / "elif-calisma" / "src" / f"{m}.py" for m in ("omr", "corners", "bubbles")]
    from omr.formgen import ELIF_BLANKS
    files += list(ELIF_BLANKS.values())
    buf = _io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(ROOT).as_posix())
    return buf.getvalue()


def _download(data: bytes, filename: str, mimetype: str) -> Response:
    from urllib.parse import quote
    disp = f"attachment; filename=\"{filename.encode('ascii', 'ignore').decode() or 'dosya'}\"; " \
           f"filename*=UTF-8''{quote(filename)}"
    return Response(data, mimetype=mimetype, headers={"Content-Disposition": disp})


def _api_payload(data: dict, sheets: list, stats) -> dict:
    def clean(v):
        return None if isinstance(v, float) and math.isnan(v) else v

    key = key_of(data)
    return {
        "job_id": data["id"],
        "exam_name": key.exam_name,
        "key": "".join(key.answers),
        "key_warnings": data.get("key_warnings", []),
        "stats": {"n": stats.n, "mean": round(stats.mean, 2), "median": round(stats.median, 2),
                  "std": round(stats.std, 2), "min": stats.min, "max": stats.max, "n_pass": stats.n_pass,
                  "pass_threshold": stats.pass_threshold, "kr20": clean(round(stats.kr20, 3))},
        "sheets": [
            {"name": s.name, "status": s.status, "message": s.message, "warnings": s.warnings,
             **({"student_id": s.result.student_id, "score": s.result.score, "max_score": s.result.max_score,
                 "correct": s.result.n_correct, "wrong": s.result.n_wrong, "blank": s.result.n_blank,
                 "multiple": s.result.n_multiple, "answers": s.answers_string(key.n)} if s.ok else {}),
             "validation": rec.get("validation")}
            for s, rec in zip(sheets, data["sheets"])
        ],
        "questions": [{"number": q.number, "key": q.key, "p": round(q.p, 3), "d": clean(round(q.d, 3)),
                       "note": q.note, "choices": q.choices} for q in stats.questions],
    }
