"""Görüntü, çok sayfalı PDF/TIFF ve ZIP girişlerini tek tek sayfa görüntülerine açar.

Her girdi bir veya daha fazla `Page` üretir. Örneğin 30 öğrencinin tarandığı tek bir PDF,
30 sayfa = 30 form olarak işlenir.

PDF desteği için PyMuPDF (`pip install pymupdf`) kullanılır; Poppler gibi sistem kurulumu
gerektirmez, Windows/macOS/Linux'ta aynı şekilde çalışır.
"""
import io as _io
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional, Union

import cv2
import numpy as np

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
PDF_EXTS = {".pdf"}
ZIP_EXTS = {".zip"}
SUPPORTED_EXTS = IMAGE_EXTS | PDF_EXTS | ZIP_EXTS

PDF_DPI = 200          # A4 @200 dpi ~ 1654x2339 px: balonlar için fazlasıyla yeterli
MAX_PAGES = 500        # kötü niyetli/hatalı dev PDF'lere karşı üst sınır


@dataclass
class Page:
    name: str                       # kullanıcıya gösterilen ad: "sinif.pdf - s.3"
    image: Optional[np.ndarray]     # BGR görüntü (okunamadıysa None)
    error: str = ""                 # okunamama nedeni


def _decode_image(data: bytes, name: str) -> Iterator[Page]:
    arr = np.frombuffer(data, np.uint8)
    if Path(name).suffix.lower() in {".tif", ".tiff"}:
        ok, imgs = cv2.imdecodemulti(arr, cv2.IMREAD_COLOR)
        if ok and imgs:
            if len(imgs) == 1:
                yield Page(name, imgs[0])
            else:
                for i, im in enumerate(imgs, 1):
                    yield Page(f"{name} - s.{i}", im)
            return
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR) if arr.size else None
    if img is None:
        yield Page(name, None, "Görüntü dosyası okunamadı (bozuk ya da desteklenmeyen biçim).")
    else:
        yield Page(name, img)


def _decode_pdf(data: bytes, name: str, dpi: int = PDF_DPI) -> Iterator[Page]:
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz  # eski PyMuPDF sürümleri
        except ImportError:
            yield Page(name, None, "PDF desteği için 'pip install pymupdf' gerekli.")
            return
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as e:
        yield Page(name, None, f"PDF açılamadı: {e}")
        return
    with doc:
        n = doc.page_count
        if n == 0:
            yield Page(name, None, "PDF'te sayfa yok.")
        for i in range(min(n, MAX_PAGES)):
            pix = doc[i].get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
            img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, 3)
            label = name if n == 1 else f"{name} - s.{i + 1}"
            yield Page(label, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))


def _decode_zip(data: bytes, name: str) -> Iterator[Page]:
    try:
        zf = zipfile.ZipFile(_io.BytesIO(data))
    except zipfile.BadZipFile:
        yield Page(name, None, "ZIP dosyası açılamadı.")
        return
    with zf:
        members = sorted(
            m for m in zf.namelist()
            if not m.endswith("/") and not Path(m).name.startswith(".") and "__MACOSX" not in m
            and Path(m).suffix.lower() in IMAGE_EXTS | PDF_EXTS
        )
        for m in members[:MAX_PAGES]:
            yield from load_bytes(zf.read(m), Path(m).name)


def load_bytes(data: bytes, name: str) -> Iterator[Page]:
    """Bellekteki bir dosyayı (web yüklemesi vb.) sayfalara açar."""
    ext = Path(name).suffix.lower()
    if ext in PDF_EXTS or data[:5] == b"%PDF-":
        yield from _decode_pdf(data, name)
    elif ext in ZIP_EXTS:
        yield from _decode_zip(data, name)
    elif ext in IMAGE_EXTS or not ext:
        yield from _decode_image(data, name)
    else:
        yield Page(name, None, f"Desteklenmeyen dosya türü: {ext}")


def load_path(path: Union[str, Path]) -> Iterator[Page]:
    """Diskteki bir dosyayı ya da klasörü sayfalara açar (Türkçe karakterli yollar dahil)."""
    p = Path(path)
    if p.is_dir():
        for f in sorted(p.iterdir()):
            if f.suffix.lower() in SUPPORTED_EXTS and "_sonuc" not in f.stem:
                yield from load_path(f)
        return
    yield from load_bytes(p.read_bytes(), p.name)
