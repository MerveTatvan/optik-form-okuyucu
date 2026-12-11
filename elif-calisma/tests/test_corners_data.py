"""56 fotoğrafın köşe bulma testi (+ çözünürlük normalizasyonu) (fotoğraflar yoksa atlanır)."""
import unittest

import cv2
import numpy as np

import context  # noqa: F401
import corners
import dataset

# Bilinen başarısızlıklar. Çözünürlük normalizasyonundan (corners.
# MAX_LONG_SIDE = 1600) sonra bu veri setinde kalmadı. Eskiden 8 adet
# 20 soruluk gölge fotoğrafında köşe bulunamıyor (kareler 47-55 piksel
# idi) ve 5 fotoğrafta yanlış dörtgen seçiliyordu. Yeni bir başarısızlık
# çıkarsa buraya yazılmalı; test küme eşitliği kontrol eder.
KNOWN_MISSING = set()
KNOWN_BAD_QUAD = set()

# (form, koşul) -> beklenen boy/en oranı aralığı
RATIO_RANGES = {
    (20, "gun_duz"): (1.43, 1.46), (30, "gun_duz"): (1.06, 1.09),
    (20, "lamba_duz"): (1.43, 1.46), (30, "lamba_duz"): (1.06, 1.09),
    (20, "golge"): (1.43, 1.47), (30, "golge"): (1.05, 1.11),
    (20, "egik"): (1.63, 1.77), (30, "egik"): (1.23, 1.32),
}


@unittest.skipUnless(dataset.list_photos(), "fotoğraf veri seti yok")
class LimitResolutionTest(unittest.TestCase):
    def test_small_images_untouched(self):
        for shape in ((1600, 1200, 3), (1200, 1600, 3), (500, 400, 3)):
            image = np.zeros(shape, np.uint8)
            self.assertIs(corners.limit_resolution(image), image)

    def test_large_images_shrunk_keeping_ratio(self):
        image = np.zeros((4032, 3024, 3), np.uint8)
        small = corners.limit_resolution(image)
        self.assertEqual(small.shape, (1600, 1200, 3))
        wide = corners.limit_resolution(np.zeros((2000, 3000, 3), np.uint8))
        self.assertEqual(wide.shape, (1067, 1600, 3))

    def test_find_corners_returns_matching_image(self):
        photo = [p for p in dataset.list_photos() if p.path.stem == "20A_golge"]

        if photo:
            image = cv2.imread(str(photo[0].path), cv2.IMREAD_COLOR)
            result = corners.find_corners(image, 20)
            self.assertEqual(max(result.image.shape[:2]), 1600)
            height, width = result.image.shape[:2]
            self.assertTrue((result.points[:, 0] < width).all())
            self.assertTrue((result.points[:, 1] < height).all())


@unittest.skipUnless(dataset.list_photos(), "fotoğraf veri seti yok")
class CornersOnPhotosTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = {}
        cls.missing = set()

        for photo in dataset.list_photos():
            image = cv2.imread(str(photo.path), cv2.IMREAD_COLOR)

            try:
                cls.found[photo] = corners.find_corners(image, photo.form)
            except corners.CornersNotFound:
                cls.missing.add(photo.path.stem)

    def test_all_photos_have_four_corners(self):
        self.assertEqual(len(self.found) + len(self.missing), 56)
        self.assertEqual(
            self.missing, KNOWN_MISSING,
            "Köşesi bulunamayan fotoğraflar beklenenden farklı"
        )

    def test_corner_geometry(self):
        outside = set()

        for photo, result in self.found.items():
            self.assertEqual(result.points.shape, (4, 2))
            low, high = RATIO_RANGES[(photo.form, photo.condition)]

            if not low <= result.ratio <= high:
                outside.add(photo.path.stem)

        self.assertEqual(
            outside, KNOWN_BAD_QUAD,
            "Oranı aralık dışı kalan fotoğraflar beklenenden farklı"
        )

    def test_tilted_photos_use_tolerant_stage(self):
        # Eğik fotoğraflar yalnızca toleranslı aşamada bulunabilir. Düz
        # çekimlerden bazıları da (ör. 30D_lamba_duz) bu aşamada bulunur;
        # bu bir hata değildir, o yüzden düz fotoğraflar için mod sınanmaz.
        for photo, result in self.found.items():
            if photo.condition == "egik":
                self.assertEqual(result.mode, "egik", photo.path.stem)


if __name__ == "__main__":
    unittest.main()
