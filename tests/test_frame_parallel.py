import shutil
import tempfile
import time
import unittest
from pathlib import Path

from keeperstudio import engine

ROOT = Path(__file__).resolve().parent.parent


class FrameParallelTest(unittest.TestCase):
    """Several photos framed at once give the same answers as one at a time."""

    def test_same_results_with_workers(self):
        import os
        src = Path(os.environ.get("KS_SAMPLE_PHOTO", "/tmp/kstest/cropdemo/IMG_5276.jpg"))  # a full-length portrait
        if not src.is_file():
            self.skipTest("no sample photo")
        with tempfile.TemporaryDirectory() as d:
            ps = []
            for i in range(6):
                p = Path(d) / f"IMG_{6000 + i}.jpg"
                shutil.copy(src, p)
                ps.append(str(p))
            store, engine.plan_store = engine.plan_store, None
            try:
                out = {}
                for n in (1, 3):
                    j = engine.start_analyze(ps, {}, {}, {}, workers=n)
                    while not j.snapshot()["finished"]:
                        time.sleep(0.05)
                    s = j.snapshot()
                    self.assertEqual(s["result"]["workers"], n)
                    out[n] = sorted((Path(i["path"]).name, i["status"], i["label"]) for i in s["items"])
                self.assertEqual(out[1], out[3])
                self.assertEqual(len(out[3]), 6)
            finally:
                engine.plan_store = store


if __name__ == "__main__":
    unittest.main()
