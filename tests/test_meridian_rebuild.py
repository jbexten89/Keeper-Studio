import tempfile, unittest
from pathlib import Path
from keeperstudio.meridian import clear_old_order


class Rebuild(unittest.TestCase):
    def test_clears_earlier_build_only(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "Meridian order - X"
            (d / "5x7").mkdir(parents=True)
            (d / "5x7" / "03-Boys_E047_IMG_1_5x7.jpg").write_bytes(b"x")
            (d / "X-meridian-order.csv").write_text("a")
            (d / "X-meridian-order.pdf").write_bytes(b"p")
            (d / "notes.txt").write_text("keep")
            self.assertEqual(clear_old_order(d), 3)
            self.assertFalse((d / "5x7").exists())
            self.assertTrue((d / "notes.txt").exists())

    def test_leaves_other_folders_alone(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t)
            (d / "IMG_1.jpg").write_bytes(b"x")
            self.assertEqual(clear_old_order(d), 0)
            self.assertTrue((d / "IMG_1.jpg").exists())
            self.assertEqual(clear_old_order(d / "missing"), 0)


if __name__ == "__main__":
    unittest.main()
