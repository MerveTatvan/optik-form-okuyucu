"""Sınıf istatistikleri ve madde (soru) analizi.

Klasik Test Kuramı'ndaki temel ölçüler:
    - Madde güçlük indeksi  p  = soruyu doğru yapanların oranı (0 zor ... 1 kolay)
    - Madde ayırt edicilik  D  = p(üst %27) - p(alt %27)
         D >= 0.40 çok iyi, 0.30-0.39 iyi, 0.20-0.29 düzeltilmeli, < 0.20 zayıf/çıkarılmalı
    - Çeldirici analizi        = her yanlış şıkkın kaç öğrenci tarafından seçildiği
    - KR-20 güvenirlik katsayısı (iki kategorili - doğru/yanlış - testler için Cronbach alfa)
"""
from dataclasses import dataclass, field

import numpy as np

from . import layout as L
from .grader import CANCELLED, AnswerKey


@dataclass
class QuestionStat:
    number: int
    key: str
    p: float                     # güçlük indeksi
    d: float                     # ayırt edicilik
    choices: dict                # şık -> kaç kişi seçti ('-' boş, '*' çift)
    note: str = ""
    level: str = "na"            # good | ok | fix | weak | easy | hard | cancel | na  (arayüz renkleri için)


@dataclass
class ClassStats:
    n: int
    mean: float = 0.0
    median: float = 0.0
    std: float = 0.0
    min: float = 0.0
    max: float = 0.0
    pass_threshold: float = 50.0
    n_pass: int = 0
    kr20: float = float("nan")
    histogram: list = field(default_factory=list)     # [(aralık etiketi, adet)]
    questions: list = field(default_factory=list)


def _discrimination_label(d: float, p: float) -> tuple:
    if p >= 0.95:
        return "Çok kolay", "easy"
    if p <= 0.10:
        return "Çok zor", "hard"
    if d >= 0.40:
        return "Çok iyi", "good"
    if d >= 0.30:
        return "İyi", "good"
    if d >= 0.20:
        return "Düzeltilmeli", "fix"
    return "Zayıf ayırt edici", "weak"


def class_stats(sheets: list, key: AnswerKey, pass_threshold: float = 50.0) -> ClassStats:
    graded = [s for s in sheets if s.ok]
    st = ClassStats(n=len(graded), pass_threshold=pass_threshold)
    if not graded:
        return st
    scores = np.array([s.result.score for s in graded], dtype=float)
    max_score = graded[0].result.max_score or 100.0
    pct = scores / max_score * 100
    st.mean, st.median, st.std = float(scores.mean()), float(np.median(scores)), float(scores.std())
    st.min, st.max = float(scores.min()), float(scores.max())
    st.n_pass = int((pct >= pass_threshold).sum())

    edges = list(range(0, 101, 10))
    counts, _ = np.histogram(np.clip(pct, 0, 100), bins=edges)
    st.histogram = [(f"{a}-{b}", int(c)) for a, b, c in zip(edges[:-1], edges[1:], counts)]

    # Doğru/yanlış matrisi (öğrenci x soru)
    correct = np.array([[it.status == "correct" for it in s.result.items] for s in graded], dtype=float)
    order = np.argsort(-scores, kind="stable")
    k = max(1, int(round(len(graded) * 0.27)))
    upper, lower = order[:k], order[-k:]

    for q in range(key.n):
        choices = {o: 0 for o in L.OPTIONS}
        choices.update({"-": 0, "*": 0})
        for s in graded:
            a = s.read.answers[q]
            choices["-" if a is None else a] += 1
        p = float(correct[:, q].mean())
        d = float(correct[upper, q].mean() - correct[lower, q].mean()) if len(graded) >= 4 else float("nan")
        if key.answers[q] == CANCELLED:
            note, level = "İptal", "cancel"
        elif np.isnan(d):
            note, level = "En az 4 öğrenci gerekli", "na"
        else:
            note, level = _discrimination_label(d, p)
        st.questions.append(QuestionStat(q + 1, key.answers[q], p, d, choices, note, level))

    # KR-20
    n_items = key.n
    if len(graded) >= 2 and n_items >= 2:
        totals = correct.sum(axis=1)
        var = totals.var(ddof=1)
        if var > 0:
            pq = (correct.mean(axis=0) * (1 - correct.mean(axis=0))).sum()
            st.kr20 = float(n_items / (n_items - 1) * (1 - pq / var))
    return st
