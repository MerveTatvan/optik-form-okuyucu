import unittest

import context  # noqa: F401
import dataset


class ParseNameTest(unittest.TestCase):
    def test_valid_names(self):
        self.assertEqual(dataset.parse_name("20A_gun_duz.jpeg"), ("20A", 20, "gun_duz"))
        self.assertEqual(dataset.parse_name("klasor/30F_golge.JPG"), ("30F", 30, "golge"))
        self.assertEqual(dataset.parse_name("20H_lamba_duz.jpg"), ("20H", 20, "lamba_duz"))
        self.assertEqual(dataset.parse_name("30C_egik.jpeg"), ("30C", 30, "egik"))

    def test_invalid_names(self):
        for name in ("20A_gece.jpeg", "25A_egik.jpeg", "20a_egik.jpeg", "foto.jpeg"):
            self.assertIsNone(dataset.parse_name(name), name)


class LabelTest(unittest.TestCase):
    def test_label_matrix(self):
        matrix = dataset.label_matrix(["A", "-", "B+C", "E"])
        self.assertEqual(matrix.shape, (4, 5))
        self.assertEqual(matrix.sum(1).tolist(), [1, 0, 2, 1])
        self.assertTrue(matrix[2, 1] and matrix[2, 2])

    def test_label_answer(self):
        self.assertIsNone(dataset.label_answer("-"))
        self.assertEqual(dataset.label_answer("D"), "D")
        self.assertEqual(dataset.label_answer("A+E"), "Çoklu: A, E")


@unittest.skipUnless(dataset.list_photos(), "fotoğraf veri seti yok")
class PhotoSetTest(unittest.TestCase):
    def test_counts_and_labels(self):
        photos = dataset.list_photos()
        self.assertEqual(len(photos), 56)
        self.assertEqual(len({p.code for p in photos}), 14)

        for condition in dataset.CONDITIONS:
            self.assertEqual(
                sum(p.condition == condition for p in photos), 14, condition
            )

    def test_label_files_consistent(self):
        # Etiketler düzeltilmez; tutarsızlık varsa burada görünür.
        self.assertEqual(dataset.label_problems(), [])

    def test_answer_keys(self):
        self.assertEqual(len(dataset.load_answer_key(20)), 20)
        key30 = dataset.load_answer_key(30)
        self.assertEqual(
            [key30[str(i)] for i in range(1, 31)], list("ACBED" * 6)
        )


if __name__ == "__main__":
    unittest.main()
