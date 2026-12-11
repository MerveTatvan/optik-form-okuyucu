"""Telefon ekranının sunucusuz (statik) kopyasını üretir: python main.py build-mobile --out site

Bu klasör herhangi bir statik barındırmaya (ör. GitHub Pages) konabilir. Sayfa https ile açılınca
service worker her şeyi telefona kaydeder; ondan sonra uygulama bilgisayar ve internet olmadan
çalışır. Okuma, telefonda Pyodide (WebAssembly) ile projenin kendi Python koduyla yapılır.

Sunucu gerektiren iki özellik statik kopyada yoktur: anahtar formunu fotoğraftan okuma ve Excel
raporu (CSV ve paylaşım vardır). QR'lı sınavlar telefonda saklanır.
"""
import json
import re
import shutil
from pathlib import Path

from omr import layout as L
from omr.formgen import blank_form_pdf, elif_blank_pdf

from . import ROOT, create_app, offline_zip

STATIC_FILES = ["style.css", "mobile.css", "mobile.js", "offline-worker.js", "icons"]


def build(out: Path) -> Path:
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    (out / "static").mkdir(parents=True)
    (out / "form").mkdir()
    app = create_app(data_dir=out / ".tmp", testing=True)
    with app.test_request_context("/mobil"):
        from flask import render_template
        html = render_template("mobile.html", static_build=True)
    shutil.rmtree(out / ".tmp", ignore_errors=True)
    # Kökten başlayan adresleri göreli yap (site bir alt klasörde de çalışsın: kullanici.github.io/proje/)
    html = re.sub(r'(href|src)="/(?!/)', r'\1="', html)
    html = html.replace('href="form/bos_form.pdf"', f'href="form/bos_form_{L.NUM_QUESTIONS}.pdf"')
    (out / "index.html").write_text(html, encoding="utf-8")

    src = ROOT / "webapp" / "static"
    for name in STATIC_FILES:
        p = src / name
        (shutil.copytree if p.is_dir() else shutil.copy2)(p, out / "static" / name)
    shutil.copy2(src / "sw.js", out / "sw.js")
    manifest = json.loads((src / "manifest.webmanifest").read_text(encoding="utf-8"))
    manifest.update(start_url="./", scope="./")
    for icon in manifest["icons"]:
        icon["src"] = icon["src"].lstrip("/")
    (out / "manifest.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "omr.zip").write_bytes(offline_zip())
    (out / "form" / f"bos_form_{L.NUM_QUESTIONS}.pdf").write_bytes(blank_form_pdf())
    for n in (20, 30):
        (out / "form" / f"bos_form_{n}.pdf").write_bytes(elif_blank_pdf(n))
    (out / ".nojekyll").write_text("")          # GitHub Pages: dosyaları olduğu gibi sun
    return out
