import tempfile
import unittest
from pathlib import Path
from unittest import mock

from keeperstudio import order_routes as RT
from keeperstudio.orderbook import OrderBook


class DiscountTest(unittest.TestCase):
    """A Meridian promo code takes its percent off every lab cost for that shoot only."""

    def test_discount_lowers_lab_cost_for_that_shoot(self):
        with tempfile.TemporaryDirectory() as d:
            book = OrderBook(Path(d) / "a.sqlite3")
            try:
                a = book.save_shoot({"name": "Fall Sports", "date": "2026-10-04"})["id"]
                b = book.save_shoot({"name": "Winter Sports", "date": "2026-11-18"})["id"]
                for sid in (a, b):
                    book.save_order(sid, {"athlete": "Kid", "team": "JV", "envelope": "1",
                                          "lines": [{"product_id": "pkg-a", "qty": 1}]})
                with mock.patch.object(RT, "book", book):
                    full = RT.r_list({"shoot_id": a})["totals"]
                    RT.r_discount({"shoot_id": a, "pct": "15"})
                    t = RT.r_list({"shoot_id": a})["totals"]
                    self.assertEqual(t["discount_pct"], 15)
                    self.assertEqual(t["lab_list_cents"], full["lab_cents"])
                    self.assertEqual(t["lab_cents"], round(full["lab_cents"] * 0.85))
                    self.assertEqual(t["keep_cents"], full["keep_cents"] + full["lab_cents"] - t["lab_cents"])
                    # the other shoot isn't touched
                    self.assertEqual(RT.r_list({"shoot_id": b})["totals"]["lab_cents"], full["lab_cents"])
                    # Analysis and the per-item costs follow it
                    an = RT.r_analysis({"shoot_id": a})
                    self.assertEqual(an["discount_pct"], 15.0)
                    pa = next(p for p in an["products"] if p["id"] == "pkg-a")
                    self.assertEqual(pa["lab_each"], round(full["lab_cents"] * 0.85))
                    # all shoots: half the lab was discounted
                    self.assertAlmostEqual(RT.r_analysis({"shoot_id": "all"})["discount_pct"], 7.5, places=1)
                    with self.assertRaises(ValueError):
                        RT.r_discount({"shoot_id": a, "pct": "150"})
            finally:
                book.close()


if __name__ == "__main__":
    unittest.main()
