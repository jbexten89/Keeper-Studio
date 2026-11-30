import csv
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from keeperstudio import meridian as M
from keeperstudio.meridian import kit


def _data(version="2026-11-28"):
    """Kit data shaped like Meridian's bulk-order-data JSON, from the built-in kit."""
    here = Path(M.__file__).parent
    with open(here / "products.csv", encoding="utf-8-sig", newline="") as f:
        products = list(csv.DictReader(f))
    with open(here / "designs.csv", encoding="utf-8-sig", newline="") as f:
        designs = [{"code": r["product_code"], "name": r["design_name"], "page": "/site/memory-mates",
                    "photos": r["photos"], "fields": r["text_fields"]} for r in csv.DictReader(f)]
    return {"version": version, "products": products, "designs": designs,
            "template": (here / "template.csv").read_text(encoding="utf-8-sig"), "example": "x\n",
            "claude": "# Instructions for Claude: build it\n"}


class KitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(kit.paths, "data_dir", return_value=Path(self.tmp.name))
        self.p.start()
        M.reload()

    def tearDown(self):
        self.p.stop()
        M.reload()
        self.tmp.cleanup()

    def test_finds_the_data_file_on_the_page(self):
        html = "<script>var DATA_URL='/fz/ab12/0/xyz/~/bulk-order-data-v5.json';</script>"
        self.assertEqual(kit.data_url(html), "https://www.meridianprofessionalimaging.com/fz/ab12/0/xyz/~/bulk-order-data-v5.json")
        with self.assertRaises(LookupError):
            kit.data_url("<html>nothing here</html>")

    def test_update_changes_prices_and_says_what_changed(self):
        d = _data()
        before = M.products()["MAG57"]["base_price_usd"]
        for p in d["products"]:
            if p["product_code"] == "MAG57":
                p["base_price_usd"] = "4.75"
        d["products"] = [p for p in d["products"] if p["product_code"] != "R73"]  # Photo Badge gone
        d["products"].append({**d["products"][0], "product_code": "NEW1", "product_name": "New thing"})
        diff = kit.diff(kit.build_files(d), {"MAG57": "5x7 Magnet", "R73": "Photo Badge"})
        self.assertEqual(diff["price"][0], {"code": "MAG57", "name": M.products()["MAG57"]["product_name"],
                                            "was": before, "now": "4.75", "yours": "5x7 Magnet"})
        self.assertEqual(diff["broken"], [{"code": "R73", "yours": "Photo Badge"}])
        self.assertEqual([a["code"] for a in diff["added"]], ["NEW1"])
        self.assertEqual(kit.apply(d), "2026-11-28")
        M.reload()
        self.assertEqual(M.products()["MAG57"]["base_price_usd"], "4.75")
        self.assertEqual(kit.status()["version"], "2026-11-28")
        self.assertFalse(kit.status()["newer"])
        self.assertTrue((kit.user_dir() / "designs.csv").read_text(encoding="utf-8").startswith(",".join(kit.DESIGN_COLS)))

    def test_older_saved_kit_is_not_used(self):
        kit.apply(_data("2020-01-01"))
        self.assertEqual(kit.active_dir(), kit.HERE)

    def test_checker_accepts_the_new_designs_file(self):
        kit.apply(_data())
        M.reload()
        with tempfile.TemporaryDirectory() as d:
            order = Path(d) / "order.csv"
            M.write_csv([{c: "" for c in M.COLUMNS} | {"order_name": "T", "account_email": "a@b.co", "color_correction": "no",
                          "delivery": "ship", "item_id": "1", "product_code": "R1680A", "quantity": "1",
                          "file_name": "a.jpg", "finish": "Matte"}], order)
            r = M.check(order)
            self.assertFalse([e for e in r.get("errors", []) if "design" in e.lower()])


if __name__ == "__main__":
    unittest.main()
