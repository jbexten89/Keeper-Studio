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
