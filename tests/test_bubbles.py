import unittest

import cv2
import numpy as np

import context
import bubbles
import corners
import dataset
import omr

KEY20 = dataset.load_answer_key(20)
KEY30 = dataset.load_answer_key(30)


class LayoutTest(unittest.TestCase):
    def test_layout_centers_match_omr_positions(self):
        for form in (20, 30):
            centers = bubbles.layout_centers(form)
            layout = omr.LAYOUTS[form]
            self.assertEqual(centers.shape, (layout["questions"], 5, 2))
            # İlk sorunun A şıkkı ve son sorunun E şıkkı
            self.assertEqual(centers[0, 0, 0], layout["option_x"][0])
            self.assertEqual(centers[0, 0, 1], layout["row_start_y"])

    def test_answers_from_scores(self):
        scores = np.array([
            [0.9, 0.0, 0.0, 0.0, 0.0],   # tek işaret
            [0.0, 0.0, 0.0, 0.0, 0.0],   # boş
            [0.5, 0.0, 0.0, 0.0, 0.6],   # çoklu
            [0.0, 0.0, 0.139, 0.141, 0.0],  # eşik sınırı
        ])
        result = bubbles.answers_from_scores(scores, threshold=0.14)
        self.assertEqual(result, {
            "1": "A", "2": None, "3": "Çoklu: A, E", "4": "D"
        })


class SyntheticFormTest(unittest.TestCase):
    """Bilgisayarda üretilmiş temiz formlar: hepsi hatasız okunmalı."""

    def read(self, filename, form):
        image = cv2.imread(str(context.INPUT_DIR / filename))
        self.assertIsNotNone(image, filename)
        return bubbles.read_photo(image, form)

    def test_filled_forms(self):
        self.assertEqual(
            self.read("optik_form_isaretli.png", 20).answers,
            {q: a for q, a in KEY20.items()},
        )
        self.assertEqual(
            self.read("omr_filled_30q.png", 30).answers,
            {q: a for q, a in KEY30.items()},
        )

    def test_blank_forms(self):
        for filename, form, count in (
            ("optik_form_bos.png", 20, 20), ("omr_blank_30q.png", 30, 30)
        ):
            answers = self.read(filename, form).answers
            self.assertEqual(answers, {str(q): None for q in range(1, count + 1)})

    def test_blank_and_multiple(self):
        answers = self.read("omr_test_blank_multiple_30q.png", 30).answers
        expected = dict(KEY30)
        expected["5"] = None
        expected["9"] = "Çoklu: A, E"
        self.assertEqual(answers, expected)

        answers = self.read("optik_form_coklu_test.png", 20).answers
        expected = dict(KEY20)
        expected["5"] = "Çoklu: A, E"
        self.assertEqual(answers, expected)

    def test_grid_fit_finds_design_positions(self):
        image = cv2.imread(str(context.INPUT_DIR / "omr_filled_30q.png"))
        rectified, _ = bubbles.rectify_photo(image, 30)
        fitted = bubbles.fit_grid(rectified, 30)
        shift = np.linalg.norm(fitted - bubbles.layout_centers(30), axis=-1)
        self.assertLessEqual(shift.max(), 2.0)

    def test_no_corners_raises(self):
        blank = np.full((1600, 1500, 3), 255, np.uint8)

        with self.assertRaises(corners.CornersNotFound):
            bubbles.read_photo(blank, 30)


@unittest.skipUnless(dataset.list_photos(), "fotoğraf veri seti yok")
class PhotoReadingTest(unittest.TestCase):
    """Her koşuldan bir 20 ve bir 30 soruluk gerçek fotoğraf."""

    def test_photos_match_labels(self):
        labels = dataset.load_labels()
        wanted = {("20A", c) for c in dataset.CONDITIONS}
        wanted |= {("30A", c) for c in dataset.CONDITIONS}
        checked = 0

        for photo in dataset.list_photos():
            if (photo.code, photo.condition) not in wanted:
                continue

            image = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)
            result = bubbles.read_photo(image, photo.form)
            expected = {
                str(q): dataset.label_answer(v)
                for q, v in enumerate(labels[photo.code], 1)
            }
            self.assertEqual(result.answers, expected, photo.path.stem)
            checked += 1

        self.assertEqual(checked, 8)


if __name__ == "__main__":
    unittest.main()
