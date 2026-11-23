"""Sonuçları CSV ve Excel (XLSX) olarak dışa aktarma."""
import csv
import io as _io
import math

from .analytics import ClassStats
from .grader import AnswerKey

COLUMNS = ["dosya", "ogrenci_no", "dogru", "yanlis", "bos", "cift_isaret", "puan", "cevaplar", "durum", "uyarilar"]


def result_rows(sheets: list, key: AnswerKey) -> list:
    rows = []
    for s in sheets:
        if s.ok:
            r = s.result
            rows.append({"dosya": s.name, "ogrenci_no": r.student_id, "dogru": r.n_correct, "yanlis": r.n_wrong,
                         "bos": r.n_blank, "cift_isaret": r.n_multiple, "puan": r.score,
                         "cevaplar": s.answers_string(key.n), "durum": "OK", "uyarilar": " | ".join(s.warnings)})
        else:
            label = "FORM DEĞİL" if s.status == "not_form" else "HATA"
            rows.append({"dosya": s.name, "ogrenci_no": "", "dogru": "", "yanlis": "", "bos": "", "cift_isaret": "",
                         "puan": "", "cevaplar": "", "durum": f"{label}: {s.message}",
                         "uyarilar": " | ".join(s.warnings)})
    return rows


def to_csv(sheets: list, key: AnswerKey) -> bytes:
    """utf-8-sig + ';' ayraç: Excel Türkçe karakterleri ve sütunları doğru açar."""
    buf = _io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, delimiter=";")
    w.writeheader()
    w.writerows(result_rows(sheets, key))
    return buf.getvalue().encode("utf-8-sig")


def to_xlsx(sheets: list, key: AnswerKey, stats: ClassStats) -> bytes:
    """Üç sayfalı Excel dosyası: Sonuçlar, Soru Analizi, Özet. openpyxl gerektirir."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F4E79")

    def header(ws, cols):
        ws.append(cols)
        for c in ws[1]:
            c.font, c.fill, c.alignment = head, fill, Alignment(horizontal="center")
        ws.freeze_panes = "A2"

    ws = wb.active
    ws.title = "Sonuçlar"
    header(ws, ["Dosya", "Öğrenci No", "Doğru", "Yanlış", "Boş", "Çift", "Puan", "Cevaplar", "Durum", "Uyarılar"])
    for r in result_rows(sheets, key):
        ws.append([r[c] for c in COLUMNS])
    for col, width in zip("ABCDEFGHIJ", (28, 12, 8, 8, 8, 8, 8, 44, 30, 60)):
        ws.column_dimensions[col].width = width

    wq = wb.create_sheet("Soru Analizi")
    header(wq, ["Soru", "Anahtar", "Güçlük (p)", "Ayırt edicilik (D)", "Yorum", "A", "B", "C", "D", "E", "Boş", "Çift"])
    for q in stats.questions:
        d = None if math.isnan(q.d) else round(q.d, 2)
        ch = q.choices
        wq.append([q.number, q.key, round(q.p, 2), d, q.note, ch["A"], ch["B"], ch["C"], ch["D"], ch["E"],
                   ch["-"], ch["*"]])
    wq.column_dimensions["E"].width = 26

    wo = wb.create_sheet("Özet")
    kr20 = None if math.isnan(stats.kr20) else round(stats.kr20, 3)
    for label, val in [("Sınav", key.exam_name), ("Puanlanan kâğıt", stats.n), ("Ortalama", round(stats.mean, 2)),
                       ("Medyan", round(stats.median, 2)), ("Standart sapma", round(stats.std, 2)),
                       ("En düşük", stats.min), ("En yüksek", stats.max),
                       (f"Geçen (>= %{stats.pass_threshold:g})", stats.n_pass), ("KR-20 güvenirlik", kr20)]:
        wo.append([label, val])
    wo.column_dimensions["A"].width = 24

    out = _io.BytesIO()
    wb.save(out)
    return out.getvalue()
