"""omr.rectify: köşe bulma corners.py'den gelir; form-şekil koruması."""
import unittest

import cv2
import numpy as np

import context
import corners
import dataset
import omr


def read(name):
    image = cv2.imread(str(context.INPUT_DIR / name))
    assert image is not None, name
    return image


class SyntheticRectifyTest(unittest.TestCase):
    def test_flat_forms_are_unchanged(self):
        # Temiz bir formda düzeltme kimlik dönüşümüdür (en çok 1 gri seviye)
        for name, form in (
            ("optik_form_isaretli.png", 20), ("omr_filled_30q.png", 30)
        ):
            image = read(name)
            rectified = omr.rectify(image, form)
            self.assertEqual(rectified.shape, image.shape)
            diff = cv2.absdiff(rectified, image)

            if max(image.shape[:2]) > corners.MAX_LONG_SIDE:
                # Uzun kenarı 1600'ü aşan form (1240x1754) önce küçültülüp
                # geri büyütüldüğü için kenarlar hafif bulanır (ölçülen:
                # ortalama fark 2,06, en çok 144; okuma etkilenmez).
                self.assertLessEqual(int(diff.max()), 160, name)
                self.assertLess(float(diff.mean()), 3.0, name)
            else:
                self.assertLessEqual(int(diff.max()), 60, name)
                self.assertLess(float(diff.mean()), 0.5, name)

    def test_wrong_form_is_rejected(self):
        for name, form in (
            ("optik_form_isaretli.png", 30), ("omr_filled_30q.png", 20)
        ):
            with self.assertRaises(ValueError, msg=name):
                omr.rectify(read(name), form)

    def test_missing_corners_raise_corners_not_found(self):
        blank = np.full((1600, 1500, 3), 255, np.uint8)

        with self.assertRaises(corners.CornersNotFound):
            omr.rectify(blank, 30)

    def test_form_shape_split_separates_known_ranges(self):
        # Gerçek fotoğraflarda ölçülen aralıkların iki yanı
        self.assertLess(1.313, omr.FORM_SHAPE_SPLIT)
        self.assertGreater(1.439, omr.FORM_SHAPE_SPLIT)


@unittest.skipUnless(dataset.list_photos(), "fotoğraf veri seti yok")
class PhotoShapeGuardTest(unittest.TestCase):
    def test_guard_accepts_own_form_and_rejects_other(self):
        checked = 0
        rejected = set()

        for photo in dataset.list_photos():
            image = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)

            try:
                points = corners.find_corners(image, photo.form).points
            except corners.CornersNotFound:
                continue

            try:
                omr._check_form_shape(points, photo.form)
            except ValueError:
                rejected.add(photo.path.stem)
                continue

            other = 50 - photo.form

            with self.assertRaises(ValueError, msg=photo.path.stem):
                omr._check_form_shape(points, other)

            checked += 1

        self.assertEqual(rejected, set())
        self.assertEqual(checked, 56)

    def test_rectify_works_on_tilted_30q_photo(self):
        # Eski koruma eğik 30 soruluk fotoğrafların çoğunu reddediyordu
        photos = [
            p for p in dataset.list_photos()
            if p.form == 30 and p.condition == "egik"
        ]
        self.assertEqual(len(photos), 6)

        for photo in photos:
            image = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)
            rectified = omr.rectify(image, 30)
            self.assertEqual(rectified.shape[:2], (1600, 1500))


if __name__ == "__main__":
    unittest.main()
