"""Baloncuk düzeyinde ikili sınıflandırma metrikleri ve eşik seçimi.

İşaretli baloncuk pozitif sınıftır.
"""
import numpy as np

# Eşik adayları (skor >= eşik ise işaretli)
THRESHOLD_GRID = np.round(np.arange(0.0, 1.0001, 0.005), 3)


def confusion_counts(predicted, truth):
    """TP, FP, FN, TN sayıları (boolean dizilerden)."""
    predicted = np.asarray(predicted, bool)
    truth = np.asarray(truth, bool)

    return {
        "TP": int((predicted & truth).sum()),
        "FP": int((predicted & ~truth).sum()),
        "FN": int((~predicted & truth).sum()),
        "TN": int((~predicted & ~truth).sum()),
    }


def metrics_from_counts(counts):
    """Doğruluk, kesinlik, duyarlılık ve F1 (bölme sıfırsa 0 döner)."""
    tp, fp, fn, tn = (counts[k] for k in ("TP", "FP", "FN", "TN"))
    total = tp + fp + fn + tn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )

    return {
        **counts,
        "dogruluk": (tp + tn) / total if total else 0.0,
        "kesinlik": precision,
        "duyarlilik": recall,
        "f1": f1,
    }


def choose_threshold(scores, truth, grid=THRESHOLD_GRID):
    """F1'i en yüksek yapan eşik.

    En iyi F1'e eşit (en fazla 1e-9 farklı) birden çok eşik varsa
    bunların ortancası alınır; böylece eşik platonun kenarına yapışmaz.
    """
    scores = np.asarray(scores)
    truth = np.asarray(truth, bool)
    f1 = np.array([
        metrics_from_counts(confusion_counts(scores >= t, truth))["f1"]
        for t in grid
    ])
    best = np.flatnonzero(f1 >= f1.max() - 1e-9)

    return float(np.median(grid[best]))
