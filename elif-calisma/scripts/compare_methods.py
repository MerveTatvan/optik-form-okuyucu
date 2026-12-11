"""Baloncuk okuma yöntemlerini gerçek fotoğraflarda karşılaştırır.

Her yöntem için TEK bir eşik seçilir (koşula özel ayar yoktur):
  - "esik"   : tüm fotoğraflarda F1'i en yüksek yapan eşik (iyimser)
  - "CV"     : leave-one-form-out; eşik diğer formlardan seçilir, tutulan
               formda uygulanır (daha dürüst)
Sonuçlar results/method_comparison.csv dosyasına yazılır.

Kullanım:  python scripts/compare_methods.py
"""
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))

import baseline  # noqa: E402
import bubbles  # noqa: E402
import corners  # noqa: E402
import dataset  # noqa: E402

RESULTS_DIR = PROJECT_DIR / "results"

METHODS = (
    "sabit_omr", "p85_kullanici", "gri", "yesil", "uyarlamali_oran"
)


def p85_scores(rectified, centers, form):
    """İç disk ortalama grisi / 140x140 penceredeki 85. yüzdelik."""
    gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY).astype(np.float32)
    radius = bubbles.INNER_RADIUS[form]
    yy, xx = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    disc = xx ** 2 + yy ** 2 <= radius ** 2
    out = np.zeros(centers.shape[:2], np.float32)

    for q, row in enumerate(centers):
        for i, (cx, cy) in enumerate(row):
            cx, cy = int(round(cx)), int(round(cy))
            window = gray[max(0, cy - 70):cy + 70, max(0, cx - 70):cx + 70]
            inner = gray[cy - radius:cy + radius + 1,
                         cx - radius:cx + radius + 1][disc].mean()
            out[q, i] = 1 - inner / np.percentile(window, 85)

    return out


def collect():
    """Tüm fotoğraflar için skorları ve doğru etiketleri toplar."""
    labels = dataset.load_labels()
    records, missing = [], []

    for photo in dataset.list_photos():
        image = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)

        try:
            rectified, _ = bubbles.rectify_photo(image, photo.form)
        except corners.CornersNotFound:
            missing.append(photo)
            continue

        fitted = bubbles.fit_grid(rectified, photo.form)
        scores = bubbles.bubble_scores(rectified, photo.form, fitted)
        plain = bubbles.layout_centers(photo.form)

        # "sabit_omr" ve "p85_kullanici": ızgara uydurma yok, tasarım konumu
        scores["sabit_omr"] = baseline.fixed_threshold_scores(rectified, plain)
        scores["p85_kullanici"] = p85_scores(rectified, plain, photo.form)

        truth = dataset.label_matrix(labels[photo.code])
        records.append((photo, scores, truth))
        print(f"  {photo.path.name}", flush=True)

    return records, missing


def confusion(predicted, truth):
    tp = int((predicted & truth).sum())
    fp = int((predicted & ~truth).sum())
    fn = int((~predicted & truth).sum())
    tn = int((~predicted & ~truth).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    accuracy = (tp + tn) / max(len(truth), 1)
    return tp, fp, fn, tn, precision, recall, f1, accuracy


def best_threshold(scores, truth):
    best = (-1.0, 0.0)

    for value in np.unique(np.round(scores, 3)):
        f1 = confusion(scores >= value, truth)[6]

        if f1 > best[0]:
            best = (f1, float(value))

    return best[1]


def stack(records, method, select=lambda photo: True):
    scores, truth = [], []

    for photo, all_scores, matrix in records:
        if not select(photo):
            continue

        scores.append(all_scores[method].ravel())
        truth.append(matrix.ravel())

    if not scores:
        return np.zeros(0), np.zeros(0, bool)

    return np.concatenate(scores), np.concatenate(truth)


def evaluate(records):
    """Yöntem başına metrik satırları: genel, CV, koşul ve form tipi."""
    rows = []
    codes = sorted({photo.code for photo, *_ in records})

    for method in METHODS:
        scores, truth = stack(records, method)
        threshold = best_threshold(scores, truth)

        # leave-one-form-out
        predicted, actual = [], []

        for code in codes:
            s_train, t_train = stack(
                records, method, lambda p: p.code != code
            )
            s_test, t_test = stack(
                records, method, lambda p: p.code == code
            )
            predicted.append(s_test >= best_threshold(s_train, t_train))
            actual.append(t_test)

        scopes = [
            ("genel", "esik", lambda p: True, threshold),
            ("genel", "CV", None, None),
        ]
        scopes += [
            (f"kosul={c}", "esik", lambda p, c=c: p.condition == c, threshold)
            for c in dataset.CONDITIONS
        ]
        scopes += [
            (f"form={n}q", "esik", lambda p, n=n: p.form == n, threshold)
            for n in (20, 30)
        ]

        for scope, kind, select, thr in scopes:
            if kind == "CV":
                values = confusion(
                    np.concatenate(predicted), np.concatenate(actual)
                )
                thr = float("nan")
            else:
                s, t = stack(records, method, select)
                values = confusion(s >= thr, t)

            rows.append((method, scope, kind, round(thr, 3)) + values)

    return rows


def main():
    print("Fotoğraflar işleniyor...")
    records, missing = collect()
    RESULTS_DIR.mkdir(exist_ok=True)

    header = (
        "yontem", "kapsam", "esik_turu", "esik", "TP", "FP", "FN", "TN",
        "precision", "recall", "f1", "accuracy"
    )
    out_path = RESULTS_DIR / "method_comparison.csv"
    rows = evaluate(records)

    with open(out_path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(header)

        print(f"{'yöntem':16s} {'kapsam':16s} {'tür':5s} {'eşik':>6s} "
              f"{'TP':>5s} {'FP':>4s} {'FN':>4s} {'TN':>5s} "
              f"{'P':>6s} {'R':>6s} {'F1':>6s}")

        for row in rows:
            writer.writerow(tuple(
                round(v, 4) if isinstance(v, float) else v for v in row
            ))

            if row[1] == "genel" or row[1].startswith("kosul"):
                print(f"{row[0]:16s} {row[1]:16s} {row[2]:5s} "
                      f"{row[3]:6.3f} {row[4]:5d} {row[5]:4d} "
                      f"{row[6]:4d} {row[7]:5d} {row[8]:6.3f} "
                      f"{row[9]:6.3f} {row[10]:6.3f}")

    print(f"\nKöşe bulunamayan fotoğraflar ({len(missing)}): "
          f"{[p.path.name for p in missing]}")
    print(f"Sonuç dosyası: {out_path}")


if __name__ == "__main__":
    main()
