"""SVM ve Random Forest ile eşik yöntemini aynı bölünmede karşılaştırır.

Kurallar:
  * Bölünme leave-one-form-out: bir form kodunun 4 fotoğrafı (golge dahil)
    birlikte test olur; model yalnızca diğer 13 formla eğitilir.
  * Özellikler yalnızca baloncuk görüntüsünden gelir (etiket kullanılmaz).
    Baloncuk merkezleri bubbles.fit_grid ile bulunur; o da etiket okumaz.
  * Hiperparametreler SABİT ve veriye bakılmadan önceden seçilmiş
    varsayılanlardır; test formuna bakarak ayarlanmaz.
  * Eşik yöntemi (gri_cv, eski_cv) aynı tabloda yer alır.

Özellik kümeleri:
  ozet : 12 sayı (gri/yeşil/uyarlamalı skorlar, halka karşıtlığı, iç disk
         istatistikleri, kâğıt parlaklığı)
  yama : baloncuk çevresinin 16x16 gri yaması, yerel kâğıt parlaklığına
         bölünmüş (256 sayı)

Kullanım: python scripts/ml_compare.py [--forms 20A,30A] [--out results]
"""
import argparse
import csv
import json
import sys
from collections import namedtuple
from pathlib import Path

import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))
sys.path.insert(0, str(PROJECT_DIR / "scripts"))

import baseline  # noqa: E402
import bubbles  # noqa: E402
import corners  # noqa: E402
import dataset  # noqa: E402
import evaluate  # noqa: E402
import metrics  # noqa: E402

PATCH = 16
FEATURE_SETS = ("ozet", "yama")

# Önceden sabitlenmiş hiperparametreler (ayar yapılmadı)
def make_model(kind):
    if kind == "svm":
        return make_pipeline(
            StandardScaler(),
            SVC(kernel="rbf", C=1.0, gamma="scale", class_weight="balanced"),
        )

    return RandomForestClassifier(
        n_estimators=300, class_weight="balanced", random_state=0, n_jobs=1
    )


MODELS = tuple(
    (f"{kind}_{fs}", kind, fs) for kind in ("svm", "rf") for fs in FEATURE_SETS
)
THRESHOLD_METHODS = (("esik_gri_cv", "gri"), ("esik_eski_cv", "eski"))

Record = namedtuple("Record", "photo gri eski truth labels ozet yama")


def bubble_features(rectified, form, centers, scores):
    """(soru*5, 12) özet ve (soru*5, 256) yama özellikleri; etiket yok."""
    flat = centers.reshape(-1, 2)
    gray = cv2.cvtColor(rectified, cv2.COLOR_BGR2GRAY).astype(np.float32)
    paper = bubbles._paper_level(gray, flat, form, 50)
    inner = bubbles.INNER_RADIUS[form]
    ring = bubbles.RING_RADIUS[form]
    half = ring + 6
    pad = half + 4
    padded = cv2.copyMakeBorder(gray, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    yy, xx = np.mgrid[-inner:inner + 1, -inner:inner + 1]
    disc = xx ** 2 + yy ** 2 <= inner ** 2
    contrast = bubbles._ring_contrast(
        bubbles._dark_map(gray.astype(np.uint8), 1.5), flat, ring
    )

    summary = np.zeros((len(flat), 12), np.float32)
    patches = np.zeros((len(flat), PATCH * PATCH), np.float32)
    flat_scores = [scores[k].ravel() for k in ("gri", "yesil", "uyarlamali_oran")]

    for n, (cx, cy) in enumerate(flat):
        x, y = int(round(cx)) + pad, int(round(cy)) + pad
        crop = padded[y - half:y + half + 1, x - half:x + half + 1]
        inside = padded[y - inner:y + inner + 1, x - inner:x + inner + 1][disc]
        norm = inside / paper[n]
        centre = padded[y - 2:y + 3, x - 2:x + 3].mean() / paper[n]
        summary[n] = (
            *(s[n] for s in flat_scores), contrast[n] / 255, norm.mean(),
            norm.min(), norm.std(), *np.percentile(norm, (10, 50, 90)),
            centre, paper[n] / 255,
        )
        patches[n] = (
            cv2.resize(crop, (PATCH, PATCH), interpolation=cv2.INTER_AREA)
            / paper[n]
        ).ravel()

    return summary, patches


def collect(photos, labels):
    records, missing = [], []

    for photo in photos:
        image = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)

        try:
            rectified, _ = bubbles.rectify_photo(image, photo.form)
        except corners.CornersNotFound:
            missing.append(photo)
            continue

        centers = bubbles.fit_grid(rectified, photo.form)
        scores = bubbles.bubble_scores(rectified, photo.form, centers)
        old = baseline.fixed_threshold_scores(
            rectified, bubbles.layout_centers(photo.form)
        )
        summary, patches = bubble_features(
            rectified, photo.form, centers, scores
        )
        records.append(Record(
            photo, scores[bubbles.METHOD], old,
            dataset.label_matrix(labels[photo.code]), labels[photo.code],
            summary, patches,
        ))
        print(f"  {photo.path.name}", flush=True)

    return records, missing


def predict_all(records):
    """{yöntem: {id(record): bool (soru, 5)}}; hepsi leave-one-form-out."""
    predictions = {name: {} for name, *_ in MODELS}
    predictions.update({name: {} for name, _ in THRESHOLD_METHODS})
    codes = sorted({r.photo.code for r in records})
    thresholds = {
        kind: evaluate.cv_thresholds(records, kind)
        for _, kind in THRESHOLD_METHODS
    }

    for code in codes:
        train = [r for r in records if r.photo.code != code]
        test = [r for r in records if r.photo.code == code]
        y_train = np.concatenate([r.truth.ravel() for r in train])

        for name, kind, fs in MODELS:
            x_train = np.concatenate([getattr(r, fs) for r in train])
            model = make_model(kind).fit(x_train, y_train)

            for r in test:
                predictions[name][id(r)] = model.predict(
                    getattr(r, fs)
                ).astype(bool).reshape(r.truth.shape)

        for name, kind in THRESHOLD_METHODS:
            for r in test:
                predictions[name][id(r)] = (
                    getattr(r, kind) >= thresholds[kind][code]
                )

    return predictions


def score_scope(records, predicted):
    pred = np.concatenate([p.ravel() for p in predicted]) if records else None
    truth = np.concatenate([r.truth.ravel() for r in records])
    entry = metrics.metrics_from_counts(metrics.confusion_counts(pred, truth))
    rows = sum(len(r.truth) for r in records)
    exact = sum(
        int((p == r.truth).all(1).sum()) for r, p in zip(records, predicted)
    )
    entry.update(foto=len(records), soru=rows, tam_eslesme=exact,
                 tam_eslesme_orani=exact / rows)
    return entry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--forms", help="virgülle ayrılmış form kodları")
    parser.add_argument("--out", type=Path, default=PROJECT_DIR / "results")
    args = parser.parse_args(argv)

    photos = dataset.list_photos()

    if args.forms:
        wanted = set(args.forms.split(","))
        photos = [p for p in photos if p.code in wanted]

    labels = dataset.load_labels()
    print("Fotoğraflar işleniyor...")
    records, missing = collect(photos, labels)
    print("Modeller eğitiliyor (14 fold)...", flush=True)
    predictions = predict_all(records)

    names = [n for n, _ in THRESHOLD_METHODS] + [n for n, *_ in MODELS]
    table = {}

    for name in names:
        table[name] = {}

        for scope_type, scope_name, select in evaluate.scopes(records):
            chosen = [r for r in records if select(r)]

            if chosen:
                table[name][f"{scope_type}={scope_name}"] = score_scope(
                    chosen, [predictions[name][id(r)] for r in chosen]
                )

    args.out.mkdir(parents=True, exist_ok=True)
    columns = ("TP", "FP", "FN", "TN", "kesinlik", "duyarlilik", "f1",
               "tam_eslesme", "soru", "tam_eslesme_orani")

    with open(args.out / "ml_comparison.csv", "w", encoding="utf-8",
              newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("yontem", "kapsam", "foto") + columns)

        for name in names:
            for key, e in table[name].items():
                writer.writerow(
                    (name, evaluate.display(key), e["foto"])
                    + tuple(evaluate.rounded(e[c]) for c in columns)
                )

    summary = {
        "bolunme": "leave-one-form-out (14 fold; her fold 13 form ile eğitim)",
        "hiperparametreler": {
            "svm": "StandardScaler + SVC(rbf, C=1, gamma='scale', "
                   "class_weight='balanced')",
            "rf": "RandomForest(300 ağaç, class_weight='balanced', "
                  "random_state=0)",
            "not": "önceden sabitlendi, test formuna bakılarak seçilmedi",
        },
        "ozellikler": {"ozet": "12 sayı", "yama": f"{PATCH}x{PATCH} gri yama"},
        "kose_bulunamayan": [p.path.name for p in missing],
        "sonuclar": {
            name: {evaluate.display(k): v for k, v in scopes.items()}
            for name, scopes in table.items()
        },
    }

    with open(args.out / "ml_comparison.json", "w", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=2)

    evaluate.plot_confusion(
        [(f"{name}\nF1 {table[name]['genel=hepsi']['f1']:.3f}",
          table[name]["genel=hepsi"], "") for name in names],
        args.out / "confusion_ml.png",
        "Gerçek fotoğraflar (tüm koşullar): eşik ve makine "
        "öğrenmesi, leave-one-form-out",
        "Hiperparametreler önceden sabit; küçük veri, sonuçlar iyimser olabilir.",
    )

    for scope in ("genel=hepsi", "kosul=golge"):
        print(f"\n=== {evaluate.display(scope)} ===")
        print(f"{'yöntem':14s} {'TP':>5s} {'FP':>4s} {'FN':>4s} {'TN':>5s} "
              f"{'P':>6s} {'R':>6s} {'F1':>6s}  tam eşleşme")

        for name in names:
            e = table[name][scope]
            print(f"{name:14s} {e['TP']:5d} {e['FP']:4d} {e['FN']:4d} "
                  f"{e['TN']:5d} {e['kesinlik']:6.3f} {e['duyarlilik']:6.3f} "
                  f"{e['f1']:6.3f}  {e['tam_eslesme']}/{e['soru']}")

    print(f"\nKöşe bulunamayan: {[p.path.name for p in missing]}")


if __name__ == "__main__":
    main()
