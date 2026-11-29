import shutil, tempfile, unittest
from pathlib import Path
from photocropper.config import load as load_config

ROOT = Path(__file__).resolve().parent.parent


class ModelFallback(unittest.TestCase):
    def test_missing_models_folder_uses_built_in_copy(self):
        d = Path(tempfile.mkdtemp())
        try:
            shutil.copy(ROOT / "config.yaml", d / "config.yaml")   # config without a models folder beside it
            cfg = load_config(d / "config.yaml")
            p = Path(cfg.detector["model_path"])
            self.assertTrue(p.is_file(), p)
            self.assertEqual(p.name, "face_landmarker.task")
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
