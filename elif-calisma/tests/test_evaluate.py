import csv
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

import context  # noqa: F401
import metrics

sys.path.insert(0, str(context.PROJECT_DIR / "scripts"))
import evaluate  # noqa: E402


class MetricsTest(unittest.TestCase):
    def test_counts_and_metrics_by_hand(self):
        predicted = [1, 1, 0, 0, 1, 0]
        truth = [1, 0, 0, 1, 1, 0]
        counts = metrics.confusion_counts(predicted, truth)
        self.assertEqual(counts, {"TP": 2, "FP": 1, "FN": 1, "TN": 2})
        values = metrics.metrics_from_counts(counts)
        self.assertAlmostEqual(values["kesinlik"], 2 / 3)
        self.assertAlmostEqual(values["duyarlilik"], 2 / 3)
        self.assertAlmostEqual(values["f1"], 2 / 3)
        self.assertAlmostEqual(values["dogruluk"], 4 / 6)

    def test_zero_division_gives_zero(self):
        values = metrics.metrics_from_counts(
            {"TP": 0, "FP": 0, "FN": 0, "TN": 0}
        )
        self.assertEqual(values["f1"], 0.0)

    def test_choose_threshold_separable(self):
        scores = np.array([0.0, 0.05, 0.5, 0.6])
        truth = np.array([0, 0, 1, 1], bool)
        threshold = metrics.choose_threshold(scores, truth)
        self.assertTrue(0.05 < threshold <= 0.5)


class EvaluateScriptTest(unittest.TestCase):
    def test_two_forms_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            evaluate.main(["--forms", "20A,30A", "--out", tmp])
            out = Path(tmp)

            for name in ("metrics.json", "per_condition.csv",
                         "before_after.csv", "errors.csv",
                         "confusion_genel.png", "confusion_golge.png",
                         "confusion_once_sonra.png"):
                self.assertTrue((out / name).exists(), name)

            with open(out / "per_condition.csv", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))

            names = {r["kapsam"] for r in rows}
            all_name = "Gerçek fotoğraflar (gun_duz + egik + lamba_duz + golge)"
            self.assertIn(all_name, names)
            self.assertIn("golge", names)
            joined = " ".join(names) + " ".join(r["not"] for r in rows)
            for banned in ("simüle", "augmentation", "kaynak doğrulanmadı"):
                self.assertNotIn(banned, joined)
            main = [r for r in rows if r["yontem"] == "gri_cv"
                    and r["kapsam"] == all_name][0]
            self.assertEqual(int(main["foto"]), 8)
            self.assertEqual(
                int(main["TP"]) + int(main["FP"]) + int(main["FN"])
                + int(main["TN"]), 4 * 20 * 5 + 4 * 30 * 5
            )


if __name__ == "__main__":
    unittest.main()
