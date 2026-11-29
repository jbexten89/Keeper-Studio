import base64, io, shutil, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from keeperstudio import refine


def png_url(img):
    b = io.BytesIO(); img.save(b, format="PNG"); return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


class Refine(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); (self.d / "out").mkdir()
        self.photo = self.d / "a.jpg"
        Image.new("RGB", (400, 300), (200, 100, 50)).save(self.photo)
        a = Image.new("L", (400, 300), 0); a.paste(255, (100, 50, 300, 250))
        cut = Image.new("RGB", (400, 300), (200, 100, 50)); cut.putalpha(a); cut.save(self.d / "out" / "a.png")
        self.out = str(self.d / "out")

    def tearDown(self):
        shutil.rmtree(self.d)

    def alpha(self):
        return np.asarray(Image.open(self.d / "out" / "a.png").getchannel("A"))

    def test_brush_save_reset_and_reextract(self):
        r = refine.load(str(self.photo), self.out)
        self.assertEqual((r["w"], r["h"]), (400, 300))
        e = np.zeros((300, 400, 3), np.uint8)
        e[10:40, 10:40, 0] = 255          # restore a corner the model dropped
        e[100:120, 150:170, 1] = 255      # erase a patch the model kept
        refine.save(str(self.photo), self.out, png_url(Image.fromarray(e)))
        a = self.alpha()
        self.assertEqual(a[20, 20], 255); self.assertEqual(a[110, 160], 0); self.assertEqual(a[200, 200], 255)
        self.assertTrue(refine.has_edits(str(self.photo), self.out))
        # Extract runs again and writes a new cut-out: the fixes go back on
        a2 = Image.new("L", (400, 300), 0); a2.paste(255, (90, 40, 310, 260))
        cut = Image.new("RGB", (400, 300), (200, 100, 50)); cut.putalpha(a2); cut.save(self.d / "out" / "a.png")
        refine.after_extract(str(self.photo), self.out)
        a = self.alpha()
        self.assertEqual(a[20, 20], 255); self.assertEqual(a[110, 160], 0); self.assertEqual(a[45, 95], 255)
        # Start over: back to the model's own cut-out
        refine.reset(str(self.photo), self.out)
        a = self.alpha()
        self.assertEqual(a[20, 20], 0); self.assertEqual(a[110, 160], 255)
        self.assertFalse(refine.has_edits(str(self.photo), self.out))


if __name__ == "__main__":
    unittest.main()


class RotatedPhoto(unittest.TestCase):
    """Camera photos are often stored sideways with an orientation tag; Extract's cut-out is upright."""
    def test_uses_the_upright_photo(self):
        d = Path(tempfile.mkdtemp())
        try:
            (d / "out").mkdir()
            raw = Image.new("RGB", (400, 300), (0, 0, 255)); raw.paste((255, 0, 0), (0, 0, 200, 300))  # left half red
            ex = Image.Exif(); ex[0x0112] = 6                                                        # rotate 90° to view
            raw.save(d / "b.jpg", exif=ex)
            from PIL import ImageOps
            up = ImageOps.exif_transpose(Image.open(d / "b.jpg")).convert("RGB")
            self.assertEqual(up.size, (300, 400))
            cut = up.copy(); cut.putalpha(255); cut.save(d / "out" / "b.png")
            r = refine.load(str(d / "b.jpg"), str(d / "out"))
            self.assertEqual((r["w"], r["h"]), (300, 400))
            got = np.asarray(Image.open(r["src"]).convert("RGB"), np.int16)
            self.assertLess(np.abs(got - np.asarray(up, np.int16)).mean(), 8)
            refine.save(str(d / "b.jpg"), str(d / "out"), png_url(Image.new("RGB", (300, 400), (0, 0, 0))))
            done = np.asarray(Image.open(d / "out" / "b.png").convert("RGB"), np.int16)
            self.assertLess(np.abs(done - np.asarray(up, np.int16)).mean(), 8)
        finally:
            shutil.rmtree(d)
