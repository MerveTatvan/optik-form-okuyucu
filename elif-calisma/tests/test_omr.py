import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import context
import dataset
import omr
import run_exam


class KeyLengthTest(unittest.TestCase):
    def test_check_key_length(self):
        omr.check_key_length(20, 20)
        omr.check_key_length(30, 30)

        for form, count in ((20, 30), (30, 20), (30, 31), (20, 19)):
            with self.assertRaises(ValueError, msg=(form, count)):
                omr.check_key_length(form, count)


class RunExamTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def key_file(self, count):
        path = self.tmp / f"key{count}.json"
        path.write_text(json.dumps(
            {str(q): "A" for q in range(1, count + 1)}
        ))
        return path

    def test_form_option_rejects_wrong_key_length(self):
        image = context.INPUT_DIR / "omr_filled_30q.png"

        for form, count in ((30, 20), (20, 30), (30, 31)):
            with self.assertRaises(ValueError, msg=(form, count)):
                run_exam.main([
                    "--form", str(form), "--image", str(image),
                    "--key", str(self.key_file(count)),
                    "--output-dir", str(self.tmp / "out"),
                ])

    def test_default_mode_rejects_wrong_key_length(self):
        image = context.INPUT_DIR / "omr_filled_30q.png"

        for count in (20, 31):
            files = (str(image), str(self.key_file(count)))

            with mock.patch.object(run_exam, "select_files", return_value=files):
                with self.assertRaises(ValueError):
                    run_exam.main()

    def test_end_to_end_with_form_option(self):
        out = self.tmp / "out"

        with contextlib.redirect_stdout(io.StringIO()):
            run_exam.main([
                "--form", "30",
                "--image", str(context.INPUT_DIR / "omr_filled_30q.png"),
                "--key", str(context.INPUT_DIR / "omr_answer_key_30q.json"),
                "--output-dir", str(out),
            ])
        detected = json.loads((out / "detected_answers.json").read_text("utf-8"))
        key = json.loads(
            (context.INPUT_DIR / "omr_answer_key_30q.json").read_text("utf-8")
        )
        self.assertEqual(detected, key)
        self.assertTrue((out / "rectified_form.png").exists())

    # --- --method gri ---------------------------------------------------

    def run_cli(self, out, *args):
        with contextlib.redirect_stdout(io.StringIO()) as buffer:
            run_exam.main([*args, "--output-dir", str(out)])

        return json.loads((out / "detected_answers.json").read_text("utf-8")), \
            buffer.getvalue()

    def test_method_gri_requires_form(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                run_exam.parse_args(["--method", "gri"])

    def test_default_method_is_sabit(self):
        self.assertEqual(run_exam.parse_args([]).method, "sabit")

    def test_gri_matches_sabit_on_clean_forms(self):
        cases = (
            (20, "optik_form_isaretli.png", context.PROJECT_DIR / "answer_key.json"),
            (20, "optik_form_coklu_test.png", context.PROJECT_DIR / "answer_key.json"),
            (30, "omr_filled_30q.png", context.INPUT_DIR / "omr_answer_key_30q.json"),
            (30, "omr_test_blank_multiple_30q.png",
             context.INPUT_DIR / "omr_answer_key_30q.json"),
        )

        for number, (form, image, key) in enumerate(cases):
            args = ("--form", str(form), "--image",
                    str(context.INPUT_DIR / image), "--key", str(key))
            fixed, fixed_text = self.run_cli(self.tmp / f"s{number}", *args)
            gray, gray_text = self.run_cli(
                self.tmp / f"g{number}", *args, "--method", "gri"
            )
            self.assertEqual(gray, fixed, image)
            self.assertIn("Okuma yöntemi: gri", gray_text)
            self.assertNotIn("Okuma yöntemi", fixed_text)
            self.assertEqual(
                [l for l in gray_text.splitlines() if l.startswith("Puan")],
                [l for l in fixed_text.splitlines() if l.startswith("Puan")],
            )

    def photo(self, stem):
        for photo in dataset.list_photos():
            if photo.path.stem == stem:
                return photo

        self.skipTest("fotoğraf veri seti yok")

    def test_gri_on_real_photos_matches_label_score(self):
        labels = dataset.load_labels()

        for stem in ("20A_gun_duz", "20F_egik", "30D_golge"):
            photo = self.photo(stem)
            key_path = (
                context.PROJECT_DIR / "answer_key.json" if photo.form == 20
                else context.INPUT_DIR / "omr_answer_key_30q.json"
            )
            detected, text = self.run_cli(
                self.tmp / stem, "--form", str(photo.form),
                "--image", str(photo.path), "--key", str(key_path),
                "--method", "gri",
            )
            expected = {
                str(q): dataset.label_answer(v)
                for q, v in enumerate(labels[photo.code], 1)
            }
            self.assertEqual(detected, expected, stem)
            key = dataset.load_answer_key(photo.form)
            score = omr.grade(expected, key)["score"]
            self.assertIn(f"Puan: {score:.2f}/100", text, stem)

    def test_gri_rejects_wrong_form_for_photo(self):
        photo = self.photo("30A_gun_duz")

        with self.assertRaises(ValueError):
            self.run_cli(
                self.tmp / "wrong", "--form", "20", "--image", str(photo.path),
                "--key", str(context.PROJECT_DIR / "answer_key.json"),
                "--method", "gri",
            )

    def test_result_text_sits_beside_its_own_column(self):
        for form, layout in omr.LAYOUTS.items():
            for section, x in enumerate(layout["result_x"]):
                last_option = layout["option_x"][-1] + section * layout["section_offset"]
                self.assertGreater(x, last_option + 20, (form, section))

                if section + 1 < len(layout["result_x"]):
                    next_first = layout["option_x"][0] + layout["section_offset"]
                    self.assertLess(x + 70, next_first - 20, (form, section))


class ReadAnswersScriptTest(unittest.TestCase):
    """read_answers.py ortak okuma kodunu kullanıyor; çıktısı değişmemeli."""

    def test_script_output(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)

        # Betik çıktıyı kendi klasörüne yazar; depoyu bozmamak için kopyada çalışır
        shutil.copytree(context.SRC_DIR, tmp / "src", ignore=shutil.ignore_patterns("__pycache__"))
        (tmp / "data" / "input").mkdir(parents=True)
        shutil.copy(context.INPUT_DIR / "optik_form_coklu_test.png", tmp / "data" / "input")
        shutil.copy(context.PROJECT_DIR / "answer_key.json", tmp)

        run = subprocess.run(
            [sys.executable, str(tmp / "src" / "read_answers.py")],
            capture_output=True, text=True, cwd=tmp,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Doğru: 19", run.stdout)
        self.assertIn("Çoklu işaretleme: 1", run.stdout)
        self.assertIn("Puan: 95/100", run.stdout)

        detected = json.loads((tmp / "data" / "output" / "detected_answers.json").read_text("utf-8"))
        self.assertEqual(detected["5"], "Çoklu: A, E")


if __name__ == "__main__":
    unittest.main()
