import unittest
from keeperstudio import extras as X


class Landscape(unittest.TestCase):
    def test_wide_photo_uses_wide_crop(self):
        o = {"items": [{"src": "photo", "image": "IMG_5306", "size": "8x10", "product": "Professional Prints", "qty": 1, "landscape": True}]}
        l = X.lines(o, {})[0]
        self.assertEqual(l["file"], "IMG_5306_10x8")
        self.assertTrue(l["landscape"])
        self.assertTrue(l["code"])

    def test_portrait_default(self):
        o = {"items": [{"src": "photo", "image": "IMG_5071", "size": "8x10", "product": "Professional Prints", "qty": 1}]}
        self.assertEqual(X.lines(o, {})[0]["file"], "IMG_5071_8x10")


if __name__ == "__main__":
    unittest.main()
