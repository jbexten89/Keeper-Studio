import tempfile
import unittest
from pathlib import Path

from PIL import Image

from photocropper import imageio


class PngCrops(unittest.TestCase):
    def test_png_flattens_and_saves_jpeg(self):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "Banner.png"
            im = Image.new("RGBA", (40, 50), (0, 0, 0, 0))
            im.paste((200, 30, 30, 255), (10, 10, 30, 40))
            im.save(src)
            self.assertTrue(imageio.croppable(src))
            self.assertEqual(imageio.crop_suffix(src), ".jpg")
            old = imageio.flatten_rgb
            try:
                imageio.flatten_rgb = (0, 0, 255)
                L = imageio.load(src)
            finally:
                imageio.flatten_rgb = old
            self.assertEqual(L.image.mode, "RGB")
            self.assertEqual(L.image.getpixel((0, 0)), (0, 0, 255))       # see-through → the fill colour
            self.assertEqual(L.image.getpixel((20, 20)), (200, 30, 30))
            out = Path(t) / "8x10" / "Banner_8x10.jpg"
            imageio.save_crop(L, (0, 0, 40, 50), out)
            with Image.open(out) as o:
                self.assertEqual(o.format, "JPEG")
                r, g, b = o.getpixel((20, 20))
                self.assertTrue(abs(r - 200) < 12 and g < 50 and b < 50)

    def test_jpeg_keeps_its_suffix(self):
        self.assertEqual(imageio.crop_suffix(Path("IMG_1.JPG")), ".JPG")
        self.assertFalse(imageio.croppable(Path("x.heic")))


if __name__ == "__main__":
    unittest.main()


class PngCheckKey(unittest.TestCase):
    def test_png_checks_keyed_apart_from_old_ones(self):
        """A PNG's saved 'not a JPEG' check from before PNG support must not be reused."""
        import json, hashlib, os
        from unittest import mock
        from keeperstudio import engine
        with tempfile.TemporaryDirectory() as t:
            png, jpg = Path(t) / "a.png", Path(t) / "b.jpg"
            Image.new("RGB", (10, 10)).save(png); Image.new("RGB", (10, 10)).save(jpg)
            with mock.patch.object(engine, "_config_sig", return_value="cfg"):
                captured = []
                real = json.dumps
                with mock.patch.object(engine.json, "dumps", side_effect=lambda o, **k: (captured.append(o), real(o, **k))[1]):
                    engine._plan_key(str(png), {}, None); engine._plan_key(str(jpg), {}, None)
            self.assertEqual(captured[0][0], f"{engine.PLAN_VERSION}-png1")
            self.assertEqual(captured[1][0], engine.PLAN_VERSION)
