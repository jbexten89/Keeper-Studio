import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from keeperstudio import meridian as M


class PriceFixes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(M, "_fixes_file", return_value=Path(self.tmp.name) / "fixes.json")
        self.p.start()
        self.env = mock.patch.dict(os.environ, {"KS_NO_PRICE_FIXES": ""})
        self.env.start()
        M.reload()

    def tearDown(self):
        self.env.stop(); self.p.stop(); M.reload(); self.tmp.cleanup()

    def test_wallets_start_corrected(self):
        p = M.products()["PKG-8-Wallets"]
        self.assertEqual(p["base_price_usd"], f"{float(p['_listed']) + 0.20:.2f}")
        self.assertEqual(p["_fix"], "+0.20")

    def test_correction_only_while_kit_price_matches(self):
        listed = M.listed_price("PKG-8-Wallets")
        M.save_fixes({"PKG-8-Wallets": {"add": 0.2, "was": "9.99"}})  # Meridian changed it since
        self.assertEqual(M.products()["PKG-8-Wallets"]["base_price_usd"], listed)
        gone = M.prune_fixes()
        self.assertEqual([g["code"] for g in gone], ["PKG-8-Wallets"])
        self.assertEqual(M.fixes(), {})

    def test_prune_keeps_current(self):
        M.save_fixes({"PKG-8-Wallets": {"add": 0.2, "was": M.listed_price("PKG-8-Wallets")}})
        self.assertEqual(M.prune_fixes(), [])
        self.assertIn("PKG-8-Wallets", M.fixes())


if __name__ == "__main__":
    unittest.main()
