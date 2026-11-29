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
