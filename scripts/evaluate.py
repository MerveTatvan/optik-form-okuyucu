"""Gerçek fotoğraf veri setinde okuma başarısını değerlendirir.

ANA SAYI leave-one-form-out (CV) ile elde edilir: her form (20A..30F) için
eşik diğer formlardan seçilir ve yalnızca o formun fotoğraflarında
uygulanır. Eşiği tüm veride seçmek iyimser olurdu; o sayı "gri_sabit_esik"
satırında ayrıca verilir.

Karşılaştırılan yöntemler (hepsi aynı düzeltilmiş görüntülerde çalışır):
  gri_cv           yeni gri yöntemi, eşik CV ile            (ANA SAYI)
  gri_sabit_esik   yeni gri yöntemi, depodaki sabit eşik    (iyimser)
  eski_cv          eski sabit eşikli yöntem, eşik CV ile
  eski_sabit_0.15  eski yöntem, omr.py'deki ayarsız 0,15 eşiği

Çıktılar (results/): metrics.json, per_condition.csv, before_after.csv,
errors.csv, corners_not_found.csv, confusion_*.png.

Kullanım:
  python scripts/evaluate.py                    # tüm veri
  python scripts/evaluate.py --demo 20A_egik    # sunum görseli
  python scripts/evaluate.py --forms 20A,30A    # yalnızca bu formlar
"""
import argparse
import csv
import json
import sys
from collections import namedtuple
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))

import baseline  # noqa: E402
import bubbles  # noqa: E402
import corners  # noqa: E402
import dataset  # noqa: E402
import metrics  # noqa: E402
import omr  # noqa: E402

RESULTS_DIR = PROJECT_DIR / "results"

# (ad, açıklama, skor türü, eşik türü)
VARIANTS = (
    ("gri_cv", "yeni gri yöntemi, eşik leave-one-form-out (ANA SAYI)",
     "gri", "cv"),
    ("gri_sabit_esik",
     f"yeni gri yöntemi, sabit eşik {bubbles.MARK_THRESHOLD} "
     "(tüm veride seçildi, iyimser)", "gri", "sabit"),
    ("eski_cv", "eski sabit eşikli yöntem, eşik leave-one-form-out",
     "eski", "cv"),
    ("eski_sabit_0.15", "eski yöntem, omr.py'deki ayarsız 0,15 eşiği",
     "eski", "sabit"),
)
MAIN = "gri_cv"
BEFORE_AFTER = ("eski_sabit_0.15", "eski_cv", "gri_cv")

# Görünen etiketler; koddaki koşul adları ("golge") değişmez.
DISPLAY = {
    "genel=hepsi": "Gerçek fotoğraflar (gun_duz + egik + lamba_duz + golge)",
}


def display(key):
    """Kapsam anahtarı -> görünen ad ("kosul=egik" -> "egik")."""
    return DISPLAY.get(key, key.split("=", 1)[1])

Record = namedtuple(
    "Record", "photo gri eski truth labels"
)


def collect(photos, labels):
    """Fotoğrafları okuyup baloncuk skorlarını toplar."""
    records, missing = [], []

    for photo in photos:
        image = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)

        try:
            rectified, _ = bubbles.rectify_photo(image, photo.form)
        except corners.CornersNotFound:
            missing.append(photo)
            print(f"  {photo.path.name}: köşe bulunamadı", flush=True)
            continue

        fitted = bubbles.fit_grid(rectified, photo.form)
        scores = bubbles.bubble_scores(rectified, photo.form, fitted)
        old = baseline.fixed_threshold_scores(
            rectified, bubbles.layout_centers(photo.form)
        )
        records.append(Record(
            photo, scores[bubbles.METHOD], old,
            dataset.label_matrix(labels[photo.code]), labels[photo.code],
        ))
        print(f"  {photo.path.name}", flush=True)

    return records, missing


def stack(records, kind, select=lambda record: True):
    chosen = [r for r in records if select(r)]

    if not chosen:
        return np.zeros(0), np.zeros(0, bool)

    return (
        np.concatenate([getattr(r, kind).ravel() for r in chosen]),
        np.concatenate([r.truth.ravel() for r in chosen]),
    )


def cv_thresholds(records, kind):
    """Her form kodu için, o form dışarıda bırakılarak seçilen eşik."""
    codes = sorted({r.photo.code for r in records})
    fallback = (
        bubbles.MARK_THRESHOLD if kind == "gri" else omr.MARK_THRESHOLD
    )
    result = {}

    for code in codes:
        scores, truth = stack(records, kind, lambda r: r.photo.code != code)
        result[code] = (
            metrics.choose_threshold(scores, truth) if len(truth) else fallback
        )

    return result


def thresholds_for(records):
    """Her yöntem için {form kodu: eşik}."""
    cv = {kind: cv_thresholds(records, kind) for kind in ("gri", "eski")}
    codes = {r.photo.code for r in records}
    fixed = {
        "gri": dict.fromkeys(codes, bubbles.MARK_THRESHOLD),
        "eski": dict.fromkeys(codes, omr.MARK_THRESHOLD),
    }
    return {
        name: (cv if how == "cv" else fixed)[kind]
        for name, _, kind, how in VARIANTS
    }


def scopes(records):
    """(tür, ad, seçici) listesi: genel, her koşul, her form tipi."""
    items = [
        ("genel", "hepsi", lambda r: True),
    ]
    items += [
        ("kosul", c, lambda r, c=c: r.photo.condition == c)
        for c in dataset.CONDITIONS
    ]
    items += [
        ("form", f"{n}q", lambda r, n=n: r.photo.form == n) for n in (20, 30)
    ]
    return items


def question_stats(records, kind, threshold_of):
    """Soru düzeyi: tam eşleşme ve puan sapması."""
    total = exact = 0
    deviations = []

    for r in records:
        threshold = threshold_of[r.photo.code]
        answers = bubbles.answers_from_scores(getattr(r, kind), threshold)
        key = dataset.load_answer_key(r.photo.form)

        for number, label in enumerate(r.labels, start=1):
            total += 1
            exact += answers[str(number)] == dataset.label_answer(label)

        def score(values):
            return 100 * sum(
                values[str(q)] == key[str(q)] for q in range(1, len(key) + 1)
            ) / len(key)

        expected = {
            str(q): dataset.label_answer(v) for q, v in enumerate(r.labels, 1)
        }
        deviations.append(abs(score(answers) - score(expected)))

    return {
        "soru": total,
        "tam_eslesme": exact,
        "tam_eslesme_orani": exact / total if total else 0.0,
        "puan_sapma_ort": float(np.mean(deviations)) if deviations else 0.0,
        "puan_sapma_maks": float(np.max(deviations)) if deviations else 0.0,
    }


def evaluate_variants(records, missing):
    """Her yöntem ve kapsam için bubble + soru düzeyi sonuçları."""
    thresholds = thresholds_for(records)
    results = {}
    missing_by_condition = {
        c: sum(p.condition == c for p in missing) for c in dataset.CONDITIONS
    }

    for name, description, kind, _ in VARIANTS:
        per_scope = {}

        for scope_type, scope_name, select in scopes(records):
            chosen = [r for r in records if select(r)]
            predicted = np.concatenate([
                (getattr(r, kind) >= thresholds[name][r.photo.code]).ravel()
                for r in chosen
            ]) if chosen else np.zeros(0, bool)
            truth = np.concatenate(
                [r.truth.ravel() for r in chosen]
            ) if chosen else np.zeros(0, bool)

            entry = {"foto": len(chosen)}
            entry.update(metrics.metrics_from_counts(
                metrics.confusion_counts(predicted, truth)
            ))
            entry.update(question_stats(chosen, kind, thresholds[name]))

            notes = []

            if scope_type == "kosul":
                if missing_by_condition[scope_name]:
                    notes.append(
                        f"{missing_by_condition[scope_name]} fotoğrafta "
                        "köşe bulunamadı, dışarıda"
                    )

            entry["not"] = "; ".join(notes)
            per_scope[f"{scope_type}={scope_name}"] = entry

        results[name] = {"aciklama": description, "kapsamlar": per_scope}

    return results, thresholds


# ---------------------------------------------------------------- çıktılar

COLUMNS = (
    "yontem", "kapsam_turu", "kapsam", "foto", "TP", "FP", "FN", "TN",
    "dogruluk", "kesinlik", "duyarlilik", "f1",
    "soru", "tam_eslesme", "tam_eslesme_orani",
    "puan_sapma_ort", "puan_sapma_maks", "not",
)


def rounded(value):
    return round(value, 4) if isinstance(value, float) else value


def write_per_condition(results, path):
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)

        for name in [MAIN] + [v[0] for v in VARIANTS if v[0] != MAIN]:
            for key, entry in results[name]["kapsamlar"].items():
                scope_type = key.split("=", 1)[0]
                writer.writerow([
                    name, scope_type, display(key),
                    *(rounded(entry[c]) for c in COLUMNS[3:17]),
                    entry["not"],
                ])


def write_before_after(results, path):
    columns = ("yontem", "kapsam", "foto", "TP", "FP", "FN", "TN",
               "kesinlik", "duyarlilik", "f1", "tam_eslesme_orani", "not")

    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)

        for key in results[MAIN]["kapsamlar"]:
            for name in BEFORE_AFTER:
                entry = results[name]["kapsamlar"][key]
                writer.writerow([
                    name, display(key),
                    *(rounded(entry[c]) for c in columns[2:11]),
                    entry["not"],
                ])


def write_errors(records, thresholds, path):
    """Ana yöntemin yanlış okuduğu her baloncuk."""
    threshold_of = thresholds[MAIN]
    count = 0

    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow((
            "foto", "form", "form_tipi", "kosul", "soru", "sik", "skor",
            "normalize_deger", "etiket", "etiket_isaretli",
            "tahmin_isaretli", "hata_turu", "esik",
        ))

        for r in records:
            threshold = threshold_of[r.photo.code]
            predicted = r.gri >= threshold

            for q, i in zip(*np.where(predicted != r.truth)):
                score = float(r.gri[q, i])
                writer.writerow((
                    r.photo.path.name, r.photo.code, r.photo.form,
                    r.photo.condition, q + 1, omr.LETTERS[i],
                    round(score, 4), round(1 - score, 4), r.labels[q],
                    bool(r.truth[q, i]), bool(predicted[q, i]),
                    "FP" if predicted[q, i] else "FN", threshold,
                ))
                count += 1

    return count


def write_missing(missing, path):
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("foto", "form", "kosul", "neden"))

        for photo in missing:
            writer.writerow((
                photo.path.name, photo.code, photo.condition,
                "4 köşe karesi bulunamadı (corners.CornersNotFound)",
            ))


def plot_confusion(entries, path, suptitle, footer):
    """entries: [(başlık, sayılar, alt not)]; her biri bir 2x2 panel."""
    fig, axes = plt.subplots(
        1, len(entries), figsize=(4.4 * len(entries), 4.9), squeeze=False
    )

    for axis, (title, counts, note) in zip(axes[0], entries):
        matrix = np.array([
            [counts["TN"], counts["FP"]], [counts["FN"], counts["TP"]]
        ])
        rows = matrix.sum(1, keepdims=True)
        share = np.divide(matrix, rows, out=np.zeros(matrix.shape), where=rows > 0)
        axis.imshow(share, cmap="Blues", vmin=0, vmax=1)

        for row in range(2):
            for column in range(2):
                axis.text(
                    column, row,
                    f"{matrix[row, column]}\n({share[row, column]:.1%})",
                    ha="center", va="center", fontsize=12,
                    color="white" if share[row, column] > 0.5 else "black",
                )

        axis.set_xticks([0, 1], ["boş", "işaretli"])
        axis.set_yticks([0, 1], ["boş", "işaretli"])
        axis.set_xlabel("tahmin")
        axis.set_ylabel("etiket")
        axis.set_title(title, fontsize=10)

        if note:
            axis.text(0.5, -0.30, note, transform=axis.transAxes,
                      ha="center", fontsize=8, color="darkred")

    fig.suptitle(suptitle, fontsize=11)
    fig.text(0.5, 0.01, footer, ha="center", fontsize=7.5, color="gray")
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def write_confusion_figures(results, out_dir):
    footer = (
        "Eşik: leave-one-form-out. Küçük veri; sonuçlar iyimser olabilir."
    )
    main = results[MAIN]["kapsamlar"]

    def title(key):
        entry = main[key]
        return (f"{display(key)}  |  {entry['foto']} foto\n"
                f"F1 {entry['f1']:.3f}  P {entry['kesinlik']:.3f}  "
                f"R {entry['duyarlilik']:.3f}")

    plot_confusion(
        [(title("genel=hepsi"), main["genel=hepsi"], "")],
        out_dir / "confusion_genel.png", "Baloncuk düzeyi karışıklık matrisi "
        "(gri yöntemi)", footer
    )

    for condition in dataset.CONDITIONS:
        key = f"kosul={condition}"
        plot_confusion(
            [(title(key), main[key], main[key]["not"])],
            out_dir / f"confusion_{condition}.png",
            f"Koşul: {display(key)} (gri yöntemi)", footer
        )

    old = results["eski_sabit_0.15"]["kapsamlar"]["genel=hepsi"]
    plot_confusion(
        [("ESKİ: sabit eşik 0,15\n(ayarsız)", old, ""),
         (title("genel=hepsi").replace(display("genel=hepsi"), "YENİ: gri (CV)"),
          main["genel=hepsi"], "")],
        out_dir / "confusion_once_sonra.png",
        "Önce / sonra: aynı düzeltilmiş görüntüler, tüm koşullar", footer
    )


def print_summary(results, records, missing):
    main = results[MAIN]["kapsamlar"]
    print(f"\n=== ANA SAYI: {results[MAIN]['aciklama']} ===")
    print(f"{'kapsam':48s} {'foto':>4s} {'TP':>5s} {'FP':>4s} {'FN':>4s} "
          f"{'TN':>5s} {'P':>6s} {'R':>6s} {'F1':>6s}  soru tam eşleşme  not")

    for key, e in main.items():
        print(f"{display(key):48s} {e['foto']:4d} {e['TP']:5d} {e['FP']:4d} "
              f"{e['FN']:4d} {e['TN']:5d} {e['kesinlik']:6.3f} "
              f"{e['duyarlilik']:6.3f} {e['f1']:6.3f}  "
              f"{e['tam_eslesme']}/{e['soru']} ({e['tam_eslesme_orani']:.3f})"
              f"  {e['not']}")

    print("\n=== Önce / sonra (F1, bubble düzeyi) ===")
    names = [v[0] for v in VARIANTS]
    print(f"{'kapsam':48s} " + " ".join(f"{n:>16s}" for n in names))

    for key in main:
        print(f"{display(key):48s} " + " ".join(
            f"{results[n]['kapsamlar'][key]['f1']:16.3f}" for n in names
        ))

    print(f"\nKöşe bulunamayan fotoğraflar ({len(missing)}): "
          f"{[p.path.name for p in missing]}")


# ------------------------------------------------------------- sunum görseli

def demo_image(photo, labels, out_dir):
    """Ham, düzeltilmiş ve baloncuk tahminleri çizilmiş görüntü."""
    raw = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)
    result = bubbles.read_photo(raw, photo.form)
    truth = dataset.label_matrix(labels[photo.code])
    predicted = np.array([
        [letter in (answer or "") for letter in omr.LETTERS]
        for answer in result.answers.values()
    ])
    radius = bubbles.RING_RADIUS[photo.form]
    drawn = result.rectified.copy()

    for q in range(truth.shape[0]):
        for i in range(5):
            x, y = (int(round(v)) for v in result.centers[q, i])
            marked, real = predicted[q, i], truth[q, i]

            if marked and real:
                color, thickness = (0, 160, 0), 4       # doğru işaret
            elif marked and not real:
                color, thickness = (0, 0, 230), 4       # yanlış pozitif
            elif real and not marked:
                color, thickness = (200, 0, 200), 4     # kaçırılan işaret
            else:
                color, thickness = (170, 170, 170), 1   # boş ve boş
            cv2.circle(drawn, (x, y), radius + 3, color, thickness)

    legend = [("dogru isaret", (0, 160, 0)), ("yanlis pozitif", (0, 0, 230)),
              ("kacirilan", (200, 0, 200)), ("bos", (170, 170, 170))]

    for number, (text, color) in enumerate(legend):
        cv2.putText(drawn, text, (30 + 300 * number, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

    height = 900
    panels = []

    for title, image in (
        ("1) ham fotograf", raw), ("2) duzeltilmis", result.rectified),
        ("3) baloncuk tahminleri", drawn),
    ):
        scale = height / image.shape[0]
        panel = cv2.resize(image, None, fx=scale, fy=scale)
        cv2.putText(panel, title, (15, 40), cv2.FONT_HERSHEY_SIMPLEX,
                    1.0, (0, 0, 255), 3)
        panels.append(panel)

    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"demo_{photo.path.stem}.png"
    cv2.imwrite(str(path), np.hstack(panels))
    return path


# --------------------------------------------------------------------- ana

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=RESULTS_DIR,
                        help="sonuç klasörü (varsayılan: results)")
    parser.add_argument("--forms", help="virgülle ayrılmış form kodları")
    parser.add_argument("--demo", metavar="FOTO",
                        help="yalnızca bu fotoğraf için sunum görseli üret "
                             "(ör. 20A_egik)")
    args = parser.parse_args(argv)

    labels = dataset.load_labels()
    problems = dataset.label_problems()

    if problems:
        print("UYARI: etiket dosyalarında tutarsızlık var (düzeltilmedi):")
        print("  " + "\n  ".join(problems))

    photos = dataset.list_photos()

    if args.forms:
        wanted = set(args.forms.split(","))
        photos = [p for p in photos if p.code in wanted]

    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.demo:
        chosen = [p for p in photos if p.path.stem == args.demo]

        if not chosen:
            parser.error(f"fotoğraf bulunamadı: {args.demo}")

        print(f"Sunum görseli: {demo_image(chosen[0], labels, out_dir)}")
        return

    print("Fotoğraflar işleniyor...")
    records, missing = collect(photos, labels)

    if not records:
        parser.error("işlenecek fotoğraf yok")

    results, thresholds = evaluate_variants(records, missing)
    errors = write_errors(records, thresholds, out_dir / "errors.csv")
    write_per_condition(results, out_dir / "per_condition.csv")
    write_before_after(results, out_dir / "before_after.csv")
    write_missing(missing, out_dir / "corners_not_found.csv")
    write_confusion_figures(results, out_dir)

    bubbles_total = sum(r.truth.size for r in records)
    summary = {
        "ana_sayi": {
            "yontem": MAIN, "aciklama": results[MAIN]["aciklama"],
            "kapsam": display("genel=hepsi"),
            **results[MAIN]["kapsamlar"]["genel=hepsi"],
        },
        "veri": {
            "foto_sayisi": len(photos),
            "degerlendirilen": len(records),
            "kose_bulunamayan": [p.path.name for p in missing],
            "baloncuk": bubbles_total,
            "isaretli_baloncuk": int(sum(r.truth.sum() for r in records)),
            "form_kodlari": sorted({r.photo.code for r in records}),
        },
        "yontemler": {
            name: {
                "aciklama": value["aciklama"],
                "kapsamlar": {
                    display(k): e for k, e in value["kapsamlar"].items()
                },
            }
            for name, value in results.items()
        },
        "cv_esikleri": {
            name: {k: round(v, 3) for k, v in per_form.items()}
            for name, per_form in thresholds.items()
        },
        "hata_sayisi_ana_yontem": errors,
        "karisiklik_matrisi_duzeni": "satır=etiket (boş, işaretli), "
                                     "sütun=tahmin (boş, işaretli)",
        "notlar": [
            "Veri küçüktür; sonuçlar kesin değildir.",
            "Yöntem parametreleri (ızgara arama yarıçapı, ±2 tolerans, iç "
            "disk yarıçapı, gri özellik) aynı fotoğraflar üzerinde seçildi; "
            "CV yalnızca eşiği dışarıda tutar. Bu yüzden sonuçlar iyimser "
            "olabilir.",
            "golge koşulu gerçek gölge altında çekilmiş telefon fotoğraflarıdır; "
            "yöntem ayarları bu fotoğraflar görülmeden seçilmişti.",
            "Eski yöntemin kendi köşe bulma kodu fotoğraflarda çalışmadığı "
            "için karşılaştırma aynı (corners.py ile düzeltilmiş) "
            "görüntülerde yapıldı; fark yalnızca baloncuk okumadandır.",
            "Köşesi bulunamayan fotoğraflar metriklerin dışındadır.",
        ],
    }

    with open(out_dir / "metrics.json", "w", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=2)

    print_summary(results, records, missing)
    print(f"\nSonuçlar: {out_dir}")


if __name__ == "__main__":
    main()
