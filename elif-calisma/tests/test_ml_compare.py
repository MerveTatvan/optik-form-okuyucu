import csv
import sys
import tempfile
import unittest
from pathlib import Path

import context  # noqa: F401

sys.path.insert(0, str(context.PROJECT_DIR / "scripts"))
import ml_compare  # noqa: E402


class MlCompareTest(unittest.TestCase):
    def test_models_fixed_and_label_free_features(self):
        import inspect
        self.assertNotIn("labels", inspect.signature(
            ml_compare.bubble_features).parameters)
        self.assertNotIn("truth", inspect.getsource(ml_compare.bubble_features))

    def test_runs_on_two_forms(self):
        with tempfile.TemporaryDirectory() as tmp:
            ml_compare.main(["--forms", "20A,30A", "--out", tmp])
            with open(Path(tmp) / "ml_comparison.csv", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            methods = {r["yontem"] for r in rows}
            self.assertEqual(methods, {
                "esik_gri_cv", "esik_eski_cv", "svm_ozet", "svm_yama",
                "rf_ozet", "rf_yama"})
            self.assertTrue((Path(tmp) / "confusion_ml.png").exists())


if __name__ == "__main__":
    unittest.main()
