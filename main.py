"""Optik form okuyucu - komut satırı arayüzü.

Örnekler:
    python main.py generate-form                       # yazdırılacak boş formu üretir (PNG, --pdf ile PDF)
    python main.py demo                                # örnek fotoğraflar üretir ve puanlar
    python main.py grade samples --key data/answer_key.json --debug
    python main.py grade sinif.pdf --key anahtar_formu.jpg --xlsx
    python main.py grade foto.jpeg --form elif --key elif-calisma/answer_key.json   # 20/30 soruluk form
    python main.py validate foto.jpg                   # görüntü optik form mu?
    python main.py web                                 # web arayüzünü başlatır (http://127.0.0.1:5000)
    python main.py web --host 0.0.0.0 --port 8000      # aynı Wi-Fi'deki telefondan: http://<ip>:8000/mobil
    python main.py build-mobile --out site             # telefon ekranının sunucusuz (internetsiz) kopyası
"""
import argparse
import sys
from pathlib import Path

from omr import elif_form, io
from omr.analytics import class_stats
from omr.batch import process_pages
from omr.detector import load_default_detector
from omr.documents import load_path
from omr.export import to_csv, to_xlsx
from omr.formgen import blank_form_pdf, draw_blank_form, make_demo_samples
from omr.keysource import load_key_any
from omr.reader import ReaderParams
from omr.validator import validate_form

ROOT = Path(__file__).resolve().parent


def cmd_generate_form(args):
    out = Path(args.out)
    if args.pdf or out.suffix.lower() == ".pdf":
        out = out.with_suffix(".pdf")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blank_form_pdf())
    else:
        io.imwrite(out, draw_blank_form(scale=args.scale))
    print(f"Boş form kaydedildi: {out}")
    print("Yazdırırken 'Gerçek boyut / %100' seçin ve köşe karelerinin kesilmediğinden emin olun.")


def cmd_grade(args):
    if elif_form.is_elif(args.form) and Path(args.key).suffix.lower() not in (".json", ".txt"):
        sys.exit("20/30 soruluk formda cevap anahtarı .json ya da .txt olmalı.")
    key, key_warnings = load_key_any(args.key, args.questions)
    if key.n > elif_form.max_questions(args.form):
        sys.exit(f"Seçilen form en fazla {elif_form.max_questions(args.form)} soruluk ama anahtarda {key.n} cevap var.")
    if args.penalty is not None:
        key.wrong_penalty = args.penalty
    for w in key_warnings:
        print(f"[ANAHTAR UYARI] {w}")
    params = ReaderParams(dark_level=args.dark_level, mark_ratio=args.mark_ratio)
    out_dir = Path(args.out)

    pages = []
    for item in args.inputs:
        p = Path(item)
        if p.exists():
            pages += list(load_path(p))
        else:
            print(f"[UYARI] Bulunamadı: {p}")
    if not pages:
        sys.exit("İşlenecek görüntü bulunamadı.")

    print(f"Sınav: {key.exam_name or '-'} | {key.n} soru | soru başı {key.points_per_question:g} puan | "
          f"yanlış cezası: {key.wrong_penalty:g}\n")
    sheets = process_pages(pages, key, params, load_default_detector(), args.form)
    for s in sheets:
        if s.ok:
            r = s.result
            io.imwrite(out_dir / f"{Path(s.name).stem.replace(' ', '_')}_sonuc.png", s.overlay)
            print(f"{s.name:<22} No: {r.student_id:<9} D:{r.n_correct:>2} Y:{r.n_wrong:>2} "
                  f"B:{r.n_blank:>2} Cift:{r.n_multiple:>2}  PUAN: {r.score:g}/{r.max_score:g}")
        else:
            tag = "FORM DEĞİL" if s.status == "not_form" else "HATA"
            print(f"[{tag}] {s.name}: {s.message}")
        for w in s.warnings:
            print(f"    ! {w}")
        if args.debug and s.validation is not None and s.validation.aligned is not None:
            from omr.visualize import draw_markers
            d = out_dir / "debug" / Path(s.name).stem.replace(" ", "_")
            al = s.validation.aligned
            io.imwrite(d / "1_isaretciler_maske.png", al.marker_mask)
            io.imwrite(d / "2_bulunan_koseler.png", draw_markers(al.image, al.markers))
            io.imwrite(d / "3_hizalanmis_form.png", al.warped)
            if s.read is not None:
                io.imwrite(d / "4_isik_duzeltilmis.png", s.read.normalized)

    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "sonuclar.csv"
    csv_path.write_bytes(to_csv(sheets, key))
    stats = class_stats(sheets, key, args.pass_threshold)
    if args.xlsx:
        (out_dir / "sonuclar.xlsx").write_bytes(to_xlsx(sheets, key, stats))
    n_ok = sum(s.ok for s in sheets)
    print(f"\nTamamlandı: {n_ok}/{len(sheets)} form puanlandı.")
    if stats.n:
        print(f"Ortalama: {stats.mean:.2f}  Medyan: {stats.median:.2f}  En yüksek: {stats.max:g}  "
              f"En düşük: {stats.min:g}  Geçen: {stats.n_pass}/{stats.n}")
    print(f"CSV: {csv_path}" + (f"\nExcel: {out_dir / 'sonuclar.xlsx'}" if args.xlsx else "") + f"\nGörseller: {out_dir}")


def cmd_validate(args):
    detector = load_default_detector()
    for item in args.inputs:
        for page in load_path(item):
            if page.image is None:
                print(f"{page.name}: HATA - {page.error}")
                continue
            v = validate_form(page.image, detector)
            mark = "FORM" if v.is_form else v.verdict.upper()
            print(f"{page.name}: {mark} (güven {v.confidence:.2f}) - {v.message}")
            for w in v.warnings:
                print(f"    ! {w}")


def cmd_demo(args):
    samples = ROOT / "samples"
    key_path = ROOT / "data" / "answer_key.json"
    key, _ = load_key_any(key_path)
    io.imwrite(ROOT / "forms" / "bos_form.png", draw_blank_form(scale=2))
    paths = make_demo_samples("".join(key.answers), samples)
    print(f"{len(paths)} örnek fotoğraf üretildi: {samples}\n")
    args.inputs = [str(p) for p in paths]
    args.key = str(key_path)
    args.out = str(ROOT / "outputs")
    args.dark_level, args.mark_ratio, args.debug = ReaderParams.dark_level, ReaderParams.mark_ratio, True
    args.questions, args.penalty, args.xlsx, args.pass_threshold = 0, None, False, 50.0
    args.form = elif_form.STANDARD
    cmd_grade(args)


def _lan_ip():
    """Bilgisayarın yerel ağdaki IP adresi (telefonun bağlanacağı adres). Dışarıya veri gönderilmez."""
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return None


def _self_signed_cert(ip):
    """--https için kendinden imzalı sertifika (web_data/cert). openssl komutu gerekir (macOS/Linux'ta var)."""
    import subprocess
    d = ROOT / "web_data" / "cert"
    d.mkdir(parents=True, exist_ok=True)
    cert, key = d / "cert.pem", d / "key.pem"
    marker = d / "ip.txt"
    if not (cert.exists() and key.exists() and marker.exists() and marker.read_text() == str(ip)):
        san = "DNS:localhost,IP:127.0.0.1" + (f",IP:{ip}" if ip else "")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365",
                        "-keyout", str(key), "-out", str(cert), "-subj", "/CN=Optik Form Okuyucu",
                        "-addext", f"subjectAltName={san}"], check=True, capture_output=True)
        marker.write_text(str(ip))
    return str(cert), str(key)


def cmd_web(args):
    from webapp import create_app
    app = create_app()
    scheme = "https" if args.https else "http"
    ip = _lan_ip() if args.host in ("0.0.0.0", "::") else None
    print(f"Web arayüzü: {scheme}://{'localhost' if args.host in ('0.0.0.0', '::') else args.host}:{args.port}"
          "  (durdurmak için Ctrl+C)")
    if ip:
        print(f"Telefondan (aynı Wi-Fi): {scheme}://{ip}:{args.port}/mobil")
        if args.https:
            print("  Telefon 'bağlantı gizli değil' uyarısı verirse: Ayrıntılar > Bu web sitesini ziyaret et.")
    elif args.host not in ("0.0.0.0", "::"):
        print(f"Telefondan açmak için: python main.py web --host 0.0.0.0 --port {args.port}")
    ssl = _self_signed_cert(ip) if args.https else None
    app.run(host=args.host, port=args.port, debug=args.debug, ssl_context=ssl)


def cmd_build_mobile(args):
    from webapp.static_build import build
    out = build(Path(args.out))
    print(f"Statik telefon uygulaması hazır: {out}")
    print("Bir https adresinde yayınlayın (ör. GitHub Pages). İlk açılıştan sonra internetsiz çalışır.")
    print(f"Denemek için: python -m http.server 8080 --directory {out}  ->  http://localhost:8080")


def build_parser():
    ap = argparse.ArgumentParser(description="Optik form okuma ve otomatik puanlama (OpenCV)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate-form", help="Boş optik formu PNG veya PDF olarak üret")
    g.add_argument("--out", default="forms/bos_form.png")
    g.add_argument("--scale", type=int, default=2, help="Çözünürlük çarpanı (2 = 2000x2828 px)")
    g.add_argument("--pdf", action="store_true", help="A4 PDF olarak üret")
    g.set_defaults(func=cmd_generate_form)

    r = sub.add_parser("grade", help="Fotoğraf/tarama/PDF/ZIP dosyalarını puanla")
    r.add_argument("inputs", nargs="+", help="Görüntü, PDF, ZIP dosyaları ve/veya klasörler")
    r.add_argument("--key", default="data/answer_key.json",
                   help="Cevap anahtarı: .json, .txt ya da doldurulmuş anahtar formunun fotoğrafı/PDF'i")
    r.add_argument("--questions", type=int, default=0, help="Anahtar formdan okunurken soru sayısı (0 = otomatik)")
    r.add_argument("--penalty", type=float, default=None, help="Yanlış cezası (ör. 0.25)")
    r.add_argument("--out", default="outputs", help="Çıktı klasörü")
    r.add_argument("--xlsx", action="store_true", help="Excel raporu da üret (sonuçlar + soru analizi)")
    r.add_argument("--pass-threshold", type=float, default=50.0, help="Geçme notu (yüzde)")
    r.add_argument("--form", choices=list(elif_form.FORM_TYPES), default=elif_form.STANDARD,
                   help="Form tipi: standart (40 soru) | elif20 | elif30 | elif (20/30 otomatik, gerçek fotoğraf yöntemi)")
    r.add_argument("--debug", action="store_true", help="Ara adım görsellerini kaydet")
    r.add_argument("--dark-level", type=int, default=ReaderParams.dark_level, help="Koyu piksel eşiği (0-255)")
    r.add_argument("--mark-ratio", type=float, default=ReaderParams.mark_ratio, help="İşaretli sayılma oranı (0-1)")
    r.set_defaults(func=cmd_grade)

    v = sub.add_parser("validate", help="Görüntünün optik form olup olmadığını denetle")
    v.add_argument("inputs", nargs="+")
    v.set_defaults(func=cmd_validate)

    d = sub.add_parser("demo", help="Örnek fotoğrafları üret ve puanla")
    d.set_defaults(func=cmd_demo)

    w = sub.add_parser("web", help="Web arayüzünü başlat")
    w.add_argument("--host", default="127.0.0.1", help="Aynı ağdaki telefondan erişim için 0.0.0.0")
    w.add_argument("--port", type=int, default=5000)
    w.add_argument("--debug", action="store_true")
    w.add_argument("--https", action="store_true",
                   help="Kendinden imzalı sertifikayla https (telefonda dosya paylaşımı ve internetsiz önbellek için)")
    w.set_defaults(func=cmd_web)

    b = sub.add_parser("build-mobile", help="Telefon ekranının sunucusuz (internetsiz) statik kopyasını üret")
    b.add_argument("--out", default="site")
    b.set_defaults(func=cmd_build_mobile)
    return ap


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = build_parser().parse_args()
    args.func(args)
